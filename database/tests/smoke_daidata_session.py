"""実WebView2＋localhost合成ページ（一覧・31台リスト・31台遅延SVGグラフ）の検証。外部サイト・実DBは使わない。"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import traceback
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from capture_card import CARD_JS  # noqa: E402
import daidata_import as di  # noqa: E402
import webview  # noqa: E402

NOW = datetime.fromisoformat('2026-12-22T01:30:00+09:00')
MODEL = '試験ｼﾞｬｸﾞﾗｰ3'
MODEL_Q = quote(MODEL, safe='')
INDEX_SOURCE = 'https://daidata.goraggio.com/101200/list?mode=psModelNameSearch&ballPrice=20.00&ps=S'
LIST_SOURCE = f'https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&hist_num=1&model={MODEL_Q}&ps=S'
GRAPH_SOURCE = LIST_SOURCE + '&tab=graph'


def _grid(width: int, zero: int) -> str:
    """実画面と同じ、ゼロ線と45pxごとの目盛り線。"""
    return (f'<line x1="0" y1="{zero}" x2="{width}" y2="{zero}" stroke="#808080"/>'
            + ''.join(f'<line x1="0" y1="{zero + 45 * n}" x2="{width}" y2="{zero + 45 * n}" class="yshaftdash"/>'
                      for n in (-3, -2, -1, 1, 2, 3)))


def sample_svg(rack: int, uuid: str = '1') -> str:
    end_y = 140 + (rack % 7) * 10
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0,0,370,400">'
        f'<defs><clipPath id="graph-uuid-{uuid}"></clipPath></defs>' + _grid(370, 190) +
        f'<path d="M0,190 L120,175 L240,205 L370,{end_y}" fill="none" stroke="#ff0000"/>'
        '</svg>'
    )


def sample_week_svg(rack: int, first_day: str = '2026-12-15') -> str:
    """[sample_svg] を7列目（12/21）に描いた7日間のグラフ。日別は1,000枚/90px、7日間は1,000枚/180px。"""
    end_y = 210 - 2 * (50 - (rack % 7) * 10)
    start = date.fromisoformat(first_day)
    labels = ''.join(f'<text x="{42.5 * i}" y="395">{d.month}/{d.day}</text>'
                     for i in range(8) for d in [start + timedelta(days=i)])
    xs = [255 + x * 42.5 / 370 for x in (0, 120, 240, 370)]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0,0,340,400">' + _grid(340, 210) + labels +
        f'<path d="M{xs[0]},210 L{xs[1]},180 L{xs[2]},240 L{xs[3]},{end_y}" fill="none" stroke="#ff0000"/>'
        '</svg>'
    )


def fixture_html(kind: str) -> bytes:
    header = '<dl id="shopInfo"><dt>P-STATION&amp;Ⅱスロット館</dt></dl>'
    if kind == 'index':
        body = (
            '<ul class="m_list">'
            f'<li class="Slot"><a href="{LIST_SOURCE}">{MODEL} 20円スロット | 31台</a></li>'
            '<li class="Slot"><a href="https://daidata.goraggio.com/101200/unit_list?ballPrice=20.00&amp;model=L%E8%A9%A6%E9%A8%93AT&amp;ps=S">L試験AT 20円スロット | 1台</a></li>'
            '</ul>'
        )
    elif kind in ('list', 'today'):
        today = kind == 'today'
        rows = ''.join(
            f'<tr><td>{rack}</td><td>3,000</td><td>10</td><td>8</td><td>0</td><td>900</td></tr>'
            for rack in range(1001, 1032)
        )
        body = (
            f'<div id="graph-sel"><h2>{MODEL}</h2><span>20円スロット</span>'
            '<form onchange="this.submit()"><select name="hist_num">'
            f'<option value="0"{" selected" if today else ""}>2026-12-22</option>'
            f'<option value="1"{"" if today else " selected"}>2026-12-21</option>'
            '</select></form>'
            # 実画面と同じ：当日の台一覧では hist_num が空文字のまま送られる。
            '<form method="get" action="/101200/unit_list"><input type="hidden" name="tab" value="graph">'
            '<input type="hidden" name="ballPrice" value="20.00">'
            f'<input type="hidden" name="hist_num" value="{"" if today else 1}">'
            f'<input type="hidden" name="model" value="{MODEL}"><input type="hidden" name="ps" value="S">'
            '<button type="submit">グラフ表示</button></form>'
            '</div>'
            '<div id="graph"><table class="tablesorter">'
            '<thead><tr><th>台番号</th><th>累計スタート</th><th>BB回数</th><th>RB回数</th><th>ART回数</th><th>最大持ち玉</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>'
        )
    else:
        svgs = json.dumps({r: [sample_svg(r), sample_week_svg(r)] for r in range(1001, 1032)})
        items = []
        for rack in range(1001, 1032):
            unit_json = json.dumps({
                '台番号': rack, '累計スタート': 3000, 'BB回数': 10, 'RB回数': 8, 'ART回数': 0, '最大持ち玉': 900,
            }, ensure_ascii=False).replace('"', '&quot;')
            items.append(
                f'<li class="js-slampGraphItem" data-unit="{unit_json}" style="min-height:220px;margin:16px 0">'
                f'<div class="graphView-header"><span class="num">{rack}</span></div>'
                '<time data-graph-id="day">2026/12/21</time>'
                f'<div class="js-unit-graph" data-loaded="0" data-rack="{rack}">'
                '<div class="unit-graph-loading">読込中…</div>'
                '</div></li>'
            )
        body = (
            f'<div id="graph-sel"><h2>{MODEL}</h2><span>20円スロット</span></div>'
            f'<a href="{GRAPH_SOURCE}">12/21</a>'
            f'<ul class="js-slampGraphList">{"".join(items)}</ul>'
            f'<script>const SVGS = {svgs};</script>'
            '''<script>
            const loadBox = box => {
              if (box.getAttribute('data-loaded') === '1') return;
              const rack = Number(box.dataset.rack);
              if (window.EMPTY_RACK === rack) { box.innerHTML = ''; box.setAttribute('data-loaded', '1'); return; }
              box.innerHTML = '<div data-graph-id="day">' + SVGS[rack][0] + '</div><div data-graph-id="week" style="display:none">'
                + SVGS[rack][1] + '</div>';
              box.setAttribute('data-loaded', '1');
            };
            const obs = new IntersectionObserver(entries => entries.forEach(e => {
              if (e.isIntersecting) { loadBox(e.target); obs.unobserve(e.target); }
            }));
            document.querySelectorAll('.js-unit-graph').forEach(b => obs.observe(b));
            </script>'''
        )
    return (
        '<!doctype html><meta charset="utf-8"><link rel="icon" href="data:,">'
        f'<div id="test-page">{kind}</div>{header}{body}'
    ).encode('utf-8')


def main():
    result = {}
    watchdog = threading.Timer(75, lambda: os._exit(2))
    watchdog.daemon = True
    watchdog.start()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            kind = 'index' if self.path == '/index' else 'list' if self.path == '/list' else 'graphs'
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'")
            self.end_headers()
            self.wfile.write(fixture_html(kind))

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_port}'
    with tempfile.TemporaryDirectory(prefix='daidata-smoke-') as tmp:
        window = webview.create_window('台データオンライン解析・ローカル試験（自動終了）', base + '/index', width=430, height=900)
        ready = threading.Event()
        window.events.loaded += ready.set

        def wait(check, label, seconds=20):
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                if check():
                    return
                time.sleep(0.05)
            raise AssertionError(label)

        def read(kind, source_url):
            wait(lambda: window.evaluate_js("document.querySelector('#test-page')?.textContent") == kind, f'{kind}準備待ち')
            script = (ROOT / 'assets/daidata_capture.js').read_text(encoding='utf-8')
            src_json = json.dumps(source_url)
            script = script.replace('const sourceUrl = location.href;', f'const sourceUrl = {src_json};')
            script = script.replace('samePage(sourceUrl, location.href)', f'samePage(sourceUrl, {src_json})')
            window.evaluate_js(script)
            if kind == 'graphs':
                window.evaluate_js(
                    "window.__done=false;window.__failure=null;"
                    "databaseDaidata.prepare(()=>false).then(()=>{window.__done=true;}).catch(e=>{window.__failure=e.message;window.__done=true;});void 0"
                )
                wait(lambda: window.evaluate_js('window.__done'), '遅延SVGグラフ準備待ち', seconds=30)
                failure = window.evaluate_js('window.__failure')
                assert not failure, failure
            return window.evaluate_js('databaseDaidata.read()')

        def exercise():
            try:
                assert ready.wait(15)
                idx = read('index', INDEX_SOURCE)
                assert len(idx['machines']) == 2 and idx['machines'][0]['count'] == 31
                window.evaluate_js(CARD_JS + ";window.testCard=databaseCaptureCard({id:'database-test-card'});testCard.card.append(testCard.grip);testCard.mount();")
                assert window.evaluate_js("document.querySelectorAll('#database-test-card button').length") == 2

                window.load_url(base + '/list')
                lst = read('list', LIST_SOURCE)
                rows = di.unit_records(lst, '2026-12-21', absent=[])
                assert len(rows) == 31 and rows[0]['rack'] == 1001

                window.load_url(base + '/graphs')
                gr = read('graphs', GRAPH_SOURCE)
                graphs = di.graph_records(gr, '2026-12-21', MODEL, set(range(1001, 1032)))
                assert len(graphs) == 31 and all(v['graph'] is not None for v in graphs.values())
                backup = di.make_backup(gr, rows, graphs, '2026-12-21', MODEL, now=NOW)
                for rec in backup['records']:
                    di.validate_record(rec)
                    assert rec['net_estimate']['value'] == round((50 - rec['rack'] % 7 * 10) * 1000 / 90), rec
                result.update(ok=True, machines=2, list_rows=31, parsed_graphs=31, common_card=True)
            except Exception:
                result.update(ok=False, error=traceback.format_exc())
            finally:
                window.destroy()

        webview.start(exercise, gui='edgechromium', private_mode=True, storage_path=str(Path(tmp) / 'webview'))
    server.shutdown()
    watchdog.cancel()
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get('ok') else 1


if __name__ == '__main__':
    raise SystemExit(main())
