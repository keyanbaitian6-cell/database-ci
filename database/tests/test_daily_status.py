"""PC本体画面の「日次学習」の1行と、5分ごとの確認が止まらないこと（2026-11-23）。

11/23 の夜は PC が起きていて、判定も「動かす」になるはずなのに日次学習が一度も始まらず、どこで止まったかの
記録も無かった。利用者「普通に取り込んだあと学習し候補を出してるかどうかを肉眼的にわかるようにしたい」。"""
from datetime import datetime
import json
import os
from pathlib import Path
import queue
import sys
import tempfile
import textwrap
import threading
import tkinter as tk
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import forward_validation  # noqa: E402
import daily_learning_runtime as runtime  # noqa: E402
from daily_learning import JST, Journal  # noqa: E402

NIGHT = datetime(2026, 11, 14, 0, 30, tzinfo=JST)     # 対象日は 11/14
TARGET = '2026-11-14'
APP = Path(__file__).resolve().parents[1] / 'app.py'


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in runtime.DB_FILES.values():
            (self.root / name).write_bytes(b'')
        self.touch('meruhen', minutes_ago=30)
        self.touch('pscube', minutes_ago=30)

    def touch(self, source, minutes_ago, now=NIGHT):
        stamp = now.timestamp() - minutes_ago * 60
        os.utime(self.root / runtime.DB_FILES[source], (stamp, stamp))

    def save(self, store, *, target=TARGET, saved_at='2026-11-14T00:28:41+09:00', racks=(1, 2, 3)):
        journal = Journal(self.root / 'daily-learning' / 'journal.sqlite3')
        try:
            journal.append('predictions', f'{target}|{store}',
                           {'target': target, 'saved_at': saved_at,
                            'groups': [{'name': 'M', 'selected': list(racks)}]})
            journal.db.commit()
        finally:
            journal.close()

    def status_doc(self, status, at='2026-11-14T00:20:00+09:00'):
        (self.root / runtime.FILE_NAME).write_text(json.dumps({'updated_at': at, 'status': status}, ensure_ascii=False),
                                                   encoding='utf-8')


class RunDueReasonTest(Folder):
    def reasons(self, now=NIGHT, last=None, **kwargs):
        got = []
        due, mark = runtime.run_due(self.root, now, last, reasons=got, **kwargs)
        self.assertEqual(len(got), 1, got)
        return due, mark, got[0]

    def test_each_decision_says_why(self):
        due, mark, why = self.reasons()
        self.assertTrue(due)
        self.assertEqual(why, 'メルヘン（長町南・幸町・ベガス名掛丁）・P-STATIONの原本で動かす')
        self.assertIn('前回と同じ原本', self.reasons(last=mark)[2])
        self.touch('pscube', minutes_ago=1)
        due, _, why = self.reasons(last=mark)
        self.assertFalse(due)
        self.assertIn('P-STATIONは書き込みから2分待ち', why)
        self.assertEqual(self.reasons(now=datetime(2026, 11, 14, 12, 0, tzinfo=JST))[2],
                         'メルヘン（長町南・幸町・ベガス名掛丁）・P-STATIONの原本で動かす')
        self.assertIn('取り込み画面が開いている間は待つ', self.reasons(skip_sources=('meruhen', 'pscube'))[2])

    def test_saved_everywhere_and_no_reasons_list_keeps_the_old_call(self):
        for store in runtime.STORES:
            self.save(store)
        self.assertEqual(self.reasons()[2], '全店の予測は保存済み')
        self.assertEqual(runtime.run_due(self.root, NIGHT, None), (False, None))


