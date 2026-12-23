"""2026-12-05 同時取り込みの軽量化：取り込み窓の書き出しで、同じ内容をもう書き出してあれば省く。

一括取り込みの終わりに、窓を閉じたあとの書き出しと一括の終わりの書き出しが続けて3回走り、同じ内容の
全期間・日別バックアップ（各約240MB）と閲覧用を書き直していた（12/5 0:06・0:22、output-runs.jsonl）。
省くのは次の2つだけ（backup_status の「書き出し済みの内容」）。どちらも当てはまらなければ今までどおり書く。
  1. 依頼の時点より後に写しを取った出力が、閲覧用・全期間ともに成功して書き終えている（covered）。
  2. 写しが、共有フォルダの今の中身を書いた出力の写しとバイト単位で同じで、日付と同期フォルダも同じ（unchanged）。
"""
import json
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import backup_status  # noqa: E402
from backup_status import covered_since, output_lock, request_mark  # noqa: E402
from core import (AUTO_BACKUP_NAME, RECENT_BACKUP_NAME, VIEWER_FILE_NAME, VIEWER_STORE_FILE_NAMES,  # noqa: E402
                  Store, backup_from_snapshot, file_sha256, list_snapshots, save_settings, snapshot_store)
from output_log import FILE_NAME as RUNS_NAME  # noqa: E402

DAY = '2026-12-04'


def row(rack):
    return dict(store='saiwaichou', kind_code=21, day=DAY, machine='試験', rack=rack, games=3000, bb=10, rb=5)


def records_in(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))['records']


class CoalesceCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data, self.sync = self.root / 'data', self.root / 'sync'
        self.sync.mkdir()
        save_settings(self.data, sync_dir=str(self.sync))
        self.db_path = self.data / 'database.sqlite3'
        with closing(Store(self.db_path)) as store:
            store.save([row(537)])

    def save(self, *racks):
        with closing(Store(self.db_path)) as store:
            store.save([row(rack) for rack in racks])

    def shared_files(self, folder=None):
        folder = folder or self.sync
        names = (AUTO_BACKUP_NAME, RECENT_BACKUP_NAME, VIEWER_FILE_NAME, *VIEWER_STORE_FILE_NAMES.values())
        files = [folder / name for name in names] + [path for _day, path in list_snapshots(self.data)]
        return {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in files}

    def runs(self):
        return [json.loads(line) for line in (self.data / RUNS_NAME).read_text(encoding='utf-8').splitlines()]

    def published(self):
        return backup_status._read_published(self.data, 'meruhen')


