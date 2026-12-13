"""イベント別自動学習（段階1・段階2・段階3）の網羅的単体・統合試験。"""
from __future__ import annotations

from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import event_candidates as ec  # noqa: E402
import event_learning as el  # noqa: E402

HALF_KANA_RE = re.compile(r'[｡-ﾟ]')
REPO_ROOT = Path(__file__).resolve().parents[2]


def _meruhen_row(store: str, day: str, rack: int, machine: str,
                 games: int = 4000, bb: int = 16, rb: int = 14, net: int = 600) -> dict:
    return {
        'store': store,
        'day': day,
        'rack': rack,
        'machine': machine,
        'games': games,
        'bb': bb,
        'rb': rb,
        'jo_net': net,
    }


def _pscube_row(day: str, rack: int, machine: str,
                games: int = 4000, bb: int = 16, rb: int = 14, net: int = 600) -> dict:
    return {
        'store': ec.PSTATION_STORE,
        'day': day,
        'rack': rack,
        'machine': machine,
        'games': games,
        'bb': bb,
        'rb': rb,
        'net_medals': net,
    }


def _make_day_rows(store: str, day: str, *, jug_plus: int, hana_plus: int, at_plus: int,
                   jug_n: int = 10, hana_n: int = 10, at_n: int = 10) -> list[dict]:
    rows: list[dict] = []
    fn = _pscube_row if store == ec.PSTATION_STORE else (lambda d, rk, m, **kw: _meruhen_row(store, d, rk, m, **kw))
    rk_base = 1300 if store == ec.PSTATION_STORE else 100
    for i in range(jug_n):
        plus = i < jug_plus
        rows.append(fn(day, rk_base + i + 1, 'ﾏｲｼﾞｬｸﾞﾗｰV', games=4500, bb=18 if plus else 10,
                       rb=16 if plus else 8, net=900 if plus else -700))
    for i in range(hana_n):
        plus = i < hana_plus
        rows.append(fn(day, rk_base + 50 + i + 1, 'キングハナハナ-30', games=4500, bb=18 if plus else 10,
                       rb=15 if plus else 8, net=900 if plus else -700))
    for i in range(at_n):
        plus = i < at_plus
        rows.append(fn(day, rk_base + 100 + i + 1, 'L北斗の拳', games=4500, bb=20 if plus else 9,
                       rb=0, net=1200 if plus else -900))
    return rows


def _prior_event(name: str, day: str) -> dict:
    prev = el.shift_day(day, -1)
    return {'name': name, 'updated_at': f'{prev}T21:00:00+09:00'}


def _same_day_event(name: str, day: str) -> dict:
    return {'name': name, 'updated_at': f'{day}T10:30:00+09:00'}


