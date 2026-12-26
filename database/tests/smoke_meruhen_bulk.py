"""Opt-in real WebView2 test of 「メルヘン2店舗を一括取り込み」（2026-11-28）.

Run (PC only, opens real windows for a few minutes):
    database/.venv/Scripts/python.exe database/tests/smoke_meruhen_bulk.py
    database/.venv/Scripts/python.exe database/tests/smoke_meruhen_bulk.py --restart

The PC app runs from a disposable copy of database/ with an empty data folder, so the real databases, settings,
sync folders and sites are never used. The app's real 「メルヘン2店舗を一括取り込み」 button opens six real
capture windows, three per store: top, bottom, from the 10th machine (production run_session, BulkStart, auto
capture, save subprocesses). Only the site origin is changed to a localhost fixture serving both stores (entry
page, a machine list of 12, tables, graphs, and a human-check page that reloads itself until the test marks it as
done, as a person would).

Checked: a startup redirect in every window, exactly one list request per window while waiting for the check,
six windows in order with one shared business day and the right stores/directions; a quick double
press opens no extra window; a human check at the start of all three 幸町 windows at once (shown in the app as
「人間認証待ち」, while 長町南 keeps saving); automatic continuation after the check without pressing start;
a human check in the middle of a run; closing one window with × (shown as 中断, nothing lost, the other window
of the store finishes the rest); saved rows per store/day; the individual 「メルヘンワールドを取り込む」 still opens.
With --restart, the first parent exits normally while all six WebView2 windows wait on localhost.
The second parent observes them, starts exactly one replacement and handles the last close.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

HERE = Path(__file__).resolve()
SOURCE = HERE.parents[1]
MACHINES = {'nagamachiminami': [f'A{i:02d}' for i in range(1, 13)], 'saiwaichou': [f'B{i:02d}' for i in range(1, 13)]}
RACKS = {('nagamachiminami', m): 101 + i for i, m in enumerate(MACHINES['nagamachiminami'])}
RACKS.update({('saiwaichou', m): 201 + i for i, m in enumerate(MACHINES['saiwaichou'])})
CATEGORY = {'nagamachiminami': '1000円46枚スロット', 'saiwaichou': 'ハイスロ'}
NO_RACKS_MACHINE = MACHINES['saiwaichou'][5]


def localize(base):
    """Production modules, only the origin moved to the localhost fixture (same idea as smoke_auto_capture.py)."""
    import browser_import as bi
    import collector
    collector.HOST = '127.0.0.1'
    stores = tuple(bi.BROWSER_URLS)

    def allowed(url):
        if not isinstance(url, str) or not url.startswith(base + '/'):
            return False
        return url[len(base) + 1:].split('/')[0].split('?')[0] in stores
    for store in stores:
        old = bi.BROWSER_URLS[store]
        bi.BROWSER_URLS[store] = base + f'/{store}/rack_info'
        bi.OVERLAY_JS = bi.OVERLAY_JS.replace(old, bi.BROWSER_URLS[store])
    bi.DEFAULT_START = bi.BROWSER_URLS['nagamachiminami']
    bi.is_allowed_url = allowed
    bi.machine_list_page = lambda store: base + f'/{store}/rack_info_kt/?kind_code=21'
    bi.machine_list_url = lambda store, day, after=None: (
        base + f'/{store}/rack_info_kt/?kind_code=21#database_next_machine=1&database_day={day}'
        + (f'&database_after={quote(after, safe="")}' if after else ''))
    return bi


def window_child(args):
    """One capture window started by the app (production command line after the script name)."""
    sys.path.insert(0, os.environ['DATABASE_TEST_COPY'])
    bi = localize(os.environ['DATABASE_TEST_BASE'])
    from meruhen_bulk_registry import process_birth
    positional, store, bulk, slot = bi.parse_session_args(args)
    if os.environ.get('MERUHEN_SMOKE_PEER_CLOSE') and bulk and slot == 1:
        bi.BROWSER_URLS[store] = os.environ['DATABASE_TEST_BASE'] + '/verify?store=nagamachiminami&keep=1'
    pids = Path(os.environ['DATABASE_TEST_FOLDER']) / 'pids'
    pids.mkdir(exist_ok=True)
    (pids / f'{positional[2]}.json').write_text(
        json.dumps({'pid': os.getpid(), 'birth': process_birth(os.getpid()), 'store': store, 'bulk': bulk}),
        encoding='utf-8')
    original = bi._Bridge
    real_flash = bi.flash_taskbar

    def flash(title, on, pid=None):
        found = real_flash(title, on, pid)  # the real FlashWindowEx on this real window
        with (Path(os.environ['DATABASE_TEST_FOLDER']) / 'pids' / f'{positional[2]}.flash').open('a', encoding='utf-8') as out:
            out.write(json.dumps({'title': title, 'on': on, 'found': found}, ensure_ascii=False) + '\n')
        return found
    bi.flash_taskbar = flash

    def bridge(*a, **k):
        value = original(*a, **k)
        value._script_path = str(HERE)  # save subprocesses go through this script too (localized)
        if os.environ.get('MERUHEN_SMOKE_STALLED') and bulk and slot == 3:
            poll = value._poll_advance

            def hold_after_save():
                if value._signal_path.exists():
                    # 保存子は本当に保存する。応答を失った画面だけを模擬し、次の移動通知は残す。
                    (pids / 'saiwaichou-top-held').touch()
                    value._overlay_ready.clear()
                    return True
                return poll()

            value._poll_advance = hold_after_save
        return value
    bi._Bridge = bridge
    import core
    real_backup = core._auto_backup

    def counted_backup(*args, **kwargs):
        with (Path(os.environ['DATABASE_TEST_FOLDER']) / 'full-backups.log').open('a', encoding='utf-8') as out:
            out.write(positional[2] + '\n')
        return real_backup(*args, **kwargs)

    core._auto_backup = counted_backup
    bi.run_session(Path(positional[0]), Path(positional[1]), positional[2], store=store, bulk=bulk, slot=slot)


class Site:
    """Both stores on localhost. A human check is a page that reloads itself every second until 'done'."""

    def __init__(self, machines=None):
        self.lock = threading.Lock()
        self.requests = []
        self.machines = MACHINES if machines is None else machines
        self.challenge = {('entry', store): True for store in self.machines}
        self.startup_redirects = {store: 0 for store in self.machines}
        self.armed = None   # 途中の人間認証を出す機種（次にその表が求められたら出す）

    def page(self, path_qs):
        url = urlparse(path_qs)
        store = url.path.strip('/').split('/')[0]
        query = parse_qs(url.query)
        with self.lock:
            self.requests.append(path_qs)
            if url.path.endswith('/rack_info_kt/') and query.get('kind_code') == ['21'] and self.challenge.get(('entry', store)):
                self.startup_redirects[store] += 1
                # 長町南は店の中の規約のページ（実際のサイトと同じ場所）、幸町は取り込み対象外の確認ページへ移す。
                # 店の入口に出る見分けられないページは、1分後に開き直す（2026-12-27、smoke_meruhen_resume.py で見る）。
                return (f'/{store}/protection_redirect?check=1' if store == 'nagamachiminami'
                        else f'/verify?store={store}')
            if url.path == '/verify' and query.get('keep') == ['1']:
                return '<h2>この窓は手動確認が済んでいません</h2>'
            if query.get('check') == ['1'] or url.path == '/verify':
                store = query.get('store', [store])[0]
                # 模擬サイト側の確認を解除するまでは、既存の認証文言に当たらない画面を保つ。
                if self.challenge.get(('entry', store)):
                    return '<meta http-equiv="refresh" content="1"><h2>この画面で操作を続ける</h2>'
                return f'<meta http-equiv="refresh" content="0;url=/{store}/rack_info_kt/?kind_code=21">'
            machine = query.get('machine_name', [''])[0]
            if '/standlist_slot/' in url.path and self.armed == (store, machine):
                self.challenge[('table', store, machine)] = True
                self.armed = None
            if '/standlist_slot/' in url.path and self.challenge.get(('table', store, machine)):
                return self.human_check()
        if url.path.endswith('/rack_info'):
            return (f'<a href="/{store}/rack_info_kt/?kind_code=4">パチンコ</a><br>'
                    f'<a href="/{store}/rack_info_kt/?kind_code=21">{CATEGORY[store]}</a>')
        if url.path.endswith('/rack_info_kt/'):
            return '<table>' + ''.join(
                f'<tr><td><a href="/{store}/standlist_slot/?kind_code=21&machine_name={quote(m)}">{m}</a></td>'
                f'<td>1台</td></tr>' for m in self.machines[store]) + '</table>'
        day = query.get('target_date', [''])[0]
        if '/standlist_slot/' in url.path:
            if os.environ.get('MERUHEN_SMOKE_STALLED') and store == 'saiwaichou' and machine == NO_RACKS_MACHINE:
                return '<h2>該当する台情報が見つかりませんでした</h2>'
            rack = RACKS[(store, machine)]
            content = '<table><tr>' + ''.join('<th>' + h + '</th>' for h in
                ['台番号', 'BB', 'RB', '総回転数', '合成確率', '前日最終スタート', '最大持玉'])
            content += (f'</tr><tr><td><a href="/{store}/standgraph/?rack_no={rack}&target_date={day}">{rack}</a></td>'
                        '<td>10</td><td>5</td><td>3000</td><td>1/200</td><td>0</td><td>500</td></tr></table>')
            return content
        if '/standgraph/' in url.path:
            return '''<svg class="today" viewBox="0 0 300 150" width="300" height="150">
              <g class="path-slump"><path d="M0 75 L30 70 L60 80 L90 65 L120 55 L150 70 L180 60 L210 50 L240 45 L270 40 L300 35"/></g>
              <g class="back-line-middle"><line y1="75"/></g>
              <text class="info_soukaiten">3000</text><text class="info_big">10</text>
              <text class="info_reg">5</text><text class="info_max_mochidama">500</text></svg>'''
        return 'not found'

    @staticmethod
    def human_check():
        return '<meta http-equiv="refresh" content="1"><h2>人間であることを確認しています（LOCAL TEST）</h2>'

    def done(self, key):
        with self.lock:
            self.challenge.pop(key, None)

    def table_requests(self, store):
        with self.lock:
            return [parse_qs(urlparse(r).query).get('machine_name', [''])[0] for r in self.requests
                    if r.startswith(f'/{store}/standlist_slot/')]

    def serve(self):
        site = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                page = site.page(self.path)
                if page.startswith('/'):
                    self.send_response(302)
                    self.send_header('Location', page)
                    self.end_headers()
                    return
                body = ('<!doctype html><meta charset="utf-8"><title>database LOCAL TEST</title><body>'
                        '<h3>LOCAL DUMMY — real sites are not used</h3>' + page + '</body>').encode()
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Security-Policy', "default-src 'self' 'unsafe-inline' 'unsafe-eval'; "
                                 "connect-src 'none'; img-src 'none'; frame-src 'none'")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return 'http://127.0.0.1:' + str(server.server_port)


def copy_app(folder):
    copy = folder / 'app'
    shutil.copytree(SOURCE, copy, ignore=shutil.ignore_patterns(
        'tests', '.venv', '.runtime', 'data', 'reports', 'bin', '__pycache__', '*.md', 'chrome_extension'))
    (copy / 'data').mkdir()
    return copy


def app_child(folder):
    peer_close = bool(os.environ.get('MERUHEN_SMOKE_PEER_CLOSE'))
    stalled = bool(os.environ.get('MERUHEN_SMOKE_STALLED'))
    expected = {store: set(names) for store, names in MACHINES.items()}
    if stalled:
        expected['saiwaichou'].remove(NO_RACKS_MACHINE)
    folder = Path(folder)
    copy = copy_app(folder)
    site = Site()
    down_first = ('table', 'nagamachiminami', MACHINES['nagamachiminami'][-1])
    if not peer_close:
        site.challenge[down_first] = True  # ×の試験では保存中の子プロセスがいないことを固定する
    base = site.serve()
    os.environ.update(DATABASE_TEST_BASE=base, DATABASE_TEST_COPY=str(copy), DATABASE_TEST_FOLDER=str(folder))
    sys.path.insert(0, str(copy))
    os.chdir(copy)
    import tkinter as tk
    import app
    assert Path(app.ROOT).resolve() == copy.resolve(), app.ROOT  # the real data folder is never used
    from core import Store, graph_done
    Store(app.DATA_DIR / 'database.sqlite3').close()
    import browser_import as bi
    launched = []
    launch_times = []

    def command(window_id):
        launched.append(window_id)
        launch_times.append(time.monotonic())
        return [sys.executable, str(HERE), '--window', str(app.DATA_DIR / 'database.sqlite3'),
                str(app.ROOT / 'reports'), window_id]
    app.meruhen_browser_command = command
    results = {'passed': []}
    roots = []
    original_init = tk.Tk.__init__

    def init(self, *a, **k):
        original_init(self, *a, **k)
        roots.append(self)
        self.after(1500, lambda: run_driver(self))
    tk.Tk.__init__ = init

    def widgets(widget):
        yield widget
        for child in widget.winfo_children():
            yield from widgets(child)

    def statuses():
        found = {}
        for path in (app.DATA_DIR / bi.BULK_FOLDER).glob('*.json'):
            try:
                found[path.stem] = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                pass
        return found

    def by_label(label):
        store = {'長町南': 'nagamachiminami', '幸町': 'saiwaichou'}[label.split('・')[0]]
        direction = {'上': 'top', '下': 'bottom', '10機種目から': 'tenth'}[label.split('・')[1]]
        for wid, s in statuses().items():
            if (s.get('store'), s.get('direction')) == (store, direction):
                return wid, s
        return None, {}

    def app_rows(root):
        labels = tuple(bi.bulk_label(*key) + '　' for key in bi.BULK_ORDER)
        return [w.cget('text') for w in widgets(root) if w.winfo_class() == 'TLabel'
                and str(w.cget('text')).startswith(labels)]

    def close_fixture(info):
        bulk = info['bulk']
        label = bi.bulk_label(info['store'], bulk['direction']) if bulk else None
        return close_test_window(info['pid'], info['birth'], label)

    def saved(store):
        db = Store(app.DATA_DIR / 'database.sqlite3')
        try:
            done = set()
            for machine in MACHINES[store]:
                rows = db.rows(day, machine, store)
                if rows and all(graph_done(r) for r in rows):
                    done.add(machine)
            return done
        finally:
            db.close()

    def log_text(root):
        return '\n'.join(w.get('1.0', 'end') for w in widgets(root) if w.winfo_class() == 'Text')

    # 3時〜正午は、本番と同じく前の営業日で開く（BulkLauncher._refill_day、2026-12-07）。
    import meruhen_bulk
    day = meruhen_bulk.BulkLauncher(tempfile.mkdtemp(dir=folder), None, None)._refill_day([])

    def steps(root):
        def until(check, label, timeout=90):
            end = time.monotonic() + timeout
            while not check():
                if time.monotonic() > end:
                    raise AssertionError('timeout: ' + label + ' / rows=' + repr(app_rows(root))
                                         + ' / statuses=' + repr({k: (v.get('store'), v.get('direction'), v.get('state'), v.get('message')) for k, v in statuses().items()}))
                yield 300

        button = next(w for w in widgets(root) if w.winfo_class() == 'TButton' and '一括取り込み' in str(w.cget('text')))
        button.invoke()
        button.invoke()  # 連打
        assert len(launched) == 1 and button.instate(['disabled']), launched
        between = []
        root.after_idle(lambda: between.append(len(launched)))
        yield from until(lambda: len(statuses()) == 6, 'six status files')
        assert between == [1] and not button.instate(['disabled']), (between, launched)
        gaps = [b - a for a, b in zip(launch_times, launch_times[1:])]
        assert len(gaps) == 5 and min(gaps) >= 1.95, gaps
        results['passed'].append('起動の間も親画面が応答し、6窓の起動間隔は ' + '、'.join(f'{g:.2f}秒' for g in gaps))
        yield 2000
        assert len(launched) == 6, launched
        order = [(statuses()[w]['store'], statuses()[w]['direction']) for w in launched]
        assert order == list(bi.BULK_ORDER), order
        assert {s['day'] for s in statuses().values()} == {day}, statuses()
        results['passed'].append('one press (+ a quick second press) opened exactly 6 windows (3 per store) in order, one shared day ' + day)
        # 2店舗とも入口・確認ページへ戻される。6窓が自動で一覧を開き直さないことを確かめる。
        def all_waiting_after_redirect():
            with site.lock:
                assert all(n <= 3 for n in site.startup_redirects.values()), site.startup_redirects
            return all(s.get('state') == 'auth' for s in statuses().values())

        yield from until(all_waiting_after_redirect, 'all six windows waiting after redirects')
        yield 2500
        assert all_waiting_after_redirect()
        with site.lock:
            expected_redirects = {store: 3 for store in MACHINES}
            if peer_close:
                expected_redirects['nagamachiminami'] = 2  # 下の窓は最初から確認ページ
            assert site.startup_redirects == expected_redirects, site.startup_redirects
        results['passed'].append('six windows waited after startup redirects; exactly one list request per window')
        site.done(('entry', 'nagamachiminami'))
        # 幸町の3窓は認証待ちのまま、確認を済ませた長町南は保存を進める。
        S = ('幸町・上', '幸町・下', '幸町・10機種目から')
        N = ('長町南・上', '長町南・10機種目から')
        yield from until(lambda: all(by_label(x)[1].get('state') == 'auth' for x in S),
                         'all three 幸町 windows waiting for the human check')
        yield from until(lambda: len(saved('nagamachiminami')) >= 1, '長町南 saves while 幸町 waits')
        rows = app_rows(root)
        assert all(any(r.startswith(x + '　人間認証待ち') for r in rows) for x in S), rows
        assert by_label('幸町・上')[1].get('state') == 'auth', '幸町 must still wait'
        results['passed'].append('all three 幸町 windows showed 人間認証待ち at once in the app while 長町南 kept saving: ' + repr(rows))
        # 1窓だけ×で閉じる（長町南・下）。中断として出て、残りは長町南・上が取る。
        yield from until(lambda: by_label('長町南・下')[1].get('state') == 'auth', '長町南・下 waits on its first table')
        if not peer_close:
            wid, _ = by_label('長町南・下')
            assert close_fixture(json.loads((folder / 'pids' / f'{wid}.json').read_text())), wid
            yield from until(lambda: any(r.startswith('長町南・下　中断') for r in app_rows(root)), '長町南・下 shown as 中断')
            site.done(down_first)
            results['passed'].append('closing 長町南・下 with × shown as 中断 in the app')
        # 途中の人間認証：長町南・上が次に開く機種の表で出す
        # まだどの窓も表を開いていない機種のうち、一覧の上から最初のもの（長町南・上が次に開く）
        requested = set(site.table_requests('nagamachiminami'))
        remaining = [m for m in MACHINES['nagamachiminami'] if m not in requested]
        assert remaining, 'no machine left for the mid-run check'
        site.armed = ('nagamachiminami', remaining[0])
        # 幸町の人間認証を本人が済ませた（ページが通常の画面に戻る）。開始は押し直さない。
        site.done(('entry', 'saiwaichou'))
        yield from until(lambda: all(by_label(x)[1].get('state') in ('running', 'done') for x in S),
                         '幸町 continues automatically after the check')
        results['passed'].append('幸町 windows continued after the human check without pressing start')
        for label in S:
            wid, _ = by_label(label)
            log = Path(os.environ['DATABASE_TEST_FOLDER']) / 'pids' / f'{wid}.flash'
            yield from until(lambda: log.exists() and len(log.read_text(encoding='utf-8').splitlines()) >= 2, label + ' flash log')
            events = [json.loads(line) for line in log.read_text(encoding='utf-8').splitlines()]
            assert events[0]['on'] is True and events[0]['found'] is True and label in events[0]['title'], events
            assert events[1]['on'] is False, events
        results['passed'].append('taskbar flash started on the real 幸町 windows while waiting and stopped after the check')
        yield from until(lambda: any(by_label(x)[1].get('state') == 'auth' for x in N), 'human check in the middle of 長町南')
        waiting = next(x for x in N if by_label(x)[1].get('state') == 'auth')
        before = len(saved('saiwaichou'))
        yield from until(lambda: len(saved('saiwaichou')) > before, '幸町 keeps saving while 長町南 waits')
        assert any(r.startswith(waiting + '　人間認証待ち') for r in app_rows(root)), app_rows(root)
        results['passed'].append('human check in the middle of ' + waiting + ' shown in the app; 幸町 kept saving')
        site.done(('table', 'nagamachiminami', remaining[0]))
        yield from until(lambda: all(saved(store) == names for store, names in expected.items()),
                         'all available machines of both stores saved', timeout=240)
        expected_done = 6 if peer_close else 5
        yield from until(lambda: sum(1 for r in app_rows(root) if r.split('　')[1:2] == ['完了']) == expected_done,
                         f'{expected_done} windows 完了', timeout=120)
        rows = app_rows(root)
        if peer_close:
            assert any(r.startswith('長町南・下　完了') for r in rows), rows
            assert '別窓で完了を確認しました' in by_label('長町南・下')[1].get('message', '')
            results['passed'].append('確認画面のままの長町南・下も別窓の完了で自動終了')
        if stalled:
            assert (folder / 'pids' / 'saiwaichou-top-held').is_file()
            assert '2窓で台情報がない機種を確認' in by_label('幸町・上')[1].get('message', '')
            results['passed'].append('幸町・上は保存後に画面が止まり、同店2窓の台情報なしの照合を受けて終了')
        else:
            assert any(r.startswith('長町南・下　中断') for r in rows), rows
        assert all(any(r.startswith(x + '　完了') for r in rows) for x in N + S), rows
        results['passed'].append('final rows: ' + repr(rows))
        # 保存結果：店・営業日ごとに全機種、台は1台ずつ（重複なし）、上下の向き
        db = Store(app.DATA_DIR / 'database.sqlite3')
        try:
            for store in MACHINES:
                for machine in MACHINES[store]:
                    rows_ = db.rows(day, machine, store)
                    racks = [RACKS[(store, machine)]] if machine in expected[store] else []
                    assert [int(r['rack']) for r in rows_] == racks, (store, machine, rows_)
                other = 'saiwaichou' if store == 'nagamachiminami' else 'nagamachiminami'
                assert all(not db.rows(day, m, other) for m in MACHINES[store]), 'saved under the wrong store'
        finally:
            db.close()
        for store in MACHINES:
            firsts = []
            for name in site.table_requests(store):
                if name not in firsts:
                    firsts.append(name)
            expected_indexes = (0, 9) if peer_close and store == 'nagamachiminami' else (0, -1, 9)
            assert set(firsts[:len(expected_indexes)]) == {MACHINES[store][i] for i in expected_indexes}, (store, firsts)
        results['passed'].append('saved rows match store/day for all machines; the first tables per store were the top, bottom and 10th machines')
        from meruhen_bulk_registry import BulkRegistry
        registry = BulkRegistry(app.DATA_DIR / bi.BULK_FOLDER)
        yield from until(lambda: not registry.has_pending(), '全窓の保存・バックアップと終了監視の完了')
        backups = (folder / 'full-backups.log').read_text(encoding='utf-8').splitlines()
        assert len(backups) == 1, backups
        results['passed'].append('6窓を閉じた後のフルバックアップは1回だけ')
        assert 'メルヘン（長町南・上）' in log_text(root) or '長町南・上' in log_text(root)
        # 個別の「メルヘンワールドを取り込む」もこれまでどおり開く
        before = len(launched)
        entries = len([r for r in site.requests if r.startswith('/nagamachiminami/rack_info')])
        single = next(w for w in widgets(root) if getattr(w, 'command', None) and 'GradientButton' in type(w).__name__)
        single.command()
        yield from until(lambda: len(launched) == before + 1, 'individual window launched')
        yield from until(lambda: len([r for r in site.requests if r.startswith('/nagamachiminami/rack_info')]) > entries,
                         'individual window opened 長町南')
        pid_file = Path(os.environ['DATABASE_TEST_FOLDER']) / 'pids' / f'{launched[-1]}.json'
        yield from until(pid_file.exists, 'individual pid')
        info = json.loads(pid_file.read_text(encoding='utf-8'))
        assert info['store'] is None and info['bulk'] is None, info
        assert len(statuses()) == 6  # the individual window has no bulk status
        assert close_fixture(info), info
        yield from until(lambda: 'メルヘンの取り込み画面を閉じました' in log_text(root), 'individual window closed')
        results['passed'].append('individual 「メルヘンワールドを取り込む」 still opens 長町南 without bulk options')

    def run_driver(root):
        gen = steps(root)

        def tick():
            try:
                delay = next(gen)
            except StopIteration:
                finish()
                return
            except Exception:  # noqa: BLE001
                import traceback
                results['error'] = traceback.format_exc()
                finish()
                return
            root.after(delay, tick)
        root.after(100, tick)

    def finish():
        results['requests'] = len(site.requests)
        errors = app.DATA_DIR / 'errors.log'
        if errors.exists():
            results['errors_log'] = errors.read_text(encoding='utf-8')[-3000:]
        for pid_file in (Path(os.environ['DATABASE_TEST_FOLDER']) / 'pids').glob('*.json'):
            try:
                close_fixture(json.loads(pid_file.read_text()))
            except (OSError, ValueError):
                pass
        (folder / 'results.json').write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
        os._exit(0)

    app.main()


def close_test_window(pid, birth, label):
    """登録済みの試験窓にだけ、×と同じ WM_CLOSE を送る。"""
    import ctypes
    from ctypes import wintypes
    from meruhen_bulk_registry import process_birth

    if not birth or process_birth(pid) != birth:
        return False
    user = ctypes.WinDLL('user32', use_last_error=True)
    user.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    user.GetWindowThreadProcessId.restype = wintypes.DWORD
    user.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user.PostMessageW.restype = wintypes.BOOL
    title = 'database ブラウザ取り込み' + (f'（{label}）' if label else '')
    windows = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def collect(hwnd, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(hwnd):
            text = ctypes.create_unicode_buffer(user.GetWindowTextLengthW(hwnd) + 1)
            user.GetWindowTextW(hwnd, text, len(text))
            if text.value.startswith(title):
                windows.append(hwnd)
        return True

    user.EnumWindows(collect, 0)
    for hwnd in windows:
        if process_birth(pid) == birth:
            assert user.PostMessageW(hwnd, 0x0010, 0, 0), ctypes.WinError(ctypes.get_last_error())
            return True
    return False


def restart_app_child(folder, phase):
    """一時データを共有しながら、別々のOSプロセスで通常のアプリを起動・終了する。"""
    folder = Path(folder)
    copy = folder / 'app'
    sys.path.insert(0, str(copy))
    os.chdir(copy)
    import tkinter as tk
    import app
    import browser_import as bi
    import daily_learning_runtime as daily
    from core import Store
    from meruhen_bulk_registry import BulkRegistry

    assert Path(app.ROOT).resolve() == copy.resolve()
    if phase == 'first':
        Store(app.DATA_DIR / 'database.sqlite3', recording=False).close()
    registry = BulkRegistry(app.DATA_DIR / bi.BULK_FOLDER)
    launches = []
    daily_calls = []
    checks = []
    app_stop = folder / f'{phase}.json'

    def command(window_id):
        launches.append(window_id)
        return [sys.executable, str(HERE), '--window', str(app.DATA_DIR / 'database.sqlite3'),
                str(app.ROOT / 'reports'), window_id]

    def run_daily(*args, **kwargs):
        daily_calls.append(registry.has_pending())
        return {'status': '模擬試験の日次学習起動'}

    app.meruhen_browser_command = command
    daily.run_due = lambda *args, **kwargs: (False, None)
    daily.run = run_daily  # 起動の接続だけを点検し、学習そのものは動かさない
    original_init = tk.Tk.__init__

    def init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        self.after(1200, lambda: drive(self))

    tk.Tk.__init__ = init

    def widgets(widget):
        yield widget
        for child in widget.winfo_children():
            yield from widgets(child)

    def steps(root):
        labels = tuple(bi.bulk_label(*key) + '　' for key in bi.BULK_ORDER)
        def rows():
            return [str(w.cget('text')) for w in widgets(root) if w.winfo_class() == 'TLabel'
                    and str(w.cget('text')).startswith(labels)]

        def log():
            return '\n'.join(w.get('1.0', 'end') for w in widgets(root) if w.winfo_class() == 'Text')

        def wait(check, condition):
            deadline = time.monotonic() + 90
            while not check():
                assert time.monotonic() < deadline, (condition, rows(), log(), registry.entries(), launches, daily_calls)
                yield 250

        button = next(w for w in widgets(root) if w.winfo_class() == 'TButton'
                      and '一括取り込み' in str(w.cget('text')))
        if phase == 'first':
            button.invoke()
            button.invoke()
            yield from wait(lambda: len(rows()) == 6 and all('人間認証待ち' in row for row in rows()), '初回6窓')
            records = registry.entries()
            assert len(launches) == len(records) == 6
            assert all(r.entered and r.poll() is None for r in records), records
            checks.append('最初の親画面を通常の終了操作で閉じる')
            return {'pids': {r.window_id: r.pid for r in records}}

        previous = json.loads((folder / 'first.json').read_text(encoding='utf-8'))['pids']
        yield from wait(lambda: len(rows()) == 6 and all('人間認証待ち' in row for row in rows()), '開き直して6窓を表示')
        current = {r.window_id: r.pid for r in registry.entries() if r.poll() is None}
        assert current == previous, (current, previous)
        button.invoke()
        assert not launches and '同じ店・日・向きの窓が起動済み' in log(), launches
        def row_widgets():
            return [str(w) for w in widgets(root) if w.winfo_class() == 'TLabel'
                    and str(w.cget('text')).startswith(labels)]
        original_rows = row_widgets()
        yield 5000  # 起動時の日次学習確認も、引き継いだ窓が稼働中の状態で通す
        assert len(original_rows) == 6 and row_widgets() == original_rows
        assert not daily_calls, daily_calls
        checks.append('開き直し後に同じ6窓を表示し、一括ボタンで追加起動なし')

        old = next(r for r in registry.entries() if (r.store, r.direction) == ('nagamachiminami', 'bottom'))
        assert close_test_window(old.pid, old.birth, '長町南・下'), old
        yield from wait(lambda: any(r.startswith('長町南・下　中断') for r in rows()), '旧窓を中断として表示')
        assert not daily_calls, daily_calls
        button.invoke()
        yield from wait(lambda: len(rows()) == 6 and all('人間認証待ち' in row for row in rows()), '1窓を補充')
        assert len([r for r in registry.entries() if r.poll() is None]) == 6
        # 状態欄で中断が見えた後、2秒周期の終了監視が旧窓の記録を受け取って消す。
        yield from wait(lambda: all(r.window_id != old.window_id for r in registry.entries()), '補充前の旧窓の終了処理')
        records = registry.entries()
        assert len(records) == 6 and len(launches) == 1, (records, launches)
        replacement = next(r for r in records if r.window_id == launches[0])
        assert (replacement.store, replacement.day, replacement.direction) == (old.store, old.day, old.direction)
        assert {r.window_id: r.pid for r in records if r != replacement} == {
            k: v for k, v in previous.items() if k != old.window_id}
        checks.append('1窓だけ閉じると同じ枠だけ補充し、元の5窓を継続')

        for record in records:
            if record != replacement:
                assert close_test_window(record.pid, record.birth, bi.bulk_label(record.store, record.direction)), record
        yield from wait(lambda: registry.entries() == [replacement], '最後の1窓まで終了を監視')
        assert not daily_calls, daily_calls
        (folder / 'release-local-page').touch()
        yield from wait(lambda: daily_calls == [False] and '長町南・下　完了' in log(), '最後の自動完了と学習への接続')
        assert not registry.has_pending()
        checks.append('終了監視を引き継ぎ、最後の窓の自動完了後だけ日次学習を起動')
        return {}

    def drive(root):
        generator = steps(root)

        def tick():
            try:
                root.after(next(generator), tick)
            except StopIteration as done:
                app_stop.write_text(json.dumps({'checks': checks, **done.value}, ensure_ascii=False), encoding='utf-8')
                root.tk.call(root.protocol('WM_DELETE_WINDOW'))
            except Exception:  # noqa: BLE001 - テストの失敗を親プロセスへ返す
                import traceback
                app_stop.write_text(json.dumps({'error': traceback.format_exc()}, ensure_ascii=False), encoding='utf-8')
                root.tk.call(root.protocol('WM_DELETE_WINDOW'))
        tick()

    app.main()


def restart_smoke():
    with tempfile.TemporaryDirectory(prefix='tmp-bulk-restart-', ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        copy = copy_app(folder)
        site = Site({store: machines[:1] for store, machines in MACHINES.items()})
        site.challenge[('entry', 'nagamachiminami')] = True
        env = {**os.environ, 'DATABASE_TEST_BASE': site.serve(),
               'DATABASE_TEST_COPY': str(copy), 'DATABASE_TEST_FOLDER': str(folder)}
        checks = []
        try:
            for phase in ('first', 'reopened'):
                command = [sys.executable, str(HERE), '--restart-app', str(folder), phase]
                with subprocess.Popen(command, env=env) as parent:
                    deadline = time.monotonic() + 240
                    while parent.poll() is None:
                        if (folder / 'release-local-page').exists():
                            site.done(('entry', 'nagamachiminami'))
                        if time.monotonic() > deadline:
                            parent.terminate()  # このテストが起動して保持している親プロセス
                            raise TimeoutError(phase)
                        time.sleep(.2)
                    assert parent.returncode == 0, (phase, parent.returncode)
                result = json.loads((folder / f'{phase}.json').read_text(encoding='utf-8'))
                assert 'error' not in result, result.get('error')
                checks.extend(result['checks'])
        finally:
            # 失敗時も、この試験の台帳と窓タイトル・PIDが一致するWebView2だけを閉じる。
            sys.path.insert(0, str(copy))
            try:
                import browser_import as bi
                from meruhen_bulk_registry import BulkRegistry
                registry = BulkRegistry(copy / 'data' / bi.BULK_FOLDER)
                for record in registry.entries():
                    close_test_window(record.pid, record.birth, bi.bulk_label(record.store, record.direction))
            finally:
                sys.path.pop(0)
        print(json.dumps(checks, ensure_ascii=False, indent=1))
        print('RESTART SMOKE PASSED:', len(checks), 'checks')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].startswith('--confirm-'):
        sys.path.insert(0, os.environ['DATABASE_TEST_COPY'])
        bi = localize(os.environ['DATABASE_TEST_BASE'])
        getattr(bi, '_confirm_' + sys.argv[1].split('-')[-1])(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
    elif len(sys.argv) > 1 and sys.argv[1] == '--window':
        window_child(sys.argv[2:])
    elif len(sys.argv) > 1 and sys.argv[1] == '--app':
        app_child(sys.argv[2])
    elif len(sys.argv) > 1 and sys.argv[1] == '--restart-app':
        restart_app_child(sys.argv[2], sys.argv[3])
    elif len(sys.argv) > 1 and sys.argv[1] == '--restart':
        restart_smoke()
    else:
        if '--stalled' in sys.argv:
            os.environ['MERUHEN_SMOKE_STALLED'] = '1'
        if '--peer-close' in sys.argv or '--stalled' in sys.argv:
            os.environ['MERUHEN_SMOKE_PEER_CLOSE'] = '1'
        with tempfile.TemporaryDirectory(prefix='tmp-bulk-smoke-', ignore_cleanup_errors=True) as folder:
            subprocess.run([sys.executable, str(HERE), '--app', folder], timeout=600)
            result = json.loads((Path(folder) / 'results.json').read_text(encoding='utf-8'))
            print(json.dumps(result, ensure_ascii=False, indent=1))
            assert 'error' not in result, result['error']
            print('SMOKE PASSED:', len(result['passed']), 'checks')
