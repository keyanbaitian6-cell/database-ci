"""取り込み窓が止まった・閉じた理由の記録（A）と、取り込み中のポートの見張り（B）。2026-12-06 利用者「AとBを入れて」。

12/5分のメルヘン一括取り込みで、6窓のうち4窓が「認証・確認の画面」のまま閉じたが、サイトの確認画面・通信エラー・
ブラウザの異常・×で閉じた、のどれかを記録から決められなかった。同じ時間に Windows が「通信用の番号が足りない」と
記録していた（Tcpip 4266・4231）。
"""
import json
import os
import sys
import tempfile
import threading
import types
import unittest
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import browser_import as bi
import meruhen_bulk
import port_watch
from pscube_connection import BrowserConnection, install_webview2_handlers, process_failure
from site777_browser import DiagnosticLog
from test_meruhen_bulk import DAY, LIST, FakeBridge, FakeWindow
from test_pscube_auto import Handlers

HOST_URL = f'https://{bi.HOST}'


def read_log(folder, name=bi.BROWSER_LOG):
    path = Path(folder) / 'logs' / name
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()] if path.exists() else []


class PagePlaceTests(unittest.TestCase):
    def test_place_keeps_only_the_location_never_the_query(self):
        self.assertEqual(bi.page_place(f'{HOST_URL}/cdn-cgi/challenge-platform/h/b?__cf_chl_tk=SECRET#x'),
                         '/cdn-cgi/challenge-platform/h/b')
        self.assertEqual(bi.page_place('https://other.example.jp/verify?token=SECRET'), 'other.example.jp/verify')
        self.assertEqual(bi.page_place('data:text/html;base64,AAAA'), 'ブラウザの画面 data:')
        self.assertEqual(bi.page_place(''), '不明')
        self.assertEqual(bi.page_place(None), '不明')
        long = bi.page_place(f'{HOST_URL}/' + 'a' * 100)
        self.assertEqual(len(long), 60)
        self.assertTrue(long.endswith('…'))

    def test_only_failures_that_break_the_page_get_a_message(self):
        message = bi.browser_failure_message({'process': 'RenderProcessExited', 'reason': 'OutOfMemory'})
        self.assertIn('ブラウザの表示部分が異常終了しました（理由：メモリ不足）', message)
        self.assertIn('閉じた窓だけ開き直します', message)
        self.assertIn('ブラウザが異常終了しました', bi.browser_failure_message({'process': 'BrowserProcessExited'}))
        self.assertIn('（理由：NewReason）', bi.browser_failure_message({'process': 'RenderProcessExited',
                                                                         'reason': 'NewReason'}))
        for kind in ('FrameRenderProcessExited', 'GpuProcessExited', 'UtilityProcessExited',
                     'RenderProcessUnresponsive', 'Unknown'):
            self.assertIsNone(bi.browser_failure_message({'process': kind, 'reason': 'Crashed'}), kind)

    def test_process_failure_reads_what_the_webview2_version_has(self):
        info = process_failure(types.SimpleNamespace(ProcessFailedKind='RenderProcessExited', Reason='Crashed',
                                                     ExitCode=-1073741819, ProcessDescription=''))
        self.assertEqual(info, {'process': 'RenderProcessExited', 'reason': 'Crashed', 'exit_code': -1073741819,
                                'description': None})
        self.assertEqual(process_failure(types.SimpleNamespace(ProcessFailedKind='BrowserProcessExited')),
                         {'process': 'BrowserProcessExited', 'reason': None, 'exit_code': None, 'description': None})


class BulkStartDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.status = self.data / bi.BULK_FOLDER / 'w1.json'
        self.log = DiagnosticLog(self.data, bi.BROWSER_LOG)

    def starter(self):
        starter = bi.BulkStart('saiwaichou', DAY, 'bottom', self.status)
        starter.note = lambda kind, **data: self.log.write(kind, window='幸町・下', id='w1', **data)
        return starter

    def read(self):
        return json.loads(self.status.read_text(encoding='utf-8'))

    def test_outside_page_shows_where_and_logs_the_place_without_the_query(self):
        starter = self.starter()
        bridge = FakeBridge()
        window = FakeWindow(f'{HOST_URL}/cdn-cgi/challenge?token=SECRET')
        self.assertFalse(starter.step(bridge, window))
        status = self.read()
        self.assertEqual(status['state'], 'auth')
        self.assertIn('認証・確認の画面です［/cdn-cgi/challenge］', status['message'])
        self.assertEqual((status['diagnostics'], status['closed_at']), (1, None))
        events = [e for e in read_log(self.data) if e['kind'] == 'state']
        self.assertEqual([(e['state'], e['place']) for e in events], [('auth', '/cdn-cgi/challenge')])
        self.assertNotIn('SECRET', (self.data / 'logs' / bi.BROWSER_LOG).read_text(encoding='utf-8'))
        self.assertEqual(events[0]['href'], f'{HOST_URL}/cdn-cgi/challenge?token')
        # 同じ画面のままなら記録を増やさない。別の場所へ移ったら1行足す。
        starter.step(bridge, window)
        window.url = 'https://other.example.jp/check'
        starter.step(bridge, window)
        self.assertEqual([e['place'] for e in read_log(self.data) if e['kind'] == 'state'],
                         ['/cdn-cgi/challenge', 'other.example.jp/check'])

    def test_state_changes_are_logged_once_each(self):
        starter = self.starter()
        bridge, window = FakeBridge(), FakeWindow(LIST['saiwaichou'])
        window.probe = {'kind': 'machines'}
        starter.report('preparing', '取り込み窓を開いています')
        starter.step(bridge, window)
        starter.step(bridge, window)
        self.assertEqual([e['state'] for e in read_log(self.data) if e['kind'] == 'state'], ['preparing', 'running'])

    def test_dead_page_stops_with_a_clear_message_until_the_next_navigation(self):
        # それまでは、表示部分が落ちたページで最後の表示（例：保存処理中・完了待ち）のまま黙って止まっていた。
        starter = self.starter()
        bridge, window = FakeBridge(), FakeWindow(LIST['saiwaichou'])
        window.probe = {'kind': 'machines'}
        self.assertTrue(starter.step(bridge, window))
        self.assertEqual(self.read()['state'], 'running')
        bridge._browser_failure = bi.browser_failure_message({'process': 'RenderProcessExited', 'reason': 'Crashed'})
        self.assertFalse(starter.step(bridge, window))
        status = self.read()
        self.assertEqual(status['state'], 'stopped')
        self.assertIn('ブラウザの表示部分が異常終了しました（理由：異常）', status['message'])
        self.assertEqual(meruhen_bulk.BulkWindow('saiwaichou', DAY, 'bottom', 'w1', None).text(self.data)[1],
                         '幸町・下　中断（' + status['message'] + '）')
        bridge._browser_failure = None  # 次の移動が始まった
        self.assertTrue(starter.step(bridge, window))
        self.assertEqual(self.read()['state'], 'running')

    def test_closed_marker_keeps_state_message_and_time(self):
        starter = self.starter()
        starter.report('auth', '人間認証の画面です。')
        before = self.read()
        starter.mark_closed()
        after = self.read()
        self.assertTrue(after['closed_at'])
        self.assertEqual({k: v for k, v in after.items() if k != 'closed_at'},
                         {k: v for k, v in before.items() if k != 'closed_at'})
        # 閉じたあとに遅れて書いても、閉じた印は消えない
        starter.report('stopped', '自動取り込みが止まりました。')
        self.assertTrue(self.read()['closed_at'])

    def test_closed_marker_without_any_earlier_status(self):
        starter = self.starter()
        self.assertTrue(starter.mark_closed())
        self.assertEqual((self.read()['state'], self.read()['message']), ('preparing', ''))


