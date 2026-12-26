"""幸町（メルヘンのサイト）の設定付きパチンコ「SAO」（eSAO ファントム・バレットMJ6、4円）の読み取り（2026-12-23 利用者
「幸町でもこの機種データを取り込んでください」）。保存は sao.py（data/sao.sqlite3）で、スロットにも今までのパチンコの記録
（pachinko.py、決めた末尾の台だけ）にも混ぜない。取り込み窓の表・グラフの取り込みをそのまま使い、この機種だけは全部の台を順に開く。

- ベガス名掛丁も同じ系列のサイトなので、同じ読み取りで店を分けて保存する（2026-12-23 利用者「名掛丁もデータ追加候補にいれて」。
  12/21・12/22 の12台で確認）。名掛丁の台一覧は10列、グラフには縦軸の数字が出るので、その数字で差玉を決める。URLの区分の値（kind_code）が時間で変わる店なので、一覧を開くボタンは付けず、
  利用者がSAOの台一覧を開いてから取り込む。
- スロットの自動取り込みが最後まで終わった窓は、閉じる前に続けてその店のSAOを取る（Follow。2026-12-25 利用者の決定。
  それまでは手で始めたときだけで、12/23・12/24 の幸町・名掛丁が抜けた）。
- 差玉：グラフの縦軸の上端は 1,000・2,000・4,000…20,000・40,000・60,000…玉のどれか。最大持玉はグラフの上り幅とほぼ同じなので、
  その比で決まる（2026-10〜11月に取り込んだ幸町の4円パチンコのグラフで確認。本当の差玉との照合はまだ）。
- 総回転数には電サポ中の回転が入る。推定設定に使う通常時の回転は、当り履歴（新しい10回分まで）の回転数の合計＋今のスタート。
"""
from __future__ import annotations

import json
import re
import time
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urlparse

import error_log
import pachinko
import process_lock
import sao
import sao_history
from file_io import atomic_writer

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


def list_url(data_dir, store, day):
    """その店の [day] の台一覧。前に実際に開けた一覧のURLの日付だけを替える。まだ1度も取り込んでいなければ、幸町は
    LIST_URL、名掛丁は None（区分の値を決めつけない。利用者が台一覧を開いて取り込めば、次からそのURLを使う）。"""
    path = Path(data_dir) / sao.DB_NAME
    rows = []
    if path.is_file():
        db = sao.SaoStore(path)
        try:
            rows = sorted((r for r in db.rows(store) if r.get('list_url')), key=lambda r: str(r.get('captured_at')), reverse=True)
        finally:
            db.close()
    return _list_url(rows, day) or (LIST_URL + day if store == sao.SAIWAICHOU else None)


def open_url(data_dir, store=sao.SAIWAICHOU):
    """その店の、まだ取り終えていない一番古い日の台一覧。全部済んでいれば、確定したいちばん新しい日。"""
    days = sao.past_days(store)
    pending = sao.missing_days(data_dir, store, days)
    return list_url(data_dir, store, (pending or days[-1:] or [sao.now_stamp()[:10]])[0])


# グラフの無い台のページも、当り履歴が全部読めれば取り終えたとみなし、履歴から推定グラフを描く店（2026-12-26 利用者の決定。
# sao_history.py）。名掛丁は 12/25 から実際に消えた。幸町は、サイトがグラフを出すのをやめても止まらないように。
HISTORY_STORES = {sao.NAKAKECHO, sao.SAIWAICHOU}
NO_GRAPH_STORES = {sao.NAKAKECHO}         # 規約が変わり、サイトがもうグラフを出さない店（2026-12-27 利用者）。グラフを待たない
EXACT_STORES = {sao.NAKAKECHO}            # 総回転数が、履歴の回転の合計とぴったり合う店（sao_history.rows_from_page）
GONE_NOTE = 'meruhen-graph-gone.json'     # サイトからグラフが消えたと分かった日（店ごと。スロットの取り込みが見つける）


def _gone(data_dir):
    try:
        found = json.loads((Path(data_dir) / GONE_NOTE).read_text(encoding='utf-8'))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def note_graph_gone(data_dir, store, day, gone=True):
    """[store] のグラフが [day] から出ていない（gone=False なら、[day] のグラフを読めたので取り消す）ことを覚える。
    書けなくても、台の保存や取り込みは止めない。"""
    known = _gone(data_dir)
    since = known.get(store)
    if gone and not (since and since <= day):
        known[store] = day
    elif not gone and since and since <= day:
        del known[store]
    else:
        return
    try:
        with atomic_writer(Path(data_dir) / GONE_NOTE) as out:
            json.dump(known, out, ensure_ascii=False)
    except OSError as error:
        error_log.record(data_dir, 'sao.graph_gone.note', error)


