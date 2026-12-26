"""設定付きパチンコ「eソードアート・オンライン ファントムMJ6」（4円）の記録（2026-12-23 利用者「共有カレンダーにもSAOっていう
項目で追加してもらいたい」「スロットと一緒で設定つきなのでデータを保存していきたい」）。

- スロットの記録・採点・勝率・翌日候補・日次学習にも、今までの「パチンコの記録」（pachinko.py）にも混ぜない。
  data/sao.sqlite3 に店・日・台番号ごとに1行。保存のたびに sao-records.json を書き、同期フォルダへ写す（共有カレンダーが読む）。
- 幸町（メルヘンのサイト）と、同じ系列のベガス名掛丁の読み取りは meruhen_sao.py。
- P-STATION（台データオンライン）の差玉はページに数字が無いので、グラフの高さから幅つきで求める（net_ranges）。
"""
from __future__ import annotations

import json
import math
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import sao_history

JST = timezone(timedelta(hours=9))
DB_NAME = 'sao.sqlite3'
EXPORT_NAME = 'sao-records.json'
EXPORT_FORMAT = 'database-sao'
BACKUP_NAME = 'sao-backup.json'    # 全項目の控え（共有カレンダーは読まない）
BACKUP_FORMAT = 'database-sao-backup'
METHOD = 'sao-graph-v1'
PSTATION = 'pscube:c740601:20'
# 店の鍵（共有カレンダーと同じ）と、記録を始める日（この機種が入った日。P-STATION の 12/21 導入は利用者の確認、2026-12-23。
# 幸町は、利用者が 12/21 の台一覧を開いて示した日から。それより前の日も、台一覧を開いて取り込めば保存できる）。
# ベガス名掛丁は利用者「名掛丁もデータ追加候補にいれて」「名掛丁に入ったのは12/21です」（2026-12-23）。
SAIWAICHOU = 'saiwaichou'
NAKAKECHO = 'vegasnakakecho'
FIRST_DAY = {PSTATION: '2026-12-21', SAIWAICHOU: '2026-12-21', NAKAKECHO: '2026-12-21'}
KEPT_DAYS = 7           # メルヘンのサイトでさかのぼって開ける日数（取り込み窓の日付の一覧と同じ）
NUMBERS = ('starts', 'hits', 'first_hits', 'chain_hits', 'max_hold', 'last_start')
FINAL_AT = timedelta(hours=23, minutes=30)
RETAKE_AFTER = timedelta(minutes=60)

# ---- 差玉（グラフの高さ → 玉） ----
# 台データオンラインの目盛りの規則はスロットと同じ（daidata_net.py）。日別は振れの最大が 1000(k-1)〜1000k なら 500(k+1) を90px、
# 週間は 1000n を180px。単位が玉でも同じ規則で、12/21 の4台が矛盾なく説明できることを確かめた（本当の差玉との照合はまだ）。
HALF = 180.0
DAY_WIDTH = 370.0
WEEK_WIDTH = 340.0
MAX_STEP = 200          # 日別（1日±20万玉まで）
MAX_WEEK_STEP = 1600    # 週間は8日分の積み重ね
PAIR_GAP = 3.0          # 日別と週間で同じ点とみなす時刻のずれ（日別の px。点の間隔は 7px 以上）
MIN_PAIRS = 4
FIT_RMS = 0.6           # 1px 単位の丸めどうしのずれ
# 「最大持ち玉」は細かく数えた谷から山まで。グラフの点は約1時間おきなので、谷と山のそれぞれで最大1時間分
# （1分100玉で6,000玉）だけ線より大きくなりうる。
BETWEEN_POINTS = 12000


def now_stamp():
    return datetime.now(JST).isoformat(timespec='seconds')


def is_final(row) -> bool:
    """その日の23:30以降に取り込んだ記録か（サイトの最後の更新は23:30）。"""
    try:
        return datetime.fromisoformat(row['captured_at']) >= datetime.fromisoformat(row['day'] + 'T00:00:00+09:00') + FINAL_AT
    except (KeyError, TypeError, ValueError):
        return False


