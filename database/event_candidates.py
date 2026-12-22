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
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import threading
import unicodedata
from urllib.parse import parse_qs, urlparse

import core
import event_learning
from file_io import atomic_writer
import process_lock
import pscube_import
import site777_absent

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
    'ぱちタウン', 'パチタウン', 'コレクション', 'ツキヌケ', '超RePlay', 'COMEBACK', 'CLIMAX',
    '全国結集', 'スロパチ', 'スロパチガール', 'スロパチステーション',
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


def _to_katakana(text: str) -> str:
    return ''.join(chr(ord(c) + 0x60) if '\u3041' <= c <= '\u3096' else c for c in text)


def norm_event_name(name: str | None) -> str:
    """PC・閲覧ページ・共有カレンダーで共通のイベント名正規化（2026-12-05 レビュー⑪）。

    先頭・末尾の空白と ＊/* を外し、NFKC・ひらがな→カタカナ・英字小文字化・空白除去する。
    """
    s = re.sub(r'^[\s\u3000＊*]+|[\s\u3000＊*]+$', '', str(name or ''))
    s = unicodedata.normalize('NFKC', s)
    s = _to_katakana(s).lower()
    return re.sub(r'[\s\u3000]+', '', s)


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
    """時差つきの ISO 日時だけを読む（core._event_time・GAS・閲覧ページ・共有カレンダーと同じ規則）。"""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else None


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
            if src == 'daidata' and method == 'daidata-graph-v1':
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


def _merge_meruhen_events(db_events: list[dict], shared_events: list[dict]) -> dict[tuple[str, str], dict]:
    """メルヘンのイベントを既存の core.merge_date_events と同じ規則で統合する（2026-12-05 レビュー⑪）。

    DB 由来は有効な全件（時刻なしも含む）、共有ファイル由来は core.pull_shared_events と同じく
    時差つき時刻のある有効件のみ採用する。消した印（name None）も新しい時刻なら反映し、最後に除外する。
    """
    stored = [e for e in (db_events or ()) if core._valid_date_event(e)]
    incoming = [e for e in (shared_events or ()) if core._valid_date_event(e) and 'updated_at' in e]
    merged, _, _ = core.merge_date_events(stored, incoming)
    return {
        (e['store'], e['day']): e
        for e in merged
        if e.get('store') in ('nagamachiminami', 'saiwaichou') and e.get('name')
    }


def _valid_pscube_events(raw_events, legacy_suffix=None) -> list[dict]:
    """pscube_import.validate_date_events と同じ規則で有効なイベントだけを取り出す。"""
    if raw_events is None and legacy_suffix is None:
        return []
    try:
        return pscube_import.validate_date_events(raw_events, legacy_suffix)
    except ValueError:
        valid: list[dict] = []
        if isinstance(legacy_suffix, list):
            for item in legacy_suffix:
                try:
                    valid = pscube_import.merge_date_events(valid, pscube_import.validate_date_events(None, [item]))
                except ValueError:
                    continue
        if isinstance(raw_events, list):
            for item in raw_events:
                try:
                    valid = pscube_import.merge_date_events(valid, pscube_import.validate_date_events([item]))
                except ValueError:
                    continue
        return valid


def _merge_pscube_events(db_events, shared_events, *, legacy_suffix=None) -> dict[tuple[str, str], dict]:
    """P-STATION のイベントを既存の pscube_import.merge_date_events と同じ規則で統合する（2026-12-05 レビュー⑪）。"""
    stored = _valid_pscube_events(db_events, legacy_suffix)
    incoming = _valid_pscube_events(shared_events)
    merged = pscube_import.merge_date_events(stored, incoming)
    out: dict[tuple[str, str], dict] = {}
    for e in merged:
        if e.get('store') == 'c740601' and e.get('rate') == '20' and e.get('name'):
            out[(PSTATION_STORE, e['day'])] = {
                'store': PSTATION_STORE,
                'day': e['day'],
                'name': e['name'],
                'updated_at': e['updated_at'],
            }
    return out


def _read_ro_sqlite(path: Path):
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)
    db.execute('PRAGMA query_only=ON')
    return db


