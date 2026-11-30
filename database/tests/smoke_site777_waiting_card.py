"""読み込み待ちのカード（2026-11-30）を実 WebView2 で確かめる。localhost だけを使い、サイトには接続しない。

1. 速いページ（読み込み完了まで約0秒）には出さない。
2. 部品の読み込みが遅いページ（画像が8秒返らない）では、本文が出て約1.5秒後に「読み込み待ち」のカードが出る
   （pywebview の evaluate_js はこの間は空の答えになるので、run_js で入れられることを確かめる）。
3. 読み込みが完了したら、本番と同じ取り込みカード（site777_overlay.js）が入り、待ちのカードは消える。
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import webview  # noqa: E402
from capture_card import CARD_JS  # noqa: E402
import site777_browser  # noqa: E402

SITE = 'https://m.site777.jp'


class Api:
    def state(self):
        return {'enabled': False, 'epoch': 1, 'ready': False, 'day': '2026-11-09', 'days': ['2026-11-09'],
                'status': '停止', 'added': 0, 'kept': 0}

    def save_overlay_layout(self, raw):
        return None

    def machine_status(self, raw):
        return {'day': '2026-11-09', 'status': []}


def main():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path.startswith('/slow.png'):
                time.sleep(8)
                self.send_response(404)
                self.end_headers()
                return
            slow = 'pan=2' in self.path
            body = ('<h2 class=page-title>一覧</h2>' + ('<img src="/slow.png">' if slow else '')).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_address[1]}'
    page = lambda n: f'{base}/f/D0300.do?pmc=04034001&clc=03&urt=2000&pan={n}'  # noqa: E731
    result = {'ok': True}
    notes = []
    log = type('Log', (), {'write': lambda self, kind, **data: notes.append(kind)})()
    window = webview.create_window('サイトセブン読み込み待ち・ローカル試験（自動終了）', page(1), width=560, height=800,
                                   js_api=Api())
    completed = []

    def mapped_js(name):
        def current():
            raw = window.get_current_url() or ''
            assert raw.startswith(base + '/'), raw
            return json.dumps(raw.replace(base, SITE, 1))
        return lambda: (ROOT / 'assets' / name).read_text(encoding='utf-8').replace(
            'const u=new URL(location.href);', 'const u=new URL(' + current() + ');')

    waiting = mapped_js('site777_waiting.js')
    overlay = mapped_js('site777_overlay.js')
    reader = (ROOT / 'assets' / 'site777_capture.js').read_text(encoding='utf-8')
    handlers = []

    def install():
        handlers.extend(site777_browser.keep_popups_here(window, log, content_loaded=site777_browser.waiting_card(
            window, lambda: {}, log, script=lambda: CARD_JS + '\n;' + waiting())))

    def loaded():
        completed.append(time.monotonic())
        try:
            window.evaluate_js(CARD_JS + '\n;' + reader + '\n;' + overlay())
        except Exception:
            result.update(ok=False, error=traceback.format_exc())

    def has(element_id):
        return window.run_js(f"!!document.getElementById('{element_id}')") in (True, 'true')

    def exercise():
        try:
            deadline = time.monotonic() + 15
            while not completed and time.monotonic() < deadline:
                time.sleep(0.1)
            assert completed, '最初のページが読み込めません'
            time.sleep(2.5)
            assert notes.count('waiting_card') == 0, ('速いページには出さない', notes)
            window.run_js(f"location.href={json.dumps(page(2))}")
            start = time.monotonic()
            shown = None
            while time.monotonic() - start < 6:
                if has('database-site777-waiting'):
                    shown = time.monotonic() - start
                    break
                time.sleep(0.1)
            assert shown is not None, ('読み込み中に待ちのカードが出ない', notes)
            assert len(completed) == 1, '待ちのカードは読み込み完了の前に出る'
            assert window.run_js("document.getElementById('database-site777-waiting').textContent").find(
                '読み込みが終わるのを待っています') >= 0
            while len(completed) < 2 and time.monotonic() - start < 15:
                time.sleep(0.1)
            assert len(completed) == 2, '遅いページの読み込みが完了しない'
            deadline = time.monotonic() + 5
            while not has('database-site777-auto') and time.monotonic() < deadline:
                time.sleep(0.1)
            assert has('database-site777-auto'), '取り込みカードが入らない'
            assert not has('database-site777-waiting'), '取り込みカードが入ったのに待ちのカードが残る'
            result.update(shown_after=round(shown, 1), completed_after=round(completed[1] - start, 1),
                          notes=[n for n in notes if n.startswith('waiting')])
            assert notes.count('waiting_card') == 1, notes
        except Exception:
            result.update(ok=False, error=traceback.format_exc())
        finally:
            window.destroy()

    window.events.before_show += install
    window.events.loaded += loaded
    with tempfile.TemporaryDirectory() as folder:
        webview.start(exercise, gui='edgechromium', private_mode=True, storage_path=folder)
    server.shutdown()
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