def has_detail(row) -> int:
    """台のページまで取れているか：グラフあり 2・グラフが無い店の当り履歴だけ 1・台一覧だけ 0。"""
    return 2 if row.get('graph') else 1 if row.get('wins') is not None else 0


def is_complete(row) -> bool:
    """確定後に取り込み、グラフもある（1回転もしていない台はグラフが無くてよい）。グラフを出さなくなった店は、当り履歴が
    全部あればよい（wins。推定グラフを描ける。2026-12-26）。"""
    # 累計スタートの項目は店で違う（メルヘンの店は total_starts、P-STATION は starts。2026-12-23）。
    return is_final(row) and bool(has_detail(row) or row.get('total_starts') == 0 or row.get('starts') == 0)


def unfinished(rows):
    """同じ店・同じ日の記録のうち、まだ取り終えていない台。

    同じ日にグラフのある台があるのに、当り履歴だけで保存した台は、サイトの一時的な不調かもしれないので、翌日の終わりまでは
    取り直す。すぐ取り直すとグラフの出ない台を開き続けるので、保存から RETAKE_AFTER 空ける（2026-12-26、幸町も対象にしたとき）。"""
    drawn = any(r.get('graph') and is_final(r) for r in rows)
    now = datetime.fromisoformat(now_stamp())

    def retake(r):
        return (drawn and has_detail(r) == 1 and r.get('total_starts') != 0 and now.date() <= date.fromisoformat(r['day']) + timedelta(days=1)
                and now - datetime.fromisoformat(r['captured_at']) >= RETAKE_AFTER)
    return [r for r in rows if not is_complete(r) or retake(r)]


def past_days(store, now=None):
    """記録を始めた日から、もう確定した日まで（サイトに残っている日だけ）。"""
    now = now or datetime.now(JST)
    days = [(now.date() - timedelta(days=n)) for n in range(KEPT_DAYS, -1, -1)]
    return [d.isoformat() for d in days if d.isoformat() >= FIRST_DAY.get(store, '')
            and now >= datetime(d.year, d.month, d.day, tzinfo=JST) + FINAL_AT]


def _heights(curve):
    return [(float(x), float(curve['zero_y']) - float(y)) for x, y in curve['points']]


def _rise(ys):
    low, best = ys[0], 0.0
    for y in ys:
        low = min(low, y)
        best = max(best, y - low)
    return best


def _balls_per_px(k):
    return 500 * (k + 1) / 90


def _steps_of_day(row):
    """その日のグラフと最大持ち玉だけで残る、日別の目盛りの段。"""
    ys = [y for _, y in _heights(row['graph'])]
    peak, rise, hold = max(abs(y) for y in ys), _rise(ys), row.get('max_hold')
    steps = set()
    for k in range(1, MAX_STEP + 1):
        if peak > HALF * k / (k + 1) + 1:
            continue
        if type(hold) is int:
            unit = _balls_per_px(k)
            if (rise - 1) * unit > hold * 1.02 or hold > (rise + 1) * unit + BETWEEN_POINTS:
                continue
        steps.add(k)
    return steps


def _ratios(row, week):
    """週間の高さ ÷ 日別の高さ（目盛りの比 (k+1)/n）として合う範囲。決められなければ None。"""
    width = WEEK_WIDTH / len(week['days'])
    left = week['days'].index(row['day']) * width
    inside = [((x - left) * DAY_WIDTH / width, y) for x, y in _heights(week) if left - .05 <= x <= left + width + .05]
    pairs = []
    for x, y in _heights(row['graph']):
        near = min(inside, key=lambda p: abs(p[0] - x), default=None)
        if near and abs(near[0] - x) <= PAIR_GAP:
            pairs.append((y, near[1]))
    if len(pairs) < MIN_PAIRS:
        return None
    count = len(pairs)
    md, mw = sum(d for d, _ in pairs) / count, sum(w for _, w in pairs) / count
    dd = sum((d - md) ** 2 for d, _ in pairs)
    dw = sum((d - md) * (w - mw) for d, w in pairs)
    ww = sum((w - mw) ** 2 for _, w in pairs)
    # ずれの二乗平均 (ww - 2ρdw + ρ²dd)/count が、丸めの分 FIT_RMS²(1+ρ²)/2 以下になる ρ の範囲。
    limit = FIT_RMS ** 2 * count / 2
    a, b, c = dd - limit, -2 * dw, ww - limit
    if a <= 0 or b * b - 4 * a * c < 0:
        return None
    root = math.sqrt(b * b - 4 * a * c)
    return max(0.0, (-b - root) / (2 * a)), (-b + root) / (2 * a)


