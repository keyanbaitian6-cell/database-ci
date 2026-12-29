"""Direct browser capture: read the live page's table/graph instead of OCR.

The user opens an embedded, normal browser window restricted to the two
target shops and browses it themselves (store, machine, date are all their
own clicks). One injected button hands the matching, *currently displayed*
HTML table or SVG graph straight to Python for validation, confirmation, and scoring --
no screenshot, no OCR, nothing sent anywhere external.

This module is split in two halves:
  * Pure functions (importable and unit-tested without a browser or display):
    URL/day/name validation, table-row building, graph-point building.
  * ``run_session`` and friends, which need `pywebview` and a live display and
    are only exercised by hand.
"""
from __future__ import annotations

from capture_card import CARD_JS, ready_script, wait_until_ready

import json
import os
import re
import sqlite3
import threading
import unicodedata
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from time import monotonic, time as wall_clock
from urllib.parse import parse_qs, quote, urlparse

from auto_capture import AUTO_CAPTURE_JS, AutoCapture
import capture_wait
import error_log
from file_io import atomic_writer, take_notice, write_notice
from meruhen_bulk_registry import BulkRegistry, EmptyMachineTables
from pscube_connection import BrowserConnection, install_webview2_handlers, present_connection_failure, reopen_page, retry_target
from site777_browser import DiagnosticLog

from collector import (HEADERS, HEADERS_NO_MAX_HOLD, HEADERS_START, HEADERS_START_NO_MAX_HOLD, HOST, dynamic_kind_store, forget_kind_code, learn_kind_code,
                       parse_table, store_from_url_parts, store_host, store_kind_code, store_url_path)
import meruhen_resume
import meruhen_sao
import table_reread
import pachinko
import sao
from core import (EXCLUDED_MACHINE_NOTES, SHORT_STORE_NAMES, STORE_NAMES, STORE_SITES, Store,
                  is_excluded_machine, normalize_machine_name, backup_from_snapshot, day_fully_graphed, duplicate_warning,
                  graph_done, has_graph, machine_last_capture, machine_progress, no_hit_graph_wanted, no_hits, stale_capture_cutoff, progress_text,
                  remember_for_undo, undo_last_save)

BROWSER_URLS = {
    shop: f'https://{cfg["host"]}/{cfg["path"]}/rack_info'
    for shop, cfg in STORE_SITES.items()
}
DEFAULT_START = BROWSER_URLS['nagamachiminami']


class TableExtractionError(ValueError):
    pass


class GraphExtractionError(ValueError):
    pass


def is_allowed_url(url):
    """Only the target shops' pages -- matches the store site allow-list."""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    if parsed.scheme != 'https':
        return False
    return store_from_url_parts(parsed.hostname, parsed.path) is not None


def same_page_url(a, b):
    """同じページのURLか。pywebview（WebView2）の get_current_url は日本語を元の文字に戻した形
    （例 machine_name=L ｽﾏｽﾛ化物語 KH）、ページの location.href は%に置き換えた形
    （machine_name=L%20%EF%BD%BD…）で返す（2026-10-01 実測）。そのまま比べると、日本語の機種名の
    全台一覧で「ON・ページ切り替え待ち」から抜けられなかった（利用者の報告）。両方の%を戻して比べる。

    ただし、URLの区切りを表す符号（%26＝&、%3D＝=、%23＝#、%3F＝?、%25＝%）は戻さない（2026-12-17 Codex の点検 17。
    すべて戻すと、値の中の「A%26rack_no%3D2」と本物の区切りの「A&rack_no=2」を同じページとみなしていた）。
    Android の meruhenSamePageUrl（capture_flow.dart）と同じ規則。"""
    if not isinstance(a, str) or not isinstance(b, str):
        return a == b
    return _page_url_key(a) == _page_url_key(b)


_RESERVED_ESCAPE = re.compile(r'(%(?:26|3[Dd]|23|3[Ff]|25))')


def _page_url_key(url):
    """same_page_url で比べる形。区切りの符号は大文字にそろえて残し、ほかの%は戻す。"""
    from urllib.parse import unquote
    parts = _RESERVED_ESCAPE.split(url)
    return ''.join(part.upper() if i % 2 else unquote(part, errors='surrogateescape')
                   for i, part in enumerate(parts))


def page_mismatch(current_url, payload):
    """Why the extracted data disagrees with the page actually shown, or None.

    The injected script's store/date/rack come from the page itself, so they
    are checked against the window's real URL here. When the URL (or its
    date/rack) is unknown there is nothing to check, and capture is allowed.
    """
    from urllib.parse import parse_qs, urlparse
    if not current_url or not isinstance(payload, dict):
        return None
    parsed = urlparse(current_url)
    url_store = store_from_url_parts(parsed.hostname, parsed.path)
    if url_store is None:
        return '対象店舗のページではありません。'
    if payload.get('store') and payload['store'] != url_store:
        return 'ページの店舗と読み取った店舗が違います。保存しませんでした。'
    query, fragment = parse_qs(parsed.query), parse_qs(parsed.fragment)
    url_day = (query.get('target_date') or fragment.get('database_day') or [None])[0]
    url_day = url_day.replace('/', '-') if url_day else None
    try:
        day = resolve_day(payload)
    except ValueError as exc:
        return str(exc)
    try:
        valid = bool(url_day) and date.fromisoformat(url_day).isoformat() == url_day
    except ValueError:
        valid = False
    if valid and day and day != url_day:
        return f'ページの日付（{url_day}）と読み取った日付（{day}）が違います。保存しませんでした。'
    url_rack = (query.get('rack_no') or [None])[0]
    rack = payload.get('rack')
    if url_rack and url_rack.isdigit() and rack is not None and str(rack) != url_rack:
        return f'ページの台番号（{url_rack}）と読み取った台番号（{rack}）が違います。保存しませんでした。'
    return None


def resolve_day(payload):
    """Resolve the data day, rejecting disagreement between independent evidence."""
    target = payload.get('target_date')
    day = payload.get('day')
    displayed_day = payload.get('displayed_day')
    known = [value for value in (target, day, displayed_day) if value]
    for value in known:
        date.fromisoformat(value)
    if len(set(known)) > 1:
        raise ValueError(f'URL/ページ表示の日付が一致しません（{", ".join(known)}）。'
                         '表示中の日付を確認してください。')
    if known:
        return target or day or displayed_day
    else:
        raise ValueError('評価日を特定できません。日付を選んでから取り込んでください。')


def build_table_rows(payload):
    """Validate a browser-extracted list-page table; never silently drop rows.

    ``payload`` is what the injected extraction script returns: the raw table
    matrix (header row + data rows, matching the site's own column order),
    the per-row detail links, and page identity (store/machine/target_date).
    """
    location = payload.get('store')
    if location not in STORE_NAMES:
        raise TableExtractionError('対象外の店舗のページです。対象店舗の一覧を開いてください。')
    if str(payload.get('kind_code')) != store_kind_code(location):
        raise TableExtractionError('対象は1000円46枚スロットのみです。対象の機種別一覧を開いてください。')
    machine = normalize_machine_name(payload.get('machine'))
    if not machine:
        raise TableExtractionError('機種名を取得できません。機種別の一覧ページを表示してください。')
    matrix = payload.get('matrix')
    links = payload.get('links')
    if not matrix or not links:
        raise TableExtractionError('一覧の表を検出できません。台番号を含む一覧を表示してから取り込んでください。')
    day = resolve_day(payload)
    updated = payload.get('updated_display') or ''
    source = payload.get('source_url') or ''
    # parse_table already refuses any duplicate rack number outright (whether
    # or not the duplicate rows agree), so a table is never silently merged.
    rows = parse_table(matrix, links, day, machine, source, updated, location)
    return rows, day, machine


def _curve_points(raw_points):
    points = []
    for item in raw_points or []:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise GraphExtractionError('グラフの座標形式が不正です。')
        points.append((float(item[0]), float(item[1])))
    if len(points) < 2:
        raise GraphExtractionError('グラフの線を検出できません。')
    if any(b[0] < a[0] for a, b in zip(points, points[1:])):
        raise GraphExtractionError('グラフの横軸が単調ではありません。')
    return points


def auto_four_points(points, baseline_y, width):
    peak = min(points, key=lambda p: p[1])
    trough = max(points, key=lambda p: p[1])
    end = points[-1]
    baseline_x = width * 0.85 if width else end[0]
    return dict(baseline_x=baseline_x, baseline_y=baseline_y,
                peak_x=peak[0], peak_y=peak[1],
                trough_x=trough[0], trough_y=trough[1],
                end_x=end[0], end_y=end[1])


AUTO_GRAPH_MIN_POINTS = 10
# The curve starts on the zero line and its last x reaches (almost) the right
# edge in every real capture on file (observed_graphs.json: first y within 0.5
# of the baseline, last x == full width). These tolerances leave room for that
# while still catching a half-loaded or mis-selected graph.
AUTO_GRAPH_START_TOLERANCE = 2.0
AUTO_GRAPH_MIN_END_X_RATIO = 0.8
AUTO_GRAPH_END_ZERO_TOLERANCE = 1.0


def graph_auto_save_blockers(context):
    """Reasons a graph may NOT be saved without the user looking at it.

    Empty list = every sanity check passed. The rule is deliberately
    conservative: skipping the confirmation screen is only worth it when the
    exact vector data extracted from the page is self-consistent, and any
    doubt sends the graph back to the normal confirmation dialog.
    """
    reasons = []
    points = context['points']
    baseline = context['baseline_y']
    if context.get('already_graphed'):
        reasons.append('この台は既にグラフが保存されています（上書きは確認が必要）')
    if context.get('updated_fields'):
        reasons.append('一覧の数値と詳細画面の数値が異なります')
    if context['games'] <= 0:
        reasons.append('総回転数が0です')
    if len(points) < AUTO_GRAPH_MIN_POINTS:
        reasons.append(f'グラフの点が少なすぎます（{len(points)}点）')
    if abs(points[0][1] - baseline) > AUTO_GRAPH_START_TOLERANCE:
        reasons.append('グラフの開始位置がゼロ線と一致しません')
    width = context.get('width')
    if width and points[-1][0] < width * AUTO_GRAPH_MIN_END_X_RATIO:
        reasons.append('グラフが右端まで描かれていません（読み込み途中の可能性）')
    if abs(points[-1][1] - baseline) <= AUTO_GRAPH_END_ZERO_TOLERANCE:
        reasons.append('終点がゼロ線とほぼ同じ位置です（上昇・下降を目で確認）')
    return reasons


def graph_measurement_result(context, curve):
    """The same graph_measurement dict the confirmation dialog would produce."""
    from screenshot_import import encode_preview_image
    auto = context['auto']
    preview_b64, preview_w, preview_h = encode_preview_image(curve)
    return dict(baseline_x=auto['baseline_x'], baseline_y=auto['baseline_y'],
                peak_x=auto['peak_x'], peak_y=auto['peak_y'],
                trough_x=auto['trough_x'], trough_y=auto['trough_y'],
                end_x=auto['end_x'], end_y=auto['end_y'],
                preview_image=preview_b64, preview_width=preview_w, preview_height=preview_h,
                curve=_curve_json(context['points']),
                method='browser-four-point-auto')


def _curve_json(points):
    """The exact SVG curve, kept so new indicators can be computed later
    without re-capturing every rack (today only four points are used)."""
    return [[round(x, 1), round(y, 1)] for x, y in points]


def now_stamp():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def render_curve_image(points, baseline_y, width, height):
    """Draw the exact vector curve -- no photo, nothing to OCR."""
    # PIL はグラフを描くときだけ読む（2026-11-30。取り込み窓・表の保存の子プロセスの起動を軽くする）。
    from PIL import Image, ImageDraw
    width = max(1, int(round(width)))
    height = max(1, int(round(height)))
    image = Image.new('RGB', (width, height), (12, 12, 16))
    draw = ImageDraw.Draw(image)
    draw.line([(0, baseline_y), (width, baseline_y)], fill=(230, 60, 60), width=1)
    if len(points) >= 2:
        draw.line(points, fill=(230, 230, 230), width=2)
    return image


def build_graph_context(payload, store):
    """Validate a browser-extracted individual graph and inherit the list row.

    A matching store/day/rack row from an already-imported list is required
    (mirrors the existing screenshot flow's rule) so that a machine name is
    always available even on graph pages that never display one, and so a
    1000-yen/92-mai rack can never slip in through the graph screen alone.
    """
    location = payload.get('store')
    if location not in STORE_NAMES:
        raise GraphExtractionError('対象外の店舗のページです。対象店舗のグラフを開いてください。')
    expected_kind = store_kind_code(location)
    # 種別は店ごとのサイトの値（ベガス名掛丁は英字の 'U'）。数値で届いても文字で比べる。
    if payload.get('kind_code') not in (None, '') and str(payload.get('kind_code')) != expected_kind:
        raise GraphExtractionError('対象は1000円46枚スロットのみです。')
    rack = payload.get('rack')
    if rack is None:
        raise GraphExtractionError('台番号を検出できません。個別台のグラフ画面を表示してください。')
    rack = int(rack)
    day = resolve_day(payload)

    existing_rows = store.rows(day, None, location)
    match = next((r for r in existing_rows if int(r['rack']) == rack), None)
    if match is None:
        raise GraphExtractionError(
            f'{rack}番台：先にこの日付・店舗の一覧を取り込んでください（一覧に見つかりません）。')

    points = _curve_points(payload.get('points'))
    baseline_y = payload.get('baseline_y')
    if baseline_y is None:
        raise GraphExtractionError('ゼロ線を検出できません。')
    baseline_y = float(baseline_y)

    machine = normalize_machine_name(payload.get('machine')) or match['machine']

    updated_fields = {}

    def resolve_number(field):
        value = payload.get(field)
        if value is not None:
            value = int(value)
            if match.get(field) is not None and int(match[field]) != value:
                # 一覧の取り込み後にも、詳細画面側の総回転数や最大持玉は
                # 増加・補完される。店舗・日付・台番号で一覧行を特定済みなら、
                # 詳細画面で現在表示されている値を採用する。
                updated_fields[field] = (int(match[field]), value)
            return value
        if match.get(field) is not None:
            return int(match[field])
        if all(payload.get(name) is None for name in ('games', 'bb', 'rb', 'max_hold')):
            # 台ページは曲線を先に描き、グラフ内の数字を少し遅れて入れることがある
            # （2026-10-16、幸町で多発。一覧に最大持玉が無いので補えない）。
            raise GraphExtractionError(
                f'{rack}番台：グラフ内の数値（総回転数・最大持玉など）がまだ表示されていません。'
                '数値が表示されてから取り込み直してください。')
        raise GraphExtractionError(f'{rack}番台の数値を確認できません。')

    games = resolve_number('games')
    bb = resolve_number('bb')
    rb = resolve_number('rb')
    max_hold = resolve_number('max_hold')

    width = payload.get('width') or (points[-1][0] + 10)
    height = payload.get('height') or (max(y for _, y in points) + 20)
    auto = auto_four_points(points, baseline_y, width)

    already_graphed = bool(match.get('graph') or match.get('graph_measurement'))
    return dict(store=location, day=day, machine=machine, rack=rack,
                games=games, bb=bb, rb=rb, max_hold=max_hold,
                already_graphed=already_graphed,
                points=points, width=width, height=height, baseline_y=baseline_y,
                auto=auto, source_url=payload.get('source_url'),
                updated_fields=updated_fields)


# ---------------------------------------------------------------------------
# Live browser session (needs pywebview + a display; not covered by unittest)
# ---------------------------------------------------------------------------

DETECT_STORE_JS = (
    "  const __dbStoreSites = " + json.dumps(STORE_SITES) + ";\n"
    "  const __dbDetectStore = (host, path) => {\n"
    "    const first = String(path || '').replace(/^\\/+/, '').split('/')[0] || '';\n"
    "    if (!first) return null;\n"
    "    for (const [shop, cfg] of Object.entries(__dbStoreSites)) {\n"
    "      if (host === cfg.host && first === cfg.path) return shop;\n"
    "    }\n"
    "    const knownHosts = new Set(Object.values(__dbStoreSites).map(cfg => cfg.host));\n"
    "    if (!knownHosts.has(host)) {\n"
    "      for (const [shop, cfg] of Object.entries(__dbStoreSites)) {\n"
    "        if (first === cfg.path || first === shop) return shop;\n"
    "      }\n"
    "    }\n"
    "    return null;\n"
    "  };\n"
)

READ_DAY_JS = DETECT_STORE_JS + r'''
  const parseDisplayedDay = value => {
    const match = String(value || '').match(/(20\d{2})\s*[\/.年-]\s*(\d{1,2})\s*[\/.月-]\s*(\d{1,2})/);
    return match ? `${match[1]}-${match[2].padStart(2, '0')}-${match[3].padStart(2, '0')}` : null;
  };
  const readDisplayedDay = () => {
    for (const input of document.querySelectorAll('input[type="date"]')) {
      const day = parseDisplayedDay(input.value);
      if (day) return day;
    }
    for (const option of document.querySelectorAll('select option:checked')) {
      for (const value of [option.value, option.textContent]) {
        const day = parseDisplayedDay(value);
        if (day) return day;
      }
    }
    return null;
  };
  const readTargetDay = () => {
    const fromUrl = new URL(location.href).searchParams.get('target_date');
    if (fromUrl) return fromUrl;
    for (const anchor of document.querySelectorAll('a[href*="target_date="]')) {
      try {
        const day = new URL(anchor.href, location.href).searchParams.get('target_date');
        if (day) return day;
      } catch (_) {}
    }
    return readDisplayedDay();
  };
'''

TABLE_EXTRACT_BODY = READ_DAY_JS + r'''
  // Two accepted shapes: the full header, and -- confirmed live at
  // saiwaichou, whose list page never shows a 最大持玉 column at all --
  // the same header with that last column dropped. Either way the
  // returned matrix's own header row is padded/kept as-is; parse_table()
  // on the Python side already knows both shapes and fills a missing
  // max_hold in later from the individual rack's graph page instead.
  // 3つ目は4円パチンコの台一覧（PC版だけ、2026-10-12。pachinko.py）。保存先はスロットと別。
  // 4つ目・5つ目はベガス名掛丁の表（スタート列あり、2026-12-10）。Python の parse_table がメルヘン形式にそろえる。
  const headerVariants = [''' + json.dumps(HEADERS) + ''', ''' + json.dumps(HEADERS_NO_MAX_HOLD) + ''', ''' + json.dumps(pachinko.PACHI_HEADERS) + ''', ''' + json.dumps(HEADERS_START) + ''', ''' + json.dumps(HEADERS_START_NO_MAX_HOLD) + r'''];
  const headers = headerVariants[0];
  // Header cells can also carry a sort-arrow glyph (e.g. "台番号▲") baked
  // into their own textContent, and some pages add a whole extra header
  // row of nothing but those glyphs -- both seen live at saiwaichou but
  // not in the synthetic fixtures used by the unit tests. Comparing on a
  // version with arrows/whitespace stripped, and locating the header by
  // content instead of assuming it is always row 0, tolerates either shape.
  const clean = s => (s || '').replace(/[▲▼△▽⇧⇩]/g, '').replace(/\s+/g, '');
  const wantHeaders = headers.map(clean);
  const cleanedVariants = headerVariants.map(h => h.map(clean));
  const tables = Array.from(document.querySelectorAll('table'));
  for (const table of tables) {
    const trs = Array.from(table.querySelectorAll('tr'));
    if (trs.length < 2) continue;
    const rawRows = trs.map(tr => Array.from(tr.querySelectorAll('th,td')).map(c => c.textContent.trim()));
    let headerIndex = -1;
    let matchedHeaders = null;
    for (let v = 0; v < headerVariants.length; v++) {
      const want = cleanedVariants[v];
      const idx = rawRows.findIndex(row => row.length === want.length && row.every((c, i) => clean(c) === want[i]));
      if (idx !== -1) { headerIndex = idx; matchedHeaders = headerVariants[v]; break; }
    }
    // ベガス名掛丁のパチンコの台一覧は10列（スタート・前日最終スタート・初当り・最大持玉などが混ざる。2026-12-23）。
    // パチンコの4つの見出しが1つずつあれば、名前でその列だけを選ぶ。列の数が見出しと違う行があれば使わない。
    let columns = null;
    if (headerIndex === -1) {
      const pachi = cleanedVariants[2];
      headerIndex = rawRows.findIndex(row => pachi.every(want => row.filter(c => clean(c) === want).length === 1));
      if (headerIndex !== -1) {
        const names = rawRows[headerIndex].map(clean);
        columns = pachi.map(want => names.indexOf(want));
        matchedHeaders = headerVariants[2];
      }
    }
    if (headerIndex === -1) continue;
    let dataRows = rawRows.slice(headerIndex + 1).filter(row => row.some(c => clean(c) !== ''));
    if (columns) {
      if (dataRows.some(row => row.length !== rawRows[headerIndex].length)) continue;
      dataRows = dataRows.map(row => columns.map(i => row[i]));
    }
    const matrix = [matchedHeaders, ...dataRows];
    const anchors = Array.from(table.querySelectorAll('td a'));
    const links = anchors.map(a => a.href);
    if (links.length !== dataRows.length) continue;
    const body = document.body ? document.body.innerText : '';
    const updated = body.split('\n').map(s => s.trim()).find(s => s.startsWith('更新日時')) || '';
    const pageUrl = new URL(location.href);
    const targetDate = readTargetDay();
    let machine = pageUrl.searchParams.get('machine_name') || '';
    for (let i = 0; machine.includes('%') && i < 3; i++) {
      try { machine = decodeURIComponent(machine); } catch (e) { break; }
    }
    machine = machine.replace(/\+/g, ' ').replace(/\s+/g, ' ').trim();
    const store = __dbDetectStore(location.hostname, location.pathname);
    return JSON.stringify({
      matrix, links, store, machine, target_date: targetDate,
      displayed_day: readDisplayedDay(),
      kind_code: pageUrl.searchParams.get('kind_code'),
      source_url: location.href, updated_display: updated,
    });
  }
  // Nothing matched. Describe what actually is on the page (row/column
  // counts, whether the header text was found at all, how the first
  // column's cells are marked up) instead of a bare "not found" -- without
  // this, diagnosing a real site's markup means guessing blind, since the
  // live DOM here is never covered by the offline unit tests.
  const diagnostics = tables.map((table, i) => {
    const trs = Array.from(table.querySelectorAll('tr'));
    const rawRows = trs.map(tr => Array.from(tr.querySelectorAll('th,td')).map(c => c.textContent.trim()));
    let headerIndex = -1;
    for (const want of cleanedVariants) {
      const idx = rawRows.findIndex(row => row.length === want.length && row.every((c, i2) => clean(c) === want[i2]));
      if (idx !== -1) { headerIndex = idx; break; }
    }
    const sample = rawRows[headerIndex >= 0 ? headerIndex + 1 : 1] || rawRows[0] || [];
    return `表${i}: 行${trs.length} 列${sample.length} 見出し一致=${headerIndex >= 0 ? headerIndex : 'なし'}`
      + ` <a>=${table.querySelectorAll('td a').length} <button>=${table.querySelectorAll('td button').length}`
      + ` 先頭行=${JSON.stringify((rawRows[0] || []).slice(0, 8))}`;
  });
  const detail = diagnostics.length ? diagnostics.join(' / ') : 'ページに<table>が1つもありません。';
  return JSON.stringify({error: '一覧の表を検出できません。台番号を含む一覧ページを表示してください。\n[診断] ' + detail});
'''

GRAPH_EXTRACT_BODY = READ_DAY_JS + r'''
  // 種別（kind_code）は Python 側で見る：パチンコの台のページ（pachinko.py）も同じ作りのため。
  const kind = new URL(location.href).searchParams.get('kind_code');
  const svg = document.querySelector('svg.today');
  // SAO だけ：当り履歴の表（一覧表示。画面に出していなくてもページの中にある）を全部読む（sao_history.py、2026-12-26）。
  // 初めは9回分だけなので「続きを見る」を押す（サイトへの通信は起きない）。まだそろわなければ hits_pending。
  const readHits = () => {
    const shown = document.body ? document.body.innerText || '' : '';
    // 機種名の行（「eSAO…」「eソードアート…」）だけを見る。操作カードの「幸町のSAO」やスロットの「Lソードアート…」には反応しない。
    if (!/^\s*e\s*(SAO|ソードアート)/m.test(shown.normalize('NFKC')) || !shown.includes('初当り')) return {};
    const table = document.querySelector('.bonus_history_area.table');
    const count = shown.match(/大当り\s+8{3,}\s+(\d+)/), day = readTargetDay();
    if (count && day && Number(count[1]) === 0) return {hits: {day: day.replace(/-/g, '/'), rows: [], paid: null}};
    if (!table || !count) return {hits_pending: true};
    const textOf = el => (el ? el.textContent.trim() : '');
    const rows = Array.from(table.querySelectorAll('tr.winlist')).map(r => Array.from(r.cells).map(textOf));
    // 押しても移動はしない（リンクの行き先は空）。サイトへの通信も起きず、ページの中の表が替わるだけ。
    const press = link => { link.addEventListener('click', e => e.preventDefault(), {once: true}); link.click(); };
    const date = textOf(table.querySelector('p.date')), paid = textOf(table.querySelector('.sum')).match(/：\s*([\d,]+)/);
    if (!day) return {hits_pending: true};
    if (!date.startsWith(day.replace(/-/g, '/'))) {
      const other = Array.from(table.querySelectorAll('a.change_date')).find(a => a.dataset.date === day);
      if (other) press(other);   // 表が別の日を出している
      return {hits_pending: true, hits_pressed: !!other};
    }
    if (rows.length !== Number(count[1])) {
      const more = table.querySelector('a.next_page');
      const open = more && more.style.display !== 'none';
      if (open) press(more);
      return {hits_pending: true, hits_pressed: !!open};
    }
    return {hits: {day: date, rows, paid: paid ? paid[1] : null}};
  };
  // graph_missing：台の番号・数値は出ているのに、グラフの欄だけが無いページ（2026-12-26 ベガス名掛丁）。
  // 読み込み途中・エラーの画面は番号や数値が無いので、ここには入れない。
  if (!svg) {
    const rackNo = new URL(location.href).searchParams.get('rack_no');
    const shown = document.body ? document.body.innerText || '' : '';
    const graph_missing = !!rackNo && shown.includes(rackNo + '番台') && /総回転数|最大持玉|当り履歴/.test(shown);
    const store = __dbDetectStore(location.hostname, location.pathname);
    const found = graph_missing && HISTORY_STORES_JS.includes(store) ? readHits() : {};
    if (!found.hits) return JSON.stringify({error: 'グラフを検出できません。個別台のグラフ画面を表示してください。',
      graph_missing, displayed_day: readDisplayedDay(), ...found});
    const at = shown.indexOf('台データ情報');
    return JSON.stringify({graph_missing, ...found, kind_code: kind, store, machine: null, rack: Number(rackNo),
      page_text: shown.slice(at >= 0 ? at : 0, (at >= 0 ? at : 0) + 20000), points: [], baseline_y: null,
      target_date: readTargetDay(), displayed_day: readDisplayedDay(), source_url: location.href});
  }
  const path = svg.querySelector('.path-slump path');
  const zero = svg.querySelector('.back-line-middle line');
  if (!path || !zero) return JSON.stringify({error: 'ゼロ線またはグラフ線を検出できません。'});
  const zeroY = zero.getAttribute('y1');
  if (zeroY === null || !zeroY.trim() || !Number.isFinite(Number(zeroY)))
    return JSON.stringify({error: 'ゼロ線の座標を検出できません。'});
  const d = path.getAttribute('d') || '';
  const nums = (d.match(/-?\d+(?:\.\d+)?/g) || []).map(Number);
  const points = [];
  for (let i = 0; i + 1 < nums.length; i += 2) points.push([nums[i], nums[i + 1]]);
  const box = svg.viewBox && svg.viewBox.baseVal;
  const width = box && box.width ? box.width : svg.getBoundingClientRect().width;
  const height = box && box.height ? box.height : svg.getBoundingClientRect().height;
  const textOf = sel => { const el = svg.querySelector(sel); return el ? el.textContent.trim() : ''; };
  const numOf = sel => { const text = textOf(sel).replace(/,/g, '');
    return /^\d+$/.test(text) ? Number(text) : null; };
  const url = new URL(location.href);
  const rackParam = url.searchParams.get('rack_no');
  let machine = url.searchParams.get('machine_name') || '';
  for (let i = 0; machine.includes('%') && i < 3; i++) {
    try { machine = decodeURIComponent(machine); } catch (e) { break; }
  }
  machine = machine.replace(/\+/g, ' ').replace(/\s+/g, ' ').trim();
  const store = __dbDetectStore(location.hostname, location.pathname);
  const target_date = readTargetDay();
  let rack_scope = null;
  // GRAPH_EXTRACT_BODY runs by itself in the WebView. It cannot call the
  // overlay's pageIdentity(), so read the scope saved when the machine table
  // was imported directly from sessionStorage.
  try {
    if (typeof sessionStorage !== 'undefined' && store && target_date && rackParam) {
      const prefix = 'database-rack-scope:' + store + ':' + target_date + ':';
      const key = prefix + machine.normalize('NFKC').replace(/\+/g, ' ').replace(/\s+/g, '').trim();
      const exact = JSON.parse(sessionStorage.getItem(key) || 'null');
      if (Array.isArray(exact) && exact.every(Number.isInteger) && exact.includes(Number(rackParam))) {
        rack_scope = exact;
      } else {
        const matches = new Map();
        for (let i = 0; i < sessionStorage.length; i++) {
          const candidate = sessionStorage.key(i);
          if (!candidate || !candidate.startsWith(prefix)) continue;
          const value = JSON.parse(sessionStorage.getItem(candidate) || 'null');
          if (Array.isArray(value) && value.every(Number.isInteger) && value.includes(Number(rackParam)))
            matches.set(candidate, value);
        }
        if (matches.size === 1) rack_scope = matches.values().next().value;
      }
    }
  } catch (e) { rack_scope = null; }
  // グラフの中の数字（class が info_ で始まるもの）と、ページの文字（パチンコの台のページの初当り・当り履歴などを
  // あとで読むため。スロットでは使わない）。
  const info = {};
  (svg.querySelectorAll ? Array.from(svg.querySelectorAll('[class*="info_"]')) : []).forEach(el => {
    const name = Array.from(el.classList).find(c => c.startsWith('info_'));
    if (name && !(name in info)) info[name] = el.textContent.trim().slice(0, 40);
  });
  const bodyText = document.body ? document.body.innerText : '';
  const from = bodyText.indexOf('台データ情報');
  const page_text = bodyText.slice(from >= 0 ? from : 0, (from >= 0 ? from : 0) + 20000);
  return JSON.stringify({
    kind_code: kind, info, page_text, ...readHits(),
    points, baseline_y: Number(zero.getAttribute('y1')), width, height,
    games: numOf('.info_soukaiten'), bb: numOf('.info_big'), rb: numOf('.info_reg'),
    max_hold: numOf('.info_max_mochidama'),
    rack: rackParam ? Number(rackParam) : null, target_date,
    displayed_day: readDisplayedDay(),
    rack_scope,
    machine: machine || null, store, source_url: location.href,
  });
'''.replace('HISTORY_STORES_JS', json.dumps(sorted(meruhen_sao.HISTORY_STORES)))

