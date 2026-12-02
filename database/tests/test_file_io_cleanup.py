import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from file_io import cleanup_export_temp_files, remove_stale_temp_files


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