class UnchangedSnapshotTests(CoalesceCase):
    """2. 本体DBが前回の出力の写しから変わっていなければ、窓の書き出しは何も書かない。"""

    def test_a_second_window_output_with_nothing_new_writes_nothing(self):
        backup_from_snapshot(self.db_path, self.data)
        before = self.shared_files()
        # 窓を開いて閉じただけ（保存なし）。本体DBを開いても中身は変わらない。
        with closing(Store(self.db_path)):
            pass
        result = backup_from_snapshot(self.db_path, self.data)
        self.assertEqual(result, self.sync / AUTO_BACKUP_NAME)
        self.assertEqual(self.shared_files(), before)
        first, second = self.runs()
        self.assertEqual(first['results'], {'meruhen': 'success'})
        self.assertEqual(second['results'], {'meruhen': 'unchanged'})
        self.assertNotIn('meruhen_full_backup', second['stages'])
        self.assertNotIn('meruhen_viewer', second['stages'])

    def test_a_shared_history_file_with_nothing_new_does_not_force_a_write(self):
        # 2026-12-23：同期フォルダに共有の履歴ファイルがあると、窓を閉じるたびに同じ中身を書き直し、毎回全期間を書いていた。
        from core import SHARED_HISTORY_NAME, sync_shared_history
        from event_history_data import empty_edits, load_base
        base = load_base()
        week = base['weeks'][0]

        def share(mark, at):
            cell = {'store': base['store'], 'type': week['type'], 'week': week['from'], 'day': week['from'],
                    'machine': week['machines'][0]['name'], 'value': mark, 'updated_at': at, 'device': 'shared'}
            (self.sync / SHARED_HISTORY_NAME).write_text(json.dumps(dict(empty_edits(), cells=[cell]), ensure_ascii=False),
                                                         encoding='utf-8')

        def close_window():
            with closing(Store(self.db_path)) as store:
                sync_shared_history(store, self.data)
            backup_from_snapshot(self.db_path, self.data)
            return self.runs()[-1]['results']['meruhen']

        share('😀', '2026-12-01T00:00:00Z')
        self.assertEqual([close_window() for _ in range(3)], ['success', 'unchanged', 'unchanged'])
        share('😍', '2026-12-02T00:00:00Z')
        self.assertEqual([close_window() for _ in range(2)], ['success', 'unchanged'], '中身が変わったときは必ず書く')

    def test_day_summaries_beside_the_database_reach_the_viewer_files(self):
        # 2026-12-23：書き出しは一時フォルダの写しから作るので、本体DBの隣にある日ごとの勝率まとめが毎回抜けていた。
        import html_day_summary as summary
        from output_worker import refresh_outputs

        def summaries(won):
            days = [{'store': 'saiwaichou', 'day': '2025-09-15', 'racks': 6, 'judged': 5, 'won': won}]
            (self.data / summary.SUMMARY_NAME).write_text(
                json.dumps({'format': summary.FORMAT, 'version': 1, 'days': days}), encoding='utf-8')
            return days

        def shared():
            return json.loads((self.sync / VIEWER_FILE_NAME).read_text(encoding='utf-8')).get('day_summaries')

        backup_from_snapshot(self.db_path, self.data)
        self.assertIsNone(shared())
        days = summaries(2)
        backup_from_snapshot(self.db_path, self.data)      # まとめを作っただけ（本体DBは同じ）でも書く
        self.assertEqual(shared(), days)
        backup_from_snapshot(self.db_path, self.data)
        self.assertEqual([run['results']['meruhen'] for run in self.runs()], ['success', 'success', 'unchanged'])
        days = summaries(3)
        refresh_outputs(self.db_path, self.data, self.root / 'reports', backup=True)
        self.assertEqual(shared(), days)

    def test_a_save_between_outputs_is_written(self):
        backup_from_snapshot(self.db_path, self.data)
        self.save(538)
        backup_from_snapshot(self.db_path, self.data)
        for name in (AUTO_BACKUP_NAME, RECENT_BACKUP_NAME, VIEWER_STORE_FILE_NAMES['saiwaichou']):
            self.assertEqual({item['rack'] for item in records_in(self.sync / name)}, {537, 538}, name)
        self.assertEqual([run['results'] for run in self.runs()], [{'meruhen': 'success'}] * 2)

    def test_the_snapshot_file_of_an_unchanged_database_is_byte_identical(self):
        # 省く判定の前提：同じ中身の写しは、写すたびに同じバイト列になる（WAL・写し込みの前後でも）。
        from core import enable_wal
        self.assertTrue(enable_wal(self.db_path))
        self.save(538)
        digests = []
        for _ in range(2):
            with snapshot_store(self.db_path, order=(self.data, 'meruhen'), digest=file_sha256) as store:
                digests.append(store.output_digest)
            with closing(Store(self.db_path)) as store:
                store.db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        self.assertEqual(digests[0], digests[1])
        self.save(539)
        with snapshot_store(self.db_path, order=(self.data, 'meruhen'), digest=file_sha256) as store:
            self.assertNotEqual(store.output_digest, digests[0])

    def test_a_new_day_writes_that_days_dated_backup(self):
        class Day(date):
            value = date(2026, 12, 4)

            @classmethod
            def today(cls):
                return cls.value
        with mock.patch('core.date', Day):
            backup_from_snapshot(self.db_path, self.data)
            Day.value = date(2026, 12, 5)
            backup_from_snapshot(self.db_path, self.data)
        self.assertEqual([day.isoformat() for day, _path in list_snapshots(self.data)], ['2026-12-05', '2026-12-04'])
        self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'success'})

    def test_another_sync_folder_is_written(self):
        backup_from_snapshot(self.db_path, self.data)
        other = self.root / 'other'
        other.mkdir()
        save_settings(self.data, sync_dir=str(other))
        backup_from_snapshot(self.db_path, self.data)
        self.assertEqual([item['rack'] for item in records_in(other / AUTO_BACKUP_NAME)], [537])
        self.assertTrue((other / VIEWER_FILE_NAME).is_file())

    def after_a_failed_output(self, failure):
        """依頼 → その後に写した出力が成功 → 保存 → 次の出力が失敗、のあとの依頼の書き出し。"""
        backup_from_snapshot(self.db_path, self.data)
        self.save(538)
        mark = request_mark(self.data, 'meruhen')          # この依頼より後に写した出力が次で成功する
        backup_from_snapshot(self.db_path, self.data)
        self.save(539)
        failure()
        with mock.patch('backup_status.request_mark', return_value=mark):
            backup_from_snapshot(self.db_path, self.data)
        return self.runs()[-1]['results']['meruhen']

    def test_a_partial_output_is_not_trusted(self):
        # 直近7日分の書き出しに失敗した（一部失敗）あとは、もう一度書く（失敗した分を書き直す）。
        def partial():
            with mock.patch('core.export_recent_backup', side_effect=OSError('書けない')):
                backup_from_snapshot(self.db_path, self.data)
            self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'partial'})
            self.assertNotIn('shared', self.published())
        self.assertEqual(self.after_a_failed_output(partial), 'success')
        self.assertEqual({item['rack'] for item in records_in(self.sync / RECENT_BACKUP_NAME)}, {537, 538, 539})

    def test_a_partial_output_with_every_file_written_is_not_trusted(self):
        # 閲覧用が大きすぎる（Googleが読めない）ときは、ファイルは全部書けても一部失敗。成功だけを記録する。
        def too_big():
            with mock.patch('core.VIEWER_GOOGLE_LIMIT', 0):
                backup_from_snapshot(self.db_path, self.data)
            self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'partial'})
            self.assertEqual(self.published(), {})
        self.assertEqual(self.after_a_failed_output(too_big), 'success')

    def test_an_output_that_stops_midway_is_not_trusted(self):
        # 閲覧用の店ごとのファイルを書いたところで止まった（見出しのファイルと時刻がずれたまま）あとも、省かずに書く。
        def stops():
            from core import export_viewer
            def header_fails(store, path, **options):
                if options.get('split_stores'):
                    raise RuntimeError('途中で止まった')
                return export_viewer(store, path, **options)
            with mock.patch('core.export_viewer', side_effect=header_fails), self.assertRaises(RuntimeError):
                backup_from_snapshot(self.db_path, self.data)
            self.assertEqual(self.published(), {})
        self.assertEqual(self.after_a_failed_output(stops), 'success')
        self.assertEqual(set(self.published()), {'shared', 'full'})
        stamps = {json.loads((self.sync / name).read_text(encoding='utf-8'))['exported_at']
                  for name in (VIEWER_FILE_NAME, *VIEWER_STORE_FILE_NAMES.values())}
        self.assertEqual(len(stamps), 1)

    def test_an_unwritable_record_does_not_stop_the_output(self):
        # 書き出し済みの内容の記録は補助。書けなくても書き出しは成功させ、エラーの記録に残す。
        backup_from_snapshot(self.db_path, self.data)
        self.save(538)
        with mock.patch('backup_status._write_published', side_effect=PermissionError('使用中')):
            backup_from_snapshot(self.db_path, self.data)
        self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'success'})
        self.assertEqual({item['rack'] for item in records_in(self.sync / AUTO_BACKUP_NAME)}, {537, 538})
        self.assertIn('backup.published', (self.data / 'errors.log').read_text(encoding='utf-8'))

    def test_a_manual_pc_app_output_never_skips(self):
        # PC本体の画面からの書き出し（手動の更新など）は、同じ内容でも書く。
        from output_worker import refresh_outputs
        backup_from_snapshot(self.db_path, self.data)
        before = self.shared_files()
        refresh_outputs(self.db_path, self.data, self.root / 'reports', backup=True, full=True,
                        reasons=('手動で共有用ファイルを更新',))
        after = self.shared_files()
        self.assertNotEqual(after[self.sync / AUTO_BACKUP_NAME][1], before[self.sync / AUTO_BACKUP_NAME][1])
        self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'success'})
        # PC本体の全期間の出力も写しの digest を残す（2026-12-23）。変化が無ければ、その後の窓の書き出しは省く。
        self.assertTrue(self.published()['shared']['digest'])
        backup_from_snapshot(self.db_path, self.data)
        self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'unchanged'})