def without_graphs(data_dir, store, day):
    """スロットを表だけで取った日でも、SAOを当り履歴で取りにいくか。グラフがまだ出ている店で利用者が「表だけ」を選んだ夜は
    今までどおり取りにいかない。"""
    since = _gone(data_dir).get(store)
    return store in NO_GRAPH_STORES or bool(store in HISTORY_STORES and since and day and since <= day)


FOLLOW_STORES = {sao.SAIWAICHOU: '幸町', sao.NAKAKECHO: '名掛丁'}
FOLLOW_NOTE = 'meruhen-sao-follow.json'   # 取り切れずに終わった時刻（店ごと）
FOLLOW_REST = timedelta(minutes=60)       # 取り切れなかったあと、同じ店のほかの窓が続けて取りにいかない時間
UNREAD_LIMIT = 3                          # 続けてこの台数を読めなければ、サイトの側の問題とみて終える（開くページを増やさない）
FOLLOW_IDLE_SECONDS = 300                 # 保存も移動も進まないまま、この秒数たったらあきらめて窓を閉じる


class Follow:
    """スロットが最後まで終わった窓が、閉じる前に続けてその店のSAOを取る間の段取り（2026-12-25 利用者の決定）。

    - 同じ店で続けるのは1つの窓だけ（鍵）。ほかの窓は今までどおり閉じる。まだの日が無ければ、どのページも開かない。
    - スロットはもう終わっているので、SAOで止まってもバックアップを待たせない：保存できない・進まないときは、理由を残して閉じる。
      取れなかった日は、サイトに残っている間（約1週間）、次にスロットが終わったときに取り直す。
    - 台の無い日（店休日など）は飛ばして、次の日へ進む。
    """

    def __init__(self, data_dir, store, slots_message, clock=time.monotonic):
        self.data_dir, self.store, self.slots_message = Path(data_dir), store, slots_message
        self.lock = self.data_dir / f'meruhen-sao-{store}.lock'
        self.url = None
        self.stopped = False      # 利用者が自動取り込みをOFFにした（窓は開いたまま）
        self._skipped = set()
        self._unread = {}         # この窓で読めずに飛ばした台 {(日, 台番号): 理由}
        self._unread_run = 0
        self._clock = clock
        self._moved_at = clock()

    @classmethod
    def start(cls, data_dir, store, slots_message, clock=time.monotonic):
        """続けて取る日があれば Follow（url が最初に開く台一覧）。無い・ほかの窓が取っている・少し前に失敗したときは None。"""
        if store not in FOLLOW_STORES:
            return None
        follow = cls(data_dir, store, slots_message, clock)
        if not process_lock.hold(follow.lock):
            return None
        try:
            if not follow._rested():
                follow.url = follow._next_url()
        finally:
            if follow.url is None:
                follow.close()
        return follow if follow.url else None

    def close(self):
        process_lock.release(self.lock)

    def _notes(self):
        try:
            notes = json.loads((self.data_dir / FOLLOW_NOTE).read_text(encoding='utf-8'))
            return notes if isinstance(notes, dict) else {}
        except (OSError, ValueError):
            return {}

    def _rested(self):
        """少し前に、同じ店で取り切れずに終わっているか。"""
        try:
            since = datetime.fromisoformat(sao.now_stamp()) - datetime.fromisoformat(self._notes()[self.store])
        except (KeyError, TypeError, ValueError):
            return False
        return timedelta(0) <= since < FOLLOW_REST

    def _next_url(self):
        days = [d for d in sao.missing_days(self.data_dir, self.store, sao.past_days(self.store))
                if d not in self._skipped and d not in {day for day, _ in self._unread}]
        if not days:
            return None
        url = list_url(self.data_dir, self.store, days[0])
        if url is None:
            error_log.note(self.data_dir, 'sao.follow', f'{FOLLOW_STORES[self.store]}：SAOの台一覧のURLがまだ無いため、続けて取れません')
        return url

    def touch(self):
        """止まったページを自動で読み込み直した。進まないまま終える時間は、ここから数え直す。"""
        self._moved_at = self._clock()

    def expired(self):
        return self._clock() - self._moved_at >= FOLLOW_IDLE_SECONDS

    def result(self, message):
        """窓を閉じるときの知らせ。スロットの完了の文に足す。"""
        return f'{self.slots_message} 続けて{FOLLOW_STORES[self.store]}のSAO：{message}'

    def failed(self, reason):
        """取り切れずに終わるときの一言。理由を記録し、しばらくほかの窓に同じことを繰り返させない。"""
        error_log.note(self.data_dir, 'sao.follow', f'{FOLLOW_STORES[self.store]}：{reason}')
        try:
            with atomic_writer(self.data_dir / FOLLOW_NOTE) as out:
                json.dump({**self._notes(), self.store: sao.now_stamp()}, out)
        except OSError as error:
            error_log.record(self.data_dir, 'sao.follow.note', error)
        return f'取り切れませんでした（{reason}）。残りは、次にスロットの取り込みが終わったときに取ります。'

    def _after(self, day, page_url):
        """[day] の続き（読めなかった台・飛ばした日へは戻らない）。（一言, 次に開くURL）。残りが無く、読めない台があれば取り切れずに終わる。"""
        text, url = next_step(self.data_dir, self.store, day, page_url, passed=self._unread)
        if url and self._is_skipped_list(url):
            text, url = '', self._next_url()
        return (text, url) if url else (self._unread_end(), None)

    def _unread_end(self):
        names = '・'.join(f'{rack}番台（{sao.short(day)}）' for day, rack in self._unread)
        reasons = '／'.join(dict.fromkeys(str(r).rstrip('。') for r in self._unread.values()))
        return self.failed(f'{names}を読めませんでした。読めた台は保存しました。理由：{reasons}')

    def unread(self, day, rack, reason, page_url=None):
        """読めない台を飛ばして残りを先に取る（2026-12-26。1台読めないと、毎回その台で終わり、後ろの台が取れなかった）。
        （一言, 次に開くURL）。URL が None なら終わり。続けて UNREAD_LIMIT 台読めなければ、残りがあっても終わる。"""
        if (day, rack) not in self._unread:   # 次のページへ移る前にもう一度呼ばれても、数え直さない
            self._moved_at = self._clock()
            self._unread[(day, rack)] = reason
            self._unread_run += 1
            error_log.note(self.data_dir, 'sao.follow', f'{FOLLOW_STORES[self.store]}：{rack}番台（{day}）を飛ばしました：{reason}')
        if self._unread_run >= UNREAD_LIMIT:
            return self.failed(f'続けて{self._unread_run}台読めませんでした。{reason}'), None
        text, url = self._after(day, page_url)
        return (f'{rack}番台は読めないため飛ばします。{text}' if url else text), url

    def saved(self, payload, page_url=None):
        """保存の処理からの知らせ。次に開くページを決め直す（飛ばした日・読めなかった台へは戻らない）。続きが無ければ終わりの印を付ける。
        page_url は保存したページ。台のページなら、保存できなかったときにその台だけを飛ばす。"""
        self._moved_at = self._clock()
        url, message = payload.get('next_url'), payload.get('message') or ''
        day, rack = page_rack(page_url)
        if payload.get('finished') is True:
            return payload
        if not url:
            if day is None or rack is None:
                return {**payload, 'finished': True, 'message': self.failed(message or '次に開くページが分かりません')}
            text, url = self.unread(day, rack, message or '保存できませんでした', page_url)
            return {**payload, 'next_url': url, 'message': text, **({} if url else {'finished': True})}
        if rack is not None:
            self._unread_run = 0
        if self._unread and day is not None:
            text, url = self._after(day, page_url)
            return {**payload, 'next_url': url, 'message': message.partition('次は')[0] + text, **({} if url else {'finished': True})}
        if self._is_skipped_list(url):
            url = self._next_url()
            if url is None:
                return {**payload, 'next_url': None, 'finished': True, 'message': message.partition('次は')[0] + self._skip_text()}
        return {**payload, 'next_url': url}

    def _is_skipped_list(self, url):
        parsed = urlparse(url)
        return (parsed.path.rstrip('/').endswith('/standlist_pachi')
                and parse_qs(parsed.query).get('target_date', [''])[0] in self._skipped)

    def skip(self, day):
        """台一覧に台が無い日を飛ばす。（一言, 次に開くURL）。"""
        self._moved_at = self._clock()
        self._skipped.add(day)
        url = self._next_url()
        return (self._skip_text() if url or not self._unread else self._unread_end()), url

    def _skip_text(self):
        return f"サイトに台情報が無い日は飛ばしました（{'・'.join(sao.short(d) for d in sorted(self._skipped))}）。"


