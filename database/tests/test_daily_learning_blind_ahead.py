"""盲検モデルの先回り学習（2026-12-10、daily_learning_blind_ahead）。

先回り学習を使った予測は、最初から学習した予測と完全に同じでなければならない（利用者「クオリティを落とさずに」）。
封印済みのモデル（daily_learning_blind.py）は変えない。
"""
from __future__ import annotations

from datetime import datetime
import pickle
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import daily_learning as d
import daily_learning_blind as blind
import daily_learning_blind_ahead as ahead
import daily_learning_runtime as runtime
from test_daily_learning_blind import PS, SAI, EmptyJournal, groups_for_day, make_row, synthetic_store_rows

NO_PSCUBE = {'records': [], 'machines': []}


def pstation_rows(start, days):
    rows = []
    for i in range(days):
        day = d.shift(start, i)
        machine = 'ﾏｲｼﾞｬｸﾞﾗｰVI' if i < days // 2 else 'SマイジャグラーVI'
        for rack in range(1, 9):
            win = ((i * 7 + rack * 3) % 5 < 2)
            rows.append(make_row(day, rack, machine, win=win, store=PS, rate='20', games=6000 if win else 2200))
    return rows


def pstation_groups(rows, input_day):
    daily = [r for r in rows if r['day'] == input_day]
    return [dict(store=PS, rate='20', name='SマイジャグラーVI', pool=daily, current=[d.identity(r) for r in daily[:2]])]


def state(model):
    return repr((model._cached_store_weights, model._cached_hier_weights, model._cached_bma_probs,
                 model._trained_days, model._trained_obs, model._hist_cursor, model._train_cursor, model._eb_cursor))