def load_source_data(data_dir: Path, *, sync_dir: Path | None = None,
                     first_day: str | None = None) -> dict:
    """原本DB（読み取り専用）・共有イベント・週イベント履歴・500G未満控え・日次学習公開JSONを読む。"""
    data_dir = Path(data_dir)
    rows: list[dict] = []
    meruhen_db_events: list[dict] = []
    meruhen_shared_events: list[dict] = []
    pscube_db_events = None
    pscube_legacy_suffix = None
    pscube_shared_events = None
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
                    parsed_ev = json.loads(ev_row[0])
                    if isinstance(parsed_ev, list):
                        meruhen_db_events = parsed_ev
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
            # 鍵は ["店","貸玉","機種",台,"YYYY-MM-DD"] の JSON（pscube_import._record_key）。末尾の日付で先に絞り、
            # 古い日の記録まで全部を解析しない（2026-12-05 レビュー⑧）。形の違う鍵は従来どおり読んで Python で絞る。
            if first_day:
                cur = db.execute(
                    "SELECT payload FROM records WHERE key NOT LIKE '%\"]' OR substr(key, -12, 10) >= ?",
                    (first_day,))
            else:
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
                    pscube_db_events = json.loads(ev_row[0])
                except ValueError:
                    pass
            sf_row = db.execute("SELECT value FROM state WHERE key='suffix_events'").fetchone()
            if sf_row and sf_row[0]:
                try:
                    pscube_legacy_suffix = json.loads(sf_row[0])
                except ValueError:
                    pass
        finally:
            db.close()

    # 同期フォルダにある共有イベント・共有履歴編集も読み取り専用で重ねる（最新入力優先）。
    if sync_dir is not None and Path(sync_dir).is_dir():
        mp = Path(sync_dir) / 'database-events-shared.json'
        if mp.is_file():
            try:
                doc = json.loads(mp.read_text(encoding='utf-8-sig'))
                if isinstance(doc, dict) and isinstance(doc.get('events'), list):
                    meruhen_shared_events = doc['events']
            except (OSError, ValueError):
                pass
        pp = Path(sync_dir) / 'pscube-events-shared.json'
        if pp.is_file():
            try:
                doc = json.loads(pp.read_text(encoding='utf-8-sig'))
                if isinstance(doc, dict) and isinstance(doc.get('events'), list):
                    pscube_shared_events = doc['events']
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

    # P-STATION サイトセブン500G未満・データなし台の控え（day -> {model_codeまたは旧形式機種名: [rack, ...]}）。
    low_racks_by_day: dict[str, dict[str, list[int]]] = {}
    # 台データオンラインの控え（daidata-staging）は機種名がキー。両方を合わせて読む（2026-12-22）。
    for staging in (data_dir / 'site777-staging', data_dir / 'daidata-staging'):
        if not staging.is_dir():
            continue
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
            for m, rks in cleaned.items():
                kept = low_racks_by_day.setdefault(day, {})
                kept[m] = sorted({*kept.get(m, []), *rks})

    # 同日に全台がデータなし（site777-absent.json）だった機種のコード→機種名対応も補助参照する。
    low_model_names_by_day: dict[str, dict[str, str]] = {}
    for day, models in site777_absent.read(data_dir).items():
        if first_day and day < first_day:
            continue
        names_for_day: dict[str, str] = {}
        for model_code, entry in models.items():
            mname = entry.get('machine') if isinstance(entry, dict) else None
            if isinstance(model_code, str) and model_code.isdecimal() and isinstance(mname, str) and mname.strip():
                names_for_day[model_code] = mname.strip()
        if names_for_day:
            low_model_names_by_day[day] = names_for_day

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
    events.update(_merge_meruhen_events(meruhen_db_events, meruhen_shared_events))
    events.update(_merge_pscube_events(pscube_db_events, pscube_shared_events, legacy_suffix=pscube_legacy_suffix))

    return {
        'rows': rows,
        'events': events,
        'history_weeks': history_weeks,
        'low_racks_by_day': low_racks_by_day,
        'low_model_names_by_day': low_model_names_by_day,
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


# イベント名を機種ごとに分ける区切り（空白・括弧・中黒・読点・＆・＋・／など）。
_EVENT_SEGMENT_SPLIT = re.compile(r'[\s\u3000()（）\[\]［］【】「」『』・、，,&＆+＋/／|｜]+')


def _event_name_segments(event_name: str) -> list[str]:
    """イベント名を区切りで分け、正規化した区切りごとの文字列を返す（空は除く）。"""
    text = unicodedata.normalize('NFKC', str(event_name or ''))
    return [seg for seg in (norm_event_name(part) for part in _EVENT_SEGMENT_SPLIT.split(text)) if seg]


def _machine_match_length(segment_lower: str, machine: str, generic_norm: tuple[str, ...]) -> int:
    """区切り1つと機種名に共通する文字列のうち、条件（漢字2字以上 or 4字以上、汎用語除外）を満たすいちばん長いものの長さ。"""
    nfkc_m = unicodedata.normalize('NFKC', str(machine or '')).strip()
    if not nfkc_m:
        return 0
    # 機種名の先頭記号（スマスロ/パチスロ/L/S/P/e）と末尾の型式コードだけを外す。
    stripped = re.sub(r'^(?:スマスロ|パチスロ)\s*', '', nfkc_m)
    stripped = re.sub(r'^[LSPe](?=\s|[^\x00-\x7F])\s*', '', stripped)
    core_m = _to_katakana(fold_text(stripped))
    core_m = re.sub(r'[A-Za-z0-9]{2,4}$', '', core_m) or core_m
    tokens = [t for t in re.split(r'[^一-龥ァ-ヶーa-zA-Z0-9]+', core_m) if t]
    if core_m and core_m not in tokens:
        tokens.insert(0, core_m)
    best = 0
    for tok in tokens:
        if len(tok) < 2:
            continue
        tl = tok.lower()
        for length in range(min(len(tl), len(segment_lower)), max(best, 1), -1):
            found = False
            for i in range(0, len(tl) - length + 1):
                sub = tok[i:i + length]
                sub_l = tl[i:i + length]
                if sub_l not in segment_lower:
                    continue
                if any(sub_l == g or sub_l in g for g in generic_norm):
                    continue
                kanji_count = sum('\u4e00' <= ch <= '\u9fff' for ch in sub)
                if kanji_count >= 2 or len(sub) >= 4:
                    found = True
                    break
            if found:
                best = length
                break
    return best


def _extract_event_machine_matches(event_name: str, machines: list[str]) -> list[str]:
    """R3準拠：イベント名と実在機種名の共通語一致（漢字2字以上 or カタカナ・漢字・英数4字以上、汎用語除外）。

    イベント名を区切り（空白・括弧・中黒など）ごとに分け、区切りごとにいちばん長く一致した機種（同じ長さなら全部）を
    出す（2026-12-17）。以前は少しでも一致した機種を全部出しており、「4大おススメ（カバネリ 戦国乙女5 マギアレコード
    番長番付）」で「番長」の2字から別の機種「いざ番長」まで拾っていた。前向き検証（EVENT_RANGE_PLAN の R3、
    `review.py`）の判定の規則はイベント名全体でいちばん長い一致で、この画面用の抽出とは別（変えていない）。"""
    segments = _event_name_segments(event_name)
    if not segments:
        return []
    generic_norm = tuple(norm_event_name(g) for g in _GENERIC_EVENT_WORDS)
    candidates = sorted(set(machines))
    matched: set[str] = set()
    for seg in segments:
        seg_lower = seg.lower()
        scores = {m: _machine_match_length(seg_lower, m, generic_norm) for m in candidates}
        top = max(scores.values(), default=0)
        if top:
            tied = [m for m, score in scores.items() if score == top]
            # 同じ長さなら、区切りをそのまま名前に含む機種を優先する（「戦国乙女5」→ 戦国乙女5、戦国乙女4 は外す）。
            exact = [m for m in tied if seg_lower in norm_event_name(m)]
            matched.update(exact or tied)
    return [m for m in candidates if m in matched]


def is_pscube_physical_adjacent(rack_a: int, rack_b: int) -> bool:
    """P-STATIONの物理隣接判定：a < b の間の整数がすべて末尾4または9の欠番だけなら隣接とみなす。"""
    if rack_b <= rack_a:
        return False
    for n in range(rack_a + 1, rack_b):
        if n % 10 not in (4, 9):
            return False
    return True


_UNKNOWN_MODEL_PREFIX = '__unknown_model__:'


def _is_unknown_model(name: str | None) -> bool:
    return isinstance(name, str) and name.startswith(_UNKNOWN_MODEL_PREFIX)


def _display_floor_machine(name: str | None) -> str:
    if _is_unknown_model(name):
        return '機種未特定'
    return display_machine_name(name)


def _site777_model_code(row: dict) -> str | None:
    """サイトセブン出典URLの mdc（機種コード）を返す。取得できなければ None。"""
    url = row.get('source_url')
    if not isinstance(url, str) or 'm.site777.jp' not in url:
        return None
    try:
        vals = parse_qs(urlparse(url).query).get('mdc')
    except ValueError:
        return None
    if not vals or len(vals) != 1 or not vals[0].isdecimal():
        return None
    return vals[0]


def _reconstruct_pscube_floor(store_rows: list[dict], low_racks_by_day: dict[str, dict[str, list[int]]],
                              input_day: str, window_days: int = 14, *,
                              model_names_by_day: dict[str, dict[str, str]] | None = None) -> dict[int, str]:
    """直近 window_days 暦日（<= input_day）の記録＋500G未満控えから最新の (rack -> machine) を復元する。

    控え（日付-low.json）はサイトセブンの実保存形式では機種コード（数字）をキーにするため、
    同じ営業日の出典URL（mdc）から保存機種名へ対応付ける。同日の対応が不明・曖昧な場合は
    機種コードを表示名にせず、他機種へも誤割り当てしない（2026-12-13 点検④）。
    旧形式（機種名キー）の控えもそのまま扱う。
    """
    first = shift_day(input_day, -(window_days - 1))
    latest_by_rack: dict[int, tuple[str, str]] = {}
    day_model_names: dict[tuple[str, str], set[str]] = defaultdict(set)
    for r in store_rows:
        d = r.get('day') or ''
        if not (first <= d <= input_day):
            continue
        rack = r.get('rack')
        m = r.get('machine')
        if not isinstance(rack, int) or rack <= 0 or not isinstance(m, str) or not m.strip():
            continue
        mid = machine_identity(m)
        prev = latest_by_rack.get(rack)
        if prev is None or d >= prev[0]:
            latest_by_rack[rack] = (d, mid)
        mdc = _site777_model_code(r)
        if mdc is not None:
            day_model_names[(d, mdc)].add(mid)
        elif r.get('source_site') == 'daidata' and isinstance(r.get('source_url'), str):
            # 台データオンラインの控えのキーは出典URLの model（サイトの機種名）。保存名と違う表記でも同じ機種に数える。
            for name in parse_qs(urlparse(r['source_url']).query).get('model', [])[:1]:
                day_model_names[(d, name.strip())].add(mid)
    for d in sorted(low_racks_by_day):
        if not (first <= d <= input_day):
            continue
        m_map = low_racks_by_day[d]
        for key, rks in m_map.items():
            raw_key = str(key).strip()
            if not raw_key:
                continue
            if raw_key.isdecimal():
                names = day_model_names.get((d, raw_key))
                if names and len(names) == 1:
                    resolved = next(iter(names))
                else:
                    absent_name = (model_names_by_day or {}).get(d, {}).get(raw_key)
                    if not names and isinstance(absent_name, str) and absent_name.strip():
                        resolved = machine_identity(absent_name)
                    else:
                        resolved = f'{_UNKNOWN_MODEL_PREFIX}{d}:{raw_key}'
            else:
                names = day_model_names.get((d, raw_key))
                resolved = next(iter(names)) if names and len(names) == 1 else machine_identity(raw_key)
            for rack in rks:
                prev = latest_by_rack.get(rack)
                if prev is None or d > prev[0]:
                    latest_by_rack[rack] = (d, resolved)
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
        if _is_unknown_model(machine) or not predicate(rack, machine):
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
                          dl: dict, *,
                          low_model_names_by_day: dict[str, dict[str, str]] | None = None) -> dict | None:
    dt = date.fromisoformat(target)
    d_num = dt.day
    ev = norm_event_name(event_name)
    ev_upper = ev.upper()

    is_day5 = d_num in (5, 15, 25) or '進撃' in ev
    is_day23 = d_num == 23 or 'REEVOLUTION' in ev_upper
    is_seiretsu = '整列' in ev
    is_slosele = 'スロセレ' in ev
    is_yamato = any(k in ev for k in ('大和ノ神', '月読命', '天照大御神', '須佐之男命', '火乃迦具土', '建御雷'))
    is_replay = '超REPLAY' in ev_upper or 'REPLAY取材' in ev_upper
    is_tsukinuke = 'ツキヌケ' in ev
    is_shumatsu = '終末ヘノ挑戦' in ev
    is_comeback = 'COMEBACK' in ev_upper
    is_climax = 'CLIMAX' in ev_upper
    is_ultimate = 'アルティメットスロット' in ev or 'ULTIMATESLOT' in ev_upper
    is_zenkoku = '全国結集' in ev
    is_slopachi_girl = 'スロパチガール' in ev
    is_slopachi_raiten = not is_slopachi_girl and ('スロパチステーション' in ev or 'スロパチ来店' in ev)
    is_janjan = 'ジャンジャンドリドリ' in ev
    is_caution_center = 'THECENTERA' in ev_upper
    is_caution_code = 'CODENUMBER' in ev_upper
    is_caution_kiwami = ('極取材' in ev or '極調査' in ev or '極スロ' in ev
                         or ev.startswith('極') or ev.endswith('極'))

    floor = _reconstruct_pscube_floor(
        store_rows, low_racks_by_day, input_day, window_days=14,
        model_names_by_day=low_model_names_by_day,
    )
    if not floor:
        return None
    day_by_rack = {r['rack']: r for r in store_rows if r.get('day') == input_day and isinstance(r.get('rack'), int)}
    recent3_start = shift_day(input_day, -2)
    recent3_by_rack: dict[int, list[dict]] = defaultdict(list)
    for r in store_rows:
        d = r.get('day') or ''
        if recent3_start <= d <= input_day and isinstance(r.get('rack'), int):
            recent3_by_rack[r['rack']].append(r)

    by_machine: dict[str, list[int]] = defaultdict(list)
    for rk, m in floor.items():
        by_machine[m].append(rk)

    def _candidate_concentrated_groups(limit: int = 6) -> list[dict]:
        cand_by_m: dict[str, list[int]] = defaultdict(list)
        for rk, m in floor.items():
            if _is_unknown_model(m):
                continue
            if rk in dl['selected'] or rk in dl['learned'] or rk in dl['current']:
                cand_by_m[m].append(rk)
        out_groups: list[dict] = []
        for m, rks in sorted(cand_by_m.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            if len(rks) < 2:
                continue
            rks_s = sorted(rks)[:8]
            out_groups.append({
                'title': display_machine_name(m),
                'racks': rks_s,
                'machine': display_machine_name(m),
                'detail': f'日次候補 {len(rks)}台が集中',
                'tags': ['候補集中', f'{len(rks)}台'],
            })
        return out_groups[:limit]

    def _physical_triple_clusters(limit: int = 10) -> list[dict]:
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
            # 500G未満・数値なしの台は設置把握にのみ使い、架空の0Gや0枚は作らない（2026-12-13 点検④）。
            known_games = [
                int(day_by_rack[rk]['games']) for rk in rks
                if rk in day_by_rack and isinstance(day_by_rack[rk].get('games'), int)
                and not isinstance(day_by_rack[rk].get('games'), bool)
            ]
            avg_g = round(sum(known_games) / len(known_games)) if known_games else None
            nets = [record_net(day_by_rack[rk]) for rk in rks if rk in day_by_rack]
            known = [n for n in nets if n is not None]
            net_sum = sum(known) if known else None
            c_tags = ['機種跨ぎ' if cross else '機種内']
            if has_dl:
                c_tags.append(f'候補{any_cnt}/3台')
                if sel_cnt >= 2:
                    c_tags.append(f'採用{sel_cnt}台')
            elif avg_g is not None:
                c_tags.append(f'平均{avg_g:,}G')
            if len(unique_ms) == 1 and not _is_unknown_model(unique_ms[0]) and len(by_machine[unique_ms[0]]) == 3:
                c_tags.append('設置3台全台')
            m_label = ' ／ '.join(dict.fromkeys(_display_floor_machine(m) for m in unique_ms))
            if avg_g is None:
                games_text = '前日記録なし'
            elif len(known_games) < 3:
                games_text = f'前日平均 {avg_g:,}G（記録{len(known_games)}/3台）'
            else:
                games_text = f'前日平均 {avg_g:,}G'
            if has_dl:
                detail = f'日次候補 {any_cnt}/3台（採用{sel_cnt}・学習{l_cnt}・従来{c_cnt}）・{games_text}・合計 {_signed_medals(net_sum)}'
            else:
                detail = f'{games_text}・合計 {_signed_medals(net_sum)}'
            sort_key = (-any_cnt, -sel_cnt, -(l_cnt + c_cnt), 0 if not cross else 1, -(avg_g or 0), r1)
            clusters.append((sort_key, {
                'title': f'{r1}・{r2}・{r3}番（{m_label}）',
                'racks': rks,
                'machine': m_label,
                'detail': detail,
                'tags': c_tags[:3],
            }))
        clusters.sort(key=lambda x: x[0])
        return [g for _, g in clusters[:limit]]

    matched_machines = _extract_event_machine_matches(
        event_name, [m for m in floor.values() if not _is_unknown_model(m)],
    )

    tags: list[dict] = []
    sections: list[dict] = []

    if is_seiretsu:
        tags.append({'label': '整列ドリラー取材', 'tone': 'info'})
        # 1) 設置ちょうど3台機種の全一覧（前向き検証中 D4）
        three_groups: list[tuple[tuple, dict]] = []
        for m, rks in sorted(by_machine.items()):
            if _is_unknown_model(m) or len(rks) != 3:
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
                '_rule_id': 'ps:seiretsu_size3',
                '_event_keys': ['ev:seiretsu'],
                '_category': 'cat:size_3',
            })

        # 2) 物理3連番窓の候補密集クラスタ（ジャグ・ハナは機種内のみ、AT・A/BTは機種跨ぎ許可）
        clusters = _physical_triple_clusters(limit=10)
        if clusters:
            sections.append({
                'title': '3台並び候補（物理連番・候補密集）',
                'badge': '参考（探索）',
                'tone': 'info',
                'note': '4・9欠番をまたぐ物理3連番のうち候補が2〜3台密集する並び。ジャグラー・ハナハナは機種内完結のみ、AT・A/BTは機種跨ぎも含みます。',
                'collapsed': False,
                'metrics': [],
                'racks': [],
                'groups': clusters,
                '_rule_id': 'ps:seiretsu_cluster',
                '_event_keys': ['ev:seiretsu'],
                '_category': 'cat:triple_block',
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
            '_rule_id': 'ps:day5_normal',
            '_event_keys': ['cal:day5', 'ev:shingeki'],
            '_category': 'cat:normal',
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
            '_rule_id': 'ps:day23_normal',
            '_event_keys': ['cal:day23', 'ev:reevo'],
            '_category': 'cat:normal',
        })

    if is_slosele:
        tags.append({'label': 'スロセレ', 'tone': 'info'})
        sections.append({
            'title': 'スロセレ（全台系・3台並び塊の後ヅモ参考）',
            'badge': '前向き検証中',
            'tone': 'info',
            'note': '公開レポ確認10回すべて金曜開催で、当日17〜18時中間公開の3機種時間差開示型（全国実測447回は平均-74枚で全体甘めではない）。自前DB過去4回中2回で全台系＋有意な3台並び塊（10/9マイV 22/28、10/30ファンキー 8/8）。当日発表機種と塊への後ヅモ向きです。',
            'collapsed': False,
            'metrics': [],
            'racks': [],
            'groups': _candidate_concentrated_groups(limit=6),
            '_rule_id': 'ps:slosele_group',
            '_event_keys': ['ev:slosele'],
            '_category': 'cat:store_all',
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
            '_rule_id': 'ps:machine_match',
            '_event_keys': ['ev:machine_match'],
            '_category': 'cat:machine_match',
        })

    if is_yamato:
        tags.append({'label': '大和の神', 'tone': 'info'})
        sections.append({
            'title': '大和の神（DMM・公開レポ参考）',
            'badge': '公開レポ参考',
            'tone': 'info',
            'note': '公開レポ確認10回（10/26〜28の3日連続や2のつく日の月読命起用あり）。神名ごとに仕掛けの型が変わり、東北実測73回は平均-79枚・プラス率34.8%と全体甘めではないピックアップ集中型。機種名併記回は該当機種が第一候補です。',
            'collapsed': bool(matched_machines),
            'metrics': [],
            'racks': [],
            'groups': _candidate_concentrated_groups(limit=6),
            '_event_keys': ['ev:yamato'],
            '_category': 'cat:store_all',
        })

    if is_replay:
        tags.append({'label': '超RePlay取材', 'tone': 'info'})
        sections.append({
            'title': '超RePlay取材（DMM・公開レポ参考）',
            'badge': '公開レポ参考',
            'tone': 'info',
            'note': '公開レポ確認8回中7回が6のつく日（うち6回が26日）。スロット中心でスマスロ上位台とジャグラー定番が掲載されますが、自前DB長期では6のつく日のノーマル全体は差なし（31回・p=0.878）のため一部主力機種の参考止まりです。',
            'collapsed': True,
            'metrics': [],
            'racks': [],
            'groups': [],
            '_event_keys': ['ev:replay'],
            '_category': 'cat:store_all',
        })

    if is_tsukinuke:
        tags.append({'label': 'ツキヌケ取材', 'tone': 'info'})
        sections.append({
            'title': 'ツキヌケ取材（DMM・確認2回）',
            'badge': '公開レポ参考',
            'tone': 'info',
            'note': '公開レポ確認2回（7/22・11/1）。11/1はスマスロ北斗が全台プラス（6/6・1088番+11,887pt）、7/22はSBJ・マギレコ・カバネリが掲載。スマスロ主力の強い塊向けですが回数少なく再現性は要観察（機種名併記があれば優先）。',
            'collapsed': bool(matched_machines),
            'metrics': [],
            'racks': [],
            'groups': [],
            '_event_keys': ['ev:tsukinuke'],
            '_category': 'cat:at_other',
        })

    if is_shumatsu:
        tags.append({'label': '終末への挑戦（注意）', 'tone': 'caution'})
        sections.append({
            'title': '終末への挑戦（DMM・パチスロ混合）',
            'badge': '注意',
            'tone': 'caution',
            'note': '公開レポ確認6回すべて土日開催のパチ・スロ混合取材。L東京喰種・戦国乙女5・真打吉宗・SAO2等の掲載がある一方、パチンコ比重も高く、自前DB長期では土日のノーマル全体に差なし（87日・p=0.149）のため過度な期待は禁物です。',
            'collapsed': False,
            'metrics': [],
            'racks': [],
            'groups': [],
            '_event_keys': ['ev:shumatsu'],
            '_category': 'cat:store_all',
        })

    if is_comeback:
        tags.append({'label': 'COME BACK取材', 'tone': 'info'})
        sections.append({
            'title': 'COME BACK取材（DMM・過去1回のみ）',
            'badge': '公開レポ参考',
            'tone': 'info',
            'note': '公開レポ確認1回（11/6・パチスロ混合。スロはかぐや様・ゴジエヴァ2掲載）。まだ1回のみで再現未確認です。',
            'collapsed': True,
            'metrics': [],
            'racks': [],
            'groups': [],
            '_event_keys': ['ev:comeback'],
            '_category': 'cat:store_all',
        })

    if is_climax:
        tags.append({'label': 'CLIMAX', 'tone': 'info'})
        sections.append({
            'title': 'CLIMAX（DMM・過去1回のみ）',
            'badge': '公開レポ参考',
            'tone': 'info',
            'note': '公開レポ確認1回（6/30・パチスロ混合。スロはジャグラーガールズSS・カバネリ海門掲載）。まだ1回のみで再現未確認です。',
            'collapsed': True,
            'metrics': [],
            'racks': [],
            'groups': [],
            '_event_keys': ['ev:climax'],
            '_category': 'cat:store_all',
        })

    if is_ultimate:
        tags.append({'label': 'アルティメットスロット', 'tone': 'info'})
        sections.append({
            'title': 'アルティメットスロット（DMM・過去1回のみ）',
            'badge': '公開レポ参考',
            'tone': 'info',
            'note': '公開レポ確認1回（2/4・スロット専。モンキーV・L東京喰種掲載）。まだ1回のみで再現未確認です。',
            'collapsed': True,
            'metrics': [],
            'racks': [],
            'groups': [],
            '_event_keys': ['ev:ultimate'],
            '_category': 'cat:at_other',
        })

    if is_zenkoku:
        tags.append({'label': '全国結集取材', 'tone': 'info'})
        sections.append({
            'title': '全国結集取材（DMM・過去1回のみ）',
            'badge': '公開レポ参考',
            'tone': 'info',
            'note': '公開レポ確認1回（9/19。リコリコ+8,800枚・青ブタ+8,600枚・真打吉宗+7,900枚など機種単位で好調台複数）。まだ1回のみで再現未確認です。',
            'collapsed': True,
            'metrics': [],
            'racks': [],
            'groups': [],
            '_event_keys': ['ev:zenkoku'],
            '_category': 'cat:store_all',
        })

    if is_slopachi_girl:
        tags.append({'label': 'スロパチガール来店S', 'tone': 'info'})
        sections.append({
            'title': 'スロパチガール来店S（並び参考・公開レポ）',
            'badge': '公開レポ参考',
            'tone': 'info',
            'note': 'ホールナビ全国1,670件で平均+33枚・稼働+903G増。P-STATION詳細確認（11/14・並び85人・29台平均+1,728枚）では4〜5台並び×7箇所（AT/BT系は機種跨ぎ4箇所、マイジャグVIは機種内4台並び）。詳細確認1回のため再現は継続観察です。',
            'collapsed': False,
            'metrics': [],
            'racks': [],
            'groups': _physical_triple_clusters(limit=8),
            '_event_keys': ['ev:slopachi_girl'],
            '_category': 'cat:triple_block',
        })

    if is_slopachi_raiten:
        tags.append({'label': 'スロパチ来店取材', 'tone': 'info'})
        sections.append({
            'title': 'スロパチ来店取材（全台・高配分参考・公開レポ）',
            'badge': '公開レポ参考',
            'tone': 'info',
            'note': 'P-STATION詳細確認（11/27赤・並び416人・109台平均+1,292枚）では真打吉宗4/4・スマスロ北斗6/6・マイV 10/11など全台・高配分が複数。一方ゴージャグ3（2/31）など非対象は弱めのメリハリ。詳細確認1回のため再現は継続観察です。',
            'collapsed': False,
            'metrics': [],
            'racks': [],
            'groups': _candidate_concentrated_groups(limit=6),
            '_event_keys': ['ev:slopachi_raiten'],
            '_category': 'cat:store_all',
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
            '_event_keys': ['ev:janjan'],
            '_category': 'cat:store_all',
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
            '_event_keys': ['ev:centera'],
            '_category': 'cat:store_all',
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
            '_event_keys': ['ev:codenumber'],
            '_category': 'cat:store_all',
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
                           dl: dict, *, stage2=None, rule_recorder=None) -> dict | None:
    ev = norm_event_name(event_name)
    is_variety = 'バラエティ' in ev
    is_four = '4台構成' in ev
    is_half = '半列' in ev
    is_osusume = '4大オススメ' in ev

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
        w_daily = stage2.get_weight('nagamachiminami', 'nm:var_daily', as_of_day=target) if stage2 else 1.0
        w_500_unlucky = stage2.get_weight('nagamachiminami', 'nm:var_500_unlucky', as_of_day=target) if stage2 else 1.0
        w_500_rb = stage2.get_weight('nagamachiminami', 'nm:var_500_rb', as_of_day=target) if stage2 else 1.0
        w_at_unexp = stage2.get_weight('nagamachiminami', 'nm:var_at_unexploded', as_of_day=target) if stage2 else 1.0
        sub_racks: dict[str, list[int]] = {
            'nm:var_daily': [],
            'nm:var_500_unlucky': [],
            'nm:var_500_rb': [],
            'nm:var_at_unexploded': [],
        }
        var_base_racks: list[int] = []

        picks: list[tuple[tuple, dict]] = []
        traps: list[tuple[tuple, dict]] = []
        for r in day_rows:
            mid = machine_identity(r.get('machine'))
            if mid not in variety_set:
                continue
            rk = int(r.get('rack') or 0)
            if rk > 0:
                var_base_racks.append(rk)
            blk = _nagamachi_block(rk)
            g = int(r.get('games') or 0)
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

            score = 0.0
            reasons: list[str] = []
            if in_l and in_c:
                score += 4.0 * w_daily
                reasons.append('学習&従来W')
                if rk > 0:
                    sub_racks['nm:var_daily'].append(rk)
            elif in_sel:
                score += 3.0 * w_daily
                reasons.append('日次採用')
                if rk > 0:
                    sub_racks['nm:var_daily'].append(rk)
            elif in_l or in_c:
                score += 2.0 * w_daily
                reasons.append('日次候補')
                if rk > 0:
                    sub_racks['nm:var_daily'].append(rk)

            if is_500:
                if g >= 3000 and net is not None and net < 0:
                    score += 3.0 * w_500_unlucky
                    reasons.append('高稼働不発')
                    if rk > 0:
                        sub_racks['nm:var_500_unlucky'].append(rk)
                elif g >= 2000 and rb > 0 and (g / rb) <= 300:
                    score += 2.0 * w_500_rb
                    reasons.append(f'RB 1/{round(g / rb)}')
                    if rk > 0:
                        sub_racks['nm:var_500_rb'].append(rk)
            elif is_at_island:
                if not has_over3k and not is_week_good:
                    if net is not None and net >= 1000:
                        score += 3.0 * w_at_unexp
                        reasons.append('週未爆発×好挙動')
                        if rk > 0:
                            sub_racks['nm:var_at_unexploded'].append(rk)
                    elif in_sel or in_l or in_c:
                        score += 1.0 * w_at_unexp
                        reasons.append('週未爆発')
                        if rk > 0:
                            sub_racks['nm:var_at_unexploded'].append(rk)
                elif has_over3k:
                    score -= 1.0
                if is_week_good:
                    score -= 1.0

            if score < 2.0 - 1e-9:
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
            picks.append(((-round(score, 6), 0 if in_sel else 1, -g, rk), {
                'rack': rk,
                'machine': display_machine_name(mid),
                'detail': f'{_rack_summary_detail(r)}・{wk_note}',
                'tags': r_tags,
            }))

        if rule_recorder and var_base_racks:
            for sub_id, rks in sub_racks.items():
                if rks:
                    rule_recorder(target, 'nagamachiminami', sub_id, 'ev:variety', rks, var_base_racks)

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
                '_rule_id': 'nm:variety_pick',
                '_event_keys': ['ev:variety'],
                '_category': 'cat:variety',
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
            '_rule_id': 'nm:four_racks',
            '_event_keys': ['ev:four_racks'],
            '_category': 'cat:size_4',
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
            '_rule_id': 'nm:half_row',
            '_event_keys': ['ev:half_row'],
            '_category': 'cat:size_7_8',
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
                '_rule_id': 'nm:machine_match',
                '_event_keys': ['ev:machine_match'],
                '_category': 'cat:machine_match',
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
                '_event_keys': ['ev:osusume'],
                '_category': 'cat:store_all',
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
    is_hana_day = d_num == 30 or '華ノ日' in ev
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
            '_rule_id': 'sw:hana_day30',
            '_event_keys': ['cal:day30', 'ev:hananohi'],
            '_category': 'cat:hanahana',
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
            '_event_keys': ['cal:day30', 'ev:hananohi'],
            '_category': 'cat:juggler',
        })

    if is_day5 or is_zorome:
        labels = []
        notes = []
        ev_ks = []
        if is_day5:
            tags.append({'label': '5のつく日（前向き検証中）', 'tone': 'strong'})
            labels.append('5のつく日')
            notes.append('5のつく日（42回）はジャグラー40.3% vs 37.0%（+3.3pt・p=0.0034・合算p=0.0002）。ハナハナは合算やや低め（p=0.020）。')
            ev_ks.append('cal:day5')
        if is_zorome:
            tags.append({'label': 'ゾロ目の日（前向き検証中）', 'tone': 'strong'})
            labels.append('ゾロ目の日')
            notes.append('ゾロ目の日（40回）はジャグラー40.2% vs 37.0%（+3.2pt・p=0.0034・合算p=0.007）。')
            ev_ks.append('cal:zorome')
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
            '_rule_id': 'sw:juggler_day5_zoro',
            '_event_keys': ev_ks,
            '_category': 'cat:juggler',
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
            '_event_keys': ['cal:weekend'],
            '_category': 'cat:hanahana',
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
            '_rule_id': 'sw:machine_match',
            '_event_keys': ['ev:machine_match'],
            '_category': 'cat:machine_match',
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


