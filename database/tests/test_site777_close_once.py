"""2026-12-03 レビュー指摘3：サイトセブンの窓を3〜4つ使うと、閉じるたびにバックアップと Google への書き出しを
窓の数だけ繰り返していた（12/1〜12/3 の3晩、1晩41〜56秒）。ほかの窓がまだ取り込み中なら書かずに印だけ残し、
最後に閉じる窓が1回だけ書く。自動で再開しない止まり方（対象外への移動・停止ボタン）の窓は待たない。
譲られた窓が閉じずに止まったら、その場で引き受けて書く。同時に閉じた窓は順番の鍵と保存の通し番号で1回にする。
実サイト・実データは使わない（一時フォルダと試験用のDBだけ）。"""
from contextlib import contextmanager
from datetime import datetime
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import Mock, patch

import site777_browser
import site777_session
from pscube_import import PscubeStore
from site777_browser import DiagnosticLog
from site777_session import BACKUP_DUE_NAME, BACKUP_HANDOVER_NAME, Session

NOW = datetime.fromisoformat('2026-11-07T10:00:00+09:00')  # test_site777_session と同じ時刻（11/6 は確定済み）


class Site777WindowsBase(unittest.TestCase):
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

    def handed_over(self):
        return (self.root / BACKUP_HANDOVER_NAME).is_file()

    def log(self, kind):
        path = self.root / 'logs' / 'site777-browser.log'
        rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()] if path.exists() else []
        return [row for row in rows if row['kind'] == kind]

    def capturing(self, window):
        window.configure(True, '2026-11-06')
        window._publish_window()

    @contextmanager
    def backups(self, delay=0.0):
        def write(store, path):
            time.sleep(delay)
            return 'バックアップ済み'
        with patch('site777_session.auto_backup', side_effect=write) as backup:
            yield backup