def page_rack(url):
    """サイトのページのURL → (日, 台番号)。台一覧なら台番号は None、日が分からなければ両方 None。"""
    query = parse_qs(urlparse(url or '').query)
    day, rack = query.get('target_date', [''])[0], query.get('rack_no', [''])[0]
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day):
        return None, None
    return day, int(rack) if re.fullmatch(r'\d{1,5}', rack) else None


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
    drawn = len(points) >= 2 and zero is not None
    if not drawn and store not in HISTORY_STORES:
        raise ValueError(f"{payload.get('rack')}番台：グラフの線を読めません。")
    wins, trouble = None, None
    try:
        wins = sao_history.rows_from_page(payload.get('hits'), day, hits=hits, total=total, last=last, exact=store in EXACT_STORES)
    except ValueError as error:
        trouble = error
    if wins is None and not drawn:
        raise ValueError(f"{payload.get('rack')}番台：グラフが無く、{trouble}もう一度取り込んでください。")
    history = pachinko.hit_history(text, day)
    # 履歴は新しい10回分まで。数が合わない（読み込みの途中など）ときは、通常時の回転として使わない。
    sound = history is not None and len(history) == min(first, HISTORY_LIMIT) and all(h['games'] >= 0 for h in history)
    normal = sum(h['games'] for h in history) + last if sound else None
    counted = len(history) if sound else None
    whole = sound and first <= HISTORY_LIMIT
    if wins is not None and sum(1 for w in wins if not w[3]) == first:   # 表には全部の当りがある
        normal, counted, whole = sao_history.normal_starts(wins, last), first, True
    width = float(payload.get('width') or points[-1][0]) if drawn else None
    row = dict(store=store, day=day, rack=int(payload['rack']), machine=machine, site='meruhen',
                total_starts=total, hits=hits, first_hits=first, chain_hits=hits - first if hits >= first else None,
                max_hold=hold, last_start=last, hit_history=history,
                normal_starts=normal, normal_hits=counted, captured_at=stamp, detail_url=payload.get('source_url'))
    if wins is not None:
        row['wins'] = wins
    if drawn:
        row.update(graph=dict(zero_y=float(zero), points=[[round(x * DAY_WIDTH / width, 1), round(y, 1)] for x, y in points]),
                   net=net_of(points, zero, hold, total, normal if whole else None, axis_top(text)))
    return row


