"""ベガスベガス名掛丁店（vegasmobile.pt.teramoba2.com/hl-117）対応の回帰試験。"""
from __future__ import annotations

import ast
import copy
import json
import sqlite3
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import browser_import as bi
import collector
import core
import daily_learning_fixed
import daily_learning_runtime
import event_learning
import meruhen_bulk
import sync_health

VEGAS_HOST = 'vegasmobile.pt.teramoba2.com'
VEGAS_ROOT = f'https://{VEGAS_HOST}/hl-117'


class LearnedKindMixin:
    """ベガスの区分の値は窓ごとに覚える（固定でない）。試験では実サイトで見た 'U' を覚えた状態にする。"""

    def setUp(self):
        super().setUp()
        collector.LEARNED_KIND_CODES.clear()
        self.assertTrue(collector.learn_kind_code('vegasnakakecho', 'U'))
        self.addCleanup(collector.LEARNED_KIND_CODES.clear)
        self.addCleanup(collector.os.environ.pop, collector.LEARNED_KIND_ENV, None)


def _app_functions(names, namespace):
    tree = ast.parse((Path(bi.__file__).parent / 'app.py').read_text(encoding='utf-8'))
    nodes = [copy.deepcopy(node) for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name in names]

    class Scope(ast.NodeTransformer):
        def visit_Nonlocal(self, node):
            return ast.copy_location(ast.Global(node.names), node)

    module = ast.fix_missing_locations(Scope().visit(ast.Module(body=nodes, type_ignores=[])))
    exec(compile(module, 'app.py（模擬Tk試験）', 'exec'), namespace)