class CloseAppTests(CoalesceCase):
    """PCアプリを閉じるとき、前回の書き出しから変わっていなければ書かない（2026-12-23 利用者の決定）。"""

    def close_app(self):
        from output_worker import refresh_outputs
        before = self.shared_files()
        refresh_outputs(self.db_path, self.data, self.root / 'reports', backup=True, skip_unchanged=True,
                        reasons=('PCアプリを閉じるとき',))
        return before, self.shared_files(), self.runs()[-1]['results']['meruhen']

    def test_nothing_new_after_a_window_output_writes_nothing(self):
        backup_from_snapshot(self.db_path, self.data)
        before, after, result = self.close_app()
        self.assertEqual(result, 'unchanged')
        self.assertEqual(after, before)

    def test_closing_twice_writes_only_the_first_time(self):
        backup_from_snapshot(self.db_path, self.data)
        self.save(538)
        self.assertEqual(self.close_app()[2], 'success')
        before, after, result = self.close_app()
        self.assertEqual(result, 'unchanged')
        self.assertEqual(after, before)

    def test_one_new_rack_is_written(self):
        backup_from_snapshot(self.db_path, self.data)
        self.save(538)
        self.assertEqual(self.close_app()[2], 'success')
        self.assertEqual({item['rack'] for item in records_in(self.sync / AUTO_BACKUP_NAME)}, {537, 538})

    def test_an_event_change_is_written(self):
        backup_from_snapshot(self.db_path, self.data)
        with closing(Store(self.db_path)) as store:
            store.set_date_event('saiwaichou', DAY, '試験のイベント')
        self.assertEqual(self.close_app()[2], 'success')
        self.assertIn('試験のイベント', (self.sync / AUTO_BACKUP_NAME).read_text(encoding='utf-8'))

    def test_a_light_output_is_followed_by_a_full_write(self):
        from output_worker import refresh_outputs
        backup_from_snapshot(self.db_path, self.data)
        self.save(538)
        refresh_outputs(self.db_path, self.data, self.root / 'reports', backup=True, full=False, reasons=('🌈',))
        self.assertEqual(self.close_app()[2], 'success')
        self.assertEqual({item['rack'] for item in records_in(self.sync / AUTO_BACKUP_NAME)}, {537, 538})

    def test_a_missing_shared_file_is_written_again(self):
        backup_from_snapshot(self.db_path, self.data)
        (self.sync / VIEWER_FILE_NAME).unlink()
        from output_worker import refresh_outputs
        refresh_outputs(self.db_path, self.data, self.root / 'reports', backup=True, skip_unchanged=True)
        self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'success'})
        self.assertTrue((self.sync / VIEWER_FILE_NAME).is_file())

    def test_a_recorded_failure_is_written_again(self):
        backup_from_snapshot(self.db_path, self.data)
        backup_status.BackupStatus(self.data, 'meruhen', str(self.sync)).finish('failed', '準備の失敗')
        self.assertEqual(self.close_app()[2], 'success')


