"""取り込み中の通信用の番号（ポート）の使い方を記録する（2026-12-06 利用者「AとBを入れて」）。

12/6 0:02（UDP）・0:08（TCP）に、Windows が「通信用の番号が全部使われていて足りない」（System ログの Tcpip 4266・4231）と
記録した。10/15 以降で54回、うち23回が 23:30〜1:30（取り込みの時間帯）。番号が尽きる間はブラウザが新しい接続を
作れず、ページを読み込めない。どのプログラムが使い切ったかを残す仕組みが無かったので、取り込み窓が開いている間
（閉じたあとの書き出しの分として LINGER_SECONDS も）、INTERVAL_SECONDS ごとに手元の一覧（netstat -anoq）を読んで、
数とプログラム別の上位を data/logs/ports.log に残す。サイトへのアクセスは増えない（自分のPCの一覧を読むだけ）。
TIME_WAIT の接続はプログラムの番号（PID）が 0 になるので、相手の場所（IP:ポート）で数える。Windows 以外では何もしない。

2026-12-07（洗い出し#5）：12/7 6:42:45 に Windows が UDP の不足（4266）を記録したが、直前 6:42:40 の数えでは UDP は38しか
使っていなかった。30秒ごとの数えでは短い山を取り逃がすので、見張っている間に System ログの Tcpip 4231・4266 が新しく
出たら ports.log に port_exhausted として残し、そこから BURST_SECONDS の間は BURST_INTERVAL_SECONDS ごとに数える。

2026-12-17（利用者「お願い」）：取り込み中は DNS（53番）への TCP 接続の TIME_WAIT が 800〜1,500 たまる（1秒に約12回）。
TIME_WAIT にはプログラムが残らないので、数えるたびに DNS_POLL_SECONDS の間、DNS_POLL_INTERVAL ごとに TCP の一覧
（GetExtendedTcpTable）を読み、TIME_WAIT 以外の DNS への接続の持ち主を数えて dns_tcp_top に残す（Chromium の自前の
DNS か、Windows の DNS の仕組み〔svchost〕か、ほかのプログラムかを見分けるため。AI_COLLABORATION.md 12/17）。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from collections import Counter
from datetime import datetime, timezone

import error_log
from site777_browser import DiagnosticLog

LOG_NAME = 'ports.log'
INTERVAL_SECONDS = 30
LINGER_SECONDS = 300  # 最後の窓が閉じたあとも、書き出し（Google ドライブへの書き込み）の間は見る
TOP = 5
# Windows の既定の「使い捨ての番号」の範囲（netsh int ipv4 show dynamicport tcp／udp：49152 から 16384 個）
EPHEMERAL_START = 49152
EPHEMERAL_COUNT = 16384
# この割合を超えたら errors.log にも1行残す（間引きは error_log が受け持つ）
HIGH_SHARE = 0.75
# Windows の System ログの「使い捨ての番号が足りない」（Tcpip）。4231 は TCP、4266 は UDP。
EXHAUSTION_EVENTS = {4231: 'tcp', 4266: 'udp'}
BURST_SECONDS = 60
BURST_INTERVAL_SECONDS = 5
TCP_STATES = {'LISTENING', 'ESTABLISHED', 'TIME_WAIT', 'CLOSE_WAIT', 'SYN_SENT', 'SYN_RECEIVED', 'FIN_WAIT_1',
              'FIN_WAIT_2', 'LAST_ACK', 'CLOSING', 'CLOSED', 'DELETE_TCB'}
DNS_PORT = 53
DNS_POLL_SECONDS = 3.0
DNS_POLL_INTERVAL = 0.05
_MIB_TCP_STATE_TIME_WAIT = 11


def _port(address):
    try:
        return int(address.rsplit(':', 1)[1])
    except (IndexError, ValueError):
        return None


def parse_netstat(text):
    """netstat -anoq の出力を数える。TCP は「プロトコル・自分・相手・状態・PID」、UDP は「プロトコル・自分・相手・PID」。
    束ねただけの番号（BOUND）は日本語の Windows では「バインド」と出るので、知らない状態の名前は BOUND に数える。"""
    states, tcp_pids, udp_pids, waiting = Counter(), Counter(), Counter(), Counter()
    tcp = udp = tcp_ephemeral = udp_ephemeral = 0
    for line in text.splitlines():
        fields = line.split()
        if not fields:
            continue
        proto = fields[0].upper()
        if proto == 'TCP' and len(fields) == 5 and fields[4].isdigit():
            _, local, remote, state, pid = fields
            state = state if state in TCP_STATES else 'BOUND'
            tcp += 1
            states[state] += 1
            if state == 'TIME_WAIT':
                waiting[remote] += 1
            elif pid != '0':
                tcp_pids[int(pid)] += 1
            port = _port(local)
            if port is not None and port >= EPHEMERAL_START and state != 'LISTENING':
                tcp_ephemeral += 1
        elif proto == 'UDP' and len(fields) == 4 and fields[3].isdigit():
            _, local, _, pid = fields
            udp += 1
            udp_pids[int(pid)] += 1
            port = _port(local)
            if port is not None and port >= EPHEMERAL_START:
                udp_ephemeral += 1
    return {'tcp': tcp, 'tcp_ephemeral': tcp_ephemeral, 'tcp_states': dict(states.most_common()),
            'udp': udp, 'udp_ephemeral': udp_ephemeral,
            'tcp_pids': tcp_pids, 'udp_pids': udp_pids, 'time_wait_remote': waiting}


def process_names(pids):
    """PID → プログラムの名前（例 msedgewebview2.exe）。分からないものは入れない。Windows だけ。"""
    if sys.platform != 'win32' or not pids:
        return {}
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                  ctypes.POINTER(wintypes.DWORD))
    kernel.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    names = {}
    for pid in pids:
        handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            continue
        try:
            size = wintypes.DWORD(1024)
            buffer = ctypes.create_unicode_buffer(size.value)
            if kernel.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                names[pid] = os.path.basename(buffer.value)
        finally:
            kernel.CloseHandle(handle)
    missing = [pid for pid in pids if pid not in names]
    if missing:
        # 守られたプログラム（svchost・ウイルス対策など）は上の方法で名前を読めない。一覧（tasklist）なら読める。
        try:
            listed = parse_tasklist(read_tasklist())
        except (OSError, subprocess.SubprocessError, ValueError):
            listed = {}
        names.update({pid: listed[pid] for pid in missing if pid in listed})
    return names


def read_tasklist(run=subprocess.run):
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    done = run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, timeout=60, creationflags=flags)
    return done.stdout.decode('oem' if sys.platform == 'win32' else 'utf-8', errors='replace')


def parse_tasklist(text):
    """tasklist /fo csv /nh の "名前","PID",… から PID → 名前。"""
    import csv
    names = {}
    for row in csv.reader(text.splitlines()):
        if len(row) >= 2 and row[1].isdigit():
            names[int(row[1])] = row[0]
    return names


def top_programs(counter, names):
    """多い順に TOP 件の [名前, PID, 数]。名前が分からなければ '?'。"""
    rows = []
    for pid, count in counter.most_common(TOP):
        rows.append([names.get(pid, '?'), pid, count])
    return rows


def summarize(counts, names):
    """記録の1行の中身（数・状態・プログラム別の上位・TIME_WAIT の相手の上位）。"""
    waiting = []
    for remote, count in counts['time_wait_remote'].most_common(TOP):
        waiting.append([remote, count])
    return {'tcp': counts['tcp'], 'tcp_ephemeral': counts['tcp_ephemeral'], 'tcp_states': counts['tcp_states'],
            'udp': counts['udp'], 'udp_ephemeral': counts['udp_ephemeral'],
            'tcp_top': top_programs(counts['tcp_pids'], names), 'udp_top': top_programs(counts['udp_pids'], names),
            'time_wait_top': waiting}


def read_netstat(run=subprocess.run):
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    done = run(['netstat', '-anoq'], capture_output=True, timeout=60, creationflags=flags)
    return done.stdout.decode('oem' if sys.platform == 'win32' else 'utf-8', errors='replace')


def snapshot(run=subprocess.run, names=process_names, dns=None):
    started = time.monotonic()
    counts = parse_netstat(read_netstat(run))
    try:
        owners = (dns or dns_tcp_owners)()
    except Exception as error:  # noqa: BLE001 - 持ち主を読めなくても数えるのは続ける
        owners, dns_error = Counter(), f'{error.__class__.__name__}: {error}'[:200]
    else:
        dns_error = None
    pids = {pid for pid, _ in counts['tcp_pids'].most_common(TOP)} | {pid for pid, _ in counts['udp_pids'].most_common(TOP)} \
        | {pid for pid, _ in owners.most_common(TOP)}
    known = names(sorted(pids))
    line = summarize(counts, known)
    # DNS への TCP 接続の持ち主（DNS_POLL_SECONDS の間に見えた本数）。TIME_WAIT の相手の上位と見比べる。
    line['dns_tcp_top'] = top_programs(owners, known)
    line['dns_tcp_seen'] = sum(owners.values())
    if dns_error:
        line['dns_tcp_error'] = dns_error
    line['seconds'] = round(time.monotonic() - started, 2)
    return line


def read_tcp_rows():
    """TCP の一覧を (状態, 自分のポート, 相手のポート, PID) で返す（IPv4・IPv6）。Windows だけ。1回数ミリ秒。"""
    if sys.platform != 'win32':
        return []
    import ctypes
    from ctypes import wintypes
    iphlp = ctypes.WinDLL('iphlpapi')
    get = iphlp.GetExtendedTcpTable
    get.argtypes = (ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL, wintypes.ULONG,
                    ctypes.c_int, wintypes.ULONG)
    get.restype = wintypes.DWORD
    rows = []
    # AF_INET の行は DWORD 6つ（状態・自分の番地・自分のポート・相手の番地・相手のポート・PID）。
    # AF_INET6 の行は 16バイト×2 と DWORD 6つ（自分の番地・スコープ・ポート、相手の番地・スコープ・ポート、状態、PID）。
    for family, size, layout in ((2, 24, 'v4'), (23, 56, 'v6')):
        length = wintypes.DWORD(0)
        get(None, ctypes.byref(length), False, family, 5, 0)  # TCP_TABLE_OWNER_PID_ALL
        for _ in range(3):
            buffer = ctypes.create_string_buffer(length.value + 4096)
            length = wintypes.DWORD(len(buffer))
            if get(buffer, ctypes.byref(length), False, family, 5, 0) == 0:
                break
        else:
            continue
        raw = buffer.raw
        count = int.from_bytes(raw[0:4], 'little')
        for i in range(count):
            row = raw[4 + i * size: 4 + (i + 1) * size]
            if len(row) < size:
                break
            if layout == 'v4':
                state, _, local, _, remote, pid = (int.from_bytes(row[j:j + 4], 'little') for j in range(0, 24, 4))
            else:
                local = int.from_bytes(row[20:24], 'little')
                remote = int.from_bytes(row[44:48], 'little')
                state = int.from_bytes(row[48:52], 'little')
                pid = int.from_bytes(row[52:56], 'little')
            # ポートは下位16ビットにネットワークの並び（大きい桁が先）で入っている。
            rows.append((state, int.from_bytes((local & 0xFFFF).to_bytes(2, 'little'), 'big'),
                         int.from_bytes((remote & 0xFFFF).to_bytes(2, 'little'), 'big'), pid))
    return rows


def dns_tcp_owners(read=read_tcp_rows, *, seconds=DNS_POLL_SECONDS, interval=DNS_POLL_INTERVAL,
                   clock=time.monotonic, sleep=time.sleep):
    """seconds の間 interval ごとに TCP の一覧を読み、DNS（53番）への TIME_WAIT 以外の接続を (PID, 自分のポート) で
    1回ずつ数える。PID → 本数。Windows 以外では待たずに空を返す。"""
    if read is read_tcp_rows and sys.platform != 'win32':
        return Counter()
    seen = set()
    end = clock() + seconds
    while True:
        for state, local, remote, pid in read():
            if remote == DNS_PORT and state != _MIB_TCP_STATE_TIME_WAIT and pid:
                seen.add((pid, local))
        if clock() >= end:
            break
        sleep(interval)
    return Counter(pid for pid, _ in seen)


_EVENT = re.compile(r"<EventID[^>]*>(\d+)</EventID>.*?<TimeCreated SystemTime='([^']+)'/>.*?"
                    r"<EventRecordID>(\d+)</EventRecordID>", re.S)


def parse_exhaustion_events(text):
    """wevtutil の XML から、番号が足りない記録を [{'record', 'at'(UTC), 'proto'}] にする（古い順）。"""
    found = []
    for event_id, stamp, record in _EVENT.findall(text or ''):
        proto = EXHAUSTION_EVENTS.get(int(event_id))
        if proto is None:
            continue
        parts = re.fullmatch(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z?', stamp.strip())
        if parts is None:
            continue
        moment = datetime.fromisoformat(parts[1]).replace(
            microsecond=int((parts[2] or '0')[:6].ljust(6, '0')), tzinfo=timezone.utc)
        found.append({'record': int(record), 'at': moment, 'proto': proto})
    return sorted(found, key=lambda e: e['record'])


def read_exhaustion_events(run=subprocess.run, minutes=10):
    """直近 minutes 分の Tcpip 4231・4266 を System ログから読む（自分のPCの記録を読むだけ。1回 0.1秒ほど）。"""
    query = ("*[System[Provider[@Name='Tcpip'] and (EventID=4231 or EventID=4266) and "
             f"TimeCreated[timediff(@SystemTime) <= {int(minutes * 60000)}]]]")
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    done = run(['wevtutil', 'qe', 'System', '/q:' + query, '/rd:true', '/c:20', '/f:xml'],
               capture_output=True, timeout=30, creationflags=flags)
    return parse_exhaustion_events(done.stdout.decode('utf-8', errors='replace'))


class PortWatch:
    """PCアプリの画面の定期処理（Tk の after）から tick(取り込み窓が開いているか) を呼ぶ。
    数えるのは別の糸で行い、前の回が終わっていなければその回は飛ばす（画面を止めない）。"""

    def __init__(self, data_dir, *, enabled=None, take=snapshot, clock=time.monotonic, start_thread=None,
                 events=None, wall=lambda: datetime.now(timezone.utc)):
        self.data_dir = data_dir
        self.events = events or (read_exhaustion_events if sys.platform == 'win32' else (lambda: []))
        self.wall = wall
        self._since = None  # 見張りを始めた時刻（UTC）。これより前の記録は残さない
        self._seen = set()
        self._burst_until = None
        self.enabled = sys.platform == 'win32' if enabled is None else enabled
        self.log = DiagnosticLog(data_dir, LOG_NAME)
        self.take = take
        self.clock = clock
        self.start_thread = start_thread or (lambda target: threading.Thread(
            target=target, name='port-watch', daemon=True).start())
        self._busy = threading.Lock()
        self._watching = False
        self._last_open = None

    def tick(self, capture_open):
        """取り込み窓が開いていれば、または最後に閉じてから LINGER_SECONDS 以内なら、1回数える。"""
        if not self.enabled:
            return False
        now = self.clock()
        if capture_open:
            self._last_open = now
        active = self._last_open is not None and now - self._last_open <= LINGER_SECONDS
        if active and not self._watching:
            self._watching = True
            self._since = self.wall()
            self.log.write('watch_start')
        elif not active:
            if self._watching:
                self._watching = False
                self.log.write('watch_end')
            return False
        if not self._busy.acquire(blocking=False):
            return False
        try:
            self.start_thread(self._sample)
        except Exception:
            self._busy.release()
            raise
        return True

    def next_delay_ms(self):
        """次に tick を呼ぶまでの時間。番号が足りない記録が出てから BURST_SECONDS の間は短くする。"""
        burst = self._burst_until is not None and self.clock() < self._burst_until
        return (BURST_INTERVAL_SECONDS if burst else INTERVAL_SECONDS) * 1000

    def _check_events(self):
        try:
            found = self.events()
        except Exception as error:  # noqa: BLE001 - ログを読めなくても数えるのは続ける
            error_log.record(self.data_dir, 'ports.events', error)
            return
        for event in found:
            if event['record'] in self._seen or self._since is None or event['at'] < self._since:
                continue
            self._seen.add(event['record'])
            at = event['at'].astimezone().isoformat(timespec='seconds')
            self.log.write('port_exhausted', proto=event['proto'], event_at=at, record=event['record'])
            error_log.note(self.data_dir, 'ports.exhausted',
                           f'Windows が {event["proto"].upper()} の使い捨ての番号の不足を記録しました（{at}）。'
                           '詳しくは data/logs/ports.log')
            self._burst_until = self.clock() + BURST_SECONDS

    def _sample(self):
        try:
            line = self.take()
            self.log.write('ports', **line)
            self._check_events()
            for proto in ('tcp', 'udp'):
                used = line.get(f'{proto}_ephemeral', 0)
                if used >= EPHEMERAL_COUNT * HIGH_SHARE:
                    top = line.get(f'{proto}_top') or []
                    leader = f'、最多 {top[0][0]}（{top[0][2]}）' if top else ''
                    error_log.note(self.data_dir, 'ports.high',
                                   f'{proto.upper()} の使い捨ての番号を {used}/{EPHEMERAL_COUNT} 使用中{leader}。'
                                   '詳しくは data/logs/ports.log')
        except Exception as error:  # noqa: BLE001 - 見張りの失敗で取り込みを止めない
            error_log.record(self.data_dir, 'ports.watch', error)
        finally:
            self._busy.release()
