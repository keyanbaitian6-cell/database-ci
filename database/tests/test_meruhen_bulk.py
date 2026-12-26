"""メルヘン2店舗の一括取り込みの段取りと、親画面をまたぐ6窓の起動・終了管理。"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock
from urllib.parse import quote

import browser_import as bi
import forward_validation
import meruhen_bulk
import meruhen_bulk_registry

DAY = bi.recent_days()[1]
LIST = {s: bi.machine_list_page(s) for s in bi.BROWSER_URLS}


class FakeConnection:
    failure = None


class FakeBridge:
    """自動の再開を使い切ったあとの窓（人を待つ）。再開する間の動きは test_meruhen_resume.py。"""
    _gave_up = None

    def _stopped(self, reason):
        return None

    def _told(self, text):
        return text

    def __init__(self):
        self._completed = None
        self._connection = FakeConnection()
        self._overlay_ready = threading.Event()
        self._overlay_ready.set()
        self._documents = 1
        self._pending_advance = None
        self._children = []
        self.calls = []
        self.auto = {'enabled': False, 'seconds': 3.5, 'message': '停止中', 'revision': 0}

    def set_auto_capture(self, enabled, seconds=3.5, day=None, direction=None):
        self.calls.append((enabled, seconds, day, direction))
        self.auto = dict(self.auto, enabled=enabled, message='次の取り込みを待っています')
        return dict(self.auto)

    def get_auto_capture(self):
        return dict(self.auto)

    def _render_auto(self):
        pass


class FakeWindow:
    def __init__(self, url):
        self.url = url
        self.wait = None
        self.missing = False  # 取り込みカードの判定の部品がまだ入っていないページ
        self.probe = None
        self.loads = []

    def get_current_url(self):
        return self.url

    def load_url(self, url):
        self.loads.append(url)

    def evaluate_js(self, script):
        if '__databaseAutoWaitReason' in script:
            if self.missing:
                return {'missing': True}
            return self.wait if self.wait is not None else {'ok': True}
        if '__databaseAutoProbe' in script:
            return self.probe
        return None


class BulkStartTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.status = Path(self.tmp.name) / bi.BULK_FOLDER / 'w1.json'

    def starter(self, store='saiwaichou', direction='bottom'):
        return bi.BulkStart(store, DAY, direction, self.status)

    def read(self):
        return json.loads(self.status.read_text(encoding='utf-8'))

    def test_entry_page_moves_to_the_machine_list_once_then_starts_with_the_shared_day_and_direction(self):
        bridge, window, starter = FakeBridge(), FakeWindow(bi.BROWSER_URLS['saiwaichou']), self.starter()
        starter.step(bridge, window)
        starter.step(bridge, window)  # 移動先の読み込み中は二重に移動しない
        self.assertEqual(window.loads, [LIST['saiwaichou']])
        self.assertEqual(self.read()['state'], 'preparing')
        bridge._documents += 1
        window.url = LIST['saiwaichou']
        window.probe = {'error': 'ON・読み込み完了待ち'}
        window.wait = {'error': 'ON・読み込み完了待ち'}
        starter.step(bridge, window)
        self.assertEqual(bridge.calls, [])  # 一覧の準備ができるまでは始めない
        window.wait, window.probe = None, {'kind': 'machines', 'url': window.url}
        starter.step(bridge, window)
        self.assertEqual(bridge.calls, [(True, 3.5, DAY, 'bottom')])
        status = self.read()
        self.assertEqual((status['state'], status['label'], status['store'], status['direction'], status['day']),
                         ('running', '取り込み中', 'saiwaichou', 'bottom', DAY))
        starter.step(bridge, window)
        self.assertEqual(len(bridge.calls), 1)  # 1回だけ始める

    def test_redirects_wait_after_one_automatic_navigation_per_window(self):
        for store, direction in bi.BULK_ORDER:
            with self.subTest(store=store, direction=direction):
                bridge = FakeBridge()
                entry = bi.BROWSER_URLS[store]
                window = FakeWindow(entry)
                starter = self.starter(store, direction)
                flashes = []
                starter.flash = flashes.append
                starter.step(bridge, window)
                for page in (entry, entry + '/verify', entry):
                    bridge._documents += 1  # 毎回別の文書として入口・確認画面へ戻される
                    window.url = page
                    starter.step(bridge, window)
                self.assertEqual(window.loads, [LIST[store]])
                self.assertEqual(self.read()['state'], 'auth')
                self.assertEqual(flashes, [True])
                self.assertEqual(bridge.calls, [])

                window.url, window.probe = LIST[store], {'kind': 'machines'}
                starter.step(bridge, window)
                self.assertEqual(self.read()['state'], 'running')
                self.assertEqual(bridge.calls, [(True, 3.5, DAY, direction)])
                self.assertEqual(flashes, [True, False])

    def test_initial_navigation_that_leaves_the_same_document_expires_without_retry(self):
        bridge, window, starter = FakeBridge(), FakeWindow(bi.BROWSER_URLS['saiwaichou']), self.starter()
        with mock.patch.object(bi, 'monotonic', side_effect=[10, 11, 14, 15]):
            starter.step(bridge, window)
            starter.step(bridge, window)
            self.assertEqual(self.read()['state'], 'preparing')
            starter.step(bridge, window)
            starter.step(bridge, window)
        self.assertEqual(self.read()['state'], 'auth')
        self.assertIn('機種一覧へ進めませんでした', self.read()['message'])
        self.assertEqual(window.loads, [LIST['saiwaichou']])

    def test_quiet_skips_page_checks_only_while_nothing_is_due(self):
        # 2026-11-30 多重起動で重い：することが無い間だけ、ページの確かめを1秒に1回へ間引く。保存の知らせ・移動の予定・
        # 取り込みの時刻・完了・接続の失敗のどれかがあれば、その回に必ず確かめる。
        now = [100.0]
        bridge, window = FakeBridge(), FakeWindow(LIST['saiwaichou'])
        bridge._signal_path = Path(self.tmp.name) / 'advance.json'
        due = [False]
        bridge._auto = mock.Mock(is_due=lambda: due[0])
        starter = bi.BulkStart('saiwaichou', DAY, 'bottom', self.status, clock=lambda: now[0])
        self.assertFalse(starter.quiet(bridge), '一度も確かめていない')
        window.probe = {'kind': 'machines', 'url': window.url}
        self.assertTrue(starter.step(bridge, window))
        self.assertEqual(starter.state, 'running')
        now[0] += 0.5
        self.assertTrue(starter.quiet(bridge))
        for name, make, undo in (
                ('取り込みの時刻', lambda: due.__setitem__(0, True), lambda: due.__setitem__(0, False)),
                ('保存の知らせ', lambda: bridge._signal_path.write_text('{}'), lambda: bridge._signal_path.unlink()),
                ('移動の予定', lambda: setattr(bridge, '_pending_advance', ({}, 1, 1, '')),
                 lambda: setattr(bridge, '_pending_advance', None)),
                ('完了', lambda: setattr(bridge, '_completed', '済'), lambda: setattr(bridge, '_completed', None))):
            with self.subTest(name=name):
                make()
                self.assertFalse(starter.quiet(bridge))
                undo()
                self.assertTrue(starter.quiet(bridge))
        now[0] += 0.6
        self.assertFalse(starter.quiet(bridge), '1秒たったら確かめる（認証の画面に替わったのを見つける）')
        window.url = bi.BROWSER_URLS['saiwaichou'] + '/verify'
        self.assertFalse(starter.step(bridge, window))
        self.assertEqual(starter.state, 'auth')
        now[0] += 0.2
        self.assertTrue(starter.quiet(bridge), '認証待ちの間も間引く')
        due[0] = True
        self.assertTrue(starter.quiet(bridge), '認証待ちは取り込み予定時刻を過ぎていても間引く')
        now[0] += 1
        self.assertFalse(starter.quiet(bridge), '認証待ちでも1秒後には再判定する')
        starter.state = 'preparing'
        self.assertFalse(starter.quiet(bridge), '準備中（機種一覧を開く前）は間引かない')

    def test_wrong_store_or_category_cannot_resume_a_running_window(self):
        bridge, window, starter = FakeBridge(), FakeWindow(LIST['saiwaichou']), self.starter()
        window.probe = {'kind': 'machines'}
        self.assertTrue(starter.step(bridge, window))
        for url in (LIST['nagamachiminami'], LIST['saiwaichou'].replace('21', '4'),
                    LIST['saiwaichou'].replace('rack_info_kt/', 'standlist_slot/').replace('21', '4')):
            with self.subTest(url=url):
                window.url = url
                self.assertFalse(starter.step(bridge, window))
                self.assertEqual(self.read()['state'], 'auth')
        self.assertEqual(window.loads, [])

    def test_challenge_before_start_waits_without_moving_and_continues_after_it_is_done(self):
        bridge, window, starter = FakeBridge(), FakeWindow(bi.BROWSER_URLS['nagamachiminami']), self.starter('nagamachiminami', 'top')
        flashes = []
        starter.flash = flashes.append  # タスクバーの点滅（認証待ちに入ったら点滅、抜けたら止める）
        window.wait = {'error': 'ON・確認画面で待機中。手動で確認してください。'}
        starter.step(bridge, window)
        starter.step(bridge, window)
        self.assertEqual(flashes, [True])
        self.assertEqual(self.read()['state'], 'auth')
        self.assertEqual(self.read()['label'], '人間認証待ち')
        self.assertEqual(window.loads, [])  # 認証の画面からは動かさない
        bridge._overlay_ready.clear()  # 確認画面が自分で読み込み直している間も「人間認証待ち」のまま
        starter.step(bridge, window)
        self.assertEqual(self.read()['state'], 'auth')
        bridge._overlay_ready.set()
        # 読み込み直した直後で、判定の部品がまだ無い：認証が済んだとは見なさず、動かない（模擬ページの試験で見つけた素通り）
        window.wait, window.missing = None, True
        starter.step(bridge, window)
        self.assertEqual((self.read()['state'], window.loads), ('auth', []))
        window.missing = False
        bridge._documents += 1
        window.wait = None  # 利用者が済ませて、店の画面に戻った
        starter.step(bridge, window)
        self.assertEqual(window.loads, [])
        self.assertEqual(self.read()['state'], 'auth')  # 店の入口では確認待ちを解かない
        self.assertEqual(flashes, [True])
        bridge._documents += 1
        window.url, window.probe = LIST['nagamachiminami'], {'kind': 'machines'}
        starter.step(bridge, window)
        self.assertEqual(bridge.calls, [(True, 3.5, DAY, 'top')])
        self.assertEqual(flashes, [True, False])

    def test_flash_failure_does_not_stop_the_window(self):
        starter = self.starter()
        starter.flash = lambda on: 1 / 0
        starter.report('auth', 'x')
        self.assertEqual(self.read()['state'], 'auth')

    def test_status_is_retried_after_a_transient_write_failure_without_flashing_again(self):
        starter = self.starter()
        flashes = []
        starter.flash = flashes.append
        with mock.patch.object(bi, 'atomic_writer', side_effect=PermissionError('共有違反')):
            starter.report('auth', 'x')
        starter.report('auth', 'x')
        self.assertEqual(self.read()['state'], 'auth')
        self.assertEqual(flashes, [True])

    def test_flash_taskbar_finds_no_window_for_an_unknown_title(self):
        self.assertFalse(bi.flash_taskbar('database ブラウザ取り込み（存在しない窓）', True))

    def test_outside_page_and_other_store_wait_without_moving(self):
        bridge, starter = FakeBridge(), self.starter('saiwaichou', 'top')
        window = FakeWindow('https://example.com/challenge')
        starter.step(bridge, window)
        self.assertEqual(self.read()['state'], 'auth')
        window = FakeWindow(LIST['nagamachiminami'])  # 別の店の一覧では始めない
        window.probe = {'kind': 'machines'}
        starter.step(bridge, window)
        self.assertEqual(bridge.calls, [])
        self.assertEqual(window.loads, [])
        self.assertEqual(self.read()['state'], 'auth')

    def test_auth_waiter_closes_after_matching_peer_verified_completion(self):
        bridge = bi._Bridge(Path(self.tmp.name) / 'db.sqlite3', Path(self.tmp.name), __file__)
        window = FakeWindow('https://example.com/challenge')
        starter = bi.BulkStart('saiwaichou', DAY, 'bottom', self.status, peers=('peer',))
        flashes = []
        starter.flash = flashes.append
        peer = bi.BulkStart('saiwaichou', DAY, 'top', self.status.with_name('peer.json'))
        starter.step(bridge, window)
        self.assertEqual(self.read()['state'], 'auth')

        cutoff = bi.stale_capture_cutoff(DAY, bridge._fresh_since)
        for bad_store, bad_day, bad_cutoff in (
            ('nagamachiminami', DAY, cutoff), ('saiwaichou', bi.recent_days()[0], cutoff),
            ('saiwaichou', DAY, None), ('saiwaichou', DAY, cutoff - 1),
        ):
            with self.subTest(store=bad_store, day=bad_day, cutoff=bad_cutoff):
                peer.store, peer.day = bad_store, bad_day
                peer.report('done', '完了', checked_cutoff=bad_cutoff)
                # 試験では同じ窓IDで違う内容を書き直す。
                peer._written_status = None
                self.assertFalse(starter.step(bridge, window))
                self.assertEqual(self.read()['state'], 'auth')
                self.assertFalse(bridge._completed)

        peer.store, peer.day = 'saiwaichou', DAY
        peer.report('done', '全機種の取り込み完了', checked_cutoff=cutoff)
        bridge._pending_advance = ({}, None, None, None)
        self.assertFalse(starter.step(bridge, window))
        self.assertEqual(self.read()['state'], 'auth')
        bridge._pending_advance = None
        self.assertFalse(starter.step(bridge, window))
        self.assertTrue(bi.close_when_finished(bridge, mock.Mock(), self.tmp.name, 'w1', starter))
        self.assertEqual(self.read()['state'], 'done')
        self.assertIsNone(self.read()['checked_cutoff'])
        self.assertIn('別窓で完了を確認', bridge._completed)
        self.assertEqual(flashes, [True, False])
        self.assertEqual(window.loads, [])

    def test_only_auto_completion_with_graphs_publishes_coverage(self):
        bridge = bi._Bridge(Path(self.tmp.name) / 'db.sqlite3', Path(self.tmp.name), __file__)
        answer = json.dumps({'reason': 'all_done', 'message': '完了', 'capture_floor': 999})
        with mock.patch.object(bridge, '_next_unimported_machine', return_value=answer):
            bridge.set_tables_only(True)
            bridge.set_auto_capture(True, 3.5, DAY, 'top')
            bridge.next_unimported_machine({'auto': True, 'store': 'saiwaichou'})
            self.assertIsNone(bridge._completion_coverage)
            bridge.set_tables_only(False)
            bridge.set_auto_capture(True, 3.5, DAY, 'top')
            bridge.next_unimported_machine({'auto': False, 'store': 'saiwaichou'})
            self.assertFalse(bridge._completed)
            bridge.next_unimported_machine({'auto': True, 'store': 'saiwaichou'})
        starter = self.starter()
        starter.step(bridge, FakeWindow(LIST['saiwaichou']))
        with mock.patch('meruhen_sao.Follow.start', return_value=None):   # 続けて取るSAOが無いとき（ある時は test_meruhen_sao）
            self.assertTrue(bi.close_when_finished(bridge, mock.Mock(), self.tmp.name, 'w1', starter))
        self.assertEqual(self.read()['checked_cutoff'], 999)

    def test_close_after_last_tick_publishes_completion_before_destroy(self):
        bridge = bi._Bridge(Path(self.tmp.name) / 'db.sqlite3', Path(self.tmp.name), __file__)
        starter = self.starter()
        starter.report('running', '取り込み中')
        # 監視のページ確認を終えた直後、次の監視を待たずに非同期の一覧照合が完了する。
        bridge._complete_capture('取り込み完了', 3.5, ('saiwaichou', DAY, 123))
        window = mock.Mock()
        window.destroy.side_effect = lambda: self.assertEqual(self.read()['checked_cutoff'], 123)
        # 状態ファイルが一時的に書けない場合は閉じる前に再試行する。
        with mock.patch.object(bi, 'atomic_writer', side_effect=PermissionError('使用中')):
            self.assertFalse(bi.close_when_finished(bridge, window, self.tmp.name, 'w1', starter))
        window.destroy.assert_not_called()
        self.assertTrue(bi.close_when_finished(bridge, window, self.tmp.name, 'w1', starter))
        window.destroy.assert_called_once()
        self.assertEqual(self.read()['state'], 'done')

    def test_verified_peer_retires_only_finished_auto_save_navigation(self):
        for in_memory in (False, True):
            with self.subTest(in_memory=in_memory):
                bridge = bi._Bridge(Path(self.tmp.name) / 'db.sqlite3', Path(self.tmp.name), __file__)
                bridge._signal_path = Path(self.tmp.name) / 'signal.json'
                bridge.set_auto_capture(True, 3.5, DAY, 'bottom')
                cutoff = bi.stale_capture_cutoff(DAY, bridge._fresh_since)
                revision = bridge.get_auto_capture()['revision']
                payload = {'message': '保存しました', 'next_url': LIST['saiwaichou']}
                if in_memory:
                    bridge._pending_advance = (payload, revision, bridge._auto_session - 1, LIST['saiwaichou'])
                    self.assertFalse(bridge._accept_peer_completion(DAY, cutoff, '完了', True))
                    bridge._pending_advance = (payload, revision, bridge._auto_session, LIST['saiwaichou'])
                else:
                    bridge._signal_path.write_text(json.dumps(payload), encoding='utf-8')
                    self.assertFalse(bridge._accept_peer_completion(DAY, cutoff, '完了', True))
                    self.assertTrue(bridge._signal_path.exists(), '手動保存の通知は消さない')
                    bridge._advance_generation, bridge._advance_session = revision, bridge._auto_session
                child = mock.Mock()
                bridge._children = [child]
                child.poll.return_value = None
                self.assertFalse(bridge._accept_peer_completion(DAY, cutoff, '完了', True))
                child.poll.return_value = 0
                self.assertFalse(bridge._accept_peer_completion(DAY, cutoff - 1, '完了', True))
                self.assertTrue(bridge._accept_peer_completion(DAY, cutoff, '完了', True))
                self.assertIsNone(bridge._pending_advance)
                self.assertFalse(bridge._signal_path.exists())

    def test_skips_and_unknown_capture_time_cannot_certify_peer_completion(self):
        bridge = bi._Bridge(Path(self.tmp.name) / 'db.sqlite3', Path(self.tmp.name), __file__)
        bridge.set_auto_capture(True, 3.5, DAY, 'top')
        machine = {'name': '甲', 'count': 1, 'url': LIST['saiwaichou'].replace('rack_info_kt', 'standlist_slot')
                   + '&machine_name=' + quote('甲')}
        payload = {'store': 'saiwaichou', 'machines': [machine], 'auto': True}
        for skipped in (False, True):
            with self.subTest(skipped=skipped):
                if skipped:
                    url = bi.with_target_date(machine['url'], DAY)
                    bridge._shared_empty_tables.remember('saiwaichou', DAY, bi.empty_table_link(url, 'saiwaichou', DAY),
                                                         bridge._fresh_since.timestamp())
                with mock.patch.object(bi, 'machine_progress', return_value={} if skipped else {'甲': (1, 1)}), \
                        mock.patch.object(bi, 'machine_last_capture', return_value={}):
                    answer = json.loads(bridge._next_unimported_machine(payload))
                self.assertEqual(answer['reason'], 'all_done')
                self.assertIsNone(answer.get('capture_floor'))

    def test_two_windows_must_agree_on_the_current_list_and_which_machine_has_no_racks(self):
        folder = Path(self.tmp.name)
        bridge = bi._Bridge(folder / 'db.sqlite3', folder, __file__)
        bridge.set_auto_capture(True, 3.5, DAY, 'top')
        starter = bi.BulkStart('saiwaichou', DAY, 'top', self.status, peers=('a', 'a', 'b'))
        starter.started = True
        first = bi.BulkStart('saiwaichou', DAY, 'bottom', self.status.with_name('a.json'))
        second = bi.BulkStart('saiwaichou', DAY, 'tenth', self.status.with_name('b.json'))
        cutoff = bi.stale_capture_cutoff(DAY, bridge._fresh_since)
        page = FakeWindow('about:blank')
        scope = dict(machines=['甲', '乙'], without_racks=['乙'], empty_links=['乙のリンク'])
        first.report('done', '完了', cutoff, scope)
        starter.step(bridge, page)
        self.assertIsNone(bridge._completed)
        second.report('done', '完了', cutoff, dict(machines=['甲', '乙', '丙'], without_racks=['乙']))
        starter.step(bridge, page)
        self.assertIsNone(bridge._completed)
        second.report('done', '完了', cutoff - 1, scope)
        starter.step(bridge, page)
        self.assertIsNone(bridge._completed)
        second.report('done', '完了', cutoff, dict(scope, empty_links=['乙の別リンク']))
        starter.step(bridge, page)
        self.assertIsNone(bridge._completed)
        second.report('done', '完了', cutoff, scope)
        self.assertFalse(starter.step(bridge, page))
        self.assertIn('2窓で台情報がない機種を確認', bridge._completed)
        self.assertEqual(page.loads, [])

    def test_verified_list_can_include_an_explicit_no_racks_observation_from_this_run(self):
        from core import Store
        folder = Path(self.tmp.name)
        db = Store(folder / 'db.sqlite3')
        try:
            db.save([dict(store='saiwaichou', kind_code=21, day=DAY, machine='甲', rack=1,
                          games=499, bb=0, rb=0, max_hold=0, captured_at=datetime.now().astimezone().isoformat())])
        finally:
            db.close()
        bridge = bi._Bridge(folder / 'db.sqlite3', folder, __file__)
        bridge.set_auto_capture(True, 3.5, DAY, 'top')
        machines = [{'name': name, 'count': 1, 'url': LIST['saiwaichou'].replace('rack_info_kt', 'standlist_slot')
                     + '&machine_name=' + quote(name)}
                    for name in ('甲', '乙')]
        empty_url = bi.with_target_date(machines[1]['url'], DAY)
        bridge.skip_machine_without_racks(dict(store='saiwaichou', day=DAY, machine='乙', url=empty_url))
        result = json.loads(bridge.next_unimported_machine(dict(store='saiwaichou', machines=machines, auto=True)))
        self.assertEqual(result['reason'], 'all_done')
        self.assertIsNotNone(result['capture_floor'])
        self.assertEqual(result['checked_list'], dict(machines=['乙', '甲'], without_racks=['乙'],
                                                     empty_links=[bi.empty_table_link(empty_url, 'saiwaichou', DAY)]))

    def test_missing_graph_without_link_is_local_completion_only(self):
        from core import Store
        db_path = Path(self.tmp.name) / 'db.sqlite3'
        db = Store(db_path)
        try:
            db.save([dict(store='saiwaichou', kind_code=21, day=DAY, machine='甲', rack=1,
                          games=500, bb=3, rb=2, max_hold=100)])
        finally:
            db.close()
        bridge = bi._Bridge(db_path, Path(self.tmp.name), __file__)
        bridge.set_auto_capture(True, 3.5, DAY, 'top')
        machine = {'name': '甲', 'count': 1, 'rack_scope': [1],
                   'url': LIST['saiwaichou'].replace('rack_info_kt', 'standlist_slot')}
        answer = json.loads(bridge.next_unimported_machine({'store': 'saiwaichou', 'machines': [machine], 'auto': True}))
        self.assertEqual(answer['reason'], 'all_done')
        self.assertIn('個別リンクがない1番台', answer['message'])
        self.assertIsNone(bridge._completion_coverage)

    def test_peer_proof_does_not_mix_counts_and_times_from_different_saves(self):
        from core import Store
        db_path = Path(self.tmp.name) / 'db.sqlite3'
        writer = Store(db_path)
        self.addCleanup(writer.close)
        writer.db.execute('PRAGMA journal_mode=WAL')
        row = dict(store='saiwaichou', kind_code=21, day=DAY, machine='甲', rack=1, games=20,
                   bb=0, rb=0, max_hold=0, captured_at='2000-01-01T12:00:00+09:00')
        writer.save([row], log_candidates=False)
        bridge = bi._Bridge(db_path, Path(self.tmp.name), __file__)
        bridge.set_auto_capture(True, 3.5, DAY, 'top')
        original = bi.machine_progress

        def save_after_counts(*args):
            counts = original(*args)
            self.assertEqual(counts['甲'], (1, 1))  # 古い表は当たり0回
            writer.save([dict(row, games=500, bb=3, captured_at=bridge._fresh_since.isoformat())],
                        log_candidates=False)
            return counts

        machine = {'name': '甲', 'count': 1, 'url': LIST['saiwaichou'].replace('rack_info_kt', 'standlist_slot')}
        with mock.patch.object(bi, 'machine_progress', side_effect=save_after_counts):
            answer = json.loads(bridge.next_unimported_machine({'store': 'saiwaichou', 'machines': [machine], 'auto': True}))
        self.assertEqual(answer['reason'], 'table')
        self.assertIsNone(bridge._completed)
        self.assertEqual(original(writer, 'saiwaichou', DAY)['甲'], (0, 1))  # 新しい表はグラフが必要

    def test_challenge_while_running_waits_and_resumes_without_pressing_start_again(self):
        bridge, window, starter = FakeBridge(), FakeWindow(LIST['saiwaichou']), self.starter()
        window.probe = {'kind': 'machines'}
        starter.step(bridge, window)
        self.assertTrue(starter.started)
        window.wait = {'error': 'ON・確認画面で待機中。手動で確認してください。'}
        self.assertFalse(starter.step(bridge, window))
        self.assertEqual(self.read()['state'], 'auth')
        # 読み込み直した直後で判定の部品がまだ無い：認証待ちのまま、移動もしない
        window.wait, window.missing = None, True
        window.url = bi.BROWSER_URLS['saiwaichou']
        starter.step(bridge, window)
        self.assertEqual((self.read()['state'], window.loads), ('auth', []))
        window.missing = False
        # 認証後も入口からは移動せず、利用者が取り込み対象に戻したら再開する。
        bridge._documents += 1
        self.assertFalse(starter.step(bridge, window))
        self.assertEqual((self.read()['state'], window.loads), ('auth', []))
        window.url = LIST['saiwaichou'].replace('rack_info_kt/', 'standgraph/') + '&rack_no=1'
        window.probe = {'kind': 'graph'}
        bridge.auto['message'] = 'ON・確認画面の終了後に次へ進みます'  # 前の状態文が残っていても待ち続けない
        self.assertTrue(starter.step(bridge, window))
        self.assertEqual(self.read()['state'], 'running')
        self.assertEqual(window.loads, [])
        self.assertEqual(bridge.calls, [(True, 3.5, DAY, 'bottom')])

    def test_running_window_reports_manual_stop(self):
        bridge, window, starter = FakeBridge(), FakeWindow(LIST['saiwaichou']), self.starter()
        window.probe = {'kind': 'machines'}
        starter.step(bridge, window)
        bridge.auto['enabled'] = False  # 利用者が窓の停止ボタンを押した
        self.assertTrue(starter.step(bridge, window))  # 対象ページでの手動保存通知は止めない
        self.assertEqual(self.read()['state'], 'stopped')

    def test_connection_failure_before_start_is_stopped(self):
        bridge, window, starter = FakeBridge(), FakeWindow(bi.BROWSER_URLS['saiwaichou']), self.starter()
        bridge._connection.failure = {'message': 'ページの通信に失敗しました。'}
        starter.step(bridge, window)
        self.assertEqual(self.read()['state'], 'stopped')
        self.assertEqual(window.loads, [])

    def test_real_bridge_starts_on_the_given_store_and_accepts_the_shared_day(self):
        bridge = bi._Bridge(Path(self.tmp.name) / 'db.sqlite3', Path(self.tmp.name), __file__,
                            start_url=bi.BROWSER_URLS['saiwaichou'])
        self.assertEqual(bridge._start_url, bi.BROWSER_URLS['saiwaichou'])
        state = bridge.set_auto_capture(True, 3.5, DAY, 'bottom')
        self.assertTrue(state['enabled'])
        self.assertEqual((state['target_day'], state['direction']), (DAY, 'bottom'))
        bridge.set_auto_capture(False, 3.5)


class PageAndArgsTests(unittest.TestCase):
    def test_page_kind(self):
        host = bi.BROWSER_URLS['saiwaichou'].split('/saiwaichou/')[0]
        self.assertEqual(bi.page_kind(host + '/saiwaichou/rack_info_kt/?kind_code=21', 'saiwaichou'), 'list')
        self.assertEqual(bi.page_kind(host + '/saiwaichou/rack_info_kt?kind_code=21', 'saiwaichou'), 'list')
        self.assertEqual(bi.page_kind(host + '/saiwaichou/rack_info_kt/?kind_code=4', 'saiwaichou'), 'store_page')
        self.assertEqual(bi.page_kind(host + '/saiwaichou/rack_info', 'saiwaichou'), 'store_page')
        self.assertEqual(bi.page_kind(host + '/saiwaichou/standlist_slot/?kind_code=21&machine_name=A', 'saiwaichou'), 'capture')
        self.assertEqual(bi.page_kind(host + '/saiwaichou/standgraph/?rack_no=1', 'saiwaichou'), 'capture')
        self.assertEqual(bi.page_kind(host + '/nagamachiminami/rack_info', 'saiwaichou'), 'other_store')
        self.assertEqual(bi.page_kind('https://example.com/x', 'saiwaichou'), 'outside')
        self.assertEqual(bi.page_kind('', 'saiwaichou'), 'outside')

    def test_order_for_direction(self):
        items = [f'M{i}' for i in range(1, 31)]
        self.assertEqual(bi.order_for_direction(items, 'top'), items)
        self.assertEqual(bi.order_for_direction(items, 'bottom'), items[::-1])
        for direction, position in (('tenth', 10), ('seventeenth', 17), ('twenty-eighth', 28)):
            with self.subTest(direction=direction):
                # 指定位置から下へ進み、末尾のあとは先頭から残りを探す。
                self.assertEqual(bi.order_for_direction(items, direction), items[position-1:] + items[:position-1])
                self.assertEqual(bi.order_for_direction(items[:4], direction), ['M4', 'M1', 'M2', 'M3'])
                self.assertEqual(bi.order_for_direction([], direction), [])

    def test_next_machine_follows_the_selected_start_position(self):
        import tempfile as _t
        from core import Store
        folder = Path(_t.mkdtemp())
        self.addCleanup(lambda: __import__('shutil').rmtree(folder, ignore_errors=True))
        Store(folder / 'db.sqlite3').close()
        bridge = bi._Bridge(folder / 'db.sqlite3', folder, __file__)
        host = bi.BROWSER_URLS['saiwaichou'].split('/saiwaichou/')[0]
        machines = [{'name': f'M{i}', 'url': f'{host}/saiwaichou/standlist_slot/?kind_code=21&machine_name=M{i}', 'count': 1}
                    for i in range(1, 31)]
        for direction, name in (('tenth', 'M10'), ('seventeenth', 'M17'), ('twenty-eighth', 'M28')):
            with self.subTest(direction=direction):
                bridge.set_target_day(DAY, direction)
                result = json.loads(bridge._next_unimported_machine({
                    'store': 'saiwaichou', 'day': DAY, 'kind_code': '21', 'machines': machines}))
                self.assertEqual(result.get('machine'), name, result)

    def test_session_args(self):
        positional, store, bulk, slot = bi.parse_session_args(['db', 'rep', 'abc', '--store', 'saiwaichou',
                                                               '--day', DAY, '--direction', 'bottom', '--slot', '3'])
        self.assertEqual((positional, store, bulk, slot), (['db', 'rep', 'abc'], 'saiwaichou',
                                                           {'day': DAY, 'direction': 'bottom'}, 3))
        self.assertEqual(bi.parse_session_args(['db', 'rep', 'abc']), (['db', 'rep', 'abc'], None, None, 0))
        self.assertEqual(bi.parse_session_args(['db', 'rep', 'abc', '--store', 'saiwaichou'])[1:3], ('saiwaichou', None))
        for bad in (['--store', 'x'], ['--day', DAY], ['--store', 'saiwaichou', '--day', DAY, '--direction', 'side'],
                    ['--store', 'saiwaichou', '--day', 'x', '--direction', 'top'], ['--store']):
            with self.assertRaises(ValueError, msg=bad):
                bi.parse_session_args(bad)

    def test_bulk_windows_count_as_meruhen_capture_windows(self):
        self.assertEqual(forward_validation.window_source('メルヘン'), 'meruhen')
        self.assertEqual(forward_validation.window_source('メルヘン（幸町・下）'), 'meruhen')
        self.assertEqual(forward_validation.window_source('サイトセブン'), 'pscube')
        self.assertEqual(forward_validation.window_source('アナスロ'), 'other')

    def test_business_day_is_decided_at_3am(self):
        self.assertEqual(bi.today_iso(datetime(2026, 11, 28, 2, 59)), '2026-11-27')
        self.assertEqual(bi.today_iso(datetime(2026, 11, 28, 3, 0)), '2026-11-28')


class FakeProcess:
    def __init__(self, command, pid):
        self.command = command
        self.pid = pid
        self.birth = f'created:{pid}'
        self.code = None

    def poll(self):
        return self.code


class BulkLauncherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.days = iter(['2026-11-27'] + ['2026-11-28'] * 5)
        self.processes = []
        self.by_pid = {}
        patcher = mock.patch.object(meruhen_bulk_registry, 'process_birth', side_effect=self.birth)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.launcher = self.new_launcher(today=lambda: next(self.days))

    def birth(self, pid):
        p = self.by_pid.get(pid)
        return p.birth if p is not None and p.poll() is None else None

    def popen(self, command):
        process = FakeProcess(command, len(self.processes) + 1)
        self.processes.append(process)
        self.by_pid[process.pid] = process
        return process

    def new_launcher(self, today=lambda: '2026-11-27'):
        return meruhen_bulk.BulkLauncher(self.data, lambda wid: ['python', 'browser_import.py', 'db', 'rep', wid],
                                         self.popen, today=today)

    def options(self, process):
        c = process.command
        return c[c.index('--store') + 1], c[c.index('--day') + 1], c[c.index('--direction') + 1], c[c.index('--slot') + 1]

    def test_one_press_opens_three_windows_per_store_in_order_with_one_shared_day(self):
        started, skipped, failed = self.launcher.launch()
        self.assertEqual((skipped, failed), ([], []))
        self.assertEqual([self.options(p) for p in self.processes], [
            ('nagamachiminami', '2026-11-27', 'top', '0'), ('nagamachiminami', '2026-11-27', 'bottom', '1'),
            ('nagamachiminami', '2026-11-27', 'tenth', '2'),
            ('saiwaichou', '2026-11-27', 'top', '3'), ('saiwaichou', '2026-11-27', 'bottom', '4'),
            ('saiwaichou', '2026-11-27', 'tenth', '5')])
        self.assertEqual([w.label for w in started], ['長町南・上', '長町南・下', '長町南・10機種目から',
                                                      '幸町・上', '幸町・下', '幸町・10機種目から'])
        self.assertEqual(len({w.window_id for w in started}), 6)
        self.assertTrue(all(p.command[4] == w.window_id for p, w in zip(self.processes, started)))
        for process, window in zip(self.processes, started):
            _, _, bulk, _ = bi.parse_session_args(process.command[2:])
            self.assertEqual(set(bulk['peers']), {peer.window_id for peer in started
                                                  if peer.store == window.store and peer is not window})

    def test_waiting_between_launches_never_starts_the_next_slot_early(self):
        slots = self.launcher.launch_slots()
        first, _, _ = next(slots)
        self.assertEqual(len(self.processes), 1)
        self.launcher.today = lambda: self.fail('予約済みの窓は日付を取り直さない')
        second, _, _ = next(slots)
        self.assertEqual(len(self.processes), 2)
        self.assertEqual(second.day, first.day)
        slots.close()  # 親画面を終了しても起動前の4窓は開かない
        self.assertEqual(len(self.launcher.registry.entries()), 2)

    def test_pressing_again_does_not_open_running_windows_twice(self):
        self.days = iter(['2026-11-27'] * 3)
        self.launcher.today = lambda: next(self.days)
        self.launcher.launch()
        started, skipped, _ = self.launcher.launch()
        self.assertEqual((started, skipped), ([], ['長町南・上', '長町南・下', '長町南・10機種目から',
                                                  '幸町・上', '幸町・下', '幸町・10機種目から']))
        self.assertEqual(len(self.processes), 6)
        self.processes[4].code = 0  # 幸町・下だけ閉じた
        started, skipped, _ = self.launcher.launch()
        self.assertEqual([w.label for w in started], ['幸町・下'])
        self.assertEqual(len(skipped), 5)
        self.assertEqual(len(self.processes), 7)

    def test_window_running_at_press_is_not_reopened_if_it_finishes_during_the_delay(self):
        self.launcher.today = lambda: '2026-11-27'
        self.launcher.launch()
        self.processes[0].code = self.processes[1].code = 0
        slots = self.launcher.launch_slots()
        skipped = [next(slots) for _ in range(4)]
        self.assertTrue(all(window is None and error is None for window, _, error in skipped))
        window, _, _ = next(slots)
        self.assertEqual(window.label, '長町南・上')
        self.processes[-2].code = 0  # 開始時には動いていた幸町・10機種目が完了
        self.assertEqual([w.label for w, _, _ in slots], ['長町南・下'])
        self.assertEqual(len(self.processes), 8)

    def test_one_failed_launch_does_not_stop_the_others(self):
        def popen(command):
            if 'nagamachiminami' in command and 'bottom' in command:
                raise OSError('起動できません')
            return self.popen(command)
        self.launcher.popen = popen
        started, _, failed = self.launcher.launch()
        self.assertEqual([w.label for w in started], ['長町南・上', '長町南・10機種目から', '幸町・上', '幸町・下', '幸町・10機種目から'])
        self.assertEqual([label for label, _ in failed], ['長町南・下'])
        started, skipped, failed = self.new_launcher().launch()
        self.assertEqual([w.label for w in started], ['長町南・下'])
        self.assertEqual(len(skipped), 5)
        self.assertFalse(failed)

    def test_restart_recovers_all_six_and_reopens_only_the_vacant_slot(self):
        started, _, _ = self.launcher.launch()
        reopened = self.new_launcher()
        restored = reopened.recover()
        self.assertEqual([w.window_id for w in restored], [w.window_id for w in started])
        self.assertTrue(all(w.alive() for w in restored))
        self.assertEqual(reopened.recover(), [])
        self.assertEqual(len(reopened.launch()[1]), 6)

        self.processes[4].code = 1
        self.assertFalse(restored[4].alive())
        started, skipped, failed = reopened.launch()
        self.assertEqual([w.label for w in started], ['幸町・下'])
        self.assertEqual(len(skipped), 5)
        self.assertFalse(failed)

    def test_parent_reopened_during_startup_follows_the_actual_child(self):
        started, _, _ = self.launcher.launch()
        reopened = self.new_launcher()
        restored = reopened.recover()[0]
        boot = started[0].process
        child = self.popen(['child'])
        with mock.patch.object(os, 'getpid', return_value=child.pid), mock.patch.object(os, 'getppid', return_value=boot.pid):
            self.assertTrue(reopened.registry.admits(restored.key, restored.window_id))
        boot.code = 0
        for launcher, window in ((reopened, restored), (self.launcher, started[0])):
            self.assertEqual(launcher.recover(), [])
            self.assertTrue(window.alive())
            self.assertEqual(window.process.pid, child.pid)

    def test_child_exiting_during_identity_check_does_not_reserve_the_slot(self):
        registry = self.launcher.registry
        key = ('nagamachiminami', '2026-11-27', 'top')
        child = self.popen(['test'])

        def reuse_pid(_):
            child.code = 1
            return 'a-different-process-reusing-the-pid'

        with mock.patch.object(meruhen_bulk_registry, 'process_birth', side_effect=reuse_pid):
            with self.assertRaisesRegex(OSError, '起動直後に終了'):
                registry.launch(key, 'test-id', lambda: child)
        self.assertEqual(registry.entries(), [])

    def test_reading_the_register_does_not_wait_for_a_window_being_registered(self):
        # 2026-12-23：一覧を読むだけでも書き込みの鍵を取り、3秒で諦めて `database is locked` が残っていた（12/18 0:33〜0:37）。
        registry = self.launcher.registry
        registry.launch(('nagamachiminami', '2026-11-27', 'top'), 'first', lambda: self.popen(['test']))
        registry.launch(('nagamachiminami', '2026-11-27', 'bottom'), 'second', lambda: self.popen(['test']))
        with registry._transaction():
            started = time.monotonic()
            self.assertEqual([entry.window_id for entry in registry.entries()], ['first', 'second'])
            self.assertEqual(registry.peer_ids('first'), ('second',))
            self.assertTrue(registry.has_pending())
            self.assertLess(time.monotonic() - started, 1)

    def test_reading_an_empty_register_file_is_an_empty_register(self):
        registry = self.launcher.registry
        registry.path.parent.mkdir(parents=True, exist_ok=True)
        registry.path.touch()
        self.assertEqual((registry.entries(), registry.peer_ids('x'), registry.has_pending()), ([], (), False))

    def test_two_launchers_start_only_one_process_per_slot(self):
        gate = threading.Barrier(2)

        def start():
            launcher = self.new_launcher()
            gate.wait(timeout=5)
            return launcher.launch()

        with ThreadPoolExecutor(2) as pool:
            attempts = [pool.submit(start) for _ in range(2)]
            a, b = [attempt.result(timeout=15) for attempt in attempts]
        self.assertEqual(len(a[0]) + len(b[0]), 6)
        self.assertEqual(len(a[1]) + len(b[1]), 6)
        self.assertEqual(a[2] + b[2], [])
        self.assertEqual(len(self.new_launcher().recover()), 6)

    def test_old_status_and_reused_pid_do_not_occupy_a_slot(self):
        status = bi.bulk_status_path(self.data, 'old-status')
        status.parent.mkdir()
        status.write_text(json.dumps({'state': 'running', 'pid': os.getpid(), 'store': 'nagamachiminami',
                                      'direction': 'top', 'day': '2026-11-27'}), encoding='utf-8')
        self.assertEqual(self.launcher.recover(), [])
        self.launcher.launch()
        self.processes[0].birth = 'a-different-process-reusing-the-pid'
        reopened = self.new_launcher()
        self.assertFalse(reopened.recover()[0].alive())
        started, skipped, failed = reopened.launch()
        self.assertEqual([w.label for w in started], ['長町南・上'])
        self.assertEqual(len(skipped), 5)
        self.assertEqual(failed, [])

    def test_closed_windows_wait_for_a_parent_and_only_one_parent_can_receive_the_last_close(self):
        self.launcher.launch()
        a = self.new_launcher()
        b = self.new_launcher()
        for process in self.processes:
            process.code = 0
        restored = a.recover()
        self.assertEqual(len(b.recover()), 6)
        self.assertTrue(a.registry.has_pending())
        for w in restored:
            self.assertFalse(w.alive())
        for w in restored[:-1]:
            self.assertEqual(a.registry.finish(w.window_id), (True, True))
        self.assertEqual(b.registry.finish(restored[0].window_id), (False, True))
        self.assertEqual(b.registry.finish(restored[-1].window_id), (True, False))
        self.assertEqual(a.registry.finish(restored[-1].window_id), (False, False))
        self.assertFalse(a.registry.has_pending())

    def test_status_lines(self):
        started, _, _ = self.launcher.launch()
        up, down, _tenth, s_up, s_down, _s_tenth = started
        self.assertEqual(up.text(self.data), ('preparing', '長町南・上　準備中（取り込み窓を開いています）'))
        bi.BulkStart('nagamachiminami', up.day, 'bottom', bi.bulk_status_path(self.data, down.window_id)).report(
            'auth', '人間認証の画面です。')
        self.assertEqual(down.text(self.data), ('auth', '長町南・下　人間認証待ち（人間認証の画面です。）'))
        # 自分で閉じた（完了の知らせあり）→完了、×で閉じた→中断
        self.processes[3].code = 0
        from file_io import write_notice
        write_notice(bi.finished_path(self.data, s_up.window_id), '完了の文')
        self.assertEqual(s_up.status(self.data), ('done', ''))
        s_up.finished = bi.take_finished_message(self.data, s_up.window_id)
        self.assertEqual(s_up.status(self.data), ('done', '完了の文'))
        self.processes[4].code = 1
        self.assertEqual(s_down.status(self.data), ('stopped', '窓が閉じられました'))
        self.assertEqual([w.label for w in self.launcher.rows()], ['長町南・上', '長町南・下', '長町南・10機種目から',
                                                                   '幸町・上', '幸町・下', '幸町・10機種目から'])


class BulkChildAdmissionTests(unittest.TestCase):
    def test_child_waits_for_commit_and_refuses_a_rolled_back_launch(self):
        marker_code = (
            'from pathlib import Path; import sys; from meruhen_bulk_registry import BulkRegistry; '
            'folder, ident, *key = sys.argv[1:]; '
            'sys.exit(0 if BulkRegistry(Path(folder)).admits(key, ident) else 7)'
        )
        key = ('nagamachiminami', '2026-11-27', 'top')
        with tempfile.TemporaryDirectory() as folder:
            registry = meruhen_bulk_registry.BulkRegistry(folder)
            children = []

            def spawn(ident):
                child = subprocess.Popen([sys.executable, '-B', '-c', marker_code, folder, ident, *key],
                                         cwd=Path(meruhen_bulk_registry.__file__).parent)
                children.append(child)
                return child

            def interrupted_launch():
                spawn('rolled-back')
                raise OSError('起動の確定に失敗')

            try:
                with self.assertRaises(OSError):
                    registry.launch(key, 'rolled-back', interrupted_launch)
                self.assertEqual(children[0].wait(timeout=10), 7)
                self.assertEqual(registry.entries(), [])
                child = registry.launch(key, 'committed', lambda: spawn('committed'))
                self.assertEqual(child.wait(timeout=10), 0)
                self.assertEqual(registry.entries()[0].poll(), 0)
            finally:
                for child in children:
                    if child.poll() is None:
                        child.terminate()
                    child.wait(timeout=10)


if __name__ == '__main__':
    unittest.main()
