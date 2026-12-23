"""実WebView2：取り込み窓のブラウザが、自前の DNS ではなく Windows の DNS で名前を引く（2026-12-23、指摘12）。

ブラウザの通信の記録（--log-net-log）を読み、名前を引いた仕事が「自前（HOST_RESOLVER_DNS_TASK）」か
「Windows（HOST_RESOLVER_SYSTEM_TASK）」かを数える。直す前の指定も流して、違いが出ることを確かめる。
ページは localhost の模擬ページだけ。引く名前は存在しない `*.invalid` で、対象サイトにも実DBにもつながない。
手で流す試験（ゲートでは流さない）：
  database\\.venv\\Scripts\\python.exe -X utf8 database\\tests\\smoke_capture_dns.py
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
NAMES = 12
ENV = 'WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'


def window(mode, folder):
    from pscube_import import BROWSER_ARGUMENTS, keep_page_timers, use_system_dns
    os.environ.pop(ENV, None)
    if mode == 'before':
        os.environ[ENV] = BROWSER_ARGUMENTS.replace('AsyncDns,', '')
    else:
        {'site777': keep_page_timers, 'meruhen': use_system_dns}[mode]()
    os.environ[ENV] += f' --log-net-log={Path(folder) / "net.json"}'
    import webview

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            body = b'<!doctype html><meta charset=utf-8><p>dns</p>'
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    watchdog = threading.Timer(45, lambda: os._exit(2))
    watchdog.daemon = True
    watchdog.start()

    def work(view):
        time.sleep(1.5)
        view.evaluate_js(f'for(let i=0;i<{NAMES};i++)fetch("http://capture-dns-"+i+".invalid/",{{mode:"no-cors"}}).catch(()=>{{}});1')
        time.sleep(5)
        view.destroy()

    view = webview.create_window('dns', f'http://127.0.0.1:{server.server_port}/', hidden=True)
    webview.start(work, view, gui='edgechromium', private_mode=False, storage_path=str(Path(folder) / 'profile'))


def count(path):
    text = path.read_text(encoding='utf-8', errors='replace')
    try:
        data = json.loads(text)
    except ValueError:   # 終わりの括弧が書かれる前に閉じた記録
        data = json.loads(text.rstrip().rstrip(',') + ']}')
    kinds = data['constants']['logEventTypes']
    begun = data['constants']['logEventPhase']['PHASE_BEGIN']
    return {name: sum(1 for e in data['events'] if e['type'] == kinds[f'HOST_RESOLVER_{name}_TASK'] and e['phase'] == begun)
            for name in ('DNS', 'SYSTEM')}


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        jobs = {}
        for mode in ('before', 'site777', 'meruhen'):
            place = Path(folder) / mode
            place.mkdir()
            jobs[mode] = place, subprocess.Popen([sys.executable, '-X', 'utf8', __file__, mode, str(place)])
        seen = {}
        for mode, (place, job) in jobs.items():
            assert job.wait(60) == 0, f'{mode}：窓が終わらない'
            time.sleep(1)
            seen[mode] = count(place / 'net.json')
        print(json.dumps(seen, ensure_ascii=False))
        assert seen['before']['DNS'] >= NAMES, '直す前の指定で自前の DNS が使われていない（この確認では違いを見られない）'
        for mode in ('site777', 'meruhen'):
            assert seen[mode]['DNS'] == 0 and seen[mode]['SYSTEM'] >= NAMES, (mode, seen[mode])
    print('PASS: 取り込み窓の指定では Windows の DNS だけを使う')


if __name__ == '__main__':
    window(*sys.argv[1:]) if len(sys.argv) > 1 else main()
