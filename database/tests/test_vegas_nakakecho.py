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


def _app_functions(names, namespace):
    tree = ast.parse((Path(bi.__file__).parent / 'app.py').read_text(encoding='utf-8'))
    nodes = [copy.deepcopy(node) for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name in names]

    class Scope(ast.NodeTransformer):
        def visit_Nonlocal(self, node):
            return ast.copy_location(ast.Global(node.names), node)

    module = ast.fix_missing_locations(Scope().visit(ast.Module(body=nodes, type_ignores=[])))
    exec(compile(module, 'app.py（模擬Tk試験）', 'exec'), namespace)


class VegasStoreConfigTests(unittest.TestCase):
    def test_store_metadata_and_viewer_file_are_registered(self):
        self.assertEqual(core.STORE_NAMES['vegasnakakecho'], 'ベガスベガス名掛丁店')
        self.assertEqual(core.SHORT_STORE_NAMES['vegasnakakecho'], 'ベガス名掛丁')
        self.assertEqual(core.STORE_SITES['vegasnakakecho'], {
            'host': VEGAS_HOST,
            'path': 'hl-117',
            'kind_code': '21',
        })
        self.assertEqual(core.VIEWER_STORE_FILE_NAMES['vegasnakakecho'], 'database-viewer-vegasnakakecho.json')
        self.assertEqual(bi.BROWSER_URLS['vegasnakakecho'], f'{VEGAS_ROOT}/rack_info')
        self.assertEqual(bi.machine_list_page('vegasnakakecho'), f'{VEGAS_ROOT}/rack_info_kt/?kind_code=21')
        self.assertEqual(
            bi.machine_list_url('vegasnakakecho', '2026-12-10'),
            f'{VEGAS_ROOT}/rack_info_kt/?kind_code=21#database_next_machine=1&database_day=2026-12-10',
        )

    def test_vegas_has_no_excluded_or_hidden_machines(self):
        for name in ('マイジャグラーV', 'ｼﾞｬｸﾞﾗｰ', '沖ドキ！GOLD', 'オキドキ', 'ブラックボード', '聖闘士星矢 海皇覚醒'):
            self.assertFalse(core.is_excluded_machine('vegasnakakecho', name), name)
            self.assertFalse(core.is_hidden_machine('vegasnakakecho', name), name)

    def test_ongoing_learning_stores_remain_unchanged(self):
        expected = ('nagamachiminami', 'saiwaichou', 'pscube:c740601:20')
        self.assertEqual(daily_learning_fixed.STORES, expected)
        self.assertEqual(daily_learning_runtime.STORES, expected)
        self.assertEqual(event_learning.STORES, expected)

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