class NightStatusTest(Folder):
    def test_saved_store_shows_time_and_candidate_count_and_the_rest_wait(self):
        self.save('pscube:c740601:20', racks=(5, 6))
        self.status_doc('長町南：取り込み待ち（前日のデータがそろっていません）／幸町：取り込み中のため待機（書き込み終了後10分で保存します）')
        text, level = runtime.night_status(self.root, NIGHT)
        self.assertEqual(level, 'wait')
        self.assertTrue(text.startswith('日次学習（11/14の予測）：'), text)
        self.assertIn('長町南 取り込み待ち', text)
        self.assertIn('幸町 取り込み中のため待機', text)
        self.assertIn('P-STATION 保存済み 00:28（候補2台）', text)

    def test_all_saved_is_ok_and_failure_is_error(self):
        for store in runtime.STORES:
            self.save(store)
        self.assertEqual(runtime.night_status(self.root, NIGHT)[1], 'ok')
        other = Folder('setUp')
        other.setUp()
        self.addCleanup(other.tmp.cleanup)
        other.status_doc('長町南：処理失敗（RuntimeError）／幸町：取り込み待ち')
        text, level = runtime.night_status(other.root, NIGHT)
        self.assertEqual(level, 'error')
        self.assertIn('長町南 処理失敗', text)

    def test_after_eight_unsaved_is_still_waiting_and_full_save_is_ok(self):
        noon = datetime(2026, 11, 14, 12, 0, tzinfo=JST)
        text, level = runtime.night_status(self.root, noon)
        self.assertEqual(level, 'wait', '8時締切撤廃により日中も保存待ち')
        self.assertNotIn('8時で締切', text)
        self.assertIn('長町南 まだ', text)
        for store in runtime.STORES:
            self.save(store)
        self.assertEqual(runtime.night_status(self.root, noon)[1], 'ok')

    def test_an_old_status_from_another_night_is_not_reused(self):
        self.status_doc('長町南：処理失敗', at='2026-11-13T00:20:00+09:00')
        text, level = runtime.night_status(self.root, NIGHT)
        self.assertEqual(level, 'wait')
        self.assertIn('長町南 まだ', text)

    def test_status_only_opens_the_predictions_table(self):
        source = Path(runtime.__file__).read_text(encoding='utf-8')
        body = source[source.index('def night_status'):source.index('def method_signature')]
        self.assertIn("journal.get('predictions'", body)
        for table in ('outcomes', 'decisions'):
            self.assertNotIn(table, body, '成績の表は開かない')


class FakeRoot:
    def __init__(self):
        self.after_calls = []

    def after(self, ms, func):
        self.after_calls.append((ms, func))


class FakeLabel:
    def __init__(self):
        self.text, self.background = '', ''

    def configure(self, text=None, background=None):
        self.text, self.background = text, background


class FakeErrors:
    def __init__(self):
        self.records = []

    def record(self, directory, where, error, **kwargs):
        self.records.append((where, type(error).__name__))


class FakeWorker:
    def __init__(self):
        self.results = queue.Queue()
        self.running = False
        self.starts = []

    def start(self, **kwargs):
        self.starts.append(kwargs)
        return True


def tick_functions(data_dir, *, check_pending_forward):
    """app.py の main() の中の daily_tick まわりを取り出し、偽の画面・部品で動かす。"""
    source = APP.read_text(encoding='utf-8')
    start = source.index('    daily_tick_note = [None, None]')
    end = source.index('    def daily_on_start')
    code = textwrap.dedent(source[start:end])
    # 大域の名前（tk・datetime・threading など）は app.py のものをそのまま使う。試験の側で足すと、app.py の
    # 読み込み忘れ（11/23 の threading）を隠してしまう。
    import app
    env = dict(vars(app))
    env.update({
        'closing': [False], 'root': FakeRoot(), 'error_log': FakeErrors(), 'DATA_DIR': Path(data_dir),
        'daily_worker': FakeWorker(), 'daily_last': [None], 'sync_retry_running': [False],
        'told': [], 'daily_status': FakeLabel(), 'check_pending_forward': check_pending_forward,
        'open_sources': lambda: (), 'capture_tracker': forward_validation.CaptureWindowTracker(),
    })
    env['tell'] = env['told'].append
    exec(code, env)  # noqa: S102 - 試験用にアプリの関数を取り出すだけ
    return env