def _pick_category_racks(store: str, day_rows: list[dict], category: str, dl: dict,
                         *, limit: int = 8) -> list[dict]:
    """未知取材の学習検出カテゴリに合致する注目台を抽出する（全角機種名保証）。"""
    if category == 'cat:triple_block':
        return []
    counts_by_m: dict[str, int] = defaultdict(int)
    for r in day_rows:
        m = machine_identity(r.get('machine'))
        if m:
            counts_by_m[m] += 1
    variety_set = {machine_identity(m) for m in core.variety_machines(day_rows)} if store != PSTATION_STORE else set()
    has_dl = bool(dl['selected'] or dl['learned'] or dl['current'])
    out: list[tuple[tuple, dict]] = []
    for r in day_rows:
        rk = r.get('rack')
        if not isinstance(rk, int) or isinstance(rk, bool) or rk <= 0:
            continue
        m = machine_identity(r.get('machine'))
        if not m:
            continue
        mc = counts_by_m.get(m, 0)
        ok = (
            category == 'cat:store_all'
            or (category == 'cat:juggler' and is_juggler(m))
            or (category == 'cat:hanahana' and is_hanahana(m))
            or (category == 'cat:normal' and is_normal_machine(m))
            or (category == 'cat:at_other' and not is_normal_machine(m))
            or (category == 'cat:size_3' and mc == 3)
            or (category == 'cat:size_4' and mc == 4)
            or (category == 'cat:size_7_8' and mc in (7, 8))
            or (category == 'cat:variety' and m in variety_set)
            or (category == 'cat:gogo3' and is_gogo3(m))
            or (category == 'cat:tail23_juggler' and rk % 100 == 23 and is_juggler(m))
            or (category == 'cat:block_500' and m in variety_set and 500 <= rk <= 599)
            or (category == 'cat:block_629' and m in variety_set and 629 <= rk <= 660)
            or (category == 'cat:block_677' and m in variety_set and 677 <= rk <= 696)
        )
        if not ok:
            continue
        in_sel = rk in dl['selected']
        in_l = rk in dl['learned']
        in_c = rk in dl['current']
        if has_dl and not (in_sel or in_l or in_c):
            continue
        g = int(r.get('games') or 0)
        if not has_dl and g < 1500:
            continue
        tags = ['学習検出', *_candidate_tags(rk, dl)][:3]
        out.append(((0 if in_sel else 1, 0 if (in_l and in_c) else 1, -g, rk), {
            'rack': rk,
            'machine': display_machine_name(m),
            'detail': _rack_summary_detail(r),
            'tags': tags,
        }))
    out.sort(key=lambda x: x[0])
    return [x[1] for x in out[:limit]]


