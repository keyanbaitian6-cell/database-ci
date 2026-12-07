"""イベント別候補を手で動かすとき（run_event_learning.cmd）の安全策（2026-12-05）。

以前は event_learning.main が skip_sources を渡さず、排他も同じプロセスの中だけだった。PCアプリの取り込み中・
日次学習中にバッチを押すと、取り込み途中の店でも計算し、PCアプリと同時に state.sqlite3・候補ファイルへ書けた。
"""
import gc
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import event_candidates
import event_learning
import process_lock

HERE = Path(process_lock.__file__).resolve().parent

HOLD_SCRIPT = (
    'import sys\n'
    'sys.path.insert(0, sys.argv[1])\n'
    'import process_lock\n'
    'print("ready" if process_lock.hold_app(sys.argv[2]) else "busy", flush=True)\n'
    'sys.stdin.readline()\n'
)


class ProcessLockTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name) / 'data'

    def tearDown(self):
        process_lock.release_app(self.data)
        self._tmp.cleanup()

    def test_another_process_holding_the_app_lock_is_seen_until_it_exits(self):
        self.assertFalse(process_lock.app_running(self.data))
        child = subprocess.Popen([sys.executable, '-c', HOLD_SCRIPT, str(HERE), str(self.data)],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(), 'ready')
            self.assertTrue(process_lock.app_running(self.data))
            # 2つ目のPCアプリは鍵を取れず、何もしない
            self.assertFalse(process_lock.hold_app(self.data))
        finally:
            child.stdin.close()
            child.wait(timeout=20)
            child.stdout.close()
        # 落ちた・閉じたプロセスの鍵は残らない
        self.assertFalse(process_lock.app_running(self.data))

    def test_hold_app_is_kept_once_per_process_and_released_on_close(self):
        self.assertTrue(process_lock.hold_app(self.data))
        self.assertTrue(process_lock.hold_app(self.data))
        self.assertTrue(process_lock.app_running(self.data))
        process_lock.release_app(self.data)
        self.assertFalse(process_lock.app_running(self.data))
        process_lock.release_app(self.data)  # 2回目は何もしない

    def test_held_waits_for_the_other_owner_and_reports_the_wait_once(self):
        path = self.data / 'x.lock'
        waits = []
        taken = threading.Event()
        release = threading.Event()

        def other():
            with process_lock.held(path, 5):
                taken.set()
                release.wait(5)

        thread = threading.Thread(target=other)
        thread.start()
        try:
            self.assertTrue(taken.wait(5))
            threading.Timer(0.5, release.set).start()
            started = time.monotonic()
            with process_lock.held(path, 5, on_wait=lambda: waits.append(1)):
                elapsed = time.monotonic() - started
        finally:
            release.set()
            thread.join(5)
        self.assertEqual(waits, [1])
        self.assertGreaterEqual(elapsed, 0.3)

    def test_held_gives_up_after_the_timeout(self):
        path = self.data / 'x.lock'
        with process_lock.held(path, 1):
            with self.assertRaises(TimeoutError):
                with process_lock.held(path, 0.3):
                    self.fail('鍵を持っている間に入った')


class RunTakesTheCrossProcessTurnTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name) / 'data'
        self.data.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def test_run_does_not_compute_while_another_process_writes(self):
        with patch.object(event_candidates, 'RUN_WAIT_SECONDS', 0.3), \
             patch.object(event_candidates, '_run_locked') as compute:
            with process_lock.held(self.data / event_candidates.RUN_LOCK_NAME, 1):
                with self.assertRaises(TimeoutError):
                    event_candidates.run(self.data, sync=False)
        compute.assert_not_called()

    def test_run_waits_for_the_other_writer_then_computes(self):
        waits = []
        release = threading.Event()
        taken = threading.Event()

        def other():
            with process_lock.held(self.data / event_candidates.RUN_LOCK_NAME, 5):
                taken.set()
                release.wait(5)

        thread = threading.Thread(target=other)
        thread.start()
        try:
            self.assertTrue(taken.wait(5))
            threading.Timer(0.4, release.set).start()
            with patch.object(event_candidates, '_run_locked', return_value={'days': 2, 'synced': False}) as compute:
                result = event_candidates.run(self.data, sync=False, on_wait=lambda: waits.append(1))
        finally:
            release.set()
            thread.join(5)
        self.assertEqual(result, {'days': 2, 'synced': False})
        compute.assert_called_once()
        self.assertEqual(waits, [1])

    def test_sync_existing_also_waits_for_the_other_writer(self):
        with patch.object(event_candidates, 'RUN_WAIT_SECONDS', 0.3), \
             patch.object(event_candidates, '_read_local') as read_local:
            with process_lock.held(self.data / event_candidates.RUN_LOCK_NAME, 1):
                with self.assertRaises(TimeoutError):
                    event_candidates.sync_existing(self.data)
        read_local.assert_not_called()


class RunManualTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name) / 'data'
        self.data.mkdir()
        self.lines = []

    def tearDown(self):
        self._tmp.cleanup()

    def _manual(self):
        with patch.object(event_candidates, 'run', return_value={'days': 2, 'synced': True}) as run:
            result = event_candidates.run_manual(self.data, sync=True, out=self.lines.append)
        return result, run

    def _site777_window(self, name, birth):
        folder = self.data / 'site777-windows'
        folder.mkdir(exist_ok=True)
        path = folder / f'{name}.json'
        path.write_text(json.dumps({'pid': os.getpid(), 'birth': birth, 'capturing': True}), encoding='utf-8')
        return path

    def test_leaves_the_work_to_the_pc_app_while_it_runs(self):
        with process_lock.held(self.data / process_lock.APP_LOCK_NAME, 1):
            result, run = self._manual()
        self.assertIsNone(result)
        run.assert_not_called()
        self.assertIn('PCアプリが起動中', self.lines[0])
        self.assertIn('共有用ファイルを更新', self.lines[0])

    def test_computes_every_store_when_nothing_is_capturing(self):
        result, run = self._manual()
        self.assertEqual(result, {'days': 2, 'synced': True})
        run.assert_called_once()
        self.assertEqual(run.call_args.kwargs['skip_sources'], ())
        self.assertTrue(run.call_args.kwargs['sync'])
        self.assertEqual(self.lines, [])

    def test_skips_pstation_while_a_site777_window_is_open(self):
        from meruhen_bulk_registry import process_birth
        self._site777_window('w1', process_birth(os.getpid()))
        result, run = self._manual()
        self.assertEqual(run.call_args.kwargs['skip_sources'], ('pscube',))
        self.assertIn('P-STATION', self.lines[0])
        self.assertIn('前回の候補を残します', self.lines[0])

    def test_a_closed_site777_window_left_behind_does_not_skip(self):
        stale = self._site777_window('gone', 'not-this-process')
        result, run = self._manual()
        self.assertEqual(run.call_args.kwargs['skip_sources'], ())
        self.assertFalse(stale.exists())

    def test_skips_meruhen_while_the_bulk_capture_is_active(self):
        from meruhen_bulk_registry import BulkRegistry
        with patch.object(BulkRegistry, 'has_active_capture', return_value=True):
            result, run = self._manual()
        self.assertEqual(run.call_args.kwargs['skip_sources'], ('meruhen',))
        self.assertIn('メルヘン', self.lines[0])

    def test_an_unreadable_bulk_registry_counts_as_capturing(self):
        from meruhen_bulk_registry import BulkRegistry
        with patch.object(BulkRegistry, 'has_active_capture', side_effect=sqlite3.OperationalError('locked')):
            result, run = self._manual()
        self.assertEqual(run.call_args.kwargs['skip_sources'], ('meruhen',))

    def test_the_bulk_registry_is_only_read(self):
        event_candidates.open_capture_sources(self.data)
        self.assertFalse((self.data / 'meruhen-bulk').exists())

    def test_both_command_lines_go_through_run_manual(self):
        for module, done in ((event_learning, 'イベント学習と候補書き出しが完了'),
                             (event_candidates, 'イベント別候補を書き出しました')):
            for value, printed in ((None, False), ({'days': 2, 'synced': False}, True)):
                with self.subTest(module=module.__name__, computed=printed):
                    out = io.StringIO()
                    with patch.object(sys, 'argv', ['x', '--data-dir', str(self.data), '--no-sync']), \
                         patch.object(event_candidates, 'run_manual', return_value=value) as manual, \
                         patch.object(event_candidates, 'run') as run, redirect_stdout(out):
                        self.assertEqual(module.main(), 0)
                    manual.assert_called_once()
                    self.assertFalse(manual.call_args.kwargs['sync'])
                    run.assert_not_called()
                    self.assertEqual(done in out.getvalue(), printed)


