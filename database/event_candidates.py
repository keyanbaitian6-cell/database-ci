"""店舗別・イベント別の注目候補（参考・検証中）を PC 側で独立生成し、閲覧用 JSON へ書き出す。

- 既存の採点（core.py）・翌日候補・日次学習（daily_learning*.py / journal.sqlite3）・前向き検証6本には一切影響しない。
- 原本DB（database.sqlite3 / pscube.sqlite3）は完全読み取り専用で開き、journal.sqlite3（outcomes / decisions）は開かない。
- 各対象日 target の計算には必ず day < target（前日以前）の記録・履歴だけを使い、未来情報を混ぜない。
- 出力は data/event-candidates.json および同期フォルダの event-candidates.json に保存する。
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sqlite3
import unicodedata

import core
from file_io import atomic_writer

JST = timezone(timedelta(hours=9))
FORMAT = 'event-candidates'
VERSION = 1
FILE_NAME = 'event-candidates.json'
HISTORY_DIR = 'event-candidates'
HISTORY_FILE = 'history.jsonl'
STORES = ('nagamachiminami', 'saiwaichou', 'pscube:c740601:20')
PSTATION_STORE = 'pscube:c740601:20'
STORE_LABELS = {
    'nagamachiminami': '長町南',
    'saiwaichou': '幸町',
    PSTATION_STORE: 'P-STATION',
}
CAVEAT = '過去の記録に基づく参考候補です。既存の採点・翌日候補・日次学習の判定には入っていません。今後も続くとは限りません。'

LOOKBACK_DAYS = 35
MAX_OUTPUT_DAYS = 10
MAX_SECTIONS = 10
MAX_RACKS = 16
MAX_GROUPS = 12
MAX_METRICS = 6
MAX_TAGS = 6

_HALF_KANA_RE = re.compile(r'[｡-ﾟ]+')
_ISO_DAY_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')

# 機種名入り取材（R3準拠）で共通語として拾わない汎用語。
_GENERIC_EVENT_WORDS = (
    'スマスロ', 'パチスロ', 'スロット', 'パチンコ', 'スペシャル', 'イベント', 'シリーズ',
    'バラエティ', 'オススメ', 'おススメ', 'おすすめ', 'おすすめ機種', '4大おススメ', '4大オススメ',
    '取材', '来店', '開催', '調査', '公約', '導入', '新台', '入替', '周年', '特定日',
    'ドリラー', '整列', '進撃', 'スロセレ', '半列', '構成', '全台', '並び', '末尾',
    'ジャンジャン', 'ドリドリ', 'ジャグラー', 'ハナハナ', 'ノーマル', 'AT', 'BT',
)

# 長町南バラエティの島ブロック定義（2026-12 確認済みフロア構成）。
_NAGAMACHI_BLOCKS = (
    ('500番台（A・BT）', 500, 599),
    ('629〜660（中央バラ）', 629, 660),
    ('677〜696（奥スマスロ）', 677, 696),
)

_NORMAL_KEYWORDS = (
    'ジャグラー', 'マイジャグ', 'ゴージャグ', 'ゴーゴージャグ', 'ファンキー', 'アイム',
    'ハッピー', 'ミスタージャグ', 'ウルトラミラクル', 'ガールズ',
    'ハナハナ', 'キングハナハナ', 'ドラゴンハナハナ', 'スターハナハナ', 'ニューキング',
)


def display_machine_name(name: str | None) -> str:
    """半角カナだけ全角にそろえる（list_views.displayMachineName / share_viewer と同じ規則）。"""
    return _HALF_KANA_RE.sub(lambda m: unicodedata.normalize('NFKC', m.group(0)), str(name or ''))


def fold_text(value: str | None) -> str:
    return unicodedata.normalize('NFKC', str(value or '')).replace(' ', '').replace('\u3000', '')


def norm_event_name(name: str | None) -> str:
    """共有カレンダー normTrendEventName と同一のイベント名正規化。"""
    s = re.sub(r'^[＊*]+', '', str(name or ''))
    return fold_text(s)


def machine_identity(name: str | None) -> str:
    return ' '.join(display_machine_name(name).replace('+', ' ').split()).strip()


def shift_day(day: str, delta: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=delta)).isoformat()


def jst_now(clock=None) -> datetime:
    now = clock() if clock is not None else datetime.now(JST)
    if now.tzinfo is None:
        return now.replace(tzinfo=JST)
    return now.astimezone(JST)


def prediction_target_day(now: datetime) -> str:
    """日次学習と同一の対象日切替（23:30以降は翌日、23:30前は当日）。"""
    local = jst_now(lambda: now)
    if local.hour * 60 + local.minute >= 23 * 60 + 30:
        return (local.date() + timedelta(days=1)).isoformat()
    return local.date().isoformat()


def is_juggler(machine: str) -> bool:
    f = fold_text(machine)
    return 'ジャグラー' in f or any(k in f for k in ('マイジャグ', 'ゴージャグ', 'ファンキー', 'アイム', 'ハッピー', 'ミスタージャグ'))


def is_hanahana(machine: str) -> bool:
    f = fold_text(machine)
    return 'ハナハナ' in f or 'ニューキング' in f


def is_normal_machine(machine: str) -> bool:
    f = fold_text(machine)
    return any(k in f for k in _NORMAL_KEYWORDS)


def is_gogo3(machine: str) -> bool:
    f = fold_text(machine)
    return 'ゴーゴージャグラー3' in f or 'ゴージャグ3' in f


def _parse_iso_time(value: str | None) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=JST)


def _signed(val: int | None) -> str:
    if val is None:
        return '—'
    return f'+{val:,}' if val > 0 else f'{val:,}'


def _signed_medals(val: int | None) -> str:
    if val is None:
        return '差枚不明'
    return f'{_signed(val)}枚'


def _meruhen_net(row: dict) -> int | None:
    jo = row.get('jo_net')
    if isinstance(jo, int) and not isinstance(jo, bool):
        return jo
    store = row.get('store') or 'nagamachiminami'
    day = row.get('day') or ''
    if core.meruhen_net_hidden(store, day):
        return None
    gm = row.get('graph_measurement')
    if isinstance(gm, dict):
        if gm.get('curve_remote') is True and not isinstance(gm.get('curve'), list):
            est = gm.get('net_estimate')
            if (isinstance(est, dict)
                    and isinstance(est.get('value'), int) and not isinstance(est.get('value'), bool)
                    and est.get('max_hold') == row.get('max_hold')
                    and est.get('games') == row.get('games')):
                return est['value']
            return None
        val = core.meruhen_net_estimate(gm, row.get('max_hold'), row.get('games'))
        if isinstance(val, int) and not isinstance(val, bool):
            return val
    return None


def _pscube_net(row: dict) -> int | None:
    nm = row.get('net_medals')
    if isinstance(nm, int) and not isinstance(nm, bool):
        return nm
    est = row.get('net_estimate')
    if isinstance(est, dict):
        v = est.get('value')
        if isinstance(v, int) and not isinstance(v, bool) and abs(v) <= 1_000_000:
            method = est.get('method')
            src = row.get('source_site')
            if src == 'site777' and (method == 'site777-axis-pixels-v2'
                                     or (method == 'site777-axis-pixels-v1' and v % 50 == 0)):
                return v
            if src == 'anaslo' and method == 'anaslo-graph-v1':
                return v
    return None


def record_net(row: dict) -> int | None:
    if str(row.get('store', '')).startswith('pscube:'):
        return _pscube_net(row)
    return _meruhen_net(row)


def _implausible(row: dict) -> bool:
    games = row.get('games') or 0
    bb = row.get('bb') or 0
    rb = row.get('rb') or 0
    out = row.get('max_hold') or row.get('output') or 0
    return games > 20000 or bb > 500 or rb > 500 or out > 100000


def _merge_event_maps(maps: list[list[dict]], *, pscube: bool = False) -> dict[tuple[str, str], dict]:
    merged: dict[tuple[str, str], dict] = {}
    for items in maps:
        for raw in items or ():
            if not isinstance(raw, dict):
                continue
            day = raw.get('day')
            if not isinstance(day, str) or not _ISO_DAY_RE.match(day):
                continue
            if pscube:
                st = str(raw.get('store') or '')
                rate = str(raw.get('rate') or '20')
                if st.startswith('pscube:'):
                    store = st
                elif st == 'c740601' and rate == '20':
                    store = PSTATION_STORE
                else:
                    continue
            else:
                store = str(raw.get('store') or '')
                if store not in ('nagamachiminami', 'saiwaichou'):
                    continue
            name = raw.get('name')
            clean_name = name.strip() if isinstance(name, str) and name.strip() else None
            updated = raw.get('updated_at')
            at = _parse_iso_time(updated)
            key = (store, day)
            old = merged.get(key)
            if old is None:
                merged[key] = {'store': store, 'day': day, 'name': clean_name, 'updated_at': updated, '_at': at}
                continue
            old_at = old['_at']
            if at is not None and (old_at is None or at >= old_at):
                merged[key] = {'store': store, 'day': day, 'name': clean_name, 'updated_at': updated, '_at': at}
    return {k: v for k, v in merged.items() if v.get('name')}


def _read_ro_sqlite(path: Path):
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)
    db.execute('PRAGMA query_only=ON')
    return db


def load_source_data(data_dir: Path, *, sync_dir: Path | None = None,
                     first_day: str | None = None) -> dict:
    """原本DB（読み取り専用）・共有イベント・週イベント履歴・500G未満控え・日次学習公開JSONを読む。"""
    data_dir = Path(data_dir)
    rows: list[dict] = []
    meruhen_event_lists: list[list[dict]] = []
    pscube_event_lists: list[list[dict]] = []
    history_weeks: dict[str, list[dict]] = {'nagamachiminami': [], 'saiwaichou': []}

    meruhen_db = data_dir / 'database.sqlite3'
    history_edits = None
    if meruhen_db.is_file():
        db = _read_ro_sqlite(meruhen_db)
        try:
            if first_day:
                cur = db.execute('SELECT payload FROM days WHERE day >= ?', (first_day,))
            else:
                cur = db.execute('SELECT payload FROM days')
            for (payload,) in cur:
                try:
                    r = json.loads(payload)
                except ValueError:
                    continue
                if not isinstance(r, dict):
                    continue
                st = r.get('store')
                if st not in ('nagamachiminami', 'saiwaichou'):
                    continue
                if core.is_hidden_machine(st, r.get('machine') or ''):
                    continue
                if first_day and str(r.get('day') or '') < first_day:
                    continue
                for drop_key in ('graph', 'graph_image', 'graph_png'):
                    r.pop(drop_key, None)
                rows.append(r)
            ev_row = db.execute("SELECT value FROM app_state WHERE state_key='date_events'").fetchone()
            if ev_row and ev_row[0]:
                try:
                    meruhen_event_lists.append(json.loads(ev_row[0]))
                except ValueError:
                    pass
            hist_row = db.execute("SELECT value FROM app_state WHERE state_key='event_history_edits'").fetchone()
            if hist_row and hist_row[0]:
                try:
                    history_edits = json.loads(hist_row[0])
                except ValueError:
                    pass
        finally:
            db.close()

    pscube_db = data_dir / 'pscube.sqlite3'
    if pscube_db.is_file():
        db = _read_ro_sqlite(pscube_db)
        try:
            cur = db.execute('SELECT payload FROM records')
            for (payload,) in cur:
                try:
                    r = json.loads(payload)
                except ValueError:
                    continue
                if not isinstance(r, dict):
                    continue
                if str(r.get('store')) != 'c740601' or str(r.get('rate')) != '20':
                    continue
                if first_day and str(r.get('day') or '') < first_day:
                    continue
                rows.append({**r, 'store': PSTATION_STORE})
            ev_row = db.execute("SELECT value FROM state WHERE key='date_events'").fetchone()
            if ev_row and ev_row[0]:
                try:
                    pscube_event_lists.append(json.loads(ev_row[0]))
                except ValueError:
                    pass
        finally:
            db.close()

    # 同期フォルダにある共有イベント・共有履歴編集も読み取り専用で重ねる（最新入力優先）。
    if sync_dir is not None and Path(sync_dir).is_dir():
        for fname, target_list, is_ps in (
            ('database-events-shared.json', meruhen_event_lists, False),
            ('pscube-events-shared.json', pscube_event_lists, True),
        ):
            p = Path(sync_dir) / fname
            if p.is_file():
                try:
                    doc = json.loads(p.read_text(encoding='utf-8-sig'))
                    if isinstance(doc, dict) and isinstance(doc.get('events'), list):
                        target_list.append(doc['events'])
                except (OSError, ValueError):
                    pass

    # 週イベント履歴（長町南・幸町）をマテリアライズ（読めなくても続行）。
    try:
        import event_history_data as ehd
        base_n = ehd.load_base()
        edits = history_edits if isinstance(history_edits, dict) else ehd.empty_edits()
        if sync_dir is not None:
            shared_hist = Path(sync_dir) / 'database-event-history-shared.json'
            if shared_hist.is_file():
                try:
                    inc = json.loads(shared_hist.read_text(encoding='utf-8-sig'))
                    edits, *_ = ehd.merge_edits(edits, inc, base_n)
                except Exception:  # noqa: BLE001 - 共有履歴が読めなくても本体だけで続行
                    pass
        weeks_n, _ = ehd.materialize(base_n, edits)
        history_weeks['nagamachiminami'] = weeks_n
        if ehd.VARIETY_KEY in edits:
            weeks_s, _ = ehd.materialize(ehd.saiwaichou_base(), edits[ehd.VARIETY_KEY])
            history_weeks['saiwaichou'] = weeks_s
    except Exception:  # noqa: BLE001 - 週イベント履歴が無いテスト環境でも安全に続行
        pass

    # P-STATION サイトセブン500G未満の控え（day -> {machine: [rack, ...]}）。
    low_racks_by_day: dict[str, dict[str, list[int]]] = {}
    staging = data_dir / 'site777-staging'
    if staging.is_dir():
        for p in sorted(staging.glob('*-low.json')):
            day = p.name[:-len('-low.json')]
            if not _ISO_DAY_RE.match(day):
                continue
            if first_day and day < first_day:
                continue
            try:
                raw = json.loads(p.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                continue
            if not isinstance(raw, dict):
                continue
            cleaned: dict[str, list[int]] = {}
            for m, rks in raw.items():
                if not isinstance(m, str) or not isinstance(rks, list):
                    continue
                valid_rks = [int(x) for x in rks if isinstance(x, int) and not isinstance(x, bool) and x > 0]
                if valid_rks:
                    cleaned[m] = valid_rks
            if cleaned:
                low_racks_by_day[day] = cleaned

    # 日次学習の公開用JSON（journal.sqlite3 の成績表は一切開かない）。
    daily_doc = None
    dl_path = data_dir / 'daily-learning.json'
    if dl_path.is_file():
        try:
            raw_dl = json.loads(dl_path.read_text(encoding='utf-8'))
            if isinstance(raw_dl, dict) and raw_dl.get('format') == 'daily-learning' and isinstance(raw_dl.get('days'), list):
                daily_doc = raw_dl
        except (OSError, ValueError):
            pass

    events = {}
    events.update(_merge_event_maps(meruhen_event_lists, pscube=False))
    events.update(_merge_event_maps(pscube_event_lists, pscube=True))

    return {
        'rows': rows,
        'events': events,
        'history_weeks': history_weeks,
        'low_racks_by_day': low_racks_by_day,
        'daily_doc': daily_doc,
    }


def _daily_candidates_for(daily_doc: dict | None, store: str, target: str) -> dict:
    """日次学習公開JSONから (target, store) の採用・学習・従来候補の台集合を返す。"""
    selected: dict[int, dict] = {}
    learned: set[int] = set()
    current: set[int] = set()
    groups: list[dict] = []
    if not isinstance(daily_doc, dict):
        return {'selected': selected, 'learned': learned, 'current': current, 'groups': groups}
    day_entry = next((d for d in daily_doc.get('days', []) if isinstance(d, dict) and d.get('target') == target), None)
    if not day_entry:
        return {'selected': selected, 'learned': learned, 'current': current, 'groups': groups}
    for g in day_entry.get('groups', []):
        if not isinstance(g, dict) or g.get('store') != store:
            continue
        groups.append(g)
        active = g.get('active', 'current')
        for item in g.get('learned') or ():
            if isinstance(item, list) and len(item) == 4 and isinstance(item[3], int):
                learned.add(item[3])
        for item in g.get('current') or ():
            if isinstance(item, list) and len(item) == 4 and isinstance(item[3], int):
                current.add(item[3])
        for rank_idx, item in enumerate(g.get('selected') or (), start=1):
            if isinstance(item, list) and len(item) == 4 and isinstance(item[3], int):
                rack = item[3]
                selected[rack] = {
                    'rack': rack,
                    'machine': str(item[2]),
                    'group': str(g.get('name') or item[2]),
                    'active': active,
                    'rank': rank_idx,
                }
    return {'selected': selected, 'learned': learned, 'current': current, 'groups': groups}


def _extract_event_machine_matches(event_name: str, machines: list[str]) -> list[str]:
    """R3準拠：イベント名と実在機種名の共通語一致（漢字2字以上 or カタカナ・漢字・英数4字以上、汎用語除外）。"""
    ev = norm_event_name(event_name)
    if not ev:
        return []
    ev_lower = ev.lower()
    matched: list[str] = []
    for m in sorted(set(machines)):
        nfkc_m = unicodedata.normalize('NFKC', str(m or '')).strip()
        if not nfkc_m:
            continue
        # 機種名の先頭記号（スマスロ/パチスロ/L/S/P/e）と末尾の型式コードだけを外す。
        stripped = re.sub(r'^(?:スマスロ|パチスロ)\s*', '', nfkc_m)
        stripped = re.sub(r'^[LSPe](?=\s|[^\x00-\x7F])\s*', '', stripped)
        core_m = fold_text(stripped)
        core_m = re.sub(r'[A-Za-z0-9]{2,4}$', '', core_m) or core_m
        tokens = [t for t in re.split(r'[^一-龥ァ-ヶーa-zA-Z0-9]+', core_m) if t]
        if core_m and core_m not in tokens:
            tokens.insert(0, core_m)
        hit = False
        for tok in tokens:
            if len(tok) < 2:
                continue
            tl = tok.lower()
            max_len = min(len(tl), len(ev_lower))
            for length in range(max_len, 1, -1):
                for i in range(0, len(tl) - length + 1):
                    sub = tok[i:i + length]
                    sub_l = tl[i:i + length]
                    if sub_l not in ev_lower:
                        continue
                    if any(sub == g or sub in g for g in _GENERIC_EVENT_WORDS):
                        continue
                    kanji_count = sum('\u4e00' <= ch <= '\u9fff' for ch in sub)
                    if kanji_count >= 2 or len(sub) >= 4:
                        hit = True
                        break
                if hit:
                    break
            if hit:
                break
        if hit:
            matched.append(m)
    return matched


def is_pscube_physical_adjacent(rack_a: int, rack_b: int) -> bool:
    """P-STATIONの物理隣接判定：a < b の間の整数がすべて末尾4または9の欠番だけなら隣接とみなす。"""
    if rack_b <= rack_a:
        return False
    for n in range(rack_a + 1, rack_b):
        if n % 10 not in (4, 9):
            return False
    return True


def _reconstruct_pscube_floor(store_rows: list[dict], low_racks_by_day: dict[str, dict[str, list[int]]],
                              input_day: str, window_days: int = 14) -> dict[int, str]:
    """直近 window_days 暦日（<= input_day）の記録＋500G未満控えから最新の (rack -> machine) を復元する。"""
    first = shift_day(input_day, -(window_days - 1))
    latest_by_rack: dict[int, tuple[str, str]] = {}
    for r in store_rows:
        d = r.get('day') or ''
        if not (first <= d <= input_day):
            continue
        rack = r.get('rack')
        m = r.get('machine')
        if not isinstance(rack, int) or rack <= 0 or not isinstance(m, str) or not m.strip():
            continue
        prev = latest_by_rack.get(rack)
        if prev is None or d >= prev[0]:
            latest_by_rack[rack] = (d, machine_identity(m))
    for d, m_map in low_racks_by_day.items():
        if not (first <= d <= input_day):
            continue
        for m, rks in m_map.items():
            mid = machine_identity(m)
            for rack in rks:
                prev = latest_by_rack.get(rack)
                if prev is None or d > prev[0]:
                    latest_by_rack[rack] = (d, mid)
    return {rk: m for rk, (_, m) in sorted(latest_by_rack.items())}


def _rack_summary_detail(row: dict | None, *, prefix: str = '') -> str:
    if row is None:
        return (prefix + '前日データなし').strip()
    g = int(row.get('games') or 0)
    bb = int(row.get('bb') or 0)
    rb = int(row.get('rb') or 0)
    net = record_net(row)
    parts = [f'前日 {g:,}G', _signed_medals(net)]
    if g > 0 and (bb > 0 or rb > 0):
        parts.append(f'BB{bb}/RB{rb}')
    body = '・'.join(parts)
    return f'{prefix}{body}' if prefix else body


def _candidate_tags(rack: int, dl: dict) -> list[str]:
    tags: list[str] = []
    sel = dl['selected'].get(rack)
    in_l = rack in dl['learned']
    in_c = rack in dl['current']
    if sel:
        tags.append('採用中' if sel['active'] == 'learned' else '採用(従来)')
    if in_l and in_c:
        tags.append('学習&従来W')
    elif in_l and not sel:
        tags.append('学習候補')
    elif in_c and not sel:
        tags.append('従来候補')
    return tags[:3]


def _pick_pstation_racks(day_by_rack: dict[int, dict], floor: dict[int, str], dl: dict,
                         predicate, *, priority_fn=None, limit: int = 12) -> list[dict]:
    """条件 predicate(rack, machine) に合う台を日次候補優先でピックアップする。"""
    items: list[tuple[tuple, dict]] = []
    for rack, machine in sorted(floor.items()):
        if not predicate(rack, machine):
            continue
        row = day_by_rack.get(rack)
        in_sel = rack in dl['selected']
        in_l = rack in dl['learned']
        in_c = rack in dl['current']
        if not (in_sel or in_l or in_c):
            # 日次候補が無い日（予告日等）のみ直近稼働ありを拾う
            if dl['selected'] or dl['learned'] or dl['current']:
                continue
            if row is None or int(row.get('games') or 0) < 1000:
                continue
        prio = priority_fn(rack, machine, row) if priority_fn else 0
        rank_ord = dl['selected'][rack]['rank'] if in_sel else 99
        games = int(row.get('games') or 0) if row else 0
        key = (
            0 if prio > 0 else 1,
            -prio,
            0 if in_sel else 1,
            0 if (in_l and in_c) else 1,
            rank_ord,
            -games,
            rack,
        )
        tags = _candidate_tags(rack, dl)
        if prio >= 2:
            tags = ['最優先', *tags][:3]
        items.append((key, {
            'rack': rack,
            'machine': display_machine_name(machine),
            'detail': _rack_summary_detail(row),
            'tags': tags,
        }))
    items.sort(key=lambda x: x[0])
    return [x[1] for x in items[:limit]]


def _build_pstation_entry(target: str, input_day: str, event_name: str,
                          store_rows: list[dict], low_racks_by_day: dict[str, dict[str, list[int]]],
                          dl: dict) -> dict | None:
    dt = date.fromisoformat(target)
    d_num = dt.day
    ev = norm_event_name(event_name)
    ev_upper = ev.upper()

    is_day5 = d_num in (5, 15, 25) or '進撃' in ev
    is_day23 = d_num == 23 or 'REEVOLUTION' in ev_upper
    is_seiretsu = '整列' in ev
    is_slosele = 'スロセレ' in ev
    is_janjan = 'ジャンジャンドリドリ' in ev
    is_caution_center = 'THECENTERA' in ev_upper
    is_caution_code = 'CODENUMBER' in ev_upper
    is_caution_kiwami = ('極取材' in ev or '極調査' in ev or '極スロ' in ev
                         or ev.startswith('極') or ev.endswith('極'))

    floor = _reconstruct_pscube_floor(store_rows, low_racks_by_day, input_day, window_days=14)
    if not floor:
        return None
    day_by_rack = {r['rack']: r for r in store_rows if r.get('day') == input_day and isinstance(r.get('rack'), int)}
    recent3_start = shift_day(input_day, -2)
    recent3_by_rack: dict[int, list[dict]] = defaultdict(list)
    for r in store_rows:
        d = r.get('day') or ''
        if recent3_start <= d <= input_day and isinstance(r.get('rack'), int):
            recent3_by_rack[r['rack']].append(r)

    matched_machines = _extract_event_machine_matches(event_name, list(floor.values()))

    tags: list[dict] = []
    sections: list[dict] = []

    if is_seiretsu:
        tags.append({'label': '整列ドリラー取材', 'tone': 'info'})
        # 1) 設置ちょうど3台機種の全一覧（前向き検証中 D4）
        by_machine: dict[str, list[int]] = defaultdict(list)
        for rk, m in floor.items():
            by_machine[m].append(rk)
        three_groups: list[tuple[tuple, dict]] = []
        for m, rks in sorted(by_machine.items()):
            if len(rks) != 3:
                continue
            rks_sorted = sorted(rks)
            nets3 = [record_net(r) for rk in rks_sorted for r in recent3_by_rack.get(rk, [])]
            known_nets = [n for n in nets3 if n is not None]
            sum3 = sum(known_nets) if known_nets else None
            sel_cnt = sum(1 for rk in rks_sorted if rk in dl['selected'])
            any_cnt = sum(1 for rk in rks_sorted if rk in dl['selected'] or rk in dl['learned'] or rk in dl['current'])
            g_tags = ['設置3台']
            if sel_cnt:
                g_tags.append(f'採用{sel_cnt}台')
            elif any_cnt:
                g_tags.append(f'候補{any_cnt}台')
            if is_pscube_physical_adjacent(rks_sorted[0], rks_sorted[1]) and is_pscube_physical_adjacent(rks_sorted[1], rks_sorted[2]):
                g_tags.append('3連番')
            detail = f'直近3日合計 {_signed_medals(sum3)}'
            if any_cnt:
                detail += f'・日次候補 {any_cnt}/3台'
            sort_key = (-sel_cnt, -any_cnt, sum3 if sum3 is not None else 0, rks_sorted[0])
            three_groups.append((sort_key, {
                'title': display_machine_name(m),
                'racks': rks_sorted,
                'machine': display_machine_name(m),
                'detail': detail,
                'tags': g_tags[:3],
            }))
        three_groups.sort(key=lambda x: x[0])
        if three_groups:
            sections.append({
                'title': f'設置ちょうど3台機種（全台系候補・{len(three_groups)}機種）',
                'badge': '前向き検証中',
                'tone': 'strong',
                'note': '過去3回・答え合わせ27箇所で設置3台機種の全台系が4/27（無作為の約4.5倍・p=0.009）。4・9欠番と500G未満台も含めて自動抽出しています。',
                'collapsed': False,
                'metrics': [],
                'racks': [],
                'groups': [g for _, g in three_groups[:MAX_GROUPS]],
            })

        # 2) 物理3連番窓の候補密集クラスタ（ジャグ・ハナは機種内のみ、AT・A/BTは機種跨ぎ許可）
        ordered_racks = sorted(floor.keys())
        clusters: list[tuple[tuple, dict]] = []
        has_dl = bool(dl['selected'] or dl['learned'] or dl['current'])
        for i in range(len(ordered_racks) - 2):
            r1, r2, r3 = ordered_racks[i], ordered_racks[i + 1], ordered_racks[i + 2]
            if not (is_pscube_physical_adjacent(r1, r2) and is_pscube_physical_adjacent(r2, r3)):
                continue
            rks = [r1, r2, r3]
            ms = [floor[rk] for rk in rks]
            unique_ms = list(dict.fromkeys(ms))
            cross = len(unique_ms) > 1
            if cross and any(is_normal_machine(m) for m in ms):
                # 過去データでジャグ・ハナの機種跨ぎは 0/11（機種内完結のみ）
                continue
            sel_cnt = sum(1 for rk in rks if rk in dl['selected'])
            l_cnt = sum(1 for rk in rks if rk in dl['learned'])
            c_cnt = sum(1 for rk in rks if rk in dl['current'])
            any_cnt = sum(1 for rk in rks if rk in dl['selected'] or rk in dl['learned'] or rk in dl['current'])
            if has_dl and any_cnt < 2:
                continue
            if not has_dl:
                # 日次学習未生成時は前日高稼働（2500G以上）が2台以上ある物理3連番を参考抽出
                active_cnt = sum(1 for rk in rks if (day_by_rack.get(rk) or {}).get('games', 0) >= 2500)
                if active_cnt < 2:
                    continue
            prev_games = [int((day_by_rack.get(rk) or {}).get('games') or 0) for rk in rks]
            avg_g = round(sum(prev_games) / 3)
            nets = [record_net(day_by_rack[rk]) for rk in rks if rk in day_by_rack]
            known = [n for n in nets if n is not None]
            net_sum = sum(known) if known else None
            c_tags = ['機種跨ぎ' if cross else '機種内']
            if has_dl:
                c_tags.append(f'候補{any_cnt}/3台')
                if sel_cnt >= 2:
                    c_tags.append(f'採用{sel_cnt}台')
            else:
                c_tags.append(f'平均{avg_g:,}G')
            if len(unique_ms) == 1 and len(by_machine[unique_ms[0]]) == 3:
                c_tags.append('設置3台全台')
            m_label = ' ／ '.join(display_machine_name(m) for m in unique_ms)
            if has_dl:
                detail = f'日次候補 {any_cnt}/3台（採用{sel_cnt}・学習{l_cnt}・従来{c_cnt}）・前日平均 {avg_g:,}G・合計 {_signed_medals(net_sum)}'
            else:
                detail = f'前日平均 {avg_g:,}G・合計 {_signed_medals(net_sum)}'
            sort_key = (-any_cnt, -sel_cnt, -(l_cnt + c_cnt), 0 if not cross else 1, -avg_g, r1)
            clusters.append((sort_key, {
                'title': f'{r1}・{r2}・{r3}番（{m_label}）',
                'racks': rks,
                'machine': m_label,
                'detail': detail,
                'tags': c_tags[:3],
            }))
        clusters.sort(key=lambda x: x[0])
        if clusters:
            sections.append({
                'title': '3台並び候補（物理連番・候補密集）',
                'badge': '参考（探索）',
                'tone': 'info',
                'note': '4・9欠番をまたぐ物理3連番のうち候補が2〜3台密集する並び。ジャグラー・ハナハナは機種内完結のみ、AT・A/BTは機種跨ぎも含みます。',
                'collapsed': False,
                'metrics': [],
                'racks': [],
                'groups': [g for _, g in clusters[:10]],
            })
        sections.append({
            'title': '整列取材の立ち回り注意',
            'badge': '注意',
            'tone': 'caution',
            'note': '過去の答え合わせでは、3台並び以外の非対象台はプラス率32.5%・平均-294枚とメリハリが強めでした。並びの気配がない場合は深追い注意です。',
            'collapsed': True,
            'metrics': [],
            'racks': [],
            'groups': [],
        })

    if is_day5:
        tags.append({'label': '5のつく日／進撃', 'tone': 'strong'})
        racks5 = _pick_pstation_racks(
            day_by_rack, floor, dl,
            lambda _rk, m: is_normal_machine(m),
            priority_fn=lambda _rk, m, _row: 2 if is_gogo3(m) else (1 if is_juggler(m) else 0),
            limit=12,
        )
        sections.append({
            'title': 'ゴーゴージャグラー3・ノーマル候補ピックアップ',
            'badge': '前向き検証中',
            'tone': 'strong',
            'note': '過去31回でノーマル全体のプラス率45.5%（他日40.3%・p=0.0002）。既報ではゴーゴージャグラー3が特に強め（22日中21日で月平均超）でした。',
            'collapsed': False,
            'metrics': [],
            'racks': racks5,
            'groups': [],
        })

    if is_day23:
        tags.append({'label': '毎月23日／RE evolution', 'tone': 'strong'})
        racks23_special: list[dict] = []
        for rk, m in sorted(floor.items()):
            if rk % 100 == 23 and is_juggler(m):
                t = ['下2桁23', *_candidate_tags(rk, dl)]
                racks23_special.append({
                    'rack': rk,
                    'machine': display_machine_name(m),
                    'detail': _rack_summary_detail(day_by_rack.get(rk)),
                    'tags': t[:3],
                })
        racks23_other = _pick_pstation_racks(
            day_by_rack, floor, dl,
            lambda rk, m: is_normal_machine(m) and not (rk % 100 == 23 and is_juggler(m)),
            limit=max(0, 12 - len(racks23_special)),
        )
        sections.append({
            'title': '下2桁「23」・ノーマル注目ピックアップ',
            'badge': '前向き検証中',
            'tone': 'strong',
            'note': '過去10回でノーマル全体のプラス率46.8%（他日40.6%・p=0.0022）。既報では台番下2桁23のジャグラー（1323番マイジャグV等）や3台並び塊が好調でした。',
            'collapsed': False,
            'metrics': [],
            'racks': (racks23_special + racks23_other)[:MAX_RACKS],
            'groups': [],
        })

    if is_slosele:
        tags.append({'label': 'スロセレ', 'tone': 'info'})
        # 日次候補が同じ機種に3台以上集まっている機種を上位表示
        cand_by_m: dict[str, list[int]] = defaultdict(list)
        for rk, m in floor.items():
            if rk in dl['selected'] or rk in dl['learned'] or rk in dl['current']:
                cand_by_m[m].append(rk)
        slo_groups = []
        for m, rks in sorted(cand_by_m.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            if len(rks) < 2:
                continue
            rks_s = sorted(rks)[:8]
            slo_groups.append({
                'title': display_machine_name(m),
                'racks': rks_s,
                'machine': display_machine_name(m),
                'detail': f'日次候補 {len(rks)}台が集中',
                'tags': ['候補集中', f'{len(rks)}台'],
            })
        sections.append({
            'title': 'スロセレ（全台系・3台並び塊の後ヅモ参考）',
            'badge': '前向き検証中',
            'tone': 'info',
            'note': '過去4回中2回で全台系＋有意な3台並び塊（10/9マイV 22/28、10/30ファンキー 8/8）。当日発表の対象機種と塊への後ヅモ向きです。',
            'collapsed': False,
            'metrics': [],
            'racks': [],
            'groups': slo_groups[:6],
        })

    if matched_machines:
        tags.append({'label': '機種名入り取材', 'tone': 'strong'})
        mset = set(matched_machines)
        racks_m = _pick_pstation_racks(day_by_rack, floor, dl, lambda _rk, m: m in mset, limit=12)
        if not racks_m:
            # 対象機種に日次候補が無くても、前日稼働あり上位を参考表示
            for rk, m in sorted(floor.items()):
                if m in mset and len(racks_m) < 8:
                    racks_m.append({
                        'rack': rk,
                        'machine': display_machine_name(m),
                        'detail': _rack_summary_detail(day_by_rack.get(rk)),
                        'tags': ['機種名一致'],
                    })
        sections.append({
            'title': f'対象機種のピックアップ（{"・".join(display_machine_name(m) for m in matched_machines[:3])}）',
            'badge': '前向き検証中',
            'tone': 'strong',
            'note': 'イベント名に含まれる実在機種を自動抽出しています（R3準拠）。過去データでは名前に機種名が入る回は該当機種が第一候補でした。',
            'collapsed': False,
            'metrics': [],
            'racks': racks_m[:MAX_RACKS],
            'groups': [],
        })

    if is_janjan:
        tags.append({'label': 'ジャンジャンドリドリ', 'tone': 'info'})
        sections.append({
            'title': 'ジャンジャンドリドリ（過去1回のみ）',
            'badge': '参考（探索）',
            'tone': 'info',
            'note': '11/7はプラス率46.9%・平均+277枚・ジャグラー61%・最長11台並びでしたが、まだ1回のみで再現未確認です。',
            'collapsed': True,
            'metrics': [],
            'racks': [],
            'groups': [],
        })

    if is_caution_center:
        tags.append({'label': 'THE CENTER A（注意）', 'tone': 'caution'})
        sections.append({
            'title': 'THE CENTER A（過去根拠なし）',
            'badge': '注意',
            'tone': 'caution',
            'note': '過去3回平均33.4%・-126枚で、全台・末尾・並びの有意検出はいずれも0回でした。',
            'collapsed': False,
            'metrics': [],
            'racks': [],
            'groups': [],
        })

    if is_caution_code:
        tags.append({'label': 'CODE NUMBER（注意）', 'tone': 'caution'})
        sections.append({
            'title': 'CODE NUMBER（過去根拠なし）',
            'badge': '注意',
            'tone': 'caution',
            'note': '過去4回すべてで末尾の有意な偏りは確認されていません（0/4日）。末尾狙いの根拠は薄めです。',
            'collapsed': False,
            'metrics': [],
            'racks': [],
            'groups': [],
        })

    if is_caution_kiwami and not sections:
        tags.append({'label': '極シリーズ（注意）', 'tone': 'caution'})
        sections.append({
            'title': '極シリーズ（過去根拠なし）',
            'badge': '注意',
            'tone': 'caution',
            'note': '過去4回の調査では全台系の有意検出は0回でした。過度な期待は禁物です。',
            'collapsed': False,
            'metrics': [],
            'racks': [],
            'groups': [],
        })

    if not sections:
        return None
    return {
        'store': PSTATION_STORE,
        'event_name': event_name,
        'tags': tags[:MAX_TAGS],
        'sections': sections[:MAX_SECTIONS],
        'caveat': CAVEAT,
    }


def _nagamachi_block(rack: int) -> str:
    for label, lo, hi in _NAGAMACHI_BLOCKS:
        if lo <= rack <= hi:
            return label
    return 'その他バラ'


def _week_history_grades(weeks: list[dict], week_monday: str, input_day: str) -> tuple[set[str], set[str]]:
    """長町南の週イベント履歴（day <= input_day のセルのみ）から、今週優/良済み機種と直近5暦日優/良済み機種を返す。"""
    week_good: set[str] = set()
    recent5_good: set[str] = set()
    recent5_start = shift_day(input_day, -4)
    for w in weeks or ():
        if w.get('type') != 'バラエティ':
            continue
        w_from = w.get('from')
        if not isinstance(w_from, str) or not _ISO_DAY_RE.match(w_from):
            continue
        for m in w.get('machines') or ():
            results = m.get('results') or ()
            names = [machine_identity(m.get('name'))]
            if m.get('record_name'):
                names.append(machine_identity(m.get('record_name')))
            for idx, sym in enumerate(results):
                if sym not in ('優', '良'):
                    continue
                d = shift_day(w_from, idx)
                if d > input_day:
                    continue  # リーク防止：target 当日以降は絶対に読まない
                if week_monday <= d <= input_day:
                    week_good.update(names)
                if recent5_start <= d <= input_day:
                    recent5_good.update(names)
    return week_good, recent5_good


def _build_nagamachi_entry(target: str, input_day: str, event_name: str,
                           store_rows: list[dict], history_weeks: list[dict],
                           dl: dict) -> dict | None:
    ev = norm_event_name(event_name)
    is_variety = 'バラエティ' in ev
    is_four = '4台構成' in ev
    is_half = '半列' in ev
    is_osusume = '4大おススメ' in ev or '4大オススメ' in ev

    day_rows = [r for r in store_rows if r.get('day') == input_day and not _implausible(r)]
    if not day_rows:
        return None
    all_machines = sorted({machine_identity(r.get('machine')) for r in day_rows if r.get('machine')})
    matched_machines = _extract_event_machine_matches(event_name, all_machines)

    tags: list[dict] = []
    sections: list[dict] = []

    if is_variety:
        tags.append({'label': 'バラエティ週', 'tone': 'info'})
        variety_set = {machine_identity(m) for m in core.variety_machines(day_rows)}
        dt_t = date.fromisoformat(target)
        week_monday = (dt_t - timedelta(days=dt_t.weekday())).isoformat()
        week_has_days = week_monday <= input_day
        week_good, recent5_good = _week_history_grades(history_weeks, week_monday, input_day)

        # 今週（月〜input_day）のバラエティ実績を島ブロック別・機種別に集計
        week_rows = [
            r for r in store_rows
            if week_has_days and week_monday <= (r.get('day') or '') <= input_day
            and not _implausible(r) and machine_identity(r.get('machine')) in variety_set
        ]
        machine_week_max: dict[str, int] = {}
        machine_week_sum: dict[str, int] = defaultdict(int)
        block_nets: dict[str, list[int]] = defaultdict(list)
        block_over3k_machines: dict[str, set[str]] = defaultdict(set)
        block_good_machines: dict[str, set[str]] = defaultdict(set)
        for r in week_rows:
            mid = machine_identity(r.get('machine'))
            net = record_net(r)
            rk = int(r.get('rack') or 0)
            blk = _nagamachi_block(rk)
            if net is not None:
                block_nets[blk].append(net)
                machine_week_sum[mid] += net
                if mid not in machine_week_max or net > machine_week_max[mid]:
                    machine_week_max[mid] = net
                if net >= 3000:
                    block_over3k_machines[blk].add(mid)
            if mid in week_good:
                block_good_machines[blk].add(mid)

        # セクション1：島ブロック別の週内状況
        metrics: list[dict] = []
        if week_has_days:
            for blk, _lo, _hi in _NAGAMACHI_BLOCKS:
                nets = block_nets.get(blk, [])
                avg = round(sum(nets) / len(nets)) if nets else None
                over3k = len(block_over3k_machines.get(blk, set()))
                good_c = len(block_good_machines.get(blk, set()))
                val_parts = [f'平均{_signed(avg)}枚' if avg is not None else '集計なし', f'+3千超 {over3k}機種']
                if good_c:
                    val_parts.append(f'履歴優/良 {good_c}')
                metrics.append({
                    'label': blk,
                    'value': '・'.join(val_parts),
                    'tone': 'plus' if (avg or 0) > 0 else ('minus' if (avg or 0) < 0 else 'neutral'),
                })
            note_blk = f'今週（{int(week_monday[5:7])}/{int(week_monday[8:])}〜{int(input_day[5:7])}/{int(input_day[8:])}）のバラエティ島別実績。過去7日では+3,000枚超が1日8〜10機種へ増加傾向でした。'
        else:
            note_blk = '週初日のため今週の島別実績はまだありません（前週と切り替わっています）。'
        sections.append({
            'title': '島ブロック別の週内状況',
            'badge': '週内状況',
            'tone': 'info',
            'note': note_blk,
            'collapsed': False,
            'metrics': metrics[:MAX_METRICS],
            'racks': [],
            'groups': [],
        })

        # セクション2：バラエティ注目候補（参考）＆ セクション3：AT島警戒帯
        picks: list[tuple[tuple, dict]] = []
        traps: list[tuple[tuple, dict]] = []
        for r in day_rows:
            mid = machine_identity(r.get('machine'))
            if mid not in variety_set:
                continue
            rk = int(r.get('rack') or 0)
            blk = _nagamachi_block(rk)
            g = int(r.get('games') or 0)
            bb = int(r.get('bb') or 0)
            rb = int(r.get('rb') or 0)
            net = record_net(r)
            in_sel = rk in dl['selected']
            in_l = rk in dl['learned']
            in_c = rk in dl['current']
            is_at_island = 629 <= rk <= 696
            is_500 = 500 <= rk <= 599
            wk_max = machine_week_max.get(mid)
            has_over3k = wk_max is not None and wk_max >= 3000
            is_week_good = mid in week_good
            is_5d_gap = bool(history_weeks) and mid not in recent5_good

            # 警戒帯：629〜696番台で前日5,000G以上かつマイナス
            if is_at_island and g >= 5000 and net is not None and net < 0:
                t_tags = [blk.split('（')[0], '5,000G超マイナス']
                if in_sel or in_l or in_c:
                    t_tags.append('日次候補あり')
                traps.append(((-g, net, rk), {
                    'rack': rk,
                    'machine': display_machine_name(mid),
                    'detail': _rack_summary_detail(r),
                    'tags': t_tags[:3],
                }))
                continue

            score = 0
            reasons: list[str] = []
            if in_l and in_c:
                score += 4
                reasons.append('学習&従来W')
            elif in_sel:
                score += 3
                reasons.append('日次採用')
            elif in_l or in_c:
                score += 2
                reasons.append('日次候補')

            if is_500:
                if g >= 3000 and net is not None and net < 0:
                    score += 3
                    reasons.append('高稼働不発')
                elif g >= 2000 and rb > 0 and (g / rb) <= 300:
                    score += 2
                    reasons.append(f'RB 1/{round(g / rb)}')
            elif is_at_island:
                if not has_over3k and not is_week_good:
                    if net is not None and net >= 1000:
                        score += 3
                        reasons.append('週未爆発×好挙動')
                    elif in_sel or in_l or in_c:
                        score += 1
                        reasons.append('週未爆発')
                elif has_over3k:
                    score -= 1
                if is_week_good:
                    score -= 1

            if score < 2:
                continue
            r_tags = [blk.split('（')[0], *reasons][:3]
            if is_week_good:
                wk_note = '今週優/良済'
            elif has_over3k:
                wk_note = f'週最大{_signed(wk_max)}枚'
            elif week_has_days:
                wk_note = '週+3千未達' + ('・5日優良なし' if is_5d_gap else '')
            else:
                wk_note = '週初日'
            picks.append(((-score, 0 if in_sel else 1, -g, rk), {
                'rack': rk,
                'machine': display_machine_name(mid),
                'detail': f'{_rack_summary_detail(r)}・{wk_note}',
                'tags': r_tags,
            }))

        picks.sort(key=lambda x: x[0])
        if picks:
            sections.append({
                'title': 'バラエティ注目候補（参考）',
                'badge': '参考（探索）',
                'tone': 'strong',
                'note': '500番台の高稼働不発・好RB、629〜696番台の週内未爆発×好挙動、および日次候補W選出を優先表示（週履歴の優・良済みも考慮）。ローテーション読み自体は過去検証で不確実です。',
                'collapsed': False,
                'metrics': [],
                'racks': [x[1] for x in picks[:12]],
                'groups': [],
            })
        if traps:
            traps.sort(key=lambda x: x[0])
            sections.append({
                'title': f'警戒帯：AT島 前日5,000G超マイナス（{len(traps)}台）',
                'badge': '注意',
                'tone': 'caution',
                'note': '629〜696番台の前日5,000G以上＆マイナス台は、過去データ・10月バラエティ週とも翌日平均-1,000枚超の警戒帯でした。',
                'collapsed': True,
                'metrics': [],
                'racks': [x[1] for x in traps[:12]],
                'groups': [],
            })

    # 設置台数カウント（4台構成・半列用）
    by_machine_rows: dict[str, list[dict]] = defaultdict(list)
    for r in day_rows:
        if r.get('machine'):
            by_machine_rows[machine_identity(r['machine'])].append(r)

    def _pick_by_machines(target_machines: set[str], label_tag: str, limit: int = 12) -> list[dict]:
        out: list[tuple[tuple, dict]] = []
        has_dl = bool(dl['selected'] or dl['learned'] or dl['current'])
        for m in sorted(target_machines):
            for r in by_machine_rows.get(m, []):
                rk = int(r.get('rack') or 0)
                in_sel = rk in dl['selected']
                in_l = rk in dl['learned']
                in_c = rk in dl['current']
                if has_dl and not (in_sel or in_l or in_c):
                    continue
                g = int(r.get('games') or 0)
                if not has_dl and g < 1500:
                    continue
                t = _candidate_tags(rk, dl) or [label_tag]
                out.append(((0 if in_sel else 1, 0 if (in_l and in_c) else 1, -g, rk), {
                    'rack': rk,
                    'machine': display_machine_name(m),
                    'detail': _rack_summary_detail(r),
                    'tags': t[:3],
                }))
        out.sort(key=lambda x: x[0])
        return [x[1] for x in out[:limit]]

    if is_four:
        tags.append({'label': '4台構成週', 'tone': 'info'})
        four_m = {m for m, rs in by_machine_rows.items() if len(rs) == 4}
        racks4 = _pick_by_machines(four_m, '4台構成')
        sections.append({
            'title': f'4台構成の対象候補（設置4台：{len(four_m)}機種）',
            'badge': '前向き検証中',
            'tone': 'strong',
            'note': '設置ちょうど4台の機種（R2準拠）。過去データでは設置4台機種に+3,000枚超が出る割合が37.8%（他日31.0%）でした。',
            'collapsed': False,
            'metrics': [],
            'racks': racks4,
            'groups': [],
        })

    if is_half:
        tags.append({'label': '半列', 'tone': 'info'})
        half_m = {m for m, rs in by_machine_rows.items() if len(rs) in (7, 8)}
        racks_h = _pick_by_machines(half_m, '半列')
        sections.append({
            'title': f'半列の対象候補（設置7〜8台：{len(half_m)}機種）',
            'badge': '前向き検証中',
            'tone': 'info',
            'note': '設置7〜8台機種が対象範囲（R2準拠）。1機種1台型のため機種平均のプラス率は薄まりやすい傾向でした。',
            'collapsed': False,
            'metrics': [],
            'racks': racks_h,
            'groups': [],
        })

    if is_osusume or matched_machines:
        if matched_machines:
            tags.append({'label': '4大おススメ' if is_osusume else '機種名入りイベント', 'tone': 'strong'})
            racks_o = _pick_by_machines(set(matched_machines), '対象機種')
            sections.append({
                'title': f'対象機種のピックアップ（{"・".join(display_machine_name(m) for m in matched_machines[:4])}）',
                'badge': '前向き検証中',
                'tone': 'strong',
                'note': 'イベント名に明記された実在機種を自動抽出しています（R3準拠）。',
                'collapsed': False,
                'metrics': [],
                'racks': racks_o,
                'groups': [],
            })
        elif is_osusume:
            tags.append({'label': '4大おススメ（無記名注意）', 'tone': 'caution'})
            sections.append({
                'title': '4大おススメ（機種名の明記なし）',
                'badge': '注意',
                'tone': 'caution',
                'note': 'イベント名に機種名が明記されていません。10月末の無記名週は全体33.5%・平均-109枚と低調でした。',
                'collapsed': False,
                'metrics': [],
                'racks': [],
                'groups': [],
            })

    if not sections:
        return None
    return {
        'store': 'nagamachiminami',
        'event_name': event_name,
        'tags': tags[:MAX_TAGS],
        'sections': sections[:MAX_SECTIONS],
        'caveat': CAVEAT,
    }


def _build_saiwai_entry(target: str, input_day: str, event_name: str,
                        store_rows: list[dict], dl: dict) -> dict | None:
    dt = date.fromisoformat(target)
    m_num, d_num = dt.month, dt.day
    ev = norm_event_name(event_name)
    is_hana_day = d_num == 30 or '華の日' in ev
    is_day5 = d_num in (5, 15, 25)
    is_zorome = d_num in (11, 22) or m_num == d_num
    is_weekend = dt.weekday() in (5, 6)

    day_rows = [r for r in store_rows if r.get('day') == input_day and not _implausible(r)]
    if not day_rows:
        return None
    all_machines = sorted({machine_identity(r.get('machine')) for r in day_rows if r.get('machine')})
    matched_machines = _extract_event_machine_matches(event_name, all_machines)

    def _pick(predicate, limit: int = 12) -> list[dict]:
        out: list[tuple[tuple, dict]] = []
        has_dl = bool(dl['selected'] or dl['learned'] or dl['current'])
        for r in day_rows:
            mid = machine_identity(r.get('machine'))
            if not predicate(mid):
                continue
            rk = int(r.get('rack') or 0)
            in_sel = rk in dl['selected']
            in_l = rk in dl['learned']
            in_c = rk in dl['current']
            if has_dl and not (in_sel or in_l or in_c):
                continue
            g = int(r.get('games') or 0)
            if not has_dl and g < 1500:
                continue
            rank_ord = dl['selected'][rk]['rank'] if in_sel else 99
            out.append(((0 if in_sel else 1, 0 if (in_l and in_c) else 1, rank_ord, -g, rk), {
                'rack': rk,
                'machine': display_machine_name(mid),
                'detail': _rack_summary_detail(r),
                'tags': _candidate_tags(rk, dl),
            }))
        out.sort(key=lambda x: x[0])
        return [x[1] for x in out[:limit]]

    tags: list[dict] = []
    sections: list[dict] = []

    if is_hana_day:
        tags.append({'label': '毎月30日／華の日', 'tone': 'strong'})
        racks_h = _pick(is_hanahana)
        sections.append({
            'title': 'ハナハナ系の候補ピックアップ',
            'badge': '前向き検証中',
            'tone': 'strong',
            'note': '過去421日中13回で通常ハナハナのプラス率59.7%（他日33.4%、+26.3pt・p=0.0002、平均8,508G）。',
            'collapsed': False,
            'metrics': [],
            'racks': racks_h,
            'groups': [],
        })
        sections.append({
            'title': '華の日のジャグラー注意',
            'badge': '注意',
            'tone': 'caution',
            'note': '同日のジャグラーはプラス率33.6%（他日37.4%、-3.8pt）と弱めでした。',
            'collapsed': True,
            'metrics': [],
            'racks': [],
            'groups': [],
        })

    if is_day5 or is_zorome:
        labels = []
        notes = []
        if is_day5:
            tags.append({'label': '5のつく日（前向き検証中）', 'tone': 'strong'})
            labels.append('5のつく日')
            notes.append('5のつく日（42回）はジャグラー40.3% vs 37.0%（+3.3pt・p=0.0034・合算p=0.0002）。ハナハナは合算やや低め（p=0.020）。')
        if is_zorome:
            tags.append({'label': 'ゾロ目の日（前向き検証中）', 'tone': 'strong'})
            labels.append('ゾロ目の日')
            notes.append('ゾロ目の日（40回）はジャグラー40.2% vs 37.0%（+3.2pt・p=0.0034・合算p=0.007）。')
        racks_j = _pick(is_juggler)
        sections.append({
            'title': f'ジャグラー系の候補ピックアップ（{"・".join(labels)}）',
            'badge': '前向き検証中',
            'tone': 'strong',
            'note': ' '.join(notes),
            'collapsed': False,
            'metrics': [],
            'racks': racks_j,
            'groups': [],
        })

    if is_weekend and not is_hana_day:
        tags.append({'label': '土日（ハナハナ注意）', 'tone': 'caution'})
        sections.append({
            'title': '土日（ハナハナ低め注意）',
            'badge': '注意',
            'tone': 'caution',
            'note': '過去421日中119日で通常ハナハナのプラス率31.4%（平日35.4%、-4.0pt・p=0.0002）。ジャグラーは平日と差なし（37.3%）でした。',
            'collapsed': bool(sections),
            'metrics': [],
            'racks': [],
            'groups': [],
        })

    if matched_machines:
        tags.append({'label': '機種名入りイベント', 'tone': 'strong'})
        mset = set(matched_machines)
        sections.append({
            'title': f'対象機種のピックアップ（{"・".join(display_machine_name(m) for m in matched_machines[:3])}）',
            'badge': '前向き検証中',
            'tone': 'strong',
            'note': 'イベント名に含まれる実在機種を自動抽出しています（R3準拠）。',
            'collapsed': False,
            'metrics': [],
            'racks': _pick(lambda m: m in mset),
            'groups': [],
        })

    if not sections:
        return None
    return {
        'store': 'saiwaichou',
        'event_name': event_name,
        'tags': tags[:MAX_TAGS],
        'sections': sections[:MAX_SECTIONS],
        'caveat': CAVEAT,
    }


def build_document(source: dict, *, now: datetime | None = None,
                   target_days: list[str] | None = None) -> dict:
    """読み込み済みデータから event-candidates.json の文書全体を組み立てる。"""
    stamp = jst_now(lambda: now) if now is not None else jst_now()
    rows = source.get('rows') or []
    events = source.get('events') or {}
    history_weeks = source.get('history_weeks') or {}
    low_racks_by_day = source.get('low_racks_by_day') or {}
    daily_doc = source.get('daily_doc')

    rows_by_store: dict[str, list[dict]] = defaultdict(list)
    days_by_store: dict[str, list[str]] = defaultdict(list)
    seen_days: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        st = r.get('store')
        d = r.get('day')
        if st in STORES and isinstance(d, str) and _ISO_DAY_RE.match(d):
            rows_by_store[st].append(r)
            seen_days[st].add(d)
    for st in STORES:
        days_by_store[st] = sorted(seen_days[st])

    if target_days is None:
        primary = prediction_target_day(stamp)
        cand_days: set[str] = {primary, shift_day(primary, 1)}
        for st in STORES:
            for d in days_by_store[st][-7:]:
                cand_days.add(shift_day(d, 1))
        ordered_targets = sorted(cand_days, reverse=True)[:MAX_OUTPUT_DAYS]
    else:
        ordered_targets = sorted(set(target_days), reverse=True)[:MAX_OUTPUT_DAYS]

    iso_stamp = stamp.isoformat(timespec='seconds')
    out_days: list[dict] = []
    for target in ordered_targets:
        store_entries: list[dict] = []
        used_inputs: list[str] = []
        for st in STORES:
            # リーク防止：必ず target より前（day < target）の最新営業日だけを使う
            past_days = [d for d in days_by_store[st] if d < target]
            if not past_days:
                continue
            input_day = past_days[-1]
            # 入力日が対象日より4日以上古い場合は最新構成がズレているためスキップ
            if (date.fromisoformat(target) - date.fromisoformat(input_day)).days > 4:
                continue
            st_rows = [r for r in rows_by_store[st] if (r.get('day') or '') <= input_day]
            ev_obj = events.get((st, target))
            ev_name = str(ev_obj['name']) if ev_obj and ev_obj.get('name') else ''
            dl = _daily_candidates_for(daily_doc, st, target)

            if st == PSTATION_STORE:
                st_low = {d: v for d, v in low_racks_by_day.items() if d <= input_day}
                entry = _build_pstation_entry(target, input_day, ev_name, st_rows, st_low, dl)
            elif st == 'nagamachiminami':
                entry = _build_nagamachi_entry(target, input_day, ev_name, st_rows,
                                               history_weeks.get('nagamachiminami', []), dl)
            else:
                entry = _build_saiwai_entry(target, input_day, ev_name, st_rows, dl)

            if entry is not None:
                store_entries.append(entry)
                used_inputs.append(input_day)
        if store_entries:
            out_days.append({
                'target': target,
                'input_day': max(used_inputs),
                'generated_at': iso_stamp,
                'stores': store_entries,
            })

    return {
        'format': FORMAT,
        'version': VERSION,
        'updated_at': iso_stamp,
        'days': out_days,
    }


def _append_history(data_dir: Path, doc: dict) -> int:
    """ローカル振り返り用に未記録の (target, store, input_day, event_name) スナップショットを追記する。"""
    hist_dir = Path(data_dir) / HISTORY_DIR
    hist_path = hist_dir / HISTORY_FILE
    seen: set[tuple[str, str, str, str]] = set()
    if hist_path.is_file():
        try:
            for line in hist_path.read_text(encoding='utf-8').splitlines():
                if not line.strip():
                    continue
                rec = json.loads(line)
                seen.add((str(rec.get('target', '')), str(rec.get('store', '')),
                          str(rec.get('input_day', '')), str(rec.get('event_name', ''))))
        except (OSError, ValueError):
            pass
    added = 0
    lines: list[str] = []
    for day in doc.get('days') or ():
        target = day.get('target', '')
        input_day = day.get('input_day', '')
        gen_at = day.get('generated_at', '')
        for st in day.get('stores') or ():
            key = (target, st.get('store', ''), input_day, st.get('event_name', ''))
            if key in seen:
                continue
            seen.add(key)
            lines.append(json.dumps({
                'target': target,
                'input_day': input_day,
                'generated_at': gen_at,
                **st,
            }, ensure_ascii=False, separators=(',', ':')) + '\n')
            added += 1
    if lines:
        hist_dir.mkdir(parents=True, exist_ok=True)
        with open(hist_path, 'a', encoding='utf-8') as f:
            f.writelines(lines)
    return added


def _encoded(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, separators=(',', ':'))


def run(data_dir: str | Path, *, sync: bool = True, clock=None, target_days: list[str] | None = None) -> dict:
    """原本から event-candidates.json を生成し、ローカルと同期フォルダへ書き出す。"""
    data_dir = Path(data_dir)
    now = jst_now(clock)
    folder = core.resolve_sync_dir(data_dir) if sync else None
    sync_path = Path(folder) if folder and Path(folder).is_dir() else None
    first_day = shift_day(prediction_target_day(now), -LOOKBACK_DAYS)
    source = load_source_data(data_dir, sync_dir=sync_path, first_day=first_day)
    doc = build_document(source, now=now, target_days=target_days)
    text = _encoded(doc)
    with atomic_writer(data_dir / FILE_NAME) as f:
        f.write(text)
    synced = False
    if sync_path is not None:
        try:
            with atomic_writer(sync_path / FILE_NAME) as f:
                f.write(text)
            synced = True
        except OSError:
            synced = False
    try:
        _append_history(data_dir, doc)
    except OSError:
        pass
    return {'document': doc, 'synced': synced, 'days': len(doc['days'])}


def sync_existing(data_dir: str | Path) -> bool:
    """ローカルに保存済みの event-candidates.json を同期フォルダへ書き直す（原本DBは開かない）。"""
    data_dir = Path(data_dir)
    src = data_dir / FILE_NAME
    if not src.is_file():
        return False
    folder = core.resolve_sync_dir(data_dir)
    if not folder or not Path(folder).is_dir():
        return False
    try:
        text = src.read_text(encoding='utf-8')
        raw = json.loads(text)
        if not isinstance(raw, dict) or raw.get('format') != FORMAT:
            return False
        with atomic_writer(Path(folder) / FILE_NAME) as f:
            f.write(text)
        return True
    except (OSError, ValueError):
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=Path(__file__).with_name('data'))
    parser.add_argument('--no-sync', action='store_true')
    args = parser.parse_args()
    result = run(args.data_dir, sync=not args.no_sync)
    print(f'イベント別候補を書き出しました（対象{result["days"]}日・同期{"済" if result["synced"] else "未"}）')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