class CloseOnceTests(Site777WindowsBase):
    def test_first_window_defers_while_another_captures_and_the_last_writes_once(self):
        first, second = self.session('win1'), self.session('win2')
        first._mark_saved()  # 1機種保存した（_finish と同じ）
        self.capturing(second)
        with self.backups() as backup:
            self.assertIsNone(first._backup_after_close())
            self.assertEqual(backup.call_count, 0, 'ほかの窓が取り込み中なら書かない')
            self.assertTrue(self.due(), '最後の窓（または親画面）が書くよう印を残す')
            self.assertTrue(self.handed_over())
            self.assertFalse(first._window_state_path().exists(), '閉じた窓は開いている窓に数えない')
            self.assertEqual(self.log('backup_deferred')[-1]['windows'], 1)
            self.assertIsNone(second._backup_after_close())
            self.assertEqual(backup.call_count, 1, '最後に閉じる窓が1回だけ書く')
        self.assertFalse(self.due())
        self.assertFalse(self.handed_over())
        self.assertEqual(site777_session.open_windows(self.root), {})

    def test_a_window_stopped_without_auto_resume_does_not_hold_the_write(self):
        for reason in ('navigation_blocked', 'user_stop'):
            with self.subTest(reason=reason):
                first, second = self.session(f'a-{reason}'), self.session(f'b-{reason}')
                first._mark_saved()
                self.capturing(second)
                second.pause('止めた', reason)
                second._publish_window()
                self.assertFalse(second._capturing())
                with self.backups() as backup:
                    self.assertIsNone(first._backup_after_close())
                    self.assertEqual(backup.call_count, 1)
                second._leave_windows()

    def test_a_window_waiting_for_the_three_minute_resume_still_counts_as_capturing(self):
        first, second = self.session('win1'), self.session('win2')
        first._mark_saved()
        self.capturing(second)
        second.pause('移動できない', 'navigation_failed')  # 3分後に自動で再開する止まり方
        self.assertFalse(second._publish_window(), '再開待ちは「止まった」に数えない')
        self.assertIsNotNone(second._resume_at)
        with self.backups() as backup:
            self.assertIsNone(first._backup_after_close())
            self.assertEqual(backup.call_count, 0)
        self.assertTrue(self.due())

    def test_two_windows_closing_at_the_same_moment_write_once(self):
        # 2窓がまったく同時に閉じても、順番の鍵で1つずつ判断し、先の窓の書き出しに入った保存はあとの窓が書かない。
        windows = [self.session('win1'), self.session('win2')]
        for window in windows:
            window._mark_saved()
        gate = threading.Barrier(2)
        results = []

        def close(window):
            gate.wait(timeout=5)
            results.append(window._backup_after_close())

        with self.backups(delay=0.3) as backup:
            threads = [threading.Thread(target=close, args=(window,)) for window in windows]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=30)
            self.assertEqual(backup.call_count, 1)
        self.assertEqual(results, [None, None])
        self.assertFalse(self.due())

    def test_a_save_made_while_another_window_was_writing_is_still_written(self):
        writer, saver = self.session('win1'), self.session('win2')
        writer._mark_saved()
        before = site777_session.current_save_serial(self.root)
        saver._mark_saved()  # 書き出しの写しを取ったあとの保存
        site777_session.finish_backup(self.root, before)  # 先の窓の書き出しが終わり、印を消した
        self.assertFalse(self.due())
        with self.backups() as backup:
            self.assertIsNone(saver._backup_after_close())
            self.assertEqual(backup.call_count, 1, '印が消えていても、自分の保存が入っていなければ書く')
            self.assertIsNone(writer._backup_after_close())
            self.assertEqual(backup.call_count, 1, '自分の保存がもう入っていれば書かない')

    def test_save_serial_never_falls_back_below_the_written_serial(self):
        for _ in range(3):
            site777_session.next_save_serial(self.root)
        site777_session.finish_backup(self.root, 3)
        (self.root / site777_session.SAVE_SERIAL_NAME).unlink()
        self.assertEqual(site777_session.next_save_serial(self.root), 4)

    def test_waiting_too_long_for_the_turn_still_writes(self):
        window = self.session('win1')
        window._mark_saved()
        real_lock = site777_session._file_lock

        @contextmanager
        def busy(folder, name, thread_lock, timeout=site777_session.DB_WAIT):
            if name == site777_session.BACKUP_LOCK_NAME:
                raise OSError('順番待ちの模擬')
            with real_lock(folder, name, thread_lock, timeout=timeout):
                yield

        with patch('site777_session._file_lock', busy), self.backups() as backup:
            self.assertIsNone(window._backup_after_close())
            self.assertEqual(backup.call_count, 1, '書き漏らさない方を取る')
        self.assertEqual(len(self.log('backup_lock_timeout')), 1)

    def test_a_killed_window_left_as_capturing_is_ignored_and_its_file_removed(self):
        folder = self.root / site777_session.WINDOWS_FOLDER
        folder.mkdir()
        (folder / 'killed.json').write_text(json.dumps({'pid': os.getpid(), 'birth': '前のプロセス', 'capturing': True}),
                                            encoding='utf-8')
        (folder / 'broken.json').write_text('{', encoding='utf-8')
        first = self.session('win1')
        first._mark_saved()
        with self.backups() as backup:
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
        window.pause('止めた', 'user_stop')
        self.assertTrue(window._publish_window(), '取り込み中から止まったことを知らせる')
        self.assertFalse(window._publish_window())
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


