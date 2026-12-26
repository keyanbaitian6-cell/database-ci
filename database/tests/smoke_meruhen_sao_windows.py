"""手で流す実WebView2の試験：単独の窓を何枚も同時に動かし、スロットが同じころに終わっても、SAOが抜けずに全部閉じるまで（2026-12-26）。

使い方（PCだけ。窓が5つ、1分ほど開く）：.venv/Scripts/python.exe tests/smoke_meruhen_sao_windows.py [--windows 5] [--rescue]
12/26 未明、幸町を何枚もの窓で取ったあと、12/25 のSAOだけが抜けた。サイトの代わりにこのPCの中の模擬ページだけを使い、
DB・設定・ブラウザの保存場所は使い捨て。対象サイトには接続しない。ページの返事は少しずつばらばらに遅らせる。
--rescue では、SAOを受け持った窓をほかの窓が全部閉じたあとに落とし、PCアプリの見張り（sao_watch）が窓を1つ開いて取り直すことを見る。
"""
import json
import os
import random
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
from smoke_meruhen_sao_follow import SLOTS, STORE, SVG, localize, table, win_table  # noqa: E402

MACHINES = {'Alpha': range(700, 705), 'Beta': range(710, 716), 'Gamma': range(720, 724)}


def serve(requests):
    import pachinko
    from collector import HEADERS
    from test_meruhen_sao import page_text

    def content(url):
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        day, rack = query.get('target_date'), query.get('rack_no')
        if url.path.startswith('/saiwaichou/standlist_slot'):
            return table(HEADERS, [((str(r), '9', '2', '2700', '1/245', '0', '11330'), f'/saiwaichou/standgraph?rack_no={r}&target_date={day}')
                                   for r in MACHINES[query['machine_name']]])
        if url.path.startswith('/saiwaichou/standlist_pachi'):
            return table(pachinko.PACHI_HEADERS, [((str(r), '9', '1/300.0', '2700'), f'/saiwaichou/standgraph?rack_no={r}&target_date={day}')
                                                  for r in (51, 53)])
        if rack:
            return SVG + ('' if int(rack) >= 700 else '<pre>' + page_text(int(rack), day) + '</pre>' + win_table(day))
        return '<table>' + ''.join(f'<tr><td><a href="/saiwaichou/standlist_slot/?kind_code=21&machine_name={m}">{m}</a></td><td>{len(r)}台</td></tr>'
                                   for m, r in MACHINES.items()) + '</table>'

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append((round(time.time(), 2), self.path))
            time.sleep(random.uniform(.02, .5))
            body = ('<!doctype html><meta charset="utf-8"><title>database LOCAL TEST</title><body><h3>LOCAL DUMMY</h3>'
                    + content(urlparse(self.path)) + '</body>').encode()
            try:
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.end_headers()
                self.wfile.write(body)
            except OSError:
                pass  # 移動で取り消された読み込み

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def child(folder, index, sao_only=False):
    bi = localize(os.environ['DATABASE_TEST_BASE'])
    base = os.environ['DATABASE_TEST_BASE']
    for store, url in list(bi.BROWSER_URLS.items()):
        bi.OVERLAY_JS = bi.OVERLAY_JS.replace(url, base + SLOTS)
        bi.BROWSER_URLS[store] = base + SLOTS
    original = bi._Bridge
    import sao

    def bridge(*args, **kwargs):
        value = original(*args, **kwargs)
        value._script_path = str(Path(__file__).resolve())
        if sao_only:
            value.set_auto_capture(False, .5)
        else:
            value.set_auto_capture(True, .5, sao.past_days(STORE)[-1], ('top', 'bottom')[index % 2])
        return value

    bi._Bridge = bridge
    bi.run_session(Path(folder) / 'data' / 'dummy.sqlite3', Path(folder) / 'reports', f'smoke{index}', store=STORE, sao_only=sao_only)


def read_log(data):
    path = data / 'logs' / 'meruhen-browser.log'
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.endswith('}')]