class VegasStoreConfigTests(LearnedKindMixin, unittest.TestCase):
    def test_store_metadata_and_viewer_file_are_registered(self):
        self.assertEqual(core.STORE_NAMES['vegasnakakecho'], 'ベガスベガス名掛丁店')
        self.assertEqual(core.SHORT_STORE_NAMES['vegasnakakecho'], 'ベガス名掛丁')
        self.assertEqual(core.STORE_SITES['vegasnakakecho'], {
            'host': VEGAS_HOST,
            'path': 'hl-117',
            'kind_code': None,
            'kind_label': '1000円46枚スロット',
        })
        self.assertEqual(core.VIEWER_STORE_FILE_NAMES['vegasnakakecho'], 'database-viewer-vegasnakakecho.json')
        self.assertEqual(bi.BROWSER_URLS['vegasnakakecho'], f'{VEGAS_ROOT}/rack_info')
        self.assertEqual(bi.machine_list_page('vegasnakakecho'), f'{VEGAS_ROOT}/rack_info_kt/?kind_code=U')
        self.assertEqual(
            bi.machine_list_url('vegasnakakecho', '2026-12-10'),
            f'{VEGAS_ROOT}/rack_info_kt/?kind_code=U#database_next_machine=1&database_day=2026-12-10',
        )

    def test_kind_code_is_learned_per_window(self):
        # 実サイトでは 23:41〜23:54 は U、押し直すと C だった（2026-12-10）。固定値を持たず、覚えた値を使う。
        collector.LEARNED_KIND_CODES.clear()
        self.assertIsNone(collector.store_kind_code('vegasnakakecho'))
        self.assertIsNone(bi.machine_list_page('vegasnakakecho'))
        self.assertEqual(bi.machine_list_url('vegasnakakecho', '2026-12-10'), f'{VEGAS_ROOT}/rack_info')
        self.assertEqual(bi.page_kind(f'{VEGAS_ROOT}/rack_info_kt/?kind_code=C', 'vegasnakakecho'), 'store_page')
        # 長町南・幸町は固定の 21 のまま、覚えない
        self.assertFalse(collector.learn_kind_code('nagamachiminami', 'C'))
        self.assertEqual(collector.store_kind_code('nagamachiminami'), '21')
        for bad in ('', 'C&x=1', '../a', 'ABCDEFGHI', None, 21):
            self.assertFalse(collector.learn_kind_code('vegasnakakecho', bad), bad)
        self.assertTrue(collector.learn_kind_code('vegasnakakecho', 'C'))
        self.assertEqual(bi.page_kind(f'{VEGAS_ROOT}/rack_info_kt/?kind_code=C', 'vegasnakakecho'), 'list')
        self.assertEqual(bi.page_kind(f'{VEGAS_ROOT}/rack_info_kt/?kind_code=U', 'vegasnakakecho'), 'store_page')
        # 保存処理（子のプロセス）へ環境変数で引き継ぐ
        self.assertEqual(json.loads(collector.os.environ[collector.LEARNED_KIND_ENV]), {'vegasnakakecho': 'C'})
        collector.LEARNED_KIND_CODES.clear()
        collector.load_learned_kinds_from_env()
        self.assertEqual(collector.store_kind_code('vegasnakakecho'), 'C')
        with mock.patch.dict(collector.os.environ, {collector.LEARNED_KIND_ENV: json.dumps(
                {'vegasnakakecho': 'C&x', 'nagamachiminami': 'C'})}):
            collector.LEARNED_KIND_CODES.clear()
            collector.load_learned_kinds_from_env()
            self.assertEqual(collector.LEARNED_KIND_CODES, {})
        collector.learn_kind_code('vegasnakakecho', 'C')
        collector.forget_kind_code('vegasnakakecho')
        self.assertIsNone(collector.store_kind_code('vegasnakakecho'))
        self.assertEqual(json.loads(collector.os.environ[collector.LEARNED_KIND_ENV]), {})

    def test_learn_kind_only_after_clicking_target_category(self):
        collector.LEARNED_KIND_CODES.clear()

        class FakeWindow:
            def __init__(self, mark):
                self.mark = mark

            def evaluate_js(self, script):
                value, self.mark = self.mark, None
                return value

        now = bi.wall_clock() * 1000
        mark = json.dumps({'store': 'vegasnakakecho', 'at': now})
        list_url = f'{VEGAS_ROOT}/rack_info_kt?kind_code=C'
        # 印が無い（別の区分を押した・直接開いた）・古い・別の店の印なら覚えない
        self.assertFalse(bi.learn_kind_from_page(FakeWindow(None), list_url))
        self.assertFalse(bi.learn_kind_from_page(
            FakeWindow(json.dumps({'store': 'vegasnakakecho', 'at': now - 60000})), list_url))
        self.assertFalse(bi.learn_kind_from_page(
            FakeWindow(json.dumps({'store': 'nagamachiminami', 'at': now})), list_url))
        self.assertIsNone(collector.store_kind_code('vegasnakakecho'))
        # 店のトップや機種の表では覚えない。長町南の一覧は固定の店なので覚えない
        self.assertFalse(bi.learn_kind_from_page(FakeWindow(mark), f'{VEGAS_ROOT}/rack_info'))
        self.assertFalse(bi.learn_kind_from_page(
            FakeWindow(mark), 'https://meruhenworld.pt.teramoba2.com/nagamachiminami/rack_info_kt/?kind_code=21'))
        # 押した直後に開いた一覧の値を覚える
        self.assertTrue(bi.learn_kind_from_page(FakeWindow(mark), list_url))
        self.assertEqual(collector.store_kind_code('vegasnakakecho'), 'C')
        self.assertEqual(bi.machine_list_page('vegasnakakecho'), f'{VEGAS_ROOT}/rack_info_kt/?kind_code=C')

    def test_kind_mark_is_used_once_and_tied_to_the_clicked_link(self):
        # 2026-12-11 レビュー#4：残った印で、あとから開いた別の区分（20円スロットなど）を覚えない。
        class Session:
            """表示中のタブの sessionStorage の代わり。読んだら消える。"""
            def __init__(self, mark):
                self.mark, self.reads = mark, 0

            def evaluate_js(self, script):
                self.reads += 1
                value, self.mark = self.mark, None
                return value

        collector.forget_kind_code('vegasnakakecho')  # この試験はまだ何も覚えていない窓から始める
        now = bi.wall_clock() * 1000
        def mark(href=''):
            return json.dumps({'store': 'vegasnakakecho', 'at': now, 'href': href})
        # 押したあと一覧でないページ（お知らせ・店のトップ）を開いたら、その時点で印は使い切る
        tab = Session(mark())
        self.assertFalse(bi.learn_kind_from_page(tab, f'{VEGAS_ROOT}/notice'))
        self.assertEqual(tab.reads, 1)
        self.assertFalse(bi.learn_kind_from_page(tab, f'{VEGAS_ROOT}/rack_info_kt/?kind_code=5'))
        self.assertIsNone(collector.store_kind_code('vegasnakakecho'))
        # 押したリンクの区分と、開いた一覧の区分が違えば覚えない
        self.assertFalse(bi.learn_kind_from_page(
            Session(mark(f'{VEGAS_ROOT}/rack_info_kt/?kind_code=U')), f'{VEGAS_ROOT}/rack_info_kt/?kind_code=5'))
        self.assertIsNone(collector.store_kind_code('vegasnakakecho'))
        # リンク先が一覧でない（JS で移る）ときは、押した直後に開いた一覧を覚える
        self.assertTrue(bi.learn_kind_from_page(
            Session(mark('javascript:void(0)')), f'{VEGAS_ROOT}/rack_info_kt/?kind_code=C'))
        self.assertEqual(collector.store_kind_code('vegasnakakecho'), 'C')
        # 押したリンクと同じ区分なら覚える
        self.assertTrue(bi.learn_kind_from_page(
            Session(mark(f'{VEGAS_ROOT}/rack_info_kt/?kind_code=U')), f'{VEGAS_ROOT}/rack_info_kt/?kind_code=U'))
        self.assertEqual(collector.store_kind_code('vegasnakakecho'), 'U')
        # ほかの店のページでは印を読まない（その店の印を消さない）
        other = Session(mark())
        self.assertFalse(bi.learn_kind_from_page(
            other, 'https://meruhenworld.pt.teramoba2.com/nagamachiminami/rack_info_kt/?kind_code=21'))
        self.assertEqual(other.reads, 0)

    def test_overlay_marks_only_the_target_category_click(self):
        js = bi.OVERLAY_JS
        self.assertIn("__databaseKindClick", js)
        self.assertIn('window.__databaseOpenKind', js)
        self.assertIn(json.dumps({'kind_label': '1000円46枚スロット'})[1:-1], bi.DETECT_STORE_JS)

    def test_vegas_has_no_excluded_or_hidden_machines(self):
        for name in ('マイジャグラーV', 'ｼﾞｬｸﾞﾗｰ', '沖ドキ！GOLD', 'オキドキ', 'ブラックボード', '聖闘士星矢 海皇覚醒'):
            self.assertFalse(core.is_excluded_machine('vegasnakakecho', name), name)
            self.assertFalse(core.is_hidden_machine('vegasnakakecho', name), name)

    def test_ongoing_learning_stores_remain_unchanged(self):
        expected = ('nagamachiminami', 'saiwaichou', 'pscube:c740601:20')
        self.assertEqual(daily_learning_fixed.STORES, expected)
        self.assertEqual(event_learning.STORES, expected)
        # 2026-12-11 利用者「今日からはじめていって」で日次学習だけ名掛丁を4店目に加えた（最初の3店はそのまま）。
        self.assertEqual(daily_learning_runtime.FIRST_STORES, expected)
        self.assertEqual(daily_learning_runtime.STORES, expected + ('vegasnakakecho',))

    def test_sync_health_displays_vegas_short_name(self):
        lines = sync_health.sync_status_lines({
            'version': 1,
            'writes': [{
                'source': 'pc',
                'at': '2026-12-10T01:00:00+09:00',
                'drive_at': '2026-12-10T01:01:00+09:00',
                'stores': [{'store': 'vegasnakakecho', 'day': '2026-12-09', 'count': 294}],
            }],
            'processed_at': '2026-12-10T01:05:00+09:00',
        })
        self.assertTrue(any('ベガス名掛丁 2026-12-09・294台' in line for line in lines), lines)