class TestStage1EventTrendLearner(unittest.TestCase):
    def test_prior_entry_only_excludes_same_day_and_missing_timestamp(self):
        store = 'saiwaichou'
        rows_sd: dict[tuple[str, str], list[dict]] = {}
        events: dict[tuple[str, str], dict] = {}
        start = date(2026, 6, 1)
        for offset in range(60):
            d = (start + timedelta(days=offset)).isoformat()
            # 基準はプラス率 30%
            jug_p = 3
            if offset in (32, 36, 40, 44, 48, 52):
                # 当日入力のイベント（＊付き相当）：全勝でも学習から除外されるべき
                events[(store, d)] = _same_day_event('当日後付け取材', d)
                jug_p = 10
            elif offset in (33, 37, 41, 45, 49):
                # updated_at 欠落のイベントも学習から除外されるべき
                events[(store, d)] = {'name': '時刻不明取材'}
                jug_p = 10
            rows_sd[(store, d)] = _make_day_rows(store, d, jug_plus=jug_p, hana_plus=3, at_plus=3)

        ref_day = (start + timedelta(days=70)).isoformat()
        learner = el.Stage1EventTrendLearner.fit(rows_sd, events, ref_day)
        self.assertIsNone(learner.lookup(store, ['ev_raw:当日後付け取材'], 'cat:juggler'))
        self.assertIsNone(learner.lookup(store, ['ev_raw:時刻不明取材'], 'cat:juggler'))

    def test_maturity_lag_8_days_and_no_future_leak(self):
        store = 'saiwaichou'
        rows_sd: dict[tuple[str, str], list[dict]] = {}
        events: dict[tuple[str, str], dict] = {}
        start = date(2026, 6, 1)
        # 0..39日：通常日（プラス率30%）
        for offset in range(48):
            d = (start + timedelta(days=offset)).isoformat()
            jug_p = 3
            # 40日目にだけ前日入力のイベントで全勝（+70pt）
            if offset == 40:
                events[(store, d)] = _prior_event('遅延検証取材', d)
                jug_p = 10
            rows_sd[(store, d)] = _make_day_rows(store, d, jug_plus=jug_p, hana_plus=3, at_plus=3)

        event_day = (start + timedelta(days=40)).isoformat()
        day_plus7 = el.shift_day(event_day, 7)
        day_plus8 = el.shift_day(event_day, 8)
        # ref_day = day_plus8 で fit しておき、as_of_day ごとに厳密参照をテスト
        learner = el.Stage1EventTrendLearner.fit(rows_sd, events, day_plus8)
        self.assertIsNone(learner.lookup(store, ['ev_raw:遅延検証取材'], 'cat:juggler', as_of_day=day_plus7))
        st8 = learner.lookup(store, ['ev_raw:遅延検証取材'], 'cat:juggler', as_of_day=day_plus8)
        self.assertIsNotNone(st8)
        self.assertEqual(st8['n_raw'], 1)

    def test_shrinkage_prevents_overreacting_to_one_or_two_hits(self):
        store = 'saiwaichou'
        rows_sd: dict[tuple[str, str], list[dict]] = {}
        events: dict[tuple[str, str], dict] = {}
        start = date(2026, 6, 1)
        for offset in range(45):
            d = (start + timedelta(days=offset)).isoformat()
            jug_p = 3
            if offset in (32, 36):  # 2回だけ全勝
                events[(store, d)] = _prior_event('二回偶然取材', d)
                jug_p = 10
            rows_sd[(store, d)] = _make_day_rows(store, d, jug_plus=jug_p, hana_plus=3, at_plus=3)

        ref_day = (start + timedelta(days=50)).isoformat()
        learner = el.Stage1EventTrendLearner.fit(rows_sd, events, ref_day)
        st = learner.lookup(store, ['ev_raw:二回偶然取材'], 'cat:juggler')
        self.assertIsNotNone(st)
        self.assertEqual(st['verdict'], 'neutral')
        # 経験ベイズ収縮により、生 +70pt でも事前K=6に強く引っ張られて +25pt 以下に収まる
        self.assertLess(st['lift'], 0.25)

    def test_unknown_event_key_normalizes_edition_numbers_without_stripping_words(self):
        k1 = el.extract_event_keys('saiwaichou', '2026-08-10', _prior_event('第3回ミラクル取材！', '2026-08-10'))
        k2 = el.extract_event_keys('saiwaichou', '2026-08-10', _prior_event('2回目ミラクル取材', '2026-08-10'))
        self.assertIn('ev_raw:ミラクル取材', k1)
        self.assertIn('ev_raw:ミラクル取材', k2)
        k3 = el.extract_event_keys('saiwaichou', '2026-08-10', _prior_event('第一回転取材', '2026-08-10'))
        self.assertIn('ev_raw:第一回転取材', k3)

    def test_detects_strong_weak_demotion_and_unknown_event_discovery(self):
        store = 'saiwaichou'
        rows_sd: dict[tuple[str, str], list[dict]] = {}
        events: dict[tuple[str, str], dict] = {}
        start = date(2026, 5, 1)
        for offset in range(95):
            d = (start + timedelta(days=offset)).isoformat()
            dt = date.fromisoformat(d)
            jug_p = 5  # 平常 50%
            if dt.day in (5, 15, 25) and offset >= 30:
                # 5のつく日のジャグラーが直近ずっと弱化（0%）
                jug_p = 0
            elif offset in (34, 41, 48, 55, 62, 69, 76):
                # 未知の新規取材「ミラクル取材」でジャグラーが毎回 100%
                events[(store, d)] = _prior_event('ミラクル取材', d)
                jug_p = 10
            rows_sd[(store, d)] = _make_day_rows(store, d, jug_plus=jug_p, hana_plus=4, at_plus=4)

        target_day5 = '2026-08-15'
        target_new = '2026-08-16'
        # input_day 用の行を追加
        rows_sd[(store, '2026-08-14')] = _make_day_rows(store, '2026-08-14', jug_plus=5, hana_plus=4, at_plus=4)
        rows_sd[(store, '2026-08-15')] = _make_day_rows(store, '2026-08-15', jug_plus=5, hana_plus=4, at_plus=4)
        events[(store, target_new)] = _prior_event('ミラクル取材', target_new)

        ctx = el.build_learning_context(rows_sd, events, [target_day5, target_new], target_new, stores=(store,))
        # 5のつく日ジャグラーは weak 判定
        st_weak = ctx.stage1.lookup(store, ['cal:day5'], 'cat:juggler', as_of_day=target_day5)
        self.assertIsNotNone(st_weak)
        self.assertEqual(st_weak['verdict'], 'weak')
        # 未知取材は strong で発見
        disc = ctx.stage1.discover_unknown_events(store, ['ev_raw:ミラクル取材'], as_of_day=target_new)
        self.assertTrue(any(d['category'] == 'cat:juggler' and d['verdict'] == 'strong' for d in disc))

        all_rows = [r for rs in rows_sd.values() for r in rs]
        doc = ec.build_document(
            {'rows': all_rows, 'events': events, 'history_weeks': {}, 'low_racks_by_day': {}, 'daily_doc': None},
            now=datetime(2026, 8, 15, 1, 0, tzinfo=ec.JST),
            target_days=[target_day5, target_new],
            learning=ctx,
        )
        by_day = {d['target']: d['stores'][0] for d in doc['days']}
        # 5のつく日：既存ジャグラーセクションが最近弱め（学習）＆cautionへ自動降格
        sec_day5 = next(s for s in by_day[target_day5]['sections'] if 'ジャグラー系' in s['title'])
        self.assertEqual(sec_day5['badge'], '最近弱め（学習）')
        self.assertEqual(sec_day5['tone'], 'caution')
        self.assertIn('【自動学習', sec_day5['note'])
        # 未知取材日：手書きルール非該当でも「学習検出：ジャグラー系（ミラクル取材）」が自動生成される
        sec_new = next(s for s in by_day[target_new]['sections'] if '学習検出：ジャグラー系' in s['title'])
        self.assertEqual(sec_new['badge'], '学習検出')
        self.assertEqual(sec_new['tone'], 'strong')
        self.assertTrue(len(sec_new['racks']) > 0)
        self.assertIsNone(HALF_KANA_RE.search(json.dumps(doc, ensure_ascii=False)))

    def test_forgetting_tracks_regime_shift(self):
        store = 'saiwaichou'
        rows_sd: dict[tuple[str, str], list[dict]] = {}
        events: dict[tuple[str, str], dict] = {}
        start = date(2026, 1, 1)
        for offset in range(210):
            d = (start + timedelta(days=offset)).isoformat()
            jug_p = 5
            if offset in (32, 38, 44, 50):  # 古い4回は超強め（100%）
                events[(store, d)] = _prior_event('変化取材', d)
                jug_p = 10
            elif offset in (165, 171, 177, 183):  # 最近の4回は超弱め（0%）
                events[(store, d)] = _prior_event('変化取材', d)
                jug_p = 0
            rows_sd[(store, d)] = _make_day_rows(store, d, jug_plus=jug_p, hana_plus=4, at_plus=4)

        ref_day = (start + timedelta(days=200)).isoformat()
        learner = el.Stage1EventTrendLearner.fit(rows_sd, events, ref_day)
        st = learner.lookup(store, ['ev_raw:変化取材'], 'cat:juggler')
        self.assertIsNotNone(st)
        # 同じ4勝 vs 4敗でも忘却半減期120日により直近の弱化が優勢（lift < 0）
        self.assertLess(st['lift'], 0.0)

    def test_day_cache_invalidates_when_row_values_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            store_db = el.EventLearningStore(Path(tmp) / 'state.sqlite3')
            try:
                rows_sd = {}
                events = {}
                start = date(2026, 6, 1)
                for offset in range(36):
                    d = (start + timedelta(days=offset)).isoformat()
                    rows_sd[('saiwaichou', d)] = _make_day_rows('saiwaichou', d, jug_plus=5, hana_plus=5, at_plus=5)
                ev_day = (start + timedelta(days=34)).isoformat()
                events[('saiwaichou', ev_day)] = _prior_event('キャッシュ検証取材', ev_day)
                ref_day = el.shift_day(ev_day, 10)

                s1_a = el.Stage1EventTrendLearner.fit(rows_sd, events, ref_day, store_cache=store_db)
                st_a = s1_a.lookup('saiwaichou', ['ev_raw:キャッシュ検証取材'], 'cat:juggler')
                # 台数は同じまま中身を全勝へ書き換えたときキャッシュが自動無効化されること
                rows_sd[('saiwaichou', ev_day)] = _make_day_rows('saiwaichou', ev_day, jug_plus=10, hana_plus=5, at_plus=5)
                s1_b = el.Stage1EventTrendLearner.fit(rows_sd, events, ref_day, store_cache=store_db)
                st_b = s1_b.lookup('saiwaichou', ['ev_raw:キャッシュ検証取材'], 'cat:juggler')
                self.assertGreater(st_b['lift'], st_a['lift'])
            finally:
                store_db.close()


