"""ベガス名掛丁を日次学習に加えた（2026-12-11 利用者「今日からはじめていって」）。

最初の3店（長町南・幸町・P-STATION）の予測・判定は変えず、名掛丁の採用判定は名掛丁の最初の保存日から数える
別の期間で、1店あたり同じ有意水準（0.05/[e(e+1)]/3、利用者「1店あたり同じ」）で行う。
ここで作る記録DBはすべて架空（一時フォルダー）。本物の記録DBの成績は開かない。"""
from contextlib import closing
from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import daily_learning as d
import daily_learning_fixed
import daily_learning_runtime as runtime
import test_daily_learning as base

VEGAS = 'vegasnakakecho'


def outcomes(j, store, first, count, learned, method='m1'):
    with j.db:
        for i in range(count):
            day = d.shift(first, i)
            groups = [base.LearningTests.group(day, .4, learned, k=10, method=method, key=f'["{store}","","機種{n}"]')
                      for n in range(3)]
            j.append('outcomes', f'{day}|{store}', dict(target=day, store=store, groups=groups))


class VegasDailyLearningTests(unittest.TestCase):
    def test_store_lists(self):
        self.assertEqual(runtime.STORES[:3], runtime.FIRST_STORES)
        self.assertIn(VEGAS, runtime.STORES)
        self.assertEqual(runtime.SOURCES[VEGAS], 'meruhen')
        self.assertEqual(runtime.STORE_NAMES[VEGAS], 'ベガス名掛丁')
        self.assertEqual(runtime.start_key('saiwaichou'), 'start')
        self.assertEqual(runtime.start_key(VEGAS), 'start:' + VEGAS)
        self.assertEqual(d.STORE_COUNT, 3, '1店あたりの有意水準は3店のときと同じ')
        self.assertIn(VEGAS, d.VARIETY_STORES)
        # 固定係数の比較記録・イベント学習の店は変えない。
        self.assertNotIn(VEGAS, daily_learning_fixed.STORES)

    def test_vegas_is_judged_in_its_own_period_with_the_same_level(self):
        with tempfile.TemporaryDirectory() as temp:
            j = d.Journal(Path(temp) / 'journal.sqlite3')
            try:
                with j.db:
                    j.state('start', '2026-01-01')
                    j.state('start:' + VEGAS, '2026-03-01')
                outcomes(j, 'nagamachiminami', '2026-01-01', 112, .8)
                outcomes(j, VEGAS, '2026-03-01', 112, .8)
                # 最初の3店の1回目の判定日（開始から120日目）。名掛丁の期間はまだ終わっていない。
                runtime.decisions(j, d.shift('2026-01-01', 120))
                first = j.get('decisions', 'adoption:1')
                self.assertEqual(set(first['results']), set(runtime.FIRST_STORES), '最初の3店の判定に名掛丁を混ぜない')
                self.assertIsNone(j.get('decisions', f'adoption:{VEGAS}:1'))
                self.assertIsNone(j.get('state', 'store:' + VEGAS))
                # 名掛丁の期間（3/1から112日）が成熟したら、名掛丁だけの判定を1回だけ残す。
                later = d.shift('2026-03-01', 120)
                runtime.decisions(j, later)
                own = j.get('decisions', f'adoption:{VEGAS}:1')
                self.assertEqual(set(own['results']), {VEGAS})
                self.assertEqual((own['first'], own['last']), ('2026-03-01', d.shift('2026-03-01', 111)))
                self.assertEqual(own['results'][VEGAS]['alpha'], first['results']['nagamachiminami']['alpha'])
                self.assertAlmostEqual(own['results'][VEGAS]['alpha'], .05 / (1 * 2 * 3))
                self.assertTrue(own['results'][VEGAS]['adopt'])
                self.assertEqual(j.get('state', 'store:' + VEGAS)['active'], 'learned')
                runtime.decisions(j, later)
                self.assertEqual(j.get('decisions', f'adoption:{VEGAS}:1'), own, '同じ期間を2回判定しない')
                self.assertEqual(j.get('decisions', 'adoption:1'), first, '最初の3店の判定は変わらない')
            finally:
                j.close()

    def test_vegas_waits_only_for_its_own_outcomes(self):
        # 名掛丁の結果がそろっていないことで、最初の3店の判定を待たせない（逆も同じ）。
        with tempfile.TemporaryDirectory() as temp:
            j = d.Journal(Path(temp) / 'journal.sqlite3')
            try:
                with j.db:
                    j.state('start', '2026-01-01')
                    j.state('start:' + VEGAS, '2026-01-01')
                outcomes(j, 'saiwaichou', '2026-01-01', 112, .8)
                # 名掛丁の予測だけあり、結果が記録されていない晩。
                j.freeze('2026-01-05', {'groups': []}, [], datetime.fromisoformat('2026-01-05T00:30:00+09:00'), store=VEGAS)
                runtime.decisions(j, d.shift('2026-01-01', 120))
                self.assertIsNotNone(j.get('decisions', 'adoption:1'))
                self.assertIsNone(j.get('decisions', f'adoption:{VEGAS}:1'))
            finally:
                j.close()

    def test_first_vegas_save_sets_its_own_start_only(self):
        at = datetime.fromisoformat

        def fake_load(data_dir, target, sources=('meruhen', 'pscube')):
            stores = [s for s in runtime.STORES if runtime.SOURCES[s] in sources]
            return [base.row(day=d.shift(target, -1), store=s) for s in stores], {'records': [], 'machines': []}

        def fake_build(rows, pscube, target, journal, node=None, history_rows=None, **_):
            group = dict(key='k', store=rows[0]['store'], name='試験機', current=[], learned=[], selected=[],
                         active='current', trained=False, status='学習データ不足・従来方式', pool=[])
            return dict(input_day=d.shift(target, -1), groups=[group], models={}, source_sha256={})

        with tempfile.TemporaryDirectory() as temp:
            journal = d.Journal(Path(temp) / 'daily-learning' / 'journal.sqlite3')
            try:
                with journal.db:
                    journal.state('start', '2026-11-11')       # 最初の3店はすでに始まっている
            finally:
                journal.close()
            with patch.object(runtime, 'load_inputs', side_effect=fake_load), patch.object(runtime, 'ready', return_value=[]), \
                    patch.object(runtime, 'build_prediction', side_effect=fake_build):
                doc = runtime._run(Path(temp), clock=lambda: at('2026-12-11T00:40:00+09:00'), sync=False)
            self.assertIn('ベガス名掛丁：12/11の事前予測を固定保存しました', doc['status'])
            self.assertEqual({g['store'] for g in doc['days'][0]['groups']}, set(runtime.STORES))
            self.assertIn('ベガス名掛丁', doc['improvement'])
            with closing(d.Journal(Path(temp) / 'daily-learning' / 'journal.sqlite3', readonly=True)) as journal:
                self.assertEqual(journal.get('state', 'start'), '2026-11-11', '最初の3店の開始日は変えない')
                self.assertEqual(journal.get('state', 'start:' + VEGAS), '2026-12-11')
            # 点検：名掛丁の開始より前の晩は「始める前」、最初の3店は「未保存」のまま。
            cells = {c['target']: c['state'] for c in doc['checkup']['stores'][VEGAS]}
            self.assertEqual(cells['2026-12-10'], 'before')
            self.assertEqual(cells['2026-12-11'], 'saved')
            self.assertEqual({c['target']: c['state'] for c in doc['checkup']['stores']['saiwaichou']}['2026-12-10'], 'missed')
            text, level = runtime.night_status(temp, at('2026-12-11T00:45:00+09:00'))
            self.assertIn('ベガス名掛丁 保存済み', text)
            self.assertEqual(level, 'ok')

    def test_baseline_groups_include_vegas_with_its_own_location(self):
        rows = [base.row(day='2026-12-10', rack=r, store=s, machine='試験機') for s in ('saiwaichou', VEGAS) for r in (1, 2)]
        seen = []

        def candidates(store, day, machine, location):
            seen.append(location)
            picked = [r for r in store.rows(day=day, store=location) if r['machine'] == machine][:1]
            return {'count': len(picked), 'candidates': [{'row': r} for r in picked]}

        with patch.object(runtime.core, 'provisional_next_day_candidates', side_effect=candidates), \
                patch.object(runtime.core, 'next_day_evidence', return_value={'index': 1}), \
                patch.object(runtime.core, 'variety_machines', return_value=set()):
            groups = runtime.baseline_groups(rows, {'records': [], 'machines': []}, '2026-12-10')
        self.assertEqual(seen, ['saiwaichou', VEGAS])          # 長町南はこの日の台が無い
        vegas = [g for g in groups if g['store'] == VEGAS]
        self.assertEqual(len(vegas), 1)
        self.assertEqual({r['store'] for r in vegas[0]['pool']}, {VEGAS}, 'ほかの店の台を混ぜない')
        self.assertEqual(vegas[0]['current'], [d.identity(rows[2])])

    def test_vegas_prediction_skips_the_fixed_coefficient_study(self):
        rows = [base.row(day=d.shift('2026-12-10', -n), rack=r, store=VEGAS) for n in range(3) for r in (1, 2)]
        group = dict(store=VEGAS, rate='', name='試験機', pool=[r for r in rows if r['day'] == '2026-12-10'],
                     current=[d.identity(rows[0])])
        with tempfile.TemporaryDirectory() as temp:
            j = d.Journal(Path(temp) / 'journal.sqlite3')
            try:
                with patch.object(runtime, 'baseline_groups', return_value=[group]), \
                        patch.object(daily_learning_fixed, 'FIRST', '2026-01-01'), \
                        patch.object(daily_learning_fixed, 'LAST', '2027-12-31'), \
                        patch.object(daily_learning_fixed, 'prediction',
                                     side_effect=AssertionError('名掛丁で固定係数の比較記録を作らない')):
                    prediction = runtime.build_prediction(rows, {'records': [], 'machines': []}, '2026-12-11', j)
            finally:
                j.close()
        self.assertNotIn(daily_learning_fixed.STUDY, prediction)
        self.assertEqual(prediction['groups'][0]['status'], '学習データ不足・従来方式')
        self.assertEqual(prediction['groups'][0]['selected'], prediction['groups'][0]['current'])


if __name__ == '__main__':
    unittest.main()
