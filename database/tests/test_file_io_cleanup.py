import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import file_io
from file_io import cleanup_export_temp_files, remove_stale_snapshot_folders, remove_stale_temp_files


class TempCleanupTests(unittest.TestCase):
    NOW = 1_800_000_000
    OLD_TEMP_NAME = '.database-backup-auto.json-abcd1234.tmp'

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def write_temp(self, name, *, age=3601):
        path = self.folder / name
        path.write_text('', encoding='utf-8')
        stamp = self.NOW - age
        os.utime(path, (stamp, stamp))
        return path

    def test_removes_only_temps_more_than_one_hour_old(self):
        old = self.write_temp(self.OLD_TEMP_NAME)
        young = self.write_temp('.database-backup-auto.json-abcd1235.tmp', age=3599)
        boundary = self.write_temp('.database-backup-auto.json-abcd1236.tmp', age=3600)

        self.assertEqual(remove_stale_temp_files(self.folder, now=self.NOW), 1)
        self.assertFalse(old.exists())
        self.assertTrue(young.is_file())
        self.assertTrue(boundary.is_file())

    def test_preserves_other_names_and_subfolders(self):
        nested = self.folder / self.OLD_TEMP_NAME
        nested.mkdir()
        preserved = [self.write_temp(name) for name in (
            'database-backup-auto.json', '.lock', 'database.sqlite3', '.foo.txt',
            '.foo.txt-abcd1234.tmp', 'x.json.tmp', 'x.json-abcd1234.tmp',
            '.x.json-abcd123.tmp', '.x.json-abcd12345.tmp', '.x.json-ABCD1234.tmp',
            f'{nested.name}/.database-backup-auto.json-mlfu_hjd.tmp',
        )]
        stamp = self.NOW - 3601
        os.utime(nested, (stamp, stamp))

        self.assertEqual(remove_stale_temp_files(self.folder, now=self.NOW), 0)
        for path in preserved:
            with self.subTest(path=path.name):
                self.assertTrue(path.is_file())

    def test_missing_folder_returns_zero(self):
        missing = self.folder / 'missing'
        self.assertEqual(remove_stale_temp_files(missing, now=self.NOW, log_dir=missing), 0)
        self.assertFalse(missing.exists())

    def test_unreadable_folder_returns_zero(self):
        error = PermissionError('読み取り不可')
        with patch('file_io.os.scandir', side_effect=error), patch('file_io.error_log.record') as record:
            self.assertEqual(remove_stale_temp_files(self.folder, now=self.NOW, log_dir=self.folder), 0)
        record.assert_called_once_with(self.folder, 'file_io.temp_cleanup', error)

    def test_undeletable_file_is_logged_and_other_file_is_removed(self):
        locked = self.write_temp(self.OLD_TEMP_NAME)
        unlocked = self.write_temp('.database-backup-auto.json-mlfu_hjd.tmp')
        unlink = os.unlink
        error = PermissionError('削除不可')

        def unlink_unless_locked(path):
            if Path(path) == locked:
                raise error
            unlink(path)

        with patch('file_io.os.unlink', side_effect=unlink_unless_locked), patch('file_io.error_log.record') as record:
            self.assertEqual(remove_stale_temp_files(self.folder, now=self.NOW, log_dir=self.folder), 1)
        record.assert_called_once_with(self.folder, 'file_io.temp_cleanup', error)
        self.assertTrue(locked.is_file())
        self.assertFalse(unlocked.exists())

    def test_startup_when_sync_folder_is_none_cleans_only_local_data(self):
        data = self.folder / 'data'
        sync = self.folder / 'sync'
        data.mkdir()
        sync.mkdir()
        local = self.write_temp(f'data/{self.OLD_TEMP_NAME}')
        unrelated = self.write_temp(f'sync/{self.OLD_TEMP_NAME}')
        sync_folder = Mock(return_value=None)

        with patch('file_io.time.time', return_value=self.NOW):
            self.assertEqual(cleanup_export_temp_files(data, sync_folder), 1)
        sync_folder.assert_called_once_with(data)
        self.assertFalse(local.exists())
        self.assertTrue(unrelated.is_file())

    def test_startup_adds_the_counts_for_local_data_and_sync_folder(self):
        data = self.folder / 'data'
        sync = self.folder / 'sync'
        data.mkdir()
        sync.mkdir()
        local = self.write_temp(f'data/{self.OLD_TEMP_NAME}')
        shared = self.write_temp(f'sync/{self.OLD_TEMP_NAME}')

        with patch('file_io.time.time', return_value=self.NOW):
            self.assertEqual(cleanup_export_temp_files(data, lambda _: sync), 2)
        self.assertFalse(local.exists())
        self.assertFalse(shared.exists())


    def test_backups_folder_and_checking_names_are_cleaned_too(self):
        # 2026-12-23：日別バックアップの書き出しが途中で落ちた残りは `backups` の中にあり、確認用の名前も付いていた。
        for place in ('data/backups', 'sync/backups'):
            (self.folder / place).mkdir(parents=True)
        stale = [self.write_temp(name) for name in (
            'sync/backups/.database-backup-2026-10-27.json-p3a9w8s6.tmp',
            'sync/backups/..database-backup-2026-12-23.json.checking-b2huzm8c.tmp',
            'data/backups/..database-backup-2026-12-23.json.checking-g4nt8wp2.tmp',
            'sync/..database-backup-auto.json.checking-abcd1234.tmp')]
        kept = [self.write_temp(name) for name in (
            'sync/backups/database-backup-2026-12-23.json', 'sync/backups/.database-backup-2026-12-23.json.checking',   # 1日以内
            'sync/backups/.database-backup-2026-12-23.txt.checking-abcd1234.tmp')]
        kept.append(self.write_temp('sync/backups/..database-backup-2026-12-23.json.checking-abcd1235.tmp', age=3599))
        with patch('file_io.time.time', return_value=self.NOW):
            self.assertEqual(cleanup_export_temp_files(self.folder / 'data', lambda _: self.folder / 'sync'), 4)
        self.assertFalse([path.name for path in stale if path.exists()])
        self.assertTrue(all(path.is_file() for path in kept))


    def test_a_backup_left_while_being_checked_is_removed_after_a_day(self):
        day = 24 * 60 * 60
        stale = self.write_temp('.database-backup-2026-12-21.json.checking', age=day + 1)
        kept = [self.write_temp('.database-backup-2026-12-22.json.checking', age=day),
                self.write_temp('database-backup-2026-12-21.json.checking', age=day + 1),
                self.write_temp('.memo.txt.checking', age=day + 1)]
        self.assertEqual(remove_stale_temp_files(self.folder, now=self.NOW), 1)
        self.assertFalse(stale.exists())
        self.assertTrue(all(path.is_file() for path in kept))


