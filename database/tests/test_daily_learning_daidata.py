"""盲検モデルへ渡す台データオンラインのグラフの縮尺（daily_learning_daidata）。サイト・本番DBには触れない。"""
import copy
from pathlib import Path
import tempfile
import unittest

import anaslo_net
import daily_learning as d
import daily_learning_blind as blind
import daily_learning_daidata as scale
import daily_learning_runtime as runtime
import site777_net

PS = 'pscube:c740601:20'


def row(heights, *, value=None, sure=True, games=3000, my=2000, bb=10, rb=10, site='daidata', machine='試験機'):
    return dict(store=PS, rate='20', day='2026-12-21', rack=1001, machine=machine, games=games, bb=bb, rb=rb, at_art=0,
                my=my, net_medals=None, source_site=site,
                graph={'kind': 'daily', 'zero_y': 190.0, 'points': [[i * 30.0, 190.0 - y] for i, y in enumerate(heights)]},
                **({'net_estimate': {'value': value, 'sure': sure, 'method': 'daidata-graph-v1'}} if value is not None else {}))


def end_peak(r):
    return blind._extract_graph_end_peak(runtime._blind_row(r))[1:]


class DaidataScaleTest(unittest.TestCase):
    def test_same_medals_have_the_same_height_whatever_the_scale(self):
        self.assertAlmostEqual(scale.COMMON, site777_net.SCALE)
        # 同じ +1,000枚。1px=11.1枚の台（90px）と 1px=22.2枚の台（45px）
        for heights, value in (([0, 90], 1000), ([0, 45], 1000)):
            end, peak = end_peak(row(heights, value=value))
            self.assertAlmostEqual(end, 1000 / site777_net.SCALE, places=6)
            self.assertAlmostEqual(peak, end)
        end, peak = end_peak(row([0, 90, -45], value=-500))
        self.assertAlmostEqual(end * -2, peak)

    def test_sign_and_undecided_outcomes_do_not_change(self):
        for end in (-150, -40, -4, -1.5, -1, -.4, 0, .4, 1, 1.5, 4, 40, 150):
            for value in (None, round(end * 11.111), round(end * 55.556)):
                for games, my in ((600, 0), (3000, 900), (8000, 9000)):
                    r = row([0, 20, end], value=value, games=games, my=my)
                    self.assertEqual(blind.outcome(runtime._blind_row(r)), blind.outcome(r), (end, value, games, my))
                    self.assertEqual(blind.outcome(r), d.outcome(r), (end, value))

    def test_other_sources_and_the_saved_row_are_untouched(self):
        for site in ('site777', 'anaslo', None):
            r = row([0, 90], value=1000, site=site)
            self.assertIs(scale.learning_row(r), r)
        r = row([0, 90], value=1000)
        before = copy.deepcopy(r)
        runtime._blind_row(r)
        self.assertEqual(r, before)
        for broken in ({'graph': None}, {'graph': {'zero_y': 190.0, 'points': []}},
                       {'graph': {'zero_y': None, 'points': [[0, 1]]}}, {'graph': {'zero_y': 1.0, 'points': [[0, None]]}}):
            self.assertEqual(scale.learning_row({**r, **broken}), {**r, **broken})

    def test_machine_without_an_estimate_stays_within_what_the_games_allow(self):
        # 1Gで減る枚数には限りがある（500G台で -88px なら 1px=11.1枚の段だけ）
        for games, end in ((510, -88), (600, -70), (1100, -80)):
            got, _ = end_peak(row([0, end * .5, end], games=games, my=0, bb=0, rb=0))
            self.assertLess(got, 0)
            self.assertLessEqual(-got * scale.COMMON, scale.MAX_LOSS * games)
        # グラフの高さだけで段の下限が決まる台（-138px は1px=27.8枚以上）は、G数と合わなくても、その下限の段にする
        got, _ = end_peak(row([0, -70, -138], games=1041, my=0, bb=0, rb=0))
        self.assertAlmostEqual(got * scale.COMMON, -138 * anaslo_net.ratio(4), places=6)
        # 最大持ち玉を超える振れにもならない
        got, peak = end_peak(row([0, 100, 90], games=3000, my=1700, bb=0, rb=0))
        self.assertLessEqual((peak - 1) * scale.COMMON, 1700 * 1.05)

    def test_method_changes_only_for_pstation(self):
        self.assertIn(f'+{scale.SCALE_FIX}+{scale.NAME_FIX}|', runtime.method_signature(PS))
        for store in ('saiwaichou', 'nagamachiminami', 'vegasnakakecho'):
            self.assertNotIn(scale.SCALE_FIX, runtime.method_signature(store))
            self.assertNotIn(scale.NAME_FIX, runtime.method_signature(store))

    def test_monitoring_keeps_the_days_before_the_first_daidata_row(self):
        new = runtime.method_signature(PS)
        old = new.replace(f'+{scale.SCALE_FIX}+{scale.NAME_FIX}', '')
        # 12/23の予測だけは、縮尺だけそろえた途中の版で保存した。前後どちらの日とも混ぜない。
        between = new.replace('+' + scale.NAME_FIX, '')
        self.assertEqual(runtime.counted_method(PS, '2026-12-23', between), between)
        self.assertNotEqual(old, new)
        self.assertEqual(runtime.counted_method(PS, '2026-12-21', old), new)
        self.assertEqual(runtime.counted_method(PS, '2026-12-22', old), old, '縮尺をそろえずに作りえた日は混ぜない')
        self.assertEqual(runtime.counted_method(PS, '2026-12-21', None), None)
        self.assertEqual(runtime.counted_method('saiwaichou', '2026-12-21', old), old)
        older = old.replace(blind.VERSION, 'pstation-blend-20261121')
        self.assertEqual(runtime.counted_method(PS, '2026-11-25', older), older)
        with tempfile.TemporaryDirectory() as temp:
            j = d.Journal(Path(temp) / 'journal.sqlite3')
            try:
                with j.db:
                    j.state('start', '2026-11-12')
                    for i in range(28):
                        day = d.shift('2026-11-29', i)
                        g = dict(key=d.encoded([PS, '20', 'A']), day=day, trained=True,
                                 method=old if day <= '2026-12-22' else new, current=.45, learned=.35,
                                 n_current=10, n_learned=10, k_current=10, k_learned=10, plus_current=5, plus_learned=4,
                                 missing_current=.0, missing_learned=.0)
                        j.append('outcomes', f'{day}|{PS}', dict(target=day, store=PS, groups=[g]))
                runtime.decisions(j, '2027-01-03')
                decision = j.get('decisions', f'rollback:{PS}:2026-11-29:1')
                self.assertEqual((decision['days'], decision['rollback']), (27, True))
            finally:
                j.close()