class VegasUrlAndExtractionTests(unittest.TestCase):
    def test_allowed_url_and_collector_validation(self):
        list_url = f'{VEGAS_ROOT}/standlist_slot?kind_code=21&machine_name=L%25E5%258C%2597%25E6%2596%2597%25E3%2581%25AE%25E6%258B%25B3'
        self.assertTrue(bi.is_allowed_url(f'{VEGAS_ROOT}/rack_info'))
        self.assertTrue(bi.is_allowed_url(f'{VEGAS_ROOT}/rack_info_kt/?kind_code=21'))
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
            collector.check_url(list_url.replace('kind_code=21', 'kind_code=5'))

    def test_page_mismatch_and_page_kind_and_empty_link(self):
        list_url = f'{VEGAS_ROOT}/standlist_slot/?kind_code=21&machine_name=L%25E5%258C%2597%25E6%2596%2597&target_date=2026-12-09'
        graph_url = f'{VEGAS_ROOT}/standgraph/?rack_no=348&target_date=2026-12-09'
        self.assertIsNone(bi.page_mismatch(list_url, dict(store='vegasnakakecho', target_date='2026-12-09')))
        self.assertIsNotNone(bi.page_mismatch(list_url, dict(store='saiwaichou', target_date='2026-12-09')))
        self.assertIsNone(bi.page_mismatch(graph_url, dict(store='vegasnakakecho', day='2026-12-09', rack=348)))
        self.assertIsNotNone(bi.page_mismatch(graph_url, dict(store='vegasnakakecho', day='2026-12-09', rack=349)))

        self.assertEqual(bi.page_kind(f'{VEGAS_ROOT}/rack_info', 'vegasnakakecho'), 'store_page')
        self.assertEqual(bi.page_kind(f'{VEGAS_ROOT}/rack_info_kt/?kind_code=21', 'vegasnakakecho'), 'list')
        self.assertEqual(bi.page_kind(list_url, 'vegasnakakecho'), 'capture')
        self.assertEqual(bi.page_kind(graph_url, 'vegasnakakecho'), 'capture')
        self.assertEqual(bi.page_kind(bi.BROWSER_URLS['nagamachiminami'], 'vegasnakakecho'), 'other_store')
        self.assertEqual(bi.page_kind(f'{VEGAS_ROOT}/rack_info', 'nagamachiminami'), 'other_store')
        self.assertEqual(bi.page_kind('https://example.com/hl-117/rack_info', 'vegasnakakecho'), 'outside')

        # 末尾スラッシュ違い・クエリ順違いを同じ空表リンクとみなす
        a = bi.empty_table_link(f'{VEGAS_ROOT}/standlist_slot/?kind_code=21&machine_name=A&target_date=2026-12-09', 'vegasnakakecho', '2026-12-09')
        b = bi.empty_table_link(f'{VEGAS_ROOT}/standlist_slot?target_date=2026-12-09&machine_name=A&kind_code=21', 'vegasnakakecho', '2026-12-09')
        self.assertIsNotNone(a)
        self.assertEqual(a, b)
        self.assertIsNone(bi.empty_table_link(f'{VEGAS_ROOT}/standlist_slot?kind_code=21&machine_name=A', 'nagamachiminami', '2026-12-09'))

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
                    kind_code='21',
                    machine='マイジャグラーV',
                    target_date=day,
                    source_url=f'{VEGAS_ROOT}/standlist_slot?kind_code=21&machine_name=M',
                    matrix=[collector.HEADERS_NO_MAX_HOLD, ['348', '25', '20', '6500', '1/144', '120']],
                    links=[detail],
                    updated_display='更新日時 2026/12/09 23:45',
                )
                rows, resolved_day, machine = bi.build_table_rows(payload)
                self.assertEqual(resolved_day, day)
                self.assertEqual(machine, 'マイジャグラーV')
                self.assertEqual(rows[0]['store'], 'vegasnakakecho')
                self.assertIsNone(rows[0]['max_hold'])
                db.save(rows)

                # 別店舗の台リンクは拒否する
                bad_payload = dict(payload, links=[f'https://meruhenworld.pt.teramoba2.com/nagamachiminami/standgraph/?rack_no=348&target_date={day}'])
                with self.assertRaises(ValueError):
                    bi.build_table_rows(bad_payload)

                points = [[float(i * 10), 200.5 - float(i * 4)] for i in range(15)]
                ctx = bi.build_graph_context(dict(
                    store='vegasnakakecho',
                    kind_code='21',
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
                    dict(name='沖ドキ！GOLD', url=f'{VEGAS_ROOT}/standlist_slot/?kind_code=21&machine_name=Oki', count=1),
                    dict(name='マイジャグラーV', url=f'{VEGAS_ROOT}/standlist_slot/?kind_code=21&machine_name=Jug', count=1),
                ]
                res = json.loads(bridge.next_unimported_machine(json.dumps(dict(
                    store='vegasnakakecho', day=day, kind_code='21', machines=machines, auto=False,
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
                    store='vegasnakakecho', day=day, kind_code='21', machines=machines, auto=False,
                ))))
                self.assertEqual(done['reason'], 'all_done')
                self.assertNotIn('対象外', done['message'])
            finally:
                db.close()


class VegasBulkLaunchTests(unittest.TestCase):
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


if __name__ == '__main__':
    unittest.main()