class SnapshotFolderCleanupTests(unittest.TestCase):
    """2026-12-23：強制終了で %TEMP% に残ったDBの写し（1つで数百MB）を、1日を過ぎたものだけ片付ける。"""
    NOW, DAY = TempCleanupTests.NOW, 24 * 60 * 60
    setUp = TempCleanupTests.setUp

    def snapshot(self, name, *, age, files=('snapshot.sqlite3',), folder_age=None):
        place = self.folder / name
        place.mkdir()
        for file in files:
            (place / file).write_bytes(b'db')
            os.utime(place / file, (self.NOW - age,) * 2)
        os.utime(place, (self.NOW - (age if folder_age is None else folder_age),) * 2)
        return place

    def clean(self, **options):
        return remove_stale_snapshot_folders(self.folder, now=self.NOW, **options)

    def test_removes_only_old_snapshot_folders(self):
        old = self.DAY + 1
        stale = [self.snapshot('database-output-abcd1234', age=old),
                 self.snapshot('database-snapshot-ab_d1234', age=old, files=('snapshot.sqlite3', 'snapshot.sqlite3-wal', 'snapshot.sqlite3-shm')),
                 self.snapshot('database-daily-read-abcd1234', age=old, files=())]
        kept = [self.snapshot('database-output-abcd1235', age=self.DAY),
                self.snapshot('database-output-abcd1236', age=10, folder_age=old),        # 中を書いている最中
                self.snapshot('database-output-abcd1237', age=old, files=('snapshot.sqlite3', 'memo.txt')),
                self.snapshot('database-other-abcd1234', age=old),
                self.snapshot('database-output-abcd1234-copy', age=old)]
        self.assertEqual(self.clean(), 3)
        self.assertEqual([path.name for path in stale if path.exists()], [])
        self.assertEqual([path.name for path in kept if not (path / 'snapshot.sqlite3').is_file()], [])

    def test_a_link_is_not_followed(self):
        outside = self.snapshot('real', age=self.DAY + 1)
        try:
            os.symlink(outside, self.folder / 'database-output-abcd1234', target_is_directory=True)
        except OSError:
            self.skipTest('この環境ではリンクを作れない')
        self.assertEqual(self.clean(), 0)
        self.assertTrue((outside / 'snapshot.sqlite3').is_file())

    def test_a_folder_that_cannot_be_removed_is_logged_and_the_next_one_is_removed(self):
        first, second = (self.snapshot(f'database-output-abcd123{n}', age=self.DAY + 1) for n in (4, 5))
        real, error = os.unlink, PermissionError('使用中')

        def unlink(path):
            if Path(path).parent == first:
                raise error
            real(path)

        with patch('file_io.os.unlink', side_effect=unlink), patch('file_io.error_log.record') as record:
            self.assertEqual(self.clean(log_dir=self.folder), 1)
        record.assert_called_once_with(self.folder, 'file_io.snapshot_cleanup', error)
        self.assertTrue(first.is_dir())
        self.assertFalse(second.exists())

    def test_names_match_what_the_program_creates(self):
        import re
        root = Path(__file__).resolve().parent.parent
        made = {prefix for name in ('core.py', 'output_worker.py', 'daily_learning_runtime.py')
                for prefix in re.findall(r"TemporaryDirectory\(prefix='(database-[a-z-]+-)'", (root / name).read_text(encoding='utf-8'))}
        self.assertEqual(made, {'database-output-', 'database-snapshot-', 'database-daily-read-'})
        for prefix in made:
            with tempfile.TemporaryDirectory(prefix=prefix, dir=self.folder) as name:
                self.assertRegex(Path(name).name, f'^(?:{file_io._SNAPSHOT_FOLDER.pattern})$')