class BlindAheadTests(unittest.TestCase):
    def cases(self):
        sai = synthetic_store_rows(SAI, start='2026-09-15', days=82)
        ps = pstation_rows('2026-10-01', 70)
        return [(SAI, sai, lambda rows, day: groups_for_day(rows, day, SAI)),
                (PS, ps, pstation_groups)]

    def test_ahead_model_ranks_exactly_like_learning_from_scratch(self):
        for store, rows, groups_of in self.cases():
            last = max(r['day'] for r in rows)
            for target in (d.shift(last, -3), d.shift(last, 1)):
                with self.subTest(store=store, target=target), tempfile.TemporaryDirectory() as temp:
                    by_day = runtime.blind_days(rows, store, d.shift(target, -1))
                    full = blind.BlindModel(store)
                    for day in sorted(by_day):
                        full.ingest_day(day, by_day[day])
                    ahead.prepare(temp, store, target, by_day)
                    restored = ahead.restore(temp, store, target, by_day)
                    self.assertIsNotNone(restored)
                    for g in groups_of(rows, d.shift(target, -1)):
                        if g['name'] == 'バラエティ':
                            continue
                        pool = [runtime._blind_row(r) for r in g['pool']]
                        a = full.rank(target, runtime.learning_machine(store, g['name']), pool, is_variety=False)
                        b = restored.rank(target, runtime.learning_machine(store, g['name']), pool, is_variety=False)
                        self.assertIsNotNone(a)
                        self.assertEqual([d.identity(r) for r in a], [d.identity(r) for r in b], g['name'])
                    self.assertEqual(state(full), state(restored))

    def test_build_prediction_with_ahead_is_identical_to_without(self):
        for store, rows, groups_of in self.cases():
            target = d.shift(max(r['day'] for r in rows), 1)
            groups = groups_of(rows, d.shift(target, -1))
            with self.subTest(store=store), tempfile.TemporaryDirectory() as temp, \
                    patch.object(runtime, 'baseline_groups', return_value=groups):
                plain = runtime.build_prediction(rows, NO_PSCUBE, target, EmptyJournal())
                # 前の晩：target の入力期間のうち target - 2 日までで先に学習して保存（当夜の行に target - 1 日が加わる）
                ahead.prepare(temp, store, target, runtime.blind_days(rows, store, d.shift(target, -2)))
                notes = []
                used = runtime.build_prediction(rows, NO_PSCUBE, target, EmptyJournal(), ahead_dir=Path(temp), notes=notes)
                self.assertEqual(notes, ['先回り学習を使いました'])
                self.assertEqual(used, plain, '保存する予測の本文が、最初から学習したときと同じ')

    def test_any_change_falls_back_to_learning_from_scratch(self):
        store, rows, groups_of = self.cases()[0]
        target = d.shift(max(r['day'] for r in rows), 1)
        by_day = runtime.blind_days(rows, store, d.shift(target, -1))

        def changed(mutate):
            copy = {day: [dict(r) for r in rs] for day, rs in by_day.items()}
            mutate(copy)
            return copy

        old_day = d.shift(target, -40)
        variants = {
            '過去の1台の差枚が変わった': changed(lambda c: c[old_day][0].update(jo_net=c[old_day][0]['jo_net'] + 1)),
            '過去の1台が消えた': changed(lambda c: c[old_day].pop()),
            '前々日に台が増えた': changed(lambda c: c[d.shift(target, -2)].append(make_row(d.shift(target, -2), 999, 'A'))),
            'いちばん古い日が外れた': changed(lambda c: c.pop(min(c))),
            'さらに古い日が加わった': changed(lambda c: c.setdefault(d.shift(min(c), -1), [make_row(d.shift(min(c), -1), 1, 'A')])),
        }
        with tempfile.TemporaryDirectory() as temp:
            ahead.prepare(temp, store, target, by_day)
            self.assertIsNotNone(ahead.restore(temp, store, target, by_day), '同じ入力なら使う')
            for name, variant in variants.items():
                with self.subTest(name):
                    self.assertIsNone(ahead.restore(temp, store, target, variant))
            self.assertIsNone(ahead.restore(temp, store, d.shift(target, 1), by_day), '別の対象日')
            self.assertIsNone(ahead.restore(temp, PS, target, by_day), '別の店（ファイルが無い）')
            with patch.object(ahead, 'code_stamp', return_value='0' * 64):
                self.assertIsNone(ahead.restore(temp, store, target, by_day), '盲検モデルのコードが変わった')
            # 前日（特徴量の日）の行は照合しない：当夜に初めて入る日なので、違ってよい
            later = changed(lambda c: c[d.shift(target, -1)].pop())
            self.assertIsNotNone(ahead.restore(temp, store, target, later))

    def test_a_broken_file_learns_from_scratch_with_the_same_result(self):
        store, rows, groups_of = self.cases()[0]
        target = d.shift(max(r['day'] for r in rows), 1)
        groups = groups_of(rows, d.shift(target, -1))
        with tempfile.TemporaryDirectory() as temp, patch.object(runtime, 'baseline_groups', return_value=groups):
            plain = runtime.build_prediction(rows, NO_PSCUBE, target, EmptyJournal())
            ahead.path_for(temp, store).write_bytes(b'not a pickle')
            notes = []
            used = runtime.build_prediction(rows, NO_PSCUBE, target, EmptyJournal(), ahead_dir=Path(temp), notes=notes)
            self.assertEqual(used, plain)
            self.assertTrue(notes[0].startswith('先回り学習を読めないため最初から学習しました'))
            ahead.path_for(temp, store).write_bytes(pickle.dumps({'meta': {}, 'days': {}, 'model': None}))
            notes = []
            self.assertEqual(runtime.build_prediction(rows, NO_PSCUBE, target, EmptyJournal(), ahead_dir=Path(temp), notes=notes), plain)
            self.assertEqual(notes, ['先回り学習が今夜の入力と違うため最初から学習しました'])

    def test_add_feature_day_only_accepts_the_day_before_the_target(self):
        store, rows, _ = self.cases()[0]
        target = d.shift(max(r['day'] for r in rows), 1)
        by_day = runtime.blind_days(rows, store, d.shift(target, -1))
        model = ahead.prepare_model(store, target, by_day)
        with self.assertRaises(ValueError):
            ahead.add_feature_day(model, store, d.shift(target, -2), by_day[d.shift(target, -2)])
        ahead.add_feature_day(model, store, d.shift(target, -1), by_day[d.shift(target, -1)])
        with self.assertRaises(ValueError):
            ahead.add_feature_day(model, store, d.shift(target, -1), by_day[d.shift(target, -1)])

    def test_the_sealed_blind_model_is_unchanged(self):
        import hashlib
        from test_daily_learning_blind import SEALED_SHA256
        raw = Path(blind.__file__).read_bytes().replace(b'\r\n', b'\n')
        self.assertEqual(hashlib.sha256(raw).hexdigest(), SEALED_SHA256)


