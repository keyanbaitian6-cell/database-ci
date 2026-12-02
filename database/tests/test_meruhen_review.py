"""2026-12-02レビュー3・4・5・6・8・11-3の再現。実サイト・実データは使わない。"""
import ast
import copy
from concurrent.futures import ThreadPoolExecutor
import json
import os
import sqlite3
from pathlib import Path
import tempfile
import threading
import types
import unittest
from unittest import mock

import browser_import as bi
import core
import forward_validation
import meruhen_bulk
import meruhen_bulk_registry as registry_module
from tests.test_meruhen_bulk import FakeProcess, FakeWindow
from tests import test_auto_capture as auto_fixture


class LauncherReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.processes = []
        real_birth = registry_module.process_birth

        def birth(pid):
            found = next((p for p in self.processes if p.pid == pid), None)
            return (found.birth if found.code is None else None) if found else real_birth(pid)

        patcher = mock.patch.object(registry_module, 'process_birth', side_effect=birth)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.day = bi.recent_days()[1]
        self.launcher = self.new_launcher()

    def popen(self, command):
        process = FakeProcess(command, 100000 + len(self.processes))
        self.processes.append(process)
        return process

    def new_launcher(self):
        return meruhen_bulk.BulkLauncher(self.folder, lambda wid: ['python', 'browser', 'db', 'reports', wid],
                                         self.popen, today=lambda: self.day)

    def test_refill_after_parent_restart_links_real_ids_in_both_directions(self):
        original, _, _ = self.launcher.launch()
        self.processes[1].code = 1
        restarted = self.new_launcher()
        restarted.recover()
        [refill], skipped, failed = restarted.launch()
        self.assertEqual((len(skipped), failed), (5, []))
        _, _, args, _ = bi.parse_session_args(refill.process.command[2:])
        self.assertEqual(set(args['peers']), {original[i].window_id for i in (0, 2)})
        for winner, waiter in ((original[0], refill), (refill, original[0])):
            with self.subTest(winner=winner.window_id):
                bridge = bi._Bridge(self.folder / 'db.sqlite3', self.folder, __file__)
                # 古い窓の引数には補充IDがない。台帳の実IDで更新後の関連窓を探せる。
                starter = bi.BulkStart(waiter.store, waiter.day, waiter.direction,
                                       bi.bulk_status_path(self.folder, waiter.window_id), peers=('架空',))
                peer = bi.BulkStart(winner.store, winner.day, winner.direction,
                                    bi.bulk_status_path(self.folder, winner.window_id))
                peer.report('done', '全件完了', checked_cutoff=bi.stale_capture_cutoff(self.day, bridge._fresh_since))
                bridge._overlay_ready.clear()
                starter.report('running', '読み込み待ち')
                self.assertFalse(starter.step(bridge, FakeWindow(bi.machine_list_page(waiter.store))))
                self.assertTrue(bridge._completed)
                # 親が先に完了窓を回収しても関係は消えない。
                winner.process.code = 0
                restarted.registry.finish(winner.window_id)
                self.assertIn(winner.window_id, restarted.registry.peer_ids(waiter.window_id))

    def test_after_3am_repress_and_refill_stay_with_the_running_business_day(self):
        original, _, _ = self.launcher.launch()
        self.day = bi.recent_days()[0]
        self.assertEqual(len(self.launcher.launch()[1]), 6)
        self.assertEqual(len(self.processes), 6)
        self.processes[4].code = 1
        [refill], _, _ = self.launcher.launch()
        self.assertEqual(refill.day, original[0].day)
        self.assertEqual(len(self.processes), 7)

    def test_failed_slot_is_a_visible_stopped_row(self):
        spawn = self.launcher.popen
        self.launcher.popen = lambda command: (_ for _ in ()).throw(OSError('模擬失敗')) if 'bottom' in command else spawn(command)
        self.launcher.launch()
        rows = list(self.launcher.rows())
        self.assertEqual(len(rows), 6)
        failed = [w for w in rows if w.direction == 'bottom']
        self.assertEqual(len(failed), 2)
        self.assertTrue(all(w.text(self.folder)[0] == 'stopped' and '起動失敗' in w.text(self.folder)[1] for w in failed))

    def test_two_parents_reserving_different_days_cannot_double_a_slot(self):
        key = ('saiwaichou', self.day, 'top')
        self.launcher.registry.launch(key, 'before', lambda: self.popen([]))
        process = self.launcher.registry.launch((key[0], bi.recent_days()[0], key[2]), 'after',
                                                lambda: self.popen([]))
        self.assertIsNone(process)
        self.assertEqual(len(self.processes), 1)

    def test_simultaneous_three_closes_export_once_after_all_saves(self):
        windows, _, _ = self.launcher.launch()
        db_path = self.folder / 'database.sqlite3'
        core.Store(db_path, recording=False).close()
        # 先に終わった3窓は他窓の保存を待たず終了する。
        with mock.patch.object(core, 'auto_backup', wraps=core.auto_backup) as output:
            for window in windows[:3]:
                bi.backup_after_session([], db_path, bulk_window_id=window.window_id)
            self.assertEqual(output.call_count, 0)
            gate = threading.Barrier(3)

            def close(window):
                gate.wait(timeout=5)
                bi.backup_after_session([], db_path, bulk_window_id=window.window_id)

            with ThreadPoolExecutor(3) as pool:
                list(pool.map(close, windows[3:]))
            self.assertEqual(output.call_count, 1)
            epoch, completed, _, _ = self.launcher.registry.backup_state()
            self.assertEqual(epoch, completed)
            bi.backup_after_session([], db_path, bulk_window_id=windows[-1].window_id)
            self.assertEqual(output.call_count, 1)

    def test_one_bulk_window_still_exports_when_launch_is_cancelled(self):
        slots = self.launcher.launch_slots()
        window, _, _ = next(slots)
        slots.close()
        db_path = self.folder / 'database.sqlite3'
        core.Store(db_path, recording=False).close()
        waited = []
        with mock.patch.object(core, 'auto_backup', wraps=core.auto_backup) as output:
            bi.backup_after_session([types.SimpleNamespace(wait=lambda: waited.append(True))], db_path,
                                    bulk_window_id=window.window_id)
        self.assertEqual(waited, [True])
        self.assertEqual(output.call_count, 1)

    def test_failed_backup_remains_retryable(self):
        slots = self.launcher.launch_slots()
        window, _, _ = next(slots)
        slots.close()
        db_path = self.folder / 'database.sqlite3'
        core.Store(db_path, recording=False).close()
        with mock.patch.object(core, 'auto_backup', side_effect=OSError('模擬出力失敗')):
            with self.assertRaises(OSError):
                bi.backup_after_session([], db_path, bulk_window_id=window.window_id)
        epoch, completed, _, _ = self.launcher.registry.backup_state()
        self.assertNotEqual(epoch, completed)
        bi.backup_after_session([], db_path, bulk_window_id=window.window_id)
        self.assertEqual(self.launcher.registry.backup_state()[:2], (epoch, epoch))

    def test_a_disappeared_parent_does_not_leave_the_final_backup_waiting(self):
        with self.launcher.registry.launching():
            self.assertTrue(self.launcher.registry.backup_state()[3])
            with mock.patch.object(registry_module, 'process_birth', return_value=None):
                self.assertFalse(self.launcher.registry.backup_state()[3])

    def test_daily_waits_for_actual_saves_even_when_window_records_remain(self):
        windows, _, _ = self.launcher.launch()
        registry = self.launcher.registry
        for window in windows[:-1]:
            window.process.code = 0
        self.assertTrue(registry.has_pending())
        self.assertTrue(registry.has_active_capture())
        registry.mark_backup_ready(windows[-1].window_id)
        self.assertTrue(registry.has_pending())
        self.assertFalse(registry.has_active_capture())
        with registry.launching():
            self.assertTrue(registry.has_active_capture())