class VegasUrlAndExtractionTests(LearnedKindMixin, unittest.TestCase):
    def test_allowed_url_and_collector_validation(self):
        list_url = f'{VEGAS_ROOT}/standlist_slot?kind_code=U&machine_name=L%25E5%258C%2597%25E6%2596%2597%25E3%2581%25AE%25E6%258B%25B3'
        self.assertTrue(bi.is_allowed_url(f'{VEGAS_ROOT}/rack_info'))
        self.assertTrue(bi.is_allowed_url(f'{VEGAS_ROOT}/rack_info_kt/?kind_code=U'))
        self.assertTrue(bi.is_allowed_url(list_url))
        self.assertTrue(bi.is_allowed_url(f'{VEGAS_ROOT}/standgraph/?rack_no=348&target_date=2026-12-09'))

        # ホストとパスの組み合わせ違い・他店舗・httpは拒否
        self.assertFalse(bi.is_allowed_url('https://meruhenworld.pt.teramoba2.com/hl-117/rack_info'))
        self.assertFalse(bi.is_allowed_url(f'https://{VEGAS_HOST}/nagamachiminami/rack_info'))
        self.assertFalse(bi.is_allowed_url(f'https://{VEGAS_HOST}/hl-999/rack_info'))
        self.assertFalse(bi.is_allowed_url(f'http://{VEGAS_HOST}/hl-117/rack_info'))

        self.assertEqual(collector.check_url(list_url), 'L北斗の拳')
        self.assertEqual(collector.store_from_url(list_url), 'vegasnakakecho')
        with self.assertRaises(ValueError):
            collector.check_url(list_url.replace('kind_code=U', 'kind_code=5'))
        # 実サイトの1000円46枚スロットは kind_code=U。21 では一覧が空になるので取り込まない（2026-12-10 実機で確認）。
        with self.assertRaises(ValueError):
            collector.check_url(list_url.replace('kind_code=U', 'kind_code=21'))

    def test_page_mismatch_and_page_kind_and_empty_link(self):
        list_url = f'{VEGAS_ROOT}/standlist_slot/?kind_code=U&machine_name=L%25E5%258C%2597%25E6%2596%2597&target_date=2026-12-09'
        graph_url = f'{VEGAS_ROOT}/standgraph/?rack_no=348&target_date=2026-12-09'
        self.assertIsNone(bi.page_mismatch(list_url, dict(store='vegasnakakecho', target_date='2026-12-09')))
        self.assertIsNotNone(bi.page_mismatch(list_url, dict(store='saiwaichou', target_date='2026-12-09')))
        self.assertIsNone(bi.page_mismatch(graph_url, dict(store='vegasnakakecho', day='2026-12-09', rack=348)))
        self.assertIsNotNone(bi.page_mismatch(graph_url, dict(store='vegasnakakecho', day='2026-12-09', rack=349)))

        self.assertEqual(bi.page_kind(f'{VEGAS_ROOT}/rack_info', 'vegasnakakecho'), 'store_page')
        self.assertEqual(bi.page_kind(f'{VEGAS_ROOT}/rack_info_kt/?kind_code=U', 'vegasnakakecho'), 'list')
        self.assertEqual(bi.page_kind(f'{VEGAS_ROOT}/rack_info_kt/?kind_code=21', 'vegasnakakecho'), 'store_page')
        self.assertEqual(bi.page_kind(list_url, 'vegasnakakecho'), 'capture')
        self.assertEqual(bi.page_kind(graph_url, 'vegasnakakecho'), 'capture')
        self.assertEqual(bi.page_kind(bi.BROWSER_URLS['nagamachiminami'], 'vegasnakakecho'), 'other_store')
        self.assertEqual(bi.page_kind(f'{VEGAS_ROOT}/rack_info', 'nagamachiminami'), 'other_store')
        self.assertEqual(bi.page_kind('https://example.com/hl-117/rack_info', 'vegasnakakecho'), 'outside')

        # 末尾スラッシュ違い・クエリ順違いを同じ空表リンクとみなす
        a = bi.empty_table_link(f'{VEGAS_ROOT}/standlist_slot/?kind_code=U&machine_name=A&target_date=2026-12-09', 'vegasnakakecho', '2026-12-09')
        b = bi.empty_table_link(f'{VEGAS_ROOT}/standlist_slot?target_date=2026-12-09&machine_name=A&kind_code=U', 'vegasnakakecho', '2026-12-09')
        self.assertIsNotNone(a)
        self.assertEqual(a, b)
        self.assertIsNone(bi.empty_table_link(f'{VEGAS_ROOT}/standlist_slot?kind_code=U&machine_name=A', 'nagamachiminami', '2026-12-09'))

    def test_table_and_graph_roundtrip_and_viewer_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            db = core.Store(data_dir / 'database.sqlite3')
            try:
                day = '2026-12-09'
                detail = f'{VEGAS_ROOT}/standgraph/?rack_no=348&target_date={day}'
                # 最大持玉なし（6列）でも通り、グラフで最大持玉が補完される
                payload = dict(
                    store='vegasnakakecho',
                    kind_code='U',
                    machine='マイジャグラーV',
                    target_date=day,
                    source_url=f'{VEGAS_ROOT}/standlist_slot?kind_code=U&machine_name=M',
                    matrix=[collector.HEADERS_NO_MAX_HOLD, ['348', '25', '20', '6500', '1/144', '120']],
                    links=[detail],
                    updated_display='更新日時 2026/12/09 23:45',
                )
                rows, resolved_day, machine = bi.build_table_rows(payload)
                self.assertEqual(resolved_day, day)
                self.assertEqual(machine, 'マイジャグラーV')
                self.assertEqual(rows[0]['store'], 'vegasnakakecho')
                self.assertIsNone(rows[0]['max_hold'])
                self.assertEqual(rows[0]['kind_code'], 21)  # 記録は他店と同じ 21（1000円46枚）で残す
                # 実サイトの表（2026-12-10）：台番号・BB・RB・スタート・総回転数・前日最終スタート・最大持玉
                start_rows, _, _ = bi.build_table_rows(dict(
                    payload, matrix=[collector.HEADERS_START, ['348', '15', '10', '87', '6500', '120', '2,430']]))
                self.assertEqual((start_rows[0]['rack'], start_rows[0]['bb'], start_rows[0]['rb'], start_rows[0]['games'],
                                  start_rows[0]['previous_start'], start_rows[0]['max_hold']), (348, 15, 10, 6500, 120, 2430))
                self.assertIsNone(start_rows[0]['combined_display'])
                start6, _, _ = bi.build_table_rows(dict(
                    payload, matrix=[collector.HEADERS_START_NO_MAX_HOLD, ['348', '15', '10', '87', '6500', '-']]))
                self.assertEqual((start6[0]['games'], start6[0]['previous_start'], start6[0]['max_hold']), (6500, None, None))
                with self.assertRaises(ValueError):
                    bi.build_table_rows(dict(payload, matrix=[collector.HEADERS_START, ['348', '15', '10', '87', '6500', '120']]))
                self.assertIn(json.dumps(collector.HEADERS_START), bi.TABLE_EXTRACT_BODY)
                with self.assertRaises(ValueError):
                    bi.build_table_rows(dict(payload, kind_code='21'))
                db.save(rows)

                # 別店舗の台リンクは拒否する
                bad_payload = dict(payload, links=[f'https://meruhenworld.pt.teramoba2.com/nagamachiminami/standgraph/?rack_no=348&target_date={day}'])
                with self.assertRaises(ValueError):
                    bi.build_table_rows(bad_payload)

                points = [[float(i * 10), 200.5 - float(i * 4)] for i in range(15)]
                ctx = bi.build_graph_context(dict(
                    store='vegasnakakecho',
                    kind_code='U',
                    rack=348,
                    target_date=day,
                    machine='マイジャグラーV',
                    games=6500,
                    bb=25,
                    rb=20,
                    max_hold=2400,
                    baseline_y=200.5,
                    width=200,
                    height=400,
                    points=points,
                    source_url=detail,
                ), db)
                self.assertEqual(ctx['store'], 'vegasnakakecho')
                self.assertEqual(ctx['max_hold'], 2400)
                db.save([dict(rows[0], max_hold=ctx['max_hold'], graph_measurement=dict(
                    baseline_y=200.5, peak_y=144.5, trough_y=200.5, end_y=144.5, curve=points,
                ))])

                viewer_path = data_dir / 'database-viewer-vegasnakakecho.json'
                core.export_viewer(db, viewer_path, only_store='vegasnakakecho')
                doc = json.loads(viewer_path.read_text(encoding='utf-8'))
                self.assertEqual(doc['stores'], ['vegasnakakecho'])
                self.assertEqual(len(doc['records']), 1)
                self.assertEqual(doc['records'][0]['store'], 'vegasnakakecho')
                self.assertEqual(doc['records'][0]['rack'], 348)
            finally:
                db.close()

    def test_next_unimported_machine_includes_all_machines_and_no_excluded_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            db_path = data_dir / 'database.sqlite3'
            day = '2026-12-09'
            db = core.Store(db_path)
            try:
                bridge = bi._Bridge(db_path, data_dir / 'reports', __file__)
                machines = [
                    dict(name='沖ドキ！GOLD', url=f'{VEGAS_ROOT}/standlist_slot/?kind_code=U&machine_name=Oki', count=1),
                    dict(name='マイジャグラーV', url=f'{VEGAS_ROOT}/standlist_slot/?kind_code=U&machine_name=Jug', count=1),
                ]
                res = json.loads(bridge.next_unimported_machine(json.dumps(dict(
                    store='vegasnakakecho', day=day, kind_code='U', machines=machines, auto=False,
                ))))
                self.assertEqual(res['machine'], '沖ドキ！GOLD')

                # 2機種とも保存済みになると対象外注記なしの完了文になる
                for m, rack in (('沖ドキ！GOLD', 101), ('マイジャグラーV', 201)):
                    db.save([dict(
                        store='vegasnakakecho', kind_code=21, day=day, machine=m, rack=rack,
                        games=1000, bb=5, rb=5, max_hold=500,
                        graph_measurement=dict(baseline_y=200.5, peak_y=180.5, trough_y=200.5, end_y=190.5),
                    )])
                done = json.loads(bridge.next_unimported_machine(json.dumps(dict(
                    store='vegasnakakecho', day=day, kind_code='U', machines=machines, auto=False,
                ))))
                self.assertEqual(done['reason'], 'all_done')
                self.assertNotIn('対象外', done['message'])
            finally:
                db.close()


