"""メルヘンの保存：本体DBが使用中なら、ダイアログで止めずに待ってやり直す（2026-12-04 利用者「Aで、大量同時取込にも対応させてね」）。

12/4 0:30・0:39 に、6窓の同時取り込み中、書き出しが本体DBを丸ごと写す間などと保存が重なり、10秒待っても書けずに
「予期しないエラー OperationalError: database is locked」で窓の自動取り込みが止まった。
"""
import json
import random
import sqlite3
import tempfile
import threading
import time
import unittest
from functools import partial
from pathlib import Path
from unittest.mock import patch

import browser_import
from browser_import import PatientStore, db_busy
from core import Store, UNDO_NAME

HERE = Path(__file__).parents[1]


def row(day='2026-09-13', rack=128):
    return dict(store='nagamachiminami', kind_code=21, day=day, machine='テスト', rack=rack,
                games=3500, bb=20, rb=10, max_hold=2000)


def graph_payload():
    """実際に取ったグラフ（observed_graphs.json）を、窓が送る形にする（test_database と同じ）。"""
    data = json.loads((HERE / 'observed_graphs.json').read_text(encoding='utf-8'))
    record = data['records'][0]
    numbers = [float(v) for v in record['xy'].split(',')]
    return dict(store='nagamachiminami', target_date=data['day'], rack=record['rack'],
                points=[[x, y] for x, y in zip(numbers[::2], numbers[1::2])],
                baseline_y=record['baseline'], width=682, height=400)


def locked():
    return sqlite3.OperationalError('database is locked')


class FakeStore:
    opened = []

    def __init__(self, path, timeout=None):
        self.timeout = timeout
        self.closed = False
        FakeStore.opened.append(self)

    def close(self):
        self.closed = True


class DbBusyTests(unittest.TestCase):
    def test_only_busy_and_locked_errors_count(self):
        self.assertTrue(db_busy(locked()))
        self.assertTrue(db_busy(sqlite3.OperationalError('database table is locked')))
        self.assertFalse(db_busy(sqlite3.OperationalError('no such table: days')))
        self.assertFalse(db_busy(sqlite3.DatabaseError('database disk image is malformed')))
        self.assertFalse(db_busy(ValueError('database is locked')))

    def test_a_real_lock_from_sqlite_counts(self):
        with tempfile.TemporaryDirectory(dir=HERE) as folder:
            path = Path(folder) / 'x.sqlite3'
            holder = sqlite3.connect(path, isolation_level=None)
            other = sqlite3.connect(path, timeout=0.05)
            try:
                holder.execute('CREATE TABLE t(x)')
                holder.execute('BEGIN EXCLUSIVE')
                with self.assertRaises(sqlite3.OperationalError) as caught:
                    other.execute('SELECT * FROM t').fetchall()
                self.assertTrue(db_busy(caught.exception))
            finally:
                holder.execute('ROLLBACK')
                holder.close()
                other.close()


class PatientStoreTests(unittest.TestCase):
    def setUp(self):
        FakeStore.opened = []
        self.now = [0.0]
        self.sleeps = []
        patcher = patch.object(browser_import, 'Store', FakeStore)
        patcher.start()
        self.addCleanup(patcher.stop)

    def patient(self, **kwargs):
        def sleep(seconds):
            self.sleeps.append(seconds)
            self.now[0] += seconds
        return PatientStore('C:/x/data/database.sqlite3', sleep=sleep, clock=lambda: self.now[0], **kwargs)

    def test_busy_step_is_retried_on_a_fresh_connection_with_ten_second_waits(self):
        db = self.patient()
        calls = []

        def action(store):
            calls.append(store)
            if len(calls) <= 2:
                self.now[0] += browser_import.MERUHEN_DB_WAIT  # 1回の待ちは今までどおり10秒
                raise locked()
            return 'saved'

        self.assertEqual(db.run(action), 'saved')
        self.assertEqual(db.waits, 2)
        self.assertEqual(len(FakeStore.opened), 3, '失敗した接続は閉じて開き直す')
        self.assertTrue(all(store.closed for store in FakeStore.opened[:2]))
        self.assertTrue(all(store.timeout == browser_import.MERUHEN_DB_WAIT for store in FakeStore.opened))
        self.assertEqual(len(self.sleeps), 2)
        self.assertTrue(all(1.0 <= seconds <= 6.0 for seconds in self.sleeps), self.sleeps)
        db.close()
        self.assertTrue(FakeStore.opened[-1].closed)

    def test_pauses_vary_between_windows_and_grow_with_each_retry(self):
        bounds = []
        db = self.patient(pause=lambda low, high: bounds.append((low, high)) or low)
        tries = iter(range(7))

        def action(store):
            if next(tries) < 6:
                raise locked()
            return 'ok'

        self.assertEqual(db.run(action), 'ok')
        self.assertEqual(bounds, [(1.0, 2.0), (1.0, 3.0), (1.0, 4.0), (1.0, 5.0), (1.0, 6.0), (1.0, 6.0)])

    def test_later_steps_reuse_the_connection_and_earlier_steps_are_not_repeated(self):
        db = self.patient()
        done = []
        db.run(lambda store: done.append('read'))
        db.run(lambda store: done.append('save'))
        state = {'failed': False}

        def next_step(store):
            if not state['failed']:
                state['failed'] = True
                raise locked()
            done.append('next')

        db.run(next_step)
        self.assertEqual(done, ['read', 'save', 'next'], '保存のあとで失敗しても、保存はやり直さない')
        self.assertEqual(len(FakeStore.opened), 2)

    def test_gives_up_after_the_limit_and_closes(self):
        db = self.patient(limit=30.0)

        def action(store):
            self.now[0] += browser_import.MERUHEN_DB_WAIT
            raise locked()

        with self.assertRaises(sqlite3.OperationalError):
            db.run(action)
        self.assertLessEqual(self.now[0], 30.0 + browser_import.MERUHEN_DB_WAIT)
        self.assertIsNone(db.store)
        self.assertTrue(all(store.closed for store in FakeStore.opened))

    def test_other_errors_stop_at_once(self):
        db = self.patient()
        with self.assertRaises(sqlite3.OperationalError):
            db.run(lambda store: (_ for _ in ()).throw(sqlite3.OperationalError('no such table: days')))
        with self.assertRaises(ValueError):
            db.run(lambda store: (_ for _ in ()).throw(ValueError('取り消し控えの件数が一致しません。')))
        self.assertEqual(self.sleeps, [])

    def test_limit_is_five_minutes_and_each_wait_stays_ten_seconds(self):
        self.assertEqual(browser_import.MERUHEN_DB_BUSY_LIMIT, 300.0)
        self.assertEqual(browser_import.MERUHEN_DB_WAIT, 10.0)