class WindowEndingTests(unittest.TestCase):
    """親画面の一覧：窓のプロセスが消えたときの文。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)

    def window(self, write=None, closed=False):
        window = meruhen_bulk.BulkWindow('nagamachiminami', DAY, 'top', 'w9',
                                         types.SimpleNamespace(poll=lambda: 1))
        if write is not None:
            starter = bi.BulkStart('nagamachiminami', DAY, 'top', bi.bulk_status_path(self.data, 'w9'))
            starter.report(*write)
            if closed:
                starter.mark_closed()
        return window

    def test_vanished_without_the_closed_marker_is_an_unexpected_end(self):
        window = self.window(('auth', '認証・確認の画面です［/x］。'))
        self.assertEqual(window.status(self.data), ('stopped', bi.UNEXPECTED_EXIT))

    def test_closed_by_the_user_keeps_the_old_wording(self):
        window = self.window(('auth', '認証・確認の画面です［/x］。'), closed=True)
        self.assertEqual(window.status(self.data), ('stopped', '窓が閉じられました'))

    def test_old_windows_without_diagnostics_are_not_called_unexpected(self):
        status = bi.bulk_status_path(self.data, 'w9')
        status.parent.mkdir(parents=True)
        status.write_text(json.dumps({'state': 'auth', 'message': '認証・確認の画面です。'}), encoding='utf-8')
        self.assertEqual(self.window().status(self.data), ('stopped', '窓が閉じられました'))
        self.assertEqual(self.window().status(self.data.parent / 'none'), ('stopped', '窓が閉じられました'))

    def test_stopped_reason_and_done_win_over_the_marker(self):
        self.assertEqual(self.window(('stopped', 'ページの通信に失敗しました。')).status(self.data),
                         ('stopped', 'ページの通信に失敗しました。'))
        self.assertEqual(self.window(('done', '完了の文')).status(self.data), ('done', ''))


class ObserverTests(unittest.TestCase):
    """WebView2 の知らせから、記録に渡すもの。P’s CUBE（observe なし）は今までどおり。"""

    def setUp(self):
        self.c = BrowserConnection(LIST['saiwaichou'], page_allowed=bi.is_allowed_url)
        self.core = types.SimpleNamespace(NavigationStarting=Handlers(), NavigationCompleted=Handlers(),
                                          WebResourceResponseReceived=Handlers(), ProcessFailed=Handlers())
        control = types.SimpleNamespace(CoreWebView2=self.core, NavigationStarting=Handlers(),
                                        NavigationCompleted=Handlers())
        self.control = control
        self.window = types.SimpleNamespace(native=types.SimpleNamespace(webview=control))
        self.seen = []

    def install(self, observe=True):
        return install_webview2_handlers(self.window, self.c, lambda: None,
                                         observe=(lambda kind, **data: self.seen.append((kind, data)))
                                         if observe else None)

    def completed(self, ok, error, number=1, status=None):
        args = types.SimpleNamespace(NavigationId=number, IsSuccess=ok, WebErrorStatus=error)
        if status is not None:
            args.HttpStatusCode = status
        self.control.NavigationCompleted.items[0](self.control, args)

    def test_failed_loads_are_observed_but_replacements_are_not(self):
        self.install()
        self.control.NavigationStarting.items[0](self.control, types.SimpleNamespace(Uri=LIST['saiwaichou'],
                                                                                    NavigationId=1))
        self.completed(False, 'OperationCanceled')
        self.completed(True, 'NoError')
        self.assertEqual(self.seen, [])
        self.completed(False, 'CannotConnect')
        self.assertEqual(self.seen, [('navigation_failed', {'error': 'CannotConnect', 'status': None,
                                                            'href': LIST['saiwaichou']})])
        self.assertIsNotNone(self.c.failure, '今までどおり通信エラーの画面を出す')

    def test_a_load_cut_off_by_the_next_navigation_is_marked_replaced_with_its_own_place(self):
        # 2026-12-07 洗い出し#6：窓を開いた直後の ConnectionAborted が毎回記録され、本当の失敗と見分けられなかった。
        self.install()
        start = self.control.NavigationStarting.items[0]
        start(self.control, types.SimpleNamespace(Uri=LIST['saiwaichou'] + '?kind_code', NavigationId=1))
        start(self.control, types.SimpleNamespace(Uri=LIST['saiwaichou'], NavigationId=2))
        self.completed(False, 'ConnectionAborted', number=1)
        self.assertEqual(self.seen, [('navigation_failed', {'error': 'ConnectionAborted', 'status': None,
                                                            'href': LIST['saiwaichou'] + '?kind_code',
                                                            'replaced': True})])
        self.completed(False, 'ConnectionAborted', number=2)  # いちばん新しい移動の失敗は、今までどおり
        self.assertEqual(self.seen[-1], ('navigation_failed', {'error': 'ConnectionAborted', 'status': None,
                                                               'href': LIST['saiwaichou']}))

    def test_document_http_errors_and_process_failures_are_observed(self):
        self.install()
        self.c.start(f'{HOST_URL}/saiwaichou/verify', 2)
        response = self.core.WebResourceResponseReceived.items[0]
        response(self.core, types.SimpleNamespace(Request=types.SimpleNamespace(Uri=f'{HOST_URL}/saiwaichou/verify'),
                                                  Response=types.SimpleNamespace(StatusCode=403)))
        response(self.core, types.SimpleNamespace(Request=types.SimpleNamespace(Uri=f'{HOST_URL}/img/a.png'),
                                                  Response=types.SimpleNamespace(StatusCode=404)))
        response(self.core, types.SimpleNamespace(Request=types.SimpleNamespace(Uri=f'{HOST_URL}/saiwaichou/x'),
                                                  Response=None))
        self.assertEqual(self.seen, [('http_error', {'status': 403, 'href': f'{HOST_URL}/saiwaichou/verify'})])
        self.core.ProcessFailed.items[0](self.core, types.SimpleNamespace(ProcessFailedKind='RenderProcessExited',
                                                                          Reason='OutOfMemory', ExitCode=7))
        self.assertEqual(self.seen[-1], ('process_failed', {'process': 'RenderProcessExited', 'reason': 'OutOfMemory',
                                                            'exit_code': 7, 'description': None}))

    def test_observer_failure_never_stops_the_window(self):
        install_webview2_handlers(self.window, self.c, lambda: None,
                                  observe=lambda kind, **data: (_ for _ in ()).throw(RuntimeError('x')))
        self.core.ProcessFailed.items[0](self.core, types.SimpleNamespace(ProcessFailedKind='GpuProcessExited'))
        self.c.start(LIST['saiwaichou'], 1)
        self.completed(False, 'Disconnected')
        self.assertIsNotNone(self.c.failure)

    def test_a_core_without_process_failed_still_opens_the_window(self):
        # 2026-12-06 全体ゲート：ProcessFailed の無い WebView2（試験の偽物）で、付けるときの例外が窓の起動を止めていた。
        del self.core.ProcessFailed
        self.install()
        self.control.NavigationStarting.items[0](self.control, types.SimpleNamespace(Uri=LIST['saiwaichou'],
                                                                                    NavigationId=1))
        self.completed(False, 'CannotConnect')
        self.assertEqual([kind for kind, _ in self.seen], ['navigation_failed'])

    def test_without_observer_process_failures_are_not_attached(self):
        refs = self.install(observe=False)
        self.assertEqual(self.core.ProcessFailed.items, [])
        self.assertEqual(len(refs), 6)


NETSTAT = '''
アクティブな接続

  プロトコル  ローカル アドレス      外部アドレス           状態            PID
  TCP         0.0.0.0:135            0.0.0.0:0              LISTENING       1984
  TCP         0.0.0.0:50000          0.0.0.0:0              LISTENING       77
  TCP         192.168.0.11:58371     23.35.101.100:80       TIME_WAIT       0
  TCP         192.168.0.11:58372     23.35.101.100:80       TIME_WAIT       0
  TCP         192.168.0.11:58373     40.79.150.125:443      TIME_WAIT       0
  TCP         192.168.0.11:60001     52.1.1.1:443           ESTABLISHED     500
  TCP         192.168.0.11:60002     52.1.1.1:443           ESTABLISHED     500
  TCP         192.168.0.11:60003     52.1.1.2:443           CLOSE_WAIT      600
  TCP         0.0.0.0:60100          0.0.0.0:0              バインド        700
  TCP         [::]:60101             [::]:0                 バインド        700
  TCP         [::1]:49999            [::1]:50001            ESTABLISHED     500
  UDP         0.0.0.0:53             *:*                                    4524
  UDP         0.0.0.0:55000          *:*                                    800
  UDP         [::]:55001             *:*                                    800
'''


class PortParseTests(unittest.TestCase):
    def test_counts_states_ephemeral_ports_and_owners(self):
        counts = port_watch.parse_netstat(NETSTAT)
        self.assertEqual(counts['tcp'], 11)
        self.assertEqual(counts['tcp_states'], {'TIME_WAIT': 3, 'ESTABLISHED': 3, 'LISTENING': 2, 'BOUND': 2,
                                                'CLOSE_WAIT': 1})
        # 49152 以上で、待ち受け（LISTENING）でないもの：TIME_WAIT 3・ESTABLISHED 2・CLOSE_WAIT 1・BOUND 2・::1 の1
        self.assertEqual(counts['tcp_ephemeral'], 9)
        self.assertEqual((counts['udp'], counts['udp_ephemeral']), (3, 2))
        self.assertEqual(counts['tcp_pids'].most_common(2), [(500, 3), (700, 2)])
        self.assertNotIn(0, counts['tcp_pids'], 'TIME_WAIT の PID 0 はプログラムに数えない')
        self.assertEqual(counts['time_wait_remote'].most_common(1), [('23.35.101.100:80', 2)])
        line = port_watch.summarize(counts, {500: 'msedgewebview2.exe'})
        self.assertEqual(line['tcp_top'][0], ['msedgewebview2.exe', 500, 3])
        self.assertEqual(line['tcp_top'][1], ['?', 700, 2])
        self.assertEqual(line['udp_top'][0], ['?', 800, 2])
        self.assertEqual(line['time_wait_top'][0], ['23.35.101.100:80', 2])
        json.dumps(line)  # 記録に書ける形

    def test_tasklist_names(self):
        text = '"svchost.exe","3376","Services","0","12,000 K"\r\n"python.exe","500","Console","1","9 K"\r\n'
        self.assertEqual(port_watch.parse_tasklist(text), {3376: 'svchost.exe', 500: 'python.exe'})

    def test_snapshot_reads_netstat_once_and_names_only_the_top(self):
        calls = []

        def run(command, **options):
            calls.append(command)
            return types.SimpleNamespace(stdout=NETSTAT.encode('utf-8'))

        with mock.patch.object(port_watch.sys, 'platform', 'linux'):
            line = port_watch.snapshot(run=run, names=lambda pids: {pid: f'p{pid}' for pid in pids})
        self.assertEqual(calls, [['netstat', '-anoq']])
        self.assertEqual(line['tcp_top'][0], ['p500', 500, 3])
        self.assertIn('seconds', line)
        self.assertEqual((line['dns_tcp_top'], line['dns_tcp_seen']), ([], 0), 'Windows 以外は DNS の持ち主を数えない')

    # 2026-12-17：取り込み中に DNS（53番）への TCP の TIME_WAIT が 800〜1,500 たまる。TIME_WAIT には持ち主が残らないので、
    # 短い間隔で一覧を読み、TIME_WAIT 以外の DNS への接続の持ち主を数えて残す。
    def test_dns_tcp_owners_counts_each_connection_once_and_skips_time_wait(self):
        polls = [
            [(2, 135, 0, 1992), (5, 50001, 53, 700), (11, 50002, 53, 0), (5, 50003, 443, 700)],
            [(5, 50001, 53, 700), (2, 50004, 53, 800)],          # 同じ接続は1本。SYN_SENT(2) も数える
            [(11, 50001, 53, 0), (8, 50005, 53, 700)],           # TIME_WAIT(11)・PID 0 は数えない
        ]
        now = [0.0]
        reads = []

        def read():
            reads.append(1)
            return polls[min(len(reads), len(polls)) - 1]

        def sleep(seconds):
            now[0] += seconds

        owners = port_watch.dns_tcp_owners(read, seconds=1.0, interval=0.5, clock=lambda: now[0], sleep=sleep)
        self.assertEqual(len(reads), 3)
        self.assertEqual(owners, Counter({700: 2, 800: 1}))

    def test_snapshot_names_dns_owners_and_keeps_going_when_they_cannot_be_read(self):
        def run(command, **options):
            return types.SimpleNamespace(stdout=NETSTAT.encode('utf-8'))

        named = []

        def names(pids):
            named.append(list(pids))
            return {pid: f'p{pid}' for pid in pids}

        line = port_watch.snapshot(run=run, names=names, dns=lambda: Counter({900: 4, 700: 1}))
        self.assertEqual(line['dns_tcp_top'], [['p900', 900, 4], ['p700', 700, 1]])
        self.assertEqual(line['dns_tcp_seen'], 5)
        self.assertIn(900, named[0])
        json.dumps(line)

        def broken():
            raise OSError('denied')

        line = port_watch.snapshot(run=run, names=names, dns=broken)
        self.assertEqual((line['dns_tcp_top'], line['dns_tcp_seen']), ([], 0))
        self.assertIn('denied', line['dns_tcp_error'])
        self.assertEqual(line['tcp_top'][0], ['p500', 500, 3])

    @unittest.skipUnless(sys.platform == 'win32', 'Windows の TCP の一覧')
    def test_read_tcp_rows_sees_our_own_listening_sockets_with_the_right_port_and_pid(self):
        import socket
        sockets = []
        try:
            v4 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            v4.bind(('127.0.0.1', 0))
            v4.listen()
            sockets.append(v4)
            wanted = {(2, v4.getsockname()[1], 0, os.getpid())}  # LISTENING は 2
            if socket.has_ipv6:
                try:
                    v6 = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
                    v6.bind(('::1', 0))
                    v6.listen()
                    sockets.append(v6)
                    wanted.add((2, v6.getsockname()[1], 0, os.getpid()))
                except OSError:
                    pass
            rows = set(port_watch.read_tcp_rows())
            self.assertLessEqual(wanted, rows)
        finally:
            for s in sockets:
                s.close()


class PortWatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.now = [1000.0]
        self.taken = []
        self.events = []
        self.wall = [datetime(2026, 12, 6, 21, 40, tzinfo=timezone.utc)]

    def watch(self, take=None, enabled=True):
        def default():
            self.taken.append(self.now[0])
            return {'tcp': 1, 'tcp_ephemeral': 1, 'udp': 0, 'udp_ephemeral': 0, 'tcp_top': [], 'udp_top': []}
        return port_watch.PortWatch(self.data, enabled=enabled, take=take or default, clock=lambda: self.now[0],
                                    start_thread=lambda target: target(), events=lambda: list(self.events),
                                    wall=lambda: self.wall[0])

    def kinds(self):
        return [e['kind'] for e in read_log(self.data, port_watch.LOG_NAME)]

    def test_watches_only_while_windows_are_open_and_a_while_after(self):
        watch = self.watch()
        self.assertFalse(watch.tick(False))
        self.assertEqual(self.kinds(), [])
        self.assertTrue(watch.tick(True))
        self.now[0] += 30
        self.assertTrue(watch.tick(False))  # 閉じた直後（書き出しの間）も見る
        self.now[0] += port_watch.LINGER_SECONDS
        self.assertFalse(watch.tick(False))
        self.now[0] += 30
        self.assertFalse(watch.tick(False))
        self.assertEqual(self.kinds(), ['watch_start', 'ports', 'ports', 'watch_end'])
        self.assertEqual(len(self.taken), 2)

    def test_windows_port_shortage_events_are_logged_once_and_sampling_speeds_up_for_a_minute(self):
        # 2026-12-07 洗い出し#5：6:42:45 の UDP 不足（4266）は、6:42:40 の数え（UDP 38）では見えなかった。
        before = {'record': 1, 'at': datetime(2026, 12, 6, 21, 30, tzinfo=timezone.utc), 'proto': 'tcp'}
        self.events = [before]
        watch = self.watch()
        watch.tick(True)
        self.assertEqual(watch.next_delay_ms(), port_watch.INTERVAL_SECONDS * 1000, '見張る前の記録は残さない')
        shortage = {'record': 2, 'at': datetime(2026, 12, 6, 21, 42, 45, tzinfo=timezone.utc), 'proto': 'udp'}
        self.events = [before, shortage]
        self.now[0] += 30
        watch.tick(True)
        self.now[0] += 5
        watch.tick(True)  # 同じ記録は2回残さない
        found = [e for e in read_log(self.data, port_watch.LOG_NAME) if e['kind'] == 'port_exhausted']
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]['proto'], found[0]['record']), ('udp', 2))
        self.assertTrue(found[0]['event_at'].startswith('2026-12-0'))
        self.assertIn('ports.exhausted', (self.data / 'errors.log').read_text(encoding='utf-8'))
        self.assertEqual(watch.next_delay_ms(), port_watch.BURST_INTERVAL_SECONDS * 1000)
        self.now[0] += port_watch.BURST_SECONDS
        self.assertEqual(watch.next_delay_ms(), port_watch.INTERVAL_SECONDS * 1000)

    def test_unreadable_event_log_does_not_stop_counting(self):
        watch = port_watch.PortWatch(self.data, enabled=True, take=lambda: {'tcp': 1}, clock=lambda: self.now[0],
                                     start_thread=lambda target: target(),
                                     events=lambda: (_ for _ in ()).throw(OSError('wevtutil が無い')))
        watch.tick(True)
        self.assertIn('ports', self.kinds())
        self.assertIn('ports.events', (self.data / 'errors.log').read_text(encoding='utf-8'))

    def test_wevtutil_xml_is_read_into_events(self):
        xml = ("<Event><System><Provider Name='Tcpip'/><EventID Qualifiers='32768'>4266</EventID>"
               "<TimeCreated SystemTime='2026-12-06T21:42:45.2470155Z'/><EventRecordID>54143</EventRecordID></System></Event>"
               "<Event><System><Provider Name='Tcpip'/><EventID Qualifiers='32768'>4231</EventID>"
               "<TimeCreated SystemTime='2026-12-05T15:08:10.1Z'/><EventRecordID>54001</EventRecordID></System></Event>"
               "<Event><System><Provider Name='Tcpip'/><EventID>4227</EventID>"
               "<TimeCreated SystemTime='2026-12-05T15:08:10Z'/><EventRecordID>54002</EventRecordID></System></Event>")
        events = port_watch.parse_exhaustion_events(xml)
        self.assertEqual([(e['record'], e['proto']) for e in events], [(54001, 'tcp'), (54143, 'udp')])
        self.assertEqual(events[1]['at'], datetime(2026, 12, 6, 21, 42, 45, 247015, tzinfo=timezone.utc))

    def test_disabled_off_windows(self):
        watch = self.watch(enabled=False)
        self.assertFalse(watch.tick(True))
        self.assertEqual(self.kinds(), [])
        self.assertEqual(port_watch.PortWatch(self.data).enabled, sys.platform == 'win32')

    def test_skips_a_round_while_the_previous_one_still_runs(self):
        started = []
        watch = port_watch.PortWatch(self.data, enabled=True, take=lambda: {}, clock=lambda: self.now[0],
                                     start_thread=started.append)
        self.assertTrue(watch.tick(True))
        self.assertFalse(watch.tick(True))
        started[0]()
        self.assertTrue(watch.tick(True))

    def test_high_use_is_noted_in_errors_log(self):
        def high():
            return {'tcp': 13000, 'tcp_ephemeral': 13000, 'udp': 10, 'udp_ephemeral': 10,
                    'tcp_top': [['msedgewebview2.exe', 500, 9000]], 'udp_top': []}
        self.watch(take=high).tick(True)
        errors = (self.data / 'errors.log').read_text(encoding='utf-8')
        self.assertIn('ports.high', errors)
        self.assertIn('13000/16384', errors)
        self.assertIn('msedgewebview2.exe（9000）', errors)

    def test_a_failed_round_is_recorded_and_frees_the_next(self):
        def broken():
            raise OSError('netstat が無い')
        watch = self.watch(take=broken)
        watch.tick(True)
        self.assertIn('ports.watch', (self.data / 'errors.log').read_text(encoding='utf-8'))
        self.assertTrue(watch._busy.acquire(blocking=False))


class WindowLifecycleLogTests(unittest.TestCase):
    """run_session の記録の流れ（start → state → closed）を、WebView2 を使わずに確かめる。"""

    def run_closed_window(self, data, bulk=None, **kwargs):
        """窓を開いてすぐ閉じたことにして run_session を通し、backup_after_session の呼ばれ方を返す。"""
        class FakeEvents:
            def __getattr__(self, name):
                handlers = Handlers()
                setattr(self, name, handlers)
                return handlers

        fake_webview = types.SimpleNamespace(
            create_window=lambda title, url, **kw: types.SimpleNamespace(events=FakeEvents()),
            start=lambda func=None, **kw: None)
        registry = mock.Mock()
        registry.admits.return_value = True
        with mock.patch.dict(sys.modules, {'webview': fake_webview}),                 mock.patch.object(bi, 'BulkRegistry', return_value=registry),                 mock.patch.object(bi, 'backup_after_session') as backup,                 mock.patch.object(bi, 'load_browser_layout',
                                  return_value={'window': {'width': 1, 'height': 1, 'x': None, 'y': None},
                                                'overlay': {}}),                 mock.patch.object(bi, '_desktop_rect', return_value=None):
            bi.run_session(data / 'database.sqlite3', data, bulk=bulk, **kwargs)
        return backup

    def test_a_single_window_closed_without_saves_tells_the_backup_to_skip(self):
        # 2026-12-07 洗い出し#8
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            backup = self.run_closed_window(data, window_id='single1', store='saiwaichou')
            backup.assert_called_once()
            self.assertIs(backup.call_args.kwargs['saved'], False)
            self.assertIsNone(backup.call_args.kwargs['bulk_window_id'])
            self.assertIn('backup_skipped', [e['kind'] for e in read_log(data)])

    def test_session_logs_start_states_and_closed_and_marks_the_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp)
            db = data / 'database.sqlite3'
            captured = {}

            class FakeEvents:
                def __getattr__(self, name):
                    handlers = Handlers()
                    setattr(self, name, handlers)
                    return handlers

            class FakeWebviewWindow:
                def __init__(self):
                    self.events = FakeEvents()

            def create_window(title, url, **kwargs):
                window = FakeWebviewWindow()
                captured['window'] = window
                return window

            def start(func=None, **kwargs):
                captured['started'] = True  # 窓はすぐ閉じたことにする

            fake_webview = types.SimpleNamespace(create_window=create_window, start=start)
            registry = mock.Mock()
            registry.admits.return_value = True
            with mock.patch.dict(sys.modules, {'webview': fake_webview}), \
                    mock.patch.object(bi, 'BulkRegistry', return_value=registry), \
                    mock.patch.object(bi, 'backup_after_session'), \
                    mock.patch.object(bi, 'load_browser_layout',
                                      return_value={'window': {'width': 1, 'height': 1, 'x': None, 'y': None},
                                                    'overlay': {}}), \
                    mock.patch.object(bi, '_desktop_rect', return_value=None):
                bi.run_session(db, data, window_id='abc123', store='saiwaichou',
                               bulk={'day': DAY, 'direction': 'bottom'})
            self.assertTrue(captured['started'])
            events = read_log(data)
            self.assertEqual([e['kind'] for e in events], ['start', 'state', 'closed'])
            self.assertEqual({(e['window'], e['id']) for e in events}, {('幸町・下', 'abc123')})
            self.assertEqual(events[2]['state'], 'preparing')
            status = json.loads(bi.bulk_status_path(data, 'abc123').read_text(encoding='utf-8'))
            self.assertTrue(status['closed_at'])


if __name__ == '__main__':
    unittest.main()
