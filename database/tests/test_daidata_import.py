"""台データオンライン（daidata_import）と PscubeStore・レポート・検証連携の単体試験。"""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

sys.path.insert(0, str(ROOT / 'tests'))

import daidata_import as di  # noqa: E402
from smoke_daidata_session import sample_svg, sample_week_svg  # noqa: E402
import pscube_health  # noqa: E402
from pscube_import import PscubeStore, site777_final, site777_supersedes  # noqa: E402
import pscube_report  # noqa: E402
import pscube_validation_export  # noqa: E402

SAMPLE_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0,0,370,400">'
    '<line x1="0" y1="190" x2="370" y2="190" stroke="#808080"/>'
    '<path d="M0,190 L90,170 L185,220 L370,135" fill="none" stroke="#ff0000"/>'
    '</svg>'
)
NOW = datetime.fromisoformat('2026-12-22T01:30:00+09:00')
LIST_URL = 'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&hist_num=1&model=%E8%A9%A6%E9%A8%93%E6%A9%9F&ps=S'
GRAPH_URL = LIST_URL + '&tab=graph'


class DaidataImportTest(unittest.TestCase):
    def sample_backup(self, *, captured=NOW, machine='試験機', games=3000, svg=SAMPLE_SVG):
        table = {'url': GRAPH_URL, 'machine': machine, 'count': 2, 'hist_num': 1}
        rows = [
            {'rack': 101, 'games': games, 'bb': 10, 'rb': 8, 'at_art': None, 'my': 900},
            {'rack': 102, 'games': 2600, 'bb': 8, 'rb': 6, 'at_art': 0, 'my': 1100},
        ]
        curve, sg = di.parse_svg_graph(svg)
        graphs = {101: {'graph': curve, 'source_graph': sg}, 102: {'graph': curve, 'source_graph': sg}}
        return di.make_backup(table, rows, graphs, '2026-12-21', machine, now=captured)

    def test_source_url_and_same_page_normalization(self):
        a = 'https://daidata.goraggio.com/101200/unit_list?ps=S&model=%E8%A9%A6%E9%A8%93%E6%A9%9F&ballPrice=20.00&hist_num=1&tab=list#top'
        b = 'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&hist_num=1&model=試験機&ps=S'
        self.assertTrue(di.same_page(a, b))
        self.assertEqual(di.page_kind(a), 'list')
        self.assertEqual(di.page_kind(GRAPH_URL), 'graphs')
        self.assertEqual(
            di.source_url('https://daidata.goraggio.com/101200/list?ps=S&mode=psModelNameSearch&ballPrice=20.00', 'index'),
            'https://daidata.goraggio.com/101200/list?ballPrice=20.00&mode=psModelNameSearch&ps=S',
        )
        for bad in (
            'https://daidata.goraggio.com/999999/unit_list?ballPrice=20.00&model=A&ps=S',
            'https://daidata.goraggio.com/101200/unit_list?ballPrice=5.00&model=A&ps=S',
            'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&model=A&ps=P',
            'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&model=A&ps=S&tab=smallGraph',
            'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&model=A&ps=S&hist_num=8',
            'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&model=A&model=B&ps=S',
            'https://example.com/101200/unit_list?ballPrice=20.00&model=A&ps=S',
        ):
            with self.assertRaises(ValueError, msg=bad):
                di.source_url(bad)

    def test_parse_svg_graph_valid_and_invalid_cases(self):
        curve, sg = di.parse_svg_graph(SAMPLE_SVG)
        self.assertEqual(sg['format'], 'daidata-svg-v1')
        self.assertEqual((sg['width'], sg['height']), (370, 400))
        self.assertEqual(curve['kind'], 'daily')
        self.assertEqual(curve['zero_y'], 190.0)
        self.assertEqual(curve['points'], [[0.0, 190.0], [90.0, 170.0], [185.0, 220.0], [370.0, 135.0]])

        # viewBox 違い・ゼロ線なし・ゼロ線複数 -> zero_line_unknown
        for bad_svg in (
            '<svg viewBox="0,0,340,400"><line x1="0" y1="190" x2="340" y2="190" stroke="#808080"/><path d="M0,190 L10,180"/></svg>',
            '<svg viewBox="0,0,370,400"><path d="M0,190 L10,180"/></svg>',
            '<svg viewBox="0,0,370,400"><line x1="0" y1="190" x2="370" y2="190" stroke="#808080"/><line x1="0" y1="200" x2="370" y2="200" stroke="#808080"/><path d="M0,190 L10,180"/></svg>',
        ):
            c, s = di.parse_svg_graph(bad_svg)
            self.assertIsNone(c)
            self.assertEqual(s['error'], 'zero_line_unknown')

        # 曲線複数・x逆行・範囲外・1点のみ・壊れたXML -> curve_unknown
        for bad_svg in (
            '<svg viewBox="0,0,370,400"><line x1="0" y1="190" x2="370" y2="190" stroke="#808080"/><path d="M0,190 L10,180"/><path d="M0,190 L20,170"/></svg>',
            '<svg viewBox="0,0,370,400"><line x1="0" y1="190" x2="370" y2="190" stroke="#808080"/><path d="M50,190 L40,180"/></svg>',
            '<svg viewBox="0,0,370,400"><line x1="0" y1="190" x2="370" y2="190" stroke="#808080"/><path d="M0,190 L380,180"/></svg>',
            '<svg viewBox="0,0,370,400"><line x1="0" y1="190" x2="370" y2="190" stroke="#808080"/><path d="M0,190"/></svg>',
            '<svg><broken',
        ):
            c, s = di.parse_svg_graph(bad_svg)
            self.assertIsNone(c)
            self.assertEqual(s['error'], 'curve_unknown')

    def test_unit_records_and_graph_records(self):
        payload = {
            'kind': 'list',
            'url': LIST_URL,
            'selected_day': '2026-12-21',
            'model_id': '試験機',
            'machine': '試験機',
            'units': [
                {'rack': '1001', 'games': '3,210', 'bb': '12', 'rb': '9', 'at_art': '--', 'my': '1,540'},
                {'rack': '1002', 'games': '-', 'bb': '-', 'rb': '-', 'at_art': '-', 'my': '-'},
            ],
        }
        absent = []
        rows = di.unit_records(payload, '2026-12-21', absent=absent)
        self.assertEqual(rows, [{'rack': 1001, 'games': 3210, 'bb': 12, 'rb': 9, 'at_art': None, 'my': 1540}])
        self.assertEqual(absent, [1002])

        # 日付違い・数値不正は拒否
        with self.assertRaises(ValueError):
            di.unit_records(payload, '2026-12-20')
        bad_payload = {**payload, 'units': [{'rack': '1001', 'games': 'abc', 'bb': '1', 'rb': '1', 'at_art': '0', 'my': '0'}]}
        with self.assertRaises(ValueError):
            di.unit_records(bad_payload, '2026-12-21', absent=[])

        g_payload = {
            'url': GRAPH_URL,
            'selected_day': '2026-12-21',
            'model_id': '試験機',
            'graphs': [
                {'rack': 1001, 'svg': SAMPLE_SVG},
            ],
        }
        graphs = di.graph_records(g_payload, '2026-12-21', '試験機', {1001})
        self.assertIsNotNone(graphs[1001]['graph'])
        # 中身の無いグラフを、読み込み直し・上限を通さずにグラフ不明として通さない（2026-12-22）
        g_payload['graphs'].append({'rack': 1003, 'svg': None, 'empty': True})
        with self.assertRaises(ValueError):
            di.graph_records(g_payload, '2026-12-21', '試験機', {1001, 1003})
        self.assertEqual(di.missing_graph()['source_graph']['missing'], 'svg_not_loaded')

    def test_today_tab_sends_empty_hist_num(self):
        # 当日の台一覧の「グラフ表示」は hist_num= （空）で送られる。拒否すると自動取り込みが最初の機種で止まる。
        today = GRAPH_URL.replace('hist_num=1&', '')
        empty = GRAPH_URL.replace('hist_num=1&', 'hist_num=&')
        self.assertEqual(di.source_url(empty), di.source_url(today))
        self.assertTrue(di.same_page(empty, today))
        self.assertFalse(di.same_page(empty, GRAPH_URL))
        self.assertEqual(di.page_kind(empty), 'graphs')

    def test_svg_hash_ignores_ids_that_change_on_every_view(self):
        a, b, other = sample_svg(1001, 'a1b2'), sample_svg(1001, 'ffff'), sample_svg(1002, 'a1b2')
        self.assertNotEqual(a, b)
        sha = [di.parse_svg_graph(s)[1]['svg_sha256'] for s in (a, b, other)]
        self.assertEqual(sha[0], sha[1])
        self.assertNotEqual(sha[0], sha[2])

    def test_net_estimate_from_day_and_week_graphs(self):
        row = {'rack': 1001, 'games': 3000, 'bb': 10, 'rb': 8, 'at_art': 0, 'my': 900}
        payload = {'url': GRAPH_URL, 'selected_day': '2026-12-21', 'model_id': '試験機',
                   'graphs': [{'rack': 1001, 'svg': sample_svg(1001), 'week_svg': sample_week_svg(1001)}]}
        table = {'url': GRAPH_URL, 'machine': '試験ジャグラー', 'count': 1, 'hist_num': 1}

        def record(p, r=row):
            graphs = json.loads(json.dumps(di.graph_records(p, '2026-12-21', '試験機', {1001})))   # 途中保存と同じ往復
            backup = di.make_backup(table, [r], {int(k): v for k, v in graphs.items()}, '2026-12-21', '試験ジャグラー', now=NOW)
            self.assertNotIn('net_curves', backup['records'][0])
            di.validate_record(backup['records'][0])
            return backup['records'][0]

        rec = record(payload)
        self.assertEqual(rec['net_estimate'], {'value': 556, 'sure': True, 'method': 'daidata-graph-v1'})
        self.assertIsNone(rec['net_medals'])
        self.assertEqual(pscube_report.net_text(rec), '推定 +556')
        with tempfile.TemporaryDirectory() as tmp:
            store = PscubeStore(Path(tmp) / 'p.sqlite3')
            try:
                backup = di.make_backup(table, [row], di.graph_records(payload, '2026-12-21', '試験機', {1001}),
                                        '2026-12-21', '試験ジャグラー', now=NOW)
                store.import_backup(backup)
                self.assertEqual(store.export_payload('backup')['records'][0]['net_estimate']['value'], 556)
            finally:
                store.close()
        # 根拠がそろわないときは付けない：7日間が無い・対象日の列が無い・線が合わない・目盛りの位置が違う
        week = payload['graphs'][0]['week_svg']
        for bad in (None, sample_week_svg(1001, '2026-12-01'), sample_week_svg(1005),
                    week.replace('y1="165"', 'y1="160"').replace('y2="165"', 'y2="160"')):
            p = {**payload, 'graphs': [{**payload['graphs'][0], 'week_svg': bad}]}
            self.assertNotIn('net_estimate', record(p), str(bad)[:80])
        # 谷から山までが最大持ち玉を超える縮尺は選ばない（表と矛盾する値を付けない）
        self.assertNotIn('net_estimate', record(payload, {**row, 'my': 100}))

    def test_validate_record_rejects_invalid_fields(self):
        backup = self.sample_backup()
        for rec in backup['records']:
            di.validate_record(rec)
        for patch in (
            {'net_medals': 0},
            {'net_estimate': {'value': 100, 'sure': True, 'method': 'anaslo-graph-v1'}},
            {'source_day_label': '2026-12-20'},
            {'rate': '5'},
            {'source_captured_at': '2026-12-20T23:59:59+09:00'},
            {'source_captured_at': '2027-01-05T00:00:00+09:00'},
            {'source_url': LIST_URL},
            {'source_graph': {'format': 'daidata-svg-v1', 'width': 260, 'height': 400, 'svg_sha256': 'a' * 64}},
            {'graph': None},
        ):
            bad = {**backup['records'][0], **patch}
            with self.assertRaises(ValueError, msg=str(patch)):
                di.validate_record(bad)

    def test_store_merge_rules_and_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = PscubeStore(Path(tmp) / 'pscube.sqlite3')
            try:
                # アナスロを daidata が別表記でも置換し、後のアナスロでは戻らない
                anaslo = {
                    'format': 'pscube-viewer', 'version': 1, 'kind': 'backup', 'source': 'anaslo',
                    'machines': [{'store': 'c740601', 'rate': '20', 'machine': 'アナスロ別表記',
                                  'url': None, 'expected_count': None, 'machine_type': None, 'source_site': 'anaslo'}],
                    'records': [{
                        'store': 'c740601', 'rate': '20', 'machine': 'アナスロ別表記', 'rack': 101, 'day': '2026-12-21',
                        'games': 1000, 'bb': 1, 'rb': 1, 'at_art': 0, 'my': None,
                        'detail_url': None, 'observed_at': None, 'graph': None, 'net_medals': None,
                        'source_site': 'anaslo', 'source_url': 'https://ana-slo.com/2026-12-21-p-stationii-data/',
                        'source_sha256': 'a' * 64, 'source_machine': 'アナスロ別表記',
                    }],
                    'rack_captures': [],
                }
                store.import_backup(anaslo)
                early = self.sample_backup(captured=datetime.fromisoformat('2026-12-21T23:10:00+09:00'), games=2500)
                store.import_backup(early)
                store.import_backup(anaslo)
                exported = store.export_payload('backup')
                r101 = [r for r in exported['records'] if r['rack'] == 101]
                self.assertEqual(len(r101), 1)
                self.assertEqual(r101[0]['source_site'], 'daidata')
                self.assertEqual(r101[0]['games'], 2500)
                self.assertFalse(site777_final(r101[0]))

                # 確定前 -> 確定後（23:30以降）は上書きされ、同じSVGハッシュの簡略曲線は既存詳細点列を保持
                final = self.sample_backup(captured=datetime.fromisoformat('2026-12-21T23:35:00+09:00'), games=3500)
                final['records'][0]['graph'] = {'kind': 'daily', 'zero_y': 190.0, 'points': [[0.0, 190.0], [370.0, 135.0]]}
                self.assertTrue(site777_supersedes(r101[0], final['records'][0]))
                store.import_backup(final)
                after_final = [r for r in store.export_payload('backup')['records'] if r['rack'] == 101][0]
                self.assertEqual(after_final['games'], 3500)
                self.assertEqual(len(after_final['graph']['points']), 4)

                # 確定後は新しい daidata でも上書きしない
                later = self.sample_backup(captured=datetime.fromisoformat('2026-12-22T08:00:00+09:00'), games=4000)
                store.import_backup(later)
                kept = [r for r in store.export_payload('backup')['records'] if r['rack'] == 101][0]
                self.assertEqual(kept['games'], 3500)

                # health・report の出典ラベル
                self.assertEqual(pscube_health.net_capture_label(kept), '出典に差枚なし')
                self.assertTrue(pscube_report.has_external_day(Path(tmp) / 'pscube.sqlite3', '2026-12-21'))

                # P's CUBE 正規記録は別表記でも daidata を置き換え、再復元でも戻らない
                native = {
                    'format': 'pscube-viewer', 'version': 1, 'kind': 'backup', 'source': 'pc',
                    'machines': [{'store': 'c740601', 'rate': '20', 'machine': '正規表記',
                                  'url': 'https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c740601/cgi-bin/nc-v05-011.php?cd_ps=2&bai=20',
                                  'expected_count': 2, 'machine_type': None}],
                    'records': [{
                        'store': 'c740601', 'rate': '20', 'machine': '正規表記', 'rack': 101, 'day': '2026-12-21',
                        'games': 3600, 'bb': 12, 'rb': 9, 'at_art': 0, 'my': 1400, 'net_medals': 500,
                        'observed_at': '2026-12-21T23:50:00+09:00',
                        'detail_url': 'https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c740601/cgi-bin/nc-v06-001.php?cd_dai=101#20261221',
                        'graph': None,
                    }],
                    'rack_captures': [],
                }
                store.import_backup(native)
                store.import_backup(final)
                now_rows = [r for r in store.export_payload('backup')['records'] if r['rack'] == 101]
                self.assertEqual(len(now_rows), 1)
                self.assertIsNone(now_rows[0].get('source_site'))
                self.assertEqual(now_rows[0]['net_medals'], 500)
            finally:
                store.close()

    def test_validation_export_counts_preliminary_daidata(self):
        with tempfile.TemporaryDirectory() as tmp:
            pred = {
                'kind': 'prospective',
                'study_sha256': 's' * 64,
                'target': '2026-12-22',
                'input_day': '2026-12-21',
                'created_at': '2026-12-22T08:00:00+09:00',
                'groups': [],
                'input_snapshot': {
                    'records': [
                        {'day': '2026-12-21', 'source_site': 'daidata', 'source_captured_at': '2026-12-21T23:20:00+09:00'},
                        {'day': '2026-12-21', 'source_site': 'daidata', 'source_captured_at': '2026-12-21T23:35:00+09:00'},
                    ],
                },
            }
            encoded = json.dumps(pred, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
            path = Path(tmp) / '2026-12-22.json'
            path.write_text(json.dumps({'payload': pred, 'sha256': hashlib.sha256(encoded).hexdigest()}), encoding='utf-8')
            projected = pscube_validation_export.project_prediction(path, 's' * 64)
            self.assertEqual(projected['preliminary'], 1)


if __name__ == '__main__':
    unittest.main()