class StartupCleanupThreadTests(unittest.TestCase):
    """2026-12-03 CI 46998078245（Windows）：起動時の片付けのスレッドが同期フォルダを調べるときに settings.json を開き、
    同じ時に起動時の同期が設定を保存して「アクセス拒否」（WinError 5）で失敗した。同期フォルダは表で調べて渡す。"""
    NOW = TempCleanupTests.NOW
    OLD_TEMP_NAME = TempCleanupTests.OLD_TEMP_NAME
    setUp = TempCleanupTests.setUp
    write_temp = TempCleanupTests.write_temp

    def folders(self):
        data, sync = self.folder / 'data', self.folder / 'sync'
        data.mkdir()
        sync.mkdir()
        return data, sync

    def test_sync_folder_is_looked_up_on_the_calling_thread_before_the_cleanup_thread_starts(self):
        import threading
        from file_io import start_export_temp_cleanup
        data, sync = self.folders()
        local = self.write_temp(f'data/{self.OLD_TEMP_NAME}')
        shared = self.write_temp(f'sync/{self.OLD_TEMP_NAME}')
        callers = []

        def sync_folder(folder):
            callers.append(threading.current_thread())
            return sync

        with patch('file_io.time.time', return_value=self.NOW):
            thread, result = start_export_temp_cleanup(data, sync_folder)
            thread.join(timeout=10)
        self.assertEqual(callers, [threading.current_thread()], '裏のスレッドは同期フォルダ（settings.json）を調べない')
        self.assertEqual(thread.name, 'export-temp-cleanup')
        self.assertEqual(result['removed'], 2)
        self.assertFalse(local.exists())
        self.assertFalse(shared.exists())

    def test_settings_can_be_saved_while_the_cleanup_thread_runs(self):
        # 裏のスレッドが動いている間に、起動時の同期と同じく設定を保存できる（実際の sync_folder・save_settings で）。
        import threading
        import core
        import file_io
        import pscube_import
        data, sync = self.folders()
        core.save_settings(data, sync_dir=str(sync))
        running, release = threading.Event(), threading.Event()
        real_cleanup = file_io.cleanup_export_temp_files

        def slow_cleanup(data_dir, sync_folder):
            running.set()
            release.wait(10)
            return real_cleanup(data_dir, sync_folder)

        with patch('file_io.cleanup_export_temp_files', slow_cleanup):
            thread, _ = file_io.start_export_temp_cleanup(data, pscube_import.sync_folder)
            self.assertTrue(running.wait(10))
            core.save_settings(data, last_synced={'name': 'database-backup-auto.json', 'mtime': 1})
            release.set()
            thread.join(timeout=10)
        self.assertEqual(core.load_settings(data)['last_synced']['mtime'], 1)

    def test_a_failing_sync_folder_lookup_still_cleans_local_data(self):
        from file_io import start_export_temp_cleanup
        data, _ = self.folders()
        local = self.write_temp(f'data/{self.OLD_TEMP_NAME}')
        error = OSError('同期先を確かめられない')
        with patch('file_io.time.time', return_value=self.NOW), patch('file_io.error_log.record') as record:
            thread, result = start_export_temp_cleanup(data, Mock(side_effect=error))
            thread.join(timeout=10)
        record.assert_called_once_with(data, 'file_io.temp_cleanup.sync_folder', error)
        self.assertEqual(result['removed'], 1)
        self.assertFalse(local.exists())

    def test_app_starts_the_cleanup_through_the_calling_thread_lookup(self):
        source = (Path(__file__).resolve().parent.parent / 'app.py').read_text(encoding='utf-8')
        self.assertIn('start_export_temp_cleanup(DATA_DIR, pscube_import.sync_folder)', source)
        self.assertNotIn('cleanup_export_temp_files(', source, '裏のスレッドで同期フォルダを調べる呼び方に戻さない')

    def test_startup_retries_when_the_configured_sync_folder_appears_later(self):
        import file_io
        from core import save_settings
        from pscube_import import sync_folder

        data = self.folder / 'data'
        sync = self.folder / 'sync'
        save_settings(data, sync_dir=str(sync))
        timers, removed = [], []
        closed = False

        def start():
            thread, result = file_io.start_export_temp_cleanup(data, sync_folder)
            thread.join(10)
            self.assertFalse(thread.is_alive())
            return thread, result

        def run_next(delay):
            self.assertEqual(len(timers), 1)
            scheduled, callback = timers.pop()
            self.assertEqual(scheduled, delay)
            callback()

        with patch('file_io.time.time', return_value=self.NOW):
            file_io.schedule_export_temp_cleanup(
                start, lambda delay, callback: timers.append((delay, callback)),
                removed.append, lambda: closed)
            run_next(200)
            self.assertEqual(removed, [])
            sync.mkdir()
            stale = [self.write_temp(f'sync/{name}') for name in (
                '.database-backup-auto.json-u8e0cbfx.tmp',
                '.database-backup-auto.json-0m35zulv.tmp',
                '.database-viewer-nagamachiminami.json-mlfu_hjd.tmp',
            )]
            good = self.write_temp('sync/database-backup-auto.json')
            fresh = self.write_temp('sync/.database-backup-auto.json-abcd1235.tmp', age=3599)
            run_next(file_io.TEMP_CLEANUP_RETRY_MS)
            run_next(200)
            self.assertEqual(removed, [3])
            self.assertFalse(any(path.exists() for path in stale))
            self.assertTrue(good.is_file())
            self.assertTrue(fresh.is_file())
            closed = True
            run_next(file_io.TEMP_CLEANUP_INTERVAL_MS)
            self.assertEqual(timers, [])
