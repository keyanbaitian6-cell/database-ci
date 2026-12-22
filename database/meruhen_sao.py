"""幸町（メルヘンのサイト）の設定付きパチンコ「SAO」（eSAO ファントム・バレットMJ6、4円）の読み取り（2026-12-23 利用者
「幸町でもこの機種データを取り込んでください」）。保存は sao.py（data/sao.sqlite3）で、スロットにも今までのパチンコの記録
（pachinko.py、決めた末尾の台だけ）にも混ぜない。取り込み窓の表・グラフの取り込みをそのまま使い、この機種だけは全部の台を順に開く。

- ベガス名掛丁も同じ系列のサイトなので、同じ読み取りで店を分けて保存する（2026-12-23 利用者「名掛丁もデータ追加候補にいれて」。
  12/21・12/22 の12台で確認）。名掛丁の台一覧は10列、グラフには縦軸の数字が出るので、その数字で差玉を決める。URLの区分の値（kind_code）が時間で変わる店なので、一覧を開くボタンは付けず、
  利用者がSAOの台一覧を開いてから取り込む。
- 差玉：グラフの縦軸の上端は 1,000・2,000・4,000…20,000・40,000・60,000…玉のどれか。最大持玉はグラフの上り幅とほぼ同じなので、
  その比で決まる（2026-10〜11月に取り込んだ幸町の4円パチンコのグラフで確認。本当の差玉との照合はまだ）。
- 総回転数には電サポ中の回転が入る。推定設定に使う通常時の回転は、当り履歴（新しい10回分まで）の回転数の合計＋今のスタート。
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from urllib.parse import quote_plus

import pachinko
import sao

METHOD = 'sao-meruhen-v1'
STEPS = (1000,) + tuple(range(2000, 20001, 2000)) + tuple(range(40000, 400001, 20000))
HALF = 180.0
HISTORY_LIMIT = 10      # 当り履歴に出る回数
BETWEEN_POINTS = 1500   # 最大持玉が、線の上り幅より大きくなりうる分（点と点の間の大当り1回分）
# 通常時1回転に減る玉。縦軸が1つに決まった43台では 4.1〜13.4玉（2026-10〜11月の幸町）。余裕を見た範囲。
USE_PER_SPIN = (3.5, 18.0)
DAY_WIDTH = 370.0       # 共有カレンダーのグラフの幅（sao.DAY_WIDTH）にそろえる


# 幸町のこの機種の台一覧（2026-12-23 に利用者が開いたページ）。
LIST_URL = ('https://meruhenworld.pt.teramoba2.com/saiwaichou/standlist_pachi?kind_code=4&machine_name='
            + quote_plus('eSAO ファントム・バレットMJ6') + '&target_date=')


ALL_DONE = 'SAOは確定した日まで取り込み済みです。'


def finished(message, next_url):
    """save_list・save_rack の結果が「もう取り込む日が無い」か（自動取り込みを止める）。"""
    return next_url is None and ALL_DONE in message


def open_url(data_dir):
    """まだ取り終えていない一番古い日の台一覧。全部済んでいれば、確定したいちばん新しい日。"""
    days = sao.past_days(sao.SAIWAICHOU)
    pending = sao.missing_days(data_dir, sao.SAIWAICHOU, days)
    return LIST_URL + (pending or days[-1:] or [sao.now_stamp()[:10]])[0]


def is_sao(machine) -> bool:
    name = re.sub(r'[\s・･]', '', unicodedata.normalize('NFKC', str(machine or '')))
    return bool(re.search(r'(SAO|ソードアートオンライン)ファントム', name))


def axis_top(text):
    """グラフの縦軸の上端（玉）。ベガス名掛丁のページには「16,000 … -16,000」と数字が出る（2026-12-23 に画面で確認）。
    上と下の両方が揃っているときだけ使う。幸町のページには出ないので None。"""
    part = str(text or '').partition('スランプグラフ')[2].partition('過去データ履歴')[0]
    marks = {int(line.strip().replace(',', '')) for line in part.splitlines() if re.fullmatch(r'\s*-?\d{1,3}(,\d{3})+\s*', line)}
    tops = [m for m in marks if m > 0 and -m in marks]
    return max(tops, default=None)


def net_of(points, zero_y, max_hold, games, normal=None, top=None):
    """線と最大持玉から {'value','low','high','method'}（玉）。縦軸が決められなければ None。
    normal は通常時の回転数（1日分が全部分かるときだけ）。分からなければ総回転数で上限だけを見る。
    top は画面に出ている縦軸の上端（axis_top）。線が枠に収まっていれば、それで決める。"""
    ys = [float(zero_y) - float(y) for _, y in points]
    amp, rise = max(abs(y) for y in ys), sao._rise(ys)
    drops = sum(max(0.0, a - b) for a, b in zip(ys, ys[1:]))
    if amp == 0 and games == 0:
        return {'value': 0, 'low': 0, 'high': 0, 'method': METHOD}
    if top and amp <= HALF + 2:
        value = int(round(ys[-1] * top / HALF, -1))
        return {'value': value, 'low': value, 'high': value, 'method': METHOD}
    if type(max_hold) is not int or max_hold < 0 or not games:
        return None
    values = []
    for previous, step in zip((0,) + STEPS, STEPS):
        unit = step / HALF
        if not previous - 1.5 * unit < amp * unit <= step + 1.5 * unit:
            continue   # 縦軸は振れが収まる一番小さい段
        if (rise - 2) * unit > max_hold or max_hold > (rise + 2) * unit + BETWEEN_POINTS:
            continue
        if (drops - 2) * unit > USE_PER_SPIN[1] * (normal or games):
            continue
        if normal and (drops + 4) * unit < USE_PER_SPIN[0] * normal:
            continue
        values.append(ys[-1] * unit)
    if not values:
        return None
    low, high = int(round(min(values), -1)), int(round(max(values), -1))
    return {'value': int(round((low + high) / 2, -1)), 'low': low, 'high': high, 'method': METHOD}


def list_rows(rows, stamp):
    """台一覧（pachinko.parse_pachinko_table の行）→ 記録。グラフ・初当りは台のページで足す。"""
    return [dict(store=r['store'], day=r['day'], rack=r['rack'], machine=r['machine'], site='meruhen',
                 total_starts=r['games'], hits=r['hits'], captured_at=stamp, detail_url=r.get('detail_url')) for r in rows]


def rack_row(payload, store, day, machine, stamp):
    """台のページ → 記録。数字が揃わない・線が無いときは ValueError。"""
    text = str(payload.get('page_text') or '')[:pachinko.PAGE_TEXT_LIMIT]
    panel = {k: pachinko._int(v) for k, v in pachinko.panel_numbers(text).items() if '/' not in v}
    total = pachinko._int(payload.get('games'))
    total = panel.get('総回転数') if total is None else total
    hold = pachinko._int(payload.get('max_hold'))
    hold = panel.get('最大持玉') if hold is None else hold
    first, hits, last = panel.get('初当り'), panel.get('大当り'), panel.get('スタート')
    if None in (total, first, hits, last):
        raise ValueError(f"{payload.get('rack')}番台：数字（総回転数・初当り・大当り・スタート）がまだ表示されていません。もう一度取り込んでください。")
    points = [(float(x), float(y)) for x, y in payload.get('points') or []]
    zero = payload.get('baseline_y')
    if len(points) < 2 or zero is None:
        raise ValueError(f"{payload.get('rack')}番台：グラフの線を読めません。")
    history = pachinko.hit_history(text, day)
    # 履歴は新しい10回分まで。数が合わない（読み込みの途中など）ときは、通常時の回転として使わない。
    sound = history is not None and len(history) == min(first, HISTORY_LIMIT) and all(h['games'] >= 0 for h in history)
    normal = sum(h['games'] for h in history) + last if sound else None
    width = float(payload.get('width') or points[-1][0])
    return dict(store=store, day=day, rack=int(payload['rack']), machine=machine, site='meruhen',
                total_starts=total, hits=hits, first_hits=first, chain_hits=hits - first if hits >= first else None,
                max_hold=hold, last_start=last, hit_history=history,
                normal_starts=normal, normal_hits=len(history) if sound else None,
                graph=dict(zero_y=float(zero), points=[[round(x * DAY_WIDTH / width, 1), round(y, 1)] for x, y in points]),
                net=net_of(points, zero, hold, total, normal if first <= HISTORY_LIMIT else None, axis_top(text)),
                captured_at=stamp, detail_url=payload.get('source_url'))


def next_step(data_dir, store, day, page_url):
    """（一言, 次に開くURL）。その日の残りの台 → まだの日の台一覧 → 無ければ終わり。"""
    db = sao.SaoStore(Path(data_dir) / sao.DB_NAME)
    try:
        rows = [r for r in db.rows(store) if r['day'] == day]
        days = db.missing_days(store, sao.past_days(store))
    finally:
        db.close()
    # 確定した日は、確定前に取った台も取り直す。営業中の日は、グラフがまだの台だけ。
    closed = day in sao.past_days(store) or day < sao.now_stamp()[:10]
    left = [r for r in rows if not (sao.is_complete(r) if closed else r.get('graph') or r.get('total_starts') == 0)]
    if left:
        rack = left[0]['rack']
        url = left[0].get('detail_url') or pachinko.with_rack(page_url, rack, day)
        return f'次は{rack}番台（残り{len(left)}台）。', url
    others = [d for d in days if d != day]
    if others:
        return f'{sao.short(day)}は全{len(rows)}台そろいました。次は{sao.short(others[0])}の台一覧へ移動します。', _list_url(rows, others[0])
    return f'{sao.short(day)}は全{len(rows)}台そろいました。{ALL_DONE}', None


def _list_url(rows, day):
    from urllib.parse import parse_qs, urlencode, urlparse, urlunparse
    source = next((r['list_url'] for r in rows if r.get('list_url')), None)
    if not source:
        return None
    parsed = urlparse(source)
    query = parse_qs(parsed.query, keep_blank_values=True)
    query['target_date'] = [day]
    return urlunparse(parsed._replace(query=urlencode(query, doseq=True), fragment=''))


def save_list(payload, data_dir):
    """この機種の台一覧なら保存して（一言, 次に開くURL）。ほかの機種なら None。"""
    rows, day, machine = pachinko.parse_pachinko_table(payload)
    if not is_sao(machine):
        return None
    made = [dict(r, list_url=payload.get('source_url')) for r in list_rows(rows, sao.now_stamp())]
    _, problem = sao.save_rows(data_dir, made)
    text, url = next_step(data_dir, made[0]['store'], day, None)
    return f'SAO（{sao.short(day)}）の台一覧{len(made)}台を保存しました。{text}' + (f'（{problem}）' if problem else ''), url


def save_rack(payload, data_dir):
    """この機種の台のページなら保存して（一言, 次に開くURL）。ほかの機種なら None。"""
    from datetime import date
    store, rack = payload.get('store'), payload.get('rack')
    try:
        day = date.fromisoformat(payload.get('target_date') or payload.get('day') or '').isoformat()
    except (TypeError, ValueError):
        return None
    if rack is None or not store or not pachinko.is_pachinko_page(payload):
        return None
    machine = pachinko.machine_from_page(payload.get('page_text'))
    if not is_sao(machine):
        return None
    listed = sao.find(data_dir, store, day, rack)
    row = rack_row(payload, store, day, listed['machine'] if listed else machine, sao.now_stamp())
    if listed:
        row = {**{k: listed[k] for k in ('list_url',) if listed.get(k)}, **row}
    _, problem = sao.save_rows(data_dir, [row])
    text, url = next_step(data_dir, store, day, payload.get('source_url'))
    net = row['net']
    amount = '差玉は不明' if net is None else f"差玉 約{net['value']:+,}"
    return (f"SAO {rack}番台（{sao.short(day)}）を保存しました（初当り{row['first_hits']}・大当り{row['hits']}・{amount}）。{text}"
            + (f'（{problem}）' if problem else '')), url
