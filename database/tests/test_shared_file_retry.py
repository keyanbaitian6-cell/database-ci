"""別のスレッドが読んでいる最中のファイルへの保存・読み込みを、少し待ってやり直す（2026-12-03 CI 46998078245）。

Windows では、Python の open で開いているファイルへ os.replace すると PermissionError（WinError 5）になる。
表で設定（settings.json）を保存した瞬間に、裏の書き出し（database-output）が同じ設定を読んでいて、保存が落ちた。
"""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import core
import file_io
from core import SETTINGS_NAME, load_settings, save_settings
from file_io import atomic_writer


class ReplaceRetryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.target = Path(self.directory.name) / 'settings.json'
        self.target.write_text('{"version": 1}', encoding='utf-8')

    def test_replace_waits_while_another_thread_still_has_the_file_open(self):
        opened = threading.Event()

        def hold():
            with self.target.open(encoding='utf-8') as source:
                opened.set()
                time.sleep(0.2)
                source.read()

        reader = threading.Thread(target=hold)
        reader.start()
        opened.wait(5)
        try:
            with atomic_writer(self.target) as out:
                json.dump({'version': 2}, out)
        finally:
            reader.join()
        self.assertEqual(json.loads(self.target.read_text(encoding='utf-8')), {'version': 2})
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])

    def test_permission_error_is_retried_until_the_reader_lets_go(self):
        real = file_io.os.replace
        calls = []

        def busy_twice(source, destination):
            calls.append(destination)
            if len(calls) <= 2:
                raise PermissionError(5, 'アクセスが拒否されました（模擬）')
            return real(source, destination)

        with mock.patch('file_io.os.replace', side_effect=busy_twice):
            with atomic_writer(self.target) as out:
                json.dump({'version': 2}, out)
        self.assertEqual(len(calls), 3)
        self.assertEqual(json.loads(self.target.read_text(encoding='utf-8')), {'version': 2})

    def test_gives_up_after_the_limit_and_keeps_the_previous_file(self):
        with mock.patch.object(file_io, 'SHARING_RETRY_SECONDS', 0.05), \
                mock.patch('file_io.os.replace', side_effect=PermissionError(5, '使用中（模擬）')) as replace:
            with self.assertRaises(PermissionError):
                with atomic_writer(self.target) as out:
                    json.dump({'version': 2}, out)
        self.assertGreater(replace.call_count, 1)
        self.assertEqual(json.loads(self.target.read_text(encoding='utf-8')), {'version': 1})
        self.assertEqual(list(self.target.parent.iterdir()), [self.target], '一時ファイルを残さない')

    def test_other_errors_are_not_retried(self):
        with mock.patch('file_io.os.replace', side_effect=OSError('disk full')) as replace:
            with self.assertRaises(OSError):
                with atomic_writer(self.target) as out:
                    json.dump({'version': 2}, out)
        self.assertEqual(replace.call_count, 1)


class SettingsWhileAnotherThreadReadsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.folder = Path(self.directory.name)

    def test_saving_settings_while_another_thread_keeps_reading_them(self):
        save_settings(self.folder, sync_dir='合成の同期先')
        stop = threading.Event()
        states = []

        def keep_reading():
            while not stop.is_set():
                states.append(core._read_settings(self.folder)[1])

        reader = threading.Thread(target=keep_reading, name='database-output')
        reader.start()
        try:
            for number in range(40):
                save_settings(self.folder, **{f'key{number}': number})
        finally:
            stop.set()
            reader.join()
        saved = load_settings(self.folder)
        self.assertEqual(saved['sync_dir'], '合成の同期先')
        self.assertEqual([saved.get(f'key{number}') for number in range(40)], list(range(40)), '保存を落とさない')
        self.assertTrue(states)
        self.assertEqual(set(states), {'ok'}, '読む側も「開けない」にしない')
        self.assertEqual(list(self.folder.glob('.settings.json-*')), [])

    def test_reading_retries_a_moment_of_permission_error(self):
        save_settings(self.folder, sync_dir='合成の同期先')
        real = Path.read_text
        calls = []

        def busy_once(path, *args, **kwargs):
            if path.name == SETTINGS_NAME:
                calls.append(path)
                if len(calls) == 1:
                    raise PermissionError(5, '置き換え中（模擬）')
            return real(path, *args, **kwargs)

        with mock.patch.object(Path, 'read_text', busy_once):
            self.assertEqual(core._read_settings(self.folder), ({'sync_dir': '合成の同期先'}, 'ok'))
        self.assertEqual(len(calls), 2)


if __name__ == '__main__':
    unittest.main()
