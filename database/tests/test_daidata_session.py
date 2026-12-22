"""台データオンライン自動取り込みセッション（daidata_session）と周辺連携の単体試験。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import daidata_session as ds  # noqa: E402
import daily_learning_runtime as dlr  # noqa: E402
import forward_validation as fv  # noqa: E402
from pscube_import import PscubeStore  # noqa: E402
import site777_absent  # noqa: E402

JST = timezone(timedelta(hours=9))
SVG_OK = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0,0,370,400">'
    '<line x1="0" y1="190" x2="370" y2="190" stroke="#808080"/>'
    '<path d="M0,190 L180,150 L370,120" fill="none" stroke="#ff0000"/>'
    '</svg>'
)
INDEX_URL = 'https://daidata.goraggio.com/101200/list?ballPrice=20.00&mode=psModelNameSearch&ps=S'
LIST_A = 'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&model=%E8%A9%A6%E9%A8%93A&ps=S'
LIST_A_D1 = 'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&hist_num=1&model=%E8%A9%A6%E9%A8%93A&ps=S'
GRAPH_A_D1 = LIST_A_D1 + '&tab=graph'


class DaidataSessionTest(unittest.TestCase):
    def make_session(self, tmp, now='2026-12-22T01:30:00+09:00', window_id='w1'):
        notes = []
        log = SimpleNamespace(write=lambda kind, **kw: notes.append((kind, kw)))
        clock = [datetime.fromisoformat(now)]
        session = ds.Session(tmp, log, now=lambda: clock[0], window_id=window_id)
        return session, notes, clock

    def test_full_capture_flow_low_games_absent_staging_and_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            session, notes, _ = self.make_session(tmp)
            st = session.configure(True, '2026-12-21', None, 'top', False)
            ep = st['epoch']
            self.assertTrue(st['enabled'])
            self.assertEqual(st['day'], '2026-12-21')

            # 1. 機種一覧（沖ドキは対象外）
            res = session.capture(json.dumps({
                'kind': 'index',
                'url': INDEX_URL,
                'index_url': INDEX_URL,
                'machines': [
                    {'name': '沖ドキGOLD', 'model_id': '沖ドキGOLD', 'count': 5,
                     'url': 'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&model=%E6%B2%96%E3%83%89%E3%82%ADGOLD&ps=S'},
                    {'name': '試験A', 'model_id': '試験A', 'count': 3, 'url': LIST_A},
                ],
            }), ep)
            self.assertEqual(res['action'], {'type': 'listed', 'url': LIST_A})

            # 2. リスト表示（当日選択中 -> 2026-12-21 へ select_day）
            days = [{'hist_num': '0', 'day': '2026-12-22', 'selected': True},
                    {'hist_num': '1', 'day': '2026-12-21', 'selected': False}]
            res = session.capture(json.dumps({
                'kind': 'list', 'url': LIST_A, 'index_url': INDEX_URL,
                'model_id': '試験A', 'machine': '試験A', 'selected_day': '2026-12-22',
                'hist_num': 0, 'days': days, 'count': 3, 'has_graph_tab': True, 'units': [],
            }), ep)
            self.assertEqual(res['action'], {'type': 'select_day', 'hist_num': '1'})

            # 3. リスト表示（2026-12-21：101=3000G対象、102=200G低回転スキップ、103=データなし）
            days_d1 = [{'hist_num': '0', 'day': '2026-12-22', 'selected': False},
                       {'hist_num': '1', 'day': '2026-12-21', 'selected': True}]
            units = [
                {'rack': '101', 'games': '3000', 'bb': '10', 'rb': '8', 'at_art': '0', 'my': '900'},
                {'rack': '102', 'games': '200', 'bb': '0', 'rb': '0', 'at_art': '0', 'my': '0'},
                {'rack': '103', 'games': '-', 'bb': '-', 'rb': '-', 'at_art': '-', 'my': '-'},
            ]
            res = session.capture(json.dumps({
                'kind': 'list', 'url': LIST_A_D1, 'index_url': INDEX_URL,
                'model_id': '試験A', 'machine': '試験A', 'selected_day': '2026-12-21',
                'hist_num': 1, 'days': days_d1, 'count': 3, 'has_graph_tab': True, 'units': units,
            }), ep)
            self.assertEqual(res['action'], {'type': 'tab_graph'})

            # 500G未満控えとデータなし控えが書かれ、daily_learning_runtime が読めること
            low_path = Path(tmp) / 'daidata-staging' / '2026-12-21-low.json'
            self.assertTrue(low_path.is_file())
            self.assertEqual(dlr.skipped_low_racks(tmp, '2026-12-22'), {'2026-12-21': {102, 103}})
            stamp, latest_mtime = dlr._source_stamp(tmp, 'pscube', '2026-12-22')
            self.assertIsNotNone(latest_mtime)
            self.assertIsInstance(stamp, tuple)
            absent_days = site777_absent.read(tmp)
            self.assertEqual(absent_days['2026-12-21']['dd:試験A']['racks'], [103])

            # 4. グラフ表示（遅延確認 -> prepare_graphs -> 完了保存 -> 自動完了）
            res = session.capture(json.dumps({
                'kind': 'graphs', 'url': GRAPH_A_D1, 'index_url': INDEX_URL,
                'model_id': '試験A', 'machine': '試験A', 'selected_day': '2026-12-21',
                'hist_num': 1, 'count': 3, 'graph_racks': [101, 102, 103],
                'units': units, 'deferred_graphs': True,
            }), ep)
            self.assertTrue(res['prepare_graphs'])
            self.assertEqual(res['wanted_racks'], [101])

            res = session.capture(json.dumps({
                'kind': 'graphs', 'url': GRAPH_A_D1, 'index_url': INDEX_URL,
                'model_id': '試験A', 'machine': '試験A', 'selected_day': '2026-12-21',
                'hist_num': 1, 'count': 3, 'graph_racks': [101, 102, 103],
                'units': units, 'graphs': [{'rack': 101, 'svg': SVG_OK}],
            }), ep)
            self.assertTrue(res['complete'])
            self.assertIsNotNone(session._completed)

            # DB に 101番台のみ daidata で保存され、machine_status が 3/3 済みになること
            store = PscubeStore(Path(tmp) / 'pscube.sqlite3')
            try:
                recs = store.export_payload('backup')['records']
                self.assertEqual(len(recs), 1)
                self.assertEqual(recs[0]['rack'], 101)
                self.assertEqual(recs[0]['source_site'], 'daidata')
            finally:
                store.close()
            st_machines = session.machine_status(json.dumps({
                'machines': [{'model_id': '試験A', 'name': '試験A', 'count': 3}],
            }))
            self.assertEqual(st_machines['status'][0]['done'], 3)
            self.assertEqual(st_machines['status'][0]['total'], 3)

    def test_unfinished_day_requires_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            # 2026-12-22 22:00 時点で 2026-12-22 は確定前
            session, _, _ = self.make_session(tmp, now='2026-12-22T22:00:00+09:00')
            with self.assertRaises(ValueError):
                session.configure(True, '2026-12-22', None, 'top', False)
            st = session.configure(False, '2026-12-22', None, 'top', False)
            ep = st['epoch']
            days = [{'hist_num': '0', 'day': '2026-12-22', 'selected': True}]
            res = session.capture(json.dumps({
                'kind': 'list', 'url': LIST_A, 'index_url': INDEX_URL,
                'model_id': '試験A', 'machine': '試験A', 'selected_day': '2026-12-22',
                'hist_num': 0, 'days': days, 'count': 1, 'has_graph_tab': True, 'units': [],
            }), ep)
            self.assertIn('まだ確定していない', res['error'])

    def test_navigation_guard_blocks_external_and_stops_on_accept(self):
        with tempfile.TemporaryDirectory() as tmp:
            session, _, _ = self.make_session(tmp)
            session.configure(True, '2026-12-21', None, 'top', False)
            self.assertTrue(session._navigation_starting(LIST_A))
            self.assertFalse(session._navigation_starting('https://example.com/ad'))
            self.assertFalse(session.state()['enabled'])
            session.configure(True, '2026-12-21', None, 'top', False)
            self.assertFalse(session._navigation_starting('https://daidata.goraggio.com/999999/list?ps=S'))
            session.configure(True, '2026-12-21', None, 'top', False)
            self.assertFalse(session._document_allowed('https://example.com/ad'))
            # /accept 遷移は同意のため通し、自動取り込みだけ止める
            self.assertTrue(session._navigation_starting('https://daidata.goraggio.com/101200/accept'))
            self.assertFalse(session.state()['enabled'])
            self.assertIn('利用規約', session.state()['status'])

    def test_ads_are_not_loaded_even_before_auto_starts(self):
        # 2026-12-23 利用者：窓を開くとすぐ広告が出る。自動取り込みがOFFの間は何も止めていなかった。
        ads = ('https://securepubads.g.doubleclick.net/tag/js/gpt.js',
               'https://7ff5.safeframe.googlesyndication.com/safeframe/1-0-46/html/container.html',
               'https://flux-cdn.com/client/1000432/daidatagoraggio_01833.min.js',
               'https://cpt.geniee.jp/hb/v1/204548/31/wrapper.min.js', 'https://YADS.c.yimg.jp/js/yads-async.js')
        keep = ('https://daidata.goraggio.com/101200/list?ps=S', 'https://daidata.goraggio.com/101200/accept',
                'https://daidata.goraggio.com/build/assets/init-DxyesOjG.js', GRAPH_A_D1,
                'https://code.jquery.com/jquery-3.7.1.min.js', 'https://fonts.googleapis.com/css?family=Tinos',
                'https://cdn.jsdelivr.net/npm/tablesorter@2.32.0/dist/js/jquery.tablesorter.min.js',
                'https://notcriteo.com/a.js', 'https://daidata.goraggio.com/x?u=https://doubleclick.net/', '', None)
        with tempfile.TemporaryDirectory() as tmp:
            session, _, _ = self.make_session(tmp)
            self.assertFalse(session.state()['enabled'])
            self.assertEqual([u for u in ads if session._document_allowed(u)], [])
            self.assertEqual([u for u in keep if not session._document_allowed(u)], [])
            session.configure(True, '2026-12-21', None, 'top', False)
            self.assertEqual([u for u in ads if session._document_allowed(u)], [])
            session.pause('テスト', 'user_stop')
            self.assertEqual([u for u in ads if session._document_allowed(u)], [])
            self.assertEqual([u for u in keep if not session._document_allowed(u)], [])

    def test_auto_allows_only_capture_pages(self):
        # 2026-12-22 点検：当日の空の hist_num で止まる／トップへの転送を通して、カードの無い画面で無言のまま止まる。
        top = 'https://daidata.goraggio.com/101200'
        with tempfile.TemporaryDirectory() as tmp:
            session, notes, _ = self.make_session(tmp)
            session.configure(True, '2026-12-21', None, 'top', False)
            self.assertTrue(session._navigation_starting(GRAPH_A_D1.replace('hist_num=1', 'hist_num=')))
            self.assertTrue(session.state()['enabled'])
            for url in (top, top + '/ballPriceList'):
                session.configure(True, '2026-12-21', None, 'top', False)
                self.assertFalse(session._navigation_starting(url, redirected=True), url)
                self.assertEqual(notes[-1][1].get('reason', 'site_redirect'), 'site_redirect')
                self.assertIsNotNone(session.state()['resume_at'], url)
                # 止めた直後に続けて来た移動も通さない（対象外のページが開かないように）
                self.assertFalse(session._navigation_starting('https://example.com/ad'))
                session._navigation_done(False, error='OperationCanceled')
                self.assertTrue(session._navigation_starting('https://example.com/ad'))   # 止まったあとの利用者の操作は自由

    def test_canceled_navigation_continues_and_denied_access_never_resumes(self):
        with tempfile.TemporaryDirectory() as tmp:
            session, _, _ = self.make_session(tmp)
            session.configure(True, '2026-12-21', None, 'top', False)
            session._navigation_done(False, status=0, error='OperationCanceled')
            self.assertTrue(session.state()['enabled'])
            for status in (403, 429):
                session.configure(True, '2026-12-21', None, 'top', False)
                session._navigation_done(False, status=status, error='x')
                state = session.state()
                self.assertFalse(state['enabled'])
                self.assertIsNone(state['resume_at'], status)
                self.assertIn('断った', state['status'])

    @staticmethod
    def index_page(names):
        url = 'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&model={}&ps=S'
        return json.dumps({'kind': 'index', 'url': INDEX_URL, 'index_url': INDEX_URL, 'machines': [
            {'name': n, 'model_id': n, 'count': None, 'url': url.format(quote(n))} for n in names]})

    def test_machine_without_a_page_on_that_day_is_skipped(self):
        # 2026-12-23：12/21に入った機種の12/20のページが 404 で、その先の機種へ進めなかった。
        with tempfile.TemporaryDirectory() as tmp:
            session, notes, _ = self.make_session(tmp)
            ep = session.configure(True, '2026-12-21', None, 'top', False)['epoch']
            session._day_hist = {'2026-12-22': '0', '2026-12-21': '1'}
            page = self.index_page(['新台', '試験A'])
            self.assertIn(quote('新台'), session.capture(page, ep)['action']['url'])
            now = ds.monotonic()
            with patch.object(ds, 'monotonic', lambda: now):
                session._navigation_done(False, status=404, error='Unknown')
                session._loaded()                               # 404 のページの読み込み完了
                state = session.state()
                self.assertTrue(state['enabled'])
                self.assertFalse(state['ready'], '404 のページは読み取らない')
                self.assertIsNone(state['resume_at'])
                self.assertIn('ページがサイトに無い', state['status'])
                self.assertFalse(session._return_if_due(), 'ふだんの間隔を空ける')
            with patch.object(ds, 'monotonic', lambda: now + 5.1):
                self.assertTrue(session._return_if_due())
                self.assertFalse(session._return_if_due(), '戻るのは1回だけ')
            session._loaded()
            res = session.capture(page, ep)                     # 同じ機種は開き直さず、次の機種へ
            self.assertIn(quote('試験A'), res['action']['url'])
            session._navigation_done(False, status=404, error='Unknown')
            session._return_at = 0
            self.assertTrue(session._return_if_due())
            self.assertTrue(session.capture(page, ep)['complete'])
            self.assertIn('この日のページが無い機種2（新台、試験A）', session._completed)
            self.assertEqual([k for k, _ in notes].count('machine_missing'), 2)

    def test_missing_page_still_stops_when_it_is_not_a_past_day_or_keeps_happening(self):
        names = [f'機種{i}' for i in range(ds.MISSING_LIMIT + 2)]
        with tempfile.TemporaryDirectory() as tmp:
            session, _, _ = self.make_session(tmp)
            ep = session.configure(True, '2026-12-21', None, 'top', False)['epoch']
            session.capture(self.index_page(names), ep)         # 日付の並びをまだ知らない＝当日の一覧を開く
            session._navigation_done(False, status=404, error='Unknown')
            self.assertFalse(session.state()['enabled'], '当日の一覧の 404 は飛ばさない')
            ep = session.configure(True, '2026-12-21', None, 'top', False)['epoch']
            session._day_hist = {'2026-12-22': '0', '2026-12-21': '1'}
            for _ in range(ds.MISSING_LIMIT):
                session.capture(self.index_page(names), ep)
                session._navigation_done(False, status=404, error='Unknown')
                self.assertTrue(session.state()['enabled'])
            session.capture(self.index_page(names), ep)
            session._navigation_done(False, status=404, error='Unknown')
            self.assertFalse(session.state()['enabled'], '続けて出たらサイトの異常とみて止める')
            for status in (403, 429, 500):
                ep = session.configure(True, '2026-12-21', None, 'top', False)['epoch']
                session.capture(self.index_page(names), ep)
                session._navigation_done(False, status=status, error='x')
                self.assertFalse(session.state()['enabled'], status)
            ep = session.configure(True, '2026-12-21', None, 'top', False)['epoch']
            session.capture(self.index_page(names), ep)
            session._navigation_done(False, status=404, error='Unknown')
            session._return_at = 0
            session.pause()
            self.assertFalse(session._return_if_due(), '停止ボタンのあとは戻らない')

    def test_date_switch_that_does_not_take_effect_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            session, _, _ = self.make_session(tmp)
            ep = session.configure(True, '2026-12-21', None, 'top', False)['epoch']
            days = [{'hist_num': '0', 'day': '2026-12-22', 'selected': True},
                    {'hist_num': '1', 'day': '2026-12-21', 'selected': False}]
            page = json.dumps({'kind': 'list', 'url': LIST_A, 'index_url': INDEX_URL, 'model_id': '試験A', 'machine': '試験A',
                               'selected_day': '2026-12-22', 'hist_num': 0, 'days': days, 'count': 3,
                               'has_graph_tab': True, 'units': []})
            self.assertEqual(session.capture(page, ep)['action']['type'], 'select_day')
            again = session.capture(page, ep)
            self.assertNotIn('action', again)
            self.assertIn('日付が変わらない', again['error'])

    def test_many_unreadable_graphs_are_not_saved(self):
        # サイトのグラフの形が変わったら、全台を「グラフ不明」で確定させずに止める（確定した日は取り直せないため）。
        with tempfile.TemporaryDirectory() as tmp:
            session, _, _ = self.make_session(tmp)
            ep = session.configure(True, '2026-12-21', None, 'top', False)['epoch']
            session.capture(json.dumps({'kind': 'index', 'url': INDEX_URL, 'index_url': INDEX_URL, 'machines': [
                {'name': '試験A', 'model_id': '試験A', 'count': 4, 'url': LIST_A}]}), ep)
            units = [{'rack': str(r), 'games': '3000', 'bb': '10', 'rb': '8', 'at_art': '0', 'my': '900'} for r in range(101, 105)]
            page = {'kind': 'graphs', 'url': GRAPH_A_D1, 'index_url': INDEX_URL, 'model_id': '試験A', 'machine': '試験A',
                    'selected_day': '2026-12-21', 'hist_num': 1, 'count': 4, 'graph_racks': [101, 102, 103, 104], 'units': units}
            self.assertEqual(session.capture(json.dumps({**page, 'deferred_graphs': True}), ep)['wanted_racks'], [101, 102, 103, 104])
            broken = SVG_OK.replace('y1="190"', 'y1="191"')
            result = session.capture(json.dumps({**page, 'graphs': [{'rack': r, 'svg': SVG_OK if r == 101 else broken}
                                                                    for r in range(101, 105)]}), ep)
            self.assertIn('グラフを読み取れない台が3台', result['error'])
            self.assertFalse((Path(tmp) / 'pscube.sqlite3').is_file())

    def test_machines_already_taken_are_not_opened_again_when_the_index_has_no_counts(self):
        # 2026-12-22 利用者「対象の日付で取り込んだ機種については読み込まないように」。実サイトの機種一覧には台数が無く
        # （60機種すべて不明）、続きから取り込むと済んだ22機種の台一覧を全部開き直していた。
        def url(name, extra=''):
            from urllib.parse import quote
            return f'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00{extra}&model={quote(name)}&ps=S'
        index = json.dumps({'kind': 'index', 'url': INDEX_URL, 'index_url': INDEX_URL, 'machines': [
            {'name': n, 'model_id': n, 'url': url(n)} for n in ('試験A', '試験B', '試験C')]})
        days = [{'hist_num': '0', 'day': '2026-12-22', 'selected': False}, {'hist_num': '1', 'day': '2026-12-21', 'selected': True}]

        def unit(rack, games):
            return {'rack': str(rack), 'games': str(games), 'bb': '10', 'rb': '8', 'at_art': '0', 'my': '900'}

        def listed(name, units):
            return json.dumps({'kind': 'list', 'url': url(name, '&hist_num=1'), 'index_url': INDEX_URL, 'model_id': name,
                               'machine': name, 'selected_day': '2026-12-21', 'hist_num': 1, 'days': days,
                               'has_graph_tab': True, 'units': units})
        with tempfile.TemporaryDirectory() as tmp:
            session, _, _ = self.make_session(tmp)
            ep = session.configure(True, '2026-12-21', None, 'top', False)['epoch']
            self.assertEqual(session.capture(index, ep)['action']['url'], url('試験A'))
            units = [unit(101, 3000), unit(102, 100)]
            self.assertEqual(session.capture(listed('試験A', units), ep)['action']['type'], 'tab_graph')
            graph = {'kind': 'graphs', 'url': url('試験A', '&hist_num=1').replace('&ps=S', '&ps=S&tab=graph'), 'index_url': INDEX_URL,
                     'model_id': '試験A', 'machine': '試験A', 'selected_day': '2026-12-21', 'hist_num': 1,
                     'graph_racks': [101, 102], 'units': units, 'graphs': [{'rack': 101, 'svg': SVG_OK}]}
            self.assertEqual(session.capture(json.dumps(graph), ep)['action']['url'], url('試験B'))
            # 試験Bは台一覧を開いただけ（グラフの前）で止まる。
            session.capture(listed('試験B', [unit(201, 3000), unit(202, 3000)]), ep)
            # 窓を開き直して続きから：全台が済んだ試験Aは開かず、途中の試験Bへ進む。
            again, notes, _ = self.make_session(tmp, window_id='w2')
            ep = again.configure(True, '2026-12-21', None, 'top', False)['epoch']
            self.assertEqual(again.capture(index, ep)['action']['url'], url('試験B'))
            self.assertIn(('machines_skipped', {'day': '2026-12-21', 'skipped': 1}), notes)
            status = again.machine_status(json.dumps({'machines': [{'model_id': n, 'name': n} for n in ('試験A', '試験B', '試験C')]}))
            self.assertEqual([(s['done'], s['total']) for s in status['status']], [(2, 2), (0, 2), (0, None)])
            # 別の日は、その日の控えが無いので飛ばさない。
            ep = again.configure(True, '2026-12-20', None, 'top', False)['epoch']
            self.assertEqual(again.capture(index, ep)['action']['url'], url('試験A'))

    def test_next_machine_is_opened_on_the_target_day_directly(self):
        # 2026-12-22：当日の一覧→対象日の一覧→グラフと1機種3回開いていた（同じ夜に HTTP 429）。2機種目からは対象日を直接開く。
        def url(name):
            from urllib.parse import quote
            return f'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&model={quote(name)}&ps=S'

        def page(name, selected, days):
            return json.dumps({'kind': 'list', 'url': url(name), 'index_url': INDEX_URL, 'model_id': name, 'machine': name,
                               'selected_day': selected, 'hist_num': 0, 'has_graph_tab': True,
                               'days': [{'hist_num': str(i), 'day': d, 'selected': d == selected} for i, d in enumerate(days)],
                               'units': [{'rack': '101', 'games': '100', 'bb': '0', 'rb': '0', 'at_art': '0', 'my': '0'}]})
        with tempfile.TemporaryDirectory() as tmp:
            session, _, _ = self.make_session(tmp)
            ep = session.configure(True, '2026-12-21', None, 'top', False)['epoch']
            first = session.capture(json.dumps({'kind': 'index', 'url': INDEX_URL, 'index_url': INDEX_URL, 'machines': [
                {'name': n, 'model_id': n, 'url': url(n)} for n in ('試験A', '試験B', '試験C')]}), ep)
            self.assertEqual(first['action'], {'type': 'listed', 'url': url('試験A')}, '日付の並びが分かるまでは今までどおり')
            before = ['2026-12-22', '2026-12-21', '2026-12-20']
            self.assertEqual(session.capture(page('試験A', '2026-12-22', before), ep)['action'], {'type': 'select_day', 'hist_num': '1'})
            moved = session.capture(page('試験A', '2026-12-21', before), ep)
            self.assertEqual(moved['action'], {'type': 'listed', 'url': url('試験B'), 'hist_num': '1'})
            # 0時をまたいで番号が1つずれたとき：違う日のまま保存せず、日付を切り替えてから続ける。
            after = ['2026-12-23', *before]
            self.assertEqual(session.capture(page('試験B', '2026-12-22', after), ep)['action'], {'type': 'select_day', 'hist_num': '2'})
            moved = session.capture(page('試験B', '2026-12-21', after), ep)
            self.assertEqual(moved['action'], {'type': 'listed', 'url': url('試験C'), 'hist_num': '2'})

    def test_racks_of_an_unfinished_day_are_not_remembered(self):
        with tempfile.TemporaryDirectory() as tmp:
            session, _, clock = self.make_session(tmp, now='2026-12-22T22:00:00+09:00')
            session.configure(False, '2026-12-22', None, 'top', True)
            session._remember_known('試験A', [101, 102])
            self.assertEqual(session._known_racks(), {}, '確定前は台数が増えうる')
            clock[0] = datetime.fromisoformat('2026-12-22T23:40:00+09:00')
            session._remember_known('試験A', [101, 102])
            self.assertEqual(session._known_racks(), {'試験A': {101, 102}})

    def test_absent_racks_from_both_sites_are_counted_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            session, _, _ = self.make_session(tmp)
            session.configure(True, '2026-12-21', None, 'top', False)
            site777_absent.remember(tmp, '2026-12-21', '120010', 'マイジャグラーV', [1323, 1325])
            session._remember_absent('マイジャグラーV', 'マイジャグラーV', [1323, 1325])
            self.assertEqual(site777_absent.summary(tmp), {'2026-12-21': {'machines': 1, 'racks': 2}})
            session._remember_absent('試験A', '試験A', [1401])
            self.assertEqual(site777_absent.summary(tmp), {'2026-12-21': {'machines': 2, 'racks': 3}})

    def test_event_candidates_read_low_racks_and_open_windows(self):
        import event_candidates as ec
        import daidata_session
        with tempfile.TemporaryDirectory() as tmp:
            session, _, clock = self.make_session(tmp)
            session.configure(True, '2026-12-21', None, 'top', False)
            session._remember_low('試験ｼﾞｬｸﾞﾗｰ', [103], clock[0])
            other = Path(tmp) / 'site777-staging'
            other.mkdir()
            (other / '2026-12-21-low.json').write_text('{"76543":[201]}', encoding='utf-8')
            low = ec.load_source_data(tmp)['low_racks_by_day']
            self.assertEqual(low, {'2026-12-21': {'76543': [201], '試験ｼﾞｬｸﾞﾗｰ': [103]}})
            # 保存名がサイトの表記と違っても、控えの台を同じ機種に数える
            rows = [{'day': '2026-12-21', 'rack': 101, 'machine': '保存名', 'source_site': 'daidata',
                     'source_url': 'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&model=%E8%A9%A6%E9%A8%93%EF%BD%BC%EF%BE%9E%EF%BD%AC%EF%BD%B8%EF%BE%9E%EF%BE%97%EF%BD%B0&ps=S&tab=graph'}]
            floor = ec._reconstruct_pscube_floor(rows, low, '2026-12-21')
            self.assertEqual(floor[103], floor[101])
            self.assertNotIn('pscube', ec.open_capture_sources(tmp))
            with patch.object(daidata_session, 'open_windows', return_value={'w1': {}}):
                self.assertIn('pscube', ec.open_capture_sources(tmp))

    def test_skip_graph_limit_and_partial_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            session, _, _ = self.make_session(tmp)
            st = session.configure(True, '2026-12-21', None, 'top', False)
            ep = st['epoch']
            # 機種一覧を先に登録しておく
            session.capture(json.dumps({
                'kind': 'index', 'url': INDEX_URL, 'index_url': INDEX_URL,
                'machines': [{'name': '試験A', 'model_id': '試験A', 'count': 2, 'url': LIST_A}],
            }), ep)
            units = [
                {'rack': '101', 'games': '3000', 'bb': '10', 'rb': '8', 'at_art': '0', 'my': '900'},
                {'rack': '102', 'games': '2500', 'bb': '8', 'rb': '5', 'at_art': '0', 'my': '700'},
            ]
            # 1台だけ途中保存 -> もう1台を skip_graph -> 完了
            res = session.capture(json.dumps({
                'kind': 'graphs', 'url': GRAPH_A_D1, 'index_url': INDEX_URL,
                'model_id': '試験A', 'machine': '試験A', 'selected_day': '2026-12-21',
                'hist_num': 1, 'count': 2, 'graph_racks': [101, 102],
                'units': units, 'deferred_graphs': True,
            }), ep)
            self.assertEqual(res['wanted_racks'], [101, 102])
            staged = session.capture(json.dumps({
                'kind': 'graphs', 'url': GRAPH_A_D1, 'index_url': INDEX_URL,
                'model_id': '試験A', 'machine': '試験A', 'selected_day': '2026-12-21',
                'hist_num': 1, 'count': 2, 'graph_racks': [101, 102],
                'units': units, 'partial_graphs': True,
                'graphs': [{'rack': 101, 'svg': SVG_OK}],
            }), ep)
            self.assertTrue(staged['partial_saved'])
            skipped = session.skip_graph(102, ep)
            self.assertTrue(skipped['ok'])
            # 2台のうち上限1台を超えた追加スキップは拒否
            self.assertFalse(session.skip_graph(101, ep)['ok'])
            done = session.capture(json.dumps({
                'kind': 'graphs', 'url': GRAPH_A_D1, 'index_url': INDEX_URL,
                'model_id': '試験A', 'machine': '試験A', 'selected_day': '2026-12-21',
                'hist_num': 1, 'count': 2, 'graph_racks': [101, 102],
                'units': units, 'deferred_graphs': True,
            }), ep)
            self.assertTrue(done['complete'])

    def test_auto_resume_and_forward_validation_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            session, _, clock = self.make_session(tmp)
            session._window = SimpleNamespace(get_current_url=lambda: LIST_A_D1)
            session.configure(True, '2026-12-21', None, 'top', False)
            session._navigation_done(False, status=503, error='service unavailable')
            self.assertIsNotNone(session.state()['resume_at'])
            session._resume_at = ds.monotonic() - 1
            url = session._resume_if_due()
            self.assertEqual(url, LIST_A_D1)
            self.assertTrue(session.state()['enabled'])

            # forward_validation の台データオンライン判定
            self.assertEqual(fv.window_source('台データオンライン'), 'pscube')
            morning = datetime.fromisoformat('2026-12-22T01:30:00+09:00')
            msg = '指定日（12/21）の取り込みが完了しました。'
            self.assertTrue(fv.covers_target_day('台データオンライン', msg, morning))
            self.assertIsNone(fv.decide('台データオンライン', msg, morning, [('dummy', ['echo'])]))


if __name__ == '__main__':
    unittest.main()