class HandoverTests(Site777WindowsBase):
    """譲られた窓が閉じずに止まったまま開いていると、その窓を閉じるまで書き出しが遅れていた。"""

    def test_window_that_stops_after_being_handed_the_write_writes_at_once_and_not_again_at_close(self):
        first, second = self.session('win1'), self.session('win2')
        first._mark_saved()
        self.capturing(second)
        second._mark_saved()
        with self.backups() as backup:
            first._backup_after_close()
            self.assertEqual(backup.call_count, 0)
            second.pause('止めた', 'user_stop')
            self.assertTrue(second._publish_window())
            self.assertIsNone(second._backup_if_handed_over())
            self.assertEqual(backup.call_count, 1, '止まった窓が譲られた書き出しを引き受ける')
            self.assertFalse(self.due())
            self.assertFalse(self.handed_over())
            self.assertEqual(self.log('backup_handed_over')[-1]['ok'], True)
            self.assertIsNone(second._backup_after_close())
            self.assertEqual(backup.call_count, 1, '保存が増えていなければ閉じたときに書き直さない')

    def test_a_single_window_stopped_by_the_user_still_writes_only_when_closed(self):
        window = self.session('win1')
        self.capturing(window)
        window._mark_saved()
        with self.backups() as backup:
            window.pause('止めた', 'user_stop')
            self.assertTrue(window._publish_window())
            self.assertIsNone(window._backup_if_handed_over())
            self.assertEqual(backup.call_count, 0, '譲られていなければ、今までどおり閉じたときに1回')
            window._backup_after_close()
            self.assertEqual(backup.call_count, 1)

    def test_stopped_window_does_not_write_while_a_third_window_still_captures(self):
        first, second, third = self.session('win1'), self.session('win2'), self.session('win3')
        first._mark_saved()
        self.capturing(second)
        self.capturing(third)
        with self.backups() as backup:
            first._backup_after_close()
            second.pause('止めた', 'user_stop')
            second._publish_window()
            self.assertIsNone(second._backup_if_handed_over())
            self.assertEqual(backup.call_count, 0, 'まだ取り込み中の窓が書く')
            third._backup_after_close()
            self.assertEqual(backup.call_count, 1)

    def test_a_window_that_finished_its_run_leaves_the_write_to_its_own_close(self):
        first, second = self.session('win1'), self.session('win2')
        first._mark_saved()
        self.capturing(second)
        with self.backups() as backup:
            first._backup_after_close()
            second.configure(False)
            second._completed = '全件完了'  # 最後の日まで済んだ（このあと close_when_finished が窓を閉じる）
            self.assertTrue(second._publish_window())
            self.assertIsNone(second._backup_if_handed_over())
            self.assertEqual(backup.call_count, 0)
            second._backup_after_close()
            self.assertEqual(backup.call_count, 1)

    def test_window_loop_calls_the_handover_only_when_capturing_stops(self):
        source = Path(site777_browser.__file__).read_text(encoding='utf-8')
        start = source.index('    def publish():')
        publish = source[start:source.index('\n    publish()\n', start)]
        self.assertIn('stopped = session._publish_window()', publish)
        self.assertIn('if stopped:', publish)
        self.assertIn('session._backup_if_handed_over()', publish)


class ParentSafetyNetTests(Site777WindowsBase):
    """書くはずの窓が書かずに終わった（強制終了など）とき、親画面が印を見て1回書く（app.py の site777_backup_note）。"""

    def open_window(self):
        from tests.test_meruhen_review import app_functions
        env = dict(site777_process=[], site777_browser_command=lambda wid: (['python'], self.root),
                   subprocess=types.SimpleNamespace(Popen=Mock()), messagebox=Mock(), root=Mock(),
                   DATA_DIR=self.root, error_log=Mock(), logbox=Mock(), schedule_outputs=Mock(),
                   save_forward_after=Mock(), watch_capture_window=Mock())
        app_functions({'open_site777_browser'}, env)
        env['open_site777_browser']()
        return env, env['watch_capture_window'].call_args.kwargs['after_close']

    def test_due_mark_with_no_capturing_window_is_written_by_the_parent_once(self):
        env, after_close = self.open_window()
        saver = self.session('killed')
        saver._mark_saved()
        saver._leave_windows()  # 書かずに終わった窓
        idle = self.session('idle')  # 取り込みを始めていない窓は開いていてよい
        after_close()
        env['schedule_outputs'].assert_called_once()
        kwargs = env['schedule_outputs'].call_args.kwargs
        self.assertTrue(kwargs['pscube'])
        kwargs['done'](types.SimpleNamespace(error=None, value={'notices': ['同期フォルダ未設定（本体の「バックアップ・同期」で指定）']}))
        self.assertTrue(self.due(), '同期先まで書けていなければ印を残す')
        kwargs['done'](types.SimpleNamespace(error=None, value={'notices': []}))
        self.assertFalse(self.due())
        self.assertTrue(saver._saves_written(), '親画面の書き出しに入った保存は、窓がもう書かない')
        with self.backups() as backup:
            self.assertIsNone(idle._backup_after_close())
            self.assertEqual(backup.call_count, 0)

    def test_parent_does_not_write_while_a_window_captures_or_after_a_reported_failure(self):
        env, after_close = self.open_window()
        site777_session.Session._write(self.root / BACKUP_DUE_NAME, {'due': True})
        window = self.session('open1')
        self.capturing(window)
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