class CoveredRequestTests(CoalesceCase):
    """1. 依頼の後に写しを取った出力が成功していれば、写しも取らずに省く。"""

    def request_then_output(self, output):
        mark = request_mark(self.data, 'meruhen')
        self.assertIsNotNone(mark)            # 一度は書き出してある（番号の記録がある）
        output()
        return mark

    def test_a_later_snapshot_covers_an_earlier_request(self):
        backup_from_snapshot(self.db_path, self.data)
        self.save(538)                       # この窓の最後の保存
        mark = self.request_then_output(lambda: backup_from_snapshot(self.db_path, self.data))
        before = self.shared_files()
        with mock.patch('backup_status.request_mark', return_value=mark):
            backup_from_snapshot(self.db_path, self.data)
        self.assertEqual(self.shared_files(), before)
        last = self.runs()[-1]
        self.assertEqual(last['results'], {'meruhen': 'covered'})
        self.assertNotIn('local_bytes', {k for k, v in last['stages']['meruhen_sqlite_snapshot'].items() if v})
        self.assertEqual({item['rack'] for item in records_in(self.sync / AUTO_BACKUP_NAME)}, {537, 538})

    def test_a_save_after_the_covering_snapshot_is_still_written(self):
        # 依頼より前に写した出力は、その後の保存を含まないので省かない（2. も当たらない）。
        backup_from_snapshot(self.db_path, self.data)
        self.save(538)
        backup_from_snapshot(self.db_path, self.data)
        self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'success'})
        self.assertEqual({item['rack'] for item in records_in(self.sync / AUTO_BACKUP_NAME)}, {537, 538})

    def test_an_earlier_snapshot_does_not_cover_a_later_request(self):
        backup_from_snapshot(self.db_path, self.data)
        mark = request_mark(self.data, 'meruhen')
        with output_lock(self.data, 'meruhen'):
            self.assertFalse(covered_since(self.data, 'meruhen', mark))
            self.assertTrue(covered_since(self.data, 'meruhen', mark - 1))

    def test_a_light_output_does_not_cover_the_full_backup(self):
        from output_worker import refresh_outputs
        backup_from_snapshot(self.db_path, self.data)
        self.save(538)
        mark = self.request_then_output(lambda: refresh_outputs(
            self.db_path, self.data, self.root / 'reports', backup=True, full=False, reasons=('🌈',)))
        with mock.patch('backup_status.request_mark', return_value=mark):
            backup_from_snapshot(self.db_path, self.data)
        self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'success'})
        self.assertEqual({item['rack'] for item in records_in(self.sync / AUTO_BACKUP_NAME)}, {537, 538})

    def test_a_pc_app_output_after_the_request_covers_it(self):
        from output_worker import refresh_outputs
        backup_from_snapshot(self.db_path, self.data)
        self.save(538)
        mark = self.request_then_output(lambda: refresh_outputs(
            self.db_path, self.data, self.root / 'reports', backup=True, full=True, reasons=('一括取り込みの終わり',)))
        with mock.patch('backup_status.request_mark', return_value=mark):
            backup_from_snapshot(self.db_path, self.data)
        self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'covered'})

    def test_an_unreadable_order_never_covers(self):
        self.assertIsNone(request_mark(self.data, 'meruhen'))   # まだ一度も書き出していない
        with snapshot_store(self.db_path, order=(self.data, 'meruhen'), unless_covered=None) as store:
            self.assertIsNotNone(store)
        backup_from_snapshot(self.db_path, self.data)
        order = self.data / 'backup-output-meruhen-order.json'
        order.write_text('{', encoding='utf-8')               # 壊れた記録
        self.assertIsNone(request_mark(self.data, 'meruhen'))
        order.unlink()                                       # 数え直し：記録の番号（1）が今の発行数（0）より大きい
        with output_lock(self.data, 'meruhen'):
            self.assertFalse(covered_since(self.data, 'meruhen', 0))

    def test_a_covered_bulk_end_marks_the_batch_done(self):
        from meruhen_bulk_registry import BulkRegistry
        registry = BulkRegistry(self.data / 'meruhen-bulk')
        with registry._transaction() as db:
            db.execute('UPDATE backup_batch SET epoch=1 WHERE id=1')
        backup_from_snapshot(self.db_path, self.data)
        self.save(538)
        mark = self.request_then_output(lambda: backup_from_snapshot(self.db_path, self.data))
        with mock.patch('backup_status.request_mark', return_value=mark):
            backup_from_snapshot(self.db_path, self.data, bulk_window_id='w1')
        epoch, completed, pending, _launching = registry.backup_state()
        self.assertEqual((epoch, completed, pending), (1, 1, False))
        self.assertEqual(self.runs()[-1]['reasons'], ['一括取り込みの終わり'])
        self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'covered'})

    def test_an_unchanged_bulk_end_marks_the_batch_done(self):
        from meruhen_bulk_registry import BulkRegistry
        registry = BulkRegistry(self.data / 'meruhen-bulk')
        with registry._transaction() as db:
            db.execute('UPDATE backup_batch SET epoch=1 WHERE id=1')
        backup_from_snapshot(self.db_path, self.data)
        backup_from_snapshot(self.db_path, self.data, bulk_window_id='w1')
        self.assertEqual(registry.backup_state()[:2], (1, 1))
        self.assertEqual(self.runs()[-1]['results'], {'meruhen': 'unchanged'})


if __name__ == '__main__':
    unittest.main()
