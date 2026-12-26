"""2026-12-02レビュー3・4・5・6・8・11-3の再現。実サイト・実データは使わない。"""
import ast
import copy
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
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
        self.now = datetime.now()
        self.launcher = self.new_launcher()

    def popen(self, command):
        process = FakeProcess(command, 100000 + len(self.processes))
        self.processes.append(process)
        return process

    def new_launcher(self):
        return meruhen_bulk.BulkLauncher(self.folder, lambda wid: ['python', 'browser', 'db', 'reports', wid],
                                         self.popen, today=lambda: self.day, clock=lambda: self.now)

    def at(self, day, hour, minute=0, next_day=False):
        """押した時刻（営業日 day の hour:minute。next_day なら翌日の暦の時刻＝深夜0〜3時）を決める。"""
        moment = datetime.fromisoformat(day).replace(hour=hour, minute=minute)
        self.now = moment + timedelta(days=1) if next_day else moment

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
        self.at(self.day, 3, 5)  # 3時またぎの朝（2026-12-03 指摘2：補充を前の営業日にするのは翌日の正午まで）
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

    def empty_folder(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def test_sources_include_starting_reservations_even_before_the_first_window_exists(self):
        env = dict(capture_tracker=forward_validation.CaptureWindowTracker(), bulk_starting=True,
                   bulk_launcher=mock.Mock(), bulk_capture_pending=lambda: True, DATA_DIR=self.empty_folder(),
                   error_log=mock.Mock())
        app_functions({'capture_open', 'open_sources', 'meruhen_held'}, env)
        self.assertEqual(env['open_sources'](), ('meruhen',))
        self.assertEqual(env['open_sources'](exclude='pscube'), ('meruhen',))
        env['error_log'].record.assert_not_called()

    def test_daily_does_not_wait_on_a_closed_bulk_window_in_the_parent(self):
        tracker = forward_validation.CaptureWindowTracker()
        tracker.add(mock.Mock(), 'メルヘン（長町南・上）', bulk=True)
        env = dict(capture_tracker=tracker, bulk_starting=False, bulk_launcher=mock.Mock(),
                   bulk_capture_pending=lambda: True, error_log=mock.Mock(), DATA_DIR=Path('unused'),
                   sqlite3=sqlite3)
        # 2026-12-11 レビュー#3：台帳が店を返せばその店だけ、起動予約（None）・読めないときは全部待つ
        active = env['bulk_launcher'].registry.active_capture_stores
        active.side_effect = (None, set(), sqlite3.OperationalError('模擬失敗'), {'nagamachiminami'})
        app_functions({'capture_open', 'open_sources', 'meruhen_held'}, env)
        self.assertEqual(env['open_sources'](), ('meruhen',))
        self.assertEqual(env['open_sources'](), ())
        self.assertEqual(env['open_sources'](), ('meruhen',))
        self.assertEqual(env['open_sources'](), ('nagamachiminami',))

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


class LeftoverWindowTests(LauncherReviewTests):
    """2026-12-03 レビュー指摘2：前の晩の窓が残ったまま次の晩に押すと、残りの5窓が前の晩の営業日で開いていた。"""

    def leave_one_window(self, day):
        """day の6窓を開き、長町南・上だけを残して5窓を閉じる。"""
        self.day = day
        self.at(day, 20, 0)  # 朝に流すと前の営業日で開くため、押した時刻を夜に固定する
        self.launcher.launch()
        for process in self.processes[1:]:
            process.code = 0
        for record in self.launcher.registry.entries()[1:]:
            self.launcher.registry.finish(record.window_id)

    def test_evening_press_with_the_previous_night_window_opens_nothing_and_explains(self):
        today, yesterday = bi.recent_days()[:2]
        self.leave_one_window(yesterday)
        self.day = today
        self.at(today, 23, 20)
        with self.assertRaises(meruhen_bulk.LeftoverWindows) as caught:
            self.launcher.launch()
        self.assertEqual(len(self.processes), 6, '新しい窓は1つも開かない')
        message = str(caught.exception)
        self.assertIn(f'{yesterday[5:].replace("-", "/")}の取り込み窓が残っています（長町南・上）', message)
        self.assertIn(f'{today[5:].replace("-", "/")}の分を開くには、その窓を閉じてからもう一度押してください', message)
        self.assertFalse(self.launcher.registry.backup_state()[3], '起動の予約は残らない')

    def test_after_midnight_of_the_next_night_is_also_refused(self):
        # 営業日 today の深夜0:30（暦では翌日）。前の営業日の窓は、3時またぎの朝ではないので補充に使わない。
        today, yesterday = bi.recent_days()[:2]
        self.leave_one_window(yesterday)
        self.day = today
        self.at(today, 0, 30, next_day=True)
        with self.assertRaises(meruhen_bulk.LeftoverWindows):
            self.launcher.launch()
        self.assertEqual(len(self.processes), 6)

    def test_morning_after_3am_still_refills_the_running_business_day(self):
        today, yesterday = bi.recent_days()[:2]
        self.leave_one_window(yesterday)
        self.day = today
        self.at(today, 3, 5)
        started, skipped, failed = self.launcher.launch()
        self.assertEqual((len(started), len(skipped), failed), (5, 1, []))
        self.assertEqual({window.day for window in started}, {yesterday})
        self.at(today, 12, 0)
        self.processes[-1].code = 1
        with self.assertRaises(meruhen_bulk.LeftoverWindows):
            self.launcher.launch()  # 正午からは補充しない

    def test_a_window_from_two_days_ago_is_refused_even_in_the_morning(self):
        today, _, two_days_ago = bi.recent_days()[:3]
        self.leave_one_window(two_days_ago)
        self.day = today
        self.at(today, 3, 5)
        with self.assertRaises(meruhen_bulk.LeftoverWindows):
            self.launcher.launch()
        self.assertEqual(len(self.processes), 6)

    def test_same_day_window_left_open_still_refills_the_rest(self):
        today = bi.recent_days()[0]
        self.leave_one_window(today)
        self.at(today, 23, 50)
        started, skipped, failed = self.launcher.launch()
        self.assertEqual((len(started), len(skipped), failed), (5, 1, []))
        self.assertEqual({window.day for window in started}, {today})


class MorningBulkDayTests(LauncherReviewTests):
    """2026-12-07 洗い出し#1：3時を過ぎてから押すと6窓が当日の日付で開き、サイトはまだ前の日を出しているため
    「URL/ページ表示の日付が一致しません」で保存待機のまま止まった。正午までは前の営業日で開く。"""

    def days_opened(self):
        return {c[c.index('--day') + 1] for c in (p.command for p in self.processes)}

    def test_morning_press_without_windows_opens_the_previous_business_day(self):
        today, yesterday = bi.recent_days()[:2]
        self.day = today
        self.at(today, 6, 37)
        started, skipped, failed = self.launcher.launch()
        self.assertEqual((len(started), skipped, failed), (6, [], []))
        self.assertEqual(self.days_opened(), {yesterday})

    def test_just_before_noon_is_still_the_previous_day_and_noon_is_today(self):
        today, yesterday = bi.recent_days()[:2]
        self.day = today
        self.at(today, 11, 59)
        self.launcher.launch()
        self.assertEqual(self.days_opened(), {yesterday})
        for process in self.processes:
            process.code = 0
        for record in self.launcher.registry.entries():
            self.launcher.registry.finish(record.window_id)
        self.processes.clear()
        self.at(today, 12, 0)
        self.launcher.launch()
        self.assertEqual(self.days_opened(), {today})

    def test_night_press_and_after_midnight_keep_the_business_day(self):
        today = bi.recent_days()[0]
        self.day = today
        self.at(today, 23, 40)
        self.launcher.launch()
        self.assertEqual(self.days_opened(), {today})
        self.at(today, 0, 30, next_day=True)  # 深夜0:30（暦では翌日）は、まだ同じ営業日
        self.assertEqual(len(self.launcher.launch()[1]), 6)


class LeftoverWindowAppTests(unittest.TestCase):
    def test_parent_shows_the_leftover_message_and_returns_the_button(self):
        message = '12/02の取り込み窓が残っています（長町南・上）。12/03の分を開くには、その窓を閉じてからもう一度押してください。'

        def launch():
            raise meruhen_bulk.LeftoverWindows(message)
            yield  # noqa: unreachable - generator にするため

        env, queue = AppLaunchReviewTests.namespace(None, [])
        env['bulk_launcher'].launch_slots.side_effect = launch
        env['open_meruhen_bulk']()
        env['tell'].assert_called_once_with(message + '\n')
        env['watch_bulk_window'].assert_not_called()
        self.assertFalse(env['bulk_starting'])
        env['bulk_button'].state.assert_called_with(['!disabled'])
        self.assertEqual(queue, [])


class AuthHoldTests(unittest.TestCase):
    """2026-12-03 レビュー指摘1：1窓でも人間認証待ちで残ると、ほかの窓が閉じても書き出し・週表・日次学習が待っていた。"""

    def setUp(self):
        self.clock = [0.0]
        self.wall = [1_800_000_000.0]
        self.hold = meruhen_bulk.AuthHold(clock=lambda: self.clock[0], wall=lambda: self.wall[0])

    def tick(self, seconds, windows):
        self.clock[0] = seconds
        self.wall[0] = 1_800_000_000.0 + seconds
        return self.hold.check([window if len(window) == 4 else (*window, None) for window in windows])

    def test_tells_once_after_five_minutes_of_auth_only(self):
        stuck = [('w1', '幸町・上', 'auth')]
        self.assertIsNone(self.tick(0, stuck))
        self.assertIsNone(self.tick(299, stuck))
        self.assertEqual(self.tick(300, stuck), ['幸町・上'])
        self.assertIsNone(self.tick(900, stuck), '同じ組には1回だけ')

    def test_a_running_window_keeps_everything_waiting_as_before(self):
        windows = [('w1', '幸町・上', 'auth'), ('w2', '幸町・下', 'running')]
        for seconds in (0, 300, 1200):
            self.assertIsNone(self.tick(seconds, windows))
        self.assertIsNone(self.tick(1300, []), '開いている窓が無ければ何もしない')

    def test_leaving_auth_and_returning_counts_again(self):
        self.tick(0, [('w1', '幸町・上', 'auth')])
        self.assertEqual(self.tick(300, [('w1', '幸町・上', 'auth')]), ['幸町・上'])
        self.tick(310, [('w1', '幸町・上', 'running')])
        self.assertIsNone(self.tick(320, [('w1', '幸町・上', 'auth')]))
        self.assertIsNone(self.tick(619, [('w1', '幸町・上', 'auth')]))
        self.assertEqual(self.tick(620, [('w1', '幸町・上', 'auth')]), ['幸町・上'])

    def test_two_stuck_windows_are_named_together_after_the_later_one_reaches_five_minutes(self):
        self.tick(0, [('w1', '長町南・上', 'auth'), ('w2', '幸町・上', 'running')])
        windows = [('w1', '長町南・上', 'auth'), ('w2', '幸町・上', 'auth')]
        self.assertIsNone(self.tick(100, windows))
        self.assertIsNone(self.tick(399, windows))
        self.assertEqual(self.tick(400, windows), ['長町南・上', '幸町・上'])

    def test_after_the_app_restarts_it_counts_from_when_the_window_entered_auth(self):
        # 12/2：窓が残ったまま利用者がPCアプリを起動し直した。窓が書いた「認証待ちになった時刻」から数える。
        entered = 1_800_000_000.0 - 600  # 10分前から認証待ち
        self.assertEqual(self.tick(0, [('w1', '幸町・上', 'auth', entered)]), ['幸町・上'])
        recent = 1_800_000_000.0 + 1000 - 120  # 2分前から（別の窓）
        self.assertIsNone(self.tick(1000, [('w2', '長町南・上', 'auth', recent)]))
        self.assertIsNone(self.tick(1179, [('w2', '長町南・上', 'auth', recent)]))
        self.assertEqual(self.tick(1180, [('w2', '長町南・上', 'auth', recent)]), ['長町南・上'])

    def test_a_future_or_broken_entry_time_never_shortens_below_zero(self):
        self.assertIsNone(self.tick(0, [('w1', '幸町・上', 'auth', 1_800_000_000.0 + 9999)]))
        self.assertIsNone(self.tick(299, [('w1', '幸町・上', 'auth', None)]))
        self.assertEqual(self.tick(300, [('w1', '幸町・上', 'auth', None)]), ['幸町・上'])


class UnexportedSavesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.db = self.folder / 'database.sqlite3'
        self.db.write_bytes(b'')

    def finished_at(self, stamp):
        status = dict(version=1, source='meruhen', products={}, stores=[], state='success',
                      last_success_at=datetime.fromtimestamp(stamp).astimezone().isoformat())
        (self.folder / 'backup-output-meruhen.json').write_text(json.dumps(status), encoding='utf-8')

    def test_db_unchanged_since_the_last_export_is_not_written_again(self):
        self.finished_at(2_000_000)
        os.utime(self.db, (1_000_000, 1_000_000))
        self.assertFalse(meruhen_bulk.has_unexported_saves(self.folder, self.db))

    def test_saves_after_or_shortly_before_the_last_export_finished_are_written(self):
        self.finished_at(2_000_000)
        for changed in (2_000_100, 2_000_000 - 200):  # 書き出しの後／書き出し中（写しを取ったあと）の保存
            with self.subTest(changed=changed):
                os.utime(self.db, (changed, changed))
                self.assertTrue(meruhen_bulk.has_unexported_saves(self.folder, self.db))

    def test_unknown_status_or_missing_db_writes(self):
        self.assertTrue(meruhen_bulk.has_unexported_saves(self.folder, self.db), '書き出しの記録が無い')
        self.finished_at(2_000_000)
        self.assertTrue(meruhen_bulk.has_unexported_saves(self.folder, self.folder / 'missing.sqlite3'))


class AuthHoldAppTests(unittest.TestCase):
    """実app.pyの refresh_bulk_rows に、認証待ちの窓だけが残ったときの知らせと書き出しの予約がつながっているか。"""

    def namespace(self, rows, unexported=True):
        clock = [0.0]
        launcher = mock.Mock()
        launcher.recover.return_value = []
        launcher.rows.side_effect = lambda: list(rows)
        bulk = types.SimpleNamespace(has_unexported_saves=mock.Mock(return_value=unexported), bi=bi)
        env = dict(bulk_timer=[None], bulk_labels=[], bulk_shown={}, bulk_rows=mock.Mock(), ttk=mock.Mock(),
                   root=mock.Mock(), logbox=mock.Mock(), error_log=mock.Mock(), DATA_DIR=Path('unused'),
                   sqlite3=sqlite3, bulk_launcher=launcher, watch_bulk_window=mock.Mock(), daily_closing=[False],
                   schedule_outputs=mock.Mock(), meruhen_bulk=bulk,
                   bulk_auth_hold=meruhen_bulk.AuthHold(clock=lambda: clock[0]))
        app_functions({'refresh_bulk_rows'}, env)
        return env, clock

    def window(self, window_id, label, state, closed=False):
        return types.SimpleNamespace(window_id=window_id, label=label, day='2026-12-02', closed=closed,
                                     text=lambda _: (state, f'{label}　{bi.BULK_STATE_LABELS[state]}'),
                                     auth_entered=lambda _: None)

    def written(self, env):
        return [c.args[1] for c in env['logbox'].insert.call_args_list if '5分たちました' in c.args[1]]

    def test_last_window_in_auth_for_five_minutes_tells_once_and_exports_saved_data_once(self):
        rows = [self.window('w1', '長町南・上', 'done', closed=True), self.window('w2', '幸町・上', 'auth')]
        env, clock = self.namespace(rows)
        env['refresh_bulk_rows']()
        clock[0] = 299
        env['refresh_bulk_rows']()
        env['schedule_outputs'].assert_not_called()
        clock[0] = 300
        env['refresh_bulk_rows']()
        clock[0] = 900
        env['refresh_bulk_rows']()
        env['schedule_outputs'].assert_called_once_with(reason='人間認証待ち', backup=True)
        [line] = self.written(env)
        self.assertTrue(line.startswith('幸町・上が人間認証待ちのまま5分たちました。保存済みの分を先に'))
        self.assertIn('取り込みの残っている店の日次学習は、この窓が閉じるまで待ちます', line)

    def test_nothing_saved_since_the_last_export_tells_without_writing(self):
        env, clock = self.namespace([self.window('w2', '幸町・上', 'auth')], unexported=False)
        for clock[0] in (0, 300):
            env['refresh_bulk_rows']()
        env['schedule_outputs'].assert_not_called()
        [line] = self.written(env)
        self.assertIn('前回の書き出しのあとに保存した分は無いため、書き出しはしません', line)
        env['meruhen_bulk'].has_unexported_saves.assert_called_once_with(Path('unused'), Path('unused') / 'database.sqlite3')

    def test_a_window_that_gave_up_resuming_is_told_like_one_waiting_for_a_person(self):
        """2026-12-27：自動の再開を3回でやめて止まった窓も、朝まで書き出しを待たせない。再開を待っている窓・利用者が止めた窓は数えない。"""
        gave_up = self.window('w1', '名掛丁・上', 'stopped')
        gave_up.auth_entered = lambda _: 0.0
        rows = [gave_up, self.window('w2', '幸町・上', 'stopped')]
        env, clock = self.namespace(rows)
        for clock[0] in (0, 300, 900):
            env['refresh_bulk_rows']()
        env['schedule_outputs'].assert_not_called()
        rows[1] = self.window('w3', '長町南・上', 'auth')
        for clock[0] in (1000, 1300, 1600):
            env['refresh_bulk_rows']()
        env['schedule_outputs'].assert_called_once_with(reason='人間認証待ち', backup=True)
        [line] = self.written(env)
        self.assertTrue(line.startswith('名掛丁・上、長町南・上が人間認証待ちか停止のまま5分たちました。保存済みの分を先に'), line)

    def test_a_running_window_or_closing_app_does_not_export_early(self):
        rows = [self.window('w1', '長町南・上', 'running'), self.window('w2', '幸町・上', 'auth')]
        env, clock = self.namespace(rows)
        for clock[0] in (0, 300, 1200):
            env['refresh_bulk_rows']()
        env['schedule_outputs'].assert_not_called()
        rows[:] = [self.window('w2', '幸町・上', 'auth')]
        env['daily_closing'][0] = True
        for clock[0] in (1300, 1600):
            env['refresh_bulk_rows']()
        env['schedule_outputs'].assert_not_called()
        self.assertEqual(self.written(env), [])


class BulkWindowAuthEnteredTests(LauncherReviewTests):
    def test_entry_time_is_read_only_while_the_window_reports_auth(self):
        [window, *_], _, _ = self.launcher.launch()
        starter = bi.BulkStart(window.store, window.day, window.direction, bi.bulk_status_path(self.folder, window.window_id))
        starter.report('running', '読み込み待ち')
        self.assertIsNone(window.auth_entered(self.folder))
        starter.report('auth', '人間認証の確認を待っています')
        entered = window.auth_entered(self.folder)
        self.assertIsNotNone(entered)
        self.assertLess(abs(entered - __import__('time').time()), 5)


class StuckAuthWindowExportTests(LauncherReviewTests):
    def test_parent_early_export_leaves_the_bulk_batch_so_the_stuck_window_still_exports_when_closed(self):
        # 親画面の早めの書き出し（指摘1）は台帳の epoch・completed を変えない。残った窓があとで保存して閉じれば、
        # その窓の分は今までどおり1回書き出す。
        windows, _, _ = self.launcher.launch()
        db_path = self.folder / 'database.sqlite3'
        core.Store(db_path, recording=False).close()
        with mock.patch.object(core, 'auto_backup', wraps=core.auto_backup) as output:
            for window in windows[1:]:
                window.process.code = 0
                bi.backup_after_session([], db_path, bulk_window_id=window.window_id)
            self.assertEqual(output.call_count, 0)
            epoch, completed, pending, _ = self.launcher.registry.backup_state()
            self.assertTrue(pending)
            self.assertNotEqual(epoch, completed)
            windows[0].process.code = 0
            bi.backup_after_session([], db_path, bulk_window_id=windows[0].window_id)
            self.assertEqual(output.call_count, 1)


if __name__ == '__main__':
    unittest.main()