class DailyTickTest(Folder):
    def run_log(self):
        path = self.root / 'daily-learning' / runtime.TRACE_NAME
        return path.read_text(encoding='utf-8').splitlines() if path.exists() else []

    def test_an_exception_inside_the_check_still_books_the_next_check_and_is_recorded(self):
        def broken():
            raise RuntimeError('壊れた')
        env = tick_functions(self.root, check_pending_forward=broken)
        env['daily_tick']()
        self.assertEqual([ms for ms, _ in env['root'].after_calls], [60_000], '例外でも次の1分を予約する')
        self.assertIs(env['root'].after_calls[0][1], env['daily_tick'])
        self.assertIn(('daily.tick', 'RuntimeError'), env['error_log'].records)
        self.assertIn('定期確認でエラー（RuntimeError。errors.log）', env['daily_status'].text)
        self.assertIn('最後の確認', env['daily_status'].text)

    def test_the_decision_is_written_once_until_it_changes_and_the_screen_shows_the_night(self):
        env = tick_functions(self.root, check_pending_forward=lambda: None)
        for store in runtime.STORES:
            self.save(store, target=runtime.prediction_target(datetime.now(JST)) or TARGET)
        env['daily_tick']()
        env['daily_tick']()
        notes = [line for line in self.run_log() if '定期確認：' in line]
        self.assertEqual(len(notes), 1, notes)
        self.assertIn('待ちます', notes[0])
        self.assertEqual(len(env['root'].after_calls), 2)
        self.assertIn('日次学習', env['daily_status'].text)
        self.assertEqual(env['daily_worker'].starts, [])

    def test_the_screen_names_the_window_that_holds_the_learning(self):
        # 2026-12-24：1つだけ開いた窓が朝まで残り、3店の学習が何を待っているのか画面に出ていなかった。
        env = tick_functions(self.root, check_pending_forward=lambda: None)
        env['open_sources'] = lambda: ('meruhen',)
        entry = env['capture_tracker'].add(object(), 'メルヘン')
        env['refresh_daily_status']()
        self.assertIn('／待っている窓：メルヘン（', env['daily_status'].text)
        env['capture_tracker'].remove(entry)
        env['refresh_daily_status']()
        self.assertNotIn('待っている窓', env['daily_status'].text)
        self.assertEqual(env['error_log'].records, [])

    def test_closing_stops_the_loop(self):
        env = tick_functions(self.root, check_pending_forward=lambda: None)
        env['closing'][0] = True
        env['daily_tick']()
        self.assertEqual(env['root'].after_calls, [])

    def test_periodic_check_does_not_mark_a_busy_source_and_retries_when_it_is_idle(self):
        env = tick_functions(self.root, check_pending_forward=lambda: None)
        active = [('meruhen',)]
        env['open_sources'] = lambda: active[0]
        with patch.object(runtime, 'unsaved_stores', return_value=[runtime.STORES[0], runtime.STORES[1]]), \
                patch.object(runtime, '_source_stamp', return_value=('印', None)):
            env['daily_tick']()
            self.assertIsNone(env['daily_last'][0])
            self.assertEqual(env['daily_worker'].starts, [])
            active[0] = ()
            env['daily_tick']()
        self.assertEqual(env['daily_worker'].starts, [{'quiet': runtime.QUIET_SECONDS, 'skip_sources': ()}])

    def test_finished_results_reach_the_screen_within_the_short_poll(self):
        env = tick_functions(self.root, check_pending_forward=lambda: None)
        env['daily_worker'].results.put('P-STATION：11/14の事前予測を固定保存しました')
        env['daily_results_poll']()
        self.assertEqual(env['told'], ['P-STATION：11/14の事前予測を固定保存しました\n'])
        self.assertEqual(env['root'].after_calls[-1][0], 10_000)
        self.assertIn('日次学習', env['daily_status'].text)


def worker_class():
    """app.py の main() の中の QuietDailyWorker を、app.py の大域の名前のまま取り出す。"""
    import app
    source = APP.read_text(encoding='utf-8')
    start = source.index('    class QuietDailyWorker')
    end = source.index('    daily_worker = QuietDailyWorker(DATA_DIR)')
    env = dict(vars(app))
    exec(textwrap.dedent(source[start:end]), env)  # noqa: S102 - 試験用にアプリのクラスを取り出すだけ
    return env['QuietDailyWorker'], env