def _apply_learning_to_entry(entry: dict | None, *, store: str, target: str, input_day: str,
                             event_obj: dict | None, ev_name: str, st_rows: list[dict],
                             dl: dict, learning, rule_recorder=None) -> dict | None:
    """段階1・2・3の学習結果を店舗別候補エントリへ非破壊で統合する。"""
    if learning is None:
        return entry

    day_rows = [r for r in st_rows if r.get('day') == input_day and not _implausible(r)]
    base_racks = sorted({
        int(r['rack']) for r in day_rows
        if isinstance(r.get('rack'), int) and not isinstance(r.get('rack'), bool) and r['rack'] > 0
    })
    all_machines = sorted({machine_identity(r.get('machine')) for r in day_rows if r.get('machine')})
    prior_entry = event_learning.entered_before_day(event_obj, target)
    matched_machines = _extract_event_machine_matches(ev_name, all_machines)
    # 画面への案内表示は当日入力も含めて参照する。段階2の学習用記録は前日入力済みと暦ベースだけに絞る（2026-12-13 点検③）。
    all_ev_keys = event_learning.extract_event_keys(
        store, target, event_obj, require_prior_entry=False, matched_machines=matched_machines,
    )
    learnable_ev_keys = event_learning.extract_event_keys(
        store, target, event_obj, require_prior_entry=True,
        matched_machines=matched_machines if prior_entry else (),
    )
    learnable_ev_key_set = set(learnable_ev_keys)

    stage1 = learning.stage1
    stage2 = learning.stage2

    # --- 既存セクションへ段階1・段階2を適用 ---
    if entry is not None:
        sections = entry.get('sections') or []
        for sec in sections:
            ev_keys = sec.get('_event_keys') or []
            cat = sec.get('_category')
            if ev_keys and cat and stage1 is not None:
                stat = stage1.lookup(store, ev_keys, cat, as_of_day=target)
                s1_note = stage1.format_note(stat)
                if s1_note:
                    sec['note'] = f'{sec.get("note", "")} {s1_note}'.strip()
                if stat and stat.get('verdict') == 'weak' and sec.get('tone') != 'caution':
                    sec['badge'] = '最近弱め（学習）'
                    sec['tone'] = 'caution'

            rule_id = sec.get('_rule_id')
            if rule_id:
                sec_racks = [
                    int(item['rack']) for item in (sec.get('racks') or ())
                    if isinstance(item, dict) and isinstance(item.get('rack'), int)
                ]
                for g in (sec.get('groups') or ()):
                    if isinstance(g, dict):
                        sec_racks.extend(
                            int(rk) for rk in (g.get('racks') or ())
                            if isinstance(rk, int) and not isinstance(rk, bool)
                        )
                if rule_recorder and sec_racks and base_racks:
                    eligible_keys = (
                        [k for k in ev_keys if k in learnable_ev_key_set]
                        if ev_keys else learnable_ev_keys
                    )
                    if eligible_keys:
                        rule_recorder(target, store, rule_id, eligible_keys[0], sec_racks, base_racks)
                if stage2 is not None:
                    s2_note = stage2.format_note(store, rule_id, as_of_day=target)
                    if s2_note:
                        sec['note'] = f'{sec.get("note", "")} {s2_note}'.strip()

        # 段階2：折りたたみでない主要候補セクション間のみルール重み降順（安定ソート）
        if stage2 is not None and len(sections) >= 2:
            reorder_idxs = [
                idx for idx, sec in enumerate(sections)
                if not sec.get('collapsed') and sec.get('tone') != 'caution'
                and sec.get('_rule_id') and (sec.get('racks') or sec.get('groups'))
            ]
            if len(reorder_idxs) >= 2:
                reordered = sorted(
                    [(idx, sections[idx]) for idx in reorder_idxs],
                    key=lambda pair: (
                        -stage2.get_weight(store, pair[1]['_rule_id'], as_of_day=target),
                        pair[0],
                    ),
                )
                for dst_idx, (_, sec) in zip(reorder_idxs, reordered):
                    sections[dst_idx] = sec

    # --- 段階1：手書きルールに無い新規取材名（ev_raw:*）の自動発見 ---
    if stage1 is not None and ev_name:
        discoveries = stage1.discover_unknown_events(store, all_ev_keys, as_of_day=target)[:2]
        if discoveries:
            if entry is None:
                entry = {
                    'store': store,
                    'event_name': ev_name,
                    'tags': [],
                    'sections': [],
                    'caveat': CAVEAT,
                }
            ev_disp = display_machine_name(ev_name)
            first_strong = any(d['verdict'] == 'strong' for d in discoveries)
            tag_label = f'学習検出：{ev_disp[:14]}' if first_strong else f'学習注意：{ev_disp[:14]}'
            if not any(t.get('label') == tag_label for t in entry['tags']):
                entry['tags'].append({'label': tag_label, 'tone': 'strong' if first_strong else 'caution'})
            for disc in discoveries:
                cat = disc['category']
                cat_label = event_learning.CATEGORY_LABELS.get(cat, cat)
                s1_note = stage1.format_note(disc)
                if disc['verdict'] == 'strong':
                    auto_racks = _pick_category_racks(store, day_rows, cat, dl, limit=8)
                    if rule_recorder and auto_racks and base_racks and disc['event_key'] in learnable_ev_key_set:
                        auto_rule_id = f'auto:{disc["event_key"]}:{cat}'
                        rule_recorder(target, store, auto_rule_id, disc['event_key'],
                                      [r['rack'] for r in auto_racks], base_racks)
                    entry['sections'].append({
                        'title': f'学習検出：{cat_label}（{ev_disp[:20]}）',
                        'badge': '学習検出',
                        'tone': 'strong',
                        'note': f'過去の開催実績（前日入力分・8日成熟済み）から自動検出された傾向です。 {s1_note}'.strip(),
                        'collapsed': False,
                        'metrics': [],
                        'racks': auto_racks,
                        'groups': [],
                    })
                else:
                    entry['sections'].append({
                        'title': f'学習注意：{cat_label}（{ev_disp[:20]}）',
                        'badge': '学習注意',
                        'tone': 'caution',
                        'note': f'過去の開催実績（前日入力分・8日成熟済み）では弱めの傾向が検出されています。 {s1_note}'.strip(),
                        'collapsed': False,
                        'metrics': [],
                        'racks': [],
                        'groups': [],
                    })

    # --- 段階3：イベント文脈入り条件付きランキングモデル（参考・折りたたみ表示） ---
    s3 = (learning.stage3_by_store_target or {}).get((store, target))
    if (s3 and s3.get('ready') and s3.get('event_racks')
            and event_learning.is_strong_event_day(store, all_ev_keys)):
        if entry is None:
            entry = {
                'store': store,
                'event_name': ev_name,
                'tags': [{'label': 'イベント学習（参考）', 'tone': 'info'}],
                'sections': [],
                'caveat': CAVEAT,
            }
        s3_racks: list[dict] = []
        for item in s3['event_racks'][:8]:
            rk = int(item['rack'])
            lift = float(item.get('lift_vs_base') or 0.0)
            row_detail = _rack_summary_detail(item.get('row'))
            tags_r = ['イベント学習', *_candidate_tags(rk, dl)][:3]
            s3_racks.append({
                'rack': rk,
                'machine': display_machine_name(item.get('machine')),
                'detail': f'{row_detail}・学習差 {lift:+.2f}',
                'tags': tags_r,
            })
        if s3_racks:
            entry['sections'].append({
                'title': f'イベント学習モデル注目台（参考・検証中・{len(s3_racks)}台）',
                'badge': 'イベント学習',
                'tone': 'info',
                'note': (
                    f'18次元（基本11＋イベント文脈7）の独立オンライン学習モデル'
                    f'（成熟{s3["trained_days"]}日・うちイベント日{s3["trained_event_days"]}日）による参考ランキングです。'
                    '既存の翌日候補や日次学習とは別系統で並列検証中です。'
                ),
                'collapsed': True,
                'metrics': [],
                'racks': s3_racks,
                'groups': [],
            })

    return entry


