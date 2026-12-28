"""手で流す実WebView2の試験：止まったメルヘンの窓が、自動で再開する（2026-12-27 利用者「1分後に再開、3回までにして」）。

使い方（PCだけ。窓が4つ同時に、1〜2分開く）：.venv/Scripts/python.exe tests/smoke_meruhen_resume.py [幸町|名掛丁|長町南|SAOだけ]
サイトの代わりに、このPCの中の模擬ページだけを使う。DB・設定は使い捨てで、対象サイトには接続しない。本番の run_session・
取り込みカード・保存の別プロセスをそのまま使い、替えるのはサイトの場所と、待ち時間（1分→4秒）だけ。

幸町（単独の窓・続けてSAO）：止まる理由を1台に1つずつ出す（HTTP 500・通信が切れる・Cookieの案内・読み込みが終わらない・
グラフの線が無い・保存を断られる・ブラウザの表示部分が落ちる）。どれも1回の読み込み直しで続き、済んだ機種を取り直さずに
最後まで保存して窓が閉じる。
名掛丁（一括の窓）：始める前のCookieの案内・規約（人が押すまで触らない）・機種一覧でないページ。始めたあとは、何度開いても
保存できない台で3回読み込み直し、止めて理由を残す。
長町南（単独の窓）：人間認証は待つだけ。最小化したままでもタスクバーの点滅で知らせ、記録に残し、済んだら点滅を止める。
利用者がOFFにしたら読み込み直さない。HTTP 429 で断られたら止め、点滅で知らせる。
SAOだけ（見張りが開く窓、幸町）：入口が開けなくても続け、取り終えて閉じる。
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
STORES = {'幸町': 'saiwaichou', '名掛丁': 'vegasnakakecho', '長町南': 'nagamachiminami', 'SAOだけ': 'saiwaichou'}
DELAY = 4.0
KIND = '1000円46枚スロット'


def localize(base):
    import browser_import as bi
    import collector
    import meruhen_sao
    from smoke_meruhen_sao_follow import SAO_LIST
    collector.HOST = '127.0.0.1'
    bi.is_allowed_url = lambda url: (isinstance(url, str) and url.startswith(base + '/')
                                     and collector.store_from_url_parts('127.0.0.1', urlparse(url).path) is not None)
    for store, old in list(bi.BROWSER_URLS.items()):
        bi.BROWSER_URLS[store] = f'{base}/{collector.store_url_path(store)}/rack_info'
        bi.OVERLAY_JS = bi.OVERLAY_JS.replace(old, bi.BROWSER_URLS[store])
    page, listing = bi.machine_list_page, bi.machine_list_url
    local = lambda url: url and url.replace('https://127.0.0.1/', base + '/')
    bi.machine_list_page = lambda store: local(page(store))
    bi.machine_list_url = lambda store, day, after=None: local(listing(store, day, after))
    meruhen_sao.LIST_URL = base + SAO_LIST
    return bi


class Site:
    """模擬サイト。trouble は {台番号など: [出す不具合, …]}。並びの先頭から1回ずつ出し、'いつも' が付くものは出し続ける。
    '2秒間は切断' は、つながらないときにブラウザが自分ですぐ開き直す分も切る。"""

    def __init__(self, store, machines, trouble):
        import collector
        self.store, self.path = store, collector.store_url_path(store)
        self.kind = '21' if store != 'vegasnakakecho' else 'U'
        self.machines, self.trouble = machines, trouble
        self.requests, self.times, self.lock = [], [], threading.Lock()
        self.cut_until = None
        self.release = threading.Event()
        site = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                site.answer(self)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f'http://127.0.0.1:{self.server.server_port}'

    def next_trouble(self, key):
        with self.lock:
            queue = self.trouble.get(key)
            if not queue:
                return None
            if queue[0] == '2秒間は切断':
                self.cut_until = self.cut_until or time.monotonic() + 2
                if time.monotonic() < self.cut_until:
                    return '切断'
                queue.pop(0)
                return None
            return queue[0] if queue[0].startswith('いつも') else queue.pop(0)

    def seen(self, text):
        with self.lock:
            return [p for p in self.requests if text in p]

    def answer(self, request):
        url = urlparse(request.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == '/slow.png':
            self.release.wait(60)   # いつまでも終わらない部品
            return
        if url.path == '/favicon.ico':
            request.send_error(404)
            return
        with self.lock:
            self.requests.append(request.path)
            self.times.append(time.monotonic())
        page = url.path.strip('/').split('/')[-1]
        key = query.get('rack_no') or page
        trouble = self.next_trouble(key) or ''
        if trouble == '切断':
            request.connection.close()
            return
        if 'Cookie' in trouble or '規約' in trouble:
            request.send_response(302)
            request.send_header('Location', '/cookies_permission?request_url=x' if 'Cookie' in trouble
                                else f'/{self.path}/protection_redirect')
            request.end_headers()
            return
        status = next((code for code in (500, 429) if str(code) in trouble), 200)
        body = ('<!doctype html><meta charset="utf-8"><title>database LOCAL TEST</title><body><h3>LOCAL DUMMY</h3>'
                + self.content(page, query, trouble) + '</body>').encode()
        request.send_response(status)
        request.send_header('Content-Type', 'text/html; charset=utf-8')
        request.send_header('Content-Length', str(len(body)))
        request.end_headers()
        request.wfile.write(body)

    def content(self, page, query, trouble):
        import pachinko
        from collector import HEADERS_NO_MAX_HOLD
        from smoke_meruhen_sao_follow import SVG, table, win_table
        from test_meruhen_sao import page_text
        day, rack = query.get('target_date'), query.get('rack_no')
        if page == 'cookies_permission':
            return '<p>Cookieを有効にしてください</p>'
        if page == 'protection_redirect':
            return f'<p>利用規約</p><button onclick="location.href=\'/{self.path}/rack_info?agreed=1\'">同意する</button>'
        if page == 'rack_info':
            return f'<ul><li><a href="/{self.path}/rack_info_kt/?kind_code={self.kind}">{KIND}</a></li></ul>'
        if page == 'rack_info_kt':
            return '<table>' + ''.join(
                f'<tr><td><a href="/{self.path}/standlist_slot/?kind_code={self.kind}&machine_name={name}">{name}</a></td><td>1台</td></tr>'
                for name in self.machines) + '</table>'
        if page == 'standlist_slot':
            number = self.machines[query['machine_name']]
            # 一覧に最大持玉は無い（幸町の実際のページと同じ）。グラフ内の数字が空のままだと、保存を断られる。
            return table(HEADERS_NO_MAX_HOLD, [((str(number), '9', '2', '2700', '1/245', '0'),
                                    f'/{self.path}/standgraph?rack_no={number}&target_date={day}')])
        if page == 'standlist_pachi':
            if day != self.sao_day:
                return '<p>該当する台情報が見つかりませんでした</p>'
            return table(pachinko.PACHI_HEADERS, [((str(r), '9', '1/300.0', '2700'), f'/{self.path}/standgraph?rack_no={r}&target_date={day}')
                                                  for r in (51, 53)])
        if rack in ('51', '53'):
            return SVG + '<pre>' + page_text(int(rack), day) + '</pre>' + win_table(day)
        if '認証' in trouble:
            return '<p>私はロボットではありません</p>'
        if '終わらない' in trouble:
            return SVG + '<img src="/slow.png">'
        if '線が無い' in trouble:
            return SVG.replace('<line y1="200.5"/>', '')
        if '断られる' in trouble:
            return SVG.replace('>2700<', '><').replace('>9<', '><').replace('>2<', '><').replace('>11330<', '><')
        return SVG


def child(folder, name):
    import meruhen_bulk
    import meruhen_resume
    import sao
    from core import Store
    meruhen_resume.RESUME_DELAY, meruhen_resume.NOTICE_AFTER, meruhen_resume.PERSON_AFTER = DELAY, DELAY / 2, 1.0
    store = STORES[name]
    data = Path(folder) / 'data'
    data.mkdir()
    db_path = data / 'dummy.sqlite3'
    Store(db_path).close()
    day = sao.past_days('saiwaichou')[-1]
    bulk = name == '名掛丁'
    trouble = {
        '幸町': {'102': ['HTTP 500'], '103': ['2秒間は切断'], '104': ['Cookieの案内'], '105': ['終わらない'], '106': ['線が無い'],
               '107': ['断られる'], '108': ['落ちる'], 'standlist_pachi': ['HTTP 500'], '53': ['Cookieの案内']},
        '名掛丁': {'rack_info': ['Cookieの案内', '規約'], '202': ['いつも断られる']},
        '長町南': {'302': ['認証', '認証'], '303': ['線が無い'], '304': ['いつもHTTP 429']},
        'SAOだけ': {'rack_info': ['HTTP 500']},
    }[name]
    first = {'幸町': 101, '名掛丁': 201, '長町南': 301, 'SAOだけ': 401}[name]
    count = {'幸町': 8, '名掛丁': 2, '長町南': 5, 'SAOだけ': 1}[name]
    site = Site(store, {f'M{i}': first + i for i in range(count)}, trouble)
    site.sao_day = day
    os.environ['DATABASE_TEST_BASE'] = site.base
    bi = localize(site.base)
    assert 'const GRAPH_NUMBERS_WAIT_MS = 20000' in bi.OVERLAY_JS
    bi.OVERLAY_JS = bi.OVERLAY_JS.replace('const GRAPH_NUMBERS_WAIT_MS = 20000', 'const GRAPH_NUMBERS_WAIT_MS = 1000')
    bi.BulkRegistry.admits = lambda *args: True     # 親画面が無いので、台帳の登録だけ省く
    made, results, flashes = [], {}, []
    original, real_flash = bi._Bridge, bi.flash_taskbar
    # 本物の FlashWindowEx を、この試験の本物の窓に使う（found は、窓が見つかって呼べたか）。
    bi.flash_taskbar = lambda title, on, pid=None: flashes.append((on, real_flash(title, on, pid)))

    def bridge(*args, **kwargs):
        value = original(*args, **kwargs)
        value._script_path = str(Path(__file__).resolve())
        made.append(value)
        return value

    bi._Bridge = bridge

    def wait_for(what, check, seconds=60):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if check():
                return
            time.sleep(.1)
        raise AssertionError(f'{what}：{made[0].get_auto_capture()}・{site.requests[-5:]}')

    def quiet(what, seconds=DELAY * 2.5):
        """この間、窓がサイトを開き直さない。"""
        before = len(site.requests)
        time.sleep(seconds)
        assert len(site.requests) == before, f'{what}なのに読み込み直した：{site.requests[before:]}'

    def on_page(text):
        return text in (made[0]._window.get_current_url() or '') and made[0]._overlay_ready.is_set()

    def message():
        return made[0].get_auto_capture()['message']

    def kill_renderer():
        """この試験の窓の表示部分だけを落とす。"""
        from System import Action
        native, found = made[0]._window.native, []
        native.Invoke(Action(lambda: found.extend(
            int(p.ProcessId) for p in native.webview.CoreWebView2.Environment.GetProcessInfos() if str(p.Kind) == 'Renderer')))
        for pid in found:
            os.kill(pid, 9)
        return found

    def person():
        """利用者の代わり。"""
        me = made[0]
        if name == 'SAOだけ':
            me._auto.configure(False, .5)   # 待ち時間を縮めた分、取り込みの間隔も縮める
            return
        wait_for('窓の準備', lambda: me._window is not None and me._overlay_ready.is_set() or bulk)
        if bulk:
            starter = me._on_reopen.__self__
            starter.seconds = .5
            status = lambda: bi.read_bulk_status(data, 'smoke') or {}
            wait_for('Cookieの案内', lambda: status().get('state') == 'stopped' and 'Cookie' in status()['message'])
            assert '自動で再開します（1/3回目）' in status()['message'], status()
            wait_for('規約の画面', lambda: status().get('state') == 'auth' and '利用規約' in status()['message'])
            quiet('規約の画面')
            me._window.evaluate_js("document.querySelector('button').click()")
            wait_for('機種一覧でないページ', lambda: status().get('state') == 'stopped' and '進めませんでした' in status()['message'])
            wait_for('取り込みの開始', lambda: status().get('state') == 'running')
            wait_for('あきらめる', lambda: status().get('gave_up') is True, 90)
            report = status()
            assert report['state'] == 'stopped' and '3回読み込み直しても進みませんでした' in report['message'], report
            quiet('あきらめた窓')
            window = meruhen_bulk.BulkWindow(store, day, 'top', 'smoke', None)
            assert window.auth_entered(data), '止まったまま、書き出しを待たせない'
            me._window.destroy()
            return
        me.set_auto_capture(True, .5, day, 'top')
        me._window.evaluate_js('location.href = ' + json.dumps(bi.machine_list_page(store)))
        if name == '幸町':
            wait_for('落とす台', lambda: on_page('rack_no=108'), 120)
            results['killed'] = kill_renderer()
            wait_for('落ちたことの表示', lambda: '異常終了' in message() or len(site.seen('rack_no=108')) > 1)
            return
        me._window.minimize()
        wait_for('人間認証', lambda: on_page('rack_no=302'))
        quiet('人間認証')
        assert flashes == [(True, True)], f'最小化した窓の点滅：{flashes}'
        assert '自動で再開' not in message() and me.get_auto_capture()['enabled'], message()
        site.trouble['302'].clear()
        me._window.evaluate_js('location.reload()')     # 人が済ませた
        wait_for('線が無い台', lambda: on_page('rack_no=303'))
        wait_for('点滅を止める', lambda: flashes == [(True, True), (False, True)], 10)
        wait_for('予定の表示', lambda: '自動で再開します（1/3回目）' in message())
        assert 'ごろ自動で再開' in me._window.evaluate_js("document.getElementById('database-overlay').innerText")
        me.set_auto_capture(False, .5)
        quiet('OFFにした窓')
        me.set_auto_capture(True, .5, day, 'top')
        wait_for('断られた台', lambda: '時間を置いてから' in message())
        assert not me.get_auto_capture()['enabled']
        quiet('断られた窓')
        assert flashes[2:] == [(True, True)], f'断られた窓の点滅：{flashes}'
        me._window.destroy()

    def run_person():
        try:
            while not made:
                time.sleep(.05)
            person()
        except BaseException as error:  # noqa: BLE001 - 試験の失敗を残して窓を閉じる
            results['error'] = repr(error)
            made[0]._window.destroy()

    threading.Thread(target=run_person, daemon=True).start()
    started = time.monotonic()
    bi.run_session(db_path, Path(folder) / 'reports', 'smoke', store=store,
                   **({'bulk': {'day': day, 'direction': 'top'}} if bulk else {'sao_only': True} if name == 'SAOだけ' else {}))
    site.release.set()
    log = [json.loads(line) for line in (data / 'logs' / bi.BROWSER_LOG).read_text(encoding='utf-8').splitlines()]
    resumes = [(e['reason'][:40], e['count'], e['place']) for e in log if e['kind'] == 'auto_resume']
    # 同じ台のページを開き直すまでの秒数（読み込みの秒数を含む）。
    gaps = {r: [round(b - a, 1) for a, b in zip(at, at[1:])] for r in map(str, range(first, first + count))
            if len(at := [t for t, p in zip(site.times, site.requests) if f'rack_no={r}&' in p]) > 1}
    print(json.dumps({'店': name, '秒': round(time.monotonic() - started), '再開': resumes, '間隔': gaps, '結果': results,
                      '要求': site.requests}, ensure_ascii=False, indent=1), flush=True)
    assert 'error' not in results, results['error']
    db = Store(db_path)
    try:
        saved = {row['rack']: bool(row['detail_url']) for row in db.rows(day, None, store)}
    finally:
        db.close()
    pages = [p for p in site.requests if 'standgraph' in p]
    tables = [p for p in site.requests if 'standlist_slot' in p]
    if name == '幸町':
        assert results['killed'], '表示部分を落とせていない'
        assert set(saved) == set(range(101, 109)), saved
        assert len(tables) == len(set(tables)) == 8, f'済んだ機種の表を取り直した：{tables}'
        # 103番台は、つながらないとブラウザが自分ですぐ開き直す分を含むので、数えない。
        assert [len(site.seen(f'rack_no={r}&')) for r in range(101, 109) if r != 103] == [1] + [2] * 6, pages
        assert any('通信に失敗' in reason for reason, _, _ in resumes), resumes
        assert all(DELAY <= gap <= DELAY + 6 for r, [gap, *_] in gaps.items() if r != '103'), gaps
        assert [c for _, c, _ in resumes] == [1] * 9, resumes
    if store == 'saiwaichou':
        notice = bi.take_finished_message(data, 'smoke')
        assert notice and '続けて幸町のSAO' in notice and '取り切れませんでした' not in notice, notice
        store_ = sao.SaoStore(data / sao.DB_NAME)
        try:
            assert [(r['rack'], bool(r.get('graph'))) for r in store_.rows()] == [(51, True), (53, True)], store_.rows()
        finally:
            store_.close()
    if name == 'SAOだけ':
        assert len(site.seen('/rack_info')) == 2 and [c for _, c, _ in resumes] == [1] and not tables, site.requests
    if name == '名掛丁':
        assert len(site.seen('rack_no=202&')) == 4, pages
        assert [c for _, c, _ in resumes] == [1, 1, 1, 2, 3] or [c for _, c, _ in resumes] == [1, 2, 1, 2, 3], resumes
        assert '3回読み込み直しても進みませんでした' in (data / 'errors.log').read_text(encoding='utf-8')
    if name == '長町南':
        assert len(site.seen('rack_no=304&')) == 1, '断られた台を開き直した'
        told = [(e['kind'], '確認画面' in e.get('reason', '')) for e in log if e['kind'].startswith('auto_person')]
        assert told == [('auto_person', True), ('auto_person_done', False)], told
        assert [c for _, c, _ in resumes] == [1], resumes


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].startswith('--confirm-'):
        bi = localize(os.environ['DATABASE_TEST_BASE'])
        getattr(bi, '_confirm_' + sys.argv[1].split('-')[-1])(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
    elif len(sys.argv) > 3 and sys.argv[1] == '--child':
        child(sys.argv[2], sys.argv[3])
    else:
        names = sys.argv[1:] or list(STORES)
        with tempfile.TemporaryDirectory(prefix='tmp-resume-smoke-', dir=ROOT, ignore_cleanup_errors=True) as folder:
            children = []
            for index, name in enumerate(names):
                own = Path(folder) / str(index)
                own.mkdir()
                children.append((name, subprocess.Popen([sys.executable, '-X', 'utf8', __file__, '--child', str(own), name], cwd=ROOT)))
            failed = [name for name, process in children if process.wait(timeout=170)]
        print('失敗：' + '、'.join(failed) if failed else 'OK')
        sys.exit(bool(failed))
