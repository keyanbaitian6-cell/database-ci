"""本体DBを WAL にし、1回整理する（2026-12-04 利用者「codexとclaudeに割り振ろう、全部やるよ」、案①・⑤）。

今までの方式（ロールバックジャーナル）では、書き出し前の写し（本体DBを丸ごと写す。8.9秒かかったことがある）などの
読み込みが続く間、保存が待たされた（12/4 0:39「database is locked」）。WAL では読み込みと保存が互いを待たない。
WAL では保存がまず「名前-wal」へ入り、本体ファイルの更新時刻はすぐには変わらないので、更新時刻で変化を見る所も直した。
"""
import io
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
from contextlib import closing, redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import browser_import
import compact_database
import core
import daily_learning_runtime
import meruhen_bulk
from core import Store, db_changed_at, enable_wal
from test_meruhen_db_busy import graph_payload, row

HERE = Path(__file__).parents[1]


def mode(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute('PRAGMA journal_mode').fetchone()[0]


class Folder(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.db_path = self.folder / 'data' / 'database.sqlite3'
        self.db_path.parent.mkdir()

    def connect(self, **kwargs):
        db = sqlite3.connect(self.db_path, isolation_level=None, check_same_thread=False, **kwargs)
        self.addCleanup(db.close)
        return db


class EnableWalTests(Folder):
    def test_switches_once_and_stays(self):
        Store(self.db_path).close()
        self.assertEqual(mode(self.db_path), 'delete')
        self.assertTrue(enable_wal(self.db_path))
        self.assertEqual(mode(self.db_path), 'wal')
        self.assertTrue(enable_wal(self.db_path), '済んでいれば何もしないで True')
        store = Store(self.db_path)   # 方式はファイルに残る
        store.close()
        self.assertEqual(mode(self.db_path), 'wal')

    def test_does_not_wait_while_another_connection_is_reading_and_keeps_the_old_mode(self):
        Store(self.db_path).close()
        holder = self.connect()
        holder.execute('BEGIN')
        holder.execute('SELECT count(*) FROM days').fetchone()
        started = time.monotonic()
        self.assertFalse(enable_wal(self.db_path))
        self.assertLess(time.monotonic() - started, 1.0, '待たずにあきらめる')
        holder.execute('COMMIT')
        self.assertEqual(mode(self.db_path), 'delete')
        self.assertTrue(enable_wal(self.db_path), '使い終われば切り替わる')

    def test_missing_file_is_not_created(self):
        self.assertFalse(enable_wal(self.db_path))
        self.assertFalse(self.db_path.exists())

    def test_the_pc_app_switches_at_start_and_watches_the_wal_time(self):
        source = (HERE / 'app.py').read_text(encoding='utf-8')
        self.assertIn('enable_wal(DATA_DIR / \'database.sqlite3\')', source)
        self.assertIn('    switch_to_wal()\n', source)
        self.assertIn("history_check_key(db_changed_at(DATA_DIR / 'database.sqlite3'), weeks)", source)
        self.assertIn('stamp = db_changed_at(path)', source)
        self.assertNotIn("(DATA_DIR / 'database.sqlite3').stat().st_mtime", source)


class SaveWithWalTests(Folder):
    """WAL では、長い読み込みの間も保存が待たされない。保存どうしは今までどおり、待ってやり直す（案A）。"""

    def setUp(self):
        super().setUp()
        for name, value in (('MERUHEN_DB_WAIT', 0.2),):
            patcher = patch.object(browser_import, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.errors = []
        patcher = patch('tkinter.messagebox.showerror', lambda title, text, **kwargs: self.errors.append((title, text)))
        patcher.start()
        self.addCleanup(patcher.stop)
        Store(self.db_path).close()
        self.assertTrue(enable_wal(self.db_path))

    def hold(self, statement, until, limit=20.0):
        """別の接続が鍵を持ち続ける。秒数では離さず、until() が真になったら離す（遅いCIでも同じ結果。CI 47213843318 で、
        時間で区切った案Aの試験が落ちた）。limit 秒たっても真にならなければ離す。返す dict の held が、真になるまで持てたか。"""
        holder = self.connect()
        holder.execute(statement)
        holder.execute('SELECT count(*) FROM days').fetchone()
        state = {}

        def watch():
            deadline = time.monotonic() + limit
            while not until() and time.monotonic() < deadline:
                time.sleep(0.01)
            state['held'] = bool(until())
            holder.execute('COMMIT')

        thread = threading.Thread(target=watch)
        thread.start()
        self.addCleanup(thread.join)
        return state, thread

    def test_a_graph_saves_at_once_during_a_long_read(self):
        payload = graph_payload()
        store = Store(self.db_path)
        store.save([row(rack=payload['rack'])])
        store.close()
        payload_file = self.folder / 'payload.json'
        payload_file.write_text(json.dumps(payload), encoding='utf-8')
        signals, finished = [], []
        state, holding = self.hold('BEGIN', lambda: finished)   # 書き出し前の写しのように、保存が終わるまで読み続ける
        with patch.object(browser_import, '_write_advance_signal', lambda message, next_url=None, **kw: signals.append(message)):
            browser_import._confirm_graph(str(payload_file), self.db_path, self.folder / 'reports')
        finished.append(True)
        holding.join()
        self.assertTrue(state['held'], '読み込みが続いている間に保存が終わった（読み込みの終わりを待たない）')
        self.assertEqual(self.errors, [])
        self.assertEqual(len(signals), 1)
        self.assertIn('保存しました', signals[0])
        log = self.db_path.parent / 'errors.log'
        self.assertFalse(log.exists() and 'meruhen.save.db_busy' in log.read_text(encoding='utf-8'), '待ちもやり直しも無い')
        check = Store(self.db_path)
        try:
            self.assertIn('graph_measurement', check.rows('2026-09-13', None, 'nagamachiminami')[0])
        finally:
            check.close()

    def test_six_windows_save_during_a_long_read_without_waiting_for_it(self):
        results, failures = [], []
        state, holding = self.hold('BEGIN', lambda: len(results) + len(failures) == 6)

        def window(number):
            db = browser_import.PatientStore(self.db_path, pause=lambda low, high: 0.02)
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
        self.assertTrue(state['held'], '6台とも、読み込みが終わる前に保存できた')
        self.assertEqual(failures, [])
        self.assertEqual(sorted(results), [(number, 0) for number in range(6)], '待ちもやり直しも無い')

    def test_two_saves_at_once_still_wait_and_retry(self):
        db = browser_import.PatientStore(self.db_path, pause=lambda low, high: 0.05)
        # 別の窓が保存している最中（保存どうしは順番）。こちらが一度待つまで書き込みの鍵を持つ
        state, holding = self.hold('BEGIN IMMEDIATE', lambda: db.waits >= 1)
        try:
            db.run(lambda store: store.save([row(rack=7)]))
            holding.join()
            self.assertTrue(state['held'])
            self.assertGreaterEqual(db.waits, 1)
        finally:
            db.close()


class ChangedAtTests(Folder):
    """WAL では保存がまず -wal に入るので、本体と -wal の新しい方の時刻で「変わったか」を見る。"""

    def setUp(self):
        super().setUp()
        Store(self.db_path).close()
        self.assertTrue(enable_wal(self.db_path))
        self.old = time.time() - 3600
        os.utime(self.db_path, (self.old, self.old))
        # 開いたままの接続があると、-wal は本体へ写し込まれずに残る（窓・PCアプリが開いている間と同じ）
        self.writer = self.connect()
        self.writer.execute('PRAGMA wal_autocheckpoint=0')
        self.writer.execute('SELECT count(*) FROM sqlite_master').fetchone()   # 一度読んで、WAL を開いた状態にする
        store = Store(self.db_path)
        store.save([row(rack=5)])
        store.close()
        self.wal = Path(str(self.db_path) + '-wal')

    def test_the_wal_time_counts_when_it_has_writes(self):
        self.assertGreater(self.wal.stat().st_size, 0)
        self.assertAlmostEqual(self.db_path.stat().st_mtime, self.old, delta=1)
        self.assertGreater(db_changed_at(self.db_path), self.old + 1800)

    def test_an_empty_wal_or_no_wal_uses_the_file_time(self):
        other = self.folder / 'other.sqlite3'
        Store(other).close()
        os.utime(other, (self.old, self.old))
        self.assertAlmostEqual(db_changed_at(other), self.old, delta=1)
        Path(str(other) + '-wal').write_bytes(b'')   # 読み取り専用の接続が作るだけの空の -wal
        self.assertAlmostEqual(db_changed_at(other), self.old, delta=1)
        with self.assertRaises(OSError):
            db_changed_at(self.folder / 'missing.sqlite3')

    def exported_at(self, at):
        (self.db_path.parent / 'backup-output-meruhen.json').write_text(json.dumps(
            {'version': 1, 'source': 'meruhen', 'products': {}, 'stores': [],
             'last_success_at': datetime.fromtimestamp(at).astimezone().isoformat()}), encoding='utf-8')

    def test_bulk_sees_saves_that_are_only_in_the_wal(self):
        self.exported_at(self.old + 600)
        self.assertTrue(meruhen_bulk.has_unexported_saves(self.db_path.parent, self.db_path, margin=0),
                        '書き出しのあとの保存は -wal にしか無いが、未書き出しと分かる')
        self.exported_at(time.time() + 600)
        self.assertFalse(meruhen_bulk.has_unexported_saves(self.db_path.parent, self.db_path, margin=0),
                         '書き出しのあとに保存が無ければ書き出さない（状態が読めたうえでの判定）')

    def test_daily_learning_sees_saves_that_are_only_in_the_wal(self):
        stamp, written = daily_learning_runtime._source_stamp(self.db_path.parent, 'meruhen', '2026-09-14')
        self.assertGreater(written, self.old + 1800)
        self.assertEqual(stamp, written)


class SnapshotWithWalTests(Folder):
    """WAL の本体DBから写す（書き出し・日次学習）とき、-wal にしか無い保存も写る。"""

    def setUp(self):
        super().setUp()
        store = Store(self.db_path)
        store.save([row(rack=1)])
        store.close()

    def keep_wal(self):
        writer = self.connect()
        writer.execute('PRAGMA wal_autocheckpoint=0')
        writer.execute('SELECT count(*) FROM sqlite_master').fetchone()
        store = Store(self.db_path)
        store.save([row(rack=2)])
        store.close()
        self.assertGreater(Path(str(self.db_path) + '-wal').stat().st_size, 0)

    def test_output_snapshot_reads_saves_in_the_wal(self):
        self.assertTrue(enable_wal(self.db_path))
        self.keep_wal()
        with core.snapshot_store(self.db_path) as store:
            self.assertEqual(sorted(int(r['rack']) for r in store.rows('2026-09-13', None, 'nagamachiminami')), [1, 2])

    def test_daily_learning_copies_a_wal_database_at_once(self):
        self.assertTrue(enable_wal(self.db_path))
        self.keep_wal()
        clock = iter(range(0, 10_000_000, 1000))
        # 60秒の締め切りがすぐ過ぎる時計でも、WAL は一度に写すので途中で止まらない
        with patch.object(daily_learning_runtime.time, 'monotonic', lambda: next(clock)):
            rows = daily_learning_runtime.read_database(self.db_path, 'days')
        self.assertEqual(sorted(int(r['rack']) for r in rows), [1, 2])

    def test_daily_learning_still_copies_the_old_mode_in_small_steps(self):
        # 今までの方式では少しずつ写し、1回ごとに60秒の締め切りを確かめる（締め切りが過ぎた時計なら止まる）
        clock = iter(range(0, 10_000_000, 1000))
        with patch.object(daily_learning_runtime.time, 'monotonic', lambda: next(clock)):
            with self.assertRaises(TimeoutError):
                daily_learning_runtime.read_database(self.db_path, 'days')


class CompactTests(Folder):
    """①：1回だけの整理（VACUUM）と WAL への切り替え（compact_database.py）。"""

    def setUp(self):
        super().setUp()
        store = Store(self.db_path)
        store.save([row(rack=number) for number in range(2000)])
        store.db.execute("DELETE FROM days WHERE rack >= 500")
        store.db.commit()
        store.close()
        with closing(sqlite3.connect(self.db_path)) as db:
            self.free_before = db.execute('PRAGMA freelist_count').fetchone()[0]
        self.assertGreater(self.free_before, 0)
        self.size_before = self.db_path.stat().st_size

    def test_compacts_keeps_a_copy_and_switches_to_wal(self):
        result = compact_database.compact(self.db_path, self.folder / 'backups', now=datetime(2026, 12, 4, 7, 0, 0))
        self.assertEqual(result['backup'], self.folder / 'backups' / 'database.pre-compact-20261204-070000.sqlite3')
        self.assertEqual(result['integrity'], ['ok'])
        self.assertTrue(result['counts_match'])
        self.assertEqual(result['counts']['days'], 500)
        self.assertEqual(result['journal_mode'], 'wal')
        self.assertLess(result['after_bytes'], self.size_before)
        self.assertEqual(result['after_free_bytes'], 0)
        with closing(sqlite3.connect(result['backup'])) as copy:
            self.assertEqual(copy.execute('SELECT COUNT(*) FROM days').fetchone()[0], 500)
            self.assertEqual(copy.execute('PRAGMA freelist_count').fetchone()[0], self.free_before, '写しは整理前のまま')
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(compact_database.main([str(self.db_path), '--backup-dir', str(self.folder / 'backups2')]), 0)
        self.assertIn('書き込み方式：wal', out.getvalue())
        self.assertIn('整合性：ok', out.getvalue())

    def test_refuses_without_changes_while_another_connection_reads(self):
        holder = self.connect()
        holder.execute('BEGIN')
        holder.execute('SELECT count(*) FROM days').fetchone()
        with self.assertRaises(compact_database.Refused) as caught:
            compact_database.compact(self.db_path, self.folder / 'backups')
        self.assertIn('PCアプリと取り込み窓を閉じてから', str(caught.exception))
        holder.execute('COMMIT')
        with closing(sqlite3.connect(self.db_path)) as db:
            self.assertEqual(db.execute('PRAGMA freelist_count').fetchone()[0], self.free_before)
        self.assertEqual(mode(self.db_path), 'delete')
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(compact_database.main([str(self.db_path), '--backup-dir', str(self.folder / 'b')]), 0,
                             '使い終われば整理できる')

    def test_refuses_before_copying_when_the_disk_is_short(self):
        short = type('Usage', (), {'free': self.size_before})()
        with self.assertRaises(compact_database.Refused) as caught:
            compact_database.compact(self.db_path, self.folder / 'backups', disk_usage=lambda _path: short)
        self.assertIn('空き容量が足りません', str(caught.exception))
        self.assertFalse((self.folder / 'backups').exists())
        self.assertEqual(mode(self.db_path), 'delete')


if __name__ == '__main__':
    unittest.main()