def net_ranges(rows):
    """1台の何日分かの記録から {日: {'value','low','high','method'}}（玉）。

    1日の線だけでは縮尺が決まらない。日別の段 k と週間の段 n の比、最大持ち玉で段を絞る。週間グラフは全部の日で同じ段 n
    なので、日がたまるほど幅が狭くなる（そのため保存のたびに全部の日を計算し直す）。当てはまる段が無ければ付けない。
    """
    rows = {r['day']: r for r in rows if r.get('graph')}
    steps = {day: _steps_of_day(r) for day, r in rows.items()}
    weeks, linked = [], set()
    for r in rows.values():
        week = r.get('week')
        if not week:
            continue
        ratios = {}
        for day in week['days']:
            found = _ratios(rows[day], week) if day in rows else None
            if found:
                ratios[day] = found
        if ratios:
            weeks.append(ratios)
            linked |= set(ratios)
    for _ in range(4):
        for ratios in weeks:
            kept = {day: set() for day in ratios}
            for n in range(1, MAX_WEEK_STEP + 1):
                fits = {day: {k for k in steps[day] if low <= (k + 1) / n <= high} for day, (low, high) in ratios.items()}
                if all(fits.values()):
                    for day, found in fits.items():
                        kept[day] |= found
            steps.update(kept)
    result = {}
    for day in linked:
        if not steps[day]:
            continue
        end = _heights(rows[day]['graph'])[-1][1]
        values = [end * _balls_per_px(k) for k in steps[day]]
        low, high = int(round(min(values), -1)), int(round(max(values), -1))
        result[day] = {'value': int(round((low + high) / 2, -1)), 'low': low, 'high': high, 'method': METHOD}
    return result


class SaoStore:
    def __init__(self, path):
        self.path = Path(path)
        self.db = sqlite3.connect(str(self.path), timeout=30)
        try:
            self.db.execute('CREATE TABLE IF NOT EXISTS racks (store TEXT NOT NULL, day TEXT NOT NULL, rack INTEGER NOT NULL,'
                            ' payload TEXT NOT NULL, PRIMARY KEY(store, day, rack))')
            self.db.commit()
        except sqlite3.Error:
            self.db.close()   # 壊れたファイルを開いたまま残さない
            raise

    def close(self):
        self.db.close()

    def rows(self, store=None):
        found = self.db.execute('SELECT payload FROM racks WHERE ? IS NULL OR store=? ORDER BY store, day, rack', (store, store))
        return [json.loads(p) for (p,) in found]

    def save(self, rows):
        """台をまとめて保存する。確定した記録は、確定前の取り込みや、グラフ・当り履歴の無い取り込みで置き換えない。
        そのあと、その台の全部の日の差玉を計算し直す。保存した台数を返す。"""
        saved = 0
        with self.db:
            for row in rows:
                key = (row['store'], row['day'], int(row['rack']))
                old = self.db.execute('SELECT payload FROM racks WHERE store=? AND day=? AND rack=?', key).fetchone()
                old = json.loads(old[0]) if old else None
                if old and ((is_final(old) and not is_final(row)) or has_detail(row) < has_detail(old)
                            and (is_final(old) or not is_final(row) or not has_detail(row))):
                    continue
                if old and old.get('wins') and row.get('wins') is None and row.get('graph') and is_final(old):
                    row = {**row, 'wins': old['wins']}   # 履歴を読めなかった取り直しで、読めていた履歴を消さない
                self._put(row)
                saved += 1
            for store, rack in sorted({(r['store'], int(r['rack'])) for r in rows if r.get('site') == 'daidata'}):
                history = [json.loads(p) for (p,) in self.db.execute(
                    'SELECT payload FROM racks WHERE store=? AND rack=? ORDER BY day', (store, rack))]
                nets = net_ranges(history)
                for r in history:
                    if r.get('net') != nets.get(r['day']):
                        self._put({**r, 'net': nets.get(r['day'])})
        return saved

    def _put(self, row):
        self.db.execute('INSERT OR REPLACE INTO racks(store, day, rack, payload) VALUES (?,?,?,?)',
                        (row['store'], row['day'], int(row['rack']), json.dumps(row, ensure_ascii=False)))

    def missing_days(self, store, days):
        """[days] のうち、まだ取り終えていない日（記録が無い・確定前・グラフの無い台がある）。古い順。"""
        by_day = {}
        for r in self.rows(store):
            by_day.setdefault(r['day'], []).append(r)
        return [d for d in sorted(days) if d >= FIRST_DAY.get(store, '')
                and (not by_day.get(d) or unfinished(by_day[d]))]


