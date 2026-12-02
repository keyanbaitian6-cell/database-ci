"""2026-12-03 レビュー指摘3：サイトセブンの窓を3〜4つ使うと、閉じるたびにバックアップと Google への書き出しを
窓の数だけ繰り返していた（12/1〜12/3 の3晩、1晩41〜56秒）。ほかの窓がまだ取り込み中なら書かずに印だけ残し、
最後に閉じる窓が1回だけ書く。自動で再開しない止まり方（対象外への移動・停止ボタン）の窓は待たない。
実サイト・実データは使わない（一時フォルダと試験用のDBだけ）。"""
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

import site777_browser
import site777_session
from pscube_import import PscubeStore
from site777_browser import DiagnosticLog
from site777_session import BACKUP_DUE_NAME, Session

NOW = datetime.fromisoformat('2026-11-07T10:00:00+09:00')  # test_site777_session と同じ時刻（11/6 は確定済み）


class CloseOnceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def session(self, window_id):
        window = Session(self.root, DiagnosticLog(self.root), now=lambda: NOW, window_id=window_id,
                         store_factory=lambda path: PscubeStore(path, recording=False))
        window._publish_window()  # site777_browser.run が窓を開いたときに書くのと同じ
        return window

    def due(self):
        return (self.root / BACKUP_DUE_NAME).is_file()

    def log(self, kind):
        path = self.root / 'logs' / 'site777-browser.log'
        rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()] if path.exists() else []
        return [row for row in rows if row['kind'] == kind]

    def capturing(self, window):
        window.configure(True, '2026-11-06')
        window._publish_window()

    def test_first_window_defers_while_another_captures_and_the_last_writes_once(self):
        first, second = self.session('win1'), self.session('win2')
        first._set_backup_due(True)  # 1機種保存した（_finish と同じ印）
        self.capturing(second)
        with patch('site777_session.auto_backup', return_value='バックアップ済み') as backup:
            self.assertIsNone(first._backup_after_close())
            self.assertEqual(backup.call_count, 0, 'ほかの窓が取り込み中なら書かない')
            self.assertTrue(self.due(), '最後の窓（または親画面）が書くよう印を残す')
            self.assertFalse(first._window_state_path().exists(), '閉じた窓は開いている窓に数えない')
            self.assertEqual(self.log('backup_deferred')[-1]['windows'], 1)
            self.assertIsNone(second._backup_after_close())
            self.assertEqual(backup.call_count, 1, '最後に閉じる窓が1回だけ書く')
        self.assertFalse(self.due())
        self.assertEqual(site777_session.open_windows(self.root), {})

    def test_a_window_stopped_without_auto_resume_does_not_hold_the_write(self):
        for reason in ('navigation_blocked', 'user_stop'):
            with self.subTest(reason=reason):
                first, second = self.session(f'a-{reason}'), self.session(f'b-{reason}')
                first._set_backup_due(True)
                self.capturing(second)
                second.pause('止めた', reason)
                second._publish_window()
                self.assertFalse(second._capturing())
                with patch('site777_session.auto_backup', return_value='バックアップ済み') as backup:
                    self.assertIsNone(first._backup_after_close())
                    self.assertEqual(backup.call_count, 1)
                second._leave_windows()

    def test_a_window_waiting_for_the_three_minute_resume_still_counts_as_capturing(self):
        first, second = self.session('win1'), self.session('win2')
        first._set_backup_due(True)
        self.capturing(second)
        second.pause('移動できない', 'navigation_failed')  # 3分後に自動で再開する止まり方
        second._publish_window()
        self.assertIsNotNone(second._resume_at)
        with patch('site777_session.auto_backup', return_value='バックアップ済み') as backup:
            self.assertIsNone(first._backup_after_close())
            self.assertEqual(backup.call_count, 0)
        self.assertTrue(self.due())

    def test_an_idle_open_window_does_not_hold_the_write_but_blocks_the_parent_safety_net(self):
        first, idle = self.session('win1'), self.session('win2')
        first._set_backup_due(True)
        with patch('site777_session.auto_backup', return_value='バックアップ済み') as backup:
            self.assertIsNone(first._backup_after_close())
            self.assertEqual(backup.call_count, 1, '取り込みを始めていない窓は待たない')
        first._set_backup_due(True)
        self.assertFalse(site777_session.backup_left_due(self.root), '開いている窓が閉じるときに書く')
        idle._leave_windows()
        self.assertTrue(site777_session.backup_left_due(self.root))
        site777_session.clear_backup_due(self.root)
        self.assertFalse(site777_session.backup_left_due(self.root))

    def test_a_killed_window_left_as_capturing_is_ignored_and_its_file_removed(self):
        folder = self.root / site777_session.WINDOWS_FOLDER
        folder.mkdir()
        (folder / 'killed.json').write_text(json.dumps({'pid': os.getpid(), 'birth': '前のプロセス', 'capturing': True}),
                                            encoding='utf-8')
        (folder / 'broken.json').write_text('{', encoding='utf-8')
        first = self.session('win1')
        first._set_backup_due(True)
        with patch('site777_session.auto_backup', return_value='バックアップ済み') as backup:
            self.assertIsNone(first._backup_after_close())
            self.assertEqual(backup.call_count, 1)
        self.assertFalse((folder / 'killed.json').exists())

    def test_state_file_is_rewritten_only_when_capturing_changes_and_not_after_close(self):
        window = self.session('win1')
        path = window._window_state_path()
        self.assertFalse(json.loads(path.read_text(encoding='utf-8'))['capturing'])
        with patch.object(Session, '_write', wraps=Session._write) as write:
            state_writes = lambda: [c for c in write.call_args_list if c.args[0] == path]  # noqa: E731
            window._publish_window()
            self.assertEqual(state_writes(), [], '変わらなければ書かない')
            self.capturing(window)
            window._publish_window()
            self.assertEqual(len(state_writes()), 1)
        self.assertTrue(json.loads(path.read_text(encoding='utf-8'))['capturing'])
        window._leave_windows()
        window._publish_window()
        self.assertFalse(path.exists(), '閉じたあとの見張りの1回で書き直さない')

    def test_window_close_removes_the_state_file_even_when_the_backup_raises(self):
        window = self.session('win1')

        def broken():
            raise sqlite3.OperationalError('模擬失敗')
        window._backup_after_close = broken
        note = site777_browser.backup_after_close(window, self.root, window._log, window_id='win1')
        self.assertIn('バックアップに失敗', note)
        self.assertFalse(window._window_state_path().exists())


