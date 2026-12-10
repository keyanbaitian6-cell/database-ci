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



class ReviewFixTests(unittest.TestCase):
    """2026-12-11 レビュー#8・#9・#10。記録DBはすべて一時フォルダーの架空のもの。"""

    def test_first_stores_wait_for_old_storeless_keys_but_vegas_does_not(self):
        with tempfile.TemporaryDirectory() as temp, closing(d.Journal(Path(temp) / 'journal.sqlite3')) as j:
            with j.db:
                j.state('start', '2026-01-01')
                j.state('start:' + VEGAS, '2026-01-01')
            outcomes(j, 'saiwaichou', '2026-01-01', 112, .8)
            outcomes(j, VEGAS, '2026-01-01', 112, .8)
            # 店のない古い鍵（3店まとめての予測）が、結果の記録前で残っている
            with j.db:
                j.append('predictions', '2026-01-02', dict(target='2026-01-02', groups=[]))
            today = d.shift('2026-01-01', 120)
            runtime.decisions(j, today)
            self.assertIsNone(j.get('decisions', 'adoption:1'), '最初の3店は古い鍵の結果を待つ（名掛丁を足す前と同じ）')
            self.assertIsNotNone(j.get('decisions', f'adoption:{VEGAS}:1'), '名掛丁は古い鍵を待たない')
            with j.db:
                j.append('outcomes', '2026-01-02', dict(target='2026-01-02', groups=[]))
            runtime.decisions(j, today)
            self.assertIsNotNone(j.get('decisions', 'adoption:1'))

    def test_a_failure_in_vegas_judgement_does_not_stop_rollbacks(self):
        with tempfile.TemporaryDirectory() as temp, closing(d.Journal(Path(temp) / 'journal.sqlite3')) as j:
            calls = []
            original = runtime._adoptions

            def adoptions(journal, today, start, stores, prefix):
                calls.append(prefix)
                if prefix.startswith('adoption:' + VEGAS):
                    raise ValueError('名掛丁の判定が壊れた')
                return original(journal, today, start, stores, prefix)

            with patch.object(runtime, '_adoptions', side_effect=adoptions), \
                    patch.object(runtime, '_rollbacks', side_effect=lambda journal, today: calls.append('rollback')):
                with self.assertRaisesRegex(ValueError, '名掛丁の判定が壊れた'):
                    runtime.decisions(j, '2026-12-11')
            self.assertEqual(calls, ['adoption:', f'adoption:{VEGAS}:', 'rollback'], '失敗しても切り戻しまで進む')

    def test_start_date_is_saved_with_the_first_prediction(self):
        at = datetime.fromisoformat('2026-12-11T00:40:00+09:00')
        with tempfile.TemporaryDirectory() as temp, closing(d.Journal(Path(temp) / 'journal.sqlite3')) as j:
            # 開始日の書き込みが落ちたら、予測ごと取り消す（別の取引にしない）
            with patch.object(j, 'state', side_effect=OSError('書けない')):
                with self.assertRaises(OSError):
                    j.freeze('2026-12-11', {'groups': []}, [], at, store=VEGAS, start=('start:' + VEGAS, (VEGAS,)))
            self.assertFalse(j.has('predictions', '2026-12-11|' + VEGAS))
            self.assertIsNone(j.get('state', 'start:' + VEGAS))
            self.assertTrue(j.freeze('2026-12-11', {'groups': []}, [], at, store=VEGAS, start=('start:' + VEGAS, (VEGAS,))))
            self.assertEqual(j.get('state', 'start:' + VEGAS), '2026-12-11')
            # すでにある開始日は変えない
            later = datetime.fromisoformat('2026-12-12T00:40:00+09:00')
            j.freeze('2026-12-12', {'groups': []}, [], later, store=VEGAS, start=('start:' + VEGAS, (VEGAS,)))
            self.assertEqual(j.get('state', 'start:' + VEGAS), '2026-12-11')

    def test_missing_start_date_is_recovered_from_the_oldest_prediction(self):
        with tempfile.TemporaryDirectory() as temp, closing(d.Journal(Path(temp) / 'journal.sqlite3')) as j:
            # 前に落ちて、12/11の予測はあるのに開始日だけが無い
            j.freeze('2026-12-11', {'groups': []}, [], datetime.fromisoformat('2026-12-11T00:40:00+09:00'), store=VEGAS)
            j.freeze('2026-12-12', {'groups': []}, [], datetime.fromisoformat('2026-12-12T00:40:00+09:00'), store=VEGAS,
                     start=('start:' + VEGAS, (VEGAS,)))
            self.assertEqual(j.get('state', 'start:' + VEGAS), '2026-12-11', '次の日ではなく最初の保存日')
            # 最初の3店の開始日は名掛丁の予測から決めない（店のない古い鍵は数える）
            j.freeze('2026-12-10', {'groups': []}, [], datetime.fromisoformat('2026-12-10T00:40:00+09:00'))
            j.freeze('2026-12-12', {'groups': []}, [], datetime.fromisoformat('2026-12-12T00:40:00+09:00'), store='saiwaichou',
                     start=('start', runtime.FIRST_STORES + (None,)))
            self.assertEqual(j.get('state', 'start'), '2026-12-10')


