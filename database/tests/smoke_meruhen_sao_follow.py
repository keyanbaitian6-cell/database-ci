"""手で流す実WebView2の試験：スロットの完了後に続けてSAOを取り、窓が自分で閉じるまで（2026-12-25）。

使い方（PCだけ。窓が1つ、1分ほど開く）：.venv/Scripts/python.exe tests/smoke_meruhen_sao_follow.py [--broken | --bulk | --no-graph | --tables]
サイトの代わりに、このPCの中の模擬ページだけを使う。DB・設定・同期フォルダは使い捨てで、対象サイトには接続しない。
本番の run_session・取り込みカード・保存の別プロセスをそのまま使い、替えるのはサイトの場所だけ。

確かめること：1機種のスロット（表・グラフ）→ 残り0 → SAOの一番古い日の台一覧 → 台情報の無い日を飛ばす →
1回転もしていない台は開かない → 確定した最後の日まで保存 → 知らせを残して窓が閉じる。スロットの機種一覧は取り直さない。
--broken では、台のページの数字が欠けたままのとき、エラーの画面で止まらずに飛ばし、3台続いたら理由を残して閉じる。
--one-bad では、1台だけ履歴の数が合わないとき、残りの台と日を全部取り、最後にその台を知らせる（--no-graph と一緒に使う）。
--no-graph では、どの台のページにもグラフが無い夜（2026-12-26 のベガス名掛丁。模擬ページは幸町）：スロットは表だけに切り替わり、続けて
SAOを当り履歴（「続きを見る」を押して全部）で保存し、推定グラフが書き出される。
--tables では、グラフが消えたあとの夜に、利用者が単独の窓で取り込み日を選ばず「表だけ」で取ったとき（2026-12-27 の名掛丁）。
--bulk では、一括取り込みの窓（BulkStart）として動かし、スロットの完了の知らせがSAOのあとも残ることも見る。
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, quote_plus, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
STORE = 'saiwaichou'
SLOTS = '/saiwaichou/rack_info_kt/?kind_code=21'
# 機種名は、実際のサイトのURLと同じく2重に符号化されている。
SAO_LIST = ('/saiwaichou/standlist_pachi?kind_code=4&machine_name=' + quote(quote_plus('eSAO ファントム・バレットMJ6')) + '&target_date=')
SVG = '''<svg class="today" viewBox="0 0 683 401" width="300" height="176">
<g class="path-slump"><path d="M0.5 200.5 L80 254.5 L200 50.5 L500 110.5 L682.5 146.5"/></g>
<g class="back-line-middle"><line y1="200.5"/></g><text class="info_soukaiten">2700</text><text class="info_big">9</text>
<text class="info_reg">2</text><text class="info_max_mochidama">11330</text></svg>'''


def localize(base):
    import browser_import as bi
    import collector
    import meruhen_sao
    collector.HOST = '127.0.0.1'
    bi.is_allowed_url = lambda url: isinstance(url, str) and url.startswith(base + '/')
    bi.machine_list_url = lambda store, day, after=None: base + SLOTS + '#database_next_machine=1&database_day=' + day
    meruhen_sao.LIST_URL = base + SAO_LIST
    return bi


def table(headers, rows):
    return ('<table><tr>' + ''.join(f'<th>{h}</th>' for h in headers) + '</tr>'
            + ''.join(f'<tr><td><a href="{url}">{cells[0]}</a></td>' + ''.join(f'<td>{c}</td>' for c in cells[1:]) + '</tr>'
                      for cells, url in rows) + '</table>')


def win_table(day, shown_first=None):
    """当り履歴の一覧表示：9回・初当り2回。初めは5回分だけで、「続きを見る」で全部出る。
    shown_first：初めに出ている日。取り込む日と違えば、日付のボタンを押すまで正しい日が出ない。"""
    rows = [f'<tr class="winlist"><td>{i}</td><td>1{i}:05</td><td>{1200 if i in (1, 4) else 0 if i < 9 else 200}</td><td>1430</td>'
            f'<td><span>{"大当" if i in (1, 4) else "確変"}</span></td></tr>' for i in range(1, 10)]
    first = shown_first or day
    slash = day.replace('-', '/')
    return (f'<div style="display:none"><div class="bonus_history_area table"><p class="date">{first.replace("-", "/")}  (1日前)</p>'
            f'<a href="" class="btn change_date" data-date="{day}" onclick="this.parentNode.querySelector(\'.date\').textContent=\'{slash}  (1日前)\'">日付</a>'
            f'<div class="sum">累計出玉数：{9 * 1430}<br><span>目安</span></div><table><tbody id="wins">{"".join(rows[:5])}</tbody></table>'
            '<a class="next_page">続きを見る</a></div></div><script>document.querySelector(".next_page").onclick = e => {'
            f'e.target.style.display = "none"; document.getElementById("wins").insertAdjacentHTML("beforeend", {json.dumps("".join(rows[5:]))}); }};</script>')


def child(folder, broken, bulk, no_graph=False, one_bad=False, tables=False):
    import pachinko
    import sao
    from collector import HEADERS
    from core import Store
    from test_meruhen_sao import page_text

    data = Path(folder) / 'data'
    data.mkdir()
    db_path = data / 'dummy.sqlite3'
    Store(db_path).close()
    days = sao.past_days(STORE)
    slot_day, empty_day = days[-1], days[1]
    no_graph = no_graph or tables
    if tables:
        import meruhen_sao
        meruhen_sao.note_graph_gone(data, STORE, slot_day)
    requests = []

    def content(url):
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        day, rack = query.get('target_date'), query.get('rack_no')
        if url.path.startswith('/saiwaichou/standlist_slot'):
            return table(HEADERS, [(('710', '9', '2', '2700', '1/245', '0', '11330'), f'/saiwaichou/standgraph?rack_no=710&target_date={day}')])
        if url.path.startswith('/saiwaichou/standlist_pachi'):
            if day == empty_day:
                return '<p>該当する台情報が見つかりませんでした</p>'
            return table(pachinko.PACHI_HEADERS, [((str(r), '9', '1/300.0', games), f'/saiwaichou/standgraph?rack_no={r}&target_date={day}')
                                                  for r, games in ((51, '2700'), (52, '0'), (53, '2700'))])
        if rack == '710':
            return '<p>710番台</p><p>総回転数 2700</p><p>最大持玉 11330</p>' if no_graph else SVG
        if rack:
            if no_graph:
                bad = one_bad and rack == '51' and day == days[0]
                return '<pre>' + page_text(int(rack), day, hold=8580, **({'total': 2701} if bad else {})) + '</pre>' + win_table(day, shown_first=days[-2])
            text = page_text(int(rack), day)
            return SVG + '<pre>' + (text.replace('初当り\n888888\n2\n', '初当り\n888888\n') if broken else text) + '</pre>' + win_table(day)
        shown = f'&target_date={slot_day}' if tables else ''   # 取り込み日が「指定なし」なら、ページのリンクから日を読む
        return f'<table><tr><td><a href="/saiwaichou/standlist_slot/?kind_code=21&machine_name=Dummy{shown}">Dummy</a></td><td>1台</td></tr></table>'

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            body = ('<!doctype html><meta charset="utf-8"><title>database LOCAL TEST</title><body><h3>LOCAL DUMMY</h3>'
                    + content(urlparse(self.path)) + '</body>').encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Security-Policy', "default-src 'self' 'unsafe-inline' 'unsafe-eval'; connect-src 'none'; img-src 'none'; frame-src 'none'")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = os.environ['DATABASE_TEST_BASE'] = f'http://127.0.0.1:{server.server_port}'
    bi = localize(base)
    if no_graph:
        assert 'const GRAPH_NUMBERS_WAIT_MS = 20000' in bi.OVERLAY_JS
        bi.OVERLAY_JS = bi.OVERLAY_JS.replace('const GRAPH_NUMBERS_WAIT_MS = 20000', 'const GRAPH_NUMBERS_WAIT_MS = 1500')
    for store, url in list(bi.BROWSER_URLS.items()):
        bi.OVERLAY_JS = bi.OVERLAY_JS.replace(url, base + SLOTS)
        bi.BROWSER_URLS[store] = base + SLOTS
    original = bi._Bridge

    def bridge(*args, **kwargs):
        value = original(*args, **kwargs)
        value._script_path = str(Path(__file__).resolve())
        if not bulk:
            if tables:
                value.set_tables_only(True)
            value.set_auto_capture(True, .5, '' if tables else slot_day, 'top')
        return value

    bi._Bridge = bridge
    options = {}
    if bulk:
        bi.BulkRegistry.admits = lambda *args: True   # 親画面が無いので、台帳の登録だけ省く
        options['bulk'] = {'day': slot_day, 'direction': 'top'}
    bi.run_session(db_path, Path(folder) / 'reports', 'smoke', store=STORE, **options)
    server.shutdown()
    db = sao.SaoStore(data / sao.DB_NAME)
    try:
        saved = sorted((r['day'], r['rack'], bool(r.get('graph') or no_graph and len(r.get('wins') or ()) == 9)) for r in db.rows())
        wins = sum(len(r.get('wins') or ()) == 9 for r in db.rows())
        graphs = sum(bool(r.get('graph')) for r in db.rows())
    finally:
        db.close()
    notice = bi.take_finished_message(data, 'smoke')
    paths = [p for p in requests if p.startswith('/saiwaichou/')]
    print(json.dumps({'days': days, 'saved': saved, 'notice': notice, 'requests': paths}, ensure_ascii=False, indent=1), flush=True)
    assert notice and '続けて幸町のSAO' in notice, notice
    if bulk:
        report = bi.read_bulk_status(data, 'smoke')
        assert (report['state'], report['sao']) == ('done', True) and report['closed_at'], report
        assert no_graph or report['checked_cutoff'], report   # 照合の印は、表だけの取り込みでは付かない
        assert 'SAO' not in report['message'], report
    follow = paths[next(i for i, p in enumerate(paths) if 'standlist_pachi' in p):]
    assert not [p for p in follow if 'rack_info_kt' in p or 'standlist_slot' in p], 'スロットのページへ戻った'
    assert not [p for p in paths if 'rack_no=52' in p], '1回転もしていない台は開かない'
    if broken:
        # 読めない台は飛ばすが、続けて3台読めなければ終える（台一覧3ページ〔1つは台の無い日〕と台3ページ）。
        assert '取り切れませんでした' in notice and '続けて3台' in notice and len(follow) == 6, (notice, follow)
        return
    taken = [d for d in days if d != empty_day]
    if one_bad:
        assert f'51番台（{sao.short(days[0])}）を読めませんでした' in notice, notice
        assert [(d, r) for d, r, ok in saved if not ok and r != 52] == [(days[0], 51)], saved
        assert len(follow) == len(set(follow)) == len(days) + 2 * len(taken), follow
        return
    assert wins == 2 * len(taken), '当り履歴も全部の台で保存する'
    if no_graph:
        exported = json.loads((data / sao.EXPORT_NAME).read_text(encoding='utf-8'))['records']
        assert graphs == 0 and sum('estimate' in r for r in exported) == 2 * len(taken), exported
    assert saved == [(d, r, r != 52) for d in taken for r in (51, 52, 53)], saved
    assert 'スロット' not in notice.partition('続けて')[2], notice
    assert len(follow) == len(set(follow)) == len(days) + 2 * len(taken), follow


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1].startswith('--confirm-'):
        bi = localize(os.environ['DATABASE_TEST_BASE'])
        getattr(bi, '_confirm_' + sys.argv[1].split('-')[-1])(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
    elif len(sys.argv) > 2 and sys.argv[1] == '--child':
        child(sys.argv[2], '--broken' in sys.argv, '--bulk' in sys.argv, '--no-graph' in sys.argv, '--one-bad' in sys.argv, '--tables' in sys.argv)
    else:
        with tempfile.TemporaryDirectory(prefix='tmp-sao-smoke-', dir=ROOT) as folder:
            subprocess.run([sys.executable, __file__, '--child', folder] + sys.argv[1:], cwd=ROOT, timeout=170, check=True)
        print('OK')
