"""Meruhen PC：サイトにグラフの欄が無い日は、自動で「表だけ取り込む」に切り替えて進む（2026-12-26 利用者の決定）。

12/26 の未明、ベガス名掛丁の台ページからグラフの欄が消え、3つの窓がどれも最初の台で「グラフを検出できません」と
待ち続けた。ページの見分け（JS）は `tool/test_meruhen_graph_missing_browser.mjs`。"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import browser_import
from auto_capture import AutoCapture
from browser_import import GRAPHLESS_ENV, GRAPHLESS_LIMIT_WITH_GRAPHS, _Bridge, graphless_from_env, recent_days
from core import Store

SHOP = 'nagamachiminami'
HOST = 'https://meruhenworld.pt.teramoba2.com/' + SHOP
DAY = recent_days()[1]


def rack_url(rack):
    return f'{HOST}/standgraph?dai_hall_id=2435&rack_no={rack}&target_date={DAY}'


class GraphlessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parents[1])
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.now = 0.0
        self.bridge = _Bridge(self.folder / 'test.db', self.folder, 'x')
        self.bridge._auto = AutoCapture(lambda: self.now)
        self.bridge._window = mock.Mock()
        self.bridge._window.evaluate_js.side_effect = (
            lambda script: self.probe if '__databaseAutoProbe' in script else True)
        self.save('甲機', range(1, 21))
        self.machines = [dict(name=name, count=None, rack_scope=list(range(1, 21)) if name == '甲機' else None,
                              url=f'{HOST}/standlist_slot?kind_code=21&machine_name={name}') for name in ('甲機', '乙機')]
        self.bridge._loaded()
        self.bridge.set_auto_capture(True, 0.1, DAY, 'top')

    def save(self, machine, racks, **extra):
        db = Store(self.folder / 'test.db')
        try:
            db.save([dict(store=SHOP, kind_code=21, day=DAY, machine=machine, rack=rack, games=3500, bb=20, rb=10,
                          max_hold=2000, detail_url=rack_url(rack), captured_at='2099-01-01T00:00:00+09:00', **extra)
                     for rack in racks])
        finally:
            db.close()

    def missing(self, page_rack, **extra):
        """グラフの欄が無い台のページで1回分の自動取り込みを進め、移動先を返す。"""
        self.bridge._window.get_current_url.return_value = rack_url(page_rack)
        self.probe = {**dict(kind='graph_missing', url=rack_url(page_rack), store=SHOP, day=DAY, machine='甲機', rack=page_rack,
                             rack_scope=list(range(1, 21)), displayed_day=DAY), **extra}
        self.bridge._window.evaluate_js.reset_mock()
        self.now += 1
        self.bridge._auto_tick()
        moves = [c.args[0] for c in self.bridge._window.evaluate_js.call_args_list
                 if '__databaseAutoAdvance(' in c.args[0]]
        return moves[0] if moves else None

    def tables_only(self):
        return self.bridge.get_auto_capture()['tables_only']

    def test_two_racks_in_a_row_switch_the_window_to_tables_only(self):
        self.assertIn('rack_no=2&', self.missing(1), '1台だけなら切り替えず、次の台で確かめる')
        self.assertFalse(self.tables_only())
        self.assertIn('database_next_machine=1', self.missing(2), '2台続いたら機種一覧へ')
        state = self.bridge.get_auto_capture()
        self.assertEqual((state['tables_only'], state['enabled']), (True, True), '自動取り込みはONのまま')
        self.assertIn('表だけの取り込みに切り替えました', state['message'])
        self.assertIn('meruhen.graphless', (self.folder / 'errors.log').read_text(encoding='utf-8'))
        self.assertEqual(json.loads((self.folder / 'meruhen-graph-gone.json').read_text(encoding='utf-8')), {SHOP: DAY})
        ask = lambda: json.loads(self.bridge.next_unimported_machine(json.dumps(
            dict(store=SHOP, day=DAY, machines=self.machines, auto=True))))
        self.assertEqual((ask()['reason'], ask()['machine']), ('table', '乙機'), 'グラフの残る甲機へは戻らない')
        self.save('乙機', [31])
        done = ask()
        self.assertEqual(done['reason'], 'all_done')
        self.assertIn('サイトにグラフが無いため、表だけ', done['message'])
        self.assertIsNone(done['capture_floor'], 'グラフまで済んだ印は残さない')

    def test_the_same_rack_twice_is_not_two_racks(self):
        self.missing(1)
        self.missing(1)
        self.assertFalse(self.tables_only())

    def test_a_graph_in_between_starts_the_count_again(self):
        self.missing(1)
        with mock.patch.object(self.bridge, '_spawn_unlocked'):
            self.assertTrue(self.bridge._spawn('graph', '{}'))
        self.missing(3)
        self.assertFalse(self.tables_only())

    def test_a_shop_with_graphs_that_day_only_skips_the_rack(self):
        with mock.patch.object(browser_import, 'has_graph', side_effect=lambda row: int(row['rack']) == 20):
            for rack in range(1, GRAPHLESS_LIMIT_WITH_GRAPHS):
                self.assertIn(f'rack_no={rack + 1}&', self.missing(rack))
            self.assertFalse(self.tables_only())
            self.missing(GRAPHLESS_LIMIT_WITH_GRAPHS)
            self.assertTrue(self.tables_only())
            self.assertFalse((self.folder / 'meruhen-graph-gone.json').exists(), '店からグラフが消えたとは覚えない')

    def test_skipped_racks_do_not_bring_the_window_back(self):
        """グラフの無い台だけが残った機種は、残したまま次の機種へ進む（同じ台へ戻り続けない）。"""
        self.bridge._graphless = {(SHOP, DAY, rack) for rack in range(1, 21)}
        answer = json.loads(self.bridge.next_unimported_machine(json.dumps(
            dict(store=SHOP, day=DAY, machines=self.machines))))
        self.assertEqual(answer['machine'], '乙機')
        self.assertIn('サイトにグラフが無い', answer['message'])
        with mock.patch.dict(os.environ, {GRAPHLESS_ENV: json.dumps(sorted(self.bridge._graphless))}):
            self.assertEqual(graphless_from_env(SHOP, DAY), set(range(1, 21)))
            self.assertEqual(graphless_from_env('saiwaichou', DAY), set())

    def test_other_pages_keep_waiting(self):
        for name, extra in (('表に無い台', dict(rack=999)), ('別の日の表示', dict(displayed_day='2026-01-01')),
                            ('店が分からない', dict(store=None))):
            with self.subTest(name):
                self.assertIsNone(self.missing(1, **extra))
        self.bridge._follow = mock.Mock(stopped=False)
        self.assertIsNone(self.missing(1), 'SAOの台は表だけにしない')
        self.assertEqual((self.tables_only(), self.bridge._graphless), (False, set()))

    def test_unticking_or_restarting_tries_graphs_again(self):
        self.missing(1)
        self.missing(2)
        self.bridge.set_auto_capture(False, 0.1)
        self.assertFalse(self.bridge.set_tables_only(False)['tables_only'])
        self.assertEqual((self.bridge._graphless, self.bridge._graphless_run), (set(), set()))
        self.assertFalse(_Bridge(self.folder / 'test.db', self.folder, 'x').get_auto_capture()['tables_only'])


if __name__ == '__main__':
    unittest.main()