class TestStage2RuleWeightLearner(unittest.TestCase):
    def test_first_write_immutable_and_8day_maturity_scoring(self):
        with tempfile.TemporaryDirectory() as tmp:
            st = el.EventLearningStore(Path(tmp) / 'state.sqlite3')
            try:
                ok1 = st.save_rule_prediction('2026-08-01', 'saiwaichou', 'sw:hana_day30',
                                              'cal:day30', [101, 102], [101, 102, 103, 104], '2026-07-31T23:40:00+09:00')
                ok2 = st.save_rule_prediction('2026-08-01', 'saiwaichou', 'sw:hana_day30',
                                              'cal:day30', [999], [101, 102, 103, 104], '2026-08-01T09:00:00+09:00')
                self.assertTrue(ok1)
                self.assertFalse(ok2)  # 初回固定：上書き不可

                rows_sd = {
                    ('saiwaichou', '2026-08-01'): [
                        _meruhen_row('saiwaichou', '2026-08-01', 101, 'キングハナハナ-30', net=1000),
                        _meruhen_row('saiwaichou', '2026-08-01', 102, 'キングハナハナ-30', net=800),
                        _meruhen_row('saiwaichou', '2026-08-01', 103, 'マイジャグラーV', net=-500),
                        _meruhen_row('saiwaichou', '2026-08-01', 104, 'マイジャグラーV', net=-800),
                    ]
                }
                # 7日後（2026-08-08）は未成熟のため採点しない
                r7 = st.record_mature_outcomes(rows_sd, '2026-08-08', '2026-08-08T01:00:00+09:00')
                self.assertEqual(r7['rule_outcomes'], 0)
                # 8日後（2026-08-09）に1回だけ自動採点
                r8 = st.record_mature_outcomes(rows_sd, '2026-08-09', '2026-08-09T01:00:00+09:00')
                self.assertEqual(r8['rule_outcomes'], 1)
                # 2回目は重複登録されない
                r8_dup = st.record_mature_outcomes(rows_sd, '2026-08-09', '2026-08-09T02:00:00+09:00')
                self.assertEqual(r8_dup['rule_outcomes'], 0)
                outs = st.load_rule_outcomes('2026-08-09')
                self.assertEqual(len(outs), 1)
                # 101・102ともプラス（1.0） vs 全体（0.5）→ diff = +0.5
                self.assertAlmostEqual(outs[0]['diff'], 0.5, places=4)
            finally:
                st.close()

    def test_weights_reorder_sections_and_adjust_nagamachi_variety_scores(self):
        # ルール重みがセクション順と長町南バラエティ台順位へ反映されること
        outcomes = []
        for i in range(6):
            d = el.shift_day('2026-07-01', i * 3)
            outcomes.append({'target': d, 'store': ec.PSTATION_STORE, 'rule_id': 'ps:day5_normal', 'diff': -0.35})
            outcomes.append({'target': d, 'store': ec.PSTATION_STORE, 'rule_id': 'ps:machine_match', 'diff': +0.40})
            outcomes.append({'target': d, 'store': 'nagamachiminami', 'rule_id': 'nm:var_500_unlucky', 'diff': -0.45})
            outcomes.append({'target': d, 'store': 'nagamachiminami', 'rule_id': 'nm:var_at_unexploded', 'diff': +0.45})
        stage2 = el.Stage2RuleWeightLearner.fit(outcomes, '2026-08-10')
        w_low = stage2.get_weight(ec.PSTATION_STORE, 'ps:day5_normal')
        w_high = stage2.get_weight(ec.PSTATION_STORE, 'ps:machine_match')
        self.assertLess(w_low, 1.0)
        self.assertGreater(w_high, 1.0)
        self.assertGreaterEqual(w_low, el.RULE_WEIGHT_MIN)
        self.assertLessEqual(w_high, el.RULE_WEIGHT_MAX)

        # P-STATION：本来 5の日セクションが先、機種名一致セクションが後だが、重み順で機種名一致が先頭に上がる
        ctx = el.EventLearningContext(
            stage1=el.Stage1EventTrendLearner({}),
            stage2=stage2,
            stage3_by_store_target={},
            ref_day='2026-08-15',
        )
        rows = [
            _pscube_row('2026-08-14', 1310, 'ゴーゴージャグラー3', games=5000, net=800),
            _pscube_row('2026-08-14', 1201, 'L北斗の拳', games=5000, net=800),
            # 長町南バラエティ：500番台高稼働不発（本来3点）vs AT島週未爆発×好挙動（本来3点）
            _meruhen_row('nagamachiminami', '2026-08-14', 501, 'バラA', games=4500, bb=8, rb=6, net=-800),
            _meruhen_row('nagamachiminami', '2026-08-14', 635, 'バラB', games=3500, bb=15, rb=8, net=1400),
            _meruhen_row('nagamachiminami', '2026-08-14', 640, 'バラC', games=1200, bb=2, rb=1, net=-300),
            _meruhen_row('nagamachiminami', '2026-08-14', 101, 'マイジャグラーV', games=4000, net=200),
            _meruhen_row('nagamachiminami', '2026-08-14', 102, 'マイジャグラーV', games=4000, net=200),
            _meruhen_row('nagamachiminami', '2026-08-14', 103, 'マイジャグラーV', games=4000, net=200),
        ]
        events = {
            (ec.PSTATION_STORE, '2026-08-15'): _prior_event('北斗の拳取材', '2026-08-15'),
            ('nagamachiminami', '2026-08-15'): _prior_event('バラエティおすすめ週', '2026-08-15'),
        }
        doc = ec.build_document(
            {'rows': rows, 'events': events, 'history_weeks': {}, 'low_racks_by_day': {}, 'daily_doc': None},
            now=datetime(2026, 8, 15, 1, 0, tzinfo=ec.JST),
            target_days=['2026-08-15'],
            learning=ctx,
        )
        stores_map = {s['store']: s for s in doc['days'][0]['stores']}
        ps_titles = [s['title'] for s in stores_map[ec.PSTATION_STORE]['sections']]
        self.assertIn('対象機種のピックアップ', ps_titles[0])
        self.assertIn('【ルール重み', stores_map[ec.PSTATION_STORE]['sections'][0]['note'])

        nm_sec = next(s for s in stores_map['nagamachiminami']['sections'] if 'バラエティ注目候補' in s['title'])
        # 重み差により AT島635番が500番台501番より上位になる
        self.assertEqual(nm_sec['racks'][0]['rack'], 635)