class SaveWhileDatabaseIsBusyTests(unittest.TestCase):
    """実際の SQLite で、ほかの処理が本体DBを読み続けている間（書き出しの写しなど）に保存する。"""

    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.db_path = self.folder / 'data' / 'database.sqlite3'
        self.db_path.parent.mkdir()
        for name, value in (('MERUHEN_DB_WAIT', 0.2),
                            ('PatientStore', partial(PatientStore, pause=lambda low, high: random.uniform(0.02, 0.08)))):
            patcher = patch.object(browser_import, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.errors = []
        patcher = patch('tkinter.messagebox.showerror', lambda title, text, **kwargs: self.errors.append((title, text)))
        patcher.start()
        self.addCleanup(patcher.stop)

    def hold_a_long_read(self, until, limit=30.0):
        """書き出しが本体DBを丸ごと写している間のように、読み取りの鍵を持ち続ける。

        秒数では離さず、until() が真になったら（保存が使用中で一度失敗したら など）離す。2026-12-04 の CI（Windows）で、
        1.5秒で離していたら、遅い実行で1つの窓が離したあとに保存を始めて「待たなかった」と落ちた（CI 47213843318）。
        limit 秒たっても真にならなければ離して、試験が止まらないようにする。返す dict の held が、真になるまで持てたか。"""
        holder = sqlite3.connect(self.db_path, isolation_level=None, check_same_thread=False)
        holder.execute('BEGIN')
        holder.execute('SELECT count(*) FROM days').fetchone()
        state = {}

        def watch():
            deadline = time.monotonic() + limit
            while not until() and time.monotonic() < deadline:
                time.sleep(0.01)
            state['held'] = bool(until())
            holder.execute('COMMIT')
            holder.close()

        thread = threading.Thread(target=watch)
        thread.start()
        self.addCleanup(thread.join)
        return state, thread

    def test_graph_waits_for_the_long_read_and_saves_once_with_the_right_undo(self):
        payload = graph_payload()
        store = Store(self.db_path)
        store.save([row(rack=payload['rack'])])
        before = store.payload_map([('nagamachiminami', '2026-09-13', 'テスト', int(payload['rack']))])
        store.close()
        payload_file = self.folder / 'payload.json'
        payload_file.write_text(json.dumps(payload), encoding='utf-8')
        signals = []
        saves = []
        original_save = Store.save

        busy = []

        def counted_save(self_, rows, *args, **kwargs):
            saves.append(len(rows))
            try:
                return original_save(self_, rows, *args, **kwargs)
            except sqlite3.OperationalError:
                busy.append(True)
                raise

        state, holding = self.hold_a_long_read(lambda: busy)   # 保存が使用中で一度失敗するまで読み続ける
        with patch.object(browser_import, '_write_advance_signal', lambda message, next_url=None, **kw: signals.append(message)), \
                patch.object(Store, 'save', counted_save):
            browser_import._confirm_graph(str(payload_file), self.db_path, self.folder / 'reports')
        holding.join()
        self.assertTrue(state['held'], '保存が使用中で失敗するまで、読み取りの鍵を持っていた')
        self.assertEqual(self.errors, [], 'ダイアログを出さない')
        self.assertEqual(len(signals), 1)
        self.assertIn('保存しました', signals[0])
        self.assertGreaterEqual(len(saves), 2, '使用中で失敗した保存をやり直した')
        check = Store(self.db_path)
        try:
            saved = check.rows('2026-09-13', None, 'nagamachiminami')
        finally:
            check.close()
        self.assertEqual(len(saved), 1)
        self.assertIn('graph_measurement', saved[0])
        undo = json.loads((self.db_path.parent / UNDO_NAME).read_text(encoding='utf-8'))
        self.assertEqual(undo['entries'][0]['previous'], before[0], '取り消しの控えは保存する前の値')
        log = (self.db_path.parent / 'errors.log').read_text(encoding='utf-8')
        self.assertIn('meruhen.save.db_busy', log)
        self.assertNotIn('meruhen.save.unexpected', log)

    def test_a_busy_lookup_after_the_save_does_not_save_twice(self):
        payload = graph_payload()
        store = Store(self.db_path)
        store.save([row(rack=payload['rack'])])
        store.close()
        payload_file = self.folder / 'payload.json'
        payload_file.write_text(json.dumps(payload), encoding='utf-8')
        signals, saves = [], []
        original_save, original_next = Store.save, browser_import._next_step
        failed = []

        def counted_save(self_, rows, *args, **kwargs):
            saves.append(len(rows))
            return original_save(self_, rows, *args, **kwargs)

        def flaky_next(*args, **kwargs):
            if not failed:
                failed.append(True)
                raise locked()
            return original_next(*args, **kwargs)

        with patch.object(browser_import, '_write_advance_signal', lambda message, next_url=None, **kw: signals.append(message)), \
                patch.object(Store, 'save', counted_save), patch.object(browser_import, '_next_step', flaky_next):
            browser_import._confirm_graph(str(payload_file), self.db_path, self.folder / 'reports')
        self.assertEqual(saves, [1])
        self.assertEqual(len(signals), 1)
        self.assertEqual(self.errors, [])

    def test_six_windows_saving_at_once_during_a_long_read_all_succeed(self):
        Store(self.db_path).close()
        windows = [browser_import.PatientStore(self.db_path) for _number in range(6)]
        # 6窓のどれもが一度は使用中で待つまで読み続ける（時間で離すと、遅い実行で待たずに済む窓が出た）
        state, holding = self.hold_a_long_read(lambda: all(db.waits >= 1 for db in windows))
        results, failures = [], []

        def window(number):
            db = windows[number]
            try:
                db.run(lambda store: store.save([row(rack=100 + number)]))
                results.append((number, db.waits))
            except Exception as error:  # noqa: BLE001
                failures.append((number, error))
            finally:
                db.close()

        threads = [threading.Thread(target=window, args=(number,)) for number in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
        holding.join()
        self.assertTrue(state['held'], '6窓とも使用中で待つまで、読み取りの鍵を持っていた')
        self.assertEqual(failures, [])
        self.assertEqual(sorted(number for number, _waits in results), list(range(6)))
        self.assertTrue(all(waits >= 1 for _number, waits in results), results)
        check = Store(self.db_path)
        try:
            self.assertEqual(sorted(int(r['rack']) for r in check.rows('2026-09-13', None, 'nagamachiminami')),
                             [100 + number for number in range(6)])
        finally:
            check.close()


class GiveUpMessageTests(unittest.TestCase):
    def test_busy_to_the_end_says_so_and_other_errors_stay_unexpected(self):
        shown = []

        class Box:
            @staticmethod
            def showerror(title, text, parent=None):
                shown.append((title, text))

        class Root:
            @staticmethod
            def get():
                return None

        with tempfile.TemporaryDirectory(dir=HERE) as folder:
            db_path = Path(folder) / 'database.sqlite3'
            browser_import._show_unexpected(Box, Root, db_path, locked())
            browser_import._show_unexpected(Box, Root, db_path, KeyError('rack'))
            log = (Path(folder) / 'errors.log').read_text(encoding='utf-8')
        self.assertEqual(shown[0][0], '保存できませんでした')
        self.assertIn('5分', shown[0][1])
        self.assertIn('この台から取り直します', shown[0][1])
        self.assertEqual(shown[1][0], '予期しないエラー')
        self.assertIn('meruhen.save.db_busy_gave_up', log)
        self.assertIn('meruhen.save.unexpected', log)


class SaveProcessesUsePatientStoreTests(unittest.TestCase):
    def test_table_and_graph_saves_go_through_patient_store(self):
        import inspect
        for function in (browser_import._confirm_table, browser_import._confirm_graph):
            source = inspect.getsource(function)
            self.assertIn('PatientStore(db_path)', source)
            self.assertNotIn('Store(db_path', source.replace('PatientStore(db_path)', ''))
            self.assertIn('_show_unexpected(', source)


if __name__ == '__main__':
    unittest.main()