class ParentSafetyNetTests(unittest.TestCase):
    """最後の窓が書かずに終わった（強制終了など）とき、親画面が印を見て1回書く（app.py の site777_backup_note）。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def open_window(self):
        from tests.test_meruhen_review import app_functions
        env = dict(site777_process=[], site777_browser_command=lambda wid: (['python'], self.root),
                   subprocess=types.SimpleNamespace(Popen=Mock()), messagebox=Mock(), root=Mock(),
                   DATA_DIR=self.root, error_log=Mock(), logbox=Mock(), schedule_outputs=Mock(),
                   save_forward_after=Mock(), watch_capture_window=Mock())
        app_functions({'open_site777_browser'}, env)
        env['open_site777_browser']()
        return env, env['watch_capture_window'].call_args.kwargs['after_close']

    def test_due_mark_with_no_open_window_is_written_by_the_parent_once(self):
        env, after_close = self.open_window()
        site777_session.Session._write(self.root / BACKUP_DUE_NAME, {'due': True})
        after_close()
        env['schedule_outputs'].assert_called_once()
        kwargs = env['schedule_outputs'].call_args.kwargs
        self.assertTrue(kwargs['pscube'])
        kwargs['done'](types.SimpleNamespace(error=None, value={'notices': ['同期フォルダ未設定（本体の「バックアップ・同期」で指定）']}))
        self.assertTrue((self.root / BACKUP_DUE_NAME).is_file(), '同期先まで書けていなければ印を残す')
        kwargs['done'](types.SimpleNamespace(error=None, value={'notices': []}))
        self.assertFalse((self.root / BACKUP_DUE_NAME).is_file())

    def test_parent_does_not_write_while_a_window_is_open_or_after_a_reported_failure(self):
        env, after_close = self.open_window()
        site777_session.Session._write(self.root / BACKUP_DUE_NAME, {'due': True})
        window = Session(self.root, DiagnosticLog(self.root), now=lambda: NOW, window_id='open1')
        window._publish_window()
        after_close()
        env['schedule_outputs'].assert_not_called()
        window._leave_windows()
        # 窓が自分で書いて失敗したときは、その知らせをログ欄に出すだけ（親画面ですぐ書き直さない）。
        site777_browser.write_notice(site777_browser.notice_path(self.root, site777_browser.BACKUP_NOTE_NAME,
                                                                 self.last_window_id(env)), 'バックアップに失敗')
        after_close()
        env['schedule_outputs'].assert_not_called()
        self.assertIn('バックアップに失敗', env['logbox'].insert.call_args.args[1])

    @staticmethod
    def last_window_id(env):
        # site777_browser_command(window_id) に渡した窓ID（take_finished_message の引数と同じ）。
        take = env['watch_capture_window'].call_args.args[2]
        with patch('site777_browser.take_finished_message') as finished:
            take()
        return finished.call_args.args[1]


if __name__ == '__main__':
    unittest.main()
