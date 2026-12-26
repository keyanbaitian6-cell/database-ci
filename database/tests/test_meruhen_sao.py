"""幸町（メルヘンのサイト）のSAOの取り込み（meruhen_sao.py、2026-12-23）。サイトには接続しない。"""
import itertools
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import browser_import  # noqa: E402
import meruhen_sao  # noqa: E402
import pachinko  # noqa: E402
import sao  # noqa: E402

SITE = 'https://meruhenworld.pt.teramoba2.com/saiwaichou/'
MACHINE = 'eSAO ファントム・バレットMJ6'
LIST = SITE + 'standlist_pachi?kind_code=4&machine_name=eSAO+MJ6&target_date={}'
RACK = SITE + 'standgraph?rack_no={}&target_date={}&kind_code=4'


def list_payload(day='2026-12-21', racks=(('51', '9', '1/300.0', '2700'), ('52', '0', '-', '0'), ('53', '3', '1/200.0', '600'))):
    return dict(store='saiwaichou', machine=MACHINE, target_date=day, kind_code='4', source_url=LIST.format(day),
                matrix=[pachinko.PACHI_HEADERS] + [list(r) for r in racks], links=[RACK.format(r[0], day) for r in racks])


def page_text(rack, day, *, first=2, hits=9, last=100, total=2700, hold=11330, history=((6, 300), (3, 500)), machine=MACHINE):
    """2026-11-12 に取り込んだ台ページの文字と同じ並び。"""
    d = day.replace('-', '/')
    cells = '\n'.join(f'{c}\n{g}' for c, g in history)
    return (f'スーパーメルヘンワールド幸町店\n{machine}\n{rack - 1}番台\n{rack}番台\n{rack + 1}番台\n大当り\n88888\n{hits}\n大当り確率\n8/8888.8\n1/ 300.0\n'
            f'スタート\n888888\n{last}\n総回転数\n888888\n{total}\n初当り\n888888\n{first}\n最大連チャン数\n888888\n6\n1セット最大出玉\n888888\n'
            f'最大持玉\n888888\n{hold}\n差玉\n888888\n前日最終スタート\n888888\n479\n当り履歴\n{d} (当日)\n'
            + '\n'.join(str(n) for n in range(10, 0, -1)) + f'\n{cells}\n2026/12/01 (1日前)\n1\n999\nグラフ表示')


# 縦軸の上端が 10,000玉のグラフ（1px＝55.6玉）：54px減り、204px 上がって（11,333玉）、96px 減って終わる。
POINTS = [[0.5, 200.5], [80.0, 254.5], [200.0, 50.5], [500.0, 110.5], [682.5, 146.5]]


def rack_payload(rack=51, day='2026-12-21', points=POINTS, **text):
    return dict(store='saiwaichou', rack=rack, target_date=day, kind_code='4', source_url=RACK.format(rack, day), points=points,
                baseline_y=200.5, width=683, height=401, games=2700, max_hold=11330, machine=None,
                page_text=page_text(rack, day, **text))


class MeruhenSaoTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.data = Path(self.folder.name)
        for target in ('meruhen_sao.sao.now_stamp', 'sao.now_stamp'):
            patch = mock.patch(target, return_value='2026-12-23T07:30:00+09:00')
            patch.start()
            self.addCleanup(patch.stop)
        real = sao.past_days
        patch = mock.patch('sao.past_days', side_effect=lambda store, now=None: real(store, datetime(2026, 12, 23, 7, 30, tzinfo=sao.JST)))
        patch.start()
        self.addCleanup(patch.stop)

    def rows(self):
        db = sao.SaoStore(self.data / sao.DB_NAME)
        try:
            return {(r['day'], r['rack']): r for r in db.rows()}
        finally:
            db.close()

    def test_only_this_machine(self):
        for name in (MACHINE, 'eｿｰﾄﾞｱｰﾄ･ｵﾝﾗｲﾝ ﾌｧﾝﾄﾑMJ6', 'eSAO ﾌｧﾝﾄﾑ･ﾊﾞﾚｯﾄMJ6'):
            self.assertTrue(meruhen_sao.is_sao(name), name)
        for name in ('P新世紀エヴァンゲリオン17RED', 'Lソードアート・オンライン', None, ''):
            self.assertFalse(meruhen_sao.is_sao(name), name)
        self.assertIsNone(meruhen_sao.save_list(dict(list_payload(), machine='e東京喰種MW'), self.data))
        self.assertIsNone(meruhen_sao.save_rack(rack_payload(machine='e東京喰種MW'), self.data))
        self.assertFalse((self.data / sao.DB_NAME).exists())

    def test_whole_day_then_the_next_day(self):
        """台一覧 → グラフの無い台（1回転もしていない台は除く）→ 次の日の台一覧 → 終わり。"""
        text, url = meruhen_sao.save_list(list_payload(), self.data)
        self.assertIn('台一覧3台', text)
        self.assertEqual(url, RACK.format(51, '2026-12-21'))
        text, url = meruhen_sao.save_rack(rack_payload(51), self.data)
        self.assertIn('初当り2・大当り9・差玉 約+', text)
        self.assertEqual(url, RACK.format(53, '2026-12-21'))
        text, url = meruhen_sao.save_rack(rack_payload(53), self.data)
        self.assertIn('12/21は全3台そろいました', text)
        self.assertEqual(parse_qs(urlparse(url).query), parse_qs(urlparse(LIST.format('2026-12-22')).query))
        _, url = meruhen_sao.save_list(list_payload('2026-12-22', (('51', '9', '1/300.0', '2700'),)), self.data)
        text, url = meruhen_sao.save_rack(rack_payload(51, '2026-12-22'), self.data)
        self.assertIsNone(url)
        self.assertTrue(meruhen_sao.finished(text, url))
        self.assertFalse(meruhen_sao.finished('12/21は全3台そろいました。', LIST.format('2026-12-22')))

    def test_numbers(self):
        meruhen_sao.save_list(list_payload(), self.data)
        meruhen_sao.save_rack(rack_payload(51), self.data)
        row = self.rows()[('2026-12-21', 51)]
        self.assertEqual({k: row[k] for k in ('machine', 'total_starts', 'hits', 'first_hits', 'chain_hits', 'max_hold', 'last_start',
                                              'normal_starts', 'normal_hits')},
                         dict(machine=MACHINE, total_starts=2700, hits=9, first_hits=2, chain_hits=7, max_hold=11330, last_start=100,
                              normal_starts=900, normal_hits=2))
        self.assertEqual(row['net'], {'value': 3000, 'low': 3000, 'high': 3000, 'method': meruhen_sao.METHOD})
        self.assertEqual([row['graph']['points'][0][1], row['graph']['zero_y']], [200.5, 200.5])
        self.assertLessEqual(row['graph']['points'][-1][0], 370)
        record = next(r for r in json.loads((self.data / sao.EXPORT_NAME).read_text(encoding='utf-8'))['records'] if r['rack'] == 51)
        self.assertEqual([record['normal_starts'], record['total_starts'], record['final']], [900, 2700, True])
        self.assertNotIn('starts', record)
        self.assertFalse([k for k in record if 'url' in k])

    def test_relisting_keeps_the_graph(self):
        meruhen_sao.save_list(list_payload(), self.data)
        meruhen_sao.save_rack(rack_payload(51), self.data)
        _, url = meruhen_sao.save_list(list_payload(), self.data)
        self.assertEqual(url, RACK.format(53, '2026-12-21'))
        self.assertTrue(self.rows()[('2026-12-21', 51)]['graph'])

    def test_rows_taken_before_closing_are_taken_again(self):
        with mock.patch('meruhen_sao.sao.now_stamp', return_value='2026-12-22T20:00:00+09:00'):
            one = (('51', '9', '1/300.0', '2700'),)
            meruhen_sao.save_list(list_payload('2026-12-22', one), self.data)
            meruhen_sao.save_rack(rack_payload(51, '2026-12-22'), self.data)
        _, url = meruhen_sao.save_list(list_payload('2026-12-22', one), self.data)
        self.assertEqual(url, RACK.format(51, '2026-12-22'))
        meruhen_sao.save_rack(rack_payload(51, '2026-12-22'), self.data)
        self.assertTrue(sao.is_complete(self.rows()[('2026-12-22', 51)]))

    def test_history_shows_only_the_last_ten(self):
        ten = [(1, 200)] * 10
        meruhen_sao.save_rack(rack_payload(51, first=14, hits=20, history=ten), self.data)
        row = self.rows()[('2026-12-21', 51)]
        self.assertEqual([row['normal_starts'], row['normal_hits'], row['first_hits']], [2100, 10, 14])
        # 件数が合わない（読み込みの途中など）ときは、通常時の回転として使わない。
        meruhen_sao.save_rack(rack_payload(53, first=5, hits=9), self.data)
        row = self.rows()[('2026-12-21', 53)]
        self.assertEqual([row['normal_starts'], row['normal_hits'], row['first_hits']], [None, None, 5])

    def test_page_without_numbers_is_refused(self):
        broken = rack_payload(51)
        broken['page_text'] = broken['page_text'].replace('初当り\n888888\n2\n', '初当り\n888888\n')
        with self.assertRaises(ValueError):
            meruhen_sao.save_rack(broken, self.data)
        with self.assertRaises(ValueError):
            meruhen_sao.save_rack(rack_payload(51, points=[]), self.data)
        self.assertFalse((self.data / sao.DB_NAME).exists())

    def test_axis_from_the_largest_holding(self):
        """上がり幅が大きければ縦軸は1つに決まり、当たっていない台は幅になる。"""
        up = [[0, 200.5], [10, 216.5], [600, 30.5], [683, 69.5]]     # 振れ 170px、上り 186px、減り 55px
        for step in (12000, 20000, 40000, 100000):
            unit = step / 180
            net = meruhen_sao.net_of(up, 200.5, round(186 * unit), round(55 * unit / 10))
            self.assertAlmostEqual(net['low'], 131 * unit, delta=6)
            self.assertEqual(net['low'], net['high'], step)
        down = [[0, 200.5], [300, 300.5], [683, 370.5]]
        net = meruhen_sao.net_of(down, 200.5, 300, 600, 600)
        self.assertLess(net['low'], net['high'])
        self.assertTrue(net['low'] <= -170 * 6000 / 180 <= net['high'])   # 1回転に約9玉
        self.assertIsNone(meruhen_sao.net_of(down, 200.5, None, 600))
        flat = [[0, 200.5], [683, 200.5]]
        self.assertEqual(meruhen_sao.net_of(flat, 200.5, 0, 0, 0)['value'], 0)   # 回っていない台

    def test_saved_through_the_capture_window(self):
        """取り込み窓の保存の処理（別プロセスで動く関数）から、スロットにも今までのパチンコの記録にも書かずに保存する。"""
        slot_db = self.data / 'database.sqlite3'
        for confirm, payload, expected in ((browser_import._confirm_table, list_payload(), RACK.format(51, '2026-12-21')),
                                           (browser_import._confirm_graph, rack_payload(51), RACK.format(53, '2026-12-21'))):
            path = self.data / 'payload.json'
            path.write_text(json.dumps(payload), encoding='utf-8')
            with mock.patch('browser_import._write_advance_signal') as signal, mock.patch('browser_import._show_error') as error:
                confirm(str(path), str(slot_db), str(self.data))
            error.assert_not_called()
            args, kwargs = signal.call_args
            self.assertEqual(kwargs.get('next_url', args[1] if len(args) > 1 else None), expected)
        self.assertEqual(len(self.rows()), 3)
        self.assertFalse(pachinko.db_path_for(slot_db).exists())

    def test_button_opens_the_first_day_left(self):
        """「幸町のSAOを開く」：まだの一番古い日 → 全部済んだら一番新しい日。日付の固定と「表だけ」は外す。"""
        bridge = browser_import._Bridge(str(self.data / 'database.sqlite3'), str(self.data), 'x.py')
        bridge.set_target_day(browser_import.recent_days()[1])
        bridge.set_tables_only(True)
        self.assertTrue(bridge.open_sao().endswith('&target_date=2026-12-21'))
        self.assertEqual([bridge.get_auto_capture()[k] for k in ('target_day', 'tables_only')], [None, False])
        self.assertTrue(meruhen_sao.is_sao(parse_qs(urlparse(bridge.open_sao()).query)['machine_name'][0]))
        self.assertTrue(browser_import.is_allowed_url(bridge.open_sao()))
        one = (('51', '9', '1/300.0', '2700'),)
        for day, following in (('2026-12-21', '2026-12-22'), ('2026-12-22', '2026-12-22')):
            meruhen_sao.save_list(list_payload(day, one), self.data)
            meruhen_sao.save_rack(rack_payload(51, day), self.data)
            self.assertTrue(bridge.open_sao().endswith(following))
        # 名掛丁（2026-12-27）：台一覧の場所を知らないうちは理由を出し、設定も変えない。1回取り込めば、まだの日を開く。
        bridge.set_tables_only(True)
        with self.assertRaisesRegex(ValueError, '名掛丁のSAOの台一覧の場所'):
            bridge.open_sao(sao.NAKAKECHO)
        self.assertTrue(bridge.get_auto_capture()['tables_only'])
        top = 'https://vegasmobile.pt.teramoba2.com/hl-117/standlist_pachi?kind_code=P&machine_name=eSAO%2BMJ6&target_date='
        meruhen_sao.save_list(dict(list_payload('2026-12-21', one), store=sao.NAKAKECHO, source_url=top + '2026-12-21'), self.data)
        self.assertEqual(bridge.open_sao(sao.NAKAKECHO), top + '2026-12-21')
        self.assertTrue(browser_import.is_allowed_url(top + '2026-12-21'))
        self.assertFalse(bridge.get_auto_capture()['tables_only'])
        meruhen_sao.save_rack(dict(rack_payload(51), store=sao.NAKAKECHO), self.data)
        self.assertEqual(bridge.open_sao(sao.NAKAKECHO), top + '2026-12-22')
        with self.assertRaises(ValueError):
            bridge.open_sao('nagamachiminami')
        bridge.set_auto_capture(True)
        for store in meruhen_sao.FOLLOW_STORES:
            with self.assertRaisesRegex(ValueError, 'OFF'):
                bridge.open_sao(store)

    def test_axis_numbers_on_the_page_settle_the_net(self):
        """名掛丁のグラフには縦軸の数字が出る。あれば幅なしで決め、上下が揃わない・線が枠を出るときは今までの計算に戻す。"""
        def text(*marks):
            return '最大持玉\n888888\n24,000\nスランプグラフ\n2026/12/22\n' + '\n'.join(marks) + '\n11:00\n総回転\n2490\n過去データ履歴\n99,000\n-99,000'
        full = text('16,000', '8,000', '0', '-8,000', '-16,000')
        self.assertEqual(meruhen_sao.axis_top(full), 16000)
        self.assertIsNone(meruhen_sao.axis_top(text()))
        self.assertIsNone(meruhen_sao.axis_top(text('16,000', '0', '-8,000')))
        self.assertIsNone(meruhen_sao.axis_top(None))
        # 274番（12/22）と同じく、縦軸 16,000 と 18,000 の両方がありえる線。
        line = [[0, 200.5], [120, 364.0], [200, 283.5], [370, 312.5]]
        rough = meruhen_sao.net_of(line, 200.5, 8000, 2490, 2386)
        self.assertLess(rough['low'], rough['high'])
        exact = meruhen_sao.net_of(line, 200.5, 8000, 2490, 2386, 16000)
        self.assertEqual((exact['value'], exact['low'], exact['high']), (-9960, -9960, -9960))
        self.assertEqual(meruhen_sao.net_of([[0, 200.5], [370, 0.5]], 200.5, None, 2490, None, 16000), None)

    def test_nakakecho_is_kept_apart_and_goes_back_to_the_first_day(self):
        """ベガス名掛丁（12/21 導入）：新しい日から始めても 12/21 まで取り、それより前は開かない。URLの区分の値は表示中のページのまま。"""
        top = 'https://vegasmobile.pt.teramoba2.com/hl-117/'
        def moved(payload):
            text = json.dumps(payload, ensure_ascii=False).replace(SITE, top).replace('kind_code=4', 'kind_code=K')
            return dict(json.loads(text), store=sao.NAKAKECHO, kind_code='K')
        one = (('51', '9', '1/300.0', '2700'),)
        self.assertEqual(sao.missing_days(self.data, sao.NAKAKECHO, ['2026-12-20', '2026-12-21']), ['2026-12-21'])
        meruhen_sao.save_list(list_payload('2026-12-21', one), self.data)          # 幸町の記録があっても混ざらない
        text, url = meruhen_sao.save_list(moved(list_payload('2026-12-22', one)), self.data)
        self.assertIn('台一覧1台', text)
        self.assertEqual([url.startswith(top), parse_qs(urlparse(url).query)['kind_code']], [True, ['K']])
        self.assertTrue(browser_import.is_allowed_url(url))
        text, url = meruhen_sao.save_rack(moved(rack_payload(51, '2026-12-22')), self.data)
        self.assertEqual([url.startswith(top + 'standlist_pachi'), parse_qs(urlparse(url).query)['target_date']], [True, ['2026-12-21']])
        meruhen_sao.save_list(moved(list_payload('2026-12-21', one)), self.data)
        text, url = meruhen_sao.save_rack(moved(rack_payload(51, '2026-12-21')), self.data)
        self.assertTrue(meruhen_sao.finished(text, url))
        records = json.loads((self.data / sao.EXPORT_NAME).read_text(encoding='utf-8'))['records']
        self.assertEqual(sorted((r['store'], r['day']) for r in records),
                         [('saiwaichou', '2026-12-21'), ('vegasnakakecho', '2026-12-21'), ('vegasnakakecho', '2026-12-22')])

    def test_auto_capture_stops_when_nothing_is_left(self):
        """最後の台を保存した知らせで自動取り込みをOFFにし、窓も閉じて親画面へ知らせる。手動・別の回の知らせでは触らない。
        スロットの一括取り込みの窓では止めるだけ（スロットの完了とは知らせない）。"""
        closed = []

        def run(finished, *, session=0, manual=False, bulk=False):
            bridge = browser_import._Bridge(str(self.data / 'database.sqlite3'), str(self.data), 'x.py')
            bridge._window, bridge._bulk = mock.Mock(), bulk
            bridge.set_auto_capture(True, 3.5)
            bridge._advance_generation = None if manual else bridge.get_auto_capture()['revision']
            bridge._advance_session, bridge._advance_url = bridge._auto_session + session, RACK.format(53, '2026-12-22')
            with mock.patch('browser_import._advance_signal_path', return_value=bridge._signal_path):
                browser_import._write_advance_signal('そろいました。', finished=finished)
            self.assertTrue(bridge._poll_advance())
            self.assertIsNone(bridge._pending_advance)
            closed.append(browser_import.close_when_finished(bridge, bridge._window, self.data, 'w1'))
            self.assertEqual(bridge._window.destroy.called, closed[-1])
            return bridge.get_auto_capture()
        stopped = run(True)
        self.assertEqual(browser_import.take_finished_message(self.data, 'w1'), 'そろいました。（自動取り込みを停止しました）')
        self.assertEqual([stopped['enabled'], stopped['message']], [False, 'そろいました。（自動取り込みを停止しました）'])
        self.assertTrue(run(False)['enabled'])
        self.assertTrue(run(True, session=1)['enabled'])
        self.assertTrue(run(True, manual=True)['enabled'])
        self.assertFalse(run(True, bulk=True)['enabled'])
        self.assertEqual(closed, [True, False, False, False, False])
        self.assertIsNone(browser_import.take_finished_message(self.data, 'w1'))

    # ---- スロットの完了後に続けて取る（2026-12-25。12/23・12/24 の幸町・名掛丁が、手で始める作りのため抜けていた）
    ONE = (('51', '9', '1/300.0', '2700'),)
    SLOTS_DONE = json.dumps({'url': None, 'reason': 'all_done', 'message': '未取り込みの機種・グラフはありません。'}, ensure_ascii=False)

    def finished_slots(self, store='saiwaichou', *, tables_only=False, peer=False, bulk=False, unset_day=False):
        """スロットの残り0を確かめて、自動取り込みが止まったところの窓。"""
        bridge = browser_import._Bridge(str(self.data / 'database.sqlite3'), str(self.data), 'x.py')
        self.addCleanup(lambda: bridge._follow and bridge._follow.close())
        bridge._window, bridge._bulk = mock.Mock(), bulk
        if tables_only:
            bridge.set_tables_only(True)
        day = browser_import.recent_days()[1]
        bridge.set_auto_capture(True, 2.5, '' if unset_day else day, 'bottom')   # 単独の窓は、取り込み日が「指定なし」のことがある
        if peer:
            self.assertTrue(bridge._accept_peer_completion(day, 9e12, '残りなし。', True))
        else:
            with mock.patch.object(bridge, '_next_unimported_machine', return_value=self.SLOTS_DONE):
                bridge.next_unimported_machine(json.dumps({'store': store, 'day': day, 'auto': True}))
        self.assertFalse(bridge.get_auto_capture()['enabled'])
        return bridge

    def close(self, bridge, starter=None):
        return browser_import.close_when_finished(bridge, bridge._window, self.data, 'w1', starter)

    def signal(self, bridge, message, **values):
        """続けて取っている窓が、保存の処理からの知らせを受け取る。"""
        state = bridge.get_auto_capture()
        bridge._advance_generation, bridge._advance_session = state['revision'], bridge._auto_session
        bridge._advance_url = bridge._window.get_current_url.return_value = RACK.format(51, '2026-12-21')
        bridge._window.evaluate_js.return_value = True
        bridge._overlay_ready.set()
        with mock.patch('browser_import._advance_signal_path', return_value=bridge._signal_path):
            browser_import._write_advance_signal(message, **values)
        self.assertTrue(bridge._poll_advance())

    def notice(self):
        return browser_import.take_finished_message(self.data, 'w1')

    def test_finished_slots_go_on_to_sao_and_then_close(self):
        bridge = self.finished_slots()
        bridge._note = mock.Mock()
        self.assertFalse(self.close(bridge), 'SAOが残っている間は閉じない')
        bridge._window.destroy.assert_not_called()
        opened = bridge._window.load_url.call_args.args[0]
        self.assertTrue(opened.endswith('&target_date=2026-12-21'), opened)
        state = bridge.get_auto_capture()
        self.assertEqual([state['enabled'], state['target_day'], state['seconds']], [True, None, 2.5])
        self.signal(bridge, 'SAO 51番台', next_url=RACK.format(53, '2026-12-21'))
        self.assertIn(RACK.format(53, '2026-12-21'), bridge._window.evaluate_js.call_args_list[-1].args[0])
        self.assertFalse(self.close(bridge))
        self.signal(bridge, '全部そろいました。', finished=True)
        self.assertTrue(self.close(bridge))
        bridge._window.destroy.assert_called_once()
        bridge._window.load_url.assert_called_once()
        # 抜けた日の原因を後から追えるよう、始めと終わりを窓の記録に残す（2026-12-26、幸町の12/25）。
        self.assertEqual([c.kwargs['event'] for c in bridge._note.call_args_list], ['start', 'end'])
        self.assertEqual(self.notice(), '未取り込みの機種・グラフはありません。（自動取り込みを停止しました） 続けて幸町のSAO：全部そろいました。')

    def test_only_one_window_goes_on(self):
        first, second = self.finished_slots(), self.finished_slots()
        self.assertFalse(self.close(first))
        with mock.patch('meruhen_sao.process_lock.hold', return_value=False):   # ほかのプロセスの窓が鍵を持っている
            second._note = mock.Mock()
            self.assertTrue(self.close(second))
        second._note.assert_called_once_with('sao_follow', event='not_started', store='saiwaichou')
        second._window.load_url.assert_not_called()

    def test_windows_that_close_as_before(self):
        """長町南・表だけ・別窓の完了を受け取った窓・取り残しの無い店は、どのページも開かずに閉じる。"""
        for name, options in (('長町南', dict(store='nagamachiminami')), ('表だけ', dict(tables_only=True)), ('別窓', dict(peer=True))):
            with self.subTest(name):
                bridge = self.finished_slots(**options)
                self.assertTrue(self.close(bridge))
                bridge._window.load_url.assert_not_called()
        for day in ('2026-12-21', '2026-12-22'):
            meruhen_sao.save_list(list_payload(day, self.ONE), self.data)
            meruhen_sao.save_rack(rack_payload(51, day), self.data)
        bridge = self.finished_slots()
        self.assertTrue(self.close(bridge))
        bridge._window.load_url.assert_not_called()

    def test_nakakecho_opens_the_list_that_worked_before(self):
        """名掛丁は区分の値を決めつけない：前に開けた一覧のURLの日付だけを替え、まだ無ければ開かない。幸町も実際に開けたURLを先に使う。"""
        self.assertIsNone(meruhen_sao.list_url(self.data, sao.NAKAKECHO, '2026-12-22'))
        self.assertTrue(self.close(self.finished_slots(sao.NAKAKECHO)))
        top = 'https://vegasmobile.pt.teramoba2.com/hl-117/standlist_pachi?kind_code=P&machine_name=eSAO%2BMJ6&target_date='
        meruhen_sao.save_list(dict(list_payload('2026-12-21', self.ONE), store=sao.NAKAKECHO, source_url=top + '2026-12-21'), self.data)
        meruhen_sao.save_rack(dict(rack_payload(51), store=sao.NAKAKECHO), self.data)
        bridge = self.finished_slots(sao.NAKAKECHO)
        self.assertFalse(self.close(bridge))
        bridge._window.load_url.assert_called_once_with(top + '2026-12-22')
        self.assertTrue(meruhen_sao.list_url(self.data, sao.SAIWAICHOU, '2026-12-22').startswith(meruhen_sao.LIST_URL))
        meruhen_sao.save_list(list_payload('2026-12-21', self.ONE), self.data)
        self.assertEqual(parse_qs(urlparse(meruhen_sao.list_url(self.data, sao.SAIWAICHOU, '2026-12-22')).query)['machine_name'], ['eSAO MJ6'])

    def test_nakakecho_goes_on_after_a_tables_only_night(self):
        """グラフが無く表だけで取った夜も、名掛丁は当り履歴で取れるのでSAOへ続く。台のページを開くので表だけは外す（2026-12-26）。"""
        top = 'https://vegasmobile.pt.teramoba2.com/hl-117/standlist_pachi?kind_code=P&machine_name=eSAO%2BMJ6&target_date='
        meruhen_sao.save_list(dict(list_payload('2026-12-21', self.ONE), store=sao.NAKAKECHO, source_url=top + '2026-12-21'), self.data)
        bridge = self.finished_slots(sao.NAKAKECHO, tables_only=True)
        self.assertFalse(self.close(bridge))
        bridge._window.load_url.assert_called_once()
        self.assertFalse(bridge.get_auto_capture()['tables_only'])

    def test_a_window_without_a_chosen_day_goes_on_too(self):
        """2026-12-27：取り込み日が「指定なし」の単独の窓だと、名掛丁を表だけで取り終えてもSAOへ続かずに閉じた。"""
        top = 'https://vegasmobile.pt.teramoba2.com/hl-117/standlist_pachi?kind_code=P&machine_name=eSAO%2BMJ6&target_date='
        meruhen_sao.save_list(dict(list_payload('2026-12-21', self.ONE), store=sao.NAKAKECHO, source_url=top + '2026-12-21'), self.data)
        for tables_only in (True, False):
            bridge = self.finished_slots(sao.NAKAKECHO, tables_only=tables_only, unset_day=True)
            self.assertIsNone(bridge.get_auto_capture()['target_day'])
            self.assertFalse(self.close(bridge), tables_only)
            bridge._follow.close()
        self.assertTrue(self.close(self.finished_slots(tables_only=True, unset_day=True)), '幸町は、グラフが消えていなければ続けない')
        meruhen_sao.note_graph_gone(self.data, 'saiwaichou', browser_import.recent_days()[1])
        self.assertFalse(self.close(self.finished_slots(tables_only=True, unset_day=True)))

    def test_every_way_the_slots_can_end(self):
        """店・取り込み日の指定・表だけ（なし／利用者が選んだ／窓が自分で切り替えた）・グラフが消えた覚え書き・一括か単独かの
        全部の組み合わせ。例を1つずつ足す試験では、2026-12-27 の「指定なし×表だけ」が抜けていた。"""
        top = 'https://vegasmobile.pt.teramoba2.com/hl-117/standlist_pachi?kind_code=P&machine_name=eSAO%2BMJ6&target_date='
        meruhen_sao.save_list(dict(list_payload('2026-12-21', self.ONE), store=sao.NAKAKECHO, source_url=top + '2026-12-21'), self.data)
        day, note, seen = browser_import.recent_days()[1], self.data / meruhen_sao.GONE_NOTE, 0

        def switched(bridge, enabled):
            bridge._tables_only = bridge._tables_only_auto = enabled
        for store, unset, tables, gone, bulk in itertools.product(
                ('saiwaichou', sao.NAKAKECHO), (False, True), (None, 'user', 'auto'), (False, True), (False, True)):
            if bulk and unset:
                continue   # 一括の窓は、必ず日を決めて始まる
            with self.subTest(store=store, unset=unset, tables=tables, gone=gone, bulk=bulk):
                note.unlink(missing_ok=True)
                if gone:
                    meruhen_sao.note_graph_gone(self.data, store, day)
                set_tables = switched if tables == 'auto' else browser_import._Bridge.set_tables_only
                with mock.patch.object(browser_import._Bridge, 'set_tables_only', set_tables):
                    bridge = self.finished_slots(store, tables_only=tables is not None, unset_day=unset, bulk=bulk)
                goes_on = tables != 'user' or store == sao.NAKAKECHO or gone
                self.assertEqual(self.close(bridge), not goes_on)
                self.assertEqual(bridge._window.load_url.called, goes_on)
                if bridge._follow:
                    bridge._follow.close()
                seen += 1
        self.assertEqual(seen, 36)

    def test_saiwaicho_goes_on_after_a_tables_only_night_only_when_the_graphs_are_gone(self):
        """幸町：利用者が「表だけ」を選んだ夜は続けない。サイトからグラフが消えて表だけになった夜と、そのあとの表だけの夜は続ける。"""
        day = browser_import.recent_days()[1]
        bridge = self.finished_slots(tables_only=True)
        self.assertTrue(self.close(bridge))
        bridge._window.load_url.assert_not_called()

        def switched(bridge, enabled):   # 窓が自分で表だけに切り替えた夜
            bridge._tables_only = bridge._tables_only_auto = enabled
        with mock.patch.object(browser_import._Bridge, 'set_tables_only', switched):
            bridge = self.finished_slots(tables_only=True)
        self.assertFalse(self.close(bridge))
        bridge._follow.close()
        meruhen_sao.note_graph_gone(self.data, 'saiwaichou', day)
        bridge = self.finished_slots(tables_only=True)
        self.assertFalse(self.close(bridge))
        self.assertFalse(bridge.get_auto_capture()['tables_only'], '台のページを開くので、表だけは外す')
        # SAOのグラフを読めたら、消えたという覚えを取り消す（前の日のグラフでは取り消さない）。
        meruhen_sao.save_list(list_payload('2026-12-21', self.ONE), self.data)
        meruhen_sao.save_rack(rack_payload(51), self.data)
        self.assertTrue(meruhen_sao.without_graphs(self.data, 'saiwaichou', day))
        meruhen_sao.note_graph_gone(self.data, 'saiwaichou', '2026-12-21')
        with mock.patch('meruhen_sao.atomic_writer', side_effect=PermissionError('使用中')):
            self.assertIn('保存しました', meruhen_sao.save_rack(rack_payload(51), self.data)[0], '覚え書きを書けなくても台は保存する')
        meruhen_sao.save_rack(rack_payload(51), self.data)
        self.assertFalse(meruhen_sao.without_graphs(self.data, 'saiwaichou', day))

    def test_trouble_closes_the_window_and_rests(self):
        """保存できない・進まない・接続が切れたときは、理由を残して閉じる。ほかの窓は1時間は同じことを繰り返さない。"""
        def stuck(bridge):
            bridge._follow._moved_at -= meruhen_sao.FOLLOW_IDLE_SECONDS
            bridge.check_follow()

        def offline(bridge):
            # 1分後の再開を3回まで（test_meruhen_resume.py）。使い切ったあとの失敗で終わる。
            failure = {'message': '接続できません。止めました。', 'reason': '接続できません。', 'code': 'Timeout'}
            bridge._connection.failure = failure
            self.assertIn('自動で再開します（1/3回目）', bridge._connection_failed())
            bridge.check_follow()
            self.assertTrue(bridge.following())
            bridge._resume.count = 3
            bridge._check_resume()
            bridge._resume.alive()
            self.assertIsNone(bridge._connection_failed())
        for name, trouble, expected in (('保存できない', lambda b: self.signal(b, '取り込みできません：数字がありません'), '数字がありません'),
                                        ('進まない', stuck, '5分間進みませんでした'), ('接続', offline, '接続できません')):
            with self.subTest(name):
                (self.data / meruhen_sao.FOLLOW_NOTE).unlink(missing_ok=True)
                bridge = self.finished_slots()
                self.assertFalse(self.close(bridge))
                bridge.check_follow()
                self.assertTrue(bridge.get_auto_capture()['enabled'], '進んでいる間は止めない')
                trouble(bridge)
                self.assertTrue(self.close(bridge))
                self.assertIn(expected, self.notice())
                other = self.finished_slots()
                self.assertTrue(self.close(other))
                other._window.load_url.assert_not_called()
        note = self.data / meruhen_sao.FOLLOW_NOTE
        note.write_text(json.dumps({'saiwaichou': '2026-12-22T23:50:00+09:00'}), encoding='utf-8')
        self.assertFalse(self.close(self.finished_slots()), '時間がたてば、また取りにいく')

    def test_one_unreadable_rack_does_not_stop_the_rest(self):
        """読めない台は飛ばして、残りの台と次の日を先に取り、最後に知らせる（2026-12-26。毎回その台で終わり、後ろの台が取れなかった）。"""
        three = (('51', '9', '1/300.0', '2700'), ('53', '9', '1/300.0', '2700'), ('54', '9', '1/300.0', '2700'))
        follow = meruhen_sao.Follow(self.data, 'saiwaichou', 'スロット完了。')
        page = lambda rack, day='2026-12-21': RACK.format(rack, day)

        def step(result, url):
            return follow.saved({'message': result[0], 'next_url': result[1], **({'finished': True} if meruhen_sao.finished(*result) else {})}, url)
        first = step(meruhen_sao.save_list(list_payload(racks=three), self.data), LIST.format('2026-12-21'))
        self.assertEqual(first['next_url'], page(51))
        after = follow.saved({'message': '取り込みできません：51番台：数が合いません。'}, page(51))
        self.assertEqual((after['next_url'], after.get('finished')), (page(53), None))
        self.assertIn('51番台は読めないため飛ばします', after['message'])
        after = step(meruhen_sao.save_rack(rack_payload(53), self.data), page(53))
        self.assertEqual(after['next_url'], page(54), '保存の処理は51番台へ戻そうとするが、戻らない')
        after = step(meruhen_sao.save_rack(rack_payload(54), self.data), page(54))
        self.assertIn('12/21は読めない台を残して終わりました', after['message'])
        self.assertEqual(parse_qs(urlparse(after['next_url']).query)['target_date'], ['2026-12-22'])
        after = step(meruhen_sao.save_list(list_payload('2026-12-22', self.ONE), self.data), after['next_url'])
        self.assertEqual(after['next_url'], page(51, '2026-12-22'), '同じ台番号でも、別の日は開く')
        after = step(meruhen_sao.save_rack(rack_payload(51, '2026-12-22'), self.data), page(51, '2026-12-22'))
        self.assertEqual((after['next_url'], after['finished']), (None, True))
        self.assertIn('取り切れませんでした（51番台（12/21）を読めませんでした', after['message'])
        self.assertIn('数が合いません', after['message'])
        self.assertTrue(follow._rested(), '残りがあるので、少し空けてからの取り直しに任せる')
        self.assertEqual(sao.missing_days(self.data, 'saiwaichou', sao.past_days('saiwaichou')), ['2026-12-21'])

    def test_many_unreadable_racks_end_early(self):
        """続けて3台読めなければ、サイトの側の問題とみて終える。同じページで何度呼ばれても1台と数える。読めた台が挟まれば数え直す。"""
        racks = tuple((str(n), '9', '1/300.0', '2700') for n in range(51, 58))
        meruhen_sao.save_list(list_payload(racks=racks), self.data)
        follow = meruhen_sao.Follow(self.data, 'saiwaichou', '')
        read = lambda rack: follow.unread('2026-12-21', rack, '読めません', RACK.format(rack, '2026-12-21'))
        for _ in range(4):
            self.assertEqual(read(51)[1], RACK.format(52, '2026-12-21'))
        self.assertEqual(read(52)[1], RACK.format(53, '2026-12-21'))
        text, url = meruhen_sao.save_rack(rack_payload(53), self.data)
        self.assertEqual(follow.saved({'message': text, 'next_url': url}, RACK.format(53, '2026-12-21'))['next_url'], RACK.format(54, '2026-12-21'))
        self.assertEqual([read(54)[1], read(55)[1]], [RACK.format(55, '2026-12-21'), RACK.format(56, '2026-12-21')])
        text, url = read(56)
        self.assertIsNone(url)
        self.assertIn('続けて3台読めませんでした', text)

    def test_a_page_without_graph_and_history_is_passed_over(self):
        """取り込みカードが「グラフも当り履歴も無い」と答えたら次の台へ。スロットなど、SAOの一覧に無い台のページでは動かない。"""
        bridge = self.finished_slots()
        self.assertFalse(self.close(bridge))
        meruhen_sao.save_list(list_payload(), self.data)
        bridge._overlay_ready.set()
        moves = []

        def show(rack):
            here = RACK.format(rack, '2026-12-21')
            bridge._window.get_current_url.return_value = here

            def script(text):
                if '__databaseAutoProbe' in text:
                    return {'kind': 'graph_missing', 'url': here, 'store': 'saiwaichou', 'day': '2026-12-21', 'rack': rack}
                if '__databaseAutoAdvance' in text:
                    moves.append(text)
                return True
            bridge._window.evaluate_js.side_effect = script
            bridge._auto._next = 0
            with mock.patch.object(bridge._auto, 'due', return_value=bridge._auto.state()['revision']):
                bridge._auto_tick()
        show(710)
        self.assertEqual(moves, [])
        show(51)
        self.assertEqual(len(moves), 1)
        self.assertIn(RACK.format(53, '2026-12-21'), moves[0])

    def test_day_without_racks_is_skipped(self):
        """店休日などで台一覧が空の日は飛ばして次の日へ。飛ばした日へは戻らない。"""
        bridge = self.finished_slots()
        self.assertFalse(self.close(bridge))
        empty = LIST.format('2026-12-21')
        bridge._window.get_current_url.return_value = empty
        bridge._overlay_ready.set()
        moves = []

        def script(text):
            if '__databaseAutoProbe' in text:
                return {'kind': 'no_racks', 'url': empty, 'day': '2026-12-21'}
            if '__databaseAutoAdvance' in text:
                moves.append(text)
            return True
        bridge._window.evaluate_js.side_effect = script
        with mock.patch.object(bridge._auto, 'due', return_value=bridge.get_auto_capture()['revision']):
            bridge._auto_tick()
        self.assertEqual(len(moves), 1)
        self.assertIn('target_date=2026-12-22', moves[0])
        bridge._window.evaluate_js.side_effect = None
        meruhen_sao.save_list(list_payload('2026-12-22', self.ONE), self.data)
        meruhen_sao.save_rack(rack_payload(51, '2026-12-22'), self.data)
        self.signal(bridge, '12/22は全1台そろいました。次は12/21の台一覧へ移動します。', next_url=empty)   # 保存の処理は、飛ばした日を知らない
        self.assertTrue(self.close(bridge))
        self.assertTrue(self.notice().endswith('SAO：12/22は全1台そろいました。サイトに台情報が無い日は飛ばしました（12/21）。'))

    def test_machine_list_is_not_captured_again_while_going_on(self):
        """移動が始まる前にスロットの機種一覧が見えていても、次の機種を探さない。"""
        bridge = self.finished_slots()
        self.assertFalse(self.close(bridge))
        page = SITE + 'rack_info_kt/?kind_code=21'
        bridge._window.get_current_url.return_value = page
        bridge._window.evaluate_js.side_effect = lambda text: {'kind': 'machines', 'url': page} if '__databaseAutoProbe' in text else None
        bridge._overlay_ready.set()
        with mock.patch.object(bridge._auto, 'due', return_value=bridge.get_auto_capture()['revision']):
            bridge._auto_tick()
        self.assertFalse([c for c in bridge._window.evaluate_js.call_args_list if '__databaseAutoMoveMachine' in c.args[0]])

    def test_turning_off_leaves_the_window_open(self):
        bridge = self.finished_slots()
        self.assertFalse(self.close(bridge))
        bridge.set_auto_capture(False, 2.5)
        bridge.check_follow()
        self.assertFalse(bridge.following())
        self.assertFalse(self.close(bridge))
        self.assertIsNone(self.notice())
        self.assertFalse(self.close(self.finished_slots()), 'ほかの窓が続きを取れる')

    def test_bulk_window_reports_the_slots_first(self):
        """一括の窓：スロットの完了と照合の証拠を先に知らせ（ほかの2窓が閉じられる）、SAOのあとも上書きしない。"""
        import meruhen_bulk
        day = browser_import.recent_days()[1]
        status = browser_import.bulk_status_path(self.data, 'w1')
        status.parent.mkdir(parents=True, exist_ok=True)
        starter = browser_import.BulkStart('saiwaichou', day, 'bottom', status)
        bridge = self.finished_slots(bulk=True)
        bridge._completion_coverage = ('saiwaichou', day, 123.0, None)
        self.assertFalse(self.close(bridge, starter))
        process = mock.Mock()
        process.poll.return_value = None
        window = meruhen_bulk.BulkWindow('saiwaichou', day, 'bottom', 'w1', process)
        self.assertIn(meruhen_bulk.SAO_NOTE, window.text(self.data)[1])
        self.signal(bridge, '全部そろいました。', finished=True)
        self.assertTrue(self.close(bridge, starter), '一括の窓でも、続けて取ったあとは閉じる')
        starter.mark_closed()
        report = browser_import.read_bulk_status(self.data, 'w1')
        self.assertEqual([report[k] for k in ('state', 'message', 'checked_cutoff')],
                         ['done', '未取り込みの機種・グラフはありません。（自動取り込みを停止しました）', 123.0])
        self.assertNotIn(meruhen_bulk.SAO_NOTE, window.text(self.data)[1])

    def test_save_error_does_not_wait_for_a_person_while_automatic(self):
        box, root = mock.Mock(), mock.Mock()
        with mock.patch('browser_import._write_advance_signal') as signal:
            with mock.patch.dict('os.environ', {browser_import.UNATTENDED_ENV: '1'}):
                browser_import._show_error(box, root, '取り込みできません', '数字がありません', self.data / 'x.sqlite3', 'sao.save.graph')
                browser_import._show_unexpected(box, root, self.data / 'x.sqlite3', RuntimeError('x'))
            self.assertEqual([c.kwargs for c in signal.call_args_list], [{'failed': True}] * 2, '保存できなかった印を付けて窓へ知らせる')
            box.showerror.assert_not_called()
            browser_import._show_error(box, root, '取り込みできません', '数字がありません', self.data / 'x.sqlite3', 'sao.save.graph')
            box.showerror.assert_called_once()

    def test_past_days(self):
        self.assertEqual(sao.past_days('saiwaichou'), ['2026-12-21', '2026-12-22'])


if __name__ == '__main__':
    unittest.main()