class AppHoldsThePresenceLockTests(unittest.TestCase):
    def tearDown(self):
        gc.collect()  # Tcl_AsyncDelete 対策：破棄した Tk を別スレッドの GC へ持ち越さない

    def test_the_pc_app_holds_the_lock_only_while_it_runs(self):
        import tkinter as tk
        import app
        from core import Store, save_settings
        with tempfile.TemporaryDirectory() as folder:
            root_path = Path(folder)
            data = root_path / 'data'
            Store(data / 'database.sqlite3').close()
            save_settings(data, auto_sync_on_start=False, sync_dir='')
            original_tk = tk.Tk
            roots, seen = [], []

            def make_root():
                root = original_tk()
                roots.append(root)
                root.withdraw()
                root.mainloop = lambda: seen.append(process_lock.app_running(data))
                return root

            try:
                with patch.object(app, 'ROOT', root_path), patch.object(app, 'DATA_DIR', data), \
                     patch('daily_learning_runtime.run_due', return_value=(False, None)), \
                     patch.object(app.tk, 'Tk', make_root):
                    app.main()
            finally:
                for root in roots:
                    root.destroy()
            self.assertEqual(seen, [True])
            # 閉じたら手放す（次に手で動かすバッチが計算できる。一時フォルダも消せる）
            self.assertFalse(process_lock.app_running(data))


if __name__ == '__main__':
    unittest.main()


class SecondAppInstanceTests(unittest.TestCase):
    """2026-12-07 洗い出し#3：PCアプリが2つ同時に動いていた（7:15 と 16:32）。2つ目は知らせて開かない。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data = Path(self._tmp.name) / 'data'

    def tearDown(self):
        process_lock.release_app(self.data)
        self._tmp.cleanup()

    def test_second_app_tells_and_opens_no_window_while_another_app_holds_the_lock(self):
        import app
        from unittest import mock
        child = subprocess.Popen([sys.executable, '-c', HOLD_SCRIPT, str(HERE), str(self.data)],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(), 'ready')
            with mock.patch.object(app, 'DATA_DIR', self.data), \
                    mock.patch.object(app, 'tell_already_running') as told, \
                    mock.patch.object(app, '_main_window') as window:
                app.main()
            told.assert_called_once_with()
            window.assert_not_called()
        finally:
            child.stdin.close()
            child.wait(timeout=20)
            child.stdout.close()

    def test_first_app_opens_and_releases_the_lock_even_if_building_the_window_fails(self):
        import app
        from unittest import mock
        with mock.patch.object(app, 'DATA_DIR', self.data), \
                mock.patch.object(app, 'tell_already_running') as told, \
                mock.patch.object(app, '_main_window', side_effect=RuntimeError('模擬')):
            with self.assertRaises(RuntimeError):
                app.main()
        told.assert_not_called()
        self.assertFalse(process_lock.app_running(self.data))
