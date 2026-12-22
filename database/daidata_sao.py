"""台データオンライン（P-STATION 101200）の設定付きパチンコSAO（4円・1機種）の取り込み（2026-12-23）。

1日1ページ（グラフ表示）だけを開く。回数もグラフも同じページにあるので、台一覧は開かない。
スロットの取り込みが最後まで終わったあと、または SAO のページのカードのボタンで動く（daidata_browser の見張り）。
規約の同意・ログインはしない。アクセスを断られた・読めないときは、その場でやめる（自動でやり直さない）。
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
import json
from pathlib import Path
import random
import re
import time
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit
import xml.etree.ElementTree as ET

import daidata_import as source
import sao

MODEL = 'eｿｰﾄﾞｱｰﾄ･ｵﾝﾗｲﾝ ﾌｧﾝﾄﾑMJ6'
RATE = '4.00'
DAYS = 8                # サイトに残る日数（当日を含む）
READY_SECONDS = 40
WAIT_LOW, WAIT_HIGH = 3.0, 5.0
FIELDS = {'starts': '累計スタート', 'hits': '総大当り', 'first_hits': '初当り', 'chain_hits': '確変当り',
          'max_hold': '最大持ち玉', 'last_start': 'スタート回数'}
_RATE = re.compile(r'1/\d+(?:\.\d+)?')


class SaoError(ValueError):
    pass


def _norm(value):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', str(value or ''))).strip()


def page_url(hist):
    query = {'ballPrice': RATE, 'hist_num': str(int(hist)), 'model': MODEL, 'ps': 'P', 'tab': 'graph'}
    return f'{source.ORIGIN}{source.UNIT_LIST_PATH}?{urlencode(query)}'


def is_sao_page(raw) -> bool:
    """SAOのグラフ表示のページか（URLは項目ごとに見る。文字列のまま比べない）。"""
    u = urlsplit(str(raw or ''))
    q = dict(parse_qsl(u.query, keep_blank_values=True))
    return (u.scheme == 'https' and u.netloc == 'daidata.goraggio.com' and u.path.rstrip('/') == source.UNIT_LIST_PATH
            and q.get('ps') == 'P' and q.get('ballPrice') == RATE and q.get('tab') == 'graph'
            and _norm(q.get('model')) == _norm(MODEL))


def _week(svg, day):
    """週間グラフの線と、列ごとの日。導入から8日たつまでは列の数が少ない。読めなければ None。"""
    if not isinstance(svg, str) or not svg or len(svg) > 500000:
        return None
    try:
        root = ET.fromstring(svg)
    except ET.ParseError:
        return None
    zeros, _ = source._axis(root, 340)
    paths = [e.attrib.get('d') or '' for e in root.iter() if e.tag.split('}')[-1].lower() == 'path']
    labels = [t for e in root.iter() if e.tag.split('}')[-1].lower() in ('text', 'tspan')
              for t in [(e.text or '').strip()] if re.fullmatch(r'\d{1,2}/\d{1,2}', t)]
    labels = list(dict.fromkeys(labels))
    if len(zeros) != 1 or len(paths) != 1 or not 1 <= len(labels) <= DAYS:
        return None
    base, days = date.fromisoformat(day), []
    for label in labels:
        month, number = map(int, label.split('/'))
        near = next((d for n in range(-DAYS, DAYS + 1) for d in [base + timedelta(days=n)]
                     if (d.month, d.day) == (month, number)), None)
        if near is None:
            return None
        days.append(near.isoformat())
    points = [[round(float(x), 3), round(float(y), 3)] for x, y in source._NUM_PAIR.findall(paths[0])]
    if days != sorted(days) or not 2 <= len(points) <= 5000 or any(b[0] < a[0] for a, b in zip(points, points[1:])):
        return None
    return {'days': days, 'zero_y': zeros.pop(), 'points': points}


def records(payload, now=None):
    """グラフ表示ページの読み取り結果から (日, その日の全台の記録)。知らない値を0で補わない。"""
    if not isinstance(payload, dict) or not is_sao_page(payload.get('url')):
        raise SaoError('SAOのグラフ表示のページではありません')
    if not re.search(r'P[\s-]*STATION', _norm(payload.get('title')), re.I) or _norm(MODEL) not in _norm(payload.get('heading')):
        raise SaoError('P-STATIONのSAOのページを確認できません')
    items = payload.get('items')
    if not isinstance(items, list) or not 1 <= len(items) <= 50:
        raise SaoError('SAOの台を読み取れません')
    days = {str(i.get('day') or '').replace('/', '-') for i in items}
    day = days.pop()
    if days or not source.valid_day(day):
        raise SaoError('グラフの日付を一つに特定できません')
    stamp = (now or datetime.now(source.JST)).astimezone(source.JST).isoformat(timespec='seconds')
    rows, seen = [], set()
    for item in items:
        unit = item.get('unit')
        if not isinstance(unit, dict):
            raise SaoError('台の数値を読み取れません')
        rack = source._integer(unit.get('台番号'), '台番号')
        if rack < 1 or rack in seen:
            raise SaoError('台番号の重複または不正があります')
        seen.add(rack)
        row = {'store': sao.PSTATION, 'day': day, 'rack': rack, 'machine': MODEL, 'site': 'daidata'}
        for key, label in FIELDS.items():
            row[key] = source._integer(unit.get(label), label, nullable=key not in ('starts', 'hits', 'first_hits'))
        for key, label in (('hit_rate', '大当り確率'), ('first_rate', '初当り確率')):
            text = str(unit.get(label) or '').replace(' ', '')
            row[key] = text if _RATE.fullmatch(text) else None
        curve, _ = source.parse_svg_graph(item['svg']) if item.get('svg') else (None, None)
        row['graph'] = {'zero_y': curve['zero_y'], 'points': curve['points']} if curve else None
        row['week'] = _week(item.get('week_svg'), day) if curve else None
        row['captured_at'] = stamp
        rows.append(row)
    return day, rows


def link_numbers(links, day):
    """日付のリンク（12/22 など）から {日: hist_num}。年は day に近い方。"""
    base, found = date.fromisoformat(day), {}
    near = {(d.month, d.day): d.isoformat() for n in range(-DAYS, DAYS + 1) for d in [base + timedelta(days=n)]}
    for link in links or []:
        match = re.fullmatch(r'(\d{1,2})/(\d{1,2})', str(link.get('label') or ''))
        target = near.get((int(match[1]), int(match[2]))) if match else None
        if target and re.fullmatch(r'[0-7]', str(link.get('hist_num') or '')):
            found[target] = int(link['hist_num'])
    return found


def collect(open_page, data_dir, days, log, *, known=None, wait=time.sleep, now=None, cancelled=lambda: False):
    """まだ取っていない日を、古い日から1日1ページずつ取り込む。結果の一言（取る日が無ければ None）。

    open_page(url) は、ページを開いて読み取った payload を返す（読めなければ SaoError）。
    日付の番号（hist_num）は暦の日数と合わない（サイトの日替わりは開店のころ）。known か、いま表示中のページの日付のリンクで
    決め、どちらも無ければいちばん新しい日（0）から開いて、そのページのリンクで決める。導入前の日のページは開かない。
    """
    clock = now or (lambda: datetime.now(source.JST))
    pending = sao.missing_days(data_dir, sao.PSTATION, days)
    if not pending:
        return None
    done, problems, opened = [], [], 0
    today = clock().astimezone(source.JST).date().isoformat()
    numbers = dict(known or {}) or link_numbers(getattr(open_page, 'links', list)(), today)
    limit = len(pending) + 1   # 日付のずれを直す分の1ページだけ余分に開いてよい
    try:
        while pending and opened < limit:
            day = pending[0]
            hist = int(numbers.get(day, 0 if not opened else -1))
            if not 0 <= hist < DAYS:
                problems.append(f'{sao.short(day)}はサイトの日付に無いため取り込めません')
                pending.pop(0)
                continue
            if opened:
                wait(random.uniform(WAIT_LOW, WAIT_HIGH))
            if cancelled():
                raise SaoError('窓が閉じたため、途中で終わりました')
            payload = open_page(page_url(hist))
            opened += 1
            shown, rows = records(payload, clock())
            numbers = {**link_numbers(payload.get('days'), shown), shown: hist}
            if shown not in pending:
                if numbers.get(day) == hist:
                    raise SaoError(f'{sao.short(day)}のページを開けません')
                continue
            saved, note = sao.save_rows(data_dir, rows)
            log.write('sao_saved', day=shown, racks=len(rows), saved=saved, graphs=sum(bool(r['graph']) for r in rows))
            lost = [str(r['rack']) for r in rows if not r['graph']]
            done.append(f'{sao.short(shown)} {len(rows)}台' + (f'（グラフ無し：{"・".join(lost)}番）' if lost else ''))
            if note and note not in problems:
                problems.append(note)
            pending.remove(shown)
        if pending:
            problems.append(f'{"・".join(map(sao.short, pending))}は取り込めませんでした')
    except (SaoError, ValueError) as error:
        log.write('sao_failed', error=str(error)[:200])
        problems.append(f'残りは取り込めませんでした：{str(error).rstrip("。")}')
    except Exception as error:  # noqa: BLE001 - SAOの失敗でスロットの結果や窓を止めない
        log.write('sao_failed', error=f'{type(error).__name__}: {error}'[:200])
        problems.append(f'残りは取り込めませんでした：{type(error).__name__}')
    return 'SAO：' + '。'.join(([f'{"、".join(done)}を保存しました'] if done else []) + problems) + '。'


def page_reader(window, navigate, closed, *, seconds=READY_SECONDS, script=None):
    """実際の窓でページを開いて読む open_page を作る。"""
    if script is None:
        script = (Path(__file__).resolve().parent / 'assets' / 'daidata_sao.js').read_text(encoding='utf-8')

    def ask(code):
        try:
            return window.evaluate_js(code)
        except Exception:  # noqa: BLE001 - 移動の途中は読めない
            return None

    step = '(() => {' + script + '\n;return JSON.stringify(window.databaseSao.step());})()'

    def links():
        """いま表示中のページの日付のリンク（新しく開かない）。"""
        try:
            return json.loads(ask(step) or '{}').get('days') or []
        except (TypeError, ValueError):
            return []

    def open_page(url):
        ask('window.__databaseSaoOld = true')   # 移る前の表示を読まないための印（移ると消える）
        navigate(url)
        until, last = time.monotonic() + seconds, None
        while time.monotonic() < until:
            if closed.wait(.5):
                raise SaoError('窓が閉じたため、途中で終わりました')
            text = ask("window.__databaseSaoOld || document.readyState !== 'complete' ? null : " + step)
            if not text:
                continue
            last = json.loads(text)
            if last.get('path') == source.ACCEPT_PATH:
                raise SaoError('利用規約の確認画面が出ました。内容を確認して同意してから、SAOのページのボタンで取り込んでください')
            if last.get('ready'):
                return last
        if last and last.get('items'):
            return last    # 数字は読めた。グラフの出ない台は、次の取り込みでもう一度取る
        raise SaoError('ページを読み取れませんでした')
    open_page.links = links
    return open_page
