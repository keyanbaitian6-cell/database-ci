"""SAOの当り履歴と、履歴だけから描く推定グラフ（sao_history.py、2026-12-26）。サイトには接続しない。"""
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import meruhen_sao  # noqa: E402
import sao  # noqa: E402
import sao_history  # noqa: E402
from tests.test_meruhen_sao import LIST, POINTS, page_text  # noqa: E402

DAY = '2026-12-25'
TOP = 'https://vegasmobile.pt.teramoba2.com/hl-117/'
RACK_URL = TOP + 'standgraph?dai_hall_id=2737&rack_no={}&target_date={}'
# 初当り2回（1回目は1,000回転で単発、2回目は500回転から確変2連）＋最後の187回転。
CELLS = [['1', '10:00', '1000', '280', '大当'], ['2', '13:10', '500', '1,430', '大当'], ['3', '13:14', '20', '1430', '確変'],
         ['4', '13:20', '30', '1430', '確変']]
TOTAL, LAST = 1737, 187
WINS = [[600, 1000, 280, 0], [790, 500, 1430, 0], [794, 20, 1430, 1], [800, 30, 1430, 1]]


def found(rows=CELLS, day='2026/12/25  (1日前)', paid='4,570'):
    return {'day': day, 'rows': rows, 'paid': paid}


def payload(store=sao.NAKAKECHO, rack=274, *, points=(), hits=None, hold=4310, day=DAY):
    url = RACK_URL.format(rack, day) if store == sao.NAKAKECHO else LIST.format(day).replace('standlist_pachi', 'standgraph') + f'&rack_no={rack}'
    text = page_text(rack, day, first=2, hits=4, last=LAST, total=TOTAL, hold=hold, history=((3, 500), (1, 1000)))
    return dict(store=store, rack=rack, target_date=day, kind_code=None if store == sao.NAKAKECHO else '4', source_url=url, points=list(points),
                baseline_y=200.5 if points else None, width=683, height=401, machine=None, page_text=text,
                **({'hits': hits} if hits is not None else {}))


class PageRowsTests(unittest.TestCase):
    def read(self, value, **change):
        return sao_history.rows_from_page(value, DAY, **{**dict(hits=4, total=TOTAL, last=LAST), **change})

    def test_reads_every_win(self):
        self.assertEqual(self.read(found()), WINS)
        self.assertEqual(sao_history.normal_starts(WINS, LAST), 1687)
        self.assertEqual(sao_history.rows_from_page(found([], paid=None), DAY, hits=0, total=90, last=90), [])

    def test_after_midnight_is_later_the_same_night(self):
        self.assertEqual(self.read(found([*CELLS[:3], ['4', '0:05', '30', '1430', '確変']]))[-1][0], 24 * 60 + 5)

    def test_anything_that_does_not_add_up_is_refused(self):
        for name, value, change in (
                ('表が無い', None, {}), ('別の日', found(day='2026/12/24 (2日前)'), {}), ('9回分だけ', found(CELLS[:3]), {}),
                ('大当りの回数', found(), dict(hits=5)), ('総回転数', found(), dict(total=TOTAL + 1)), ('累計出玉数', found(paid='4571'), {}),
                ('種別', found([*CELLS[:3], ['4', '13:20', '30', '1430', 'BB']]), {}), ('時刻が戻る', found([*CELLS[:3], ['4', '13:00', '30', '1430', '確変']]), {}),
                ('番号の抜け', found([*CELLS[:3], ['5', '13:20', '30', '1430', '確変']]), {})):
            with self.subTest(name), self.assertRaises(ValueError):
                self.read(value, **change)

    def test_saiwaicho_counts_only_part_of_the_bonus_spins(self):
        self.assertEqual(self.read(found(), total=TOTAL - 40, exact=False), WINS)
        for total in (TOTAL + 1, TOTAL - 51):
            with self.assertRaises(ValueError):
                self.read(found(), total=total, exact=False)


