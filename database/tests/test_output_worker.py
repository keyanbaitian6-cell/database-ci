import json
import threading
import time
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from core import Store
from output_worker import OutputWorker, refresh_outputs


class OutputWorkerTests(unittest.TestCase):
    def test_light_refresh_keeps_large_files_and_logs_only_what_it_wrote(self):
        from contextlib import closing
        from core import (AUTO_BACKUP_NAME, RECENT_BACKUP_NAME, VIEWER_STORE_FILE_NAMES, backup_from_snapshot,
                          list_snapshots, save_settings)
        from event_history_data import FILE_NAME as HISTORY_NAME
        from output_log import FILE_NAME

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data, sync = root / 'data', root / 'sync'
            db = data / 'database.sqlite3'
            sync.mkdir()
            save_settings(data, sync_dir=str(sync))
            with closing(Store(db)) as store:
                row = dict(store='saiwaichou', kind_code=21, day='2026-12-03', machine='試験', rack=537,
                           games=3000, bb=10, rb=5)
                store.save([row])
                backup_from_snapshot(db, data)
                full = sync / AUTO_BACKUP_NAME
                dated = list_snapshots(data)[0][1]
                before = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in (full, dated)}
                store.save([dict(row, rack=538)])
                refresh_outputs(db, data, root / 'reports', backup=True, full=False, reasons=('人間認証待ち',))

            for path, original in before.items():
                self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), original)
            for filename in (RECENT_BACKUP_NAME, VIEWER_STORE_FILE_NAMES['saiwaichou']):
                rows = json.loads((sync / filename).read_text(encoding='utf-8'))['records']
                self.assertEqual({row['rack'] for row in rows}, {537, 538})
            closed, light = [json.loads(line) for line in (data / FILE_NAME).read_text(encoding='utf-8').splitlines()]
            self.assertEqual(closed['reasons'], ['取り込み窓を閉じたあと'])
            self.assertEqual(closed['stages']['meruhen_full_backup']['shared_bytes'], full.stat().st_size)
            self.assertGreater(closed['stages']['meruhen_sqlite_snapshot']['local_bytes'], 0)
            self.assertEqual(light['reasons'], ['人間認証待ち'])
            self.assertEqual(light['results'], {'meruhen': 'success'})
            self.assertNotIn('meruhen_full_backup', light['stages'])
            self.assertNotIn('meruhen_dated_backup', light['stages'])
            self.assertEqual(light['stages']['meruhen_recent']['shared_bytes'], (sync / RECENT_BACKUP_NAME).stat().st_size)
            self.assertEqual(light['stages']['meruhen_event_history']['shared_bytes'], (sync / HISTORY_NAME).stat().st_size)

    def test_rotation_bounds_the_log_and_keeps_the_previous_generation(self):
        from output_log import FILE_NAME, record_output

        with tempfile.TemporaryDirectory() as directory, patch('output_log.MAX_BYTES', 300):
            data = Path(directory)
            for index in range(4):
                with record_output(data, [f'試験{index}']) as metrics, metrics.stage('viewer'):
                    pass
            current = data / FILE_NAME
            previous = data / (FILE_NAME + '.1')
            self.assertLessEqual(current.stat().st_size, 300)
            self.assertLessEqual(previous.stat().st_size, 300)
            self.assertEqual(json.loads(current.read_text(encoding='utf-8'))['reasons'], ['試験3'])
            self.assertEqual(json.loads(previous.read_text(encoding='utf-8'))['reasons'], ['試験2'])

    def test_the_log_marks_an_output_failure_reported_without_an_exception(self):
        from output_log import FILE_NAME, record_output

        with tempfile.TemporaryDirectory() as directory:
            with record_output(directory, ['取り込み窓を閉じたあと']) as metrics:
                with metrics.stage('meruhen_full_backup'):
                    metrics.results['meruhen'] = 'failed'
            entry = json.loads((Path(directory) / FILE_NAME).read_text(encoding='utf-8'))
            self.assertTrue(entry['failed'])
            self.assertEqual(entry['results'], {'meruhen': 'failed'})

    def test_backup_does_not_create_an_empty_database_when_source_is_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root/'missing.sqlite3'
            with self.assertRaises((FileNotFoundError, OSError)):
                refresh_outputs(path, root, root/'reports', backup=True)
            self.assertFalse(path.exists())

    def test_backup_still_runs_when_the_live_database_cannot_be_opened(self):
        # 共有の取り込みのために本体DBを開けなくても、写しからのバックアップは止めない。
        import sqlite3
        import core
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); path = root / 'data' / 'database.sqlite3'
            store = Store(path); store.close()
            real_store, backups = core.Store, []
            def opened(target, **options):
                if Path(target) == path:
                    raise sqlite3.OperationalError('database is locked')
                return real_store(target, **options)
            def backup(db, data, **_options):
                backups.append(db.path)
            with patch('core.Store', side_effect=opened), patch('core.auto_backup', side_effect=backup):
                result = refresh_outputs(path, root / 'data', root / 'reports', backup=True)
            self.assertEqual(len(backups), 1)
            self.assertTrue(any('取り込めませんでした' in n and 'locked' in n for n in result['notices']))

    def test_pscube_output_uses_its_snapshot_without_creating_a_meruhen_database(self):
        import json
        from pscube_import import PscubeStore, ROOT_URL
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            store = PscubeStore(data / 'pscube.sqlite3')
            try:
                machine = dict(store='c740601', rate='20', machine='試験', expected_count=1,
                               url=ROOT_URL + 'cgi-bin/nc-v05-011.php?cd_ps=2&bai=20')
                row = {k: v for k, v in machine.items() if k not in ('url', 'expected_count')}
                row.update(rack=537, day='2026-10-14', games=3000, bb=10, rb=5, at_art=0, my=1000,
                           detail_url=ROOT_URL + 'cgi-bin/nc-v06-001.php?cd_dai=537#20261014')
                store.import_backup(dict(format='pscube-viewer', version=1, kind='backup', machines=[machine], records=[row]))
            finally: store.close()
            result = refresh_outputs(data / 'database.sqlite3', data, data / 'reports', pscube=True)
            self.assertFalse((data / 'database.sqlite3').exists())
            self.assertEqual(json.loads((data / 'pscube-viewer.json').read_text(encoding='utf-8'))['records'][0]['games'], 3000)
            self.assertIn('pscube_backup', result['timings'])
            self.assertTrue(result['notices'])
            with patch('pscube_import.auto_backup', return_value='バックアップに失敗（取り込みは保存済み）'):
                with self.assertRaisesRegex(OSError, 'pscube_backup'):
                    refresh_outputs(data / 'database.sqlite3', data, data / 'reports', pscube=True)

    def wait_results(self, worker, count):
        results = []
        deadline = time.monotonic() + 3
        while len(results) < count and time.monotonic() < deadline:
            results.extend(worker.poll())
            time.sleep(0.005)
        self.assertEqual(len(results), count)
        return results

    def test_ui_remains_free_and_pending_updates_coalesce_after_running_job(self):
        entered, release = threading.Event(), threading.Event()
        calls = []
        def run(**flags):
            calls.append((threading.get_ident(), flags))
            if len(calls) == 1:
                entered.set(); release.wait(3)
            return len(calls)
        worker = OutputWorker(run)
        self.addCleanup(release.set); self.addCleanup(worker.finish)
        worker.request(history=True)
        self.assertTrue(entered.wait(1))
        for _ in range(20): worker.request(history=True, backup=True)
        self.assertEqual(len(calls), 1)
        self.assertNotEqual(calls[0][0], threading.get_ident())
        release.set()
        results = self.wait_results(worker, 2)
        self.assertEqual([r.value for r in results], [1, 2])
        self.assertEqual(calls[1][1], {'history': True, 'backup': True})

    def test_failed_output_is_reported_and_next_request_can_succeed(self):
        count = 0
        def run(**flags):
            nonlocal count
            count += 1
            if count == 1: raise OSError('destination unavailable')
            return 'complete'
        worker = OutputWorker(run); self.addCleanup(worker.finish)
        worker.request(backup=True)
        self.assertIsInstance(self.wait_results(worker, 1)[0].error, OSError)
        worker.request(backup=True)
        self.assertEqual(self.wait_results(worker, 1)[0].value, 'complete')

    def test_close_keeps_a_full_request_and_the_reasons_when_combined_with_light_outputs(self):
        entered, release = threading.Event(), threading.Event()

        def run(**options):
            if options.get('history'):
                entered.set()
                release.wait(3)
            return options

        worker = OutputWorker(run)
        self.addCleanup(worker.finish)
        self.addCleanup(release.set)
        worker.request(history=True)
        self.assertTrue(entered.wait(1))
        worker.request(backup=True, full=False, reason='🌈')
        worker.request(backup=True, full=True, reason='PCアプリを閉じるとき')
        worker.request(backup=True, full=False, reason='🌈')
        worker.finish()
        release.set()
        _, combined = self.wait_results(worker, 2)
        self.assertTrue(combined.value['backup'])
        self.assertTrue(combined.value.get('full', True))
        self.assertEqual(combined.value['reasons'], ('🌈', 'PCアプリを閉じるとき'))

    def test_close_may_skip_only_when_no_other_output_is_waiting(self):
        # 閉じるときの「変わっていなければ省く」は、手動の更新などとまとまったら効かせない（2026-12-23）。
        for others, expected in ((0, True), (1, False)):
            entered, release = threading.Event(), threading.Event()

            def run(entered=entered, release=release, **options):
                if options.get('history'):
                    entered.set(); release.wait(3)
                return options

            worker = OutputWorker(run)
            self.addCleanup(worker.finish); self.addCleanup(release.set)
            worker.request(history=True)
            self.assertTrue(entered.wait(1))
            for _ in range(others):
                worker.request(backup=True, full=True, reason='手動')
            worker.request(backup=True, full=True, reason='PCアプリを閉じるとき', skip_unchanged=True)
            worker.finish(); release.set()
            combined = self.wait_results(worker, 2)[1]
            self.assertEqual(combined.value.get('skip_unchanged', False), expected)

    def test_close_drains_pending_work_without_discarding_callbacks(self):
        done = lambda result: None
        worker = OutputWorker(lambda **flags: flags)
        worker.request(backup=True, done=done); worker.finish()
        result = self.wait_results(worker, 1)[0]
        self.assertEqual(result.callbacks, [done])
        worker.thread.join(1); self.assertTrue(worker.finished)
        with self.assertRaises(RuntimeError): worker.request(backup=True)

    def test_close_skips_pending_history_but_keeps_backup_and_callbacks(self):
        # PC終了時（2026-10-17）：×のあと「過去の記録」（PC内のページ、開くときに作り直す）の作り直しを
        # 10秒以上待っていた。閉じる途中は作らない。バックアップと完了通知は省かない。
        entered, release = threading.Event(), threading.Event()
        calls = []
        def run(**flags):
            calls.append(flags)
            if len(calls) == 1:
                entered.set(); release.wait(3)
            return flags
        done = lambda result: None
        worker = OutputWorker(run)
        self.addCleanup(release.set); self.addCleanup(worker.finish)
        worker.request(backup=True)
        self.assertTrue(entered.wait(1))
        worker.request(history=True, backup=True, done=done)
        worker.finish(); release.set()
        results = self.wait_results(worker, 2)
        self.assertEqual(calls[1], {'history': False, 'backup': True})
        self.assertEqual(results[1].callbacks, [done])
        worker.thread.join(1); self.assertTrue(worker.finished)

    def test_cancelled_history_writes_nothing_and_backup_still_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); path = root / 'data' / 'database.sqlite3'
            store = Store(path)
            store.save([dict(store='saiwaichou', kind_code=21, day='2026-10-14', machine='試験', rack=537,
                             games=3000, bb=10, rb=5)])
            store.close()
            backups = []
            with patch('core.auto_backup', side_effect=lambda db, data, **options: backups.append(len(db.rows()))):
                result = refresh_outputs(path, root / 'data', root / 'reports', history=True, backup=True,
                                         cancelled=lambda: True)
            self.assertTrue(result['history_cancelled'])
            self.assertIsNone(result['history'])
            self.assertFalse((root / 'reports' / 'database-history.html').exists())
            self.assertEqual(backups, [1], 'backup is written in full from the same snapshot')

    def test_history_report_stops_between_machines_without_writing(self):
        from core import HistoryReportCancelled, history_report
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = Store(root / 'database.sqlite3')
            try:
                store.save([dict(store='saiwaichou', kind_code=21, day='2026-10-14', machine=f'試験{n}', rack=500 + n,
                                 games=3000, bb=10, rb=5) for n in range(5)])
                checks = []
                def cancelled():
                    checks.append(1)
                    return len(checks) > 3
                with self.assertRaises(HistoryReportCancelled):
                    history_report(store, root / 'reports', cancelled=cancelled)
                self.assertEqual(len(checks), 4, 'checked before reading and between machines')
                self.assertFalse((root / 'reports' / 'database-history.html').exists())
                self.assertTrue(history_report(store, root / 'reports').exists(), 'without cancel it is written')
            finally:
                store.close()

    def test_snapshot_output_does_not_skip_backup_when_report_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); path = root / 'data' / 'database.sqlite3'
            store = Store(path); store.close()
            snapshots = []
            def backup(db, data, *, strict, import_shared, **_options):
                snapshots.append(db.path)
                self.assertTrue(strict)
                self.assertFalse(import_shared, '共有取り込みは写しでは繰り返さない')
                self.assertNotEqual(db.path, path)
            with patch('core.history_report', side_effect=OSError('report unavailable')), patch('core.auto_backup', side_effect=backup):
                with self.assertRaisesRegex(OSError, 'history: report unavailable'):
                    refresh_outputs(path, root / 'data', root / 'reports', history=True, backup=True)
            self.assertEqual(len(snapshots), 1)
            self.assertFalse(snapshots[0].exists(), 'snapshot connections close before cleanup on Windows too')

    def test_callbacks_are_released_on_the_ui_thread(self):
        released = []
        class Callback:
            def __call__(self, result): pass
            def __del__(self): released.append(threading.get_ident())
        worker = OutputWorker(lambda **flags: None); self.addCleanup(worker.finish)
        worker.request(backup=True, done=Callback())
        result = self.wait_results(worker, 1)
        del result
        self.assertEqual(released, [threading.get_ident()])
