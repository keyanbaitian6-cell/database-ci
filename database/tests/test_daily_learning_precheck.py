"""全体を読む前の「取り込み待ち」の軽い判定（2026-12-10 利用者「上から順にやっていき、クオリティを落としそうな場合は
落とさない方法をさらに検討し修正まで」、案C）。

軽い判定（light_ready）は、全体を読んだときの ready() と同じ答えでなければならない。違うと、そろっている晩に
予測を保存しない（または、そろっていない晩に保存する）ことになる。ここでは同じ原本で両方を動かして比べる。
"""
import contextlib
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

import daily_learning as d
import daily_learning_runtime as runtime

TARGET = '2026-11-20'
PREV = '2026-11-19'


def row(day, rack, store='nagamachiminami', machine='試験機', games=4000, win=True):
    return dict(day=day, rack=rack, store=store, machine=machine, games=games, bb=20, rb=10,
                max_hold=2000, jo_net=100 if win else -100,
                graph_measurement=dict(baseline_y=50, end_y=25 if win else 75, peak_y=20, trough_y=80))


def write_db(path, rows, *, wal=True, column=None):
    """本体DBと同じ形（列 store・day・machine・rack と中身 payload）。column で列だけ別の値にできる。"""
    db = sqlite3.connect(path)
    if wal:
        db.execute('PRAGMA journal_mode=WAL')
    db.execute('CREATE TABLE days(store TEXT, day TEXT, machine TEXT, rack INTEGER, payload TEXT, '
               'PRIMARY KEY(store, day, machine, rack))')
    for r in rows:
        cols = (column or (lambda x: x))(dict(r))
        db.execute('INSERT INTO days VALUES (?,?,?,?,?)',
                   (cols['store'], cols['day'], cols['machine'], cols['rack'], json.dumps(r, ensure_ascii=False)))
    db.commit()
    return db


def week(store, racks, days=range(1, 9), **kwargs):
    return [row(d.shift(PREV, -n), rack, store=store, **kwargs) for n in days for rack in racks]


def full_ready(data_dir, stores):
    rows, _ = runtime.load_inputs(data_dir, TARGET, ('meruhen',))
    return {s: runtime.ready(rows, TARGET, (s,)) for s in stores}


SCENARIOS = {
    # 名前: 長町南・幸町の行
    '前日なし': week('nagamachiminami', range(1, 11)) + week('saiwaichou', range(1, 11)),
    '前日が9割未満': (week('nagamachiminami', range(1, 11)) + [row(PREV, r) for r in range(1, 9)]
                    + week('saiwaichou', range(1, 11)) + [row(PREV, r, store='saiwaichou') for r in range(1, 9)]),
    '前日の使える台0': (week('nagamachiminami', range(1, 11)) + [row(PREV, r, games=0) for r in range(1, 11)]
                     + week('saiwaichou', range(1, 11))),
    '片方だけそろう': (week('nagamachiminami', range(1, 11)) + [row(PREV, r) for r in range(1, 11)]
                    + week('saiwaichou', range(1, 11))),
    'どちらもそろう': (week('nagamachiminami', range(1, 11)) + [row(PREV, r) for r in range(1, 11)]
                    + week('saiwaichou', range(1, 11)) + [row(PREV, r, store='saiwaichou') for r in range(1, 11)]),
    # 表示しない機種（幸町の海皇覚醒）だけが前日にある：全体の読み込みでも外すので「前日データが不足」
    '前日は表示しない機種だけ': (week('saiwaichou', range(1, 11))
                          + [row(PREV, r, store='saiwaichou', machine='P聖闘士星矢海皇覚醒') for r in range(1, 11)]),
    # 8日より前と、入力期間の外（211日前）の行は判定に入らない
    '古い行が多い': (week('nagamachiminami', range(1, 11), days=range(9, 40)) + [row(PREV, r) for r in range(1, 11)]
                  + [row(d.shift(TARGET, -211), r) for r in range(1, 50)]),
}