def next_step(data_dir, store, day, page_url, passed=()):
    """（一言, 次に開くURL）。その日の残りの台 → まだの日の台一覧 → 無ければ終わり。
    passed は、続けて取っている窓が読めずに飛ばした台 (日, 台番号)。その台と、その台しか残っていない日は開かない。"""
    db = sao.SaoStore(Path(data_dir) / sao.DB_NAME)
    try:
        rows = [r for r in db.rows(store) if r['day'] == day]
        days = db.missing_days(store, sao.past_days(store))
    finally:
        db.close()
    # 確定した日は、確定前に取った台も取り直す。営業中の日は、グラフがまだの台だけ。
    closed = day in sao.past_days(store) or day < sao.now_stamp()[:10]
    left = [r for r in (sao.unfinished(rows) if closed else [r for r in rows if not sao.has_detail(r) and r.get('total_starts') != 0])
            if (day, int(r['rack'])) not in passed]
    if left:
        rack = left[0]['rack']
        url = left[0].get('detail_url') or pachinko.with_rack(page_url, rack, day)
        return f'次は{rack}番台（残り{len(left)}台）。', url
    tried = {d for d, _ in passed}
    others = [d for d in days if d != day and d not in tried]
    state = '読めない台を残して終わりました' if day in tried else f'全{len(rows)}台そろいました'
    if others:
        return f'{sao.short(day)}は{state}。次は{sao.short(others[0])}の台一覧へ移動します。', _list_url(rows, others[0])
    return f'{sao.short(day)}は{state}。{ALL_DONE}', None


def _list_url(rows, day):
    from urllib.parse import urlencode, urlunparse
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
    if row.get('graph'):
        note_graph_gone(data_dir, store, day, gone=False)
    text, url = next_step(data_dir, store, day, payload.get('source_url'))
    guess = None if row.get('graph') else sao_history.estimate(row)
    net = row.get('net') or (guess or {}).get('net')
    amount = '差玉は不明' if net is None else f"{'推定' if guess else ''}差玉 約{net['value']:+,}"
    return (f"SAO {rack}番台（{sao.short(day)}）を保存しました（初当り{row['first_hits']}・大当り{row['hits']}・{amount}）。{text}"
            + (f'（{problem}）' if problem else '')), url
