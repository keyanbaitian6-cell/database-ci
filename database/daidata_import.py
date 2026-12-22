"""台データオンライン（P-STATION：101200）の表示済み資料の検証・変換。通信もDB書き込みもしない。"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import xml.etree.ElementTree as ET

import daidata_net

JST = timezone(timedelta(hours=9))
HALL = '101200'
SHOP = 'c740601'
ORIGIN = 'https://daidata.goraggio.com'
GRAPH_WIDTH = 370
GRAPH_HEIGHT = 400
GRAPH_FORMAT = 'daidata-svg-v1'
INDEX_PATH = f'/{HALL}/list'
UNIT_LIST_PATH = f'/{HALL}/unit_list'
TOP_PATH = f'/{HALL}'
RATES_PATH = f'/{HALL}/ballPriceList'
ACCEPT_PATH = f'/{HALL}/accept'
ALLOWED_TABS = frozenset({'list', 'graph'})
UNIT_QUERY_KEYS = ('ballPrice', 'hist_num', 'model', 'ps', 'tab')
INDEX_QUERY_KEYS = ('ballPrice', 'mode', 'ps')
HEADERS = {
    '台番号': 'rack',
    '累計スタート': 'games',
    'BB回数': 'bb',
    'RB回数': 'rb',
    'ART回数': 'at_art',
    '最大持ち玉': 'my',
}
_ISO_DAY = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_GRAPH_UUID = re.compile(r'graph-uuid-[0-9a-f]+')
_NUM_PAIR = re.compile(r'(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)')


def valid_day(value) -> bool:
    if not isinstance(value, str) or not _ISO_DAY.fullmatch(value):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def page_kind(raw) -> str | None:
    """正規化済みまたは生URLからページ種別を返す（対象外は None）。"""
    if not isinstance(raw, str) or not raw.strip():
        return None
    u = urlsplit(raw)
    if u.scheme != 'https' or u.netloc != 'daidata.goraggio.com' or u.username or u.password:
        return None
    path = u.path.rstrip('/') or '/'
    if path == TOP_PATH:
        return 'top'
    if path == RATES_PATH:
        return 'rates'
    if path == INDEX_PATH:
        return 'index'
    if path == UNIT_LIST_PATH:
        q = dict(parse_qsl(u.query, keep_blank_values=True))
        tab = q.get('tab', 'list')
        if tab == 'graph':
            return 'graphs'
        if tab == 'list':
            return 'list'
    return None


def source_url(raw, kind=None) -> str:
    """P-STATION（101200）・20円スロットのURLを確認し、表記揺れを正規化する。"""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError('台データオンラインの出典URLがありません。')
    u = urlsplit(raw)
    if u.scheme != 'https' or u.netloc != 'daidata.goraggio.com' or u.username or u.password:
        raise ValueError('P-STATIONの台データオンラインの出典を確認できません。')
    path = u.path.rstrip('/') or '/'
    pairs = parse_qsl(u.query, keep_blank_values=True)
    keys = [k for k, _ in pairs]
    if len(set(keys)) != len(keys):
        raise ValueError('出典URLの項目が重複しています。')
    values = dict(pairs)

    if path == INDEX_PATH:
        detected = 'index'
        if (values.get('mode') != 'psModelNameSearch'
                or values.get('ps') != 'S'
                or values.get('ballPrice') not in (None, '20.00')):
            raise ValueError('P-STATIONの20円スロットの機種一覧を確認できません。')
        kept = [('mode', 'psModelNameSearch'), ('ps', 'S')]
        if values.get('ballPrice') == '20.00':
            kept.append(('ballPrice', '20.00'))
    elif path == UNIT_LIST_PATH:
        tab = values.get('tab', 'list')
        if tab not in ALLOWED_TABS:
            raise ValueError('対応していない表示タブです（リスト表示・グラフ表示のみ対象）。')
        detected = 'graphs' if tab == 'graph' else 'list'
        model = values.get('model', '')
        hist = values.get('hist_num') or None   # 当日の台一覧のタブは hist_num= （空）で送る。無いのと同じ（当日）
        if (values.get('ps') != 'S'
                or values.get('ballPrice') != '20.00'
                or not model.strip() or len(model) > 200
                or (hist is not None and not re.fullmatch(r'[0-7]', hist))):
            raise ValueError('P-STATIONの20円スロットの機種・日付URLを確認できません。')
        kept = [('ballPrice', '20.00'), ('model', model), ('ps', 'S')]
        if hist is not None:
            kept.append(('hist_num', hist))
        if tab != 'list':
            kept.append(('tab', tab))
    elif path == TOP_PATH:
        detected = 'top'
        kept = []
    elif path == RATES_PATH:
        detected = 'rates'
        if values.get('ps') != 'S':
            raise ValueError('スロットの貸玉一覧を確認できません。')
        kept = [('ps', 'S')]
    else:
        raise ValueError('P-STATIONの20円スロットの出典を確認できません。')

    if kind is not None and detected != kind:
        raise ValueError('期待した種類のページではありません。')
    return urlunsplit((u.scheme, u.netloc, path, urlencode(sorted(kept)), ''))


def same_page(first, second) -> bool:
    """URLを文字列のまま比べず、正規化済みの出典URLで同一ページ判定を行う。"""
    try:
        return source_url(first) == source_url(second)
    except (TypeError, ValueError):
        return False


def _integer(value, label, nullable=False):
    if nullable and value in (None, '', '-', '--', '－', '—'):
        return None
    if isinstance(value, str):
        cleaned = value.strip()
        if nullable and cleaned in ('', '-', '--', '－', '—'):
            return None
        if re.fullmatch(r'(?:\d+|\d{1,3}(?:,\d{3})+)', cleaned):
            value = int(cleaned.replace(',', ''))
    if type(value) is not int or not 0 <= value <= 1000000:
        raise ValueError(f'{label}の数値が不明または不正です。0に置き換えず保存を止めました。')
    return value


def _without_data(row: dict) -> bool:
    """累計スタートに数字がなく、BB・RB・ART・最大持ち玉も空または0だけの台か。"""
    games = row.get('games')
    if type(games) is int:
        return False
    if not isinstance(games, str) or re.search(r'\d', games):
        return False
    for key in ('bb', 'rb', 'at_art', 'my'):
        v = row.get(key)
        if v is None:
            continue
        if type(v) is int:
            if v != 0:
                return False
            continue
        if not isinstance(v, str) or (re.search(r'\d', v) and v.strip() != '0'):
            return False
    return True


def unit_records(payload, target_day, absent=None):
    """表示中の全台データ（リスト表示またはグラフ表示）を検証する。未知の数値は0で補わない。"""
    kind = payload.get('kind')
    if kind not in ('list', 'graphs'):
        raise ValueError('台一覧・グラフ一覧の資料ではありません。')
    url = source_url(payload.get('url'), kind)
    if not valid_day(target_day) or payload.get('selected_day') != target_day:
        raise ValueError('取り込み日と画面の日付が違います。保存しませんでした。')
    q = dict(parse_qsl(urlsplit(url).query))
    model_id = payload.get('model_id')
    machine = payload.get('machine')
    if q.get('model') != model_id or not isinstance(machine, str) or not machine.strip():
        raise ValueError('機種名・機種パラメータを確認できません。')
    raw_rows = payload.get('units')
    if not isinstance(raw_rows, list) or not raw_rows or len(raw_rows) > 500:
        raise ValueError('台の数値一覧がありません。')

    result, seen = [], set()
    for item in raw_rows:
        if not isinstance(item, dict):
            raise ValueError('台の行形式が不正です。')
        if absent is not None and _without_data(item):
            rack = _integer(item.get('rack'), 'rack')
            if rack < 1 or rack in seen:
                raise ValueError('台番号の重複または不正があります。')
            seen.add(rack)
            absent.append(rack)
            continue
        try:
            record = {
                'rack': _integer(item.get('rack'), 'rack'),
                'games': _integer(item.get('games'), 'games'),
                'bb': _integer(item.get('bb'), 'bb'),
                'rb': _integer(item.get('rb'), 'rb'),
                'at_art': _integer(item.get('at_art'), 'at_art', nullable=True),
                'my': _integer(item.get('my'), 'my', nullable=True),
            }
        except ValueError as error:
            shown = '|'.join(f'{k}={item.get(k)}' for k in ('rack', 'games', 'bb', 'rb', 'at_art', 'my'))[:80]
            raise ValueError(f'{error} [診断] 表示：{shown}') from None
        rack = record['rack']
        if rack < 1 or rack in seen:
            raise ValueError('台番号の重複または不正があります。')
        seen.add(rack)
        result.append(record)
    return result


def parse_svg_graph(svg_text: str):
    """台データオンラインの日別SVGグラフ（370x400）からゼロ線と折れ線座標を抽出する。
    縦軸の数字は表示されないため、ここでは座標だけを保存する（差枚の推定は net_curves と daidata_net）。"""
    if not isinstance(svg_text, str) or not svg_text.strip() or len(svg_text) > 500000:
        raise ValueError('表示済みSVGグラフが不正です。')
    # SVGの中の部品名（graph-uuid-…）は開くたびに変わる。同じグラフが同じハッシュになるよう、そろえてから計算する。
    digest = hashlib.sha256(_GRAPH_UUID.sub('graph-uuid', svg_text).encode('utf-8')).hexdigest()
    source = {
        'format': GRAPH_FORMAT,
        'svg_sha256': digest,
        'width': GRAPH_WIDTH,
        'height': GRAPH_HEIGHT,
    }
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return None, {**source, 'error': 'curve_unknown'}

    if root.tag.split('}')[-1].lower() != 'svg':
        return None, {**source, 'error': 'curve_unknown'}

    vb = (root.attrib.get('viewBox') or '').replace(',', ' ').split()
    if len(vb) != 4:
        return None, {**source, 'error': 'zero_line_unknown'}
    try:
        vx, vy, vw, vh = [float(v) for v in vb]
    except ValueError:
        return None, {**source, 'error': 'zero_line_unknown'}
    if (vx, vy, vw, vh) != (0.0, 0.0, float(GRAPH_WIDTH), float(GRAPH_HEIGHT)):
        return None, {**source, 'error': 'zero_line_unknown'}

    zero_candidates = []
    path_ds = []
    for elem in root.iter():
        tag = elem.tag.split('}')[-1].lower()
        if tag == 'line':
            stroke = (elem.attrib.get('stroke') or '').strip().lower()
            try:
                x1 = float(elem.attrib.get('x1', 'nan'))
                x2 = float(elem.attrib.get('x2', 'nan'))
                y1 = float(elem.attrib.get('y1', 'nan'))
                y2 = float(elem.attrib.get('y2', 'nan'))
            except ValueError:
                continue
            if (stroke == '#808080' and math.isfinite(y1) and y1 == y2
                    and 0.0 <= y1 <= GRAPH_HEIGHT and x1 <= 1.0 and x2 >= GRAPH_WIDTH - 1.0):
                zero_candidates.append(y1)
        elif tag == 'path':
            d = (elem.attrib.get('d') or '').strip()
            if d:
                path_ds.append(d)

    unique_zeros = sorted({round(y, 4) for y in zero_candidates})
    if len(unique_zeros) != 1:
        return None, {**source, 'error': 'zero_line_unknown'}
    zero_y = float(unique_zeros[0])

    if len(path_ds) != 1:
        return None, {**source, 'error': 'curve_unknown'}

    points = []
    for mx, my in _NUM_PAIR.findall(path_ds[0]):
        x, y = float(mx), float(my)
        if not (math.isfinite(x) and math.isfinite(y) and 0.0 <= x <= GRAPH_WIDTH and 0.0 <= y <= GRAPH_HEIGHT):
            return None, {**source, 'error': 'curve_unknown'}
        if points and x < points[-1][0]:
            return None, {**source, 'error': 'curve_unknown'}
        points.append([round(x, 3), round(y, 3)])

    if len(points) < 2 or len(points) > 5000:
        return None, {**source, 'error': 'curve_unknown'}
    return {'kind': 'daily', 'zero_y': zero_y, 'points': points}, source


def _axis(root, width):
    """(ゼロ線の y, 横の目盛り線の y の組)。"""
    zeros, grid = set(), set()
    for elem in root.iter():
        if elem.tag.split('}')[-1].lower() != 'line':
            continue
        try:
            x1, x2, y1, y2 = (float(elem.attrib.get(k, 'nan')) for k in ('x1', 'x2', 'y1', 'y2'))
        except ValueError:
            continue
        if y1 != y2 or x1 > 1.0 or x2 < width - 1.0:
            continue
        if (elem.attrib.get('stroke') or '').strip().lower() == '#808080':
            zeros.add(y1)
        elif 'yshaftdash' in (elem.attrib.get('class') or ''):
            grid.add(y1)
    return zeros, grid


def net_curves(svg_text, week_text, target_day):
    """差枚の推定（daidata_net）に使う日別・7日間の線。[(x, ゼロ線からの高さ)] と、対象日が7日間の何列目か。
    目盛りの線が確かめた位置に無い・対象日が無い・読めないときは None（縮尺を推測しない）。"""
    result = {}
    try:
        for name, text, width, zero, clip in (('day', svg_text, 370, 190.0, 370.0), ('week', week_text, 340, 210.0, 340.0)):
            if not isinstance(text, str) or len(text) > 500000:
                return None
            root = ET.fromstring(text)
            box = [float(v) for v in (root.attrib.get('viewBox') or '').replace(',', ' ').split()]
            zeros, grid = _axis(root, width)
            if (box != [0.0, 0.0, float(width), float(GRAPH_HEIGHT)] or zeros != {zero}
                    or grid != {zero + 45.0 * n for n in (-3, -2, -1, 1, 2, 3)}):
                return None
            paths = [e.attrib.get('d') or '' for e in root.iter() if e.tag.split('}')[-1].lower() == 'path']
            points = [(float(x), zero - float(y)) for x, y in _NUM_PAIR.findall(paths[0])] if len(paths) == 1 else []
            if (not 2 <= len(points) <= 5000 or any(b[0] < a[0] for a, b in zip(points, points[1:]))
                    or any(not 0 <= x <= clip or abs(y) > daidata_net.HALF for x, y in points)):
                return None
            result[name] = [[round(x, 3), round(y, 3)] for x, y in points]
            if name == 'week':
                labels = [t for e in root.iter() if e.tag.split('}')[-1].lower() in ('text', 'tspan')
                          for t in [(e.text or '').strip()] if re.fullmatch(r'\d{1,2}/\d{1,2}', t)]
                days = [tuple(map(int, t.split('/'))) for t in labels]
                wanted = (int(target_day[5:7]), int(target_day[8:10]))
                if len(days) != daidata_net.WEEK_DAYS or days.count(wanted) != 1:
                    return None
                result['column'] = days.index(wanted)
    except (ET.ParseError, ValueError, TypeError):
        return None
    return result


def missing_graph():
    """読み込み直してもSVGグラフが表示されなかった台用（グラフ不明として保存）。"""
    return {
        'graph': None,
        'source_graph': {
            'format': GRAPH_FORMAT,
            'width': GRAPH_WIDTH,
            'height': GRAPH_HEIGHT,
            'svg_sha256': hashlib.sha256(b'').hexdigest(),
            'error': 'curve_unknown',
            'missing': 'svg_not_loaded',
        },
    }


def graph_records(payload, target_day, model_id, expected_racks):
    """グラフ表示ページのSVG群を検証し、{rack: {graph, source_graph}} を返す。"""
    url = source_url(payload.get('url'), 'graphs')
    q = dict(parse_qsl(urlsplit(url).query))
    if (payload.get('selected_day') != target_day
            or q.get('model') != model_id
            or payload.get('model_id') != model_id):
        raise ValueError('グラフの機種・日付が一致しません。')
    graphs = payload.get('graphs')
    if not isinstance(graphs, list) or not graphs or len(graphs) > 500:
        raise ValueError('グラフ一覧の台数を確認できません。')
    result = {}
    for item in graphs:
        if not isinstance(item, dict):
            raise ValueError('グラフの項目形式が不正です。')
        rack = item.get('rack')
        if type(rack) is not int or rack not in expected_racks or rack in result:
            raise ValueError('対象一覧にない台、または重複した台のグラフです。')
        # 空のグラフはここでは通さない（読み込み直し3回・グラフなしの上限を通ったものだけが missing_graph になる）。
        svg = item.get('svg')
        curve, source = parse_svg_graph(svg)
        result[rack] = {'graph': curve, 'source_graph': source}
        curves = net_curves(svg, item.get('week_svg'), target_day) if curve else None
        if curves:
            result[rack]['net_curves'] = curves
    return result


def make_backup(table, rows, graphs, target_day, machine, catalog=(), now=None):
    """出典を保持し、既存P’s CUBEインポートへ渡す補完バックアップを作る。"""
    now = now or datetime.now(JST)
    stamp = now.astimezone(JST).isoformat(timespec='seconds')
    url = source_url(table.get('url'))
    if page_kind(url) not in ('list', 'graphs'):
        raise ValueError('台一覧・グラフ表示の出典URLがありません。')
    # 保存する出典URLは常に tab=graph 正規化形式に統一する（listから保存するケースはないが念のため統一）
    u = urlsplit(url)
    q = dict(parse_qsl(u.query, keep_blank_values=True))
    if 'hist_num' not in q:
        q['hist_num'] = str(table.get('hist_num', '0'))
    q['tab'] = 'graph'
    canonical_url = source_url(urlunsplit((u.scheme, u.netloc, u.path, urlencode(sorted(q.items())), '')), 'graphs')

    if not isinstance(machine, str) or not machine.strip():
        raise ValueError('保存する機種名が不明です。')
    native = next((m for m in catalog if m['store'] == SHOP and m['rate'] == '20' and m['machine'] == machine), None)
    model = dict(native) if native else {
        'store': SHOP, 'rate': '20', 'machine': machine,
        'url': None, 'expected_count': table.get('count') or len(rows),
        'machine_type': None, 'source_site': 'daidata',
    }
    digest = hashlib.sha256(json.dumps({'url': canonical_url, 'day': target_day, 'rows': rows},
                                       ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    records = []
    for row in rows:
        if row['rack'] not in graphs:
            raise ValueError('全台のグラフがそろっていません。')
        graph = {k: v for k, v in graphs[row['rack']].items() if k in ('graph', 'source_graph')}
        curves = graphs[row['rack']].get('net_curves')
        estimate = (daidata_net.estimate(curves['day'], curves['week'], curves['column'], row, machine)
                    if graph['graph'] and curves else None)
        records.append({
            **row,
            'store': SHOP,
            'rate': '20',
            'machine': machine,
            'day': target_day,
            'detail_url': None,
            'observed_at': None,
            'net_medals': None,
            **graph,
            **({'net_estimate': estimate} if estimate else {}),
            'source_site': 'daidata',
            'source_url': canonical_url,
            'source_sha256': digest,
            'source_machine': table['machine'],
            'source_day_label': target_day,
            'source_captured_at': stamp,
        })
    return {
        'format': 'pscube-viewer', 'version': 1, 'kind': 'backup', 'source': 'daidata',
        'import_mode': 'fill_missing', 'machines': [model], 'records': records, 'rack_captures': [],
    }


def validate_record(record):
    """バックアップ復元・別端末でも使う台データオンライン固有の出典と欠損の検証。"""
    source_url(record.get('source_url'), 'graphs')
    if any(k not in record for k in ('my', 'at_art', 'detail_url', 'net_medals', 'observed_at', 'graph')):
        raise ValueError('台データオンラインの欠損値が明示されていません。')
    if (record.get('store') != SHOP or record.get('rate') != '20'
            or record.get('detail_url') is not None or record.get('net_medals') is not None
            or ('net_estimate' in record and not daidata_net.valid(record['net_estimate']))
            or record.get('net_capture') is not None
            or not re.fullmatch(r'[0-9a-f]{64}', str(record.get('source_sha256', '')))
            or not isinstance(record.get('source_machine'), str) or not record['source_machine'].strip()):
        raise ValueError('台データオンラインの出典・店舗・欠損値が不正です。')
    for key in ('my', 'at_art'):
        if record[key] is not None and (type(record[key]) is not int or not 0 <= record[key] <= 1000000):
            raise ValueError('台データオンラインのMYまたはARTが不正です。')
    day = record.get('day')
    if not valid_day(day) or record.get('source_day_label') != day:
        raise ValueError('台データオンラインの日付表記が一致しません。')
    captured = record.get('source_captured_at')
    try:
        dt = datetime.fromisoformat(captured)
    except (TypeError, ValueError) as error:
        raise ValueError('台データオンラインの採取日時が不正です。') from error
    if dt.utcoffset() != timedelta(hours=9) or not 0 <= (dt.astimezone(JST).date() - date.fromisoformat(day)).days <= 9:
        raise ValueError('台データオンラインの採取日と営業日が一致しません。')
    sg = record.get('source_graph')
    if (not isinstance(sg, dict) or sg.get('format') != GRAPH_FORMAT
            or sg.get('width') != GRAPH_WIDTH or sg.get('height') != GRAPH_HEIGHT
            or not re.fullmatch(r'[0-9a-f]{64}', str(sg.get('svg_sha256', '')))):
        raise ValueError('台データオンラインの原グラフ情報が不正です。')
    graph = record.get('graph')
    if graph is None:
        if sg.get('error') not in ('zero_line_unknown', 'curve_unknown'):
            raise ValueError('台データオンラインのグラフ欠損理由がありません。')
        return
    if (not isinstance(graph, dict) or graph.get('kind') != 'daily'
            or type(graph.get('zero_y')) not in (int, float) or not 0 <= graph['zero_y'] <= GRAPH_HEIGHT
            or not isinstance(graph.get('points'), list) or not 2 <= len(graph['points']) <= 5000
            or any(not isinstance(p, list) or len(p) != 2
                   or any(type(v) not in (int, float) or not math.isfinite(v) for v in p)
                   or not (0 <= p[0] <= GRAPH_WIDTH and 0 <= p[1] <= GRAPH_HEIGHT)
                   for p in graph['points'])):
        raise ValueError('台データオンラインのグラフ座標が不正です。')