# サイトが機種の表の代わりに出す「台情報なし」の文（2026-10-11、長町南の10/10の
# Sハイパーラッシュで「該当する台情報が見つかりませんでした」）。取り込みカードのJSもこれを使う。
# Android版の表の読み取り（web_import_page.dart の `_extractTableScript` の no_racks）と同じ文。
NO_RACKS_PATTERN = re.compile(r'該当する台情報が(?:見つかりませんでした|ありません)')

OVERLAY_JS = (
    CARD_JS + "\n;" +
    "(() => {\n"
    "  if (window.__databaseOverlayInstalled) return;\n"
    "  window.__databaseOverlayInstalled = true;\n"
    + DETECT_STORE_JS +
    "  const STORE_URLS = " + json.dumps(BROWSER_URLS) + ";\n"
    "  const STORE_LABELS = " + json.dumps(STORE_NAMES) + ";\n"
    "  const STORE_SHORT_LABELS = " + json.dumps(SHORT_STORE_NAMES) + ";\n"
    # A small draggable card, not a full-width bar -- the site's own per-rack
    # pager ("<279番台 280番台 281番台>") sits near the top of the page, so a
    # bottom-of-screen bar meant a long mouse trip after every "next rack"
    # click. Remembering a drag (in a file on the Python side, so it survives
    # both the page reload that "next rack" causes and closing the browser)
    # keeps the capture buttons next to whatever the user is actually clicking.
    # 規約の画面では、「同意する」のあと、サイトが窓の右下に認証のチェック（Cloudflare、300×65、端から約10px）を出す。カードがその上に
    # 重なって見つけられなかった（2026-12-22・12-24 利用者）ので、この画面だけ下をあける。
    "  const bottomSpace = /\\/protection_redirect\\/?$/.test(location.pathname) ? 86 : 0;\n"
    "  const {card, grip, mount, place, getScale} = window.databaseCaptureCard({id:'database-overlay', layout:window.__databaseLayout || {}, bottomSpace,\n"
    "    save:value => {window.__databaseLayout=value;window.pywebview.api.save_overlay_layout(JSON.stringify(value));}});\n"
    "  const currentStore = __dbDetectStore(location.hostname, location.pathname);\n"
    "  const currentStorePath = (__dbStoreSites[currentStore] && __dbStoreSites[currentStore].path) || currentStore || '';\n"
    "  const currentStoreKind = (__dbStoreSites[currentStore] && __dbStoreSites[currentStore].kind_code) ||\n"
    "    new URL(location.href).searchParams.get('kind_code') || '21';\n"
    # 区分の値が固定でない店（ベガス名掛丁）：店のトップで対象の区分（kind_label）を押したことを覚え、
    # 次に開いた区分の一覧の値を Python 側（learn_kind_from_page）が覚える。押したのが別の区分なら覚えない。
    "  const kindLabel = (__dbStoreSites[currentStore] && !__dbStoreSites[currentStore].kind_code &&\n"
    "    __dbStoreSites[currentStore].kind_label) || '';\n"
    "  if (kindLabel) {\n"
    "    const flat = text => String(text || '').replace(/\\s+/g, '');\n"
    "    const kindTarget = node => {\n"
    "      for (let el = node; el && el !== document.body; el = el.parentElement) {\n"
    "        if (flat(el.textContent) === flat(kindLabel)) return el;\n"
    "        if (flat(el.textContent).length > flat(kindLabel).length + 20) return null;\n"
    "      }\n"
    "      return null;\n"
    "    };\n"
    "    // 2026-12-11 レビュー#4：押した区分のリンク先も残し、対象以外を押したら印を消す（残った印で別の区分を覚えない）。\n"
    "    const markKind = el => { try { const a = el && el.closest ? el.closest('a') : null;\n"
    "      sessionStorage.setItem('__databaseKindClick', JSON.stringify({store: currentStore, at: Date.now(), href: (a && a.href) || ''})); } catch (_) {} };\n"
    "    const clearKind = () => { try { sessionStorage.removeItem('__databaseKindClick'); } catch (_) {} };\n"
    "    document.addEventListener('click', event => {\n"
    "      const hit = kindTarget(event.target);\n"
    "      if (hit) markKind(event.target.closest ? (event.target.closest('a') || hit) : hit);\n"
    "      else if (!(event.target.closest && event.target.closest('#database-overlay'))) clearKind();\n"
    "    }, true);\n"
    "    window.__databaseOpenKind = () => {\n"
    "      const all = [...document.querySelectorAll('a, li, td, div, span, p, button')];\n"
    "      const hits = all.filter(el => flat(el.textContent) === flat(kindLabel) && !el.closest('#database-overlay'));\n"
    "      const hit = hits.find(el => !hits.some(other => other !== el && el.contains(other)));\n"
    "      if (!hit) return false;\n"
    "      markKind(hit.closest('a') || hit);\n"
    "      (hit.closest('a') || hit).click();\n"
    "      return true;\n"
    "    };\n"
    "  }\n"
    "  const switchBtn = document.createElement('div');\n"
    "  switchBtn.style.cssText = 'display:flex;flex-direction:column;gap:4px;width:100%';\n"
    "  for (const shop of Object.keys(STORE_URLS)) {\n"
    "    if (shop === currentStore) continue;\n"
    "    const btn = document.createElement('button');\n"
    "    btn.type = 'button';\n"
    "    btn.textContent = (STORE_SHORT_LABELS[shop] || STORE_LABELS[shop] || shop) + 'を開く';\n"
    "    btn.style.cssText = 'padding:6px 10px;border:none;border-radius:6px;background:#3a4a63;"
    "color:#fff;cursor:pointer;font-size:12px;width:100%';\n"
    "    btn.onclick = () => { location.href = STORE_URLS[shop]; };\n"
    "    switchBtn.append(btn);\n"
    "  }\n"
    # SAO（meruhen_sao.py）の、まだ取り込んでいない日の台一覧へ（2026-12-23 利用者「幸町のsaoを、開く。ボタンを追加して」、
    # 名掛丁は 2026-12-27「ボタンにしてもらった方がいいかも」）。
    f"  for (const [shop, name] of Object.entries({json.dumps(meruhen_sao.FOLLOW_STORES, ensure_ascii=False)})) {{\n"
    "    const saoBtn = document.createElement('button');\n"
    "    saoBtn.type = 'button';\n"
    "    saoBtn.textContent = name + 'のSAOを開く';\n"
    "    saoBtn.style.cssText = 'padding:6px 10px;border:none;border-radius:6px;background:#3a4a63;"
    "color:#fff;cursor:pointer;font-size:12px;width:100%';\n"
    "    saoBtn.onclick = async () => {\n"
    "      try { location.href = await window.pywebview.api.open_sao(shop); }\n"
    "      catch (error) { status.textContent = String(error && error.message || error); }\n"
    "    };\n"
    "    switchBtn.append(saoBtn);\n"
    "  }\n"
    # A person presses this one button on each page.  It chooses only the
    # matching operation for that displayed page (table, graph, or moving
    # from the machine list to the next needed machine); it never captures
    # data after navigation by itself.
    "  const captureBtn = document.createElement('button');\n"
    "  captureBtn.textContent = 'この画面を取り込む';\n"
    "  const rackScopeKey = (store, day, machine) => 'database-rack-scope:' + store + ':' + day + ':' +\n"
    "    String(machine || '').normalize('NFKC').replace(/\\+/g, ' ').replace(/\\s+/g, '').trim();\n"
    "  const readRackScope = (store, day, machine) => {\n"
    "    if (!store || !day || !machine) return null;\n"
    "    try { const value = JSON.parse(sessionStorage.getItem(rackScopeKey(store, day, machine)) || 'null');\n"
    "      return Array.isArray(value) && value.every(Number.isInteger) ? value : null;\n"
    "    } catch (e) { return null; }\n"
    "  };\n"
    "  const findRackScope = (store, day, rack) => {\n"
    "    if (!store || !day || !Number.isInteger(rack)) return null;\n"
    "    const prefix = 'database-rack-scope:' + store + ':' + day + ':';\n"
    "    try {\n"
    "      const matches = new Map();\n"
    "      for (let i = 0; i < sessionStorage.length; i++) {\n"
    "        const key = sessionStorage.key(i);\n"
    "        if (!key || !key.startsWith(prefix)) continue;\n"
    "        const value = JSON.parse(sessionStorage.getItem(key) || 'null');\n"
    "        if (Array.isArray(value) && value.every(Number.isInteger) && value.includes(rack))\n"
    "          matches.set(key, value);\n"
    "      }\n"
    "      return matches.size === 1 ? matches.values().next().value : null;\n"
    "    } catch (e) { return null; }\n"
    "  };\n"
    "  const pageIdentity = () => {\n"
    "    const url = new URL(location.href);\n"
    "    let machine = url.searchParams.get('machine_name') || '';\n"
    "    for (let i = 0; machine.includes('%') && i < 3; i++) {\n"
    "      try { machine = decodeURIComponent(machine); } catch (e) { break; }\n"
    "    }\n"
    "    machine = machine.replace(/\\+/g, ' ').replace(/\\s+/g, ' ').trim();\n"
    "    // A machine's list page usually has no target_date in its own URL; the\n"
    "    // rack links inside it (and the date picker) still say which day it is.\n"
    "    let day = url.searchParams.get('target_date');\n"
    "    if (!day) {\n"
    "      day = new URLSearchParams(url.hash.replace(/^#/, '')).get('database_day');\n"
    "    }\n"
    "    if (!day) {\n"
    "      for (const a of document.querySelectorAll('a[href*=\"target_date=\"]')) {\n"
    "        try { day = new URL(a.href).searchParams.get('target_date'); } catch (e) {}\n"
    "        if (day) break;\n"
    "      }\n"
    "    }\n"
    "    if (!day) {\n"
    "      for (const opt of document.querySelectorAll('select option:checked')) {\n"
    "        const m = (opt.textContent || '').match(/(\\d{4})\\/(\\d{2})\\/(\\d{2})/);\n"
    "        if (m) { day = m[1] + '-' + m[2] + '-' + m[3]; break; }\n"
    "      }\n"
    "    }\n"
    "    if (day) {\n"
    "      try { localStorage.setItem('database-active-day-' + currentStore, day); } catch (e) {}\n"
    "    } else if (new URLSearchParams(url.hash.replace(/^#/, '')).get('database_next_machine') === '1') {\n"
    "      try { day = localStorage.getItem('database-active-day-' + currentStore) || ''; } catch (e) {}\n"
    "    }\n"
    "    const rack = url.searchParams.get('rack_no');\n"
    "    const rackNumber = rack ? Number(rack) : null;\n"
    "    return {store: currentStore, day, machine, rack: rackNumber,\n"
    "      rack_scope: readRackScope(currentStore, day, machine) ||\n"
    "        findRackScope(currentStore, day, rackNumber)};\n"
    "  };\n"
    "  window.__databaseSetRackScope = (id, racks) => {\n"
    "    if (!id || !id.store || !id.day || !id.machine || !Array.isArray(racks) || !racks.every(Number.isInteger)) return false;\n"
    "    try { sessionStorage.setItem(rackScopeKey(id.store, id.day, id.machine), JSON.stringify(racks)); return true; }\n"
    "    catch (e) { return false; }\n"
    "  };\n"
    "  const progress = document.createElement('span');\n"
    "  let progressSerial = 0, machineSerial = 0;\n"
    "  progress.style.cssText = 'font-size:11px;opacity:.85;white-space:normal;word-break:break-word';\n"
    "  const refreshProgress = async () => {\n"
    "    const serial = ++progressSerial;\n"
    "    try {\n"
    "      const id = pageIdentity();\n"
    "      const raw = await window.pywebview.api.progress(JSON.stringify({store: id.store, day: id.day}));\n"
    "      if (serial !== progressSerial) return;\n"
    "      progress.textContent = (JSON.parse(raw).text || '');\n"
    "    } catch (e) {}\n"
    "  };\n"
    "  window.__databaseRefreshProgress = refreshProgress;\n"
    "  const markMachines = async () => {\n"
    "    const serial = ++machineSerial;\n"
    "    if (!/rack_info_kt/.test(location.pathname)) return;\n"
    "    try {\n"
    "      const id = pageIdentity();\n"
    "      const links = machineLinks();\n"
    "      const names = links.map(item => item.name);\n"
    "      const raw = await window.pywebview.api.machine_status(JSON.stringify({store: id.store, day: id.day, machines: names}));\n"
    "      if (serial !== machineSerial) return;\n"
    "      const data = JSON.parse(raw);\n"
    "      links.forEach((item, i) => {\n"
    "        const a = item.element;\n"
    "        if (!a) return;\n"
    "        const old = a.parentElement && a.parentElement.querySelector('.database-badge[data-for=\"' + i + '\"]');\n"
    "        if (old) old.remove();\n"
    "        const s = data.status[i];\n"
    "        const md = data.day ? (+data.day.slice(5, 7)) + '/' + (+data.day.slice(8, 10)) + ' ' : '';\n"
    "        const badge = document.createElement('span');\n"
    "        badge.className = 'database-badge';\n"
    "        badge.dataset.for = String(i);\n"
    "        let text, bg, fg;\n"
    "        if (s && s.excluded) { text = '対象外'; bg = 'transparent'; fg = '#8a94a6'; }\n"
    "        else if (!s) { text = md + '未取込'; bg = '#e2e2e5'; fg = '#707070'; }\n"
    "        else if (s.tables_only) { text = md + '表 ' + s.total + '台保存'; bg = '#0d8b74'; fg = '#fff'; }\n"
    "        else if (s.done >= s.total) { text = md + '済 ' + s.done + '/' + s.total; bg = '#0d8b74'; fg = '#fff'; }\n"
    "        else { text = md + s.done + '/' + s.total; bg = '#f5a623'; fg = '#1d1d1f'; }\n"
    "        badge.textContent = text;\n"
    "        badge.style.cssText = 'display:inline-block;margin-left:8px;padding:1px 9px;border-radius:980px;font:600 12px system-ui;background:' + bg + ';color:' + fg;\n"
    "        a.insertAdjacentElement('afterend', badge);\n"
    "      });\n"
    "    } catch (e) {}\n"
    "  };\n"
    "  const undoBtn = document.createElement('button');\n"
    "  undoBtn.textContent = '直前の保存を取り消す';\n"
    "  undoBtn.style.cssText = 'padding:4px 8px;border:1px solid #5b6b84;border-radius:6px;background:transparent;color:#c9d3e3;cursor:pointer;font-size:11px;width:100%';\n"
    "  undoBtn.onclick = async () => {\n"
    "    try {\n"
    "      const raw = await window.pywebview.api.undo_last_save();\n"
    "      status.textContent = JSON.parse(raw).message;\n"
    "      refreshProgress();\n"
    "    } catch (e) { status.textContent = String(e); }\n"
    "  };\n"
    "  const retryBtn = document.createElement('button');\n"
    "  retryBtn.id = 'database-browser-retry';\n"
    "  retryBtn.textContent = '再読み込み（Cookie・記録は保持）';\n"
    "  retryBtn.style.cssText = 'padding:6px;border:1px solid #b8c5d8;border-radius:6px;background:white;cursor:pointer';\n"
    "  retryBtn.onclick = async () => {\n"
    "    retryBtn.disabled = true;\n"
    "    try { await window.pywebview.api.retry_page(); }\n"
    "    catch (_) { status.textContent = '確認・保存中、またはページを開けませんでした。完了後に再試行してください。'; retryBtn.disabled = false; }\n"
    "  };\n"
    "  const status = document.createElement('span');\n"
    "  status.id = 'database-capture-status';\n"
    "  status.style.cssText = 'font-size:11px;opacity:.9;white-space:normal;word-break:break-word';\n"
    "  captureBtn.style.cssText = 'padding:8px 10px;border:none;border-radius:6px;background:#0d8b74;"
    "color:#fff;cursor:pointer;font-size:13px;width:100%';\n"
    # The live list draws its header row ("機種名 台数 通常順 ピックアップ順")
    # with the same tr.teram2-link-block class as the machine rows. Skip it:
    # rows with <th>, and rows without .wrap-machine-name when others have it.
    "  const machineRows = () => {\n"
    "    const rows = Array.from(document.querySelectorAll('tr.teram2-link-block')).filter(row => !row.querySelector('th'));\n"
    "    const named = rows.filter(row => row.querySelector('.wrap-machine-name'));\n"
    "    return named.length ? named : rows;\n"
    "  };\n"
    "  const machineLinks = () => {\n"
    "    const day = pageIdentity().day;\n"
    "    const anchors = Array.from(document.querySelectorAll('a[href*=\"machine_name\"]'));\n"
    "    if (anchors.length) return anchors.map(a => {\n"
    "      let name = new URL(a.href, location.origin).searchParams.get('machine_name') || '';\n"
    "      for (let i = 0; name.includes('%') && i < 3; i++) {\n"
    "        try { name = decodeURIComponent(name); } catch (e) { break; }\n"
    "      }\n"
    "      const countMatch = ((a.closest('tr') || a.parentElement || a).innerText || '').match(/(\\d+)\\s*台/);\n"
    "      return {name, url: a.href, count: countMatch ? Number(countMatch[1]) : null,\n"
    "        rack_scope: readRackScope(currentStore, day, name), element: a};\n"
    "    });\n"
    "    // The site's current machine list uses click handlers on table rows,\n"
    "    // not links.  Recreate its own destination from the visible name.\n"
    "    const kind = new URL(location.href).searchParams.get('kind_code') || currentStoreKind;\n"
    "    return machineRows().map(row => {\n"
    "      const element = row.querySelector('.wrap-machine-name') || row;\n"
    "      const name = (element.textContent || '').replace(/\\s+/g, ' ').trim();\n"
    "      const countMatch = (row.innerText || '').match(/(\\d+)\\s*台/);\n"
    # The site's own name keeps full-width spaces ("L無職転生　NM"). The URL must use that
    # spelling: collapsing it to an ASCII space opens an empty page. Only layout
    # whitespace (ASCII space/newline) is collapsed here.
    # 改行やタブの無い文字は、サイトが描いた機種名そのものとして前後の空白も残す（2026-12-08 幸町の
    # 「S パチスロ盾の勇者の成り上がり 」は末尾に空白があり、削ると「台情報なし」の空のページになった）。
    "      const rawName = element.textContent || '';\n"
    "      const urlName = /[\\t\\r\\n\\f\\v]/.test(rawName) || !rawName.trim() ? rawName.replace(/[ \\t\\r\\n\\f\\v]+/g, ' ').trim() : rawName;\n"
    "      const encoded = encodeURIComponent(encodeURIComponent(urlName));\n"
    "      return {name, url: location.origin + '/' + currentStorePath + '/standlist_slot/?kind_code=' +\n"
    "        encodeURIComponent(kind) + '&machine_name=' + encoded,\n"
    "        count: countMatch ? Number(countMatch[1]) : null,\n"
    "        rack_scope: readRackScope(currentStore, day, name), element};\n"
    "    }).filter(item => item.name);\n"
    "  };\n"
    "  const waitForMachineLinks = async () => {\n"
    "    let items = machineLinks();\n"
    "    // The current site fills this list through an XHR after the document\n"
    "    // load event. Do not mistake that short loading interval for a broken\n"
    "    // list or navigate using an empty result.\n"
    "    for (let attempt = 0; !items.length && attempt < 12; attempt++) {\n"
    "      status.textContent = '機種一覧の読み込みを待っています…';\n"
    "      await new Promise(resolve => setTimeout(resolve, 350));\n"
    "      items = machineLinks();\n"
    "    }\n"
    "    return items;\n"
    "  };\n"
    "  let moveBusy = false, moveCommitted = false, moveEpoch = 0, pendingMachineFallback = null;\n"
    "  const moveToNextMachine = async (revision = null) => {\n"
    "    if (moveBusy) return;\n"
    "    moveBusy = true;\n"
    "    const epoch = moveEpoch, source = location.href;\n"
    "    const valid = () => epoch === moveEpoch && source === location.href;\n"
    "    try {\n"
    "    const id = pageIdentity();\n"
    "    status.textContent = '次の機種を探しています…';\n"
    "    const kind_code = new URL(location.href).searchParams.get('kind_code');\n"
    # Send only plain values. Each item also carries its DOM element (for the
    # badges), and on the live React-rendered site that element holds a
    # __reactFiber back-reference -> JSON.stringify throws "circular structure".
    "    const machines = (await waitForMachineLinks()).map(({name, url, count, rack_scope}) => ({name, url, count, rack_scope}));\n"
    "    if (!valid()) return;\n"
    "    const after = revision === null ? (new URLSearchParams(location.hash.replace(/^#/, '')).get('database_after') || '') : '';\n"
    "    const raw = await window.pywebview.api.next_unimported_machine(JSON.stringify({...id, kind_code, machines, after, auto: revision !== null}));\n"
    "    const data = JSON.parse(raw);\n"
    "    if (!valid()) return;\n"
    "    const finish = () => {\n"
    "    if (!valid() || (revision !== null && (autoCancelled || autoWaitReason()))) return false;\n"
    "    if (data && data.url) {\n"
    "      try { localStorage.setItem('database-last-status', data.message || ''); } catch (e) {}\n"
    "      status.textContent = data.message || '';\n"
    # For a machine's table, press the site's own row instead of opening a URL
    # we reconstruct: the site adds the selected date (target_date) and its own
    # name encoding itself. Our reconstructed URL had no date, and the live
    # site answered it with an empty page ("該当する台情報がありません").
    # This only moves between pages; nothing is captured until the user
    # presses the capture button on the table page.
    "      if (data.machine && !data.direct && (data.reason === 'table' || data.reason === 'need_day')) {\n"
    "        const target = machineLinks().find(item => item.url === data.url);\n"
    "        if (target && target.element) {\n"
    "          const el = target.element;\n"
    "          const clickable = el.tagName === 'A' ? el : (el.closest('tr') || el);\n"
    "          const before = location.href;\n"
    "          moveCommitted = true;\n"
    "          clickable.click();\n"
    "          if (revision !== null) pendingMachineFallback = {before, url: data.url, machine: data.machine, started: Date.now(), epoch};\n"
    "          else setTimeout(() => { if (valid() && location.href === before) status.textContent = data.machine + ' の行を押しても移動しませんでした。一覧の機種名を直接押してください。'; }, 3000);\n"
    "          return true;\n"
    "        }\n"
    "      }\n"
    "      moveCommitted = true;\n"
    "      location.href = data.url;\n"
    "    } else {\n"
    "      status.textContent = (data && data.message) || '未取り込みの機種・グラフはありません。';\n"
    "    }\n"
    "    return true;\n"
    "    };\n"
    "    if (revision === null) { finish(); } else {\n"
    "      window.__databaseFinishMachine = finish;\n"
    "      try { await window.pywebview.api.commit_auto_move(revision); }\n"
    "      finally { window.__databaseFinishMachine = null; }\n"
    "    }\n"
    "    } finally { moveBusy = false; }\n"
    "  };\n"
    "  const moveToNextRack = async () => {\n"
    "    status.textContent = '次の未取り込み台を探しています…';\n"
    "    const raw = await window.pywebview.api.next_ungraphed_rack(JSON.stringify(pageIdentity()));\n"
    "    const data = JSON.parse(raw);\n"
    "    if (data && data.url) {\n"
    "      try { localStorage.setItem('database-last-status', data.message || ''); } catch (e) {}\n"
    "      location.href = data.url;\n"
    "    } else {\n"
    "      status.textContent = (data && data.message) || '店舗・日付を特定できませんでした。機種別一覧か個別台のページで押してください。';\n"
    "    }\n"
    "  };\n"
    # 確定が出た台の印🌈（2026-10-11 利用者「ボタンワンタッチでつけられる感じ」、RAINBOW.md）。
    # サイトの表には手を入れない（表の読み取りが台番号を読めなくなるため）。カードに、表示中の機種の
    # 保存済みの台（個別台のページはその台）を並べ、押すと付け外しする。
    "  const rainbowBox = document.createElement('div');\n"
    "  rainbowBox.id = 'database-rainbow';\n"
    "  rainbowBox.style.cssText = 'display:none;font-size:12px;line-height:1.4';\n"
    "  const renderRainbow = async () => {\n"
    "    const id = pageIdentity();\n"
    "    if (!id.store || !id.day || !(id.machine || id.rack !== null)) { rainbowBox.style.display = 'none'; return; }\n"
    "    let data;\n"
    "    try { data = JSON.parse(await window.pywebview.api.rainbow_racks(JSON.stringify(id))); } catch (e) { return; }\n"
    "    rainbowBox.textContent = '';\n"
    "    if (!data.racks.length) { rainbowBox.style.display = 'none'; return; }\n"
    "    const head = document.createElement('div');\n"
    "    head.textContent = '🌈 確定が出た台（押すと付け外し）';\n"
    "    head.style.cssText = 'opacity:.85;margin-bottom:3px';\n"
    "    const chips = document.createElement('div');\n"
    "    chips.style.cssText = 'display:flex;flex-wrap:wrap;gap:4px';\n"
    "    for (const item of data.racks) {\n"
    "      const chip = document.createElement('button');\n"
    "      chip.type = 'button';\n"
    "      chip.dataset.rack = String(item.rack);\n"
    "      const paint = on => {\n"
    "        chip.textContent = (on ? '🌈' : '＋') + item.rack;\n"
    "        chip.setAttribute('aria-pressed', String(on));\n"
    "        chip.style.cssText = 'padding:2px 6px;border-radius:980px;cursor:pointer;font-size:12px;border:1px solid ' +\n"
    "          (on ? '#f5a623;background:#fff4dc;color:#1d1d1f' : '#5b6b84;background:transparent;color:#c9d3e3');\n"
    "      };\n"
    "      paint(item.on);\n"
    "      chip.onclick = async () => {\n"
    "        chip.disabled = true;\n"
    "        try {\n"
    "          const result = JSON.parse(await window.pywebview.api.set_rainbow(JSON.stringify({store: id.store, day: id.day, rack: item.rack, on: !item.on})));\n"
    "          if (result.ok) { item.on = result.on; paint(item.on); }\n"
    "          status.textContent = result.message || '';\n"
    "        } catch (e) { status.textContent = String(e); }\n"
    "        finally { chip.disabled = false; }\n"
    "      };\n"
    "      chips.append(chip);\n"
    "    }\n"
    "    rainbowBox.append(head, chips);\n"
    "    rainbowBox.style.display = 'block';\n"
    "  };\n"
    "  window.__databaseRenderRainbow = renderRainbow;\n"
    "  card.append(grip, switchBtn, captureBtn, status, progress, rainbowBox, undoBtn, retryBtn);\n"
    "  mount();\n"
    # Carries the "saved" / "残りN台" message across the page navigation that
    # a save (either kind) triggers -- set by the confirm subprocess (via
    # run_session()'s advance-signal watcher) or by nextBtn above, read back
    # here on the page that navigation lands on. localStorage is shared
    # across same-origin navigations, so this needs no extra plumbing.\n"
    "  try {\n"
    "    const lastStatus = localStorage.getItem('database-last-status');\n"
    "    if (lastStatus) {\n"
    "      status.textContent = lastStatus;\n"
    "      localStorage.removeItem('database-last-status');\n"
    "    }\n"
    "  } catch (e) {}\n"
    "  refreshProgress();\n"
    "  renderRainbow();\n"
    "  markMachines();\n"
    "  setTimeout(markMachines, 1000);\n"
    "  const extractTable = () => {\n" + TABLE_EXTRACT_BODY + "\n  };\n"
    "  const extractGraph = () => {\n" + GRAPH_EXTRACT_BODY + "\n  };\n"
    # 機種の表の代わりにサイトが「該当する台情報が見つかりませんでした」を出しているか
    # （その日のその機種のデータがサイトに無い）。表が読めるときは台情報ありとみなす。
    # Android版 `_extractTableScript` の no_racks と同じ判定。
    "  const noRacksShown = () => {\n"
    "    const text = document.body ? document.body.innerText.replace(card.innerText, '') : '';\n"
    "    if (!/" + NO_RACKS_PATTERN.pattern + "/.test(text)) return false;\n"
    "    try { const p = JSON.parse(extractTable()); return !!p.error || !(p.matrix && p.matrix.length > 1); }\n"
    "    catch (e) { return true; }\n"
    "  };\n"
    "  const skipNoRacks = async () => {\n"
    "    const data = JSON.parse(await window.pywebview.api.skip_machine_without_racks(JSON.stringify({...pageIdentity(), url: location.href})));\n"
    "    status.textContent = data.message || '';\n"
    "    if (data.url) {\n"
    "      try { localStorage.setItem('database-last-status', data.message || ''); } catch (e) {}\n"
    "      location.href = data.url;\n"
    "    }\n"
    "  };\n"
    "  captureBtn.onclick = async () => {\n"
    "    try {\n"
    "      const id = pageIdentity();\n"
    "      if (id.rack !== null) {\n"
    "        if (tablesOnly) { await moveToNextRack(); return; }\n"
    "        let result = extractGraph();\n"
    "        for (let i = 0; i < 6 && JSON.parse(result).hits_pending; i++) {\n"
    "          await new Promise(done => setTimeout(done, 500));\n"
    "          result = extractGraph();\n"
    "        }\n"
    "        status.textContent = 'グラフを送信しました。';\n"
    "        window.pywebview.api.submit_graph(result);\n"
    "      } else if (id.machine) {\n"
    "        if (id.day && noRacksShown()) { await skipNoRacks(); return; }\n"
    "        const result = extractTable();\n"
    "        status.textContent = '表を送信しました。';\n"
    "        window.pywebview.api.submit_table(result);\n"
    "      } else if (/rack_info_kt/.test(location.pathname)) {\n"
    "        await moveToNextMachine();\n"
    "      } else {\n"
    "        status.textContent = '1000円46枚スロット／ハイスロの機種一覧、機種別の表、または個別台のグラフを表示してから押してください。';\n"
    "      }\n"
    "    } catch (e) { status.textContent = String(e); }\n"
    "  };\n"
    + AUTO_CAPTURE_JS.replace('NO_GRAPH_STORES_JS', json.dumps(sorted(meruhen_sao.NO_GRAPH_STORES))) + "})();"
)