class ExportDaysTests(unittest.TestCase):
    """2026-12-11 レビュー#2・#14：書き出しは対象日で31日分を選び、4MiBを超えたら古い日から省く。"""

    @staticmethod
    def save(j, day, store, pad=''):
        group = dict(store=store, name='機種' + pad, active='current', status='従来方式', selected=[[store, '', '機種', 1]],
                     current=[[store, '', '機種', 1]], learned=[])
        body = dict(target=day, input_day=d.shift(day, -1), saved_at=f'{day}T00:10:00+09:00', version='v', groups=[group])
        j.append('predictions', f'{day}|{store}', body)

    def test_keeps_31_days_of_every_store(self):
        with tempfile.TemporaryDirectory() as temp, closing(d.Journal(Path(temp) / 'journal.sqlite3')) as j:
            with j.db:
                for i in range(40):
                    day = d.shift('2026-11-01', i)
                    for store in runtime.FIRST_STORES + (VEGAS,):
                        self.save(j, day, store)
                j.append('predictions', '2026-10-31', dict(target='2026-10-31', input_day='2026-10-30',
                         saved_at='2026-10-31T00:10:00+09:00', version='v', groups=[]))
            doc = runtime.export(j, Path(temp), '状態', datetime(2026, 12, 10, 12, tzinfo=d.JST))
            self.assertEqual(len(doc['days']), 31)
            self.assertEqual(doc['days'][0]['target'], '2026-12-10')
            self.assertEqual(doc['days'][-1]['target'], '2026-11-10')
            for day in doc['days']:
                # どの日も4店そろう。最初の3店が前と同じ順で先、名掛丁は最後
                self.assertEqual([g['store'] for g in day['groups']],
                                 sorted(runtime.FIRST_STORES, reverse=True) + [VEGAS])
            self.assertEqual(doc['status'], '状態')

    def test_drops_oldest_days_to_stay_under_the_size_limit(self):
        with tempfile.TemporaryDirectory() as temp, closing(d.Journal(Path(temp) / 'journal.sqlite3')) as j:
            with j.db:
                for i in range(5):
                    self.save(j, d.shift('2026-12-01', i), 'saiwaichou', pad='x' * 3000)
            with patch.object(runtime, 'EXPORT_MAX_BYTES', 8000):
                doc = runtime.export(j, Path(temp), '状態', datetime(2026, 12, 10, 12, tzinfo=d.JST))
            self.assertLess(len(doc['days']), 5)
            self.assertGreaterEqual(len(doc['days']), 1)
            self.assertEqual(doc['days'][0]['target'], '2026-12-05')
            self.assertIn(f'古い{5 - len(doc["days"])}日分を書き出しから省きました', doc['status'])
            saved = (Path(temp) / runtime.FILE_NAME).read_text(encoding='utf-8')
            self.assertLessEqual(len(saved.encode('utf-8')), 8000 + 400)  # 書いた後に足す点検の分だけの差
            # 1日だけでも上限を超えるときは、その1日を残す（何も見られなくしない）
            with patch.object(runtime, 'EXPORT_MAX_BYTES', 100):
                doc = runtime.export(j, Path(temp), '状態', datetime(2026, 12, 10, 12, tzinfo=d.JST))
            self.assertEqual([x['target'] for x in doc['days']], ['2026-12-05'])


if __name__ == '__main__':
    unittest.main()