def export_document(rows):
    """共有カレンダー用。出典のURLや週間グラフは入れない。"""
    keys = ('store', 'day', 'rack', 'machine', *NUMBERS, 'total_starts', 'normal_starts', 'normal_hits', 'hit_rate', 'first_rate', 'net', 'captured_at')
    records = []
    for r in rows:
        item = {k: r[k] for k in keys if r.get(k) is not None}
        if r.get('graph'):
            item['graph'] = r['graph']
        elif r.get('wins') is not None:
            # 本物のグラフ・差玉とは別の名前で渡す（古い共有カレンダーが、推定を本物として出さないように）。
            guess = sao_history.estimate(r)
            if guess:
                item['estimate'] = guess
        item['final'] = is_final(r)
        records.append(item)
    return {'format': EXPORT_FORMAT, 'version': 1, 'updated_at': now_stamp(), 'records': records}


def _keys(rows):
    return {(r['store'], r['day'], int(r['rack'])) for r in rows}


def _kept(path):
    """控え・書き出しに残っている記録。ファイルが無ければ空。読めなければ ValueError・OSError。"""
    if not path.is_file():
        return []
    rows = json.loads(path.read_text(encoding='utf-8'))['records']
    _keys(rows)
    return rows


class _Broken(Exception):
    """控えが壊れていて、前の記録が残っているか確かめられない。"""


def _saved_keys(folders):
    """控えと共有カレンダー用のファイルに残っている記録の鍵。

    控えが壊れているときは _Broken（どれも上書きしない）。共有カレンダー用は控えから作り直せるので、壊れていても、
    読める控えが1つでもあれば無いものとして書き直す（2026-12-23。1つ壊れると、ずっと書き出せなかった）。
    ファイルを開けない（OSError。同期の途中など）ときは、次の保存でやり直せるのでそのまま外へ出す。"""
    keys, backups = set(), 0
    for name in (BACKUP_NAME, EXPORT_NAME):
        for number, folder in enumerate(folders):
            path = folder / name
            try:
                keys |= _keys(_kept(path))
            except (ValueError, KeyError, TypeError, AttributeError):
                if name == EXPORT_NAME and backups:
                    continue
                raise _Broken(f'{"同期フォルダ" if number else "PCのdataフォルダ"}の {name}') from None
            backups += name == BACKUP_NAME and path.is_file()
    return keys


def _folders(data_dir):
    from core import resolve_sync_dir
    folder = resolve_sync_dir(data_dir)
    return [Path(data_dir)] + ([Path(folder)] if folder and Path(folder).is_dir() else [])