class VegasBulkLaunchTests(LearnedKindMixin, unittest.TestCase):
    def test_vegas_bulk_launches_3_windows_and_coexists_with_meruhen_6_windows(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            commands = []
            procs = []

            def fake_popen(cmd):
                commands.append(cmd)
                proc = mock.Mock()
                proc.pid = 10000 + len(commands)
                proc.poll.return_value = None
                procs.append(proc)
                return proc

            with mock.patch('meruhen_bulk_registry.process_birth', side_effect=lambda pid: f'b:{pid}'):
                launcher = meruhen_bulk.BulkLauncher(
                    data_dir,
                    lambda wid: ['py', 'browser_import.py', 'db', 'rep', wid],
                    fake_popen,
                    today=lambda: '2026-12-09',
                    clock=lambda: bi.datetime(2026, 12, 9, 23, 50),
                )
                m_started, m_skipped, m_failed = launcher.launch()
                self.assertEqual(len(m_started), 6)
                self.assertEqual(m_skipped, [])
                self.assertEqual(m_failed, [])

                v_started, v_skipped, v_failed = launcher.launch(bi.VEGAS_BULK_ORDER)
                self.assertEqual(len(v_started), 3)
                self.assertEqual(v_skipped, [])
                self.assertEqual(v_failed, [])
                self.assertEqual([w.label for w in v_started], ['ベガス名掛丁・上', 'ベガス名掛丁・下', 'ベガス名掛丁・10機種目から'])

                # ベガス3窓のpeersはベガス同士の2窓だけ（メルヘンの窓と混ざらない）
                vegas_ids = {w.window_id for w in v_started}
                for cmd in commands[6:]:
                    peers_arg = cmd[cmd.index('--peers') + 1].split(',')
                    self.assertEqual(len(peers_arg), 2)
                    self.assertTrue(set(peers_arg) < vegas_ids)

                # rows() はメルヘン6窓＋ベガス3窓の9窓すべてを返す
                self.assertEqual(len(list(launcher.rows())), 9)

                # 同じ枠をもう一度押しても重複起動しない
                v_started2, v_skipped2, v_failed2 = launcher.launch(bi.VEGAS_BULK_ORDER)
                self.assertEqual(v_started2, [])
                self.assertEqual(len(v_skipped2), 3)
                self.assertEqual(v_failed2, [])

    def test_app_open_vegas_bulk_schedules_3_slots_and_disables_both_buttons(self):
        queue = []
        root = mock.Mock()
        root.after.side_effect = lambda delay, fn: queue.append((delay, fn)) or len(queue)
        windows = [
            (types.SimpleNamespace(day='2026-12-09'), 'ベガス名掛丁・上', None),
            (types.SimpleNamespace(day='2026-12-09'), 'ベガス名掛丁・下', None),
            (types.SimpleNamespace(day='2026-12-09'), 'ベガス名掛丁・10機種目から', None),
        ]
        env = dict(
            bulk_starting=False, daily_closing=[False], closing=[False],
            bulk_button=mock.Mock(), vegas_bulk_button=mock.Mock(),
            bulk_launch_timer=[None], bulk_slots=[None], bulk_launcher=mock.Mock(), root=root,
            meruhen_bulk=meruhen_bulk, VEGAS_BULK_ORDER=bi.VEGAS_BULK_ORDER, sqlite3=sqlite3,
            watch_bulk_window=mock.Mock(), refresh_bulk_rows=mock.Mock(), tell=mock.Mock(),
        )
        received_order = []

        def launch(order):
            received_order.append(order)
            yield from windows

        env['bulk_launcher'].launch_slots.side_effect = launch
        _app_functions({'open_vegas_bulk'}, env)
        env['open_vegas_bulk']()
        self.assertEqual(received_order, [bi.VEGAS_BULK_ORDER])
        self.assertTrue(env['bulk_starting'])
        self.assertEqual(len(queue), 1)
        while queue:
            _, fn = queue.pop(0)
            fn()
        self.assertFalse(env['bulk_starting'])
        self.assertEqual(env['watch_bulk_window'].call_count, 3)
        self.assertIn(mock.call(['!disabled']), env['vegas_bulk_button'].state.call_args_list)
        self.assertIn(mock.call(['!disabled']), env['bulk_button'].state.call_args_list)



class VegasCaptureWaitTests(unittest.TestCase):
    """2026-12-11 レビュー#7・#3：名掛丁の一括窓はメルヘンの原本の窓として数え、店の分かる窓ならその店だけを待つ。"""

    def test_bulk_window_counts_as_meruhen_and_keeps_its_store(self):
        import forward_validation as fv
        tracker = fv.CaptureWindowTracker()
        self.assertEqual(fv.window_source('ベガス名掛丁・上'), 'other', '表示名だけでは分からない')
        entry = tracker.add(object(), 'ベガス名掛丁・上', bulk=True, source='meruhen', store='vegasnakakecho')
        self.assertTrue(tracker.has_open('meruhen'))
        self.assertEqual(entry['store'], 'vegasnakakecho')
        tracker.remove(entry)
        self.assertFalse(tracker.has_open('meruhen'))
        # app.py の一括窓も source と store を渡す
        text = (Path(bi.__file__).parent / 'app.py').read_text(encoding='utf-8')
        self.assertIn("source='meruhen' if bulk_window is not None else None", text)
        self.assertIn("store=getattr(bulk_window, 'store', None)", text)

    def test_registry_reports_the_stores_of_live_windows(self):
        import meruhen_bulk_registry as reg
        with tempfile.TemporaryDirectory() as tmp:
            registry = reg.BulkRegistry(tmp)
            self.assertEqual(registry.active_capture_stores(), set())
            pid = reg.os.getpid()
            with registry._transaction() as db:
                db.execute('INSERT INTO windows (window_id, store, day, direction, pid, birth) VALUES (?, ?, ?, ?, ?, ?)',
                           ('w1', 'vegasnakakecho', '2026-12-10', 'top', pid, reg.process_birth(pid)))
                db.execute('INSERT INTO windows (window_id, store, day, direction, pid, birth) VALUES (?, ?, ?, ?, ?, ?)',
                           ('w2', 'saiwaichou', '2026-12-10', 'top', pid, 'gone'))       # 終わった窓
            self.assertEqual(registry.active_capture_stores(), {'vegasnakakecho'})
            registry.mark_backup_ready('w1')                                            # 保存まで終えた窓
            self.assertEqual(registry.active_capture_stores(), set())
            with registry._transaction() as db:
                db.execute('INSERT INTO launchers VALUES (?, ?, ?)', ('t', pid, reg.process_birth(pid)))
            self.assertIsNone(registry.active_capture_stores(), '起動予約があればどの店か分からない')

    def test_app_waits_only_for_known_stores(self):
        import forward_validation as fv

        class Registry:
            live = set()
            error = None

            def active_capture_stores(self):
                if self.error:
                    raise self.error
                return self.live

        env = {'capture_tracker': fv.CaptureWindowTracker(), 'bulk_starting': False, 'sqlite3': sqlite3,
               'bulk_launcher': types.SimpleNamespace(registry=Registry()), 'DATA_DIR': Path('.'),
               'error_log': types.SimpleNamespace(record=lambda *a, **k: None),
               'capture_open': lambda source=None: False}
        _app_functions({'meruhen_held', 'open_sources'}, env)
        registry = env['bulk_launcher'].registry
        self.assertEqual(env['open_sources'](), ())
        registry.live = {'vegasnakakecho'}
        self.assertEqual(env['open_sources'](), ('vegasnakakecho',))
        registry.live = None                                    # 起動予約
        self.assertEqual(env['open_sources'](), ('meruhen',))
        registry.live, registry.error = set(), sqlite3.OperationalError('locked')
        self.assertEqual(env['open_sources'](), ('meruhen',), '台帳が読めなければ全部待つ')
        registry.error = None
        env['capture_tracker'].add(object(), 'メルヘン')       # 単独の窓は店が分からない
        self.assertEqual(env['open_sources'](), ('meruhen',))
        env['capture_tracker'] = fv.CaptureWindowTracker()
        env['capture_tracker'].add(object(), 'メルヘン（幸町・上）', bulk=True, source='meruhen', store='saiwaichou')
        registry.live = {'vegasnakakecho', 'saiwaichou'}
        self.assertEqual(env['open_sources'](), ('saiwaichou', 'vegasnakakecho'))
        registry.live = {'vegasnakakecho', 'どこか'}
        self.assertEqual(env['open_sources'](), ('meruhen',), '知らない店の窓があれば全部待つ')
        env['bulk_starting'] = True
        env['capture_tracker'] = fv.CaptureWindowTracker()
        self.assertEqual(env['open_sources'](), ('meruhen',))



class VegasKindRetryTests(LearnedKindMixin, unittest.TestCase):
    """2026-12-11 レビュー#5・#6：覚えた区分の一覧が空なら1窓で3回まで開き直す。空の表の鍵は区分の値によらない。"""

    def test_reopens_the_store_top_after_start_up_to_three_times(self):
        from test_meruhen_bulk import FakeBridge, FakeWindow, DAY

        class Window(FakeWindow):
            empty = False

            def evaluate_js(self, script):
                if '公開中の台データ情報はありません' in script:
                    return self.empty
                if '__databaseOpenKind' in script:
                    self.loads.append('区分を押す')
                    return True
                return super().evaluate_js(script)

        top = bi.BROWSER_URLS['vegasnakakecho']
        with tempfile.TemporaryDirectory() as tmp:
            bridge, window = FakeBridge(), Window(bi.machine_list_page('vegasnakakecho'))
            window.probe = {'kind': 'machines', 'url': window.url}
            starter = bi.BulkStart('vegasnakakecho', DAY, 'top', Path(tmp) / bi.BULK_FOLDER / 'w.json')
            self.assertTrue(starter.step(bridge, window))
            self.assertTrue(starter.started)
            self.assertEqual(len(bridge.calls), 1)
            for attempt, code in enumerate(('C', 'D', 'E'), 1):
                # 取り込み中に一覧が空になった → 覚えた値を忘れ、店のトップを開く
                window.empty, window.probe = True, {'error': 'ON・機種一覧の読み込み待ち'}
                window.loads.clear()
                self.assertFalse(starter.step(bridge, window))
                self.assertEqual(window.loads, [top], f'{attempt}回目')
                self.assertIsNone(collector.store_kind_code('vegasnakakecho'))
                # トップで区分を押し、新しい区分の一覧で続ける（取り込む日・向きは始め直さない）
                window.url, window.empty, window.loads = top, False, []
                self.assertFalse(starter.step(bridge, window))
                self.assertEqual(window.loads, ['区分を押す'])
                self.assertTrue(collector.learn_kind_code('vegasnakakecho', code))
                window.url = bi.machine_list_page('vegasnakakecho')
                window.probe = {'kind': 'machines', 'url': window.url}
                bridge._documents += 1
                self.assertTrue(starter.step(bridge, window))
                self.assertEqual(starter.state, 'running')
                self.assertEqual(len(bridge.calls), 1, '自動取り込みを始め直さない')
            # 4回目は開き直さず、利用者に区分を押してもらう
            window.empty, window.probe, window.loads = True, {'error': 'ON・機種一覧の読み込み待ち'}, []
            self.assertFalse(starter.step(bridge, window))
            self.assertEqual(window.loads, [])
            self.assertEqual(starter.state, 'auth')
            self.assertEqual(collector.store_kind_code('vegasnakakecho'), 'E')

    def test_empty_list_text_absent_does_not_reopen(self):
        from test_meruhen_bulk import FakeBridge, FakeWindow, DAY
        with tempfile.TemporaryDirectory() as tmp:
            bridge, window = FakeBridge(), FakeWindow(bi.machine_list_page('vegasnakakecho'))
            window.probe = {'kind': 'machines', 'url': window.url}
            starter = bi.BulkStart('vegasnakakecho', DAY, 'top', Path(tmp) / bi.BULK_FOLDER / 'w.json')
            self.assertTrue(starter.step(bridge, window))
            window.probe = {'error': 'ON・機種一覧の読み込み待ち'}       # 読み込み途中（空の文は出ていない）
            starter.step(bridge, window)
            self.assertEqual(window.loads, [])
            self.assertEqual(collector.store_kind_code('vegasnakakecho'), 'U')

    def test_empty_table_key_does_not_depend_on_the_kind_value(self):
        day = '2026-12-10'
        link = 'https://vegasmobile.pt.teramoba2.com/hl-117/standlist_slot/?kind_code={}&machine_name=%E6%B2%96&target_date=' + day
        u = bi.empty_table_link(link.format('U'), 'vegasnakakecho', day)
        self.assertIsNone(bi.empty_table_link(link.format('C'), 'vegasnakakecho', day), '覚えた区分と違う表は使わない')
        self.assertTrue(collector.learn_kind_code('vegasnakakecho', 'C'))
        c = bi.empty_table_link(link.format('C'), 'vegasnakakecho', day)
        self.assertIsNotNone(u)
        self.assertEqual(u, c, 'U の窓と C の窓で同じ鍵')
        self.assertNotEqual(c, bi.empty_table_link(link.format('C').replace('%E6%B2%96', '%E6%B5%B7'), 'vegasnakakecho', day))
        self.assertNotEqual(c, bi.empty_table_link(link.format('C').replace(day, '2026-12-09'), 'vegasnakakecho', '2026-12-09'))
        # 区分の値が固定の店は今までの鍵のまま（保存済みの台帳をそのまま使う）
        saiwai = 'https://meruhenworld.pt.teramoba2.com/saiwaichou/standlist_slot/?kind_code=21&machine_name=%E6%B2%96&target_date=' + day
        from hashlib import sha256
        self.assertEqual(bi.empty_table_link(saiwai, 'saiwaichou', day), sha256(
            ('https://meruhenworld.pt.teramoba2.com/saiwaichou/standlist_slot?kind_code=21&machine_name=%E6%B2%96'
             '&target_date=' + day).encode()).hexdigest())


if __name__ == '__main__':
    unittest.main()


class NoHitGraphTests(unittest.TestCase):
    """大当たり0回でも500G以上回った台はグラフを取る（2026-12-11 利用者「500g以上回ってたらグラフも取り込んでください」。
    名掛丁の L押忍!番長番付 は信号が上がらず BB・RB 0 のまま）。"""

    def row(self, games, day='2026-12-10', bb=0, rb=0, graph=None):
        r = {'store': 'vegasnakakecho', 'day': day, 'machine': 'L押忍!番長番付', 'rack': 401,
             'games': games, 'bb': bb, 'rb': rb, 'max_hold': 0, 'kind_code': 21}
        if graph:
            r['graph'] = graph
        return r

    def test_500_games_or_more_still_needs_a_graph(self):
        self.assertFalse(core.graph_done(self.row(6499)))
        self.assertFalse(core.graph_done(self.row(500)))
        self.assertTrue(core.graph_done(self.row(499)))
        self.assertTrue(core.graph_done(self.row(0)))
        # 当たりのある台は今までどおり、グラフが無ければ未取り込み。
        self.assertFalse(core.graph_done(self.row(3000, bb=1)))
        # グラフが取れたら済み。
        self.assertTrue(core.graph_done(self.row(6499, graph={'path': 'M0 0', 'baseline': 0})))

    def test_days_before_the_change_stay_done(self):
        self.assertTrue(core.graph_done(self.row(6499, day='2026-12-09')))
        self.assertTrue(core.graph_done(self.row(6499, day='2026-11-20')))

    def test_scoring_without_the_graph_is_unchanged(self):
        # 取れていない間は今までどおり「大当たり0回でグラフ省略」（終点・維持0点）。
        self.assertTrue(core.graph_not_needed(self.row(6499)))
        self.assertFalse(core.graph_not_needed(self.row(6499, graph={'path': 'M0 0', 'baseline': 0})))

    def test_progress_and_day_complete_count_the_wanted_graph(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = core.Store(Path(tmp) / 'db.sqlite3', recording=False)
            try:
                store.save([self.row(6499), dict(self.row(300), rack=402)], log_candidates=False)
                self.assertEqual(core.machine_progress(store, 'vegasnakakecho', '2026-12-10'),
                                 {'L押忍!番長番付': (1, 2)})
                self.assertFalse(core.day_fully_graphed(store, '2026-12-10'))
            finally:
                store.close()

    def test_save_message_counts_only_skipped_racks(self):
        source = Path(bi.__file__).read_text(encoding='utf-8')
        self.assertIn("no_hits(r) and not no_hit_graph_wanted({**r, 'day': day})", source)