class OneNameTest(unittest.TestCase):
    """台データオンラインで書き方が変わった機種の、候補の枠（2026-12-23、12/23の予測から5機種の枠が消えた）。"""
    OLD, NEW = 'SマイジャグラーVI', 'ﾏｲｼﾞｬｸﾞﾗｰVI'          # サイトセブン・台データオンライン

    def inputs(self, names=(OLD, NEW), sites=('site777', 'daidata')):
        records = []
        for i in range(8):                                  # 12/14〜12/21。最後の1日だけ台データオンライン
            last = i == 7
            for rack in range(1201, 1209):
                records.append(dict(store='c740601', rate='20', day=d.shift('2026-12-14', i), rack=rack,
                                    machine=names[last], source_site=sites[last], games=5000, at_art=0, my=1000,
                                    bb=15 + (rack + i) % 7, rb=12 + (rack * 3 + i) % 6, net_medals=None))
        machines = [dict(store='c740601', rate='20', machine=n, machine_type=None, expected_count=None)
                    for n in dict.fromkeys(names)]
        return [{**r, 'store': PS} for r in records], {'records': records, 'machines': machines}

    def groups(self, *inputs):
        return runtime.baseline_groups(*inputs, '2026-12-21')

    def test_renamed_machine_keeps_its_candidates(self):
        rows, pscube = self.inputs()
        before = copy.deepcopy((rows, pscube))
        got, = self.groups(rows, pscube)
        self.assertEqual((rows, pscube), before, '原本の行は変えない')
        self.assertEqual(got['name'], self.NEW, '保存した名前のまま残す')
        self.assertEqual(len(got['pool']), 8)
        self.assertTrue(all(r in rows and r['machine'] == self.NEW for r in got['pool']))
        same, = self.groups(*self.inputs((self.OLD, self.OLD)))
        self.assertEqual([i[-1] for i in got['current']], [i[-1] for i in same['current']], '名前が同じときと同じ候補')
        self.assertTrue(all(i[2] == self.NEW for i in got['current']))

    def test_only_daidata_rows_are_renamed(self):
        rows, pscube = self.inputs(sites=('site777', None))
        self.assertIs(runtime.one_name(pscube)['records'][-1], pscube['records'][-1])
        self.assertEqual(self.groups(rows, pscube), [], 'ほかの取り込み元の計算は前と同じ')

    def test_unknown_target_name_is_left_alone(self):
        rows, pscube = self.inputs()
        pscube['machines'] = pscube['machines'][1:]
        self.assertEqual(runtime.one_name(pscube)['records'], pscube['records'])
        self.assertEqual(self.groups(rows, pscube), [])


if __name__ == '__main__':
    unittest.main()
