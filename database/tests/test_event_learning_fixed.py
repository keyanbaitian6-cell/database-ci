"""2026-12-23 の点検（指摘3〜9）の再発防止：固定の条件・版・共通の規則・3連・キャッシュ・書き終えた印。"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from itertools import combinations
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import event_candidates as ec  # noqa: E402
import event_learning as el  # noqa: E402
import tests.test_event_learning as base_tests  # noqa: E402（クラスを直に読み込むと、その試験がここでも流れる）
from tests.test_event_learning import _make_day_rows, _meruhen_row, _prior_event  # noqa: E402

TARGET = '2026-07-13'
STORE = 'saiwaichou'


class FixedPredictionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.rows, self.events = [], {}
        for n in range(1, 42):
            day = el.shift_day(TARGET, -n)
            if n % 5 == 0:
                self.events[(STORE, day)] = _prior_event('新テスト取材', day)
            self.rows += _make_day_rows(STORE, day, jug_plus=9 if n % 5 == 0 else 3, hana_plus=4, at_plus=4)
        for n in range(-1, 2):
            day = el.shift_day(TARGET, n)
            self.events[(STORE, day)] = _prior_event('新テスト取材', el.shift_day(TARGET, -1))

    def run_at(self, rows, stamp):
        base_tests.TestEndToEndLearningAndGasProjection()._write_dbs(self.data, rows, [], self.events)
        return ec.run(self.data, sync=False, clock=lambda: datetime.fromisoformat(stamp + '+09:00'))

    def saved(self, table):
        db = sqlite3.connect(self.data / 'event-learning' / 'state.sqlite3')
        try:
            return db.execute(f'SELECT key, target, payload FROM {table} ORDER BY key').fetchall()
        finally:
            db.close()

    def without_previous_day(self, keep=0):
        last = el.shift_day(TARGET, -1)
        return [r for r in self.rows if r['day'] != last] + [r for r in self.rows if r['day'] == last][:keep]

    def test_not_fixed_until_the_previous_day_is_complete(self):
        for keep in (0, 12):   # 前日分が無い／取り込み途中（30台中12台）
            doc = self.run_at(self.without_previous_day(keep), f'{TARGET}T00:40:00')['document']
            self.assertTrue(doc['days'], '画面の候補は今までどおり出す')
            self.assertEqual(self.saved('rule_predictions'), [])
            self.assertEqual(self.saved('model_predictions'), [])
        self.run_at(self.rows, f'{TARGET}T02:00:00')
        for table in ('rule_predictions', 'model_predictions'):
            got = self.saved(table)
            self.assertTrue(got)
            for key, _target, payload in got:
                self.assertTrue(key.endswith('|' + el.PREDICTION_VERSION))
                self.assertEqual(json.loads(payload)['input_day'], el.shift_day(TARGET, -1))

    def test_the_day_after_the_target_is_shown_but_not_fixed(self):
        doc = self.run_at(self.rows, f'{TARGET}T02:00:00')['document']
        self.assertIn(el.shift_day(TARGET, 1), [d['target'] for d in doc['days']])
        for table in ('rule_predictions', 'model_predictions'):
            self.assertEqual({target for _key, target, _payload in self.saved(table)}, {TARGET})

    def test_old_version_is_kept_but_neither_scored_nor_weighted(self):
        self.run_at(self.rows, f'{TARGET}T02:00:00')
        db = sqlite3.connect(self.data / 'event-learning' / 'state.sqlite3')
        old_rule, old_model = f'{TARGET}|{STORE}|old:rule', f'{TARGET}|{STORE}'
        payload = json.dumps({'racks': [101], 'base_racks': [101, 102], 'event_top': [101], 'baseline_top': [102]})
        db.execute('INSERT INTO rule_predictions VALUES (?,?,?,?,?,?,?)',
                   (old_rule, TARGET, STORE, 'old:rule', 'x', '2026-07-12T00:00:00+09:00', payload))
        db.execute('INSERT INTO model_predictions VALUES (?,?,?,?,?,?)',
                   (old_model, TARGET, STORE, '[]', '2026-07-12T00:00:00+09:00', payload))
        db.execute('INSERT INTO rule_outcomes VALUES (?,?,?,?,?,?)',
                   ('2026-07-01|saiwaichou|past:rule', '2026-07-01', STORE, 'past:rule', 'x', json.dumps({'diff': .5})))
        db.commit()
        db.close()
        after = [r for n in range(9) for r in _make_day_rows(STORE, el.shift_day(TARGET, n), jug_plus=5, hana_plus=4, at_plus=4)]
        self.run_at(self.rows + after, f'{el.shift_day(TARGET, 8)}T01:00:00')
        for pred, out, old in (('rule_predictions', 'rule_outcomes', old_rule),
                               ('model_predictions', 'model_outcomes', old_model)):
            self.assertIn(old, [k for k, *_ in self.saved(pred)], '前の版は消さない')
            scored = [k for k, target, _p in self.saved(out) if target == TARGET]
            self.assertTrue(scored)
            self.assertNotIn(old, scored)
        store = el.EventLearningStore(self.data / 'event-learning' / 'state.sqlite3')
        try:
            self.assertNotIn('past:rule', [r['rule_id'] for r in store.load_rule_outcomes('2026-08-30')])
        finally:
            store.close()

    def test_outcomes_wait_until_the_target_day_is_complete(self):
        self.run_at(self.rows, f'{TARGET}T02:00:00')
        later = [r for n in range(1, 9) for r in _make_day_rows(STORE, el.shift_day(TARGET, n), jug_plus=5, hana_plus=4, at_plus=4)]
        full = _make_day_rows(STORE, TARGET, jug_plus=9, hana_plus=4, at_plus=4)
        self.run_at(self.rows + later + full[:20], f'{el.shift_day(TARGET, 8)}T01:00:00')
        self.assertEqual([k for k, t, _ in self.saved('rule_outcomes') if t == TARGET], [])
        self.assertEqual([k for k, t, _ in self.saved('model_outcomes') if t == TARGET], [])
        self.run_at(self.rows + later + full, f'{el.shift_day(TARGET, 8)}T02:00:00')
        self.assertTrue([k for k, t, _ in self.saved('rule_outcomes') if t == TARGET])
        self.assertTrue([k for k, t, _ in self.saved('model_outcomes') if t == TARGET])


class SharedRuleTests(unittest.TestCase):
    def test_same_event_in_other_spellings_is_one_event(self):
        for names, key in ((('スロセレ', 'すろせれ', 'スロせれ', 'ｽﾛｾﾚ'), 'ev:slosele'),
                           (('華の日', '華ノ日', ' 華の日＊'), 'ev:hananohi'),
                           (('ジャンジャンドリドリ', 'じゃんじゃんどりどり'), 'ev:janjan'),
                           (('4大おススメ', '４大オススメ', '4大おすすめ'), 'ev:osusume'),
                           (('RE evolution', 'ｒｅ　ｅｖｏｌｕｔｉｏｎ'), 'ev:reevo')):
            for name in names:
                keys = el.extract_event_keys(STORE, '2026-08-10', _prior_event(name, '2026-08-10'))
                self.assertIn(key, keys, name)
                self.assertFalse([k for k in keys if k.startswith('ev_raw:')], name)

    def test_learning_uses_the_same_machine_matching_as_the_candidates(self):
        self.assertIs(el.extract_event_machine_matches, ec._extract_event_machine_matches)
        self.assertIs(el.norm_event_name, ec.norm_event_name)


class TripleBlockTests(unittest.TestCase):
    def test_distant_racks_are_not_one_block(self):
        self.assertEqual(el.triple_block_excess([(1001, True), (1050, True), (1120, True)], STORE), (0, 0.0, 0.0))
        self.assertEqual(el.triple_block_excess([(101, True), (102, True), (103, True)], STORE)[0], 1)

    def test_only_pstation_crosses_the_missing_4_and_9(self):
        racks = [(1003, True), (1005, True), (1006, True)]
        self.assertEqual(el.triple_block_excess(racks, ec.PSTATION_STORE)[0], 1)
        self.assertEqual(el.triple_block_excess(racks, STORE)[0], 0)

    def test_expected_count_matches_every_arrangement(self):
        racks = [1, 2, 3, 4, 10, 11, 12, 20]   # 続きは4台・3台・1台
        for k in range(len(racks) + 1):
            counts = []
            for plus in combinations(racks, k):
                got = el.triple_block_excess([(r, r in plus) for r in racks], STORE)
                counts.append(got[0])
            self.assertAlmostEqual(got[1], sum(counts) / len(counts), places=9, msg=f'k={k}')


class DayCacheTests(unittest.TestCase):
    def test_corrections_that_change_the_summary_change_the_digest(self):
        row = _meruhen_row(STORE, '2026-08-01', 101, 'マイジャグラーV')
        digest = el.Stage1EventTrendLearner._day_rows_digest
        base = digest([row], '', [])
        self.assertNotEqual(base, digest([{**row, 'machine': 'L北斗の拳'}], '', []))
        plain = {k: v for k, v in row.items() if k != 'jo_net'}
        with patch('daily_learning_blind.outcome', return_value=1):
            plus = digest([plain], '', [])
        with patch('daily_learning_blind.outcome', return_value=0):
            self.assertNotEqual(plus, digest([plain], '', []))
        with patch.object(el, 'RULES_VERSION', 'event-rules-next'):
            self.assertNotEqual(base, digest([row], '', []))


class HistoryMarkTests(unittest.TestCase):
    def test_failed_history_is_retried_next_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            start = date(2026, 12, 1)
            rows = [r for n in range(4) for r in _make_day_rows(STORE, (start + timedelta(days=n)).isoformat(),
                                                               jug_plus=5, hana_plus=4, at_plus=4)]
            base_tests.TestEndToEndLearningAndGasProjection()._write_dbs(data, rows, [], {})
            clock = lambda: datetime(2026, 12, 5, 0, 30, tzinfo=ec.JST)
            hist = data / ec.HISTORY_DIR / ec.HISTORY_FILE
            with patch.object(ec, '_append_history', side_effect=OSError('locked')):
                ec.run(data, sync=False, clock=clock)
            self.assertFalse(hist.exists())
            ec.run(data, sync=False, clock=clock)
            self.assertTrue(hist.is_file(), '一度失敗しても次の回で残る')
            before = hist.read_text(encoding='utf-8')
            ec.run(data, sync=False, clock=clock)
            self.assertEqual(hist.read_text(encoding='utf-8'), before, '同じ中身を2度書かない')

    def test_broken_last_line_does_not_swallow_the_next_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / ec.HISTORY_DIR
            folder.mkdir()
            (folder / ec.HISTORY_FILE).write_text('{"target":"2026-12-0', encoding='utf-8')
            doc = {'days': [{'target': '2026-12-06', 'input_day': '2026-12-05', 'generated_at': 'a',
                             'stores': [{'store': STORE, 'event_name': '', 'sections': [{'title': 'x'}]}]}]}
            self.assertEqual(ec._append_history(Path(tmp), doc), 1)
            self.assertEqual(ec._append_history(Path(tmp), doc), 0)
            self.assertEqual(json.loads((folder / ec.HISTORY_FILE).read_text(encoding='utf-8').splitlines()[-1])['target'], '2026-12-06')


if __name__ == '__main__':
    unittest.main()