class TestStage3EventAwareModel(unittest.TestCase):
    def _build_synthetic_history(self, store: str, n_days: int = 36):
        rows_by_day: dict[str, list[dict]] = {}
        events: dict[tuple[str, str], dict] = {}
        start = date(2026, 5, 1)
        for offset in range(n_days):
            d = (start + timedelta(days=offset)).isoformat()
            is_ev = (offset % 4 == 0)
            if is_ev:
                events[(store, d)] = _prior_event('北斗の拳取材', d)
            day_rows: list[dict] = []
            # 6台構成 × 2機種：イベント日は前日凹み台が強く、通常日は前日好調台が強い合成法則
            for m_idx, m_name in enumerate(('ﾏｲｼﾞｬｸﾞﾗｰV', 'L ｽﾏｽﾛ北斗')):
                for i in range(6):
                    rk = (1200 if store == ec.PSTATION_STORE else 200) + m_idx * 20 + i + 1
                    # 周期的に前日の高低を作り、翌日に明確な信号を与える
                    prev_high = ((offset + i) % 2 == 0)
                    if offset > 0:
                        prev_was_high = (((offset - 1) + i) % 2 == 0)
                        win = (not prev_was_high) if is_ev else prev_was_high
                    else:
                        win = prev_high
                    net = 1100 if win else -900
                    g = 5200 if win else 3600
                    bb = 22 if win else 10
                    rb = 18 if win else 8
                    if store == ec.PSTATION_STORE:
                        day_rows.append(_pscube_row(d, rk, m_name, games=g, bb=bb, rb=rb, net=net))
                    else:
                        day_rows.append(_meruhen_row(store, d, rk, m_name, games=g, bb=bb, rb=rb, net=net))
            rows_by_day[d] = day_rows
        return rows_by_day, events, start

    def test_stage3_strict_8day_no_leak_and_event_day_only_section(self):
        store = 'saiwaichou'
        rows_by_day, events, start = self._build_synthetic_history(store, n_days=40)
        target_ev = (start + timedelta(days=40)).isoformat()   # offset=40 -> イベント日
        input_day = (start + timedelta(days=39)).isoformat()
        events[(store, target_ev)] = _prior_event('北斗の拳取材', target_ev)

        rows_sd = {(store, d): rs for d, rs in rows_by_day.items()}
        stage1_a = el.Stage1EventTrendLearner.fit(rows_sd, events, target_ev)
        m_a = el.EventAwareBlindModel(store)
        res_a = m_a.fit_and_rank(rows_by_day, events, target_ev, input_day, stage1_a)
        self.assertTrue(res_a['ready'])
        self.assertGreaterEqual(res_a['trained_days'], el.STAGE3_MIN_TRAIN_DAYS)
        self.assertGreaterEqual(res_a['trained_event_days'], el.STAGE3_MIN_EVENT_DAYS)
        self.assertTrue(len(res_a['event_racks']) > 0)

        # target - 7 〜 target - 2 のラベルをすべて極端に反転しても、target の学習重みは1ビットも変わらない
        rows_mut = {d: [dict(r) for r in rs] for d, rs in rows_by_day.items()}
        cutoff = el.shift_day(target_ev, -el.MATURITY_LAG)
        for d, rs in rows_mut.items():
            if cutoff < d < input_day:
                for r in rs:
                    r['jo_net'] = -int(r['jo_net'])
        rows_sd_mut = {(store, d): rs for d, rs in rows_mut.items()}
        stage1_b = el.Stage1EventTrendLearner.fit(rows_sd_mut, events, target_ev)
        m_b = el.EventAwareBlindModel(store)
        res_b = m_b.fit_and_rank(rows_mut, events, target_ev, input_day, stage1_b)
        self.assertEqual(res_a['trained_days'], res_b['trained_days'])
        self.assertEqual(res_a['trained_event_days'], res_b['trained_event_days'])
        self.assertEqual(m_a._weights_ev, m_b._weights_ev)

        # イベント日には折りたたみセクションが出力され、半角カナ0文字
        ctx = el.EventLearningContext(
            stage1=stage1_a,
            stage2=el.Stage2RuleWeightLearner({}),
            stage3_by_store_target={(store, target_ev): res_a},
            ref_day=target_ev,
        )
        doc_ev = ec.build_document(
            {'rows': [r for rs in rows_by_day.values() for r in rs], 'events': events,
             'history_weeks': {}, 'low_racks_by_day': {}, 'daily_doc': None},
            now=datetime(2026, 6, 10, 1, 0, tzinfo=ec.JST),
            target_days=[target_ev],
            learning=ctx,
        )
        s3_sec = next(s for s in doc_ev['days'][0]['stores'][0]['sections'] if 'イベント学習モデル注目台' in s['title'])
        self.assertTrue(s3_sec['collapsed'])
        self.assertEqual(s3_sec['badge'], 'イベント学習')
        self.assertIsNone(HALF_KANA_RE.search(json.dumps(doc_ev, ensure_ascii=False)))

        # イベント非該当の通常営業日（2026-06-12、金曜・特定日なし・イベントなし）には段階3セクションを出さない
        target_plain = '2026-06-12'
        rows_plain = {**rows_by_day, '2026-06-11': [dict(r, day='2026-06-11') for r in rows_by_day[input_day]]}
        ctx_plain = el.EventLearningContext(
            stage1=stage1_a,
            stage2=el.Stage2RuleWeightLearner({}),
            stage3_by_store_target={(store, target_plain): res_a},
            ref_day=target_plain,
        )
        doc_plain = ec.build_document(
            {'rows': [r for rs in rows_plain.values() for r in rs], 'events': events,
             'history_weeks': {}, 'low_racks_by_day': {}, 'daily_doc': None},
            now=datetime(2026, 6, 12, 1, 0, tzinfo=ec.JST),
            target_days=[target_plain],
            learning=ctx_plain,
        )
        self.assertEqual(doc_plain['days'], [])

    def test_stage3_fit_and_rank_many_matches_independent_single_day_runs(self):
        store = 'saiwaichou'
        rows_by_day, events, start = self._build_synthetic_history(store, n_days=40)
        t1 = (start + timedelta(days=39)).isoformat()
        t2 = (start + timedelta(days=40)).isoformat()
        inp1 = (start + timedelta(days=38)).isoformat()
        inp2 = (start + timedelta(days=39)).isoformat()
        events[(store, t2)] = _prior_event('北斗の拳取材', t2)
        rows_sd = {(store, d): rs for d, rs in rows_by_day.items()}
        stage1 = el.Stage1EventTrendLearner.fit(rows_sd, events, t2)

        r_single_1 = el.EventAwareBlindModel(store).fit_and_rank(rows_by_day, events, t1, inp1, stage1)
        r_single_2 = el.EventAwareBlindModel(store).fit_and_rank(rows_by_day, events, t2, inp2, stage1)
        r_many = el.EventAwareBlindModel(store).fit_and_rank_many(rows_by_day, events, [(t1, inp1), (t2, inp2)], stage1)

        for key in ('ready', 'trained_days', 'trained_event_days', 'event_top', 'baseline_top', 'event_feature_norm'):
            self.assertEqual(r_many[t1][key], r_single_1[key], msg=f't1 {key} mismatch')
            self.assertEqual(r_many[t2][key], r_single_2[key], msg=f't2 {key} mismatch')