class EstimateTests(unittest.TestCase):
    ROW = dict(wins=WINS, last_start=LAST, max_hold=4290)

    def test_the_user_rule(self):
        """通常時は減り、出玉はそのまま足し、確変の当りまでの回転では減らさない。"""
        guess = sao_history.estimate(self.ROW)
        use = 250 / sao_history.SPINS_PER_250
        end = 4570 - (1687 - 3) * use   # 確変が終わったあとの3回転（電サポ2回＋残保留1個）も減らさない
        self.assertEqual(guess['net']['value'], int(round(end, -1)))
        self.assertLess(guess['net']['low'], guess['net']['value'])
        self.assertGreater(guess['net']['high'], guess['net']['value'])
        self.assertEqual(guess['hold'], 4290)   # 1,500回転で一番下がり、そこから 1,430×3 上がる

    def test_same_shape_as_the_site_graph(self):
        """0〜370の横軸・30分ごとの点・真ん中のゼロ線（今までのグラフと同じ作り）。"""
        graph = sao_history.estimate(self.ROW)['graph']
        xs = [x for x, _ in graph['points']]
        self.assertEqual((xs[0], xs[-1], graph['zero_y'], graph['points'][0][1]), (0.0, 370.0, 200.5, 200.5))
        self.assertEqual(xs, sorted(xs))
        self.assertEqual({round(b - a, 1) for a, b in zip(xs[1:-1], xs[2:-1])}, {11.2, 11.3})
        self.assertTrue(all(200.5 - 180 <= y <= 200.5 + 180 for _, y in graph['points']))
        self.assertGreater(max(y for _, y in graph['points']), 200.5 + 90, '縦軸は振れが収まる一番小さい段')

    def test_no_line_when_the_maximum_hold_disagrees(self):
        self.assertIsNone(sao_history.estimate({**self.ROW, 'max_hold': 9000}))
        self.assertIsNone(sao_history.estimate({**self.ROW, 'max_hold': 1000}))

    # 谷（1,000回転のあと）から山（最後の当り）まで。間の通常の回転は 603・53・20 で、確変のあとの3回転ずつを除くと 670。
    LONG = [[600, 1000, 1400, 0], *([605 + i, 3, 1400, 1] for i in range(8)), [700, 603, 1400, 0], *([705 + i, 2, 1400, 1] for i in range(8)),
            [800, 53, 280, 0], [900, 20, 1400, 0]]
    PAID = 1400 * 19 + 280

    def test_the_line_is_fitted_to_the_maximum_hold(self):
        """谷から山までに打った玉数は最大持ち玉から分かる。線はそこに合い、その回り方で残りの減り方も少し直す。"""
        inside, paid, last, use = 670, self.PAID, 1000, 250 / sao_history.SPINS_PER_250
        ends = {}
        for name, per in (('よく回る', use * .9), ('ふつう', use), ('回らない', use * 1.1)):
            hold = round(paid - inside * per)
            guess = sao_history.estimate(dict(wins=self.LONG, last_start=last, max_hold=hold))
            self.assertEqual(guess['hold'], round(hold, -1), name)
            ends[name] = guess['net']['value']
            # 谷より前（1,000回転）と山のあと（1,000回転）は、いつもの率からその台の率へ少しだけ寄せる。
            outside = (paid - inside * per - guess['net']['value']) / 2000
            self.assertTrue(min(per, use) - .01 <= outside <= max(per, use) + .01, (name, outside))
            self.assertLess(abs(outside - use), abs(per - use) * .5 + .01, name)
        self.assertTrue(ends['よく回る'] > ends['ふつう'] > ends['回らない'])

    def test_a_small_difference_without_normal_spins_goes_to_the_payouts(self):
        guess = sao_history.estimate({**self.ROW, 'max_hold': 4200})
        self.assertEqual(guess['hold'], 4200)
        self.assertAlmostEqual(guess['net']['value'], sao_history.estimate(self.ROW)['net']['value'] - 90, delta=10)

    def test_still_drawn_after_the_site_stops_showing_the_maximum_hold(self):
        """広告宣伝ガイドライン第4版で最大持ち玉が消えても（2027-02 の見込み）、推定は続ける。合わせられないぶん幅は広い。"""
        known = dict(wins=self.LONG, last_start=1000, max_hold=round(self.PAID - 670 * 250 / 18.7))
        fitted, alone = sao_history.estimate(known), sao_history.estimate({**known, 'max_hold': None})
        self.assertAlmostEqual(fitted['net']['value'], alone['net']['value'], delta=10)
        width = lambda guess: guess['net']['high'] - guess['net']['low']
        self.assertGreater(width(alone), width(fitted) * 1.1)

    def test_nothing_to_draw(self):
        for change in (dict(wins=None), dict(last_start=None), dict(wins=[], last_start=0)):
            self.assertIsNone(sao_history.estimate({**self.ROW, **change}))
        only_loss = sao_history.estimate(dict(wins=[], last_start=187, max_hold=0))
        self.assertEqual(only_loss['net']['value'], -2500)


class SaveTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.stamp = '2026-12-26T07:30:00+09:00'
        patch = mock.patch('sao.now_stamp', side_effect=lambda: self.stamp)
        patch.start()
        self.addCleanup(patch.stop)
        real = sao.past_days
        patch = mock.patch('sao.past_days', side_effect=lambda store, now=None: real(store, datetime(2026, 12, 26, 7, 30, tzinfo=sao.JST)))
        patch.start()
        self.addCleanup(patch.stop)

    def stored(self, store=sao.NAKAKECHO):
        db = sao.SaoStore(self.data / sao.DB_NAME)
        try:
            return next(iter(db.rows(store)), None)
        finally:
            db.close()

    def exported(self):
        return json.loads((self.data / sao.EXPORT_NAME).read_text(encoding='utf-8'))['records'][0]

    def test_a_rack_without_a_graph_is_finished_and_exported_as_an_estimate(self):
        text, _ = meruhen_sao.save_rack(payload(hits=found()), self.data)
        self.assertIn('推定差玉 約', text)
        row = self.stored()
        self.assertEqual((row['wins'], row['normal_starts'], row['normal_hits']), (WINS, 1687, 2))
        self.assertTrue(sao.is_complete(row))
        self.assertFalse({'graph', 'net'} & set(row))
        record = self.exported()
        self.assertFalse({'graph', 'net', 'wins'} & set(record), '推定を、本物のグラフ・差玉の名前では渡さない')
        self.assertEqual(record['estimate'], sao_history.estimate(row))

    def test_a_page_without_the_maximum_hold_is_saved_and_estimated(self):
        for name, gone in (('項目ごと無い', '最大持玉\n888888\n4310\n'), ('値だけ無い', '4310\n')):
            with self.subTest(name):
                page = payload(hits=found())
                self.assertIn(gone, page['page_text'])
                page['page_text'] = page['page_text'].replace(gone, '')
                text, _ = meruhen_sao.save_rack(page, self.data)
                self.assertIn('推定差玉 約', text)
                row = self.stored()
                self.assertIsNone(row['max_hold'])
                self.assertTrue(sao.is_complete(row))
                self.assertIn('graph', self.exported()['estimate'])

    def test_the_real_graph_always_wins(self):
        meruhen_sao.save_rack(payload(hits=found()), self.data)
        meruhen_sao.save_rack(payload(points=POINTS), self.data)
        row = self.stored()
        self.assertTrue(row['graph'])
        self.assertEqual(row['wins'], WINS, '読めていた履歴は残す')
        self.assertNotIn('estimate', self.exported())
        meruhen_sao.save_rack(payload(hits=found()), self.data)
        self.assertTrue(self.stored()['graph'], '履歴だけの取り直しで、本物のグラフを消さない')

    def test_a_final_history_replaces_a_graph_taken_during_the_day(self):
        self.stamp = '2026-12-25T20:00:00+09:00'
        meruhen_sao.save_rack(payload(points=POINTS), self.data)
        self.stamp = '2026-12-26T07:30:00+09:00'
        meruhen_sao.save_rack(payload(hits=found()), self.data)
        row = self.stored()
        self.assertTrue(sao.is_complete(row))
        self.assertIsNone(row.get('graph'))

    def test_without_the_whole_history_nothing_is_saved(self):
        for hits in (None, found(CELLS[:3]), found(day='2026/12/24')):
            with self.assertRaises(ValueError):
                meruhen_sao.save_rack(payload(hits=hits), self.data)
        self.assertIsNone(self.stored())

    def test_saiwaicho_is_estimated_when_the_site_shows_no_graph(self):
        """幸町も、グラフが無ければ当り履歴から推定する。総回転数は確変中の回転の一部を数えない（2026-12-26 利用者の決定）。"""
        page = payload(sao.SAIWAICHOU, 306, hits=found())
        page['page_text'] = page['page_text'].replace(f'\n{TOTAL}\n', f'\n{TOTAL - 40}\n')
        text, _ = meruhen_sao.save_rack(page, self.data)
        self.assertIn('推定差玉 約', text)
        row = self.stored(sao.SAIWAICHOU)
        self.assertEqual((row['wins'], row['total_starts'], row.get('graph')), (WINS, TOTAL - 40, None))
        self.assertTrue(sao.is_complete(row))
        self.assertEqual(self.exported()['estimate'], sao_history.estimate(row))
        with self.assertRaisesRegex(ValueError, 'グラフの線を読めません'):   # 当り履歴を使わない店は今までどおり
            meruhen_sao.save_rack({**payload(sao.SAIWAICHOU, 306, hits=found()), 'store': 'nagamachiminami'}, self.data)

    def test_one_rack_without_a_graph_is_taken_again_later(self):
        """同じ日のほかの台にグラフがあれば、一時的に出なかっただけかもしれない。60分空けて、翌日の終わりまで取り直す。"""
        store, day = sao.SAIWAICHOU, [DAY]
        meruhen_sao.save_rack(payload(store, 306, hits=found()), self.data)
        self.assertEqual(sao.missing_days(self.data, store, day), [], 'どの台にもグラフが無い日は、推定で終わり')
        text, url = meruhen_sao.save_rack(payload(store, 307, points=POINTS, hits=found()), self.data)
        self.assertNotIn('rack_no=306', url or '', 'すぐには開き直さない')
        self.assertEqual(sao.missing_days(self.data, store, day), [])
        self.stamp = '2026-12-26T08:31:00+09:00'
        self.assertEqual(sao.missing_days(self.data, store, day), day)
        text, url = meruhen_sao.next_step(self.data, store, DAY, payload(store, 307)['source_url'])
        self.assertIn('rack_no=306', url)
        meruhen_sao.save_rack(payload(store, 306, hits=found()), self.data)
        self.assertEqual(sao.missing_days(self.data, store, day), [], 'まだ出なければ、また60分空ける')
        self.stamp = '2026-12-27T00:10:00+09:00'
        self.assertEqual(sao.missing_days(self.data, store, day), [], '翌日を過ぎたら推定で確定')
        self.stamp = '2026-12-26T09:40:00+09:00'
        meruhen_sao.save_rack(payload(store, 306, points=POINTS, hits=found()), self.data)
        self.stamp = '2026-12-26T12:00:00+09:00'
        self.assertEqual(sao.missing_days(self.data, store, day), [])
        self.assertNotIn('estimate', self.exported())

    def test_saiwaicho_keeps_the_history_with_the_graph(self):
        meruhen_sao.save_rack(payload(sao.SAIWAICHOU, 306, points=POINTS, hits=found()), self.data)
        row = self.stored(sao.SAIWAICHOU)
        self.assertEqual((row['wins'], row['normal_starts'], bool(row['graph'])), (WINS, 1687, True))
        self.assertNotIn('estimate', self.exported())

    def test_a_broken_history_does_not_stop_a_graph(self):
        meruhen_sao.save_rack(payload(sao.SAIWAICHOU, 306, points=POINTS, hits=found(CELLS[:3])), self.data)
        row = self.stored(sao.SAIWAICHOU)
        self.assertTrue(row['graph'])
        self.assertNotIn('wins', row)


if __name__ == '__main__':
    unittest.main()