def build_document(source: dict, *, now: datetime | None = None,
                   target_days: list[str] | None = None,
                   learning=None, rule_recorder=None) -> dict:
    """読み込み済みデータから event-candidates.json の文書全体を組み立てる。"""
    stamp = jst_now(lambda: now) if now is not None else jst_now()
    rows = source.get('rows') or []
    events = source.get('events') or {}
    history_weeks = source.get('history_weeks') or {}
    low_racks_by_day = source.get('low_racks_by_day') or {}
    low_model_names_by_day = source.get('low_model_names_by_day') or {}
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
        # 過去の対象日は出さない（2026-12-05 レビュー⑨）。後から作り直した候補は、その日に見ていた候補と
        # 違うことがあり、振り返りの履歴にも「当時の候補」として残ってしまうため。
        primary = prediction_target_day(stamp)
        ordered_targets = [shift_day(primary, 1), primary]
    else:
        ordered_targets = sorted(set(target_days), reverse=True)[:MAX_OUTPUT_DAYS]

    stage2 = learning.stage2 if learning is not None else None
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
                st_low_names = {d: v for d, v in low_model_names_by_day.items() if d <= input_day}
                entry = _build_pstation_entry(
                    target, input_day, ev_name, st_rows, st_low, dl,
                    low_model_names_by_day=st_low_names,
                )
            elif st == 'nagamachiminami':
                # 長町南バラエティ構成要素（nm:var_*）はイベント名根拠のため、前日入力済みのみ段階2へ記録する。
                nm_recorder = rule_recorder if event_learning.entered_before_day(ev_obj, target) else None
                entry = _build_nagamachi_entry(
                    target, input_day, ev_name, st_rows,
                    history_weeks.get('nagamachiminami', []), dl,
                    stage2=stage2, rule_recorder=nm_recorder,
                )
            else:
                entry = _build_saiwai_entry(target, input_day, ev_name, st_rows, dl)

            entry = _apply_learning_to_entry(
                entry, store=st, target=target, input_day=input_day,
                event_obj=ev_obj, ev_name=ev_name, st_rows=st_rows,
                dl=dl, learning=learning, rule_recorder=rule_recorder,
            )

            if entry is not None:
                entry['input_day'] = input_day
                entry['generated_at'] = iso_stamp
                _label_input_day(entry, target, input_day)
                store_entries.append(entry)
                used_inputs.append(input_day)
        if store_entries:
            out_days.append({
                'target': target,
                'input_day': max(used_inputs),
                'generated_at': iso_stamp,
                'stores': store_entries,
            })

    return conform_document({
        'format': FORMAT,
        'version': VERSION,
        'updated_at': iso_stamp,
        'days': out_days,
    })