class TestEndToEndLearningAndGasProjection(unittest.TestCase):
    def _write_dbs(self, data_dir: Path, meruhen_rows: list[dict], pscube_rows: list[dict],
                   events: dict[tuple[str, str], dict]) -> None:
        mdb = sqlite3.connect(data_dir / 'database.sqlite3')
        mdb.execute('CREATE TABLE IF NOT EXISTS days (key TEXT PRIMARY KEY, store TEXT, day TEXT, payload TEXT)')
        mdb.execute('CREATE TABLE IF NOT EXISTS app_state (state_key TEXT PRIMARY KEY, value TEXT)')
        for i, r in enumerate(meruhen_rows):
            mdb.execute('INSERT OR REPLACE INTO days VALUES (?,?,?,?)',
                        (f'{r["store"]}|{r["day"]}|{r["rack"]}|{i}', r['store'], r['day'],
                         json.dumps(r, ensure_ascii=False)))
        meruhen_evs = [
            {'store': st, 'day': d, 'name': v['name'], 'updated_at': v.get('updated_at')}
            for (st, d), v in events.items() if st != ec.PSTATION_STORE
        ]
        mdb.execute('INSERT OR REPLACE INTO app_state VALUES (?,?)',
                    ('date_events', json.dumps(meruhen_evs, ensure_ascii=False)))
        mdb.commit()
        mdb.close()

        pdb = sqlite3.connect(data_dir / 'pscube.sqlite3')
        pdb.execute('CREATE TABLE IF NOT EXISTS records (key TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        pdb.execute('CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        for r in pscube_rows:
            payload = {**r, 'store': 'c740601', 'rate': '20'}
            key = json.dumps(['c740601', '20', r['machine'], r['rack'], r['day']], ensure_ascii=False, separators=(',', ':'))
            pdb.execute('INSERT OR REPLACE INTO records VALUES (?,?)', (key, json.dumps(payload, ensure_ascii=False)))
        ps_evs = [
            {'store': 'c740601', 'rate': '20', 'day': d, 'name': v['name'], 'updated_at': v.get('updated_at')}
            for (st, d), v in events.items() if st == ec.PSTATION_STORE
        ]
        pdb.execute('INSERT OR REPLACE INTO state VALUES (?,?)',
                    ('date_events', json.dumps(ps_evs, ensure_ascii=False)))
        pdb.commit()
        pdb.close()

    def test_end_to_end_run_isolates_journal_respects_skip_sources_and_passes_gas_projection(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            meruhen_rows: list[dict] = []
            pscube_rows: list[dict] = []
            events: dict[tuple[str, str], dict] = {}
            start = date(2026, 6, 1)
            for offset in range(42):
                d = (start + timedelta(days=offset)).isoformat()
                is_ev = (offset % 5 == 0)
                if is_ev:
                    events[('saiwaichou', d)] = _prior_event('新テスト取材', d)
                    events[(ec.PSTATION_STORE, d)] = _prior_event('整列ドリラー取材', d)
                meruhen_rows.extend(_make_day_rows('saiwaichou', d, jug_plus=9 if is_ev else 3, hana_plus=4, at_plus=4))
                pscube_rows.extend(_make_day_rows(ec.PSTATION_STORE, d, jug_plus=8 if is_ev else 4, hana_plus=4, at_plus=4))

            # 対象日（42日目 = 2026-07-13）のイベント設定
            t_day = (start + timedelta(days=42)).isoformat()
            events[('saiwaichou', t_day)] = _prior_event('新テスト取材', t_day)
            events[(ec.PSTATION_STORE, t_day)] = _prior_event('整列ドリラー取材', t_day)
            self._write_dbs(data_dir, meruhen_rows, pscube_rows, events)

            # 1) skip_sources=('meruhen',) で実行：メルヘンは state.sqlite3 に記録されない
            res_skip = ec.run(
                data_dir,
                sync=False,
                clock=lambda: datetime(2026, 7, 13, 1, 0, tzinfo=ec.JST),
                target_days=[t_day],
                skip_sources=('meruhen',),
            )
            self.assertTrue(res_skip['learning_active'])
            # 既存の本番日次学習DB（journal.sqlite3）は一切作成・接触されない
            self.assertFalse((data_dir / 'daily-learning' / 'journal.sqlite3').exists())
            state_db = sqlite3.connect(data_dir / 'event-learning' / 'state.sqlite3')
            try:
                meruhen_preds = state_db.execute(
                    "SELECT COUNT(*) FROM model_predictions WHERE store IN ('saiwaichou', 'nagamachiminami')"
                ).fetchone()[0]
                ps_preds = state_db.execute(
                    "SELECT COUNT(*) FROM model_predictions WHERE store = ?", (ec.PSTATION_STORE,)
                ).fetchone()[0]
                self.assertEqual(meruhen_preds, 0)
                self.assertGreater(ps_preds, 0)
            finally:
                state_db.close()

            # 2) 全店舗アクティブで実行：段階1（未知取材発見）＋段階2（ルール記録）＋段階3（イベント学習モデル）入りJSON生成
            res_full = ec.run(
                data_dir,
                sync=False,
                clock=lambda: datetime(2026, 7, 13, 1, 5, tzinfo=ec.JST),
                target_days=[t_day],
            )
            doc = res_full['document']
            self.assertIsNone(HALF_KANA_RE.search(json.dumps(doc, ensure_ascii=False)))
            sw = next(s for s in doc['days'][0]['stores'] if s['store'] == 'saiwaichou')
            titles = [s['title'] for s in sw['sections']]
            self.assertTrue(any('学習検出：ジャグラー系' in t for t in titles))
            self.assertTrue(any('イベント学習モデル注目台' in t for t in titles))

            # 3) 実際の Google スクリプト射影（event_candidates_projection.js）を Node.js vm で通して 100% 互換確認
            if shutil.which('node'):
                proj_js = REPO_ROOT / 'database_android' / 'tool' / 'event_candidates_projection.js'
                doc_path = data_dir / 'event-candidates.json'
                node_code = (
                    f"const fs = require('fs'), vm = require('vm');"
                    f"const ctx = {{}};"
                    f"vm.runInNewContext(fs.readFileSync({json.dumps(str(proj_js))}, 'utf8'), ctx);"
                    f"const raw = JSON.parse(fs.readFileSync({json.dumps(str(doc_path))}, 'utf8'));"
                    f"const out = ctx.projectEventCandidates(raw);"
                    f"if (!out || !out.days || out.days.length !== raw.days.length) process.exit(2);"
                    f"console.log(JSON.stringify({{days: out.days.length, stores: out.days[0].stores.length, "
                    f"sections: out.days[0].stores.map(s => s.sections.length)}}));"
                )
                proc = subprocess.run(['node', '-e', node_code], capture_output=True, text=True, check=False)
                self.assertEqual(proc.returncode, 0, msg=f'GAS射影失敗: stdout={proc.stdout} stderr={proc.stderr}')
                summary = json.loads(proc.stdout.strip())
                self.assertEqual(summary['days'], 1)
                self.assertGreaterEqual(summary['stores'], 2)

            # 4) 対象日(t_day)の結果データが蓄積され、8日後(t_day + 8)に再実行すると rule_outcomes / model_outcomes が自動採点される
            meruhen_rows.extend(_make_day_rows('saiwaichou', t_day, jug_plus=9, hana_plus=4, at_plus=4))
            pscube_rows.extend(_make_day_rows(ec.PSTATION_STORE, t_day, jug_plus=8, hana_plus=4, at_plus=4))
            t_plus8 = el.shift_day(t_day, 8)
            t_plus7 = el.shift_day(t_day, 7)
            meruhen_rows.extend(_make_day_rows('saiwaichou', t_plus7, jug_plus=4, hana_plus=4, at_plus=4))
            pscube_rows.extend(_make_day_rows(ec.PSTATION_STORE, t_plus7, jug_plus=4, hana_plus=4, at_plus=4))
            self._write_dbs(data_dir, meruhen_rows, pscube_rows, events)

            ec.run(
                data_dir,
                sync=False,
                clock=lambda: datetime.fromisoformat(f'{t_plus8}T01:00:00+09:00'),
                target_days=[t_plus8],
            )
            state_db2 = sqlite3.connect(data_dir / 'event-learning' / 'state.sqlite3')
            try:
                r_out_cnt = state_db2.execute('SELECT COUNT(*) FROM rule_outcomes WHERE target = ?', (t_day,)).fetchone()[0]
                m_out_cnt = state_db2.execute('SELECT COUNT(*) FROM model_outcomes WHERE target = ?', (t_day,)).fetchone()[0]
                self.assertGreater(r_out_cnt, 0)
                self.assertGreater(m_out_cnt, 0)
            finally:
                state_db2.close()

    def test_pstation_public_report_event_keys_and_no_false_machine_match(self):
        machines = ['スマスロ北斗の拳', 'マイジャグラーV', 'ジャグラーガールズSS', 'L東京喰種']
        cases = (
            ('大和の神 月読命', 'ev:yamato', []),
            ('天照大御神(マイジャグ全)', 'ev:yamato', ['マイジャグラーV']),
            ('須佐之男命', 'ev:yamato', []),
            ('火乃迦具土', 'ev:yamato', []),
            ('超 Re PLAY取材', 'ev:replay', []),
            ('ツキヌケ取材（北斗）', 'ev:tsukinuke', ['スマスロ北斗の拳']),
            ('終末への挑戦', 'ev:shumatsu', []),
            ('COME BACK取材', 'ev:comeback', []),
            ('CLIMAX', 'ev:climax', []),
            ('アルティメットスロット', 'ev:ultimate', []),
            ('全国結集取材', 'ev:zenkoku', []),
            ('スロパチガール来店S', 'ev:slopachi_girl', []),
            ('スロパチステーション来店取材(赤)', 'ev:slopachi_raiten', []),
        )
        for ev_name, expected_key, expected_machines in cases:
            matched = el.extract_event_machine_matches(ev_name, machines)
            self.assertEqual(matched, expected_machines, msg=f'{ev_name} の機種一致が期待と異なる')
            keys = el.extract_event_keys(
                ec.PSTATION_STORE, '2026-12-12', _prior_event(ev_name, '2026-12-12'),
                matched_machines=matched,
            )
            self.assertIn(expected_key, keys, msg=f'{ev_name} で {expected_key} が抽出されない: {keys}')
            if expected_key == 'ev:slopachi_girl':
                self.assertNotIn('ev:slopachi_raiten', keys)
            if expected_key == 'ev:slopachi_raiten':
                self.assertNotIn('ev:slopachi_girl', keys)


class TestPriorEntryStrictLearningBoundaries(unittest.TestCase):
    """2026-12-13 点検③：当日入力・時刻不明イベントを段階2・3の学習・比較から除外し、暦ベースと前日入力を維持する。"""

    def _pstation_cluster_rows(self, day: str, *, plus_count: int = 3) -> list[dict]:
        racks = (1233, 1235, 1236, 1241)
        out = []
        for idx, rk in enumerate(racks):
            win = idx < plus_count
            out.append(_pscube_row(
                day, rk, 'Lテスト機',
                games=4200, bb=16 if win else 8, rb=12 if win else 6,
                net=900 if win else -700,
            ))
        return out

    def _run_stage2_case(self, target: str, event_obj: dict | None, *, input_day: str):
        with tempfile.TemporaryDirectory() as tmp:
            store = el.EventLearningStore(Path(tmp) / 'state.sqlite3')
            try:
                rows = self._pstation_cluster_rows(input_day, plus_count=2)
                events = {(ec.PSTATION_STORE, target): event_obj} if event_obj is not None else {}
                ctx = el.EventLearningContext(
                    stage1=el.Stage1EventTrendLearner({}),
                    stage2=el.Stage2RuleWeightLearner({}),
                    stage3_by_store_target={},
                    ref_day=target,
                )

                def recorder(t_d, st, rid, ek, rks, base_rks):
                    store.save_rule_prediction(t_d, st, rid, ek, rks, base_rks, f'{target}T01:00:00+09:00')

                doc = ec.build_document(
                    {
                        'rows': rows,
                        'events': events,
                        'history_weeks': {},
                        'low_racks_by_day': {},
                        'daily_doc': None,
                    },
                    now=datetime.fromisoformat(f'{target}T01:00:00+09:00'),
                    target_days=[target],
                    learning=ctx,
                    rule_recorder=recorder,
                )
                preds = store.db.execute(
                    'SELECT rule_id, event_key FROM rule_predictions WHERE target = ? ORDER BY rule_id',
                    (target,),
                ).fetchall()
                # 7日後（未成熟）と8日後（成熟）で採点を確認
                rows_sd = {(ec.PSTATION_STORE, target): self._pstation_cluster_rows(target, plus_count=3)}
                day7 = el.shift_day(target, 7)
                day8 = el.shift_day(target, 8)
                res7 = store.record_mature_outcomes(rows_sd, day7, f'{day7}T01:00:00+09:00')
                res8 = store.record_mature_outcomes(rows_sd, day8, f'{day8}T01:00:00+09:00')
                s2 = el.Stage2RuleWeightLearner.fit(store.load_rule_outcomes(day8), day8)
                return doc, preds, res7, res8, s2
            finally:
                store.close()

    def test_jst_midnight_utc_boundaries_and_same_day_edit(self):
        target = '2026-12-03'
        # JST 0時直前・同じ瞬間のUTC表記は前日入力として有効
        self.assertTrue(el.entered_before_day({'name': '整列ドリラー取材', 'updated_at': '2026-12-02T23:59:59+09:00'}, target))
        self.assertTrue(el.entered_before_day({'name': '整列ドリラー取材', 'updated_at': '2026-12-02T14:59:59Z'}, target))
        # JST 0時ちょうど・同じ瞬間のUTC表記・当日修正・時刻不明はすべて除外
        self.assertFalse(el.entered_before_day({'name': '整列ドリラー取材', 'updated_at': '2026-12-03T00:00:00+09:00'}, target))
        self.assertFalse(el.entered_before_day({'name': '整列ドリラー取材', 'updated_at': '2026-12-02T15:00:00Z'}, target))
        self.assertFalse(el.entered_before_day({'name': '整列ドリラー取材(修正)', 'updated_at': '2026-12-03T09:00:00+09:00'}, target))
        self.assertFalse(el.entered_before_day({'name': '整列ドリラー取材', 'updated_at': None}, target))
        self.assertFalse(el.entered_before_day({'name': '整列ドリラー取材'}, target))
        self.assertFalse(el.entered_before_day({'name': '整列ドリラー取材', 'updated_at': '2026-12-02'}, target))

    def test_stage2_excludes_same_day_and_untimed_events_but_keeps_display_and_calendar(self):
        target = '2026-12-03'
        input_day = '2026-12-02'

        # 当日18時入力・時刻不明・JST 0時ちょうど(UTC 15:00Z)・当日修正はいずれも画面案内は出るが段階2には記録されない
        for ev_obj in (
            {'name': '整列ドリラー取材', 'updated_at': '2026-12-03T18:00:00+09:00'},
            {'name': '整列ドリラー取材', 'updated_at': '2026-12-02T15:00:00Z'},
            {'name': '整列ドリラー取材', 'updated_at': None},
            {'name': '整列ドリラー取材（当日修正）', 'updated_at': '2026-12-03T08:30:00+09:00'},
        ):
            doc, preds, res7, res8, s2 = self._run_stage2_case(target, ev_obj, input_day=input_day)
            self.assertEqual(len(doc['days']), 1, '画面への案内表示は維持する')
            self.assertEqual(preds, [], f'当日/時刻不明で段階2予測を保存しない: {ev_obj}')
            self.assertEqual(res7['rule_outcomes'], 0)
            self.assertEqual(res8['rule_outcomes'], 0)
            self.assertEqual(s2.get_weight(ec.PSTATION_STORE, 'ps:seiretsu_cluster'), 1.0)

        # 前日23:59:59 JST と同じ瞬間の UTC 14:59:59Z は段階2に記録され、8日後に初めて採点・重み反映される
        for ev_obj in (
            {'name': '整列ドリラー取材', 'updated_at': '2026-12-02T23:59:59+09:00'},
            {'name': '整列ドリラー取材', 'updated_at': '2026-12-02T14:59:59Z'},
        ):
            doc, preds, res7, res8, s2 = self._run_stage2_case(target, ev_obj, input_day=input_day)
            self.assertIn(('ps:seiretsu_cluster', 'ev:seiretsu'), preds)
            self.assertEqual(res7['rule_outcomes'], 0, '7日後は未成熟')
            self.assertGreater(res8['rule_outcomes'], 0, '8日後に採点')
            self.assertNotEqual(s2.get_weight(ec.PSTATION_STORE, 'ps:seiretsu_cluster'), 1.0)

        # 暦特定日（5のつく日: 2026-12-05）に当日イベントを重ねた場合：暦ベースの ps:day5_normal は残り、整列は除外される
        with tempfile.TemporaryDirectory() as tmp:
            store = el.EventLearningStore(Path(tmp) / 'state.sqlite3')
            try:
                cal_target = '2026-12-05'
                cal_input = '2026-12-04'
                rows = [
                    *self._pstation_cluster_rows(cal_input, plus_count=2),
                    _pscube_row(cal_input, 1301, 'ﾏｲｼﾞｬｸﾞﾗｰV', games=4500, bb=18, rb=16, net=800),
                ]
                ctx = el.EventLearningContext(
                    stage1=el.Stage1EventTrendLearner({}),
                    stage2=el.Stage2RuleWeightLearner({}),
                    stage3_by_store_target={},
                    ref_day=cal_target,
                )
                ec.build_document(
                    {
                        'rows': rows,
                        'events': {(ec.PSTATION_STORE, cal_target): {'name': '整列ドリラー取材', 'updated_at': '2026-12-05T10:00:00+09:00'}},
                        'history_weeks': {},
                        'low_racks_by_day': {},
                        'daily_doc': None,
                    },
                    now=datetime.fromisoformat('2026-12-05T11:00:00+09:00'),
                    target_days=[cal_target],
                    learning=ctx,
                    rule_recorder=lambda t_d, st, rid, ek, rks, brks: store.save_rule_prediction(
                        t_d, st, rid, ek, rks, brks, '2026-12-05T11:00:00+09:00',
                    ),
                )
                preds = store.db.execute(
                    'SELECT rule_id, event_key FROM rule_predictions WHERE target = ? ORDER BY rule_id',
                    (cal_target,),
                ).fetchall()
                self.assertIn(('ps:day5_normal', 'cal:day5'), preds)
                self.assertFalse(any(rid.startswith('ps:seiretsu') for rid, _ in preds))
            finally:
                store.close()

    def test_stage3_excludes_same_day_event_from_shadow_prediction_and_preserves_calendar(self):
        # 2026-12-03（木・非特定日）に当日入力イベント、2026-12-05（土・5のつく日）に当日入力イベント、
        # 2026-12-04（金・非特定日）に前日入力イベントを配置して段階3の固定保存を検証する。
        helper = TestEndToEndLearningAndGasProjection()
        start = date(2026, 10, 20)
        base_pscube: list[dict] = []
        base_events: dict[tuple[str, str], dict] = {}
        for offset in range(44):
            d = (start + timedelta(days=offset)).isoformat()  # 2026-10-20 〜 2026-12-02
            if offset % 5 == 0:
                base_events[(ec.PSTATION_STORE, d)] = _prior_event('整列ドリラー取材', d)
            base_pscube.extend(_make_day_rows(ec.PSTATION_STORE, d, jug_plus=8 if offset % 5 == 0 else 3, hana_plus=4, at_plus=4))

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            # 1) 非特定日 2026-12-03 に当日18時入力のイベント → 画面表示用 event_racks は作れるが model_predictions には固定されない
            events1 = {
                **base_events,
                (ec.PSTATION_STORE, '2026-12-03'): {'name': '整列ドリラー取材', 'updated_at': '2026-12-03T18:00:00+09:00'},
            }
            helper._write_dbs(data_dir, [], base_pscube, events1)
            ctx1, st1 = el.update_and_prepare(
                data_dir, events1, ['2026-12-03'], '2026-12-03', '2026-12-03T18:05:00+09:00',
                active_stores=(ec.PSTATION_STORE,), include_archive=False,
            )
            try:
                res1 = ctx1.stage3_by_store_target[(ec.PSTATION_STORE, '2026-12-03')]
                self.assertTrue(len(res1['event_racks']) > 0, '画面案内用の段階3候補は作れる')
                self.assertFalse(res1['shadow_eligible'])
                cnt = st1.db.execute(
                    'SELECT COUNT(*) FROM model_predictions WHERE target = ? AND store = ?',
                    ('2026-12-03', ec.PSTATION_STORE),
                ).fetchone()[0]
                self.assertEqual(cnt, 0, '当日入力イベントのみの非特定日は段階3比較記録を固定しない')
            finally:
                st1.close()

            # 2) 前日入力（UTC 14:59:59Z = JST 23:59:59）の 2026-12-04 → 段階3比較記録が固定され、上書きされない
            rows2 = [*base_pscube, *_make_day_rows(ec.PSTATION_STORE, '2026-12-03', jug_plus=5, hana_plus=4, at_plus=4)]
            events2 = {
                **events1,
                (ec.PSTATION_STORE, '2026-12-04'): {'name': '整列ドリラー取材', 'updated_at': '2026-12-03T14:59:59Z'},
            }
            helper._write_dbs(data_dir, [], rows2, events2)
            _ctx2, st2 = el.update_and_prepare(
                data_dir, events2, ['2026-12-04'], '2026-12-04', '2026-12-04T01:00:00+09:00',
                active_stores=(ec.PSTATION_STORE,), include_archive=False,
            )
            try:
                row2 = st2.db.execute(
                    'SELECT event_keys, saved_at FROM model_predictions WHERE target = ? AND store = ?',
                    ('2026-12-04', ec.PSTATION_STORE),
                ).fetchone()
                self.assertIsNotNone(row2)
                self.assertIn('ev:seiretsu', json.loads(row2[0]))
                first_saved_at = row2[1]
            finally:
                st2.close()
            # 再実行しても初回固定（saved_at）が保たれる
            _ctx2b, st2b = el.update_and_prepare(
                data_dir, events2, ['2026-12-04'], '2026-12-04', '2026-12-04T12:00:00+09:00',
                active_stores=(ec.PSTATION_STORE,), include_archive=False,
            )
            try:
                row2b = st2b.db.execute(
                    'SELECT saved_at FROM model_predictions WHERE target = ? AND store = ?',
                    ('2026-12-04', ec.PSTATION_STORE),
                ).fetchone()
                self.assertEqual(row2b[0], first_saved_at)
            finally:
                st2b.close()

            # 3) 暦特定日（2026-12-05：5のつく日＋土曜）に当日入力イベント → 暦キーだけで段階3比較記録を固定する
            rows3 = [*rows2, *_make_day_rows(ec.PSTATION_STORE, '2026-12-04', jug_plus=5, hana_plus=4, at_plus=4)]
            events3 = {
                **events2,
                (ec.PSTATION_STORE, '2026-12-05'): {'name': '整列ドリラー取材', 'updated_at': '2026-12-05T09:00:00+09:00'},
            }
            helper._write_dbs(data_dir, [], rows3, events3)
            _ctx3, st3 = el.update_and_prepare(
                data_dir, events3, ['2026-12-05'], '2026-12-05', '2026-12-05T10:00:00+09:00',
                active_stores=(ec.PSTATION_STORE,), include_archive=False,
            )
            try:
                row3 = st3.db.execute(
                    'SELECT event_keys FROM model_predictions WHERE target = ? AND store = ?',
                    ('2026-12-05', ec.PSTATION_STORE),
                ).fetchone()
                self.assertIsNotNone(row3, '暦ベースで成立する日は段階3比較記録を残す')
                saved_keys = json.loads(row3[0])
                self.assertIn('cal:day5', saved_keys)
                self.assertNotIn('ev:seiretsu', saved_keys, '当日入力イベント名は除外する')
            finally:
                st3.close()


class TestCapturingStoreOutcomeDeferral(unittest.TestCase):
    """2026-12-13 点検⑤：取り込み中店舗の成熟採点（段階2・3）を保留し、解除後に揃ってから1回だけ固定する。"""

    def test_capturing_store_defers_stage2_and_stage3_outcomes_until_unskipped(self):
        helper = TestEndToEndLearningAndGasProjection()
        target = '2026-12-03'
        ref_day = '2026-12-11'  # target + 8 暦日（成熟済み）

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            # 1) 事前に P-STATION と幸町の 12/03 分の段階2・段階3予測を登録
            state_dir = data_dir / el.STATE_DIR
            state_dir.mkdir(parents=True, exist_ok=True)
            st0 = el.EventLearningStore(state_dir / el.STATE_DB)
            try:
                st0.save_rule_prediction(
                    target, ec.PSTATION_STORE, 'ps:seiretsu_cluster', 'ev:seiretsu',
                    [1233, 1235, 1236], [1233, 1235, 1236, 1241], '2026-12-03T01:00:00+09:00',
                )
                st0.save_model_prediction(
                    target, ec.PSTATION_STORE, ['ev:seiretsu'],
                    {'version': el.STAGE3_MODEL_VERSION, 'trained_days': 20, 'trained_event_days': 6,
                     'event_top': [1233, 1235], 'baseline_top': [1236, 1241], 'event_feature_norm': 0.1},
                    '2026-12-03T01:00:00+09:00',
                )
                st0.save_rule_prediction(
                    target, 'saiwaichou', 'sw:juggler_day5_zoro', 'cal:day5',
                    [101, 102], [101, 102, 103, 104], '2026-12-03T01:00:00+09:00',
                )
                st0.save_model_prediction(
                    target, 'saiwaichou', ['cal:day5'],
                    {'version': el.STAGE3_MODEL_VERSION, 'trained_days': 20, 'trained_event_days': 6,
                     'event_top': [101, 102], 'baseline_top': [103, 104], 'event_feature_norm': 0.1},
                    '2026-12-03T01:00:00+09:00',
                )
            finally:
                st0.close()

            # 2) 保留中（P-STATION は1台だけ取り込み途中、active_stores は幸町のみ）
            sw_rows_1203 = [
                _meruhen_row('saiwaichou', target, 101, 'ﾏｲｼﾞｬｸﾞﾗｰV', games=4500, bb=18, rb=16, net=900),
                _meruhen_row('saiwaichou', target, 102, 'ﾏｲｼﾞｬｸﾞﾗｰV', games=4500, bb=18, rb=16, net=800),
                _meruhen_row('saiwaichou', target, 103, 'ﾏｲｼﾞｬｸﾞﾗｰV', games=4500, bb=10, rb=8, net=-700),
                _meruhen_row('saiwaichou', target, 104, 'ﾏｲｼﾞｬｸﾞﾗｰV', games=4500, bb=10, rb=8, net=-800),
            ]
            ps_partial_1 = [
                _pscube_row(target, 1233, 'Lテスト機', games=4200, bb=16, rb=12, net=900),
            ]
            helper._write_dbs(data_dir, sw_rows_1203, ps_partial_1, {})

            _ctx1, st1 = el.update_and_prepare(
                data_dir, {}, [ref_day], ref_day, '2026-12-11T01:00:00+09:00',
                active_stores=('saiwaichou',), include_archive=False,
            )
            try:
                # 幸町は通常どおり段階2・3とも採点される
                self.assertEqual(
                    st1.db.execute('SELECT COUNT(*) FROM rule_outcomes WHERE store = ?', ('saiwaichou',)).fetchone()[0],
                    1,
                )
                self.assertEqual(
                    st1.db.execute('SELECT COUNT(*) FROM model_outcomes WHERE store = ?', ('saiwaichou',)).fetchone()[0],
                    1,
                )
                # 取り込み中（active_stores 外）の P-STATION は段階2・3とも採点保留（0件）
                self.assertEqual(
                    st1.db.execute('SELECT COUNT(*) FROM rule_outcomes WHERE store = ?', (ec.PSTATION_STORE,)).fetchone()[0],
                    0,
                    '保留中は段階2を1台だけで固定しない',
                )
                self.assertEqual(
                    st1.db.execute('SELECT COUNT(*) FROM model_outcomes WHERE store = ?', (ec.PSTATION_STORE,)).fetchone()[0],
                    0,
                    '保留中は段階3を1台だけで固定しない',
                )
            finally:
                st1.close()

            # 3) 保留解除後：P-STATION の4台がそろった状態で実行すると初めて4台分で採点される
            ps_complete_4 = [
                _pscube_row(target, 1233, 'Lテスト機', games=4200, bb=16, rb=12, net=900),
                _pscube_row(target, 1235, 'Lテスト機', games=4200, bb=16, rb=12, net=800),
                _pscube_row(target, 1236, 'Lテスト機', games=4200, bb=16, rb=12, net=700),
                _pscube_row(target, 1241, 'Lテスト機', games=4200, bb=8, rb=6, net=-700),
            ]
            helper._write_dbs(data_dir, sw_rows_1203, ps_complete_4, {})
            _ctx2, st2 = el.update_and_prepare(
                data_dir, {}, [ref_day], ref_day, '2026-12-11T02:00:00+09:00',
                active_stores=('saiwaichou', ec.PSTATION_STORE), include_archive=False,
            )
            try:
                r_row = st2.db.execute(
                    'SELECT recorded_at, payload FROM rule_outcomes WHERE store = ? AND target = ?',
                    (ec.PSTATION_STORE, target),
                ).fetchone()
                m_row = st2.db.execute(
                    'SELECT recorded_at, payload FROM model_outcomes WHERE store = ? AND target = ?',
                    (ec.PSTATION_STORE, target),
                ).fetchone()
                self.assertIsNotNone(r_row)
                self.assertIsNotNone(m_row)
                r_doc = json.loads(r_row[1])
                m_doc = json.loads(m_row[1])
                self.assertEqual(r_doc['rule_judged'], 3)
                self.assertEqual(r_doc['base_judged'], 4)
                self.assertEqual(m_doc['event_judged'], 2)
                self.assertEqual(m_doc['baseline_judged'], 2)
                first_r_recorded_at = r_row[0]
                first_m_recorded_at = m_row[0]
            finally:
                st2.close()

            # 4) 再実行：初回固定が保たれ、2回目は追加・上書きされない
            ps_changed = [
                _pscube_row(target, 1233, 'Lテスト機', games=4200, bb=8, rb=6, net=-900),
                _pscube_row(target, 1235, 'Lテスト機', games=4200, bb=8, rb=6, net=-800),
                _pscube_row(target, 1236, 'Lテスト機', games=4200, bb=8, rb=6, net=-700),
                _pscube_row(target, 1241, 'Lテスト機', games=4200, bb=16, rb=12, net=700),
            ]
            helper._write_dbs(data_dir, sw_rows_1203, ps_changed, {})
            _ctx3, st3 = el.update_and_prepare(
                data_dir, {}, [ref_day], ref_day, '2026-12-11T03:00:00+09:00',
                active_stores=('saiwaichou', ec.PSTATION_STORE), include_archive=False,
            )
            try:
                r_row2 = st3.db.execute(
                    'SELECT recorded_at, payload FROM rule_outcomes WHERE store = ? AND target = ?',
                    (ec.PSTATION_STORE, target),
                ).fetchone()
                m_row2 = st3.db.execute(
                    'SELECT recorded_at, payload FROM model_outcomes WHERE store = ? AND target = ?',
                    (ec.PSTATION_STORE, target),
                ).fetchone()
                self.assertEqual(r_row2[0], first_r_recorded_at)
                self.assertEqual(m_row2[0], first_m_recorded_at)
                self.assertEqual(json.loads(r_row2[1])['rule_plus'], 3)
                self.assertEqual(json.loads(m_row2[1])['event_plus'], 2)
            finally:
                st3.close()


if __name__ == '__main__':
    unittest.main()