class SavedContinuationTests(unittest.TestCase):
    def setUp(self):
        # 既存の模擬ページ・時刻を使い、通常1窓でも同じ経路を確かめる。
        fixture = auto_fixture.BridgeAutoCaptureTests()
        fixture.setUp()
        self.fixture, self.bridge = fixture, fixture.bridge

    def test_challenge_or_other_page_then_return_resumes_without_a_second_save(self):
        b, f = self.bridge, self.fixture
        b._auto_tick()
        revision = b.get_auto_capture()['revision']
        next_url = f.url.replace('710', '711')
        b._pending_advance = ({'next_url': next_url}, revision, b._auto_session, f.url)
        # 通常の店舗内の別ページへ戻され、元の移動予定は取り消される。
        b._window.get_current_url.return_value = f.url.replace('710', '712')
        b._window.evaluate_js.side_effect = lambda _: None
        b._poll_advance()
        self.assertIsNone(b._pending_advance)
        for challenge in (True, False):
            b._window.get_current_url.return_value = f.url
            b._loaded()
            f.now += 1
            b._window.evaluate_js.side_effect = lambda script: (
                f.probe if '__databaseAutoProbe' in script else
                {'error': '確認画面で待機中'} if challenge and '__databaseAutoWaitReason' in script else not challenge)
            b._auto_tick()
        b._spawn.assert_called_once()
        self.assertTrue(any('__databaseAutoAdvance' in call.args[0] and '711' in call.args[0]
                            for call in b._window.evaluate_js.call_args_list))
        self.assertNotIn('同じページは重複保存しません', b.get_auto_capture()['message'])

    def test_encoded_source_and_decoded_current_keep_the_saved_next_url(self):
        decoded = bi.machine_list_page('saiwaichou').replace('rack_info_kt', 'standlist_slot') + '&machine_name=化物語'
        from urllib.parse import quote
        encoded = decoded.replace('化物語', quote('化物語'))
        b = self.bridge
        b._window.get_current_url.return_value = decoded
        b._window.evaluate_js.side_effect = lambda _: True
        self.assertTrue(b._advance_after_save(decoded + '#next', b.get_auto_capture()['revision'], b._auto_session, encoded))

    def test_selected_day_overrides_page_day_in_progress_and_badges(self):
        day = bi.recent_days()[1]
        self.bridge.set_auto_capture(False, 0.1)
        self.bridge.set_target_day(day)
        with mock.patch.object(bi, 'Store'), mock.patch.object(bi, 'progress_text', return_value='指定日の進捗') as progress, \
                mock.patch.object(bi, 'machine_progress', return_value={}) as machines:
            self.assertEqual(json.loads(self.bridge.progress({'store': 'saiwaichou', 'day': bi.recent_days()[0]}))['text'], '指定日の進捗')
            self.assertEqual(json.loads(self.bridge.machine_status({'store': 'saiwaichou', 'day': bi.recent_days()[0], 'machines': ['甲']}))['day'], day)
        self.assertEqual(progress.call_args.args[1], day)
        self.assertEqual(machines.call_args.args[2], day)

    def test_off_then_new_start_discards_the_previous_saved_continuation(self):
        b, f = self.bridge, self.fixture
        b._auto_tick()
        b._saved_advances[b._advance_key] = (f.url.replace('710', '711'), f.url)
        b.set_auto_capture(False, 0.1)
        b.set_auto_capture(True, 0.1)
        f.now += 1
        b._auto_tick()
        self.assertEqual(b._spawn.call_count, 2)
        self.assertFalse(b._saved_advances)