def _short_day(day: str) -> str:
    return f'{int(day[5:7])}/{int(day[8:10])}'


def _label_input_day(entry: dict, target: str, input_day: str) -> None:
    """台・並びの説明の「前日」を、入力日が対象日の前日でないときは日付に書き換える（2026-12-05 レビュー④）。

    例：対象日12/5の候補を12/3までのデータで作ったとき「前日 4,000G」と出ると、12/4のデータに見える。
    節の題・説明（規則の言い回しとしての「前日」）は変えない。
    """
    if shift_day(target, -1) == input_day:
        return
    label = _short_day(input_day)
    for sec in entry.get('sections') or ():
        for item in [*(sec.get('racks') or ()), *(sec.get('groups') or ())]:
            if isinstance(item.get('detail'), str):
                item['detail'] = item['detail'].replace('前日', label)


# Googleスクリプトの公開用の射影（database_android/tool/event_candidates_projection.js）と同じ上限。
# 射影は1項目でも外れると全体を拒否するので、書き出す前にこちらで外れた台・グループだけを落とし、
# 長すぎる文字は切る（2026-12-05 レビュー⑤）。上限を変えるときは両方を同時に変える。
_PROJ_STORES = frozenset(STORES)
_PROJ_TONES = frozenset(('strong', 'info', 'caution'))
_PROJ_METRIC_TONES = frozenset(('plus', 'minus', 'neutral'))
_CONTROL_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')


def _fit(value, limit: int) -> str:
    text = _CONTROL_RE.sub('', value if isinstance(value, str) else ('' if value is None else str(value)))
    return text if len(text) <= limit else text[:limit - 1] + '…'


