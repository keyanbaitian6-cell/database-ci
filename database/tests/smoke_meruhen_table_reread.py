"""手で流す実WebView2の試験：表の読み直しの窓が、3時より前に取った機種だけを1回ずつ開き、新しい値を保存して自分で閉じる（2026-12-30）。

使い方（PCだけ。窓が1つ、30秒ほど開く。日本時間3時〜24時に流す）：.venv/Scripts/python.exe tests/smoke_meruhen_table_reread.py
サイトの代わりにこのPCの中の模擬ページだけを使い、DB・設定・ブラウザの保存場所は使い捨て。対象サイトには接続しない。
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
from smoke_meruhen_sao_follow import STORE, localize, SLOTS, table  # noqa: E402

# 名前: (台番号, サイトの一覧の台数)。Gamma は3時過ぎに取ってあり、Beta は翌日に増台して一覧の台数が多い。
MACHINES = {'Alpha': (range(700, 703), 3), 'Beta': (range(710, 712), 5), 'Gamma': (range(720, 722), 2)}


def child(folder):
    import meruhen_sao
    import sao
    import table_reread
    from collector import HEADERS
    from core import Store
    data = Path(folder) / 'data'
    data.mkdir()
    db_path = data / 'database.sqlite3'
    day = sao.past_days(STORE)[-1]
    after = datetime.fromisoformat(f'{day}T00:00:00+09:00') + timedelta(days=1)
    db = Store(db_path)
    for name, (racks, _) in MACHINES.items():
        db.save([dict(store=STORE, kind_code=21, day=day, machine=name, rack=r, games=2500, bb=9, rb=2,
                      captured_at=(after + timedelta(hours=3 if name == 'Gamma' else 0, minutes=1)).isoformat()) for r in racks])
    db.close()
    requests = []

    def content(url):
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path.startswith('/saiwaichou/standlist_slot'):
            return table(HEADERS, [((str(r), '9', '2', '2500' if r == 700 else '2700', '1/245', '0', '11330'),
                                    f'/saiwaichou/standgraph?rack_no={r}&target_date={query.get("target_date")}')
                                   for r in MACHINES[query['machine_name']][0]])
        return '<table>' + ''.join(f'<tr><td><a href="/saiwaichou/standlist_slot/?kind_code=21&machine_name={m}">{m}</a></td><td>{n}台</td></tr>'
                                   for m, (_, n) in MACHINES.items()) + '</table>'

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            body = ('<!doctype html><meta charset="utf-8"><title>database LOCAL TEST</title><body><h3>LOCAL DUMMY</h3>'
                    + content(urlparse(self.path)) + '</body>').encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = os.environ['DATABASE_TEST_BASE'] = f'http://127.0.0.1:{server.server_port}'
    bi = localize(base)
    for store, url in list(bi.BROWSER_URLS.items()):
        bi.OVERLAY_JS = bi.OVERLAY_JS.replace(url, base + SLOTS)
        bi.BROWSER_URLS[store] = base + SLOTS
    meruhen_sao.Follow.start = classmethod(lambda *args, **kwargs: None)   # 続けて取るSAOは smoke_meruhen_sao_follow.py で見る
    original = bi._Bridge

    def bridge(*args, **kwargs):
        value = original(*args, **kwargs)
        value._script_path = str(Path(__file__).resolve())
        return value

    bi._Bridge = bridge
    bi.run_session(db_path, Path(folder) / 'reports', 'smoke', store=STORE, bulk={'day': day, 'direction': 'top'}, reread=True)
    server.shutdown()
    notice = bi.take_finished_message(data, 'smoke')
    tables = [parse_qs(urlparse(p).query)['machine_name'][0] for p in requests if 'standlist_slot' in p]
    numbers = {rack: value[0] for (_, rack), value in table_reread.numbers(data, STORE, day).items()}
    print(json.dumps({'day': day, 'notice': notice, 'requests': requests, 'games': numbers}, ensure_ascii=False, indent=1), flush=True)
    assert notice and '変わった台：4台（G数の差の合計 +800G）' in notice, notice
    assert tables == ['Alpha', 'Beta'], tables
    assert not [p for p in requests if 'standgraph' in p], '台のページは開かない'
    lists = [p for p in requests if 'rack_info_kt' in p]
    assert len(lists) == 2, f'機種一覧は最初と最後だけ：{lists}'
    assert numbers == {700: 2500, 701: 2700, 702: 2700, 710: 2700, 711: 2700, 720: 2500, 721: 2500}, numbers
    assert not (data / 'errors.log').is_file(), (data / 'errors.log').read_text(encoding='utf-8')


def main():
    with tempfile.TemporaryDirectory(prefix='tmp-reread-', dir=ROOT, ignore_cleanup_errors=True) as folder:
        window = subprocess.Popen([sys.executable, __file__, '--child', folder], cwd=ROOT)
        try:
            code = window.wait(timeout=90)
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill', '/F', '/T', '/PID', str(window.pid)], capture_output=True)
            log = Path(folder) / 'data' / 'logs' / 'meruhen-browser.log'
            print(log.read_text(encoding='utf-8')[-3000:] if log.is_file() else '記録なし')
            raise SystemExit('90秒で閉じなかった')
    assert code == 0, code
    print('OK')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].startswith('--confirm-'):
        bi = localize(os.environ['DATABASE_TEST_BASE'])
        getattr(bi, '_confirm_' + sys.argv[1].split('-')[-1])(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
    elif len(sys.argv) > 1 and sys.argv[1] == '--child':
        child(sys.argv[2])
    else:
        main()