def rescue(data, folder, windows):
    """見張りを本番と同じ順（抜けを2回続けて見たら開く）で動かす。間隔だけ短くする。"""
    import sao_watch

    def launch(store):
        windows.append(subprocess.Popen([sys.executable, __file__, '--child', folder, '9', '--sao'], cwd=ROOT, stdout=subprocess.DEVNULL))
    # 模擬の保存は dummy.sqlite3 なので、スロットが終わったかは窓の残した印だけで見る。
    sao_watch.slots_taken = lambda data_dir, store, day, now, opened: (data / 'capture-complete' / f'{store}.json').is_file()
    watch = sao_watch.Watch(data, launch)
    return lambda: watch.tick(False)


def main(count, with_rescue=False):
    import sao
    from core import Store
    with tempfile.TemporaryDirectory(prefix='tmp-sao-windows-', dir=ROOT, ignore_cleanup_errors=True) as folder:
        data = Path(folder) / 'data'
        data.mkdir()
        Store(data / 'dummy.sqlite3').close()
        requests = []
        server = serve(requests)
        os.environ['DATABASE_TEST_BASE'] = f'http://127.0.0.1:{server.server_port}'
        windows = [subprocess.Popen([sys.executable, __file__, '--child', folder, str(i)], cwd=ROOT, stdout=subprocess.DEVNULL)
                   for i in range(count)]
        deadline = time.monotonic() + 110
        killed, tick = not with_rescue, rescue(data, folder, windows)
        while time.monotonic() < deadline and any(w.poll() is None for w in windows):
            time.sleep(.5)
            if not killed:
                started = [item['id'] for item in read_log(data) if item['kind'] == 'sao_follow' and item['event'] == 'start']
                # 早く落とすと、まだ動いている窓が引き継ぐ。ほかの窓が全部閉じたあとに落とす。
                if started and sum(w.poll() is None for w in windows) == 1:
                    # 仮想環境の python は子を1つ起こすので、枝ごと落とす。
                    subprocess.run(['taskkill', '/F', '/T', '/PID', str(windows[int(started[0][5:])].pid)], capture_output=True, check=True)
                    print('受け持ちの窓を落とした：', started[0], flush=True)
                    killed = True
        if with_rescue:
            assert killed and sao.missing_days(data, STORE, sao.past_days(STORE)), '抜けを作れなかった'
            print('抜けを作った：', sao.missing_days(data, STORE, sao.past_days(STORE)))
            for _ in range(2):
                print('見張り：', tick())
            assert len(windows) == count + 1, '見張りが窓を開かなかった'
            while time.monotonic() < deadline and windows[-1].poll() is None:
                time.sleep(.5)
            print('取り直しのあと：', tick())
        stuck = [i for i, w in enumerate(windows) if w.poll() is None]
        for w in windows:
            if w.poll() is None:
                w.kill()
        server.shutdown()
        missing = sao.missing_days(data, STORE, sao.past_days(STORE))
        log = read_log(data)
        for item in log:
            if item['kind'] in ('sao_follow', 'closed') or item['kind'].startswith('auto_'):
                print(item['at'][11:], item['id'], item['kind'], item.get('event', ''), item.get('result', ''), item.get('reason', ''),
                      item.get('place', ''))
        errors = data / 'errors.log'
        print(errors.read_text(encoding='utf-8') if errors.is_file() else 'errors.log なし')
        follow = [p for _, p in requests if 'standlist_pachi' in p]
        print(json.dumps({'stuck': stuck, 'missing': missing, 'sao_lists': len(follow), 'last': requests[-6:]}, ensure_ascii=False, indent=1))
        assert not stuck, f'閉じない窓：{stuck}'
        assert not missing, f'SAOが抜けた日：{missing}'
        assert with_rescue or len(follow) == len(set(follow)), 'SAOの一覧を2つの窓が開いた'
    print('OK')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].startswith('--confirm-'):
        bi = localize(os.environ['DATABASE_TEST_BASE'])
        getattr(bi, '_confirm_' + sys.argv[1].split('-')[-1])(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
    elif len(sys.argv) > 1 and sys.argv[1] == '--child':
        child(sys.argv[2], int(sys.argv[3]), '--sao' in sys.argv)
    else:
        main(int(sys.argv[sys.argv.index('--windows') + 1]) if '--windows' in sys.argv else 5, '--rescue' in sys.argv)