def write_export(store, data_dir):
    """共有カレンダー用（EXPORT_NAME）と全項目の控え（BACKUP_NAME）を書き、同期フォルダへ写す。書けなかったときの一言（書けたら None）。

    本体に無い記録が控えや前の書き出しに残っているときは、どちらも上書きしない（本体が消えた・作り直されたとき、サイトから
    取り直せるのは約1週間分だけ。2026-12-23）。戻すのは restore。保存そのものは止めない。"""
    from file_io import atomic_copy, atomic_writer
    try:
        folders = _folders(data_dir)
        # 別の窓の保存と重なると、古い一覧で書く・控えのほうが多く見えるので、読んでから書き終わるまで本体を押さえる。
        with store.db:
            store.db.execute('BEGIN IMMEDIATE')
            rows = store.rows()
            lost = _saved_keys(folders) - _keys(rows)
            if lost:
                return (f'保存しましたが、前に取り込んだ{len(lost)}台分が記録の本体に見つかりません。控えを守るため、'
                        '控えと共有カレンダーは更新していません')
            backup = {'format': BACKUP_FORMAT, 'version': 1, 'updated_at': now_stamp(), 'records': rows}
            for name, document in ((BACKUP_NAME, backup), (EXPORT_NAME, export_document(rows))):
                with atomic_writer(folders[0] / name) as out:
                    json.dump(document, out, ensure_ascii=False, separators=(',', ':'))
                for folder in folders[1:]:
                    atomic_copy(folders[0] / name, folder / name)
    except _Broken as error:
        return (f'記録はPCに保存済みですが、{error} が壊れていて読めないため、控えと共有カレンダー用のファイルを書けませんでした。'
                'そのファイルの名前を変えてからもう一度取り込むと、作り直します')
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        return f'記録は保存済みですが、控えと共有カレンダー用のファイルを書けませんでした（{type(error).__name__}）。次の保存で書き直します'
    return None


def save_rows(data_dir, rows):
    """保存して書き出す。(保存した台数, 書き出しの一言か None)。"""
    store = None
    try:
        store = SaoStore(Path(data_dir) / DB_NAME)
        saved = store.save(rows)
        return saved, write_export(store, data_dir)
    except sqlite3.Error as error:
        raise ValueError(f'SAOの記録（{DB_NAME}）に保存できませんでした（{type(error).__name__}）') from error
    finally:
        if store is not None:
            store.close()


def restore(data_dir):
    """控えにあって本体に無い記録を戻す（本体にある記録は変えない）。(戻した台数, 書き出しの一言か None)。

    使い方：database フォルダで .venv/Scripts/python.exe sao.py restore data"""
    kept = {}
    for folder in _folders(data_dir):
        for row in _kept(folder / BACKUP_NAME):
            key = (row['store'], row['day'], int(row['rack']))
            if key not in kept or str(row.get('captured_at')) > str(kept[key].get('captured_at')):
                kept[key] = row
    store = SaoStore(Path(data_dir) / DB_NAME)
    try:
        have = _keys(store.rows())
        back = [row for key, row in sorted(kept.items()) if key not in have]
        return store.save(back), write_export(store, data_dir)
    finally:
        store.close()


def find(data_dir, store, day, rack):
    path = Path(data_dir) / DB_NAME
    if not path.is_file():
        return None
    db = SaoStore(path)
    try:
        return next((r for r in db.rows(store) if r['day'] == day and int(r['rack']) == int(rack)), None)
    finally:
        db.close()


def missing_days(data_dir, store, days):
    path = Path(data_dir) / DB_NAME
    if not path.is_file():
        return [d for d in sorted(days) if d >= FIRST_DAY.get(store, '')]
    db = SaoStore(path)
    try:
        return db.missing_days(store, days)
    finally:
        db.close()


def short(day):
    d = date.fromisoformat(day)
    return f'{d.month}/{d.day}'


if __name__ == '__main__':
    import sys
    if len(sys.argv) != 3 or sys.argv[1] != 'restore':
        raise SystemExit('使い方: python sao.py restore <dataフォルダ>')
    count, note = restore(sys.argv[2])
    print(f'控えから{count}台分を戻しました。' + (note or ''))