def _valid_rack(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 99999


def _fit_tags(tags, count: int, limit: int) -> list[str]:
    return [_fit(t, limit) for t in (tags if isinstance(tags, list) else [])[:count]]


def conform_document(doc: dict) -> dict:
    """公開用の射影が受け付ける形にそろえる（外れた台・グループは落とし、数と長さは上限で切る）。"""
    days = []
    for d in (doc.get('days') or [])[:14]:
        stores = []
        for s in (d.get('stores') or [])[:5]:
            if s.get('store') not in _PROJ_STORES:
                continue
            tags = [{'label': _fit(t.get('label'), 80), 'tone': t.get('tone')}
                    for t in (s.get('tags') or []) if isinstance(t, dict) and t.get('tone') in _PROJ_TONES][:8]
            sections = []
            for sec in (s.get('sections') or []):
                if not isinstance(sec, dict) or sec.get('tone') not in _PROJ_TONES:
                    continue
                metrics = [{'label': _fit(m.get('label'), 80), 'value': _fit(m.get('value'), 120),
                            'tone': m.get('tone') if m.get('tone') in _PROJ_METRIC_TONES else 'neutral'}
                           for m in (sec.get('metrics') or []) if isinstance(m, dict)][:8]
                racks = [{'rack': r['rack'], 'machine': _fit(r.get('machine'), 160),
                          'detail': _fit(r.get('detail'), 240), 'tags': _fit_tags(r.get('tags'), 5, 40)}
                         for r in (sec.get('racks') or []) if isinstance(r, dict) and _valid_rack(r.get('rack'))][:24]
                groups = []
                for g in (sec.get('groups') or []):
                    if not isinstance(g, dict):
                        continue
                    rks = [rk for rk in (g.get('racks') or []) if _valid_rack(rk)][:20]
                    if not rks:
                        continue
                    groups.append({'title': _fit(g.get('title'), 200), 'racks': rks,
                                   'machine': _fit(g.get('machine'), 160), 'detail': _fit(g.get('detail'), 240),
                                   'tags': _fit_tags(g.get('tags'), 5, 40)})
                sections.append({'title': _fit(sec.get('title'), 200), 'badge': _fit(sec.get('badge'), 40),
                                 'tone': sec['tone'], 'note': _fit(sec.get('note'), 600),
                                 'collapsed': bool(sec.get('collapsed')), 'metrics': metrics,
                                 'racks': racks, 'groups': groups[:16]})
                if len(sections) >= 12:
                    break
            if not sections:
                continue
            item = {'store': s['store'], 'event_name': _fit(s.get('event_name'), 200), 'tags': tags,
                    'sections': sections, 'caveat': _fit(s.get('caveat'), 400)}
            if isinstance(s.get('input_day'), str) and _ISO_DAY_RE.match(s['input_day']):
                item['input_day'] = s['input_day']
            if isinstance(s.get('generated_at'), str) and _parse_iso_time(s['generated_at']) is not None:
                item['generated_at'] = s['generated_at']
            stores.append(item)
        if stores:
            days.append({'target': d['target'], 'input_day': d['input_day'],
                         'generated_at': d['generated_at'], 'stores': stores})
    return {'format': doc.get('format'), 'version': doc.get('version'),
            'updated_at': doc.get('updated_at'), 'days': days}


def _content_hash(store_entry: dict) -> str:
    """店1つ分の候補の中身（入力日・時刻を除く）のハッシュ。旧履歴の _history_key と同じ基準にそろえる。"""
    body = {k: v for k, v in store_entry.items() if k not in ('input_day', 'generated_at')}
    return hashlib.sha256(_encoded(body).encode('utf-8')).hexdigest()[:16]


def _history_key(rec: dict) -> tuple[str, str, str, str, str]:
    content = rec.get('content_hash')
    if not content:
        body = {k: v for k, v in rec.items() if k not in ('target', 'input_day', 'generated_at', 'content_hash')}
        content = _content_hash(body)
    return (str(rec.get('target', '')), str(rec.get('store', '')), str(rec.get('input_day', '')),
            str(rec.get('event_name', '')), str(content))


def _append_history(data_dir: Path, doc: dict) -> int:
    """ローカル振り返り用に、中身の違う版をすべて追記する（同じ中身は1回だけ）。

    2026-12-05 レビュー②：以前は (対象日・店・入力日・イベント名) が同じなら後の版を捨てたため、取り込み途中の
    データで作った版が残り、取り込み後の正しい版が記録されなかった。中身のハッシュを鍵に足し、両方を残す。
    同じ鍵の中で最後の行（generated_at の新しい方）が、その時点で最後に表示した候補。
    """
    hist_dir = Path(data_dir) / HISTORY_DIR
    hist_path = hist_dir / HISTORY_FILE
    seen: set[tuple[str, str, str, str, str]] = set()
    last_by_slot: dict[tuple[str, str], tuple[str, str, str, str, str]] = {}
    if hist_path.is_file():
        try:
            for line in hist_path.read_text(encoding='utf-8').splitlines():
                if not line.strip():
                    continue
                key = _history_key(json.loads(line))
                seen.add(key)
                last_by_slot[(key[0], key[1])] = key
        except (OSError, ValueError):
            pass
    added = 0
    lines: list[str] = []
    for day in doc.get('days') or ():
        target = day.get('target', '')
        day_input = day.get('input_day', '')
        day_gen = day.get('generated_at', '')
        for st in day.get('stores') or ():
            input_day = st.get('input_day') or day_input
            gen_at = st.get('generated_at') or day_gen
            content = _content_hash(st)
            key = (target, st.get('store', ''), input_day, st.get('event_name', ''), content)
            # 同じ中身でも、間に別の版をはさんで元に戻ったときは、最後に表示した版が分かるよう記録し直す。
            if key in seen and last_by_slot.get((target, key[1])) == key:
                continue
            seen.add(key)
            last_by_slot[(target, key[1])] = key
            lines.append(json.dumps({
                **st,
                'target': target,
                'input_day': input_day,
                'generated_at': gen_at,
                'content_hash': content,
            }, ensure_ascii=False, separators=(',', ':')) + '\n')
            added += 1
    if lines:
        hist_dir.mkdir(parents=True, exist_ok=True)
        with open(hist_path, 'a', encoding='utf-8') as f:
            f.writelines(lines)
    return added


def _encoded(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, separators=(',', ':'))


# 書き出しは1本ずつ（2026-12-05 レビュー⑥）。手動の共有更新と日次学習のあとの書き出しが重なると、
# 先に始めた古い計算が後から上書きし、履歴にも同じ行が2回入ることがあった。
_RUN_LOCK = threading.Lock()
# 別のプロセス（PCアプリと run_event_learning.cmd）どうしも1本ずつにする鍵（2026-12-05）。_RUN_LOCK は
# 同じプロセスの中しか止めないため、PCアプリの書き出し中にバッチを押すと、state.sqlite3・候補ファイルへ同時に書けた。
RUN_LOCK_NAME = 'event-candidates.lock'
RUN_WAIT_SECONDS = 600
# 取り込み窓の原本の名前（app.open_sources・日次学習の skip_sources）と、その原本の店。
SOURCE_STORES = {
    'meruhen': ('nagamachiminami', 'saiwaichou'),
    'pscube': (PSTATION_STORE,),
}
SOURCE_LABELS = {'meruhen': 'メルヘン（長町南・幸町）', 'pscube': 'P-STATION'}
SYNC_PENDING_FILE = 'sync-pending'
FINGERPRINT_FILE = 'last-written.json'


def _read_local(data_dir: Path) -> dict | None:
    try:
        raw = json.loads((data_dir / FILE_NAME).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) and raw.get('format') == FORMAT else None


def _keep_previous(doc: dict, previous: dict | None, stores: set[str], targets: list[str]) -> dict:
    """取り込み中の店は計算し直さず、前回書き出した候補をそのまま残す（2026-12-05 レビュー①）。

    例：P-STATION の取り込みが終わって日次学習が動いたとき、メルヘンの一括取り込みがまだ途中だと、
    途中までの日を入力日にして「設置8台を4台」と数えた候補を出していた。
    """
    if not stores:
        return doc
    days = {d['target']: d for d in doc['days']}
    kept: dict[str, list[tuple[dict, str, str]]] = defaultdict(list)
    for d in (previous or {}).get('days') or ():
        if not isinstance(d, dict) or not isinstance(d.get('stores'), list):
            continue
        for s in d['stores']:
            if isinstance(s, dict) and s.get('store') in stores:
                kept[d.get('target')].append((s, d.get('input_day', ''), d.get('generated_at', '')))
    out = []
    for target in sorted(set(targets), reverse=True):
        base = days.get(target)
        fresh = [s for s in (base or {}).get('stores', []) if s.get('store') not in stores]
        old = kept.get(target, [])
        if not fresh and not old:
            continue
        old_entries = []
        for s, d_in, d_gen in old:
            s_in = s.get('input_day') or d_in
            s_gen = s.get('generated_at') or d_gen or doc['updated_at']
            item = dict(s)
            if isinstance(s_in, str) and _ISO_DAY_RE.match(s_in):
                item['input_day'] = s_in
            if isinstance(s_gen, str) and _parse_iso_time(s_gen) is not None:
                item['generated_at'] = s_gen
            old_entries.append((item, s_in, s_gen))
        inputs = [s.get('input_day') or (base or {}).get('input_day', '') for s in fresh]
        inputs += [x[1] for x in old_entries if x[1]]
        inputs = [x for x in inputs if x]
        out.append({
            'target': target,
            'input_day': max(inputs) if inputs else (base or {}).get('input_day', ''),
            'generated_at': (base or {}).get('generated_at') or (old_entries[0][2] if old_entries else doc['updated_at']),
            'stores': sorted(fresh + [x[0] for x in old_entries], key=lambda s: STORES.index(s['store'])),
        })
    return {**doc, 'days': out}


def _fingerprint(doc: dict, events: dict, targets) -> str:
    """時刻を除いた中身と、出力の対象日のイベント名の組。同じなら書き直さない（2026-12-05 レビュー⑧）。"""
    targets = set(targets) | {d["target"] for d in doc["days"]}
    body = {
        'days': [
            {
                **{k: v for k, v in d.items() if k not in ('generated_at', 'stores')},
                'stores': [{k: v for k, v in s.items() if k != 'generated_at'} for s in d.get('stores') or ()],
            }
            for d in doc['days']
        ],
        'events': sorted([st, day, str(e.get('name') or '')] for (st, day), e in events.items() if day in targets),
    }
    return hashlib.sha256(_encoded(body).encode('utf-8')).hexdigest()


def _mark_sync_pending(data_dir: Path, pending: bool) -> None:
    path = data_dir / HISTORY_DIR / SYNC_PENDING_FILE
    try:
        if pending:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(datetime.now(JST).isoformat(timespec='seconds'), encoding='utf-8')
        else:
            path.unlink(missing_ok=True)
    except OSError:
        pass


def needs_sync(data_dir: str | Path) -> bool:
    """同期フォルダへの書き出しに失敗したままか（2026-12-05 レビュー⑦。日次学習の同期とは別に覚える）。"""
    return (Path(data_dir) / HISTORY_DIR / SYNC_PENDING_FILE).is_file()


def run(data_dir: str | Path, *, sync: bool = True, clock=None, target_days: list[str] | None = None,
        skip_sources=(), include_archive: bool | None = None, on_wait=None) -> dict:
    """原本から event-candidates.json を生成し、ローカルと同期フォルダへ書き出す。

    skip_sources：取り込み中の原本（'meruhen'・'pscube'）。その店は計算し直さず前回の候補を残す。
    include_archive：既定 None は本番 data フォルダ時のみアナスロ長期分析JSONを読み取り専用で補完する。
    on_wait：別のプロセスの書き出しを待ち始めたときに1回だけ呼ぶ（手で動かすときの表示用）。
    """
    with _RUN_LOCK, _process_turn(Path(data_dir), on_wait):
        return _run_locked(Path(data_dir), sync=sync, clock=clock, target_days=target_days,
                           skip_sources=skip_sources, include_archive=include_archive)


def _process_turn(data_dir: Path, on_wait=None):
    """別のプロセスの書き出しが終わるまで待つ。待ちきれなければ TimeoutError（呼び出し側が errors.log に残す）。"""
    return process_lock.held(
        data_dir / RUN_LOCK_NAME, RUN_WAIT_SECONDS, on_wait=on_wait,
        message='別のイベント別候補の書き出しが終わらないため、順番を待ちきれませんでした。前回の候補を残します。')


def _run_locked(data_dir: Path, *, sync, clock, target_days, skip_sources,
                include_archive: bool | None = None) -> dict:
    now = jst_now(clock)
    folder = core.resolve_sync_dir(data_dir) if sync else None
    sync_path = Path(folder) if folder and Path(folder).is_dir() else None
    primary = prediction_target_day(now)
    targets = list(target_days) if target_days else [shift_day(primary, 1), primary]
    first_day = shift_day(primary, -LOOKBACK_DAYS)
    source = load_source_data(data_dir, sync_dir=sync_path, first_day=first_day)
    skipped = {st for src in (skip_sources or ()) for st in SOURCE_STORES.get(src, ())}
    active_stores = tuple(st for st in STORES if st not in skipped)
    use_archive = (
        (data_dir.resolve() == (Path(__file__).resolve().parent / 'data'))
        if include_archive is None else bool(include_archive)
    )

    learning_ctx = None
    learning_store = None
    now_iso = now.isoformat(timespec='seconds')
    if active_stores:
        try:
            learning_ctx, learning_store = event_learning.update_and_prepare(
                data_dir,
                source.get('events') or {},
                targets,
                max(targets),
                now_iso,
                active_stores=active_stores,
                include_archive=use_archive,
            )
        except Exception:  # noqa: BLE001 - 学習更新に失敗しても既存の候補書き出しは止めない
            learning_ctx = None
            learning_store = None

    def _record_rule(target_d: str, store_name: str, rule_id: str, event_key: str,
                     racks: list[int], base_racks: list[int]) -> None:
        if learning_store is None or store_name in skipped:
            return
        try:
            learning_store.save_rule_prediction(target_d, store_name, rule_id, event_key, racks, base_racks, now_iso)
        except Exception:  # noqa: BLE001 - 記録失敗で候補生成を止めない
            pass

    try:
        doc = build_document(
            source,
            now=now,
            target_days=target_days,
            learning=learning_ctx,
            rule_recorder=_record_rule if learning_store is not None else None,
        )
    finally:
        if learning_store is not None:
            learning_store.close()

    previous = _read_local(data_dir)
    doc = _keep_previous(doc, previous, skipped, targets)
    fingerprint = _fingerprint(doc, source.get("events") or {}, targets)
    fp_path = data_dir / HISTORY_DIR / FINGERPRINT_FILE
    try:
        unchanged = (previous is not None
                     and json.loads(fp_path.read_text(encoding='utf-8')).get('fingerprint') == fingerprint)
    except (OSError, ValueError, AttributeError):
        unchanged = False
    if unchanged:
        # 中身もイベント名も前回と同じなら、時刻だけ違う同じ内容でDriveを書き換えない。
        doc = previous
    else:
        with atomic_writer(data_dir / FILE_NAME) as f:
            f.write(_encoded(doc))
        try:
            fp_path.parent.mkdir(parents=True, exist_ok=True)
            fp_path.write_text(json.dumps({'fingerprint': fingerprint}), encoding='utf-8')
        except OSError:
            pass
    synced = False
    # 同期フォルダを設定してあるのに見つからない（ドライブの切断中など）ときも、失敗として覚える。
    if sync and (folder or _sync_configured(data_dir)):
        if not unchanged or needs_sync(data_dir):
            synced = _write_sync(data_dir, sync_path)
        else:
            synced = True
    if not unchanged:
        try:
            _append_history(data_dir, doc)
        except OSError:
            pass
    return {
        'document': doc,
        'synced': synced,
        'days': len(doc['days']),
        'unchanged': unchanged,
        'learning_active': learning_ctx is not None,
    }


def _write_sync(data_dir: Path, sync_path: Path | None) -> bool:
    """ローカルの event-candidates.json を同期フォルダへ写す。失敗したら印を残し、定期確認でやり直す。"""
    ok = False
    if sync_path is not None:
        try:
            text = (data_dir / FILE_NAME).read_text(encoding='utf-8')
            with atomic_writer(sync_path / FILE_NAME) as f:
                f.write(text)
            ok = True
        except OSError:
            ok = False
    _mark_sync_pending(data_dir, not ok)
    return ok


def sync_existing(data_dir: str | Path) -> bool:
    """ローカルに保存済みの event-candidates.json を同期フォルダへ書き直す（原本DBは開かない）。"""
    data_dir = Path(data_dir)
    with _RUN_LOCK, _process_turn(data_dir):
        if _read_local(data_dir) is None:
            return False
        folder = core.resolve_sync_dir(data_dir)
        if not folder and not _sync_configured(data_dir):
            return False
        return _write_sync(data_dir, Path(folder) if folder and Path(folder).is_dir() else None)


def _sync_configured(data_dir: Path) -> bool:
    try:
        return bool(core.load_settings(data_dir).get('sync_dir'))
    except Exception:  # noqa: BLE001 - 設定が読めなければ同期しない扱い
        return False


def open_capture_sources(data_dir: str | Path) -> tuple[str, ...]:
    """PCアプリの外から分かる、開いている取り込み窓の原本（'meruhen'・'pscube'）。手で動かすときに使う。

    メルヘンは一括取り込みの台帳（data/meruhen-bulk）、サイトセブンは窓の状態ファイル（data/site777-windows）。
    どちらもプロセス番号と起動時刻で、窓が今も動いているかを見る。確かめられなければ取り込み中として扱う。
    一括でない1つだけのメルヘン窓は PCアプリの中にしか記録が無いので、PCアプリの起動中は run_manual が計算しない。
    """
    data_dir = Path(data_dir)
    sources = []
    try:
        from meruhen_bulk_registry import BulkRegistry
        if BulkRegistry(data_dir / 'meruhen-bulk').has_active_capture():
            sources.append('meruhen')
    except (OSError, sqlite3.Error):
        sources.append('meruhen')
    try:
        import daidata_session
        import site777_session
        if site777_session.open_windows(data_dir) or daidata_session.open_windows(data_dir):
            sources.append('pscube')
    except OSError:
        sources.append('pscube')
    return tuple(sources)


def run_manual(data_dir: str | Path, *, sync: bool = True, out=print) -> dict | None:
    """手で動かすとき（run_event_learning.cmd・このファイルの main）の入口（2026-12-05）。計算しなかったら None。

    PCアプリの起動中は計算しない。取り込み中の窓を正しく知っているのはPCアプリだけで、PCアプリは日次学習のあと・
    「共有用ファイルを更新」のあとに、取り込み中の店を飛ばして計算する。PCアプリが閉じているときは、
    open_capture_sources で分かる取り込み中の店を飛ばし、前回の候補を残す。
    """
    data_dir = Path(data_dir)
    if process_lock.app_running(data_dir):
        out('PCアプリが起動中なので、ここでは計算しません（PCアプリと同時に書かないため）。\n'
            'PCアプリが、日次学習のあとに取り込み中の店を飛ばして自動で計算します。\n'
            '今すぐ動かすときは、PCアプリの同期タブの「共有用ファイルを更新」を押してください。')
        return None
    skip = open_capture_sources(data_dir)
    if skip:
        names = '・'.join(SOURCE_LABELS[s] for s in skip)
        out(f'取り込み窓が開いている{names}は計算し直さず、前回の候補を残します。')
    return run(data_dir, sync=sync, skip_sources=skip,
               on_wait=lambda: out('別のイベント別候補の書き出しが終わるのを待っています…'))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=Path(__file__).with_name('data'))
    parser.add_argument('--no-sync', action='store_true')
    args = parser.parse_args()
    result = run_manual(args.data_dir, sync=not args.no_sync)
    if result is not None:
        print(f'イベント別候補を書き出しました（対象{result["days"]}日・同期{"済" if result["synced"] else "未"}）')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