# 内部ブラウザにYouTubeを表示しない（クリックの邪魔になるため）。Android版
# （web_import_page.dart の _hideYouTubeScript）と同じ内容で、動画本体（iframe・
# embed・object）と、サムネイル＋再生ボタンだけを置く形式を隠す。表・日付の選択・
# 入力欄を含む枠には手を出さない。後から差し込まれるものも MutationObserver で隠す。
HIDE_YOUTUBE_JS = r'''
(() => {
  const ytUrl = /(^|[\s"'(,=])((https?:)?\/\/)?([a-z0-9-]+\.)*(youtube\.com|youtube-nocookie\.com|youtu\.be|ytimg\.com)(\/|$|["')\s])/i;
  const ytName = /youtube|(^|[-_\s])yt([-_\s]|$)/i;
  const FLAG = 'databaseHidden';
  const mentionsYouTube = el => {
    for (const attr of Array.from(el.attributes || [])) {
      if (attr.name === 'class' || attr.name === 'id') {
        if (ytName.test(attr.value)) return true;
      } else if (ytUrl.test(attr.value) || (attr.name.startsWith('data-') && ytName.test(attr.name))) {
        return true;
      }
    }
    return false;
  };
  // 取り込みに使う表や日付の選択を含む枠は、youtube の印があっても隠さない。
  const dataSelector = 'table, select, input, textarea, svg, canvas';
  const holdsData = el => el.matches(dataSelector) || !!el.querySelector(dataSelector);
  // 動画だけを包んでいる枠（再生ボタンや黒い背景を含む）までさかのぼって隠す。
  // 表・日付の選択、他の画像、ある程度の文字を含む枠の手前で止める（最大4段）。
  const hide = el => {
    if (!el || el.closest('[data-database-hidden]') || holdsData(el)) return;
    let target = el;
    for (let depth = 0; depth < 4; depth++) {
      const parent = target.parentElement;
      if (!parent || parent === document.body || parent === document.documentElement) break;
      if (holdsData(parent)) break;
      if ((parent.textContent || '').trim().length > 4) break;
      const otherImage = Array.from(parent.querySelectorAll('img, video, canvas, svg'))
        .some(item => !target.contains(item) && !item.closest('[data-database-hidden]') && !mentionsYouTube(item));
      if (otherImage) break;
      target = parent;
    }
    target.dataset[FLAG] = '1';
    target.style.setProperty('display', 'none', 'important');
  };
  const sweep = () => {
    document.querySelectorAll('iframe, embed, object').forEach(el => {
      const source = el.getAttribute('src') || el.getAttribute('data-src') || el.getAttribute('data') || '';
      if (!ytUrl.test(source) && !mentionsYouTube(el)) return;
      try { el.src = 'about:blank'; } catch (_) {}
      const parent = el.parentElement;
      el.remove();
      if (parent && parent !== document.body && !parent.dataset[FLAG] &&
          (parent.textContent || '').trim().length <= 4 && !holdsData(parent) &&
          !parent.querySelector('img, video, canvas, svg')) {
        hide(parent);
      }
    });
    // サムネイルと再生ボタンだけを置く形式
    document.querySelectorAll('body *:not([data-database-hidden])').forEach(el => {
      if (/^(SCRIPT|STYLE|LINK|META|HTML|BODY|HEAD)$/.test(el.tagName)) return;
      if (el.closest('[data-database-hidden]')) return;
      if (mentionsYouTube(el) && !holdsData(el)) hide(el);
    });
  };
  sweep();
  if (!window.__databaseHideYouTube) {
    let queued = false;
    window.__databaseHideYouTube = new MutationObserver(() => {
      if (queued) return;
      queued = true;
      setTimeout(() => { queued = false; sweep(); }, 200);
    });
    window.__databaseHideYouTube.observe(document.documentElement, {
      childList: true, subtree: true, attributes: true,
      attributeFilter: ['src', 'data-src', 'srcset', 'style', 'class', 'href'],
    });
  }
})()
'''

OVERLAY_JS = OVERLAY_JS + '\n;' + HIDE_YOUTUBE_JS


def _clean_rack_scope(raw):
    """Return a validated list-page rack scope, or None if it is unavailable."""
    if not isinstance(raw, list):
        return None
    racks = []
    for rack in raw:
        if isinstance(rack, bool) or not isinstance(rack, int) or rack < 0:
            return None
        racks.append(rack)
    return sorted(set(racks))


def _find_next_ungraphed(store, day, machine, location, current_rack=None,
                         rack_scope=None, graphless=()):
    """Shared by the manual "次の未取り込み台へ" button and the automatic
    advance-after-save path: the already-imported row (if any) for this
    store/day/machine that still has no graph, plus how many remain and how
    many rows exist at all (so a caller can tell "nothing imported yet"
    apart from "already fully graphed" -- both look like "no target" but
    need a different message).
    """
    all_rows = store.rows(day, machine, location)
    scope = _clean_rack_scope(rack_scope)
    if scope is not None:
        scope_set = set(scope)
        rows = [r for r in all_rows if int(r['rack']) in scope_set]
    else:
        rows = all_rows
    pending = sorted(
        # 大当たり0回の台はグラフを取らないので、次の台にしない。
        # 個別リンクが無い台も取得対象としては残すが、移動先には選ばない。
        # サイトにグラフの欄が無いと分かった台（graphless）も同じ。
        (r for r in rows if not graph_done(r) and r.get('detail_url') and int(r['rack']) not in graphless),
        key=lambda r: int(r['rack']))
    if not pending:
        return None, 0, len(rows)
    later = [r for r in pending
             if current_rack is None or int(r['rack']) > int(current_rack)]
    target = later[0] if later else pending[0]
    return target, len(pending), len(rows)


def is_list_header(name):
    """機種一覧の見出し行（「機種名 台数 通常順 ピックアップ順」）か。
    実サイトでは見出し行も機種の行と同じ tr.teram2-link-block で描画されており、
    機種として拾うと「次の機種」に選ばれて、押しても移動しない行へ進もうとしていた。"""
    text = ''.join(unicodedata.normalize('NFKC', str(name or '')).split())
    return text.startswith('機種名') and '台数' in text


# 営業日の切り替わり時刻。深夜3時までは前日扱い（9/22の27時＝9/23 2:59 までは9/22）。
# 翌日候補の比較・評価の締切（2026-10-25の比較計画と旧focus計画）は、2026-10-28から別に翌日8時
# （3店舗の最も早い開店時刻）。
BUSINESS_DAY_CUTOFF_HOUR = 3
JST = timezone(timedelta(hours=9))


def today_iso(now=None):
    """「今日」の営業日（yyyy-mm-dd）。深夜3時までは前日の日付を返す。

    サイトの機種一覧ページには日付が無い。そのページの取り込み状況（印・進み具合）は、
    サイトの日付選択の初期値と同じ「今日」で判定する（以前は保存済みの最新日で判定して
    いたため、今日の分を消すと前日の「済」が表示されて紛らわしかった）。
    利用者の認識に合わせ、深夜0時〜3時はまだ前日（例：9/22の24時〜27時）として扱う。

    日本時間で数える（2026-12-17 Codex の点検 09。今までは端末の地域設定の時刻から3時間引いていたため、
    UTCの端末では日本時間の3時〜9時に前日を「今日」としていた）。now を省くと日本時間の今。時差の付いた now は
    日本時間に直してから数える。時差の無い now は、日本時間の時計の値として扱う（今までの試験・呼び出しと同じ意味）。
    """
    if now is None:
        now = datetime.now(JST)
    elif now.tzinfo is not None:
        now = now.astimezone(JST)
    return (now - timedelta(hours=BUSINESS_DAY_CUTOFF_HOUR)).date().isoformat()


# 指定位置から下へ進み、末尾のあと先頭に戻って残りを探す。
MACHINE_STARTS = {'tenth': 10, 'seventeenth': 17, 'twenty-eighth': 28}
DIRECTIONS = ('top', 'bottom', *MACHINE_STARTS)


def order_for_direction(items, direction):
    """サイトの一覧の並び（上から）を、取り込む向きの並びに直す。"""
    items = list(items)
    if direction == 'bottom':
        return items[::-1]
    if direction in MACHINE_STARTS:
        start = min(MACHINE_STARTS[direction] - 1, max(len(items) - 1, 0))
        return items[start:] + items[:start]
    return items


def recent_days(now=None, count=7):
    """取り込み日として選べる営業日（新しい順）。日本時間の午前3時までは前日が「今日」。"""
    latest = date.fromisoformat(today_iso(now))
    return [(latest - timedelta(days=i)).isoformat() for i in range(count)]


def with_target_date(url, day):
    """機種の表のURLに、取り込み日を付ける（`target_date`）。サイトが日付を選んだときに自分で付ける形で、
    すでにある `target_date` は置き換える。名前の符号化は変えない（文字列のまま付け足す）。"""
    base, hash_, fragment = url.partition('#')
    if re.search(r'([?&])target_date=[^&]*', base):
        base = re.sub(r'([?&])target_date=[^&]*', lambda m: f'{m.group(1)}target_date={day}', base)
    else:
        base += ('&' if '?' in base else '?') + f'target_date={day}'
    return base + hash_ + fragment


def machine_list_url(location, day, after=None):
    """The site's own machine-list page (the same one the table import already
    fetches to cross-check rack counts).

    after：いま済ませた機種名。手動で取り込んでいるときは、一覧の上から探し直さず、
    この機種の次から探す（自動取り込みはこの印を使わず、これまでどおり決まった向きで探す）。"""
    # The fragment is local-only.  The overlay uses it after a completed
    # machine to select the next necessary machine; it does not capture data.
    # The site does not keep target_date in this category-list URL, so retain
    # the already validated saved day in a local-only fragment.
    marker = f'&database_after={quote(after, safe="")}' if after else ''
    if store_kind_code(location) is None:
        return BROWSER_URLS[location]  # 区分の値をまだ覚えていない店は、店のトップから開き直す
    return (f'https://{store_host(location)}/{store_url_path(location)}/rack_info_kt/?kind_code={store_kind_code(location)}'
            f'#database_next_machine=1&database_day={day}{marker}')


def machine_key(name):
    """機種の照合用の名前（正規化して空白を除く）。"""
    return re.sub(r'\s+', '', normalize_machine_name(name))


def empty_table_link(url, store, day):
    """空を確認した機種表の照合鍵。日付の有無や機種名の符号化が違うリンクは分ける。"""
    if not isinstance(url, str) or not is_allowed_url(url):
        return None
    parsed = urlparse(url)
    if store_from_url_parts(parsed.hostname, parsed.path) != store:
        return None
    query = parse_qs(parsed.query, keep_blank_values=True)
    path_seg = parsed.path.strip('/').split('/')[0]
    expected_kind = store_kind_code(store)
    if (parsed.path.rstrip('/') != f'/{path_seg}/standlist_slot' or query.get('kind_code', [expected_kind]) != [expected_kind]
            or query.get('target_date', [day]) != [day] or 'rack_no' in query
            or not any(query.get('machine_name', []))):
        return None
    # URLそのものは保存しない。フラグメントはサイトに送られないので照合から除く。
    # 道の末尾の「/」と項目の並びはそろえる（2026-12-08）。一覧から開く `standlist_slot/?kind_code=…` を、サイトは
    # `standlist_slot?kind_code=…` に書き換えて表示する。文字列のまま比べたため、幸町 12/7 の盾の勇者（台情報なし）を
    # 飛ばしても一覧が同じ機種へ戻し、15分で25回繰り返した。機種名の符号化（値）はそのまま比べる。
    parts = [part for part in parsed.query.split('&') if part]
    if dynamic_kind_store(store):
        # 区分の値が窓ごとに違う店（名掛丁）は、値を印に替えてから鍵にする（2026-12-11 レビュー#6。U の窓と C の窓で
        # 同じ機種・同じ日の空の表が別の鍵になり、2窓での確認も共有の台帳も使えなかった）。値が窓の覚えた区分と
        # 合うかは上で確かめている。ほかの店は今までと同じ鍵（保存済みの台帳をそのまま使う）。
        parts = ['kind_code=*' if part.split('=', 1)[0] == 'kind_code' else part for part in parts]
    query_text = '&'.join(sorted(parts))
    canonical = parsed._replace(path=parsed.path.rstrip('/'), query=query_text, fragment='')
    return sha256(canonical.geturl().encode()).hexdigest()


# ---- メルヘン2店舗・ベガス名掛丁の一括取り込み（2026-11-28 利用者、2026-12-10 ベガス名掛丁3窓を追加） ----
# メルヘン一括は「長町南・上 → 長町南・下 → 長町南・10機種目から → 幸町の同じ3つ」の6窓（1店舗3窓）。
# ベガス名掛丁一括は別ボタンで「ベガス名掛丁・上 → 下 → 10機種目から」の3窓を開く。
# 窓ごとに普段の手順（店の入口 → 対象スロットの機種一覧 → 取り込み日を選ぶ → 上から／下から取り込む）を進める。
BULK_ORDER = (('nagamachiminami', 'top'), ('nagamachiminami', 'bottom'), ('nagamachiminami', 'tenth'),
              ('saiwaichou', 'top'), ('saiwaichou', 'bottom'), ('saiwaichou', 'tenth'))
VEGAS_BULK_ORDER = (('vegasnakakecho', 'top'), ('vegasnakakecho', 'bottom'), ('vegasnakakecho', 'tenth'))
ALL_BULK_ORDER = BULK_ORDER + VEGAS_BULK_ORDER
BULK_STORE_LABELS = {'nagamachiminami': '長町南', 'saiwaichou': '幸町', 'vegasnakakecho': 'ベガス名掛丁'}
BULK_DIRECTION_LABELS = {'top': '上', 'bottom': '下', 'tenth': '10機種目から'}
BULK_STATE_LABELS = {'preparing': '準備中', 'auth': '人間認証待ち', 'running': '取り込み中',
                     'done': '完了', 'stopped': '中断'}
BULK_FOLDER = 'meruhen-bulk'
KIND_RETRY_LIMIT = 3    # 覚えた区分の一覧が空のとき、1窓で店のトップから開き直す回数（2026-12-11 利用者「#5は3回でいいよ」）

# 取り込み窓の記録（2026-12-06 利用者「AとBを入れて」）。12/5分の一括取り込みで6窓のうち4窓が「認証・確認の画面」の
# まま閉じたが、サイトの確認画面・通信エラー・ブラウザの異常・×で閉じた、のどれかを記録から決められなかった。
# 窓の状態の移り変わり、認証待ちに入ったページの場所（?以降の値は残さない）、読み込みの失敗、WebView2 の部品の
# 異常終了、窓が自分で閉じたことを data/logs/meruhen-browser.log に残す。記録だけで、サイトへのアクセスは増えない。
BROWSER_LOG = 'meruhen-browser.log'
# WebView2 の部品のうち、落ちるとページが使えなくなるもの（それまでは何も出さずに止まっていた）。
# 広告の枠（FrameRenderProcessExited）・GPU などは WebView2 が立て直すので、記録だけにする。
BLOCKING_PROCESS_FAILURES = {'BrowserProcessExited': 'ブラウザが異常終了しました',
                             'RenderProcessExited': 'ブラウザの表示部分が異常終了しました'}
PROCESS_FAILURE_REASONS = {'Crashed': '異常', 'OutOfMemory': 'メモリ不足', 'Unresponsive': '応答なし',
                           'Terminated': '外から終了', 'LaunchFailed': '起動失敗', 'ProfileDeleted': '保存場所の削除',
                           'Unexpected': '不明'}
# 窓が自分で閉じた印（状態のファイルの closed_at）が無いまま、窓のプロセスが消えたとき（親画面が出す）。
UNEXPECTED_EXIT = '窓が予期せず終了しました（ブラウザかプログラムの異常の可能性）'


def page_place(url):
    """認証待ちの文と記録に出す、ページの場所（?・#以降は出さない）。メルヘンのサイトならパスだけ、
    ほかのサイトならホストとパス、ブラウザの画面（data: など）なら種類だけ。"""
    try:
        parsed = urlparse(str(url or ''))
    except ValueError:
        return '不明'
    if parsed.scheme not in ('http', 'https'):
        return f'ブラウザの画面 {parsed.scheme}:' if parsed.scheme else '不明'
    path = parsed.path or '/'
    place = path if parsed.hostname == HOST else f'{parsed.hostname}{path}'
    return place if len(place) <= 60 else place[:59] + '…'


def browser_failure_message(info):
    """WebView2 の部品の異常終了（pscube_connection.process_failure の形）のうち、ページが使えなくなるものの文。
    それ以外は None（記録だけ）。"""
    what = BLOCKING_PROCESS_FAILURES.get(info.get('process'))
    if what is None:
        return None
    reason = info.get('reason')
    detail = f'（理由：{PROCESS_FAILURE_REASONS.get(reason, reason)}）' if reason else ''
    return (f'{what}{detail}。この窓を閉じてから一括取り込みをもう一度押すと、閉じた窓だけ開き直します。')


def bulk_label(store, direction):
    """親画面・窓の題名に出す名前（例：幸町・下）。"""
    return f'{BULK_STORE_LABELS[store]}・{BULK_DIRECTION_LABELS[direction]}'


def bulk_status_path(data_dir, window_id):
    """一括取り込みの窓が自分の状態を書くファイル（窓IDごと）。親画面が読む。"""
    return Path(data_dir) / BULK_FOLDER / f'{window_id}.json'


def read_bulk_status(data_dir, window_id):
    try:
        value = json.loads(bulk_status_path(data_dir, window_id).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def machine_list_page(store):
    """その店の対象スロットの機種一覧。普段の「種別を選ぶ」の行き先と同じページ。
    区分の値が固定でない店で、まだ値を覚えていなければ None（店のトップで区分を押して開く）。"""
    if store_kind_code(store) is None:
        return None
    return f'https://{store_host(store)}/{store_url_path(store)}/rack_info_kt/?kind_code={store_kind_code(store)}'


def learn_kind_from_page(window, url):
    """区分の値が固定でない店で、店のトップから対象の区分（kind_label）を押して開いた一覧なら、その値を覚える。

    押したことは表示中のページの sessionStorage に印（__databaseKindClick、30秒まで）が残る。印が無い・別の店・
    古い印なら覚えない（低貸しなど別の区分を開いたときに、その値を対象と取り違えない）。

    2026-12-11 レビュー#4：印は、押したあと最初に開いたその店のページで必ず受け取って消す（一覧でなくても）。
    押しても移動しなかった・別のページへ移ったあとに、別の区分を開いて覚えないため。印に押したリンク先（href）が
    あれば、その区分の値が開いた一覧と同じときだけ覚える。"""
    if not url or not is_allowed_url(url):
        return False
    parsed = urlparse(url)
    store = store_from_url_parts(parsed.hostname, parsed.path)
    if store is None or not dynamic_kind_store(store):
        return False
    raw = window.evaluate_js("(() => { try { const v = sessionStorage.getItem('__databaseKindClick');"
                             " sessionStorage.removeItem('__databaseKindClick'); return v; } catch (_) { return null; } })()")
    if not (parsed.path.rstrip('/') + '/').endswith('/rack_info_kt/'):
        return False
    code = parse_qs(parsed.query).get('kind_code', [''])[0]
    try:
        mark = json.loads(raw) if isinstance(raw, str) else None
    except ValueError:
        mark = None
    if not isinstance(mark, dict) or mark.get('store') != store:
        return False
    at = mark.get('at')
    if not isinstance(at, (int, float)) or abs(wall_clock() * 1000 - at) > 30000:
        return False
    href = mark.get('href')
    if isinstance(href, str) and href:
        target = urlparse(href)
        if target.scheme in ('http', 'https') and \
                store_from_url_parts(target.hostname, target.path) == store and \
                (target.path.rstrip('/') + '/').endswith('/rack_info_kt/') and \
                parse_qs(target.query).get('kind_code', [''])[0] != code:
            return False
    return learn_kind_code(store, code)


def page_kind(url, store):
    """一括取り込みが見る、いまのページの種類。
    outside：対象店舗の外（認証・同意の画面など）／other_store：別の対象店舗／list：その店の機種一覧／
    capture：その店の機種の表・台のグラフ（自動取り込みが読むページ）／store_page：その店のそれ以外のページ（入口など）。"""
    if not url or not is_allowed_url(url):
        return 'outside'
    parsed = urlparse(url)
    if store_from_url_parts(parsed.hostname, parsed.path) != store:
        return 'other_store'
    path = parsed.path.rstrip('/') + '/'
    kind = parse_qs(parsed.query).get('kind_code', [''])[0]
    expected_kind = store_kind_code(store)
    if path.endswith('/rack_info_kt/') and kind == expected_kind:
        return 'list'
    if kind in ('', expected_kind) and ('/standlist_slot/' in path or '/standgraph/' in path):
        return 'capture'
    return 'store_page'


COOKIE_REASON = 'Cookieの案内の画面です。'


def cookie_page(url):
    """サイトのCookieの案内の画面か。押すところが無く、店の入口から開き直すと進む（12/7〜27 に18回。開き直した窓は全部続いた）。
    対象外のページのうち、この画面だけは自動の再開（meruhen_resume.py）の対象にする。"""
    parsed = urlparse(url or '')
    return (parsed.path.rstrip('/').endswith('/cookies_permission')
            and parsed.hostname in {store_host(store) for store in BROWSER_URLS})


def check_page_message(url):
    """サイトの確認の画面で、利用者にしてもらうこと。決まった文の無い画面は None（2026-12-24 利用者の了解）。
    規約の画面は「機種一覧へ進めませんでした」としか出ず（12/7〜24 に21回）、何を押せばよいか分からなかった。Cookieの案内は、
    押すところが見当たらない（12/22 の記録）のに「済ませてください」と出ていた。"""
    path = urlparse(url or '').path.rstrip('/')
    if path.endswith('/protection_redirect'):
        return ('利用規約の画面です。窓を選んで「同意する」を押し、右下に出る「私はロボットではありません」を済ませてください'
                '（機種一覧が出たら続けます）。')
    if path.endswith('/cookies_permission'):
        return COOKIE_REASON + 'このまま進まないときは、この窓を閉じて、もう一度開いてください。'
    return None


def flash_taskbar(title, on, pid=None):
    """この処理の窓（題名が title で始まるもの）のタスクバーのボタンを点滅させる／止める（2026-11-28 利用者
    「タスクバー点滅させて」。人間認証待ちに気づけるように）。FlashWindowEx の FLASHW_TRAY|FLASHW_TIMERNOFG は、
    利用者がその窓を選ぶまで点滅し続け、窓を前に出さない（操作中の窓からフォーカスを奪わない）。Windows 以外では何もしない。"""
    import sys
    if sys.platform != 'win32':
        return False
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    pid = os.getpid() if pid is None else pid
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            text = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, text, length + 1)
            if text.value.startswith(title):
                found.append(hwnd)
        return True
    user32.EnumWindows(each, 0)

    class FLASHWINFO(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.UINT), ('hwnd', wintypes.HWND), ('dwFlags', wintypes.DWORD),
                    ('uCount', wintypes.UINT), ('dwTimeout', wintypes.DWORD)]
    FLASHW_STOP, FLASHW_TRAY, FLASHW_TIMERNOFG = 0, 2, 12
    for hwnd in found:
        info = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, (FLASHW_TRAY | FLASHW_TIMERNOFG) if on else FLASHW_STOP, 0, 0)
        user32.FlashWindowEx(ctypes.byref(info))
    return bool(found)