class RunPreparesAheadTests(unittest.TestCase):
    def test_prepare_ahead_uses_the_next_targets_window_and_is_used_the_next_night(self):
        rows = synthetic_store_rows(SAI, start='2026-05-01', days=230)       # 210日の入力期間より長い
        tonight = d.shift(max(r['day'] for r in rows), 0)                   # 今夜の対象日の前日 = 最後の日
        target = d.shift(tonight, 1)
        store_rows = [r for r in rows if r['day'] >= d.shift(target, -runtime.PREDICTION_INPUT_DAYS)]
        with tempfile.TemporaryDirectory() as temp:
            runtime.prepare_ahead(temp, SAI, d.shift(target, 1), store_rows)
            trace = (Path(temp) / 'daily-learning' / runtime.TRACE_NAME).read_text(encoding='utf-8')
            self.assertIn('の盲検モデルの学習を先に済ませました', trace)
            # 次の晩：入力期間が1日ずれ（いちばん古い日が外れ）、今夜の前日の翌日が加わる
            nxt = d.shift(target, 1)
            next_rows = [r for r in rows if r['day'] >= d.shift(nxt, -runtime.PREDICTION_INPUT_DAYS)]
            next_rows += [make_row(target, rack, 'A') for rack in range(1, 7)]
            folder = Path(temp) / 'daily-learning' / ahead.FOLDER
            by_day = runtime.blind_days(next_rows, SAI, d.shift(nxt, -1))
            self.assertIsNotNone(ahead.restore(folder, SAI, nxt, by_day))
            full = blind.BlindModel(SAI)
            for day in sorted(by_day):
                full.ingest_day(day, by_day[day])
            restored = ahead.restore(folder, SAI, nxt, by_day)
            pool = [r for r in next_rows if r['day'] == target]
            self.assertEqual([d.identity(r) for r in full.rank(nxt, 'A', pool)],
                             [d.identity(r) for r in restored.rank(nxt, 'A', pool)])
            self.assertEqual(state(full), state(restored))

    def test_run_prepares_after_writing_the_display_with_tonights_merged_rows(self):
        order = []

        def fake_load(data_dir, target, sources=('meruhen', 'pscube')):
            return ([make_row(d.shift(target, -1), 1, 'A', store=s) for s in runtime.STORES
                     if runtime.SOURCES[s] in sources], {'records': [], 'machines': []})

        def fake_merge(rows, store, target):        # 分析用JSONの行が1つ足される
            return rows + [dict(r, rack=900, archive=True) for r in rows]

        def fake_build(rows, pscube, target, journal, node=None, history_rows=None, *, ahead_dir=None, notes=None):
            store = rows[0]['store']
            self.assertEqual(Path(ahead_dir).name, ahead.FOLDER)
            notes.append('先回り学習を使いました')
            group = dict(key='k', store=store, name='試験機', current=[], learned=[], selected=[],
                         active='current', trained=False, status='学習データ不足・従来方式', pool=[])
            prediction = dict(input_day=d.shift(target, -1), groups=[group], models={}, source_sha256={})
            if store in runtime.BLIND_STORES:
                prediction['blind'] = {store: {'version': blind.VERSION}}
            return prediction

        real_export = runtime.export

        def fake_export(*args, **kwargs):
            order.append('export')
            return real_export(*args, **kwargs)

        def fake_prepare(data_dir, store, next_target, history_rows):
            order.append((store, next_target, sum(1 for r in history_rows if r.get('archive'))))

        with tempfile.TemporaryDirectory() as temp, \
                patch.object(runtime, 'load_inputs', side_effect=fake_load), \
                patch.object(runtime, 'ready', return_value=[]), \
                patch.object(runtime.daily_learning_archive, 'merge', side_effect=fake_merge), \
                patch.object(runtime.daily_learning_archive, 'fingerprints', return_value=['x']), \
                patch.object(runtime, 'build_prediction', side_effect=fake_build), \
                patch.object(runtime, 'export', side_effect=fake_export), \
                patch.object(runtime, 'prepare_ahead', side_effect=fake_prepare):
            doc = runtime._run(Path(temp), clock=lambda: datetime.fromisoformat('2026-11-11T12:00:00+09:00'), sync=False)
            trace = (Path(temp) / 'daily-learning' / runtime.TRACE_NAME).read_text(encoding='utf-8')
        self.assertIn('幸町：11/11の事前予測を固定保存しました', doc['status'])
        self.assertEqual(order[0], 'export', '先回りは表示を書き出したあと')
        self.assertEqual(sorted(order[1:]), sorted((s, '2026-11-12', 1) for s in runtime.BLIND_STORES))
        self.assertIn('幸町：先回り学習を使いました', trace)
        self.assertIn('P-STATION：先回り学習を使いました', trace)

    def test_a_failed_prepare_is_recorded_and_does_not_raise(self):
        with tempfile.TemporaryDirectory() as temp, \
                patch.object(runtime.daily_learning_blind_ahead, 'prepare', side_effect=OSError('書けない')):
            runtime.prepare_ahead(temp, SAI, '2026-12-11', synthetic_store_rows(SAI, start='2026-10-01', days=60))
            self.assertIn('先回り学習に失敗しました', (Path(temp) / 'daily-learning' / runtime.TRACE_NAME).read_text(encoding='utf-8'))
            self.assertIn('先回り学習', (Path(temp) / 'errors.log').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