def app_functions(names, namespace):
    """実app.pyの対象関数を模擬Tkへ接続する。関数本体は書き直さない。"""
    tree = ast.parse((Path(bi.__file__).parent / 'app.py').read_text(encoding='utf-8'))
    nodes = [copy.deepcopy(node) for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name in names]

    class Scope(ast.NodeTransformer):
        def visit_Nonlocal(self, node):
            return ast.copy_location(ast.Global(node.names), node)

    module = ast.fix_missing_locations(Scope().visit(ast.Module(body=nodes, type_ignores=[])))
    exec(compile(module, 'app.py（実関数の模擬Tk試験）', 'exec'), namespace)


class AppLaunchReviewTests(unittest.TestCase):
    def namespace(self, slots):
        queue = []
        root = mock.Mock()
        root.after.side_effect = lambda delay, fn: queue.append((delay, fn)) or len(queue)
        env = dict(bulk_starting=False, daily_closing=[False], closing=[False], bulk_button=mock.Mock(),
                   bulk_launch_timer=[None], bulk_slots=[None], bulk_launcher=mock.Mock(), root=root,
                   meruhen_bulk=meruhen_bulk, BULK_ORDER=bi.BULK_ORDER, sqlite3=__import__('sqlite3'),
                   watch_bulk_window=mock.Mock(), refresh_bulk_rows=mock.Mock(), tell=mock.Mock())
        env['bulk_launcher'].launch_slots.side_effect = lambda: iter(slots)
        # 予約解除も本物のgeneratorと同じclose()を使えるようにする。
        def launch():
            yield from slots
        env['bulk_launcher'].launch_slots.side_effect = launch
        app_functions({'open_meruhen_bulk'}, env)
        return env, queue

    def test_failed_first_slot_is_visible_and_next_success_has_no_extra_delay(self):
        window = types.SimpleNamespace(day='2026-12-01')
        env, queue = self.namespace([(None, '失敗枠', OSError('模擬失敗')), (window, '次の枠', None)])
        env['open_meruhen_bulk']()
        env['watch_bulk_window'].assert_called_once_with(window)
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0][0], 2000)
        self.assertEqual(env['refresh_bulk_rows'].call_count, 2)

    def test_closing_during_launch_reports_cancellation_and_keeps_button_disabled(self):
        env, queue = self.namespace([(types.SimpleNamespace(day='2026-12-01'), '最初', None),
                                     (types.SimpleNamespace(day='2026-12-01'), '残り', None)])
        env['open_meruhen_bulk']()
        env['daily_closing'][0] = True
        queue.pop()[1]()
        self.assertFalse(env['bulk_starting'])
        self.assertNotIn(mock.call(['!disabled']), env['bulk_button'].state.call_args_list)

    def test_sources_include_starting_reservations_even_before_the_first_window_exists(self):
        env = dict(capture_tracker=forward_validation.CaptureWindowTracker(), bulk_starting=True,
                   bulk_launcher=mock.Mock(), bulk_capture_pending=lambda: True)
        app_functions({'capture_open', 'open_sources'}, env)
        self.assertEqual(env['open_sources'](), ('meruhen',))
        self.assertEqual(env['open_sources'](exclude='pscube'), ('meruhen',))

    def test_daily_does_not_wait_on_a_closed_bulk_window_in_the_parent(self):
        tracker = forward_validation.CaptureWindowTracker()
        tracker.add(mock.Mock(), 'メルヘン（長町南・上）', bulk=True)
        env = dict(capture_tracker=tracker, bulk_starting=False, bulk_launcher=mock.Mock(),
                   bulk_capture_pending=lambda: True, error_log=mock.Mock(), DATA_DIR=Path('unused'),
                   sqlite3=sqlite3)
        active = env['bulk_launcher'].registry.has_active_capture
        active.side_effect = (True, False, sqlite3.OperationalError('模擬失敗'))
        app_functions({'capture_open', 'open_sources'}, env)
        self.assertEqual(env['open_sources'](), ('meruhen',))
        self.assertEqual(env['open_sources'](), ())
        self.assertEqual(env['open_sources'](), ('meruhen',))

    def test_last_manual_close_requests_daily_even_if_backup_check_fails(self):
        root = mock.Mock()
        registry = mock.Mock()
        registry.finish.return_value = (True, False)
        registry.backup_state.side_effect = sqlite3.OperationalError('模擬失敗')
        env = dict(capture_tracker=forward_validation.CaptureWindowTracker(), bulk_starting=False,
                   bulk_launcher=types.SimpleNamespace(registry=registry), bulk_capture_pending=lambda: False,
                   open_sources=mock.Mock(return_value=()), auto_variety_weeks=mock.Mock(),
                   remember_history_check=mock.Mock(), check_pending_forward=mock.Mock(), start_daily=mock.Mock(),
                   error_log=mock.Mock(), DATA_DIR=Path('unused'), sqlite3=sqlite3, root=root, logbox=mock.Mock())
        app_functions({'watch_capture_window'}, env)
        window = types.SimpleNamespace(alive=lambda: False, window_id='top', closed=False)
        env['watch_capture_window'](mock.Mock(), 'メルヘン（幸町・上）', lambda: None, bulk_window=window)
        root.after.call_args.args[1]()
        env['start_daily'].assert_called_once_with(skip_sources=())
        self.assertFalse(env['capture_tracker'].has_open())


    def test_close_confirmation_cancels_remaining_launches_and_skips_open_sources(self):
        env, queue = self.namespace([(types.SimpleNamespace(day='2026-12-01'), '最初', None),
                                     (types.SimpleNamespace(day='2026-12-01'), '残り', None)])
        env.update(messagebox=mock.Mock(), DATA_DIR=Path('unused'), daily_last=[None], daily_worker=mock.Mock(running=False),
                   datetime=__import__('datetime').datetime,
                   forward_validation=mock.Mock(is_running=lambda: False), check_pending_forward=mock.Mock(),
                   capture_open=lambda source: source == 'pscube', open_sources=lambda: ('pscube',),
                   time=__import__('time'), daily_learning_ui=types.SimpleNamespace(CLOSE_WAIT_SECONDS=180))
        app_functions({'close_app'}, env)
        env['open_meruhen_bulk']()
        env['messagebox'].askyesno.return_value = False
        env['close_app']()
        self.assertTrue(env['bulk_starting'])
        self.assertFalse(env['daily_closing'][0])
        env['messagebox'].askyesno.return_value = True
        with mock.patch('daily_learning_runtime.run_due', return_value=(True, ('mark', {}))) as due:
            env['close_app']()
        self.assertFalse(env['bulk_starting'])
        self.assertIsNone(env['bulk_slots'][0])
        env['root'].after_cancel.assert_called_once()
        self.assertEqual(due.call_args.kwargs['skip_sources'], ('pscube',))
        env['daily_worker'].start.assert_called_once_with(skip_sources=('pscube',))
        env['check_pending_forward'].assert_not_called()
        self.assertNotIn(mock.call(['!disabled']), env['bulk_button'].state.call_args_list)
        self.assertTrue(any('中止' in call.args[0] for call in env['tell'].call_args_list))

    def test_daily_start_also_excludes_a_meruhen_launch_reservation(self):
        env = dict(open_sources=lambda: ('meruhen',), DATA_DIR=Path('unused'), daily_last=[None],
                   datetime=__import__('datetime').datetime,
                   daily_worker=mock.Mock(), refresh_daily_status=mock.Mock())
        app_functions({'start_daily'}, env)
        with mock.patch('daily_learning_runtime.run_due', return_value=(False, None)) as due:
            env['start_daily']()
        self.assertEqual(due.call_args.kwargs['skip_sources'], ('meruhen',))
        env['daily_worker'].start.assert_called_once_with(skip_sources=('meruhen',))


class BrowserReplyTests(unittest.TestCase):
    def test_lost_browser_reply_times_out_and_late_dispatch_cannot_move(self):
        queued = []
        run = mock.Mock()
        with self.assertRaises(TimeoutError):
            bi.evaluate_with_deadline(queued.append, run, timeout=0)
        queued[0]()
        run.assert_not_called()
        with self.assertRaises(TimeoutError):
            bi.evaluate_with_deadline(lambda start: start(), lambda _: None, timeout=0)

    def test_failed_browser_reply_releases_the_waiter_and_next_call_can_succeed(self):
        dispatch = lambda start: start()
        with self.assertRaisesRegex(RuntimeError, '模擬失敗'):
            bi.evaluate_with_deadline(dispatch, lambda done: done(error=RuntimeError('模擬失敗')))
        self.assertEqual(bi.evaluate_with_deadline(dispatch, lambda done: done(True)), True)


if __name__ == '__main__':
    unittest.main()