class LightReadyTests(unittest.TestCase):
    def test_light_ready_gives_the_same_answer_as_reading_everything(self):
        stores = ['nagamachiminami', 'saiwaichou']
        for name, rows in SCENARIOS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as temp:
                db = write_db(Path(temp) / 'database.sqlite3', rows)
                try:
                    light, count = runtime.light_ready(temp, TARGET, 'meruhen', stores)
                    self.assertEqual(light, full_ready(temp, stores))
                    self.assertLessEqual(count, len(rows))
                finally:
                    db.close()

    def test_a_row_whose_columns_differ_from_its_contents_falls_back_to_reading_everything(self):
        # 列 day で絞るので、中身の day と違う行が1行でもあれば使わない（その行を見落とすおそれがある）。
        rows = SCENARIOS['前日なし'] + [row(PREV, 1)]
        def shifted(c):
            if c['day'] == PREV:
                c['day'] = d.shift(PREV, -30)       # 列だけ古い日になっている（中身は前日）
            return c
        with tempfile.TemporaryDirectory() as temp:
            db = write_db(Path(temp) / 'database.sqlite3', rows, column=shifted)
            try:
                self.assertIsNone(runtime.light_ready(temp, TARGET, 'meruhen', ['nagamachiminami']))
            finally:
                db.close()
        with tempfile.TemporaryDirectory() as temp:
            def other_store(c):
                if c['store'] == 'saiwaichou' and c['rack'] == 500:
                    c['store'] = 'nagamachiminami'      # 列だけ別の店になっている（中身は幸町）
                return c
            rows = SCENARIOS['前日が9割未満'] + [row(PREV, 500, store='saiwaichou')]
            db = write_db(Path(temp) / 'database.sqlite3', rows, column=other_store)
            try:
                self.assertIsNone(runtime.light_ready(temp, TARGET, 'meruhen', ['nagamachiminami']))
            finally:
                db.close()

    def test_not_wal_or_other_sources_or_missing_file_fall_back(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertIsNone(runtime.light_ready(temp, TARGET, 'meruhen', ['nagamachiminami']), 'ファイルが無い')
            write_db(Path(temp) / 'database.sqlite3', SCENARIOS['前日なし'], wal=False).close()
            self.assertIsNone(runtime.light_ready(temp, TARGET, 'meruhen', ['nagamachiminami']), 'WAL でない')
            self.assertIsNone(runtime.light_ready(temp, TARGET, 'pscube', ['pscube:c740601:20']), 'P’s CUBE の保存')

    def test_light_ready_does_not_change_the_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'database.sqlite3'
            db = write_db(path, SCENARIOS['前日なし'])
            try:
                before = path.read_bytes()
                runtime.light_ready(temp, TARGET, 'meruhen', ['nagamachiminami'])
                self.assertEqual(path.read_bytes(), before)
            finally:
                db.close()


class RunWithLightReadyTests(unittest.TestCase):
    NOW = datetime.fromisoformat(TARGET + 'T00:30:00+09:00')

    def run_both(self, rows, *, due=()):
        """軽い判定ありとなしで _run を動かし、(あり, なし, 全体を読んだ回数) を返す。P’s CUBE の保存は無い（両方とも処理失敗）。"""
        docs, reads = [], []
        real = runtime.read_database
        for enabled in (True, False):
            with tempfile.TemporaryDirectory() as temp:
                db = write_db(Path(temp) / 'database.sqlite3', rows)
                try:
                    with contextlib.ExitStack() as stack:
                        stack.enter_context(mock.patch.object(
                            runtime, 'read_database', side_effect=lambda *a, on=enabled: reads.append(on) or real(*a)))
                        stack.enter_context(mock.patch.object(runtime, 'due_outcomes', return_value=list(due)))
                        if not enabled:
                            stack.enter_context(mock.patch.object(runtime, 'light_ready', return_value=None))
                        doc = runtime._run(Path(temp), clock=lambda: self.NOW, sync=False)
                    trace = (Path(temp) / 'daily-learning' / runtime.TRACE_NAME).read_text(encoding='utf-8')
                    docs.append((doc['status'], trace))
                finally:
                    db.close()
        return docs[0], docs[1], reads

    def test_no_store_ready_skips_the_full_read_with_the_same_status(self):
        (light, light_trace), (full, _), reads = self.run_both(SCENARIOS['前日の使える台0'])
        self.assertEqual(light, full, '店ごとの文は、全体を読んだときと同じ')
        self.assertIn('長町南：取り込み待ち：長町南の前日データに使える台がありません', light)
        self.assertIn('幸町：取り込み待ち：幸町の前日データが不足しています', light)
        self.assertEqual(reads, [False], '軽い判定ありでは全体を読まない')
        self.assertIn('原本を軽く確かめました：meruhen・', light_trace)

    def test_one_ready_store_reads_everything_as_before(self):
        (light, light_trace), (full, _), reads = self.run_both(SCENARIOS['片方だけそろう'])
        self.assertEqual(reads, [True, False], 'そろった店があれば、今までどおり全体を読む')
        self.assertNotIn('原本を軽く確かめました', light_trace)
        self.assertIn('幸町：取り込み待ち：幸町の前日データが不足しています', light)
        self.assertEqual(light.split('／')[1], full.split('／')[1])

    def test_due_outcomes_for_the_source_read_everything(self):
        # 結果の記録には全体の行が要る。
        with mock.patch.object(runtime, 'light_ready', side_effect=AssertionError('軽い判定を使った')):
            for key in ('2026-11-10|saiwaichou', '2026-11-10'):
                with self.subTest(key), tempfile.TemporaryDirectory() as temp:
                    db = write_db(Path(temp) / 'database.sqlite3', SCENARIOS['前日なし'])
                    try:
                        with mock.patch.object(runtime, 'due_outcomes', return_value=[key]), \
                                mock.patch.object(runtime, 'record_outcomes', return_value=[]), \
                                mock.patch.object(runtime, 'decisions', return_value=None):
                            runtime._run(Path(temp), clock=lambda: self.NOW, sync=False)
                    finally:
                        db.close()

    def test_a_failed_light_check_reads_everything(self):
        with tempfile.TemporaryDirectory() as temp:
            db = write_db(Path(temp) / 'database.sqlite3', SCENARIOS['前日なし'])
            try:
                with mock.patch.object(runtime, 'light_ready', side_effect=sqlite3.OperationalError('壊れた')):
                    doc = runtime._run(Path(temp), clock=lambda: self.NOW, sync=False)
                self.assertIn('長町南：取り込み待ち：長町南の前日データが不足しています', doc['status'])
                self.assertIn('軽い判定', (Path(temp) / 'errors.log').read_text(encoding='utf-8'))
            finally:
                db.close()


if __name__ == '__main__':
    unittest.main()