class BulkStart:
    """一括取り込みの窓の段取り（取り込み窓の見張りのスレッドから step() を呼ぶ）。

    固定の座標・時間待ちのクリックはしない。毎回、店・ページの種類・確認画面の有無・自動取り込みの状態を
    見て、必要な1手だけを行う。機種一覧が表示されたら、親画面が決めた営業日と向きで「上から／下から取り込む」と
    同じ set_auto_capture を呼ぶ。確認画面（人間認証）ではその窓だけ待ち、利用者が済ませて店の画面に戻ったら、
    押し直さずに続ける。窓は前面に出さない（操作中の窓からフォーカスを奪わない）。
    """

    # することが無い間のページの確かめ（get_current_url・evaluate_js）の間隔（2026-11-30）。見張りは0.1〜0.35秒ごとに
    # 回り、そのたびにページへ問い合わせていた（窓6枚で1秒に約60回）。保存・移動・取り込みの時刻が来たら、その回に
    # 必ず確かめてから動くので、人間認証の見落としは増えない。認証待ちの表示・点滅の切り替えが最大1秒遅れるだけ。
    IDLE_CHECK_SECONDS = 1.0

    def __init__(self, store, day, direction, status_path, seconds=3.5, clock=monotonic, peers=()):
        if store not in BULK_STORE_LABELS or direction not in BULK_DIRECTION_LABELS:
            raise ValueError('一括取り込みの店・向きが不正です。')
        date.fromisoformat(day)
        self.store, self.day, self.direction, self.seconds = store, day, direction, seconds
        self.status_path = Path(status_path)
        self._peers = peers
        self.started = False
        self.state = None
        self._written_status = None
        self._may_open_list = True
        self._kind_retries = 0      # 覚えた区分が古いとき（一覧が空）に店のトップから開き直した回数（レビュー#5）
        self._list_navigation = None
        self._clock = clock
        self._checked_at = None
        # 人間認証待ちになったらタスクバーを点滅させ、抜けたら止める（run_session が窓の題名で設定する）
        self.flash = None
        # 状態の移り変わりを記録する note(kind, **data)（run_session が meruhen-browser.log へつなぐ、2026-12-06）
        self.note = None
        self._written_at = None
        self._closed_at = None
        self._sao = False   # スロットは完了し、続けてSAOを取っている
        self.person = False   # いまのページは、人が確認を済ませるのを待っている（自動では読み込み直さない）
        self.gave_up = False  # 自動の再開をやめて止まっている（人を待つので、認証待ちと同じように知らせる）
        self._calling = False
        self._write_lock = threading.Lock()

    @property
    def last_message(self):
        return self._written_status[1] if self._written_status else ''

    def report(self, state, message='', checked_cutoff=None, checked_list=None, where=None):
        """where：認証待ちに入ったページのURL（記録に場所だけ残す）。"""
        previous, previous_message = self.state, self.last_message
        self.state = state
        calling = state == 'auth' or (state == 'stopped' and self.gave_up)
        if calling != self._calling:
            self._calling = calling
            try:
                if self.flash is not None:
                    self.flash(calling)
            except Exception as error:  # noqa: BLE001 - 点滅は知らせだけ。失敗しても取り込みは続ける
                error_log.record(self.status_path.parent.parent, 'meruhen.bulk.flash', error)
        if self.note is not None and (state != previous or (state == 'auth' and message != previous_message)):
            try:
                self.note('state', state=state, message=str(message)[:160],
                          **({'href': where, 'place': page_place(where)} if where else {}))
            except Exception:  # noqa: BLE001 - 記録できなくても取り込みは続ける
                pass
        written = (state, message, checked_cutoff, checked_list)
        if written == self._written_status:
            return True
        return self._write(written)

    def _write(self, written, at=None):
        state, message, checked_cutoff, checked_list = written
        at = at or datetime.now().astimezone().isoformat(timespec='seconds')
        with self._write_lock:
            try:
                with atomic_writer(self.status_path) as out:
                    # diagnostics：この版から closed_at（窓が自分で閉じた時刻）を書く。印の無い古い窓と見分ける。
                    json.dump({'state': state, 'label': BULK_STATE_LABELS[state], 'message': message,
                               'store': self.store, 'direction': self.direction, 'day': self.day, 'pid': os.getpid(),
                               'at': at, 'checked_cutoff': checked_cutoff, 'checked_list': checked_list,
                               'diagnostics': 1, 'closed_at': self._closed_at, 'sao': self._sao,
                               'gave_up': self.gave_up}, out, ensure_ascii=False)
            except OSError as error:
                error_log.record(self.status_path.parent.parent, 'meruhen.bulk.status', error)
                return False
            self._written_status, self._written_at = written, at
            return True

    def mark_sao(self):
        """スロットの完了（同じ店の窓が使う照合の証拠を含む）はそのまま、続けてSAOを取っている印だけを足す。"""
        self._sao = True
        return self._write(self._written_status, at=self._written_at)

    def mark_closed(self):
        """窓が自分で閉じた印を状態のファイルに足す（完了・×・中断のどれでも。2026-12-06）。印の無いまま窓の
        プロセスが消えたら、親画面は「予期せず終了」と出す。状態・文・時刻（at）は最後に書いたままにする。"""
        self._closed_at = datetime.now().astimezone().isoformat(timespec='seconds')
        written = self._written_status or (self.state if self.state in BULK_STATE_LABELS else 'preparing', '',
                                           None, None)
        return self._write(written, at=self._written_at)

    def _empty_kind_list(self, window):
        """区分の値が窓ごとに違う店で、覚えた区分の一覧が空（サイトの「公開中の台データ情報はありません」）か。"""
        return window.evaluate_js("(document.body && document.body.innerText || '')"
                                  ".includes('公開中の台データ情報はありません')") is True

    def _reopen_kind(self, window, url):
        """覚えた区分を忘れて、店のトップから区分を押し直す。1窓で KIND_RETRY_LIMIT 回まで（2026-12-11 利用者「#5は3回で
        いいよ」。1回でサイトへのアクセスが2ページ増える）。超えたら利用者に区分を押してもらう待ちにする。"""
        if self._kind_retries >= KIND_RETRY_LIMIT:
            return self._wait_for_auth(f'{BULK_STORE_LABELS[self.store]}の機種一覧が空のままです（開き直しは'
                                       f'{KIND_RETRY_LIMIT}回まで）。店のトップで対象の区分を押し、機種一覧を開いてください。', url)
        self._kind_retries += 1
        forget_kind_code(self.store)
        self._may_open_list = True
        self.report('preparing', '機種一覧が空のため、店のトップから開き直しています'
                                 f'（{self._kind_retries}/{KIND_RETRY_LIMIT}回目）')
        window.load_url(BROWSER_URLS[self.store])
        return False

    def _wait_for_auth(self, message, url=None):
        self._may_open_list = False
        self.person = True
        self.report('auth', message, where=url)
        return False

    def _wait_for_resume(self, bridge, reason, message, url):
        """人が押すものの無い止まり方（2026-12-27）。1分後に入口から開き直すのを待ち、使い切ったら今までどおり人を待つ。
        reason は止まった理由、message は人への案内。"""
        plan = bridge._stopped(reason)
        if plan is None:
            return self._wait_for_auth(message, url)
        self._may_open_list = False
        self.report('stopped', plan, where=url)
        return False

    def reopened(self, entrance, message):
        """止まったページを読み込み直した（_Bridge._resume_now）。入口からやり直すときは、機種一覧をもう一度開いてよい。"""
        if entrance:
            self._may_open_list, self._list_navigation = True, None
        self.report('running' if self.started else 'preparing', message)

    def _waiting_for_check(self, window):
        """いまのページの待ちの理由（無ければ None）。取り込みカードの判定の部品がまだ入っていないページ
        （読み込み直した直後など）は、確認画面かどうか分からないので 'unknown' を返す（2026-11-28、模擬ページの
        試験で、自分で読み込み直す確認画面の直後に「待ちなし」と取り違えて機種一覧へ進んでいた）。"""
        try:
            reason = window.evaluate_js('window.__databaseAutoWaitReason ? '
                                        '(window.__databaseAutoWaitReason() || {ok: true}) : {missing: true}')
        except Exception:  # noqa: BLE001 - 読めないページは次の回に見直す
            return 'unknown'
        if not isinstance(reason, dict) or reason.get('missing'):
            return 'unknown'
        return reason.get('error') or None

    def quiet(self, bridge):
        """いまはページを確かめなくてよいか（True なら、この回は step も保存・移動・取り込みもしない）。
        認証待ちではページ確認も完了通知の読み取りも毎秒1回まで。保存・移動は認証後に再開する。
        取り込み中・停止中は、保存の知らせ・移動の予定・次の取り込みの時刻があればすぐ確かめる。"""
        if self._checked_at is None or self.state not in ('running', 'auth', 'stopped'):
            return False
        if bridge._completed or (bridge._connection.failure and self.state != 'stopped'):
            return False
        if self.state != 'auth' and (bridge._pending_advance is not None or bridge._signal_path.exists()
                                     or (self.state == 'running' and bridge._auto.is_due())):
            return False
        return self._clock() - self._checked_at < self.IDLE_CHECK_SECONDS

    def _finish_from_peer(self, bridge):
        """同じ一括起動の同じ店で、表・グラフの完了を実際に確認した窓の知らせを使う。"""
        own_id = self.status_path.stem
        registry = BulkRegistry(self.status_path.parent)
        peers = registry.peer_ids(own_id) if registry.path.exists() else self._peers
        partial = {}
        for peer_id in dict.fromkeys(peers):
            report = read_bulk_status(self.status_path.parent.parent, peer_id) or {}
            cutoff = report.get('checked_cutoff')
            if (report.get('state') == 'done' and report.get('store') == self.store and report.get('day') == self.day
                    and type(cutoff) in (int, float)):
                message = report.get('message')
                if not isinstance(message, str) or not message:
                    continue
                checked = report.get('checked_list')
                if checked is not None:
                    # 2窓がそれぞれ最新の全機種一覧を照合し、空だったリンクも同じと確認したときだけ使う。
                    if not isinstance(checked, dict):
                        continue
                    machines, empty = checked.get('machines'), checked.get('without_racks')
                    links = checked.get('empty_links', [])
                    if not (isinstance(machines, list) and isinstance(empty, list) and empty
                            and all(isinstance(name, str) and name for name in machines + empty)
                            and isinstance(links, list) and all(isinstance(link, str) and link for link in links)
                            and set(empty) < set(machines)):
                        continue
                    key = (frozenset(machines), frozenset(empty), frozenset(links))
                    first = partial.setdefault(key, (peer_id, cutoff))
                    if first[0] == peer_id:
                        continue
                    cutoff = min(cutoff, first[1])
                    message += ' 2窓で台情報がない機種を確認しました。'
                if bridge._accept_peer_completion(self.day, cutoff, message, self.started and not self.gave_up):
                    return True
        return False

    def step(self, bridge, window):
        """自動取り込みの処理を進めてよいページであれば True。"""
        self._checked_at = self._clock()
        self.person, self.gave_up = False, bridge._gave_up is not None
        if bridge._completed:
            return bridge._pending_advance is not None or bridge._signal_path.exists()
        if self.gave_up:
            if self._finish_from_peer(bridge):
                return False  # 自動の再開をやめた窓も、同じ店のほかの窓が全部そろえたら閉じる
            if self.state == 'preparing':
                self.report('stopped', bridge._gave_up)  # 始める前にあきらめた。親画面が「準備中」のまま待ち続けないように
        if bridge._connection.failure:
            self.report('stopped', bridge._gave_up or bridge._told(bridge._connection.failure['message']))
            return False
        state = bridge.get_auto_capture()
        if self.started and not state['enabled']:
            self.report('stopped', bridge._gave_up or '自動取り込みが止まりました。')
            # 対象ページで手動保存を行ったときは、停止中も保存通知を受け取る。
            return (bridge._overlay_ready.is_set()
                    and page_kind(window.get_current_url(), self.store) in ('list', 'capture')
                    and not self._waiting_for_check(window))

        # ページの読み込みが止まっていても、保存を伴わない完了通知は受け取れる。
        if self._finish_from_peer(bridge):
            return False
        # ブラウザの表示部分が落ちたページは、何をしても進まない（それまでは最後の表示のまま黙って止まっていた。
        # 2026-12-06）。次にページを開いたら（移動が始まったら）消える。
        failure = getattr(bridge, '_browser_failure', None)
        if failure is not None:
            self.report('stopped', bridge._told(failure))
            return False

        url = window.get_current_url()
        if not url or url == 'about:blank':
            return False  # 起動時の空白ページは入口の移動枠を消費しない
        kind = page_kind(url, self.store)
        if kind == 'outside':
            if cookie_page(url):
                return self._wait_for_resume(bridge, COOKIE_REASON, check_page_message(url), url)
            return self._wait_for_auth(check_page_message(url) or f'認証・確認の画面です［{page_place(url)}］。'
                                       '窓を選んで済ませてください（済んだら続けます）。', url)
        if not bridge._overlay_ready.is_set():
            plan = bridge._told(None)
            if plan is not None:
                self.report('running' if self.started else 'preparing', plan)
            elif self.state == 'running' and state['message'] == '保存処理中・完了待ち' and not any(
                    child.poll() is None for child in bridge._children):
                self.report('running', '保存処理は終了しました。画面の読み込み・操作準備を待っています。')
            return False  # 認証後や自動移動後の読み込み中も、直前の表示を保つ

        check_page = check_page_message(url)
        if check_page:
            return self._wait_for_auth(check_page, url)
        waiting = self._waiting_for_check(window)
        if waiting and '確認画面' in waiting:
            return self._wait_for_auth('人間認証の画面です。窓を選んで済ませてください（済んだら続けます）。', url)
        if kind not in ('list', 'capture'):
            if self._may_open_list and same_page_url(url, BROWSER_URLS[self.store]):
                if not waiting:
                    self._may_open_list = False  # リダイレクトで文書が替わっても1窓につき1回
                    self._list_navigation = (bridge._documents, monotonic() + 3)
                    self.report('preparing', '機種一覧（1000円46枚スロット／ハイスロ）を開いています')
                    list_page = machine_list_page(self.store)
                    if list_page is not None:
                        window.load_url(list_page)
                    elif window.evaluate_js('!!(window.__databaseOpenKind && window.__databaseOpenKind())') is not True:
                        missing = '店のトップに「1000円46枚スロット」が見つかりません。'
                        return self._wait_for_resume(
                            bridge, missing, missing + 'この店の1000円46枚スロットの機種一覧を開いてください。', url)
                return False
            if self._list_navigation is not None:
                document, deadline = self._list_navigation
                if document == bridge._documents and monotonic() < deadline:
                    return False  # 移動直後に元の文書がまだ見えている
            missed = '機種一覧へ進めませんでした。'
            advice = missed + '必要な確認を済ませ、この店の機種一覧を開いてください。'
            if kind == 'other_store':
                return self._wait_for_auth(advice, url)  # 利用者が別の店を開いた。自動では戻さない
            return self._wait_for_resume(bridge, missed, advice, url)

        self._may_open_list = False
        self._list_navigation = None
        if waiting:
            return False
        if not self.started or self.state == 'auth':
            probe = window.evaluate_js('window.__databaseAutoProbe && window.__databaseAutoProbe()')
            expected = ('machines',) if kind == 'list' else ('table', 'graph', 'no_racks', 'table_only_return', 'graph_missing')
            if not isinstance(probe, dict) or probe.get('kind') not in expected:
                if kind == 'list' and dynamic_kind_store(self.store) and self._empty_kind_list(window):
                    return self._reopen_kind(window, url)
                if self.state != 'auth' and not self.gave_up:
                    self.report('preparing', '取り込み対象のページの表示待ち')
                return False
        elif kind == 'list' and dynamic_kind_store(self.store) and self._empty_kind_list(window):
            # 取り込みを始めたあとに、覚えた区分の一覧が空になったときも開き直す（2026-12-11 レビュー#5。前は始める前しか
            # 見ず、取り込みが「機種一覧の読み込み待ち」のまま止まった）。取り込む日・向きはそのまま続ける。
            return self._reopen_kind(window, url)

        if not self.started:
            try:
                state = bridge.set_auto_capture(True, self.seconds, self.day, self.direction)
            except ValueError as error:
                self.report('stopped', str(error))
                return False
            bridge._render_auto()
            if not state['enabled']:
                self.report('stopped', state.get('message') or '自動取り込みを始められませんでした。')
                return False
            self.started = True
        self.report('running', state['message'])
        return True


def parse_session_args(args):
    """取り込み窓の引数：DB・レポート・窓ID（位置）と、一括取り込みの --store / --day / --direction / --slot。"""
    positional, options = [], {}
    names = {'--store', '--day', '--direction', '--slot', '--peers'}
    i = 0
    while i < len(args):
        if args[i] in names:
            if i + 1 >= len(args):
                raise ValueError(f'{args[i]} の値がありません。')
            options[args[i][2:]] = args[i + 1]
            i += 2
        else:
            positional.append(args[i])
            i += 1
    store = options.get('store')
    if store is not None and store not in BROWSER_URLS:
        raise ValueError('店の指定が不正です。')
    bulk = None
    if 'day' in options or 'direction' in options:
        if store is None or 'day' not in options or options.get('direction') not in BULK_DIRECTION_LABELS:
            raise ValueError('一括取り込みには店・日・向きがすべて必要です。')
        date.fromisoformat(options['day'])
        bulk = {'day': options['day'], 'direction': options['direction']}
    if 'peers' in options:
        peers = tuple(options['peers'].split(','))
        own_id = positional[2] if len(positional) > 2 else None
        if bulk is None or len(peers) != 2 or len(set(peers)) != 2 or own_id in peers or not all(
                peer == clean_window_id(peer) for peer in peers):
            raise ValueError('一括取り込みの関連窓IDが不正です。')
        bulk['peers'] = peers
    slot = int(options.get('slot', 0))
    return positional, store, bulk, slot


# グラフの欄が無い台が何台続いたら「表だけ」に切り替えるか（skip_missing_graph）。
GRAPHLESS_LIMIT = 2
GRAPHLESS_LIMIT_WITH_GRAPHS = 10


def no_racks_notice(day, machine):
    """台情報が無い機種を飛ばすときの案内。Android版 `noRacksNotice` と同じ文。"""
    month_day = f'{int(day[5:7])}/{int(day[8:10])}'
    return (f'{month_day}の{machine}は、サイトに台情報がありません（該当する台情報が見つかりませんでした）。'
            'この日は飛ばして、次の機種へ進みます。')


def _next_step(store, day, machine, location, current_rack=None, rack_scope=None, graphless=()):
    """What to do after a save / on "次の未取り込み台へ": one place decides.

    kind: 'next' (jump to the next linked rack without a graph),
    'machine_done' (everything on this machine is graphed -> back to the
    machine list), 'machine_done_unlinked' (linkless racks remain visibly
    ungraphed, but cannot be opened), or 'no_rows'.
    """
    all_rows = store.rows(day, machine, location)
    scope = _clean_rack_scope(rack_scope)
    out_of_scope_racks = []
    if scope is not None:
        scope_set = set(scope)
        out_of_scope_racks = sorted(int(r['rack']) for r in all_rows
                                    if int(r['rack']) not in scope_set and not graph_done(r))
        rows = [r for r in all_rows if int(r['rack']) in scope_set]
    else:
        rows = all_rows
    unlinked_racks = sorted(int(r['rack']) for r in rows
                            if not graph_done(r) and not r.get('detail_url'))
    graphless_racks = sorted(int(r['rack']) for r in rows
                             if not graph_done(r) and r.get('detail_url') and int(r['rack']) in graphless)
    target, remaining, total = _find_next_ungraphed(
        store, day, machine, location, current_rack, rack_scope=scope, graphless=graphless)
    if total == 0:
        return dict(kind='no_rows', url=None,
                    text='この機種・日付の一覧をまだ取り込んでいません。先に一覧を取り込んでください。')
    if target is None:
        if unlinked_racks or out_of_scope_racks or graphless_racks:
            skipped = []
            if graphless_racks:
                skipped.append(f'サイトにグラフが無い{_rack_list_text(graphless_racks)}')
            if out_of_scope_racks:
                skipped.append(f'現在の一覧にない{_rack_list_text(out_of_scope_racks)}')
            if unlinked_racks:
                skipped.append(f'個別リンクがない{_rack_list_text(unlinked_racks)}')
            return dict(kind='machine_done_unlinked',
                        url=machine_list_url(location, day, after=machine),
                        unlinked_racks=unlinked_racks,
                        out_of_scope_racks=out_of_scope_racks,
                        graphless_racks=graphless_racks,
                        text=f'{"と".join(skipped)}はグラフ未取得のまま残し、次の機種へ進みます。')
        return dict(kind='machine_done', url=machine_list_url(location, day, after=machine),
                    text='この機種はすべて取り込み済みです。機種一覧へ移動します。')
    rack = int(target['rack'])
    url = target.get('detail_url')
    skipped = []
    if out_of_scope_racks:
        skipped.append(f'現在の一覧にない{_rack_list_text(out_of_scope_racks)}')
    if unlinked_racks:
        skipped.append(f'個別リンクがない{_rack_list_text(unlinked_racks)}')
    linkless = f'{"と".join(skipped)}はグラフ未取得のまま残します。' if skipped else ''
    return dict(kind='next', url=url, rack=rack, remaining=remaining,
                unlinked_racks=unlinked_racks,
                out_of_scope_racks=out_of_scope_racks,
                text=f'{linkless}次：{rack}番台（取得可能な残り{remaining}台）')


def _rack_list_text(racks):
    """Format rack numbers in a compact Japanese status message."""
    return '・'.join(f'{int(rack)}番台' for rack in racks)


# 読み取った内容を保存用のプロセスへ渡す一時ファイル（database-import-<32桁>.json）。
# 使い終わっても消していなかったため、2026-10-17に約9,700件（82MB）溜まっていた。
# 不具合の調査に使えるよう新しいものだけ残し、それより古いものは送るたびに消す。
IMPORT_PAYLOAD_KEEP = 500
IMPORT_PAYLOAD_NAME = re.compile(r'database-import-[0-9a-f]{32}\.json')


def prune_import_payloads(folder, keep=IMPORT_PAYLOAD_KEEP, protect=None):
    """Delete all but the newest ``keep`` payload files in ``folder``; return how many.

    ``protect`` (the file just written for the save process) always stays and
    counts toward ``keep``, even when several files share one modification time.
    """
    files = []
    for path in Path(folder).glob('database-import-*.json'):
        if not IMPORT_PAYLOAD_NAME.fullmatch(path.name) or path == protect:
            continue
        try:
            files.append((path.stat().st_mtime, path))
        except OSError:
            continue
    files.sort(key=lambda item: item[0], reverse=True)
    removed = 0
    for _mtime, path in files[max(0, keep - (protect is not None)):]:
        try:
            path.unlink()
            removed += 1
        except OSError:
            pass
    return removed


def _advance_signal_path():
    import os
    import tempfile
    return Path(os.environ.get('DATABASE_ADVANCE_SIGNAL') or
                str(Path(tempfile.gettempdir()) / 'database-browser-advance-signal.json'))


def _write_advance_signal(message, next_url=None, rack_scope=None, rack_scope_identity=None, finished=False, failed=False):
    """Hand a status message (and optionally a URL to move on to) from the
    confirmation subprocess back to the main browser process -- the two are
    separate OS processes, so a small well-known file is the handoff, the
    same pattern ``_Bridge._spawn`` already uses in the other direction.
    """
    payload = dict(message=message, next_url=next_url)
    if finished:
        payload['finished'] = True   # 取り込む日がもう無い（SAO）。自動取り込みを止めて窓を閉じる
    if failed:
        payload['failed'] = True     # 保存できなかった。窓が1分後に同じページから再開する（meruhen_resume.py）
    if rack_scope is not None:
        payload['rack_scope'] = _clean_rack_scope(rack_scope)
        if isinstance(rack_scope_identity, dict):
            payload['rack_scope_identity'] = rack_scope_identity
    payload = json.dumps(payload, ensure_ascii=False)
    _advance_signal_path().write_text(payload, encoding='utf-8')


def _bring_to_front(window):
    """Force a Tk window to the OS foreground.

    Windows leaves a window opened by a background subprocess behind the
    browser instead of focusing it, which silently breaks both mouse clicks
    (until the user notices and clicks it themselves) and the Enter/Esc
    shortcuts on the confirmation dialog. ``-topmost`` toggled briefly is the
    standard Tk workaround for Windows' focus-stealing prevention.
    """
    try:
        window.lift()
        window.attributes('-topmost', True)
        window.after(200, lambda: window.attributes('-topmost', False))
        window.focus_force()
    except Exception:  # noqa: BLE001 -- best-effort; never block on this.
        pass


# 取り込みブラウザの窓とオーバーレイの配置。最初は利用者が整えた配置
# （2026-09-28 に画面から読み取った値。1920×1080・表示倍率100%）で開き、
# 動かしたり大きさを変えたりしたら、次に開くときもその配置にする。
# 窓の値は pywebview の論理ピクセル（枠を含む外側）、オーバーレイの値は
# ページ内の表示座標と倍率。
DEFAULT_BROWSER_LAYOUT = {
    'window': {'x': 1231, 'y': 481, 'width': 573, 'height': 495},
    'overlay': {'left': 213, 'top': 84, 'scale': 1.6},
}
BROWSER_LAYOUT_FILE = 'browser_layout.json'
_WINDOW_MIN_SIZE = (200, 100)   # pywebview の min_size と同じ
_OVERLAY_SCALE_RANGE = (0.7, 2.0)  # オーバーレイの SIZE_MIN / SIZE_MAX と同じ


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value


def clean_window_layout(value):
    """A saved window rect, or None when it is missing or unusable.

    A minimized window reports a position like (-32000, -32000); that and
    anything smaller than the window's minimum size is thrown away.
    """
    if not isinstance(value, dict) or not all(_number(value.get(k)) for k in ('x', 'y', 'width', 'height')):
        return None
    x, y, width, height = (int(round(value[k])) for k in ('x', 'y', 'width', 'height'))
    if x <= -10000 or y <= -10000 or width < _WINDOW_MIN_SIZE[0] or height < _WINDOW_MIN_SIZE[1]:
        return None
    return {'x': x, 'y': y, 'width': width, 'height': height}


def clean_overlay_layout(value):
    if not isinstance(value, dict) or not all(_number(value.get(k)) for k in ('left', 'top', 'scale')):
        return None
    low, high = _OVERLAY_SCALE_RANGE
    if not low <= value['scale'] <= high:
        return None
    return {'left': max(0.0, float(value['left'])), 'top': max(0.0, float(value['top'])),
            'scale': float(value['scale'])}


