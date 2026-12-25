"""差枚の分からない日の勝率（2026-10-17 利用者「差枚を出せないところについては勝率を書いてほしい
何台中何台プラスってところから割り出して」）。共有ページ tool/test_share_viewer.mjs・Flutter
test/win_rate_test.dart と同じ例で同じ答えになること。"""
from pathlib import Path
import tempfile
import unittest

from core import Store, rack_won, show_win_rate, win_rate_text
from event_calendar import MeruhenEvents, meruhen_day_nets, net_color, net_text, ZERO_COLOR


def measurement(heights):
    curve = [[i * 10 + 0.5, 200.5 - h] for i, h in enumerate(heights)]
    ys = [p[1] for p in curve]
    return {'baseline_y': 200.5, 'peak_y': min(ys), 'trough_y': max(ys), 'end_y': curve[-1][1], 'curve': curve}


def rack(n, **extra):
    return {'store': 'saiwaichou', 'kind_code': 21, 'day': '2026-09-10', 'machine': 'M', 'rack': n,
            'games': 3000, 'bb': 5, 'rb': 2, **extra}


RACKS = [
    rack(1, graph_measurement=measurement([0, 80, 50])),   # 終点+50px → プラス
    rack(2, graph_measurement=measurement([0, 20, -30])),  # マイナス
    rack(3, graph_measurement=measurement([0, 40, 0.5])),  # 1px以内 → プラスにしない
    rack(4, games=2000, bb=0, rb=0),                       # 大当たり0回 → マイナス
    rack(5, games=0, bb=0, rb=0),                          # 未稼働 → 数えない
    rack(6),                                               # グラフ無し → 数えない
]


class WinRateTests(unittest.TestCase):
    def test_same_examples_as_android_and_share_page(self):
        self.assertEqual([rack_won(r) for r in RACKS], [True, False, False, False, None, None])
        self.assertEqual(win_rate_text(1, 4), '勝率25%')
        self.assertEqual(win_rate_text(255, 532), '勝率48%')
        self.assertEqual(win_rate_text(1, 8), '勝率13%')  # 0.5は切り上げ
        self.assertTrue(show_win_rate(1, 4))
        self.assertFalse(show_win_rate(2, 4))
        self.assertFalse(show_win_rate(0, 0))
        # 推定差枚を出さない店・日（長町南10/7）はグラフも信用しないので数えない。
        self.assertIsNone(rack_won(dict(RACKS[0], store='nagamachiminami', day='2026-10-07')))
        # 差枚があればその符号（ジャグラーオンラインの差枚）。
        self.assertFalse(rack_won(dict(RACKS[0], jo_net=-1)))

    def test_calendar_cell_shows_win_rate_only_when_most_nets_are_unknown(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Store(Path(folder) / 'database.sqlite3')
            try:
                db.save(RACKS + [dict(r, day='2026-09-11', jo_net=net) for r, net in
                                 zip(RACKS[:4], (500, -200, None, None))])
                nets = meruhen_day_nets(db, 'saiwaichou', '2026-09-10', '2026-09-11')
            finally:
                db.close()
        first = nets['2026-09-10']
        self.assertEqual((first['captured'], first['judged'], first['won']), (0, 4, 1))
        self.assertEqual(net_text(first), '勝率25%')
        self.assertEqual(net_color(first), ZERO_COLOR)
        # 4台中2台の差枚が分かる日は、今までどおり総差枚。
        second = nets['2026-09-11']
        self.assertEqual((second['captured'], second['judged']), (2, 4))
        self.assertEqual(net_text(second), '+300')

    def test_day_without_any_net_or_graph_is_not_a_zero_percent_day(self):
        # 2026-12-24：差枚もグラフも1台も無い日に分かるのは「大当たり0回＝マイナス」の台だけ。そのまま数えると必ず「勝率0%」。
        plain = [rack(1), rack(2), rack(3), rack(4, games=2000, bb=0, rb=0), rack(5, games=0, bb=0, rb=0)]
        with_graph = [dict(r, day='2026-09-11') for r in plain]
        with_graph[0]['graph_measurement'] = measurement([0, 80, 50])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'database.sqlite3'
            db = Store(path)
            try:
                db.save(plain + with_graph)
                nets = meruhen_day_nets(db, 'saiwaichou', '2026-09-10', '2026-09-11')
            finally:
                db.close()
            window = {day: [r['won'] for r in MeruhenEvents(path).day_records('saiwaichou', day)] for day in nets}
        self.assertEqual([rack_won(r) for r in plain], [None, None, None, False, None])  # 1台ごとの判定は今までどおり
        first = nets['2026-09-10']
        self.assertEqual((first['total'], first['captured'], first['judged'], first['won']), (None, 0, 0, 0))
        self.assertEqual(net_text(first), '')
        self.assertEqual(window['2026-09-10'], [None] * 5)
        # グラフのある台が1台でもある日は、今までどおり大当たり0回の台も数える。
        second = nets['2026-09-11']
        self.assertEqual((second['judged'], second['won'], net_text(second)), (2, 1, '勝率50%'))
        self.assertEqual(window['2026-09-11'], [True, None, None, False, None])

    def test_html_day_summary_uses_the_same_rule(self):
        import core
        plain = [rack(1), rack(4, games=2000, bb=0, rb=0)]
        self.assertEqual(core.day_results(plain), [])
        self.assertEqual(core.day_results(plain + [rack(2, graph_measurement=measurement([0, 20, -30]))]), [False, False])


if __name__ == '__main__':
    unittest.main()