class QuietDailyWorkerTest(Folder):
    """11/23 の夜：app.py に import threading が無く、start() が NameError で落ちて running が True のまま残った。"""

    def test_start_really_runs_in_the_background_and_clears_the_running_mark(self):
        from unittest.mock import patch
        Worker, _ = worker_class()
        release, calls = threading.Event(), []

        def fake_run(data_dir, **kwargs):
            calls.append(kwargs)
            release.wait(5)
            return {'status': 'P-STATION：固定保存しました'}

        worker = Worker(self.root)
        with patch.object(runtime, 'run', side_effect=fake_run):
            self.assertTrue(worker.start(quiet=600))
            self.assertFalse(worker.start(), '実行中の依頼は後回し')
            release.set()
            worker.thread.join(5)
            self.assertFalse(worker.thread.is_alive())
        self.assertEqual(len(calls), 2, '後回しにした分を、終わったあとに1回やり直す')
        self.assertEqual(calls[0]['quiet'], 600)
        self.assertFalse(worker.running)
        self.assertEqual(worker.results.get_nowait(), 'P-STATION：固定保存しました')
        log = (self.root / 'daily-learning' / runtime.TRACE_NAME).read_text(encoding='utf-8')
        self.assertIn('依頼を受けました（実行中のため、終わったあとにもう一度動かします）', log)

    def test_a_failed_thread_start_does_not_leave_the_running_mark(self):
        Worker, env = worker_class()

        class Broken:
            @staticmethod
            def Thread(*args, **kwargs):
                raise RuntimeError('立ち上げられない')

        env['threading'] = Broken
        worker = Worker(self.root)
        with self.assertRaises(RuntimeError):
            worker.start()
        self.assertFalse(worker.running, '印が残ると、その後の依頼がすべて後回しになる')
        env['threading'] = threading
        from unittest.mock import patch
        with patch.object(runtime, 'run', return_value={'status': 'ok'}):
            self.assertTrue(worker.start(), '次の依頼はふつうに動く')
            worker.thread.join(5)
        self.assertFalse(worker.running)


class AppWiringTest(unittest.TestCase):
    def test_app_start_close_and_deferral_are_written_to_the_run_log(self):
        source = APP.read_text(encoding='utf-8')
        # 起動時の版は1回だけ読んで run.log と古い版の知らせで同じ値を使う（2026-12-05、担当5）。
        self.assertIn('started_version = source_version()', source)
        self.assertIn("trace(DATA_DIR, f'PCアプリを起動しました（版 {started_version}）')", source)
        self.assertIn("trace(DATA_DIR, 'PCアプリを閉じます')", source)
        self.assertIn("trace(self.data_dir, '依頼を受けました（実行中のため、終わったあとにもう一度動かします）')", source)
        self.assertIn('root.after(10_000, daily_results_poll)', source)
        self.assertIn("daily_status.pack(side='left', fill='x', expand=True)", source)
        self.assertIn("ttk.Button(daily_bar, text='今すぐ日次学習')", source)
        self.assertIn('root.after(5_000, daily_on_start)', source)
        self.assertIn('root.after(10_000, daily_tick)', source)

    def test_source_version_reads_the_branch_head_without_git(self):
        import app
        with tempfile.TemporaryDirectory() as name:
            top = Path(name)
            (top / '.git' / 'refs' / 'heads').mkdir(parents=True)
            (top / '.git' / 'HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
            (top / '.git' / 'refs' / 'heads' / 'main').write_text('abcdef1234567\n', encoding='utf-8')
            self.assertEqual(app.source_version(top / 'database'), 'abcdef1')
            (top / '.git' / 'refs' / 'heads' / 'main').unlink()
            (top / '.git' / 'packed-refs').write_text('# pack\n1234567890abc refs/heads/main\n', encoding='utf-8')
            self.assertEqual(app.source_version(top / 'database'), '1234567')
        self.assertEqual(app.source_version(Path(tempfile.gettempdir()) / 'no-such' / 'database'), '不明')


if __name__ == '__main__':
    unittest.main()