def window_visible_on(window, screen):
    """True if the window's title bar is on the screen enough to grab it.

    ``screen`` is (x, y, width, height) of the whole desktop, or None when
    it is unknown (then the saved position is trusted). Guards against a
    position saved on a monitor that is no longer attached.
    """
    if screen is None:
        return True
    sx, sy, sw, sh = screen
    overlap_w = min(window['x'] + window['width'], sx + sw) - max(window['x'], sx)
    overlap_h = min(window['y'] + 40, sy + sh) - max(window['y'], sy)
    return overlap_w >= 100 and overlap_h >= 30


def _desktop_rect():
    """The whole Windows desktop (all monitors), or None off Windows."""
    try:
        import ctypes
        metrics = ctypes.windll.user32.GetSystemMetrics
        rect = tuple(metrics(i) for i in (76, 77, 78, 79))  # SM_[XY]VIRTUALSCREEN, SM_C[XY]VIRTUALSCREEN
    except Exception:  # noqa: BLE001 - not Windows, or the call is unavailable
        return None
    return rect if rect[2] > 0 and rect[3] > 0 else None


def load_browser_layout(folder, screen=None):
    """The layout to open with: what was saved last time, else the default.

    Each half (window / overlay) falls back to the default on its own, and a
    window that would open off every screen falls back to the plain 1280×900
    centered window the browser used before (``x``/``y`` of None).
    """
    try:
        saved = json.loads((Path(folder) / BROWSER_LAYOUT_FILE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    window = clean_window_layout(saved.get('window')) or dict(DEFAULT_BROWSER_LAYOUT['window'])
    if not window_visible_on(window, screen):
        window = {'x': None, 'y': None, 'width': 1280, 'height': 900}
    overlay = clean_overlay_layout(saved.get('overlay')) or dict(DEFAULT_BROWSER_LAYOUT['overlay'])
    return {'window': window, 'overlay': overlay}


def save_browser_layout(folder, layout):
    """Write the layout atomically. A failure only loses the remembered layout."""
    path = Path(folder) / BROWSER_LAYOUT_FILE
    temporary = path.with_name(path.name + '.tmp')
    try:
        temporary.write_text(json.dumps(layout, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(path)
        return True
    except OSError:
        return False


class _Bridge:
    """Exposed to the page as ``window.pywebview.api``.

    Runs on pywebview's own thread(s). It never touches Tkinter itself --
    a Tk toplevel created on a background thread while pywebview's native
    WebView2 loop owns the main thread was found to open but never actually
    become visible/interactive (confirmed on a real machine: the process
    logged "received a 'table' submission." and then hung forever on that
    one dialog, silently swallowing every later click). Each submission is
    instead handed to a brand-new, ordinary process -- the same proven
    Tkinter-as-sole-GUI setup ``app.py`` itself already uses -- so the
    browser stays free to keep accepting the next click immediately.
    """

    def __init__(self, db_path, reports_folder, script_path, layout=None, start_url=DEFAULT_START):
        # pywebview recursively inspects public attributes to build its JS API.
        # A public Window reaches WinForms native properties and can deadlock
        # API injection. Keep all internal state out of that traversal.
        self._db_path = str(db_path)
        self._reports_folder = str(reports_folder)
        self._script_path = str(script_path)
        self._window = None  # set once the window exists (for the real URL)
        # 窓の最初の店の入口。一括取り込みの幸町の窓は幸町の入口から開く（2026-11-28）。対象外のページから戻る先にも使う。
        self._start_url = start_url
        # 読み込みを終えたページの数。一括取り込みが「同じページで移動を2回出さない」ために見る。
        self._documents = 0
        self._connection = BrowserConnection(start_url, page_allowed=is_allowed_url, same_response=lambda a, b: same_page_url(a.split('#')[0], b.split('#')[0]))
        self._children = []  # review windows still open when the browser closes
        self._saves_started = 0  # この窓で起こした保存の処理の数（_children は終わったものを捨てるので別に数える）
        self._submit_lock = threading.Lock()
        self._retrying = False
        self._auto = AutoCapture()
        # 日付指定取り込み：取り込む営業日（None＝サイトの表示どおり）と、機種を数える向き
        # （top＝一覧の上から、bottom＝下から）。起動のたびに戻る。
        self._target_day = None
        self._direction = 'top'
        self._tables_only = False
        self._tables_only_auto = False  # サイトにグラフが無く、自動で表だけに切り替えたか
        self._graphless = set()         # グラフの欄が無かった台（店・日・台番号）
        self._graphless_run = set()     # そのうち、最後にグラフを読めてから続いている分
        # 今回の取り込みを始めた時刻。その日の機種の表をこれより前に取ったきりなら取り直す
        # （昼に取った機種を、夜の取り込みで「済み」として飛ばさない。2026-10-04）。
        # 画面を開いたとき・自動取り込みをONにしたときに決める。
        self._fresh_since = datetime.now().astimezone()
        self._overlay_ready = threading.Event()
        # WebView2 の部品が落ちてページが使えなくなったときの文（None＝無事）。次の移動の開始で消す（2026-12-06）。
        self._browser_failure = None
        # 止まったときの自動の再開（meruhen_resume.py、2026-12-27 利用者「1分後に再開、3回までにして」）。
        self._resume = meruhen_resume.Resume()
        self._starting = False      # 一括・SAOだけの窓が、自動取り込みを始める前か（始める前に止まっても再開する）
        self._gave_up = None        # 自動の再開をやめた理由の文
        self._gave_up_on = None     # そのもとになった、ページを開けなかった失敗（_connection.failure）
        self._refused = None        # いまのページのデータの通信を、サイトが断った番号（429）
        self._browser_gone = False  # ブラウザごと落ちた（読み込み直せない）
        self._left_at = None        # 対象外のページから入口へ戻した時刻
        self._slot_day = None       # いま取り込んでいるスロットの営業日（機種一覧から残りを探し直すとき）
        self._advance_page = None   # 保存に出したページ
        self._on_reopen = None      # 一括の窓の段取り（BulkStart.reopened）
        self._auto_display = None
        self._manual_continuation = True
        # 台帳への書き込みに失敗しても、自分の窓は先へ進める。
        self._empty_tables = {}
        self._bulk = False   # スロットの一括取り込みの窓か（run_session が決める）
        self._reread = None  # 表の読み直しの窓だけ：（営業日, これより前に取った表は読み直す時刻）。table_reread.py
        self._reread_list = None   # その窓で最初に読んだ機種一覧（次の表へ、一覧に戻らず進むため）
        self._finish_note = None   # 自動で閉じるときの知らせに足す文を作る関数（表の読み直しの窓だけ）
        # 自動取り込みが機種一覧で「未取り込みなし」になったときの文。窓はこれを見て閉じる（close_when_finished）。
        self._completed = None
        self._completion_coverage = None
        # この窓の自動取り込みがスロットの残り0を確かめた店（別窓の完了を受け取ったときは None のまま）と、続けて取っているSAO。
        self._slots_done = None
        self._follow = None
        self._note = lambda kind, **data: None  # 窓の動きの記録（meruhen-browser.log）。run_session が決める
        self._flash = lambda on: None  # タスクバーの点滅。run_session が窓の題名で決める
        self._person = ''              # 人を待っている理由の文（待っていなければ空）
        self._person_at = 0.0          # 次に人を待つ画面かを確かめる時刻
        self._advance_generation = None
        self._auto_session = 0
        self._advance_session = None
        self._advance_url = None
        self._advance_key = None
        self._saved_advances = {}
        self._pending_advance = None
        import tempfile
        import uuid
        self._signal_path = Path(tempfile.gettempdir()) / f'database-advance-{uuid.uuid4().hex}.json'
        self._layout_folder = Path(db_path).parent
        self._shared_empty_tables = EmptyMachineTables(self._layout_folder / BULK_FOLDER)
        self._layout = layout or {'window': dict(DEFAULT_BROWSER_LAYOUT['window']),
                                  'overlay': dict(DEFAULT_BROWSER_LAYOUT['overlay'])}

    def get_auto_capture(self):
        state = self._auto.state()
        plan = self._resume.plan() if self._wanted() else ''
        if plan:   # 止まっている。理由と、自動で再開する予定を出す
            state['message'] = f'{self._resume.reason or state["message"]}　{plan}'
        return dict(state, manual_continuation=self._manual_continuation,
                    target_day=self._target_day, direction=self._direction, days=recent_days(),
                    tables_only=self._tables_only)

    def set_tables_only(self, enabled):
        """この取り込み窓だけの設定。保存・自動取り込み中は切り替えない。"""
        if not isinstance(enabled, bool):
            raise ValueError('表だけ取り込む設定が不正です。')
        with self._auto._lock, self._submit_lock:
            if self._auto.state()['enabled'] or any(c.poll() is None for c in self._children):
                raise ValueError('自動取り込みをOFFにし、保存の完了後に切り替えてください。')
            self._signal_path.unlink(missing_ok=True)
            self._tables_only = enabled
            self._tables_only_auto = False
            self._graphless.clear()
            self._graphless_run.clear()
            self._pending_advance = None
            self._auto.loaded()
            return self.get_auto_capture()

    def open_sao(self, store=sao.SAIWAICHOU):
        """その店のSAOの台一覧のURL。日をまたいで全台まで進めるよう、取り込み日は「指定なし」、表だけの設定は外す。"""
        if store not in meruhen_sao.FOLLOW_STORES:
            raise ValueError('SAOを取り込む店ではありません。')
        if self._auto.state()['enabled'] or any(c.poll() is None for c in self._children):
            raise ValueError('自動取り込みをOFFにし、保存の完了後に押してください。')
        url = meruhen_sao.open_url(Path(self._db_path).parent, store)
        if url is None:
            raise ValueError(f'{meruhen_sao.FOLLOW_STORES[store]}のSAOの台一覧の場所をまだ知りません。サイトで台一覧を開いて1回取り込んでください。')
        if self._tables_only:
            self.set_tables_only(False)
        self.set_target_day('')
        return url

    def set_target_day(self, day=None, direction=None):
        """取り込み日・向きを決める。day: None＝変えない、''＝指定なし。ONの間は変えられない。"""
        with self._auto._lock:
            if self._auto.state()['enabled']:
                raise ValueError('自動取り込みをOFFにしてから変えてください。')
            if day is not None:
                if day != '' and day not in recent_days():
                    raise ValueError('取り込み日は、直近7日の営業日から選んでください。')
                self._target_day = day or None
            if direction is not None:
                if direction not in DIRECTIONS:
                    raise ValueError('取り込みの向きが不正です。')
                self._direction = direction
            return self.get_auto_capture()

    def set_auto_capture(self, enabled, seconds=3.5, day=None, direction=None):
        with self._auto._lock:
            if enabled and self._retrying:
                return self.get_auto_capture()
            if enabled and not self._auto.state()['enabled'] and (day is not None or direction is not None):
                self.set_target_day(day, direction)
            if enabled and self._connection.failure:
                self._auto.configure(False, seconds)
                self._auto.pause(self._connection.failure['message'])
                return self.get_auto_capture()
            if enabled and not self._auto.state()['enabled']:
                self._fresh_since = datetime.now().astimezone()
                self._completed = None
                self._completion_coverage = None
                self._slots_done = None
                self._saved_advances.clear()
                self._graphless.clear()
                self._graphless_run.clear()
                self._gave_up, self._gave_up_on, self._slot_day, self._starting = None, None, None, False
                self._resume.begin()
            elif not enabled and self._auto.state()['enabled']:
                if self._gave_up is None and self._resume.plan():
                    self._note('auto_resume_cancelled', message=self.get_auto_capture()['message'][:160])
                self._resume.begin()
            self._auto.configure(enabled, seconds)
            self._auto_session += 1
            self._manual_continuation = False
            return self.get_auto_capture()

    def retry_page(self):
        if self._connection.failure and self._wanted():
            # 自動の再開を待っている間の「もう一度開く」。ONのまま、いま開き直す（3回の回数には数えない）。
            if not self._resume_now(self._resume_target(), automatic=False):
                raise ValueError('確認・保存中です。完了してから再読み込みしてください。')
            return True
        # Review children can still save a previously accepted capture.
        with self._auto._lock, self._submit_lock:
            if self._retrying or any(child.poll() is None for child in self._children):
                raise ValueError('確認・保存中です。完了してから再読み込みしてください。')
            self.set_auto_capture(False, self.get_auto_capture()['seconds'])
            self._manual_continuation = False
            self._pending_advance = None
            self._advance_generation = None
            self._signal_path.unlink(missing_ok=True)
            self._loading()
            target = retry_target(self._window, self._connection, self._start_url)
            self._connection.start(target)
            self._retrying = True
        # before_load is synchronous in pywebview: never hold AutoCapture's
        # lock while invoking the UI, or a waiting callback can deadlock.
        try:
            reopen_page(self._window, target)
        finally:
            with self._auto._lock:
                self._retrying = False
        return True

    def commit_auto_move(self, revision):
        return self._auto.run_current(revision, lambda: self._window.evaluate_js(
            'window.__databaseFinishMachine && window.__databaseFinishMachine()'))

    def _take_signal(self):
        """保存の処理からの知らせがあれば受け取る。まだ読めなければ False（次の回にもう一度読む）。"""
        if not self._signal_path.exists():
            return True
        try:
            payload = json.loads(self._signal_path.read_text(encoding='utf-8'))
            self._signal_path.unlink()
        except (OSError, ValueError):
            return False
        automatic = self._advance_generation is not None and self._advance_session == self._auto_session
        failed = payload.pop('failed', None) is True
        if failed and automatic and not (self.following() and meruhen_sao.page_rack(self._advance_url)[1] is not None):
            # 保存できなかった。1分後に同じページから再開する（続けて取っているSAOの台は、今までどおり飛ばして残りを先に取る）。
            self._stopped(payload.get('message') or '保存できませんでした。')
            return True
        if self.following():
            payload = self._follow.saved(payload, self._advance_url)
        if automatic and not failed:
            recovered = self._resume.saved(self._advance_page)
            if recovered:
                self._note('auto_recovered', count=recovered)
            if self._reread_list is not None and not self.following():
                payload['next_url'] = self._next_reread_table() or payload.get('next_url')
            if not payload.get('next_url') and payload.get('finished') is not True and self._slot_day is None:
                self._resume.rest()    # 4円パチンコの台一覧など。次のページは利用者が選ぶ
        self._pending_advance = (payload, self._advance_generation, self._advance_session, self._advance_url)
        return True

    def _next_reread_table(self):
        """表の読み直しの窓で、次に読み直す表のURL（無ければ None＝今までどおり機種一覧へ戻って、残り0を確かめて終わる）。
        1機種ごとに一覧へ戻ると、開くページが倍（約83→166ページ）になるため（2026-12-30）。"""
        try:
            found = json.loads(self._next_unimported_machine(self._reread_list))
        except Exception as error:  # noqa: BLE001 - 決められなければ、機種一覧へ戻って決める
            error_log.record(self._layout_folder, 'table_reread.next', error)
            return None
        return found.get('url') if found.get('reason') == 'table' else None

    def _go(self, generation, url):
        """取り込んだページから次のページへ移る。移れたら、止まったときに開き直すページとして覚える。"""
        moved = self._auto.run_current(generation, lambda: self._window.evaluate_js(
            'window.__databaseAutoAdvance && window.__databaseAutoAdvance(' + json.dumps(url) + ')'))
        if moved:
            self._resume.moving(url)
        return moved

    def _poll_advance(self):
        """Consume this browser's save result; defer movement behind a challenge."""
        if self._connection.failure or self._browser_failure is not None:
            return False
        if not self._take_signal():
            return True
        if self._pending_advance is None:
            return False
        payload, generation, session, source_url = self._pending_advance
        message, url = payload.get('message'), payload.get('next_url')
        if (generation is not None and session == self._auto_session and self._advance_key is not None
                and isinstance(url, str) and is_allowed_url(url)):
            # 保存が済んだ同じ内容のページへ戻されたら、保存を重ねず確定した「次へ」を再開する。
            self._saved_advances[self._advance_key] = (url, source_url)
        rack_scope = _clean_rack_scope(payload.get('rack_scope'))
        scope_identity = payload.get('rack_scope_identity')
        if rack_scope is not None and isinstance(scope_identity, dict):
            self._window.evaluate_js('window.__databaseSetRackScope && window.__databaseSetRackScope(' +
                                     json.dumps(scope_identity, ensure_ascii=False) + ',' +
                                     json.dumps(rack_scope) + ')')
        if message:
            self._window.evaluate_js("try { localStorage.setItem('database-last-status', " +
                json.dumps(message) + "); } catch (e) {}")
            self._window.evaluate_js("(() => { const s = document.getElementById('database-capture-status'); "
                "if (s) s.textContent = " + json.dumps(message) + '; })()')
            payload.pop('message', None)
        if payload.get('finished') is True and generation is not None:
            with self._auto._lock:
                state = self._auto.state()
                if state['enabled'] and self._auto_session == session:
                    text = self._follow.result(message) if self.following() else f'{message}（自動取り込みを停止しました）'
                    if self._bulk and not self.following():
                        # スロットの一括取り込みの窓でSAOを開いたとき：止めるだけ。スロットの完了とは知らせない。
                        self._auto.configure(False, state['seconds'])
                        self._auto.pause(text)
                    else:
                        # スロットと同じく窓も閉じる（2026-12-23 利用者「SAOも終わったら窓を自動で閉じるようにして」）。
                        self._complete_capture(text, state['seconds'])
        same_document = False
        if message and isinstance(url, str) and '#' in url:
            current = self._window.get_current_url() or ''
            same_document = same_page_url(current.partition('#')[0], url.partition('#')[0])
        moved = self._advance_after_save(url, generation, session, source_url)
        if moved is not None:
            self._pending_advance = None
        # 次の文書はカードを入れた時に最新件数を読む。離れる文書で非同期のDB照会を始めると、
        # 結果を返す前にコールバックが消える。同じ文書内の移動・待機・手動保存ではその場で更新する。
        if message and self._overlay_ready.is_set() and (not moved or same_document):
            self._window.evaluate_js('window.__databaseRefreshProgress && window.__databaseRefreshProgress()')
        return True

    def _advance_after_save(self, url, generation, session, source_url):
        """True は移動指示済み、False はその場で終了、None は移動を保留して次回に再判定。"""
        if not url or not is_allowed_url(url):
            return False
        if generation is None:
            self._window.evaluate_js('location.href = ' + json.dumps(url))
            return True
        state = self._auto.state()
        if not state['enabled'] or self._auto_session != session:
            return False
        if not self._overlay_ready.is_set():
            return None
        current_url = self._window.get_current_url() or ''
        if not same_page_url(current_url.split('#')[0], (source_url or '').split('#')[0]):
            waiting = self._window.evaluate_js('window.__databaseAutoWaitReason && window.__databaseAutoWaitReason()')
            if not isinstance(waiting, dict) or not any(
                    text in waiting.get('error', '') for text in ('確認画面', '読み込み')):
                return False
        else:
            if self._go(state['revision'], url):
                return True
        self._auto.pause('ON・確認画面の終了後に次へ進みます', state['revision'])
        self._render_auto()
        return None

    def following(self):
        """スロットの完了後に続けて、SAOを取っているか。"""
        return self._follow is not None and not self._follow.stopped

    def start_follow(self):
        """この窓がスロットの残り0を確かめて終わったなら、閉じる前に続けてその店のSAOを取り始める（2026-12-25 利用者の決定）。
        始めたら True。ほかの窓が取っている・まだの日が無い・利用者が表だけを選んだ（グラフが消えた店を除く）ときは False（今までどおり閉じる）。"""
        store, self._slots_done = self._slots_done, None
        if store is None or self.following():
            return False
        try:
            follow = meruhen_sao.Follow.start(self._layout_folder, store, self._completed)
        except Exception as error:  # noqa: BLE001 - SAOの準備の失敗で、スロットの完了を止めない
            error_log.record(self._layout_folder, 'sao.follow.start', error)
            return False
        # 2026-12-26：幸町の12/25が抜けたとき、単独の窓の記録に「続けて取り始めたか」が無く、止まった場所が分からなかった。
        if follow is None:
            self._note('sao_follow', event='not_started', store=store)
            return False
        if not is_allowed_url(follow.url):
            self._note('sao_follow', event='url_refused', store=store)
            follow.close()
            return False
        self._note('sao_follow', event='start', store=store, target=follow.url[-10:])
        self._follow = follow
        self._tables_only = self._tables_only_auto = False   # SAOは台のページまで開く
        self.set_target_day('')
        self.set_auto_capture(True, self._auto.state()['seconds'])
        self._auto.pause('ON・続けてSAOの台一覧を開いています')
        self._resume.moving(follow.url)
        self._window.load_url(follow.url)
        return True

    def check_follow(self):
        """続けて取っているSAOが止まったままになっていないか。進まなければ理由を残して終わる（窓は close_when_finished が閉じる）。
        通信エラーなどは、先に自動で再開する（_check_resume）。ここへ来るのは、確認の画面のように読み込み直さない止まり方。"""
        if not self.following() or self._completed:
            return
        if not self._auto.state()['enabled']:
            # 利用者がOFFにした。手動で使えるよう窓は残し、ほかの窓が続きを取れるようにする。
            self._follow.stopped = True
            self._follow.close()
        elif self._follow.expired() and not any(child.poll() is None for child in self._children):
            self._end_follow(self._follow.failed(
                f'{meruhen_sao.FOLLOW_IDLE_SECONDS // 60}分間進みませんでした。{self._auto.state()["message"]}'))

    def _end_follow(self, message):
        self._pending_advance = None
        self._signal_path.unlink(missing_ok=True)
        self._complete_capture(self._follow.result(message), self._auto.state()['seconds'])

    # ---- 止まったときの自動の再開（2026-12-27 利用者「1分後に再開、3回までにして」。時刻と回数は meruhen_resume.py）

    def _wanted(self):
        """自動で取り込んでいる窓か（一括・SAOだけの窓は、始める前も含む。自動の再開をやめたあとは含まない）。"""
        return self._gave_up is None and (self._starting or self._auto.state()['enabled'])

    def _current_url(self):
        """表示中のページ。読み込みが終わっていなければ、開いている途中のページ（get_current_url は読み込みの終わりを最長20秒待つ）。"""
        events = getattr(self._window, 'events', None)
        if events is not None and not events.loaded.is_set():
            return self._connection.url or ''
        try:
            return self._window.get_current_url() or ''
        except Exception:  # noqa: BLE001 - 読めないページは、場所が分からないものとして扱う
            return ''

    def _stopped(self, reason):
        """はっきり止まった。1分後に自動で再開するなら、画面に出す文（理由と予定）を返す。再開しない・使い切ったときは None。"""
        if not self._wanted():
            return None
        if self._resume.spent():
            self._give_up(reason)
            return None
        if self._resume.failed(reason):
            self._note('auto_stop', reason=reason[:160], count=self._resume.count, place=page_place(self._resume.target))
        return self.get_auto_capture()['message']

    def _told(self, text):
        """止まった窓の文。自動で再開するなら、理由と予定にする。"""
        return self.get_auto_capture()['message'] if self._wanted() and self._resume.plan() else text

    def _connection_failed(self):
        """ページを開けなかった（通信エラー・HTTP 400以上）。画面に出す文を返す。SAOの続きを終えたとき（窓が閉じる）は None。"""
        failure = self._connection.failure
        if failure is None:
            return None
        if failure is self._gave_up_on:
            return None if self._completed else self._gave_up   # 見張りが、同じ失敗でもうやめている
        if not self._wanted():
            self.set_auto_capture(False, self._auto.state()['seconds'])
            self._auto.pause(failure['message'])
            return failure['message']
        if failure['code'] in meruhen_resume.REFUSED:
            self._give_up(failure['reason'], refused=True)   # 断られたら、時間を置く。読み込み直さない
        else:
            text = self._stopped(failure['reason'])
            if text is not None:
                return text
        return None if self._completed else self._gave_up

    def _give_up(self, reason, refused=False):
        """自動の再開をやめる。SAOの続きなら取り切れなかったと知らせて窓を閉じ、それ以外は自動取り込みを止めて窓を残す。"""
        count, following = self._resume.count, self.following()
        text = reason.rstrip('。') + '。'
        if self._resume.spent():
            text += f'{meruhen_resume.RESUME_LIMIT}回読み込み直しても進みませんでした。'
        if not following:
            text += '自動取り込みを止めました。' + (
                '時間を置いてから、もう一度始めてください。' if refused else 'この窓を閉じて開き直すか、ページを確かめてから、もう一度始めてください。')
        with self._auto._lock:
            if self._gave_up is not None:
                return                 # 見張りと通信エラーの知らせが同時に来た
            self._gave_up, self._gave_up_on = text, self._connection.failure
        self._note('auto_gave_up', reason=reason[:160], count=count, place=page_place(self._current_url()))
        if following:
            self._end_follow(self._follow.failed(text))
            return
        error_log.note(self._layout_folder, 'meruhen.auto.gave_up', text)
        self._starting = False
        self.set_auto_capture(False, self._auto.state()['seconds'])
        self._auto.pause(text)
        self._show_plan()

    def _show_plan(self):
        if self._overlay_ready.is_set() and self._browser_failure is None:
            self._render_auto()

    def _outside_page(self, url):
        """対象外のページが出た単独の窓（と、続けてSAOを取っている窓）が、すぐ戻る入口。None なら動かさない。

        Cookieの案内は、取り込んでいた店の入口へ戻し、1分後に元のページから再開する。ログインなど、ほかの対象外のページは
        今までどおり（単独の窓だけ入口へ戻す）で、元のページへは戻らない。自動取り込みの間は、入口も同じ画面なら続けて開き直さない。"""
        entrance, wanted = self._start_url, self._wanted()
        if wanted and cookie_page(url):
            parsed = urlparse(self._resume.target or self._start_url)
            entrance = BROWSER_URLS.get(store_from_url_parts(parsed.hostname, parsed.path), entrance)
            self._stopped(COOKIE_REASON)
            if self._completed:
                return None
        else:
            self._resume.begin()
            if self._bulk:
                return None
            if not wanted:
                return entrance
        now = monotonic()
        if self._left_at is not None and now - self._left_at < meruhen_resume.RESUME_DELAY:
            return None
        self._left_at = now
        return entrance

    def _needs_person(self):
        """人が済ませる画面か（人間認証・規約・ログインなどの対象外のページ・別の店）。自動では読み込み直さない。"""
        return bool(self._person_screen())

    def _person_screen(self):
        """人が済ませる画面なら、その理由の文。そうでなければ ''。読み込みの途中・固まったページなど、分からなければ None。"""
        if self._connection.showing_error or self._browser_failure is not None:
            return ''
        url = self._current_url()
        if not url or url == 'about:blank' or url.startswith('data:'):
            return None
        if cookie_page(url):
            return ''
        if check_page_message(url):
            return check_page_message(url)
        if not is_allowed_url(url):
            return '対象外のページです。'
        # 単独の窓はどれも長町南の入口から開く。取り込むページをまだ読めていなければ、どの店の窓かは決まっていない。
        own = self._resume.target or (self._start_url if self._bulk or self._starting else None)
        if own and self._connection.failure is None:
            parsed = urlparse(own)
            store = store_from_url_parts(parsed.hostname, parsed.path)
            if store is not None and page_kind(url, store) == 'other_store':
                return '別の店のページです。'
        if not self._overlay_ready.is_set():
            return None
        try:
            waiting = self._window.evaluate_js('window.__databaseAutoWaitReason && window.__databaseAutoWaitReason()')
        except Exception:  # noqa: BLE001 - 固まったページ。読み込み直してよい
            return None
        reason = str(waiting.get('error')) if isinstance(waiting, dict) else ''
        if '確認画面' in reason:
            return reason.removeprefix('ON・')
        return None if '待ち' in reason else ''   # 読み込み・通信の途中

    def check_person(self):
        """人を待って止まった窓を、タスクバーの点滅で知らせて記録に残す。済んだら点滅を止める（見張りの周回ごと）。

        2026-12-28：最小化した名掛丁の窓2つが確認の画面で約6時間待ち、記録にも残らなかった（利用者「はい」）。一括の窓が
        スロットを取っている間は、BulkStart.report が同じことをする。自動の再開をやめた窓も、人を待つので知らせる。"""
        if monotonic() < self._person_at:
            return
        try:
            if self._completed or not (self._wanted() or self._gave_up):
                reason = ''
            elif self._gave_up:
                reason = self._gave_up
            elif not self._person and self._resume.waited() < meruhen_resume.PERSON_AFTER:
                return
            else:
                reason = self._person_screen()
        finally:
            self._person_at = monotonic() + BulkStart.IDLE_CHECK_SECONDS
        if reason is None or reason == self._person:
            return
        turned, self._person = bool(reason) != bool(self._person), reason
        if not reason:
            self._note('auto_person_done')
        elif not self._gave_up:        # あきらめた理由は auto_gave_up に残してある
            self._note('auto_person', reason=reason[:160], place=page_place(self._current_url()))
        if turned:
            self._flash(bool(reason))

    def _resume_target(self):
        """止まった窓を、どのページから再開するか。None なら再開しない（取り込むページにまだ着いていない単独の窓）。"""
        url = self._pending_advance[0].get('next_url') if self._pending_advance is not None else None
        if isinstance(url, str) and is_allowed_url(url):
            return url                 # 保存は済んでいる。次に開くはずだったページから
        if self._starting or (self._on_reopen is not None and not self.following() and cookie_page(self._current_url())):
            return self._start_url     # 窓を開き直したときと同じ、入口から
        url = self._resume.target
        if self._connection.failure:
            url = retry_target(self._window, self._connection, url or self._start_url)
        elif url is None:
            # 読めないまま止まっているページで、利用者がONにした。スロットの機種一覧・表・台のページなら、そこを開き直す。
            current = self._current_url()
            parsed = urlparse(current)
            if page_kind(current, store_from_url_parts(parsed.hostname, parsed.path)) in ('list', 'capture'):
                url = current
        if url and self._resume.count and self._slot_day and not self.following():
            # 同じページを開き直しても進まなかった。機種一覧から、残りを探し直す。
            parsed = urlparse(url)
            store = store_from_url_parts(parsed.hostname, parsed.path)
            if store is not None:
                return machine_list_url(store, self._slot_day)
        return url

    def _check_resume(self):
        """止まったまま1分たった窓を、1回だけ読み込み直す（見張りの周回ごと）。

        取り込んだ分は取り直さない：取り込みを始めた時刻・保存済みの「次へ」・日・向きは変えず、止まったページ（2回目からは
        機種一覧）から続ける。停止ボタンを押したあと・保存中・人が済ませる画面・断られたとき（403・429）は、読み込み直さない。"""
        if self._completed or not self._wanted():
            return
        resume = self._resume
        if any(child.poll() is None for child in self._children):
            if resume.reason is None:
                resume.alive()         # 保存の処理は、本体DBが空くのを最長5分待つ
            return
        if resume.reason is None:
            if self._connection.failure:
                self._connection_failed()
            elif self._browser_failure is not None:
                (self._give_up if self._browser_gone else self._stopped)(self._browser_failure.partition('この窓を閉じてから')[0])
        if self._completed or not self._wanted():
            return                     # 断られた・使い切った
        due = resume.due()
        if due and (not self._take_signal() or not resume.due()):
            return                     # 保存の知らせが届いていた。次の回に続ける
        if due or resume.unexplained():
            if self._resume_target() is None or self._needs_person():
                resume.alive()
                return
            if self._refused is not None:
                self._give_up(f'サイトがデータの読み込みを断りました（HTTP {self._refused}）。', refused=True)
                return
            if resume.reason is None and not (self._overlay_ready.is_set() and self._auto.state()['enabled']):
                self._auto.pause('ページの読み込みが終わりません。')   # 前のページの「保存処理中」のままになっている
            resume.announce()
        if not due:
            if resume.plan():
                self._show_plan()
        elif resume.spent():
            self._give_up(resume.reason or self._auto.state()['message'])
        else:
            self._resume_now(self._resume_target())

    def _resume_now(self, target, automatic=True):
        """止まったページを読み込み直して続ける。保存中・停止したあとなら、何もせず False。"""
        reason = self._resume.reason or self._auto.state()['message']
        with self._auto._lock, self._submit_lock:
            if (self._retrying or self._completed or not self._wanted()
                    or any(child.poll() is None for child in self._children)):
                return False
            self._resume.reopened(target, automatic)
            self._auto.forget()
            self._pending_advance = None
            self._advance_generation = None
            self._signal_path.unlink(missing_ok=True)
            self._browser_failure = None
            self._loading()
            self._connection.start(target)
            self._retrying = True
        # reopen_page は画面のスレッドを待つ。retry_page と同じく、鍵を持ったまま呼ばない。
        try:
            count = self._resume.count
            text = f'止まったページを開き直しています（{count}/{meruhen_resume.RESUME_LIMIT}回目）' if automatic else 'ページを開き直しています'
            self._auto.pause('ON・' + text if self._auto.state()['enabled'] else text)
            self._note('auto_resume', reason=reason[:160], count=count, automatic=automatic, place=page_place(target))
            if self.following():
                self._follow.touch()
            if self._on_reopen is not None and not self.following():
                self._on_reopen(target == self._start_url, text)
            reopen_page(self._window, target)
        finally:
            with self._auto._lock:
                self._retrying = False
        return True

    def _loading(self):
        self._overlay_ready.clear()
        self._auto.loaded()  # Invalidate extraction from the previous document.

    def _loaded(self, url=None):
        self._documents += 1
        self._auto.loaded()
        self._auto_display = None
        failure = self._connection.failure
        if failure:
            self._auto.pause(self._gave_up if failure is self._gave_up_on else failure['reason' if self._wanted() else 'message'])
        elif url:
            self._resume.loaded(url)
        self._overlay_ready.set()

    def _remember_page(self, probe, url):
        """取り込むページを読めていれば、止まったときに戻る場所として覚える（低貸しなど対象外の機種一覧は覚えない）。"""
        kind = probe.get('kind') if isinstance(probe, dict) and not probe.get('error') else None
        if kind is None or not same_page_url(probe.get('url'), url):
            return
        if kind == 'machines':
            parsed = urlparse(url)
            if self.following() or page_kind(url, store_from_url_parts(parsed.hostname, parsed.path)) != 'list':
                return
            self._slot_day = self._target_day or self._slot_day
        self._resume.shown(url)

    def _auto_tick(self):
        """Python timer works independently of minimized-page JS timers."""
        if not self._overlay_ready.is_set() or self._connection.failure or self._browser_failure is not None:
            return
        generation = self._auto.due(busy=any(c.poll() is None for c in self._children))
        if generation is not None:
            try:
                current = self._window.get_current_url()
                if not is_allowed_url(current or ''):
                    self._auto.pause('ON・対象店舗のページ待ち', generation)
                else:
                    probe = self._window.evaluate_js('window.__databaseAutoProbe && window.__databaseAutoProbe()')
                    self._remember_page(probe, current)
                    if not isinstance(probe, dict) or probe.get('error'):
                        reason = probe.get('error') if isinstance(probe, dict) else 'ページの準備待ち'
                        self._auto.pause('ON・待機：' + str(reason), generation)
                    elif not same_page_url(probe.get('url'), current) or not same_page_url(current, self._window.get_current_url()):
                        self._auto.pause('ON・ページ切り替え待ち', generation)
                    elif self.following() and probe.get('kind') == 'machines':
                        # スロットの機種一覧がまだ見えている間。ここで次の機種を探すと、終わったスロットを取り直しかねない。
                        self._auto.pause('ON・SAOの台一覧への移動待ち', generation)
                    elif self.following() and probe.get('kind') == 'no_racks':
                        text, url = self._follow.skip(probe.get('day'))
                        self._auto.pause('ON・' + text, generation)
                        if url:
                            self._go(generation, url)
                        else:
                            self._end_follow(text)
                    elif probe.get('kind') == 'machines':
                        # JS serializes asynchronous selection; admission is checked
                        # again in commit_auto_move after the awaited DB query.
                        self._auto.run_current(generation, lambda: self._window.evaluate_js(
                            'window.__databaseAutoMoveMachine(' + str(generation) + ')'))
                    elif self.following() and probe.get('kind') == 'graph_missing':
                        # グラフも当り履歴も読めない台は飛ばして、残りを先に取る（読めない台は、終わりの知らせに書く）。
                        # いま取っているSAOの台と確かめられないページでは、何もせず待つ（進まなければ check_follow が終える）。
                        listed = (probe.get('store') == self._follow.store and probe.get('day') and probe.get('rack') is not None
                                  and sao.find(self._layout_folder, self._follow.store, probe['day'], probe['rack']))
                        if not listed:
                            self._auto.pause('ON・待機：グラフも当り履歴も読めません。', generation)
                        else:
                            text, url = self._follow.unread(probe['day'], int(probe['rack']), 'グラフも当り履歴も読めません', current)
                            self._auto.pause('ON・' + text, generation)
                            if url and is_allowed_url(url):
                                self._go(generation, url)
                            else:
                                self._end_follow(text)
                    elif probe.get('kind') in ('no_racks', 'table_only_return', 'graph_missing'):
                        # 「台情報なし」はその機種を飛ばす。表だけモードの台ページは一覧へ戻る。
                        # グラフの欄が無い台は飛ばし、続くようなら表だけに切り替える。
                        result = json.loads({'table_only_return': self.next_ungraphed_rack,
                                             'no_racks': self.skip_machine_without_racks,
                                             'graph_missing': self.skip_missing_graph}[probe['kind']](probe))
                        url = result.get('url')
                        self._auto.pause('ON・' + result.get('message', ''), generation)
                        if url and is_allowed_url(url):
                            self._window.evaluate_js("try { localStorage.setItem('database-last-status', " +
                                                     json.dumps(result.get('message', '')) + "); } catch (e) {}")
                            self._go(generation, url)
                    elif probe.get('kind') in ('table', 'graph'):
                        raw = self._checked(probe['raw'])
                        payload = json.loads(raw) if isinstance(raw, str) else raw
                        if not isinstance(payload, dict) or payload.get('error'):
                            # 理由を文に入れる（2026-12-07 洗い出し#4）。12/7 朝は4窓がこの文で止まったが、理由（日付の不一致）が
                            # 窓の記録（meruhen-browser.log の state）に残らず、errors.log の2行で偶然分かった。
                            reason = str(payload.get('error')).strip() if isinstance(payload, dict) else ''
                            self._auto.pause('ON・保存待機：読み取り内容を確認してください。' +
                                             (f'（{reason[:100]}）' if reason else ''), generation)
                        else:
                            day = resolve_day(payload)
                            if probe['kind'] == 'table':
                                self._slot_day = None if pachinko.is_pachinko_table(payload.get('matrix')) else day
                            key = (probe['kind'], current.split('#')[0], day,
                                   json.dumps(payload, sort_keys=True, ensure_ascii=False))
                            if key in self._saved_advances:
                                url, source = self._saved_advances[key]
                                self._advance_after_save(url, generation, self._auto_session, source)
                            elif self._auto.submit(generation, key, lambda: self._spawn(probe['kind'], raw)):
                                self._advance_key, self._advance_page = key, key[:3]
                    else:
                        self._auto.pause('ON・対象ページ待ち', generation)
            except Exception as exc:
                # Errors never change the user's ON setting or repeat saves.
                self._auto.pause('ON・待機：' + str(exc), generation)
        self._render_auto()

    def _render_auto(self):
        state = self.get_auto_capture()
        if state != self._auto_display:
            try:
                self._window.evaluate_js('window.__databaseRenderAuto && window.__databaseRenderAuto(' +
                                         json.dumps(state, ensure_ascii=False) + ')')
                self._auto_display = state
            except Exception as error:  # noqa: BLE001 - 表示だけの失敗。次の回でまた描く
                error_log.record(self._layout_folder, 'meruhen.auto.render', error)

    def save_overlay_layout(self, raw):
        """Remember where the overlay card is and how big (called on drag / －＋)."""
        try:
            overlay = clean_overlay_layout(json.loads(raw) if isinstance(raw, str) else raw)
        except ValueError:
            overlay = None
        if overlay is None:
            return False
        self._layout['overlay'] = overlay
        return save_browser_layout(self._layout_folder, self._layout)

    def _note_window(self, **values):
        """Record the window's latest position or size (from pywebview events)."""
        window = clean_window_layout({**self._layout['window'], **values})
        if window is not None:
            self._layout['window'] = window

    def _checked(self, raw):
        """Replace the data with an error when it disagrees with the real page."""
        try:
            payload = json.loads(raw) if isinstance(raw, str) else raw
        except ValueError:
            return raw
        if not isinstance(payload, dict) or payload.get('error') or self._window is None:
            return raw
        if self._connection.failure:
            return json.dumps({'error': self._connection.failure['message']}, ensure_ascii=False)
        try:
            current = self._window.get_current_url()
        except Exception:  # noqa: BLE001 - no URL means nothing to check
            return raw
        reason = page_mismatch(current, payload)
        if not reason and self._target_day:
            try:
                shown = resolve_day(payload)
            except ValueError:
                shown = None
            if shown and shown != self._target_day:
                reason = (f'取り込み日は{self._target_day}ですが、表示中は{shown}です。'
                          f'日付を{self._target_day}に合わせてください。保存しませんでした。')
        return json.dumps({'error': reason}, ensure_ascii=False) if reason else raw

    def submit_table(self, raw):
        self._spawn('table', self._checked(raw))

    def submit_graph(self, raw):
        self._spawn('graph', self._checked(raw))

    def _graphless_racks(self, store_path, day):
        return {rack for store, saved_day, rack in self._graphless if (store, saved_day) == (store_path, day)}

    def skip_missing_graph(self, probe):
        """台の数値は出ているのにグラフの欄が無い台を飛ばす。続いたら、この窓を「表だけ取り込む」に切り替える。

        2026-12-26 利用者の決定：ベガス名掛丁のサイトからグラフが消え、3つの窓がどれも最初の台で待ち続けた。
        その日・店のグラフが1台も無ければ GRAPHLESS_LIMIT 台、すでにあれば（店全体で消えたのではなく、台の都合の
        ことがある）GRAPHLESS_LIMIT_WITH_GRAPHS 台続いたとき。グラフを1台でも読めたら数え直す。
        次に開いた窓は、またグラフありで始まる（グラフが戻れば今までどおり取る）。"""
        store_path, day, rack = probe.get('store'), probe.get('day'), probe.get('rack')
        waiting = json.dumps({'url': None, 'message': '待機：グラフを検出できません。'}, ensure_ascii=False)
        if store_path not in STORE_NAMES or not day or type(rack) is not int:
            return waiting
        if probe.get('displayed_day') not in (None, day) or self._target_day not in (None, day):
            return waiting
        db = Store(self._db_path, timeout=MERUHEN_DB_WAIT)
        try:
            rows = db.rows(day, None, store_path)
        finally:
            db.close()
        if not any(int(r['rack']) == rack for r in rows):
            return waiting  # スロットの表に無い台（パチンコ・SAOなど）は、これまでどおり待つ
        self._graphless.add((store_path, day, rack))
        self._graphless_run.add((store_path, day, rack))
        limit = GRAPHLESS_LIMIT_WITH_GRAPHS if any(has_graph(r) for r in rows) else GRAPHLESS_LIMIT
        if len(self._graphless_run) < limit:
            result = json.loads(self.next_ungraphed_rack(probe))
            result['message'] = f'{rack}番台はサイトにグラフがありません。' + result.get('message', '')
            return json.dumps(result, ensure_ascii=False)
        with self._auto._lock, self._submit_lock:
            if not self._auto.state()['enabled']:
                return waiting
            self._tables_only = self._tables_only_auto = True
        if limit == GRAPHLESS_LIMIT:   # この日・店のグラフが1台も無い
            meruhen_sao.note_graph_gone(self._layout_folder, store_path, day)
        message = (f'{STORE_NAMES[store_path]}の{int(day[5:7])}/{int(day[8:10])}は、{len(self._graphless_run)}台続けて'
                   'サイトにグラフがありません。表だけの取り込みに切り替えました。')
        error_log.note(self._layout_folder, 'meruhen.graphless', message)
        result = json.loads(self.next_ungraphed_rack(probe))
        result['message'] = message
        return json.dumps(result, ensure_ascii=False)

    def next_ungraphed_rack(self, raw):
        """Look up which already-imported rack (for this store/day/machine)
        still has no saved graph, and hand back the site's own link to it.

        This only ever returns a URL the user's own earlier list import
        already recorded (``detail_url``, taken verbatim from that table's
        own anchor tag) -- it never guesses or constructs a URL. The click
        that follows it is still the user's, one rack at a time; this just
        saves them re-finding the right link via the site's own rack pager.
        """
        try:
            payload = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            return json.dumps({'url': None})
        store_path = payload.get('store')
        day = payload.get('day')
        machine = payload.get('machine') or None
        current_rack = payload.get('rack')
        if not (store_path and day):
            return json.dumps({'url': None, 'reason': 'unknown_page'})
        db = Store(self._db_path, timeout=MERUHEN_DB_WAIT)
        try:
            if not machine and current_rack is not None:
                # An individual rack's own graph page often has no
                # machine_name in its URL at all (only rack_no/target_date) --
                # the same gap build_graph_context() already works around by
                # inheriting the name from that rack's own list row instead.
                existing = db.rows(day, None, store_path)
                match = next((r for r in existing
                              if int(r['rack']) == int(current_rack)), None)
                machine = match['machine'] if match else None
            if not machine:
                return json.dumps({'url': None, 'reason': 'unknown_machine',
                                   'message': '機種名を特定できません。一覧の取り込み後にお試しください。'},
                                  ensure_ascii=False)
            if self._tables_only:
                return json.dumps({'url': machine_list_url(store_path, day, after=machine),
                                   'reason': 'tables_only',
                                   'message': '表だけ取り込むモードです。グラフを省略して次の機種を探します。'},
                                  ensure_ascii=False)
            rack_scope = _clean_rack_scope(payload.get('rack_scope'))
            if rack_scope is None:
                return json.dumps({
                    'url': machine_list_url(store_path, day, after=machine),
                    'reason': 'need_table_scope',
                    'message': '現在の機種一覧にある台だけを対象にするため、機種一覧へ戻ります。'},
                    ensure_ascii=False)
            step = _next_step(db, day, machine, store_path, current_rack,
                              rack_scope=rack_scope, graphless=self._graphless_racks(store_path, day))
        finally:
            db.close()
        reason = {'next': None, 'machine_done': 'all_done'}.get(step['kind'], step['kind'])
        return json.dumps({'url': step['url'], 'rack': step.get('rack'), 'remaining': step.get('remaining', 0),
                           'reason': reason, 'message': step['text']}, ensure_ascii=False)

    def rainbow_racks(self, raw):
        """取り込みカードの🌈ボタン用：表示中の機種の表（または個別台）の、保存済みの台と🌈の有無。

        payload: {store, day, machine, rack}。rack があればその台だけ、無ければその機種の台（台番号順）。"""
        try:
            payload = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            payload = None
        if not isinstance(payload, dict):
            return json.dumps({'racks': []})
        store_path, day = payload.get('store'), payload.get('day')
        if store_path not in STORE_NAMES or not isinstance(day, str) or len(day) != 10:
            return json.dumps({'racks': []})
        rack = payload.get('rack')
        machine = machine_key(payload.get('machine')) if payload.get('machine') else None
        db = Store(self._db_path, timeout=MERUHEN_DB_WAIT)
        try:
            rows = db.rows(day, None, store_path)
        finally:
            db.close()
        racks = sorted({int(r['rack']): r.get('rainbow') is True for r in rows
                        if (int(r['rack']) == int(rack) if rack is not None
                            else machine is not None and machine_key(r['machine']) == machine)}.items())
        return json.dumps({'racks': [{'rack': number, 'on': on} for number, on in racks]})

    def set_rainbow(self, raw):
        """取り込みカードの🌈ボタン：確定が出た台の印を付け外しする（RAINBOW.md）。
        バックアップ・閲覧用ファイルは、取り込みの画面を閉じたときにまとめて作り直す（backup_after_session）。"""
        try:
            payload = json.loads(raw) if isinstance(raw, str) else raw
            db = Store(self._db_path, timeout=MERUHEN_DB_WAIT)
            try:
                db.set_rainbow(payload.get('store'), payload.get('day'), int(payload.get('rack')),
                               payload.get('on') is True)
            finally:
                db.close()
        except (TypeError, ValueError, AttributeError) as exc:
            return json.dumps({'ok': False, 'message': f'🌈を付けられませんでした：{exc}'}, ensure_ascii=False)
        on = payload.get('on') is True
        return json.dumps({'ok': True, 'on': on,
                           'message': f"{int(payload['rack'])}番台に🌈を付けました。" if on
                           else f"{int(payload['rack'])}番台の🌈を外しました。"}, ensure_ascii=False)

    def skip_machine_without_racks(self, raw):
        """表示中の機種の表が「台情報なし」のとき、機種一覧へ戻る。

        台データは保存しない。次の機種を探すときは、同じ店舗・営業日の同じ表だけを飛ばす。"""
        try:
            payload = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            payload = None
        if not isinstance(payload, dict):
            return json.dumps({'url': None, 'message': '表示中の機種を読み取れませんでした。'}, ensure_ascii=False)
        store_path, day = payload.get('store'), payload.get('day')
        machine = normalize_machine_name(payload.get('machine'))
        try:
            valid_day = isinstance(day, str) and date.fromisoformat(day).isoformat() == day
        except ValueError:
            valid_day = False
        url = payload.get('url')
        link = empty_table_link(url, store_path, day) if valid_day and store_path in STORE_NAMES else None
        if not machine or link is None or payload.get('rack') is not None or self._target_day not in (None, day):
            return json.dumps({'url': None, 'message': '店舗・日付・機種名を特定できないため、飛ばせませんでした。'},
                              ensure_ascii=False)
        if self._window is not None and not same_page_url(self._window.get_current_url(), url):
            return json.dumps({'url': None, 'message': 'ページが切り替わったため、台情報なしの記録を見送りました。'},
                              ensure_ascii=False)
        skipped = (store_path, day, link)
        observed_at = datetime.now().astimezone().timestamp()
        self._empty_tables[skipped] = observed_at
        try:
            self._shared_empty_tables.remember(*skipped, observed_at)
        except (OSError, sqlite3.Error) as error:
            error_log.record(self._layout_folder, 'meruhen.no_racks.write', error)
        # 手動のときは、戻った一覧で次の機種を探す（表を保存したあとと同じ）。
        self._manual_continuation = not self._auto.state()['enabled']
        # 入れ替えの日に後から確かめられるよう、飛ばした機種を残す（2026-10-11の「台情報なし」）。
        error_log.note(self._layout_folder, 'meruhen.no_racks', f'{STORE_NAMES[store_path]}：{no_racks_notice(day, machine)}')
        return json.dumps({'url': machine_list_url(store_path, day, after=machine),
                           'message': no_racks_notice(day, machine)}, ensure_ascii=False)

    def _known_empty_tables(self, store, day):
        local = {link: observed_at for (location, skipped_day, link), observed_at in self._empty_tables.copy().items()
                 if location == store and skipped_day == day}
        try:
            return self._shared_empty_tables.for_day(store, day) | local
        except (OSError, sqlite3.Error) as error:
            error_log.record(self._layout_folder, 'meruhen.no_racks.read', error)
            return local

    def next_unimported_machine(self, raw):
        """`_next_unimported_machine` の結果を返す。自動取り込みが機種一覧で「未取り込みなし」になったら、
        自動取り込みをOFFにして、窓を閉じる理由を覚える（2026-10-30 利用者「各取り込み終わったら停止してほしい」。
        それまではONのまま機種一覧に留まり、窓もサイトのページを開いたままだった）。手動の「次へ」では閉じない。"""
        with self._auto._lock:
            session = self._auto_session
            target_day = self._target_day
        result = self._next_unimported_machine(raw)
        try:
            request = json.loads(raw) if isinstance(raw, str) else raw
            data = json.loads(result)
        except (TypeError, ValueError):
            return result
        if not (isinstance(request, dict) and request.get('auto') is True):
            # 手動の「次へ」を押したら、利用者は続けて使う。前の自動取り込みの完了で窓を閉じない（2026-10-31）。
            self._completed = None
            return result
        if isinstance(data, dict) and data.get('reason') == 'all_done':
            with self._auto._lock:
                state = self._auto.state()
                if state['enabled'] and self._auto_session == session:
                    message = data.get('message') or '未取り込みの機種・グラフはありません。'
                    floor = data.get('capture_floor')
                    checked_list = data.get('checked_list')
                    coverage = ((request.get('store'), target_day, floor, checked_list)
                                if target_day and floor is not None and not self._tables_only else None)
                    # 完了の文より先に決める（見張りのスレッドは完了の文を見て窓を閉じる）。
                    # 利用者が選んだ表だけの取り込みのあとは続けない。サイトからグラフが消えて表だけにした夜は、
                    # 当り履歴で取れるので続ける（2026-12-26）。窓の取り込み日が「指定なし」なら、表示中の日で見る。
                    store = request.get('store')
                    self._slots_done = (store if not self._tables_only or self._tables_only_auto
                                        or meruhen_sao.without_graphs(self._layout_folder, store, target_day or request.get('day'))
                                        else None)
                    self._complete_capture(f'{message}（自動取り込みを停止しました）', state['seconds'], coverage)
        return result

    def _complete_capture(self, message, seconds, coverage=None):
        self._completion_coverage = coverage
        self._completed = message
        self._auto.configure(False, seconds)
        self._auto.pause(message)

    def _accept_peer_completion(self, day, cutoff, message, started):
        with self._auto._lock, self._submit_lock:
            state = self._auto.state()
            if (self._completed or self._retrying or (self._connection.failure and self._gave_up is None) or state['enabled'] != started
                    or (self._target_day != day and (started or self._target_day is not None))
                    or any(child.poll() is None for child in self._children)
                    or not cutoff >= stale_capture_cutoff(day, self._fresh_since)):
                return False
            # 保存した子が終了し、同店の全件が確認できたら、この自動取り込みの「次へ」だけは不要。
            # 手動保存や別の自動取り込みで受けた通知は、通常の保存後処理に残す。
            if self._pending_advance is not None:
                _, generation, session, _ = self._pending_advance
                if not started or generation is None or session != self._auto_session:
                    return False
            if self._signal_path.exists():
                if not started or self._advance_generation is None or self._advance_session != self._auto_session:
                    return False
                self._signal_path.unlink(missing_ok=True)
            self._pending_advance = None
            self._complete_capture(f'同じ店舗・営業日の別窓で完了を確認しました。{message}', state['seconds'])
            return True

    def _next_unimported_machine(self, raw):
        """Choose the next item from the displayed machine list.

        A partially imported machine takes priority so its missing graphs are
        completed first.  Otherwise this returns the site's displayed link for
        a never-imported machine or one whose cabinet count changed.  It only
        navigates; the user still presses the capture button for every table
        and graph.
        """
        try:
            payload = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            return json.dumps({'url': None, 'message': '機種一覧を読み取れませんでした。'}, ensure_ascii=False)
        store_path = payload.get('store')
        day = self._target_day or payload.get('day')
        # サイトの一覧を向きに合わせて1回だけ並べ替える。指定位置からは末尾のあとに先頭へ戻る。
        raw_machines = order_for_direction(payload.get('machines') or [], self._direction)
        if store_path not in STORE_NAMES:
            return json.dumps({'url': None,
                               'message': '店舗・日付を特定できませんでした。1000円46枚スロット／ハイスロの機種一覧を表示してください。'},
                              ensure_ascii=False)
        # 低貸し（kind_code=10・5）の機種一覧では、次の機種を選ばない。表の保存時にも
        # 対象外は拒否しているが、その前に低貸しの表へ案内してしまっていた。
        expected_kind = store_kind_code(store_path)
        page_kind = payload.get('kind_code')
        if page_kind not in (None, '') and str(page_kind) != expected_kind:
            return json.dumps({'url': None, 'reason': 'wrong_kind',
                               'message': '1000円46枚スロット（ハイスロ）の機種一覧で押してください。'
                                          '低貸しの機種は取り込みの対象外です。'},
                              ensure_ascii=False)

        def listed_url(value):
            if not isinstance(value, str) or not is_allowed_url(value):
                return None
            parsed = urlparse(value)
            if store_from_url_parts(parsed.hostname, parsed.path) != store_path:
                return None
            # 旧形式のリンクは種別を持たないことがあるので、無いものは通す。
            # 種別が明示されていて対象外（低貸し）のものだけ除く。
            kind = parse_qs(parsed.query).get('kind_code')
            return value if kind in (None, [expected_kind]) else None

        # 一覧に機種が出ているのに、すべて対象外（長町南のジャグラーなど）なら、
        # 「読み込み中」ではなく「残りなし」と案内する。
        raw_machines = [m for m in raw_machines
                        if not (isinstance(m, dict) and is_list_header(m.get('name')))]
        listed_names = [normalize_machine_name(m.get('name')) for m in raw_machines
                        if isinstance(m, dict) and listed_url(m.get('url'))]
        only_excluded = bool(listed_names) and all(
            is_excluded_machine(store_path, name) for name in listed_names if name)
        excluded_note = EXCLUDED_MACHINE_NOTES.get(store_path)
        excluded_suffix = f'（{excluded_note}は対象外）' if excluded_note else ''
        all_done_message = json.dumps({
            'url': None, 'reason': 'all_done',
            'message': ('未取り込みの表はありません。' if self._tables_only else '未取り込みの機種・グラフはありません。')
                       + excluded_suffix},
            ensure_ascii=False)

        # The category-level list has no date when an import session first
        # opens. Visit one listed table first; it exposes the selected date.
        # A return after completing a machine carries its day in the fragment.
        if not day:
            # 日付を確かめるために開く機種も、今日まだ済んでいない機種を優先する
            # （開いた先でそのまま表を取り込めるように）。
            today = today_iso()
            known_empty = self._known_empty_tables(store_path, today)
            db = Store(self._db_path, timeout=MERUHEN_DB_WAIT)
            try:
                today_progress = machine_progress(db, store_path, today)
            finally:
                db.close()

            def done_today(name):
                done_total = today_progress.get(re.sub(r'\s+', '', name))
                return done_total is not None and (self._tables_only or done_total[0] >= done_total[1])
            candidates = []
            has_empty = False
            for raw_machine in raw_machines:
                if not isinstance(raw_machine, dict):
                    continue
                url = listed_url(raw_machine.get('url'))
                name = normalize_machine_name(raw_machine.get('name'))
                if url and name and not is_excluded_machine(store_path, name):
                    if empty_table_link(url, store_path, today) in known_empty:
                        has_empty = True
                    else:
                        candidates.append((url, name))
            # 「下から取り込む」なら、日付を確かめるために開く最初の機種も一覧の下から選ぶ
            # （以前はここだけ向きを見ず、最初の1機種が必ず一覧の上になっていた。2026-10-04）。
            # 並びは raw_machines を向きに直した時点で済んでいる。
            candidates.sort(key=lambda item: done_today(item[1]))
            if candidates:
                url, name = candidates[0]
                return json.dumps({
                    'url': url,
                    'machine': name,
                    'reason': 'need_day',
                    'message': f'{name}の一覧で対象日を確認します。表示後に「この画面を取り込む」を押してください。',
                }, ensure_ascii=False)
            if only_excluded:
                return all_done_message
            if not has_empty:
                return json.dumps({'url': None, 'message': '機種一覧が表示されるのを待ってから、もう一度押してください。（しばらく待っても表示されない場合は、ページを再読み込みしてください）'}, ensure_ascii=False)
            # 今日の空の表を開かず、保存済みの台リンクに未取得グラフがないかを確かめる。
            day = today

        machines = []
        for raw_machine in raw_machines:
            if not isinstance(raw_machine, dict):
                continue
            name = normalize_machine_name(raw_machine.get('name'))
            url = listed_url(raw_machine.get('url'))
            if not name or not url or is_excluded_machine(store_path, name):
                continue
            count = raw_machine.get('count')
            machines.append(dict(name=name, url=url,
                                 count=int(count) if isinstance(count, (int, float)) else None,
                                 rack_scope=_clean_rack_scope(raw_machine.get('rack_scope'))))
        # 並びは raw_machines を向きに直した時点で済んでいる。
        # 取り込み日を指定しているときは、サイトの行を押さず、日付つきのURLで機種の表を開く
        # （行を押すと、サイトが選んでいる日付になってしまうため）。
        direct = bool(self._target_day)
        if not machines:
            if only_excluded:
                return all_done_message
            return json.dumps({'url': None, 'message': '機種一覧が表示されるのを待ってから、もう一度押してください。（しばらく待っても表示されない場合は、ページを再読み込みしてください）'}, ensure_ascii=False)

        if self._reread is not None and self._reread[0] == day:
            self._reread_list = json.dumps(dict(payload, after=None), ensure_ascii=False)
        known_empty = self._known_empty_tables(store_path, day)
        for machine in machines:
            machine['table_url'] = with_target_date(machine['url'], day) if direct else machine['url']
            machine['table_link'] = empty_table_link(machine['table_url'], store_path, day)

        db = Store(self._db_path, timeout=MERUHEN_DB_WAIT)
        try:
            # 別窓の保存をまたいで、古いグラフ件数と新しい取り込み時刻を組み合わせない。
            db.db.execute('BEGIN')
            progress = machine_progress(db, store_path, day)
            last_capture = machine_last_capture(db, store_path, day)
            cutoff = stale_capture_cutoff(day, self._fresh_since)
            rereading = self._reread is not None and self._reread[0] == day
            if rereading:
                # この窓が取り始めたあとの表は、時計がずれていても読み直さない（同じ表を開き続けない）。
                cutoff = max(cutoff, min(self._reread[1], self._fresh_since.timestamp()))

            def stale(key):
                # 今回の取り込みより前に取ったきりの機種（昼の数値のまま）。表から取り直す。
                return cutoff is not None and key in last_capture and last_capture[key] < cutoff

            unlinked_skips = {}

            def unlinked_note():
                if not unlinked_skips:
                    return ''
                items = []
                for name, unlinked, out_of_scope, graphless in unlinked_skips.values():
                    parts = []
                    if graphless:
                        parts.append(f'サイトにグラフが無い{_rack_list_text(graphless)}')
                    if out_of_scope:
                        parts.append(f'現在の一覧にない{_rack_list_text(out_of_scope)}')
                    if unlinked:
                        parts.append(f'個別リンクがない{_rack_list_text(unlinked)}')
                    if parts:
                        items.append(f'{name}：{"と".join(parts)}')
                return ('未取得のまま残した台：' + '、'.join(items) + '。') if items else ''

            def with_unlinked_note(message, prefix=''):
                return ' '.join(part for part in (prefix, unlinked_note(), message) if part)

            def all_done_result():
                note = unlinked_note()
                message = ('リンクのある未取得グラフはありません。' + note
                           if note else '未取り込みの機種・グラフはありません。')
                if self._tables_only:
                    message = '未取り込みの表はありません。'
                    if self._tables_only_auto:
                        message += 'サイトにグラフが無いため、表だけ取り込みました。'
                # 数秒遅く起動した窓にも、実際の保存時刻がその窓の基準を満たす場合は完了を伝えられる。
                names = {machine_key(machine['name']) for machine in machines}
                empty = names - set(progress) - {machine_key(machine['name']) for machine in machines
                                                 if machine['table_link'] not in known_empty}
                captured = names - empty
                empty_links = {machine['table_link'] for machine in machines if machine_key(machine['name']) in empty}
                observed = [known_empty[link] for link in empty_links]
                # 台帳は観測時刻も共有する。古い観測を根拠に別窓の取り込みを閉じない。
                verified = not self._tables_only and captured and all(at >= cutoff for at in observed) and all(
                    key in last_capture and key in progress and progress[key][0] == progress[key][1]
                    for key in captured)
                capture_floor = min([last_capture[key] for key in captured] + observed) if verified else None
                if verified and not empty:
                    # この店・日は、一覧の全機種で表もグラフも残り0。窓が開いたままでも学習を始めてよい印を残す。
                    # 台情報の無い機種がある日は、1窓の照合だけでは決めない（別窓の完了の判定と同じ）。
                    try:
                        capture_wait.note_complete(self._layout_folder, store_path, day, capture_floor)
                    except OSError as error:
                        error_log.record(self._layout_folder, 'capture_wait.note', error)
                checked_list = (dict(machines=sorted(names), without_racks=sorted(empty), empty_links=sorted(empty_links))
                                if verified and empty else None)
                if checked_list:
                    message = '取得できる機種・グラフの照合が済みました。台情報がない機種：' + '、'.join(sorted(empty)) + '。'
                return json.dumps({'url': None, 'reason': 'all_done', 'message': message,
                                   'capture_floor': capture_floor, 'checked_list': checked_list}, ensure_ascii=False)

            def search(candidates, prefix=''):
                # 一覧の並び（選んだ向き）の順に1回だけ見る：グラフが残る機種も、未取込・台数変更・
                # 古い表の機種も、並びで先にある方から（2026-10-06）。以前は「グラフが残る機種」を一覧の
                # どこにあっても先に選んでいたため、下から始めても、上に取りかけの機種があると、
                # 下の機種の次にいきなり上へ飛んでいた。
                for machine in candidates:
                    key = machine_key(machine['name'])
                    table_empty = machine['table_link'] in known_empty
                    done_total = progress.get(key)
                    old = done_total is not None and stale(key)
                    if not self._tables_only and done_total is not None and done_total[0] < done_total[1] and not old:
                        rack_scope = _clean_rack_scope(machine.get('rack_scope'))
                        known_racks = {int(row['rack']) for row in db.rows(day, machine['name'], store_path)}
                        if not table_empty and (rack_scope is None or not set(rack_scope).issubset(known_racks)):
                            return json.dumps({'url': machine['table_url'],
                                               'machine': machine['name'], 'reason': 'table', 'direct': direct,
                                               'message': with_unlinked_note(
                                                   f'{machine["name"]}の現在の一覧を取り込んで、対象台を確認します。', prefix)},
                                              ensure_ascii=False)
                        step = _next_step(db, day, machine['name'], store_path,
                                          rack_scope=rack_scope,
                                          graphless=self._graphless_racks(store_path, day))
                        if step['kind'] == 'next' and listed_url(step.get('url')):
                            return json.dumps({'url': step['url'], 'reason': 'graph',
                                               'message': with_unlinked_note(
                                                   f"未取得グラフが残る{machine['name']}へ移動します。{step['text']}", prefix)},
                                              ensure_ascii=False)
                        if step['kind'] == 'machine_done_unlinked':
                            unlinked_skips[key] = (machine['name'], step['unlinked_racks'],
                                                   step['out_of_scope_racks'], step['graphless_racks'])
                            continue
                        if step['kind'] == 'machine_done' or table_empty:
                            continue
                        # A saved row without a link is left ungraphed; current table scopes
                        # determine which rack numbers are eligible for this session.
                        return json.dumps({'url': machine['table_url'],
                                           'machine': machine['name'], 'reason': 'table', 'direct': direct,
                                           'message': with_unlinked_note(
                                               f"{machine['name']}の現在の一覧を取り込んで、未取得グラフを続けます。", prefix)},
                                          ensure_ascii=False)
                    # 一覧の台数が保存台数より「多い」ときだけ取り込み直しを案内する。
                    # 一覧は今の設置台数なので、減台後に前日分を取り込むと保存台数の方が
                    # 多くなる。取り込み直しても台は上書きされるだけで消えないため、
                    # 「少ない」を台数変更として扱うと同じ機種へ戻し続けてしまう。
                    # 表の読み直しでは見ない：3時過ぎの一覧はもう翌日の台数のことがあり、増台した機種の表へ戻り続ける。
                    changed = (done_total is not None and machine['count'] is not None and
                               machine['count'] > done_total[1] and not rereading)
                    if not table_empty and (done_total is None or changed or old):
                        message = (f"{machine['name']}は設置台数が変わっています。現在の表を取り込んでください。"
                                   if changed else
                                   f"{machine['name']}は前に取った表のままです。現在の表を取り込み直してください"
                                   + ("（グラフは省略します）。" if self._tables_only else "（数値が変わった台だけグラフも取り直します）。")
                                   if old else
                                   f"{machine['name']}は未取込です。現在の表を取り込んでください。")
                        return json.dumps({'url': machine['table_url'],
                                           'machine': machine['name'], 'reason': 'table', 'direct': direct,
                                           'message': with_unlinked_note(message, prefix)},
                                          ensure_ascii=False)
                return None

            # 手動で取り込んでいるとき（一覧のURLに「いま済ませた機種」の印がある）は、
            # 一覧の上から探し直さず、その機種の次（一覧の並びの順）から探す。次に進む先が
            # 無くなったときだけ、取りこぼしを探して一覧の最初から見直す。
            after_key = re.sub(r'\s+', '', normalize_machine_name(payload.get('after')))
            if after_key:
                keys = [re.sub(r'\s+', '', normalize_machine_name(m['name'])) for m in machines]
                if after_key in keys:
                    found = search(machines[keys.index(after_key) + 1:])
                    if found:
                        return found
                    found = search(machines, '最後まで来たので、一覧の最初から残りを探しました。')
                    if found:
                        return found
                    return all_done_result()
            found = search(machines)
            if found:
                return found
        finally:
            db.close()
        return all_done_result()

    def progress(self, raw):
        """"今日 長町南 42/80台・幸町 18/60台" for the overlay's progress line."""
        try:
            payload = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            return json.dumps({'text': ''})
        day, store_path = self._target_day or payload.get('day'), payload.get('store')
        db = Store(self._db_path, timeout=MERUHEN_DB_WAIT)
        try:
            guessed = not day and bool(store_path)
            if guessed:
                day = today_iso()
            text = progress_text(db, day) if day else ''
            if self._tables_only and day and store_path in STORE_NAMES:
                count = len(db.rows(day, None, store_path))
                text = f'{day}　表：{STORE_NAMES[store_path]} {count}台を保存済み（グラフは省略）'
            if guessed and not text:
                text = f'{day}　まだ取り込みがありません'
        finally:
            db.close()
        return json.dumps({'text': text}, ensure_ascii=False)

    def machine_status(self, raw):
        """Saved-vs-listed counts for each machine link on the site's machine-list page."""
        try:
            payload = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            return json.dumps({'status': []})
        store_path, day = payload.get('store'), self._target_day or payload.get('day')
        names = [str(n or '') for n in payload.get('machines') or []]
        if store_path not in STORE_NAMES:
            return json.dumps({'status': [None] * len(names)})
        db = Store(self._db_path, timeout=MERUHEN_DB_WAIT)
        try:
            day = day or today_iso()
            progress = machine_progress(db, store_path, day)
        finally:
            db.close()
        status = []
        for name in names:
            if is_excluded_machine(store_path, name):
                status.append({'excluded': True})
                continue
            done_total = progress.get(re.sub(r'\s+', '', normalize_machine_name(name)))
            status.append(None if done_total is None else dict(
                done=done_total[1] if self._tables_only else done_total[0],
                total=done_total[1], **({'tables_only': True} if self._tables_only else {})))
        return json.dumps({'day': day, 'status': status}, ensure_ascii=False)

    def undo_last_save(self):
        db = Store(self._db_path, timeout=MERUHEN_DB_WAIT)
        try:
            label = undo_last_save(db, Path(self._db_path).parent)
        except ValueError as exc:
            return json.dumps({'message': str(exc)}, ensure_ascii=False)
        finally:
            db.close()
        return json.dumps({'message': f'取り消しました：{label}'}, ensure_ascii=False)

    def _spawn(self, kind, raw):
        # The API is called on multiple pywebview threads. Admit only one save
        # process at a time, including a manual click racing an automatic tick.
        with self._auto._lock, self._submit_lock:
            if self._retrying or self._connection.failure:
                return False
            if kind == 'graph' and self._tables_only:
                return False
            self._children = [c for c in self._children if c.poll() is None]
            if self._children:
                return False
            if kind == 'graph':
                self._graphless_run.clear()  # グラフを読めた。続けて無かった台の数を数え直す
            self._spawn_unlocked(kind, raw)
            return True

    def _spawn_unlocked(self, kind, raw):
        import os
        import subprocess
        import sys
        import tempfile
        import uuid

        payload_path = Path(tempfile.gettempdir()) / f'database-import-{uuid.uuid4().hex}.json'
        payload_path.write_text(raw if isinstance(raw, str) else json.dumps(raw), encoding='utf-8')
        prune_import_payloads(payload_path.parent, IMPORT_PAYLOAD_KEEP, protect=payload_path)
        print(f'browser_import: received a {kind!r} submission, opening a review window...',
              flush=True)
        command = [sys.executable]
        if not getattr(sys, 'frozen', False):
            command.append(self._script_path)
        command.extend([f'--confirm-{kind}', str(payload_path), self._db_path, self._reports_folder])
        self._children = [c for c in self._children if c.poll() is None]
        state = self._auto.state()
        self._advance_generation = state['revision'] if state['enabled'] else None
        self._advance_session = self._auto_session if state['enabled'] else None
        self._advance_url = self._window.get_current_url() if state['enabled'] else None
        self._manual_continuation = not state['enabled']
        if not state['enabled']:
            # 手動の保存を始めたら、前の自動取り込みの完了で窓を閉じない。保存が終わった時点で閉じていた（2026-10-31）。
            self._completed = None
        self._children.append(subprocess.Popen(command, env={**os.environ,
            'DATABASE_ADVANCE_SIGNAL': str(self._signal_path),
            UNATTENDED_ENV: '1' if self.following() or state['enabled'] else '0',
            GRAPHLESS_ENV: json.dumps(sorted(self._graphless)),
            'DATABASE_CAPTURE_TABLES_ONLY': '1' if self._tables_only else '0'}))
        self._saves_started += 1


def _load_payload(payload_path):
    try:
        payload = json.loads(Path(payload_path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return None, f'データの形式が不正です：{exc}'
    if not isinstance(payload, dict):
        return None, 'データの形式が不正です。'
    if payload.get('error'):
        return None, payload['error']
    return payload, None


class _OnDemandRoot:
    """The parent window, built only if something actually has to be shown.

    Creating a Tk root costs ~80ms, and the graph path usually shows nothing
    at all (auto-save, or a successful table import), so paying for it on
    every single rack was the largest remaining part of the wait between
    racks. Error dialogs and the confirmation dialog ask for it through
    ``get()``, which builds and fronts it the first time.
    """

    def __init__(self, tk):
        self._tk = tk
        self._root = None

    def get(self):
        if self._root is None:
            self._root = _stub_root(self._tk)
            _bring_to_front(self._root)
        return self._root


def _stub_root(tk):
    """A parent window for a single dialog that must stay a real window.

    ``root.withdraw()`` (and ``.iconify()``) looked like the right way to
    keep this invisible, but on this Windows/Tk build it silently breaks
    ``Toplevel.transient(root)``: the child is created without error and
    ``wait_window`` blocks on it forever, yet it never actually paints --
    confirmed by reproducing it directly (see the investigation that found
    this). Keeping the root mapped -- just 1x1 and borderless, tucked in the
    corner -- avoids that while staying effectively invisible.
    """
    root = tk.Tk()
    root.overrideredirect(True)
    root.geometry('1x1+0+0')
    return root


# 自動取り込み（続けて取るSAOを含む）の保存の処理か。人が見ていないので、エラーの画面を開いて待たず、窓へ知らせる
# （画面が開いたままだと、窓は「保存処理中」のまま朝まで止まる。2026-12-27 から自動取り込みの全部）。
# 名前は、前の版で開いたままの窓とも通じるよう変えない。
UNATTENDED_ENV = 'DATABASE_SAO_FOLLOW'

# 窓が「サイトにグラフが無い」と確かめた台を、保存の処理へ渡す。保存のあとの「次の台」で同じページを開き直さないため。
GRAPHLESS_ENV = 'DATABASE_GRAPHLESS'


def graphless_from_env(store, day):
    import os
    try:
        return {rack for saved_store, saved_day, rack in json.loads(os.environ.get(GRAPHLESS_ENV) or '[]')
                if (saved_store, saved_day) == (store, day)}
    except (TypeError, ValueError):
        return set()


def _show_error(messagebox, root, title, text, db_path, where):
    """保存の確認画面のエラー。表示は閉じると消えるので、data/errors.log にも残す（2026-11-01、入れ替えの日の調査用）。"""
    error_log.note(Path(db_path).parent, where, f'{title}：{text}')
    if os.environ.get(UNATTENDED_ENV) == '1':
        _write_advance_signal(f'{title}：{text}', failed=True)
        return
    messagebox.showerror(title, text, parent=root.get())


def _confirm_table(payload_path, db_path, reports_folder):
    """Standalone process: save one table submission, then exit.

    No review step: this reads the site's own HTML table directly (not OCR),
    so there is nothing for a person to correct -- build_table_rows already
    refuses anything it cannot trust (wrong headers, duplicate racks, wrong
    kind_code, ...). The user asked for "take in the table" to just mean
    "saved", matching that a save-then-confirm click was pure friction here.
    """
    import tkinter as tk
    from tkinter import messagebox

    payload, error = _load_payload(payload_path)
    root = _OnDemandRoot(tk)
    if error:
        _show_error(messagebox, root, '取り込みできません', error, db_path, 'meruhen.save.table')
        return
    if pachinko.is_pachinko_table(payload.get('matrix')):
        # 4円パチンコの台一覧（pachinko.py）。スロットとは別のファイルに保存し、次の台へは移らない。
        try:
            # 設定付きの「SAO」だけは、全部の台を別の記録（sao.sqlite3）に残す（meruhen_sao.py、2026-12-23）。
            found = meruhen_sao.save_list(payload, Path(db_path).parent)
            message, next_url = found or pachinko.save_table(payload, db_path)
            _write_advance_signal(message, next_url=next_url, finished=bool(found) and meruhen_sao.finished(*found))
        except (pachinko.PachinkoError, ValueError) as exc:
            _show_error(messagebox, root, '取り込みできません', str(exc), db_path, 'pachinko.save.table')
        return
    try:
        rows, day, machine = build_table_rows(payload)
    except (TableExtractionError, ValueError) as exc:
        _show_error(messagebox, root, '取り込みできません', str(exc), db_path, 'meruhen.save.table')
        return
    if is_excluded_machine(payload.get('store'), machine):
        _write_advance_signal(f'{machine}は取り込みの対象外です。保存しませんでした。')
        return
    db = PatientStore(db_path)
    try:
        location = payload['store']
        saved_rows = [dict(store=location, kind_code=21, day=day, machine=machine,
                            rack=r['rack'], bb=r['bb'], rb=r['rb'], games=r['games'],
                            previous_start=r['previous_start'], max_hold=r['max_hold'],
                            source_url=payload.get('source_url'),
                            captured_at=now_stamp(),
                            # "次の未取り込み台へ" follows this link; without it saved rows
                            # can never be jumped to.
                            detail_url=r.get('detail_url'))
                      for r in rows]
        data_dir = Path(db_path).parent
        keys = [(r['store'], r['day'], r['machine'], int(r['rack'])) for r in saved_rows]
        previous = db.run(lambda store: store.payload_map(keys))
        db.run(lambda store: store.save(saved_rows))
        remember_for_undo(db.store, data_dir, f'{machine}の一覧{len(saved_rows)}台', saved_rows,
                          previous=previous)
        db.note_waits(f'{machine}の一覧{len(saved_rows)}台')
        import os
        if os.environ.get('DATABASE_CAPTURE_TABLES_ONLY') == '1':
            warning = db.run(lambda store: duplicate_warning(store, day, location, machine))
            message = f'{len(saved_rows)}台の表を保存しました。グラフを省略して次の機種を探します。'
            _write_advance_signal(' '.join(p for p in (message, warning) if p),
                                  next_url=machine_list_url(location, day, after=machine),
                                  rack_scope=[int(r['rack']) for r in rows],
                                  rack_scope_identity=dict(store=location, day=day, machine=machine))
            return
        # 自動バックアップは保存のたびではなく、内部ブラウザを閉じたときに1回だけ
        # 取る（run_session）。全データの書き出しは記録が増えるほど重くなり、
        # 1台ごとに待たされるようになるため。
        # No confirmation click here on purpose: nothing about "it saved" needs
        # a decision, and this happens once per machine (not once per rack),
        # so the browser's own status line is enough feedback. It also moves
        # straight on to the first rack that still lacks a graph.
        rack_scope = [int(r['rack']) for r in rows]
        step = db.run(lambda store: _next_step(store, day, machine, location, None, rack_scope=rack_scope,
                                               graphless=graphless_from_env(location, day)))
        head = f'{len(saved_rows)}台を保存しました。'
        no_hit = sum(1 for r in saved_rows if no_hits(r) and not no_hit_graph_wanted({**r, 'day': day}))
        if no_hit:
            head += f'大当たり0回の{no_hit}台はグラフを省略します。'
        if step['kind'] == 'next':
            head += f"最初の未取り込み台へ移動します。{step['text']}"
        else:
            head += step['text']
        warning = db.run(lambda store: duplicate_warning(store, day, location, machine))
        _write_advance_signal(' '.join(part for part in (head, warning) if part),
                              next_url=step['url'], rack_scope=rack_scope,
                              rack_scope_identity=dict(store=location, day=day, machine=machine))
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        _show_unexpected(messagebox, root, db_path, exc)
    finally:
        db.close()


def _confirm_graph(payload_path, db_path, reports_folder):
    """Standalone process: review and save one graph submission, then exit."""
    import tkinter as tk
    from tkinter import messagebox

    payload, error = _load_payload(payload_path)
    root = _OnDemandRoot(tk)
    if error:
        _show_error(messagebox, root, '取り込みできません', error, db_path, 'meruhen.save.graph')
        return
    db = PatientStore(db_path)
    try:
        try:
            context = db.run(lambda store: build_graph_context(payload, store))
        except (GraphExtractionError, ValueError) as exc:
            # スロットの一覧に無い台：取り込み済みの4円パチンコの台なら、パチンコの記録に足す（pachinko.py）。
            try:
                found = meruhen_sao.save_rack(payload, Path(db_path).parent)
            except ValueError as problem:
                _show_error(messagebox, root, '取り込みできません', str(problem), db_path, 'sao.save.graph')
                return
            if found:
                _write_advance_signal(found[0], next_url=found[1], finished=meruhen_sao.finished(*found))
                return
            if pachinko.graph_target(payload, db_path) is not None:
                _save_pachinko_graph(payload, db_path, root, messagebox)
                return
            _show_error(messagebox, root, '取り込みできません', str(exc), db_path, 'meruhen.save.graph')
            return
        if is_excluded_machine(context['store'], context['machine']):
            _write_advance_signal(f"{context['machine']}は取り込みの対象外です。保存しませんでした。")
            return
        curve = render_curve_image(context['points'], context['baseline_y'],
                                    context['width'], context['height'])
        # グラフを読めた時点で保存する。点の手修正・採点確定画面は出さず、
        # 保存後に次の個別台へ進む。線やゼロ線を読めない場合だけ上の例外で止める。
        result = graph_measurement_result(context, curve)
        stats = dict(games=context['games'], bb=context['bb'],
                     rb=context['rb'], max_hold=context['max_hold'])
        row = dict(store=context['store'], kind_code=21, day=context['day'],
                   machine=context['machine'], rack=context['rack'],
                   source_url=context.get('source_url'), graph_measurement=result)
        row.update(stats)
        row['captured_at'] = now_stamp()
        data_dir = Path(db_path).parent
        key = (row['store'], row['day'], row['machine'], int(row['rack']))
        previous = db.run(lambda store: store.payload_map([key]))
        db.run(lambda store: store.save([row]))
        remember_for_undo(db.store, data_dir, f"{context['rack']}番台のグラフ", [row],
                          previous=previous)
        db.note_waits(f"{context['rack']}番台のグラフ")
        # 自動バックアップは内部ブラウザを閉じたときに1回だけ（run_session）。
        # No OK-click confirmation here on purpose -- with dozens of racks to
        # get through, a popup per rack was pure friction for a fact that
        # carries no decision. The next rack's own page loading is the
        # confirmation that this one saved; see the advance-signal watcher
        # in run_session() for how the browser picks this up across processes.
        rack_scope = _clean_rack_scope(payload.get('rack_scope'))
        if rack_scope is None:
            rack_scope = [int(context['rack'])]
        step = db.run(lambda store: _next_step(store, context['day'], context['machine'], context['store'],
                                               context['rack'], rack_scope=rack_scope,
                                               graphless=graphless_from_env(context['store'], context['day'])))
        direction = '上昇' if context['points'][-1][1] < context['baseline_y'] else '下降'
        saved = (f"{context['rack']}番台を保存しました"
                 f"（{context['games']}G・BIG{context['bb']}・REG{context['rb']}・終点{direction}）。")
        parts = [saved, step['text']]
        if step['kind'] == 'machine_done' and db.run(lambda store: day_fully_graphed(store, context['day'])):
            # ウィンドウは開かない。案内だけ出す（まとめはメイン画面から開く）。
            parts.append('この日の取り込み済みの台はすべて完了しました。')
        parts.append(db.run(lambda store: duplicate_warning(
            store, context['day'], context['store'], context['machine'], context['rack'])))
        _write_advance_signal(' '.join(part for part in parts if part), next_url=step['url'])
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        _show_unexpected(messagebox, root, db_path, exc)
    finally:
        db.close()


def _save_pachinko_graph(payload, db_path, root, messagebox):
    """パチンコの台のページを保存する（グラフはスロットと同じ形で残す）。"""
    try:
        points = _curve_points(payload.get('points'))
        baseline_y = payload.get('baseline_y')
        if baseline_y is None:
            raise GraphExtractionError('ゼロ線を検出できません。')
        baseline_y = float(baseline_y)
        width = payload.get('width') or (points[-1][0] + 10)
        height = payload.get('height') or (max(y for _, y in points) + 20)
        context = dict(points=points, auto=auto_four_points(points, baseline_y, width))
        measurement = graph_measurement_result(context, render_curve_image(points, baseline_y, width, height))
        message, next_url = pachinko.save_graph(payload, db_path, measurement)
        _write_advance_signal(message, next_url=next_url)
    except (GraphExtractionError, pachinko.PachinkoError, ValueError) as exc:
        _show_error(messagebox, root, '取り込みできません', str(exc), db_path, 'pachinko.save.graph')


# 本体DBの書き込み・写しを待つ秒数（2026-11-24 利用者「保存の待ちは10秒」。既定の5秒では、2窓運用で片方の窓が閉じたときの
# バックアップ〔約509MBの写し〕や日次学習の写しと保存が重なり、database is locked で保存に失敗して自動取り込みが止まった
# 記録がある：errors.log の 11/12 0:01・11/21 7:40）。
MERUHEN_DB_WAIT = 10.0
# 本体DBが使用中で10秒待っても書けないときは、ダイアログで止めずに、少し待って同じ手順だけをやり直す。全体でこの秒数まで
# （2026-12-04 利用者「Aで、大量同時取込にも対応させてね」）。6窓の同時取り込み中に、書き出しが約509MBの本体DBを一度に写す
# 間や日次学習の確認と重なり、10秒では足りず保存が止まった（errors.log 12/4 0:30:14・0:39:21・0:39:57）。
# 窓どうしが同じ間合いでぶつかり続けないよう、やり直すまでの秒数はばらつかせる。
MERUHEN_DB_BUSY_LIMIT = 300.0
FINISHED_NAME = 'meruhen-capture-finished.json'


def db_busy(error) -> bool:
    """SQLite の「使用中」（database is locked・busy）の失敗か。"""
    import sqlite3
    if not isinstance(error, sqlite3.OperationalError):
        return False
    code = getattr(error, 'sqlite_errorcode', None)
    if isinstance(code, int):
        return code & 0xFF in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
    text = str(error).lower()
    return 'locked' in text or 'busy' in text


class PatientStore:
    """保存の処理の間だけ本体DBを開いておく。使用中で失敗したら閉じ、少し待って開き直し、その手順だけをやり直す。

    手順は1つずつ ``run`` に渡す（前の値を読む・保存する・次の台を探す）。保存が済んだあとに次の台を探すのが失敗しても、
    保存をやり直さない。取り消し用の控えは、最初に読んだ前の値のまま書く。"""

    def __init__(self, db_path, *, limit=None, sleep=None, clock=monotonic, pause=None):
        import random
        import time
        self.db_path = db_path
        self.limit = MERUHEN_DB_BUSY_LIMIT if limit is None else limit
        self._sleep = time.sleep if sleep is None else sleep
        self._clock = clock
        self._pause = random.uniform if pause is None else pause
        self._started = clock()
        self.store = None
        self.waits = 0

    def run(self, action):
        while True:
            try:
                if self.store is None:
                    self.store = Store(self.db_path, timeout=MERUHEN_DB_WAIT)
                return action(self.store)
            except Exception as error:
                if not db_busy(error):
                    raise
                self.close()
                left = self.limit - (self._clock() - self._started)
                if left <= 0:
                    raise
                self.waits += 1
                # 1〜2秒から、やり直すほど長く（最大1〜6秒）。窓ごとにばらつく。
                self._sleep(max(0.0, min(left, self._pause(1.0, 1.0 + min(self.waits, 5)))))

    def elapsed(self):
        return self._clock() - self._started

    def note_waits(self, what):
        if self.waits:
            error_log.note(Path(self.db_path).parent, 'meruhen.save.db_busy',
                           f'{what}：本体DBが使用中のため{self.waits}回やり直し、{self.elapsed():.0f}秒後に保存しました')

    def close(self):
        store, self.store = self.store, None
        if store is not None:
            try:
                store.close()
            except Exception:  # noqa: BLE001 - 失敗した接続を閉じるだけ
                pass


def _show_unexpected(messagebox, root, db_path, exc):
    """保存の確認画面の最後の手段。使用中のまま待ちきれなかったときは、そうと分かる文で出す。"""
    busy = db_busy(exc)
    error_log.record(Path(db_path).parent, 'meruhen.save.db_busy_gave_up' if busy else 'meruhen.save.unexpected', exc)
    if os.environ.get(UNATTENDED_ENV) == '1':
        _write_advance_signal(f'保存できませんでした：{exc.__class__.__name__}: {exc}', failed=True)
        return
    if busy:
        minutes = round(MERUHEN_DB_BUSY_LIMIT / 60)
        messagebox.showerror('保存できませんでした', (
            f'本体DBがほかの処理で{minutes}分使われたままで、この台を保存できませんでした（{exc}）。\n'
            'それまでに保存した分はそのまま残っています。自動取り込みを始め直すと、この台から取り直します。'),
            parent=root.get())
        return
    messagebox.showerror('予期しないエラー', f'{exc.__class__.__name__}: {exc}', parent=root.get())


def clean_window_id(window_id) -> str | None:
    """2窓同時運用で知らせのファイルを分ける窓ID（英数字・_- のみ。site777_browser と同じ規則）。"""
    if not isinstance(window_id, str):
        return None
    value = window_id.strip()
    return value if re.fullmatch(r'[A-Za-z0-9_-]{1,40}', value) else None


def finished_path(data_dir, window_id=None) -> Path:
    """完了の知らせのファイル。窓IDがあれば窓ごと（2026-11-24 利用者「窓ごとに知らせるようにして」。
    以前は全窓で1つで、2窓だとログ欄の完了の行が別の窓に出る・2つ目の窓を開いたときに1つ目の知らせを消していた）。"""
    wid = clean_window_id(window_id)
    name = FINISHED_NAME if not wid else f'{Path(FINISHED_NAME).stem}-{wid}{Path(FINISHED_NAME).suffix}'
    return Path(data_dir) / name


def close_when_finished(bridge, window, data_dir, window_id=None, starter=None) -> bool:
    """自動取り込みが機種一覧で「未取り込みなし」になり、保存の処理も終わっていれば、結果の文を親画面への知らせに
    残して窓を閉じる（2026-10-30 利用者「各取り込み終わったら停止してほしい」、PCのメルヘン）。閉じたあとの
    バックアップは、今までどおり run_session が保存の処理の終了を待ってから行う。手動の取り込みでは閉じない。"""
    message = bridge._completed
    if (not message or bridge._submit_lock.locked() or bridge._pending_advance is not None
            or any(child.poll() is None for child in bridge._children)):
        return False
    if starter is not None and bridge._follow is None:   # SAOを続けて取った窓は、スロットの完了をもう知らせてある
        if bridge._signal_path.exists():
            return False
        coverage = bridge._completion_coverage
        proof = coverage[2:] if coverage and coverage[:2] == (starter.store, starter.day) else ()
        if not starter.report('done', message, *proof):
            return False
    if bridge.start_follow():
        if starter is not None:
            starter.mark_sao()
        return False
    if bridge._follow is not None:
        bridge._note('sao_follow', event='end', store=bridge._follow.store, result=message[-200:])
        bridge._follow.close()
    if bridge._finish_note is not None:
        try:
            message += bridge._finish_note()
        except Exception as error:  # noqa: BLE001 - 知らせに足す文だけ。作れなくても窓は閉じる
            error_log.record(data_dir, 'table_reread.note', error)
    write_notice(finished_path(data_dir, window_id), message)
    window.destroy()
    return True


def take_finished_message(data_dir, window_id=None) -> str | None:
    """取り込み窓が閉じたあとに親画面が呼ぶ。自動で閉じたときの結果の文を返して知らせを消す（無ければ None）。"""
    return take_notice(finished_path(data_dir, window_id))


def evaluate_with_deadline(dispatch, run, *, timeout=4.0):
    """スクリプトが失敗・中断された場合も、結果を待つ監視を解放する。"""
    finished = threading.Event()
    result = []

    def complete(value=None, *, error=None):
        result.append((value, error))
        finished.set()

    def start():
        if finished.is_set():
            return  # UIに届く前に時間切れになった操作を後から実行しない。
        try:
            run(complete)
        except Exception as error:
            complete(error=error)

    dispatch(start)
    if not finished.wait(timeout):
        finished.set()
        raise TimeoutError('取り込み画面の操作への応答を待ちましたが、時間切れになりました。')
    value, error = result[0]
    if error is not None:
        raise error
    return value


def install_bounded_webview2_evaluation(window):
    """WebView2 で、失敗した結果も返し、監視を無期限に待たせない。"""
    from System import Action, String
    from System.Threading.Tasks import Task

    browser = window.native.browser
    control = window.native.webview

    def evaluate(script, parse_json):
        def run(complete):
            def result(task):
                try:
                    value = json.loads(task.Result)
                    if parse_json and isinstance(value, str):
                        try:
                            value = json.loads(value)
                        except ValueError:
                            pass
                    complete(value)
                except Exception as error:
                    complete(error=RuntimeError(f'取り込み画面の操作に失敗しました：{error}'))

            control.ExecuteScriptAsync(script).ContinueWith(
                Action[Task[String]](result), browser.syncContextTaskScheduler)

        return evaluate_with_deadline(lambda callback: control.BeginInvoke(Action(callback)), run)

    browser.evaluate_js = evaluate


# SAOだけの窓が、入口の確認（人間認証など）を待つ時間。
SAO_ONLY_WAIT_SECONDS = 600


def run_session(db_path, reports_folder, window_id=None, store=None, bulk=None, slot=0, sao_only=False, reread=False):
    """Open the embedded browser. Table/graph review happens in separate
    processes spawned by :class:`_Bridge`; this also runs one background
    thread that watches for the advance-signal file those processes write
    (see ``_write_advance_signal``), so a confirmed graph's own process can
    still nudge this window on to the next rack without either process
    reaching directly into the other's memory.

    store：最初に開く店（None は今までどおり長町南）。bulk：一括取り込みの {'day', 'direction'}（窓IDが要る）。
    slot：一括取り込みの何番目の窓か（0〜5。窓が重ならないよう少しずつずらす）。
    sao_only：その店の、まだの日のSAOだけを取って閉じる窓（sao_watch.py が抜けを見つけたとき。2026-12-26）。
    reread：bulk の店・日の表だけを読み直して閉じる窓（table_reread.py。2026-12-30）。段取りは一括の窓と同じで、台帳には載せない。
    """
    import threading
    import webview

    window_id = clean_window_id(window_id)
    if bulk is not None and (window_id is None or store is None):
        raise ValueError('一括取り込みの窓には、店と窓IDが要ります。')
    if reread and bulk is None:
        raise ValueError('表の読み直しの窓には、店・日・向きが要ります。')
    registered = bulk is not None and not reread   # 親画面の一括取り込みの台帳に載っている窓
    start_url = BROWSER_URLS[store] if store else DEFAULT_START
    data_dir = Path(db_path).parent
    if registered:
        key = (store, bulk['day'], bulk['direction'])
        if not BulkRegistry(data_dir / BULK_FOLDER).admits(key, window_id):
            return  # 起動元が台帳を確定できなかった窓はサイトを開かない
    take_finished_message(data_dir, window_id)  # 同じ窓IDの古い知らせが残っていれば消す（ほかの窓の分は消さない）
    browser_log = DiagnosticLog(data_dir, BROWSER_LOG)
    window_name = (f'{BULK_STORE_LABELS[store]}の表の読み直し' if reread else bulk_label(store, bulk['direction'])
                   if bulk is not None else 'SAOの取り直し' if sao_only else '単独')

    def note(kind, **data):
        browser_log.write(kind, window=window_name, id=window_id, **data)

    note('start', store=store or 'nagamachiminami', day=bulk['day'] if bulk is not None else None,
         direction=bulk['direction'] if bulk is not None else None, pid=os.getpid())
    starter = None
    window_detail = ''
    if bulk is not None:
        starter = BulkStart(store, bulk['day'], bulk['direction'],
                            table_reread.status_path(data_dir) if reread else bulk_status_path(data_dir, window_id),
                            peers=bulk.get('peers', ()))
        starter.note = note
        window_detail = f'{window_name}・{bulk["day"]}・窓 {window_id}'
        starter.report('preparing', '取り込み窓を開いています')
    layout = load_browser_layout(data_dir, _desktop_rect())
    bridge = _Bridge(db_path, reports_folder, str(Path(__file__).resolve()), layout=layout, start_url=start_url)
    bridge._bulk = starter is not None
    if reread:
        day = bulk['day']
        before = table_reread.numbers(data_dir, store, day)
        bridge._tables_only = bridge._tables_only_auto = True
        bridge._reread = (day, table_reread.floor(day))
        bridge._finish_note = lambda: '　' + table_reread.difference(before, table_reread.numbers(data_dir, store, day))
    bridge._note = note
    bridge._starting = starter is not None or sao_only
    bridge._on_reopen = starter.reopened if starter is not None else None
    placement = dict(layout['window'])
    title = 'database ブラウザ取り込み'
    if starter is not None:
        title += f'（{window_name}）'
        starter.flash = lambda on, title=title: flash_taskbar(title, on)
        # 窓がちょうど重ならないよう、何番目かで少しずつずらす（タスクバーの題名でも選べる）。
        offset = 32 * max(0, min(int(slot), 8))
        if placement.get('x') is not None:
            placement['x'] = placement['x'] - offset
            placement['y'] = max(0, placement['y'] - offset)
    bridge._flash = lambda on: flash_taskbar(title, on)
    window = webview.create_window(title, start_url,
                                    width=placement['width'], height=placement['height'],
                                    x=placement['x'], y=placement['y'], js_api=bridge)
    bridge._window = window
    # 動かした・大きさを変えた窓の配置を覚えておき、閉じたときに保存する。
    window.events.moved += lambda x, y: bridge._note_window(x=x, y=y)
    window.events.resized += lambda width, height: bridge._note_window(width=width, height=height)
    window.events.before_load += bridge._loading

    load_serial = [0]  # 読み込み完了の知らせの通し番号（待っている間に別の文書へ替わったかを見る）
    overlay_retry_at = [None]

    def inject_overlay(serial):
        if serial != load_serial[0]:
            return
        revision = bridge._connection.revision
        overlay_retry_at[0] = None
        try:
            current = window.get_current_url() or ''
            local_error_page = starter is None and current.startswith('data:')
            if bridge._connection.showing_error or not (local_error_page or is_allowed_url(current)):
                return
            # 準備を読んだ直後に次のページへ移る場合も、同じスクリプトの中でAPIをもう一度確認する。
            layout = json.dumps(bridge._layout['overlay'])
            installed = window.evaluate_js('(() => {if (!' + ready_script('get_auto_capture')
                                           + ') return false; window.__databaseLayout = ' + layout
                                           + ';\n' + OVERLAY_JS + '\n'
                                           + "return !!document.getElementById('database-overlay');})()")
            if serial == load_serial[0] and revision == bridge._connection.revision and installed is True:
                learn_kind_from_page(window, current)
                bridge._loaded(current)
                return
        except Exception as error:  # noqa: BLE001 - 画面準備の途中なら次の回で見直す
            error_log.record(data_dir, 'meruhen.overlay', error, detail=window_detail)
        if serial == load_serial[0]:
            overlay_retry_at[0] = monotonic() + 1

    def install_overlay():
        load_serial[0] += 1
        overlay_retry_at[0] = None
        serial = load_serial[0]
        try:
            current = window.get_current_url() or ''
        except Exception as error:  # noqa: BLE001 - URLが読めないときは何も足さない
            error_log.record(Path(db_path).parent, 'meruhen.overlay.url', error)
            return
        if bridge._connection.showing_error:
            return
        if current and not current.startswith('data:') and not is_allowed_url(current):
            # 単独の窓は店の入口へ戻す。一括の窓に表示された認証・確認ページは、移動で上書きしない。カードも入れない
            # （続けてSAOを取っている間のCookieの案内だけは戻す）。
            back = bridge._outside_page(current) if starter is None or bridge.following() else None
            if back is not None:
                window.load_url(back)
            return
        # 重いときにページ・APIの準備より先に入れて失敗し、その画面で止まっていた（2026-11-30）。そろうまで待つ。
        ready = wait_until_ready(window, 'get_auto_capture', lambda: load_serial[0] == serial)
        if ready is True:
            inject_overlay(serial)
        elif ready is False:
            overlay_retry_at[0] = monotonic() + 1

    stop = threading.Event()
    window.events.closed += stop.set

    def release_follow():
        # 閉じたあとも書き出しが終わるまで処理は残る。その間も受け持ちの鍵を持つと、ほかの窓が「誰かが取っている」と
        # 見て閉じ、SAOが抜ける（2026-12-26）。
        if bridge._follow is not None:
            bridge._follow.close()
    window.events.closed += release_follow
    def stop_auto_capture():
        bridge.set_auto_capture(False, bridge.get_auto_capture()['seconds'])
    window.events.closed += stop_auto_capture

    sao_deadline = [monotonic() + SAO_ONLY_WAIT_SECONDS if sao_only else None]

    def begin_sao_only():
        """入口のページが開けたら、スロットが終わったのと同じ段取りでSAOへ進む。確認の画面なら済むまで、開けなかったときは
        開き直せるまで待つ（2026-12-27：HTTP 500 の画面を「開けた」とみなし、SAOを1台も取らずに閉じていた）。"""
        failed = bridge._connection.failure or bridge._browser_failure
        ready = not failed and bridge._overlay_ready.is_set() and window.evaluate_js(
            'window.__databaseAutoWaitReason ? !window.__databaseAutoWaitReason() : false') is True
        if ready:
            sao_deadline[0] = None
            bridge._slots_done, bridge._completed = store, 'SAOだけを取り直す窓です。'
        elif monotonic() >= sao_deadline[0] or bridge._gave_up:
            sao_deadline[0] = None
            reason = bridge._gave_up or '確認の画面が済みませんでした。'
            error_log.note(data_dir, 'sao.follow', f'{STORE_NAMES[store]}：入口から進めず、SAOを取り直せませんでした：{reason}')
            bridge._completed = f'SAOを取り直せませんでした：{reason}'

    def watch_advance_signal():
        while not stop.wait(0.1 if bridge.get_auto_capture()['enabled'] else 0.35):
            try:
                bridge._check_resume()
            except Exception as error:  # noqa: BLE001 - 読み込み直せなくても見張りは続ける（次は1分後）
                bridge._resume.alive()
                error_log.record(data_dir, 'meruhen.auto.resume', error, detail=window_detail)
            may_capture = starter is None or bridge._follow is not None
            if may_capture:
                try:
                    bridge.check_person()
                except Exception as error:  # noqa: BLE001 - 知らせだけ。失敗しても取り込みは続ける
                    error_log.record(data_dir, 'meruhen.auto.person', error, detail=window_detail)
            if starter is not None and not may_capture and starter.quiet(bridge):
                # 確かめを間引く回。保存中は、次の取り込みの時刻を保存の終わりから数え直す（_auto_tick と同じ）。
                if any(child.poll() is None for child in bridge._children):
                    bridge._auto.due(busy=True)
                continue
            if starter is not None and not may_capture:
                try:
                    may_capture = starter.step(bridge, window)
                    if starter.person:
                        bridge._resume.alive()  # 人の確認を待っている間は、止まったと数えない
                except Exception as error:  # noqa: BLE001 - 段取りの失敗は次の回に見直す
                    error_log.record(data_dir, 'meruhen.bulk.step', error, detail=window_detail)
            try:
                if sao_deadline[0] is not None:
                    begin_sao_only()
                bridge.check_follow()
                if may_capture and not bridge._poll_advance():
                    bridge._auto_tick()
            except Exception as exc:
                error_log.record(data_dir, 'meruhen.auto.tick', exc, detail=window_detail)
                state = bridge.get_auto_capture()
                if state['enabled']:
                    bridge._auto.pause('ON・待機：' + str(exc), state['revision'])
            try:
                if close_when_finished(bridge, window, data_dir, window_id, starter):
                    return
            except Exception as error:  # noqa: BLE001 - 閉じられなくても見張りは続ける
                error_log.record(Path(db_path).parent, 'meruhen.auto.close', error)
            if overlay_retry_at[0] is not None and monotonic() >= overlay_retry_at[0]:
                inject_overlay(load_serial[0])

    native_handlers = []

    def failed():
        connection = bridge._connection
        with connection.lock:
            if not connection.failure:
                return
            revision = connection.revision
        bridge._overlay_ready.clear()

        def show():
            with connection.lock:
                if stop.is_set() or revision != connection.revision or not connection.failure or connection.showing_error:
                    return
            # No AutoCapture lock or UI wait inside a native callback.
            message = bridge._connection_failed()
            if message is not None and not present_connection_failure(
                    window, connection, revision, title='メルヘン', message=message):
                bridge._render_auto()
        threading.Thread(target=show, name='meruhen-connection-error', daemon=True).start()

    def navigation_started():
        bridge._overlay_ready.clear()
        bridge._refused = bridge._browser_failure = None  # 新しいページを開き始めた＝表示部分は作り直される

    def observe(kind, **data):
        # WebView2 の UI の呼び出しの中なので、待つ処理はしない（記録と印だけ）。
        if kind == 'process_failed':
            message = browser_failure_message(data)
            if message is not None:
                bridge._browser_failure = message
                bridge._browser_gone |= data.get('process') == 'BrowserProcessExited'
                error_log.note(data_dir, 'meruhen.browser.process_failed',
                               f'{message}（{data.get("process")}・{window_detail or window_name}）')
        elif kind == 'http_refused' and data.get('status') == 429:
            bridge._refused = 429  # アクセスが多すぎると断られた。このページが止まっても、読み込み直さない
        note(kind, **data)

    def install_native():
        # 単独の窓も同じ（2026-12-26）。移動と重なって失敗した操作の返事を待ち続け、窓が止まったまま残り得た。
        install_bounded_webview2_evaluation(window)
        native_handlers.extend(install_webview2_handlers(
            window, bridge._connection, failed, navigation_started, observe=observe))

    if hasattr(window.events, 'before_show'):
        window.events.before_show += install_native
    window.events.loaded += install_overlay
    from pscube_import import use_system_dns
    use_system_dns()
    webview.start(func=watch_advance_signal, gui='edgechromium',
                  private_mode=False, storage_path=str(webview_storage(db_path)))
    # ここまで来た＝窓が閉じた（自動で閉じた・×・中断のどれでも）。来ないまま消えたら、親画面は「予期せず終了」と出す。
    if starter is not None:
        starter.mark_closed()
    if bridge.following() and not bridge._completed:
        note('sao_follow', event='closed_midway', store=bridge._follow.store, result=bridge._auto.state()['message'][:160])
    note('closed', state=starter.state if starter is not None else None,
         message=str(starter.last_message)[:160] if starter is not None else None)
    if bridge._layout['window'].get('x') is not None:
        save_browser_layout(Path(db_path).parent, bridge._layout)
    saved = getattr(bridge, '_saves_started', 1) > 0
    if not saved and not registered:
        note('backup_skipped', reason='no_saves')
    backup_after_session(bridge._children, db_path, bulk_window_id=window_id if registered else None,
                         saved=saved)


def webview_storage(db_path):
    """Persist shop consent/authentication independently of P's CUBE and SQLite."""
    folder = Path(db_path).resolve().parent / 'meruhen-webview'
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def backup_after_session(children, db_path, *, bulk_window_id=None, saved=True):
    """Take the automatic backup once, after the browser window has closed.

    A review window that is still open finishes (and saves) first, so the
    backup includes it. A failed backup never raises: it is retried on the
    next close, and the saved records are already safe in SQLite.
    saved=False（この窓で保存の処理を1つも起こさなかった）単独の窓は書き出さない（2026-12-07 洗い出し#8。
    12/7 7:20 に、開いただけの単独窓4つを閉じたあと、書き出しが4回重なって17〜73秒ずつかかった）。
    一括の窓は、最後の窓がまとめて書き出す台帳の数え方があるので、今までどおり。
    """
    for child in children:
        try:
            child.wait()
        except Exception:  # noqa: BLE001 - a vanished child has nothing to wait for
            pass
    if bulk_window_id is None and not saved and not children:
        return None
    # 同じ時点の写しから書く（書き出し中に別の処理が台を消しても、台も削除印も無いファイルにしない。2026-11-01）。
    return backup_from_snapshot(db_path, Path(db_path).parent, bulk_window_id=bulk_window_id)


if __name__ == '__main__':
    import sys

    if getattr(sys, 'frozen', False):
        executable_dir = Path(sys.executable).resolve().parent
        root = next(
            (candidate for candidate in (executable_dir.parent, executable_dir.parent.parent, executable_dir)
             if (candidate / 'data').exists() or (candidate / 'app.py').exists()),
            executable_dir,
        )
    else:
        root = Path(__file__).parent
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == '--smoke-local':
        from runtime_smoke import run
        run(sys.modules[__name__], 'meruhen', args[1])
    elif args and args[0] in ('--confirm-table', '--confirm-graph'):
        payload_arg, db_arg, reports_arg = args[1], Path(args[2]), Path(args[3])
        target = _confirm_table if args[0] == '--confirm-table' else _confirm_graph
        target(payload_arg, db_arg, reports_arg)
    else:
        sao_arg, reread_arg = '--sao' in args, '--reread' in args
        positional, store_arg, bulk_arg, slot_arg = parse_session_args([a for a in args if a not in ('--sao', '--reread')])
        if sao_arg and store_arg not in meruhen_sao.FOLLOW_STORES:
            raise ValueError('SAOだけの窓には、店の指定が要ります。')
        db_arg = Path(positional[0]) if len(positional) > 0 else root / 'data' / 'database.sqlite3'
        reports_arg = Path(positional[1]) if len(positional) > 1 else root / 'reports'
        run_session(db_arg, reports_arg, positional[2] if len(positional) > 2 else None,
                    store=store_arg, bulk=bulk_arg, slot=slot_arg, sao_only=sao_arg, reread=reread_arg)
