"""イベント別自動学習（段階1：イベント傾向の忘却経験ベイズ／段階2：候補ルール重みのオンライン更新／段階3：イベント特徴量入り条件付きランキングモデル）。

- 既存の採点（core.py）・翌日候補・日次学習（daily_learning*.py / data/daily-learning/journal.sqlite3）・進行中の前向き検証6本には一切影響しない。
- 原本DB（database.sqlite3 / pscube.sqlite3）は完全読み取り専用で開き、journal.sqlite3（outcomes / decisions）は開かない。
- 学習に使う正解ラベルはすべて 8 暦日の成熟遅延（label_day <= target - 8）を厳守し、予測特徴量は day < target のみを用いる。
- イベント名による学習は「暦の特定日」および「前日までに入力済み（JST で updated_at の日付 < day）」のイベントだけに限定し、当日入力（＊付き）を学習から除外する。
- 学習の記録とキャッシュは独立 DB（data/event-learning/state.sqlite3）に保存する。
"""
from __future__ import annotations

import argparse
from collections import defaultdict, deque
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
from typing import Any
import unicodedata

import core
import daily_learning_blind
from event_rules import (RULES_VERSION, extract_event_machine_matches, fold_text, norm_event_name,
                         physically_adjacent)

JST = timezone(timedelta(hours=9))
VERSION = 'event-learning-v2'
# 固定保存した予測の版（2026-12-23）。前の版（鍵に版が無い行）は、前日分のそろわないデータで固定されたものが多く、
# 機種の拾い方・イベント名も違うので、消さずに残し、採点・ルール重み・比較には使わない。
PREDICTION_VERSION = 'fixed-v2'
STAGE3_MODEL_VERSION = 'event-aware-condrank-v1'
STATE_DIR = 'event-learning'
STATE_DB = 'state.sqlite3'

STORES = ('nagamachiminami', 'saiwaichou', 'pscube:c740601:20')
PSTATION_STORE = 'pscube:c740601:20'

# 厳格な成熟遅延（本番日次学習と同一の 8 暦日）
MATURITY_LAG = 8
LEARNING_LOOKBACK_DAYS = 240
MIN_GAMES_FOR_TREND = 500

# 段階1：イベント傾向の忘却経験ベイズ（第一原理による固定値）
EVENT_HALF_LIFE = 120.0
EVENT_PRIOR_K = 6.0
EVENT_BASE_WINDOW = 28
EVENT_SE_FLOOR = 0.04
EVENT_STRONG_MIN_EFF = 2.5
EVENT_STRONG_MIN_LIFT = 0.020
EVENT_STRONG_MIN_Z = 1.2
EVENT_WEAK_MIN_EFF = 4.0
EVENT_WEAK_MAX_LIFT = -0.020
EVENT_WEAK_MAX_Z = -1.2
TRIPLE_STRONG_MIN_LIFT = 0.8
TRIPLE_WEAK_MAX_LIFT = -0.8

# 段階2：抽出ルール重みのオンライン更新（忘却付きベイズ事後平均＋クリップ付き指数重み）
RULE_HALF_LIFE = 90.0
RULE_PRIOR_K = 8.0
RULE_ETA = 8.0
RULE_WEIGHT_MIN = 0.50
RULE_WEIGHT_MAX = 1.80

# 段階3：イベント文脈特徴量入り条件付きランキングモデル（18次元：基本11＋イベント文脈7）
STAGE3_NUM_FEATURES = 18
STAGE3_BASE_FEATURES = 11
STAGE3_PRIOR_DIAG = (
    1.0,  # 0: prev_win（前日プラス符号）
    1.0,  # 1: prev_perf_rel（前日出玉・グループ内相対順位）
    1.0,  # 2: prev_perf_mag（前日出玉・tanh水準）
    1.0,  # 3: prev_games_rel（前日稼働・グループ内相対順位）
    1.0,  # 4: prev_hit_ev（前日合算当たり証拠）
    1.0,  # 5: prev_rb_ev（前日RB当たり証拠）
    1.0,  # 6: hist_short_perf（直近7日EMA出玉）
    1.0,  # 7: hist_long_win（直近28日ベイズ収縮勝率差）
    1.0,  # 8: streak_signed（連続プラス/マイナス記録）
    1.5,  # 9: is_corner（角台フラグ）
    1.5,  # 10: neighbor_prev_perf（隣接台の前日出玉）
    # --- ここからイベント文脈 7 次元（過学習防止のため強めの事前ペナルティ 2.0） ---
    2.0,  # 11: ev_cat_match（当日イベント対象カテゴリ該当 0/1）
    2.0,  # 12: ev_cat_eb_lift（段階1の成熟済み経験ベイズ推定 tanh 圧縮）
    2.0,  # 13: ev_x_prev_dip（イベント/特定日 × 前日凹み -prev_perf_rel 交互作用）
    2.0,  # 14: ev_x_prev_games（イベント/特定日 × 前日稼働 prev_games_rel 交互作用）
    2.0,  # 15: ev_x_neighbor_perf（イベント/特定日 × 隣接台前日出玉 交互作用）
    2.0,  # 16: ev_x_rb_ev（イベント/特定日 × 前日RB証拠 交互作用）
    2.0,  # 17: ev_variety_unexploded（バラエティ週における週内未+3,000枚超）
)
STAGE3_HORIZONS = (21.0, 90.0, 240.0)
STAGE3_LAMBDAS = (15.0, 60.0, 240.0)
STAGE3_BMA_HALF_LIFE = 21.0
STAGE3_BMA_TEMP = 4.0
STAGE3_MIN_TRAIN_DAYS = 14
STAGE3_MIN_EVENT_DAYS = 5

_HALF_KANA_RE = re.compile(r'[｡-ﾟ]+')
_ISO_DAY_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')

CATEGORY_LABELS = {
    'cat:store_all': '店全体',
    'cat:juggler': 'ジャグラー系',
    'cat:hanahana': 'ハナハナ系',
    'cat:normal': 'ノーマル全体',
    'cat:at_other': 'AT・スマスロ',
    'cat:size_3': '設置ちょうど3台機種',
    'cat:size_4': '設置4台機種',
    'cat:size_7_8': '設置7〜8台機種',
    'cat:variety': 'バラエティ',
    'cat:gogo3': 'ゴーゴージャグラー3',
    'cat:tail23_juggler': '下2桁23ジャグラー',
    'cat:block_500': '500番台（A・BT）',
    'cat:block_629': '629〜660（中央バラ）',
    'cat:block_677': '677〜696（奥スマスロ）',
    'cat:triple_block': '物理3連以上プラス塊',
    'cat:machine_match': 'イベント名一致機種',
}

_NORMAL_KEYWORDS = (
    'ジャグラー', 'マイジャグ', 'ゴージャグ', 'ゴーゴージャグ', 'ファンキー', 'アイム',
    'ハッピー', 'ミスタージャグ', 'ウルトラミラクル', 'ガールズ',
    'ハナハナ', 'キングハナハナ', 'ドラゴンハナハナ', 'スターハナハナ', 'ニューキング',
)

@lru_cache(maxsize=4096)
def display_machine_name(name: str | None) -> str:
    return _HALF_KANA_RE.sub(lambda m: unicodedata.normalize('NFKC', m.group(0)), str(name or ''))


@lru_cache(maxsize=4096)
def machine_identity(name: str | None) -> str:
    return ' '.join(display_machine_name(name).replace('+', ' ').split()).strip()


def shift_day(day: str, delta: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=delta)).isoformat()


def day_to_ord(day: str) -> int:
    return date.fromisoformat(day).toordinal()


def parse_iso_time(value: str | None) -> datetime | None:
    if not isinstance(value, str):
        return None
    s = value.strip()
    if not s or ('T' not in s and ' ' not in s):
        return None
    try:
        dt = datetime.fromisoformat(s.replace('Z', '+00:00').replace('z', '+00:00'))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=JST)


def entered_before_day(event_obj: dict | None, day: str) -> bool:
    """イベントが JST で対象日の前日以前に入力されたかを厳格判定する（当日入力・時刻不明は False）。"""
    if not isinstance(event_obj, dict) or not event_obj.get('name'):
        return False
    dt = parse_iso_time(event_obj.get('updated_at'))
    if dt is None:
        return False
    return dt.astimezone(JST).date().isoformat() < day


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


def extract_event_keys(store: str, day: str, event_obj: dict | None, *,
                       require_prior_entry: bool = True,
                       matched_machines: list[str] | tuple[str, ...] = ()) -> list[str]:
    """暦の特定日＋（学習時は前日入力済みの）イベント名から正規化イベントキー一覧を返す。"""
    dt = date.fromisoformat(day)
    m_num, d_num, wd = dt.month, dt.day, dt.weekday()
    keys: list[str] = []

    if d_num in (5, 15, 25):
        keys.append('cal:day5')
    if d_num == 23:
        keys.append('cal:day23')
    if d_num == 30:
        keys.append('cal:day30')
    if d_num in (11, 22) or m_num == d_num:
        keys.append('cal:zorome')
    if wd in (5, 6):
        keys.append('cal:weekend')

    ev_name = ''
    if isinstance(event_obj, dict) and event_obj.get('name'):
        if not require_prior_entry or entered_before_day(event_obj, day):
            ev_name = str(event_obj['name'])

    ev = norm_event_name(ev_name)
    if ev:
        def has(*words: str) -> bool:
            return any(norm_event_name(word) in ev for word in words)

        known_hit = False
        for cond, key in (
            (has('整列'), 'ev:seiretsu'),
            (has('進撃'), 'ev:shingeki'),
            (has('REEVOLUTION'), 'ev:reevo'),
            (has('スロセレ'), 'ev:slosele'),
            (has('大和の神', '月読命', '天照大御神', '須佐之男命', '火乃迦具土', '建御雷'), 'ev:yamato'),
            (has('超REPLAY', 'REPLAY取材'), 'ev:replay'),
            (has('ツキヌケ'), 'ev:tsukinuke'),
            (has('終末への挑戦'), 'ev:shumatsu'),
            (has('COMEBACK'), 'ev:comeback'),
            (has('CLIMAX'), 'ev:climax'),
            (has('アルティメットスロット', 'ULTIMATESLOT'), 'ev:ultimate'),
            (has('全国結集'), 'ev:zenkoku'),
            (has('スロパチガール'), 'ev:slopachi_girl'),
            (not has('スロパチガール') and has('スロパチステーション', 'スロパチ来店'), 'ev:slopachi_raiten'),
            (has('ジャンジャンドリドリ'), 'ev:janjan'),
            (has('THECENTERA'), 'ev:centera'),
            (has('CODENUMBER'), 'ev:codenumber'),
            (has('バラエティ'), 'ev:variety'),
            (has('4台構成'), 'ev:four_racks'),
            (has('半列'), 'ev:half_row'),
            (has('4大おススメ'), 'ev:osusume'),
            (has('華の日'), 'ev:hananohi'),
        ):
            if cond:
                keys.append(key)
                known_hit = True
        if matched_machines:
            keys.append('ev:machine_match')
            known_hit = True
        if not known_hit:
            # 未知の新規取材名：開催回数の表記（第3回・2回目等）と記号の揺れだけ落として自動追跡
            cleaned = re.sub(r'(?:第\d+回|\d+回目|[!！?？・/／()（）\[\]【】]+)', '', ev).strip()
            if len(cleaned) >= 2:
                keys.append('ev_raw:' + cleaned[:20])
    return list(dict.fromkeys(keys))


def is_strong_event_day(store: str, event_keys: list[str]) -> bool:
    """対象日がその店舗にとって暦特定日またはイベント日か（土日単体は除く）。"""
    ev_set = set(event_keys)
    if any(k.startswith(('ev:', 'ev_raw:')) for k in ev_set):
        return True
    if store == 'saiwaichou':
        return bool(ev_set & {'cal:day30', 'cal:day5', 'cal:zorome'})
    if store == PSTATION_STORE:
        return bool(ev_set & {'cal:day5', 'cal:day23'})
    return False


def triple_block_excess(rack_states: list[tuple[int, bool]],
                        store: str = 'saiwaichou') -> tuple[int, float, float]:
    """物理昇順の (rack, is_valid_plus) から3連以上プラス塊数・厳密期待値・過剰度を返す。

    番号の離れた台は続きに数えない（2026-12-23。以前は 1001・1050・1120番も1塊になった）。塊は続いている区切りごとに数え、
    期待値は「全N台からk台がプラスになる」どの並びも同じ確からしさとして、区切りごとの塊の始まりの確率を足す。
    """
    ordered = sorted(rack_states, key=lambda x: x[0])
    n = len(ordered)
    if n < 3:
        return 0, 0.0, 0.0
    k = sum(1 for _, p in ordered if p)
    segments: list[list[bool]] = []
    prev = None
    for rack, plus in ordered:
        if prev is None or not physically_adjacent(store, prev, rack):
            segments.append([])
        segments[-1].append(bool(plus))
        prev = rack
    blocks = 0
    starts = 0.0   # 塊の始まりになり得る場所の数（区切りの先頭＝1、それ以外は直前がプラスでない確率）
    for flags in segments:
        run = 0
        for f in [*flags, False]:
            if f:
                run += 1
            else:
                blocks += run >= 3
                run = 0
        if len(flags) >= 3:
            starts += 1 + (len(flags) - 3) * ((n - k) / (n - 3) if n > 3 else 0.0)
    expected = starts * (k * (k - 1) * (k - 2)) / (n * (n - 1) * (n - 2)) if k >= 3 else 0.0
    return blocks, expected, blocks - expected


def _row_net(row: dict) -> float | None:
    """特徴量用の連続差枚値（ラベル判定とは分離して補助的に使用）。"""
    for key in ('jo_net', 'net_medals'):
        v = row.get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)):
            return float(v)
    est = row.get('net_estimate')
    if isinstance(est, dict):
        v = est.get('value')
        if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(float(v)) <= 1_000_000:
            return float(v)
    gm = row.get('graph_measurement')
    if isinstance(gm, dict):
        est2 = gm.get('net_estimate')
        if isinstance(est2, dict) and isinstance(est2.get('value'), (int, float)) and not isinstance(est2.get('value'), bool):
            return float(est2['value'])
        by = gm.get('baseline_y')
        ey = gm.get('end_y')
        if isinstance(by, (int, float)) and isinstance(ey, (int, float)):
            return float(by - ey) * 20.0
    return None


def summarize_day_categories(store: str, day: str, day_rows: list[dict],
                             matched_machines: list[str] | tuple[str, ...] = ()) -> dict[str, Any]:
    """1店舗・1日分のカテゴリ別プラス率統計と物理3連塊過剰度を計算する（500G以上の有効台対象）。"""
    counts_by_m: dict[str, int] = defaultdict(int)
    for r in day_rows:
        m = machine_identity(r.get('machine'))
        if m:
            counts_by_m[m] += 1
    variety_set = {machine_identity(m) for m in core.variety_machines(day_rows)} if store != PSTATION_STORE else set()
    matched_set = {machine_identity(m) for m in matched_machines}

    cat_stats: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # [plus, judged]
    floor_states: list[tuple[int, bool]] = []
    valid_plus_total = 0

    for r in day_rows:
        rk = r.get('rack')
        if not isinstance(rk, int) or isinstance(rk, bool) or rk <= 0:
            continue
        m = machine_identity(r.get('machine'))
        games = r.get('games') or 0
        out = daily_learning_blind.outcome(r) if (isinstance(games, (int, float)) and games >= MIN_GAMES_FOR_TREND) else None
        is_plus = (out == 1)
        floor_states.append((rk, is_plus))
        if out is None:
            continue
        valid_plus_total += 1
        p = 1 if is_plus else 0

        def _add(cat: str) -> None:
            cat_stats[cat][0] += p
            cat_stats[cat][1] += 1

        _add('cat:store_all')
        if is_juggler(m):
            _add('cat:juggler')
        if is_hanahana(m):
            _add('cat:hanahana')
        if is_normal_machine(m):
            _add('cat:normal')
        else:
            _add('cat:at_other')
        mc = counts_by_m.get(m, 0)
        if mc == 3:
            _add('cat:size_3')
        if mc == 4:
            _add('cat:size_4')
        if mc in (7, 8):
            _add('cat:size_7_8')
        if m in variety_set:
            _add('cat:variety')
        if matched_set and m in matched_set:
            _add('cat:machine_match')
        if store == PSTATION_STORE:
            if is_gogo3(m):
                _add('cat:gogo3')
            if rk % 100 == 23 and is_juggler(m):
                _add('cat:tail23_juggler')
        elif store == 'nagamachiminami' and m in variety_set:
            if 500 <= rk <= 599:
                _add('cat:block_500')
            elif 629 <= rk <= 660:
                _add('cat:block_629')
            elif 677 <= rk <= 696:
                _add('cat:block_677')

    triple = None
    if len(floor_states) >= 50 and valid_plus_total >= 20:
        b, exp, ex = triple_block_excess(floor_states, store)
        triple = {'blocks': b, 'expected': round(exp, 4), 'excess': round(ex, 4)}

    return {
        'store': store,
        'day': day,
        'cats': {k: [v[0], v[1]] for k, v in cat_stats.items()},
        'triple': triple,
    }


# ---------------------------------------------------------------------------
# 独立状態 DB（data/event-learning/state.sqlite3）
# ---------------------------------------------------------------------------


_VERSION_KEYS = f'%|{PREDICTION_VERSION}'


class EventLearningStore:
    """イベント学習専用の独立 SQLite 保存先。既存 journal.sqlite3 とは一切共有しない。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=10)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS rule_predictions (
                key TEXT PRIMARY KEY,
                target TEXT NOT NULL,
                store TEXT NOT NULL,
                rule_id TEXT NOT NULL,
                event_key TEXT NOT NULL,
                saved_at TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS rule_outcomes (
                key TEXT PRIMARY KEY,
                target TEXT NOT NULL,
                store TEXT NOT NULL,
                rule_id TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS model_predictions (
                key TEXT PRIMARY KEY,
                target TEXT NOT NULL,
                store TEXT NOT NULL,
                event_keys TEXT NOT NULL,
                saved_at TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS model_outcomes (
                key TEXT PRIMARY KEY,
                target TEXT NOT NULL,
                store TEXT NOT NULL,
                recorded_at TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS day_cache (
                key TEXT PRIMARY KEY,
                store TEXT NOT NULL,
                day TEXT NOT NULL,
                fingerprint TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
        """)
        self.db.commit()

    def close(self) -> None:
        self.db.close()

    def save_rule_prediction(self, target: str, store: str, rule_id: str,
                             event_key: str, racks: list[int], base_racks: list[int],
                             saved_at: str) -> bool:
        """段階2：初回固定保存（上書きしない）。入力は対象日の前日分まで（fixable_targets）。"""
        key = f'{target}|{store}|{rule_id}|{PREDICTION_VERSION}'
        payload = json.dumps({'racks': sorted(set(racks)), 'base_racks': sorted(set(base_racks)),
                              'input_day': shift_day(target, -1), 'prediction_version': PREDICTION_VERSION},
                             ensure_ascii=False, separators=(',', ':'))
        with self.db:
            cur = self.db.execute(
                'INSERT OR IGNORE INTO rule_predictions VALUES (?,?,?,?,?,?,?)',
                (key, target, store, rule_id, event_key, saved_at, payload),
            )
            return cur.rowcount > 0

    def save_model_prediction(self, target: str, store: str, event_keys: list[str],
                              payload: dict, saved_at: str) -> bool:
        """段階3：イベント学習モデルと基準モデルのシャドー初回固定保存（上書きしない）。"""
        key = f'{target}|{store}|{PREDICTION_VERSION}'
        payload = {**payload, 'input_day': shift_day(target, -1), 'prediction_version': PREDICTION_VERSION}
        with self.db:
            cur = self.db.execute(
                'INSERT OR IGNORE INTO model_predictions VALUES (?,?,?,?,?,?)',
                (key, target, store, json.dumps(event_keys, ensure_ascii=False), saved_at,
                 json.dumps(payload, ensure_ascii=False, separators=(',', ':'))),
            )
            return cur.rowcount > 0

    def record_mature_outcomes(self, rows_by_store_day: dict[tuple[str, str], list[dict]],
                               ref_day: str, recorded_at: str, *,
                               active_stores: tuple[str, ...] | set[str] | None = None,
                               complete=None) -> dict[str, int]:
        """8日成熟済み（target <= ref_day - 8）の段階2・段階3予測を自動採点して1回だけ記録する。

        active_stores が指定されている場合、取り込み中として除外された店舗は採点を保留し、
        解除後に必要なデータがそろってから初回採点する（2026-12-13 点検⑤）。
        complete(店, 日) を渡すと、対象日の分がそろった店だけを採点する（2026-12-23。そろうまで保留）。
        今の版（PREDICTION_VERSION）の予測だけを採点する。前の版の行は残すが、採点しない（2026-12-23）。
        """
        cutoff = shift_day(ref_day, -MATURITY_LAG)
        allowed = set(active_stores) if active_stores is not None else None
        rule_added = 0
        model_added = 0

        # 段階2の成熟採点
        pending_rules = self.db.execute(
            """SELECT key, target, store, rule_id, payload FROM rule_predictions
               WHERE target <= ? AND key LIKE ? AND key NOT IN (SELECT key FROM rule_outcomes)""",
            (cutoff, _VERSION_KEYS),
        ).fetchall()
        with self.db:
            for key, target, store, rule_id, raw_payload in pending_rules:
                if allowed is not None and store not in allowed:
                    continue
                day_rows = rows_by_store_day.get((store, target))
                if not day_rows or (complete is not None and not complete(store, target)):
                    continue
                outcomes_by_rack = {}
                for r in day_rows:
                    rk = r.get('rack')
                    if isinstance(rk, int) and not isinstance(rk, bool):
                        out = daily_learning_blind.outcome(r)
                        if out is not None:
                            outcomes_by_rack[rk] = out
                if not outcomes_by_rack:
                    continue
                pred = json.loads(raw_payload)
                r_racks = pred.get('racks') or []
                b_racks = pred.get('base_racks') or []
                r_vals = [outcomes_by_rack[rk] for rk in r_racks if rk in outcomes_by_rack]
                b_vals = [outcomes_by_rack[rk] for rk in b_racks if rk in outcomes_by_rack]
                if not r_vals or not b_vals:
                    continue
                r_rate = sum(r_vals) / len(r_vals)
                b_rate = sum(b_vals) / len(b_vals)
                out_doc = {
                    'rule_plus': sum(r_vals), 'rule_judged': len(r_vals), 'rule_rate': round(r_rate, 6),
                    'base_plus': sum(b_vals), 'base_judged': len(b_vals), 'base_rate': round(b_rate, 6),
                    'diff': round(r_rate - b_rate, 6),
                }
                cur = self.db.execute(
                    'INSERT OR IGNORE INTO rule_outcomes VALUES (?,?,?,?,?,?)',
                    (key, target, store, rule_id, recorded_at,
                     json.dumps(out_doc, ensure_ascii=False, separators=(',', ':'))),
                )
                rule_added += cur.rowcount

            # 段階3の成熟採点
            pending_models = self.db.execute(
                """SELECT key, target, store, payload FROM model_predictions
                   WHERE target <= ? AND key LIKE ? AND key NOT IN (SELECT key FROM model_outcomes)""",
                (cutoff, _VERSION_KEYS),
            ).fetchall()
            for key, target, store, raw_payload in pending_models:
                if allowed is not None and store not in allowed:
                    continue
                day_rows = rows_by_store_day.get((store, target))
                if not day_rows or (complete is not None and not complete(store, target)):
                    continue
                outcomes_by_rack = {}
                for r in day_rows:
                    rk = r.get('rack')
                    if isinstance(rk, int) and not isinstance(rk, bool):
                        out = daily_learning_blind.outcome(r)
                        if out is not None:
                            outcomes_by_rack[rk] = out
                if not outcomes_by_rack:
                    continue
                pred = json.loads(raw_payload)
                ev_racks = pred.get('event_top') or []
                base_racks = pred.get('baseline_top') or []
                ev_vals = [outcomes_by_rack[rk] for rk in ev_racks if rk in outcomes_by_rack]
                base_vals = [outcomes_by_rack[rk] for rk in base_racks if rk in outcomes_by_rack]
                if not ev_vals or not base_vals:
                    continue
                ev_rate = sum(ev_vals) / len(ev_vals)
                base_rate = sum(base_vals) / len(base_vals)
                out_doc = {
                    'event_plus': sum(ev_vals), 'event_judged': len(ev_vals), 'event_rate': round(ev_rate, 6),
                    'baseline_plus': sum(base_vals), 'baseline_judged': len(base_vals), 'baseline_rate': round(base_rate, 6),
                    'diff': round(ev_rate - base_rate, 6),
                }
                cur = self.db.execute(
                    'INSERT OR IGNORE INTO model_outcomes VALUES (?,?,?,?,?)',
                    (key, target, store, recorded_at,
                     json.dumps(out_doc, ensure_ascii=False, separators=(',', ':'))),
                )
                model_added += cur.rowcount

        return {'rule_outcomes': rule_added, 'model_outcomes': model_added}

    def load_rule_outcomes(self, ref_day: str) -> list[dict]:
        cutoff = shift_day(ref_day, -MATURITY_LAG)
        rows = self.db.execute(
            'SELECT target, store, rule_id, payload FROM rule_outcomes WHERE target <= ? AND key LIKE ? ORDER BY target',
            (cutoff, _VERSION_KEYS),
        ).fetchall()
        out = []
        for target, store, rule_id, raw in rows:
            doc = json.loads(raw)
            out.append({'target': target, 'store': store, 'rule_id': rule_id, **doc})
        return out

    def get_day_cache(self, store: str, day: str, fingerprint: str) -> dict | None:
        row = self.db.execute(
            'SELECT fingerprint, payload FROM day_cache WHERE key=?',
            (f'{store}|{day}',),
        ).fetchone()
        if row and row[0] == fingerprint:
            return json.loads(row[1])
        return None

    def put_day_cache(self, store: str, day: str, fingerprint: str, summary: dict) -> None:
        with self.db:
            self.db.execute(
                'INSERT OR REPLACE INTO day_cache VALUES (?,?,?,?,?)',
                (f'{store}|{day}', store, day, fingerprint,
                 json.dumps(summary, ensure_ascii=False, separators=(',', ':'))),
            )


# ---------------------------------------------------------------------------
# 段階1：忘却付き経験ベイズによるイベント傾向の自動学習
# ---------------------------------------------------------------------------


class Stage1EventTrendLearner:
    """店舗×イベントキー×カテゴリごとの超過プラス率（および3連塊過剰度）を忘却経験ベイズで学習する。"""

    def __init__(self, stats: dict[tuple[str, str, str], dict[str, Any]],
                 obs_by_key: dict[tuple[str, str, str], list[tuple[str, float]]] | None = None,
                 ref_day: str | None = None):
        self.stats = stats
        self._obs_by_key = obs_by_key or {}
        self._ref_day = ref_day
        self._as_of_cache: dict[tuple[str, str, str, str], dict[str, Any] | None] = {}

    @staticmethod
    def _aggregate_obs(obs: list[tuple[float, float]], cat: str) -> dict[str, Any] | None:
        if not obs:
            return None
        n_raw = len(obs)
        n_eff = sum(w for w, _ in obs)
        if n_eff <= 0:
            return None
        w_sum_x = sum(w * x for w, x in obs)
        raw_mean = w_sum_x / n_eff
        # 忘却経験ベイズ事後平均（事前平均 0・擬似開催日数 EVENT_PRIOR_K）
        post_mean = w_sum_x / (EVENT_PRIOR_K + n_eff)
        # 重み付き分散＋フロアで少標本時の過剰な z 値を抑える
        var_w = sum(w * (x - raw_mean) ** 2 for w, x in obs) / max(n_eff, 1e-9)
        floor = 0.5 if cat == 'cat:triple_block' else EVENT_SE_FLOOR
        se = math.sqrt((var_w + floor * floor) / (n_eff + 1.0))
        z = post_mean / se if se > 0 else 0.0

        if cat == 'cat:triple_block':
            if n_eff >= EVENT_STRONG_MIN_EFF and post_mean >= TRIPLE_STRONG_MIN_LIFT and z >= EVENT_STRONG_MIN_Z:
                verdict = 'strong'
            elif n_eff >= EVENT_WEAK_MIN_EFF and post_mean <= TRIPLE_WEAK_MAX_LIFT and z <= EVENT_WEAK_MAX_Z:
                verdict = 'weak'
            else:
                verdict = 'neutral'
        else:
            if n_eff >= EVENT_STRONG_MIN_EFF and post_mean >= EVENT_STRONG_MIN_LIFT and z >= EVENT_STRONG_MIN_Z:
                verdict = 'strong'
            elif n_eff >= EVENT_WEAK_MIN_EFF and post_mean <= EVENT_WEAK_MAX_LIFT and z <= EVENT_WEAK_MAX_Z:
                verdict = 'weak'
            else:
                verdict = 'neutral'

        return {
            'n_raw': n_raw,
            'n_eff': round(n_eff, 2),
            'lift': round(post_mean, 5),
            'raw_lift': round(raw_mean, 5),
            'z': round(z, 3),
            'verdict': verdict,
        }

    @staticmethod
    def _day_rows_digest(day_rows: list[dict], ev_name: str, matched: list[str]) -> str:
        # 集計に効くものをすべて入れる（2026-12-23）。以前は機種名・グラフからのプラス判定・規則の版が入っておらず、
        # あとで訂正しても古い集計を使い続けた。
        parts = [f'{VERSION}|{RULES_VERSION}|{len(day_rows)}|{ev_name}|{"|".join(matched)}']
        for r in sorted(day_rows, key=lambda x: int(x.get('rack') or 0)):
            net = _row_net(r)
            net_i = int(round(net)) if net is not None else ''
            parts.append(f'{r.get("rack")}:{r.get("machine")}:{r.get("games")}:{r.get("bb")}:{r.get("rb")}:{net_i}'
                         f':{daily_learning_blind.outcome(r)}')
        return hashlib.sha256(';'.join(parts).encode('utf-8')).hexdigest()[:16]

    @classmethod
    def fit(cls, rows_by_store_day: dict[tuple[str, str], list[dict]],
            events: dict[tuple[str, str], dict],
            ref_day: str,
            *,
            store_cache: EventLearningStore | None = None) -> 'Stage1EventTrendLearner':
        """ref_day - 8 以前の成熟済みデータのみから各店舗×イベントキー×カテゴリの統計を学習する。"""
        cutoff = shift_day(ref_day, -MATURITY_LAG)
        ref_ord = day_to_ord(ref_day)

        # 店舗別に成熟済み日サマリーを構築
        summaries_by_store: dict[str, list[dict]] = defaultdict(list)
        for (store, day), day_rows in sorted(rows_by_store_day.items()):
            if store not in STORES or day > cutoff or not day_rows:
                continue
            ev_obj = events.get((store, day))
            ev_name = str(ev_obj['name']) if entered_before_day(ev_obj, day) else ''
            all_m = sorted({machine_identity(r.get('machine')) for r in day_rows if r.get('machine')})
            matched = extract_event_machine_matches(ev_name, all_m) if ev_name else []

            fp = cls._day_rows_digest(day_rows, ev_name, matched)
            summary = store_cache.get_day_cache(store, day, fp) if store_cache else None
            if summary is None:
                summary = summarize_day_categories(store, day, day_rows, matched)
                if store_cache:
                    store_cache.put_day_cache(store, day, fp, summary)
            summary_copy = {**summary, '_event_keys': extract_event_keys(store, day, ev_obj, require_prior_entry=True, matched_machines=matched)}
            summaries_by_store[store].append(summary_copy)

        # 各日・各カテゴリの超過指標（直前28暦日基準比）をイベントキー別に (day, diff) で保持
        obs_by_key: dict[tuple[str, str, str], list[tuple[str, float]]] = defaultdict(list)
        for store, day_list in summaries_by_store.items():
            day_list.sort(key=lambda x: x['day'])
            for idx, cur in enumerate(day_list):
                ev_keys = cur['_event_keys']
                if not ev_keys:
                    continue
                cur_day = cur['day']
                cur_ord = day_to_ord(cur_day)
                base_start = cur_ord - EVENT_BASE_WINDOW

                # 直前28暦日の基準統計（cur_day より厳格に前の日のみ）
                base_cats: dict[str, list[int]] = defaultdict(lambda: [0, 0])
                base_triples: list[float] = []
                for prev in day_list[:idx]:
                    p_ord = day_to_ord(prev['day'])
                    if p_ord < base_start or p_ord >= cur_ord:
                        continue
                    for cat, (pl, ju) in (prev.get('cats') or {}).items():
                        base_cats[cat][0] += pl
                        base_cats[cat][1] += ju
                    if prev.get('triple') is not None:
                        base_triples.append(float(prev['triple']['excess']))

                for cat, (pl, ju) in (cur.get('cats') or {}).items():
                    min_racks = 1 if cat == 'cat:tail23_juggler' else 2
                    if ju < min_racks:
                        continue
                    b_pl, b_ju = base_cats.get(cat, [0, 0])
                    if b_ju < 10:
                        b_pl, b_ju = base_cats.get('cat:store_all', [0, 0])
                    if b_ju < 10:
                        continue
                    diff = (pl / ju) - (b_pl / b_ju)
                    for ek in ev_keys:
                        obs_by_key[(store, ek, cat)].append((cur_day, diff))

                if cur.get('triple') is not None and len(base_triples) >= 5:
                    base_ex = sum(base_triples) / len(base_triples)
                    diff_tr = float(cur['triple']['excess']) - base_ex
                    for ek in ev_keys:
                        obs_by_key[(store, ek, 'cat:triple_block')].append((cur_day, diff_tr))

        stats: dict[tuple[str, str, str], dict[str, Any]] = {}
        for key, raw_obs in obs_by_key.items():
            _, _, cat = key
            weighted = [(math.pow(0.5, max(0, ref_ord - day_to_ord(d)) / EVENT_HALF_LIFE), val)
                        for d, val in raw_obs]
            agg = cls._aggregate_obs(weighted, cat)
            if agg is not None:
                stats[key] = agg
        return cls(stats, obs_by_key=dict(obs_by_key), ref_day=ref_day)

    def _stat_as_of(self, store: str, ek: str, category: str, as_of_day: str | None) -> dict[str, Any] | None:
        if as_of_day is None or as_of_day == self._ref_day:
            return self.stats.get((store, ek, category))
        ckey = (store, ek, category, as_of_day)
        if ckey in self._as_of_cache:
            return self._as_of_cache[ckey]
        raw_obs = self._obs_by_key.get((store, ek, category))
        if not raw_obs:
            self._as_of_cache[ckey] = None
            return None
        cutoff = shift_day(as_of_day, -MATURITY_LAG)
        ref_ord = day_to_ord(as_of_day)
        weighted = [
            (math.pow(0.5, max(0, ref_ord - day_to_ord(d)) / EVENT_HALF_LIFE), val)
            for d, val in raw_obs if d <= cutoff
        ]
        res = self._aggregate_obs(weighted, category)
        self._as_of_cache[ckey] = res
        return res

    def lookup(self, store: str, event_keys: list[str], category: str, *,
               as_of_day: str | None = None) -> dict[str, Any] | None:
        """与えられたイベントキー群のうち最も情報量（n_eff）または信号が強い学習結果を返す（as_of_day 指定時は8日成熟遅延厳守）。"""
        best = None
        for ek in event_keys:
            st = self._stat_as_of(store, ek, category, as_of_day)
            if st is None:
                continue
            if best is None or (st['n_eff'], abs(st['z'])) > (best['n_eff'], abs(best['z'])):
                best = {'event_key': ek, 'category': category, **st}
        return best

    def format_note(self, stat: dict[str, Any] | None) -> str:
        if not stat or stat.get('n_eff', 0) < 1.5:
            return ''
        n_eff = stat['n_eff']
        lift = stat['lift']
        verdict = stat['verdict']
        label = {'strong': '強め', 'weak': '最近弱め', 'neutral': '横ばい'}.get(verdict, '横ばい')
        if stat.get('category') == 'cat:triple_block':
            sign = '+' if lift >= 0 else ''
            return f'【自動学習(有効{n_eff:.1f}回)】3連塊過剰度 {sign}{lift:.2f}（{label}）'
        pt = lift * 100.0
        sign = '+' if pt >= 0 else ''
        return f'【自動学習(有効{n_eff:.1f}回)】直近基準比 {sign}{pt:.1f}pt（{label}）'

    def discover_unknown_events(self, store: str, event_keys: list[str], *,
                                as_of_day: str | None = None) -> list[dict[str, Any]]:
        """手書きルールに無い新規取材名（ev_raw:*）で有意な強弱を検出したカテゴリ一覧を返す。"""
        found: list[dict[str, Any]] = []
        raw_keys = [ek for ek in event_keys if ek.startswith('ev_raw:')]
        if not raw_keys:
            return found
        key_pool = self._obs_by_key.keys() if (as_of_day is not None and as_of_day != self._ref_day) else self.stats.keys()
        for ek in raw_keys:
            hits = []
            for st, k, cat in key_pool:
                if st != store or k != ek:
                    continue
                info = self._stat_as_of(store, k, cat, as_of_day)
                if info and info['verdict'] in ('strong', 'weak'):
                    hits.append({'event_key': ek, 'category': cat, **info})
            hits.sort(key=lambda x: (0 if x['verdict'] == 'strong' else 1, -abs(x['z']), -x['n_eff']))
            found.extend(hits[:3])
        return found


# ---------------------------------------------------------------------------
# 段階2：候補ルール重みのオンライン更新（独立記録＋忘却指数重み付け）
# ---------------------------------------------------------------------------


class Stage2RuleWeightLearner:
    """成熟済みのルール別事後成績からオンライン重み W_r ∈ [0.5, 1.8] を算出する。"""

    def __init__(self, weights: dict[tuple[str, str], dict[str, Any]],
                 outcomes: list[dict] | None = None,
                 ref_day: str | None = None):
        self.weights = weights
        self._outcomes = outcomes or []
        self._ref_day = ref_day
        self._as_of_cache: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}

    @staticmethod
    def _compute_weights(rule_outcomes: list[dict], ref_day: str) -> dict[tuple[str, str], dict[str, Any]]:
        cutoff = shift_day(ref_day, -MATURITY_LAG)
        ref_ord = day_to_ord(ref_day)
        buckets: dict[tuple[str, str], list[tuple[float, float]]] = defaultdict(list)
        for rec in rule_outcomes:
            target = rec.get('target') or ''
            if not _ISO_DAY_RE.match(target) or target > cutoff:
                continue
            store = rec.get('store') or ''
            rule_id = rec.get('rule_id') or ''
            diff = rec.get('diff')
            if not store or not rule_id or not isinstance(diff, (int, float)):
                continue
            age = max(0, ref_ord - day_to_ord(target))
            w = math.pow(0.5, age / RULE_HALF_LIFE)
            buckets[(store, rule_id)].append((w, float(diff)))

        weights: dict[tuple[str, str], dict[str, Any]] = {}
        for key, obs in buckets.items():
            n_eff = sum(w for w, _ in obs)
            post_diff = sum(w * d for w, d in obs) / (RULE_PRIOR_K + n_eff)
            mult = math.exp(RULE_ETA * post_diff)
            mult = max(RULE_WEIGHT_MIN, min(RULE_WEIGHT_MAX, mult))
            weights[key] = {
                'n_raw': len(obs),
                'n_eff': round(n_eff, 2),
                'post_diff': round(post_diff, 5),
                'weight': round(mult, 4),
            }
        return weights

    @classmethod
    def fit(cls, rule_outcomes: list[dict], ref_day: str) -> 'Stage2RuleWeightLearner':
        weights = cls._compute_weights(rule_outcomes, ref_day)
        return cls(weights, outcomes=list(rule_outcomes), ref_day=ref_day)

    def _weights_for(self, as_of_day: str | None) -> dict[tuple[str, str], dict[str, Any]]:
        if as_of_day is None or as_of_day == self._ref_day:
            return self.weights
        cached = self._as_of_cache.get(as_of_day)
        if cached is None:
            cached = self._compute_weights(self._outcomes, as_of_day)
            self._as_of_cache[as_of_day] = cached
        return cached

    def get_weight(self, store: str, rule_id: str, *, as_of_day: str | None = None) -> float:
        info = self._weights_for(as_of_day).get((store, rule_id))
        return float(info['weight']) if info else 1.0

    def get_info(self, store: str, rule_id: str, *, as_of_day: str | None = None) -> dict[str, Any] | None:
        return self._weights_for(as_of_day).get((store, rule_id))

    def format_note(self, store: str, rule_id: str, *, as_of_day: str | None = None) -> str:
        info = self._weights_for(as_of_day).get((store, rule_id))
        if not info or info['n_raw'] < 3:
            return ''
        return f'【ルール重み x{info["weight"]:.2f}（成熟{info["n_raw"]}回）】'


# ---------------------------------------------------------------------------
# 段階3：イベント文脈特徴量入り条件付きランキングモデル（18次元・9エキスパート忘却BMA）
# ---------------------------------------------------------------------------


def _solve_spd_ridge(h_mat: list[list[float]], b_vec: list[float], lam: float,
                     prior_diag: tuple[float, ...], active_dims: int | None = None) -> list[float]:
    """(H + lam * diag(prior_diag)) w = b を Cholesky 分解で厳密に解く（numpy 不要）。"""
    n = active_dims if active_dims is not None else len(b_vec)
    l_mat = [[0.0] * n for _ in range(n)]
    jitter = 0.0
    for _ in range(3):
        ok = True
        for i in range(n):
            li = l_mat[i]
            hi = h_mat[i]
            for j in range(i):
                lj = l_mat[j]
                s = hi[j]
                for k in range(j):
                    s -= li[k] * lj[k]
                li[j] = s / lj[j]
            s = hi[i] + lam * prior_diag[i] + jitter
            for k in range(i):
                s -= li[k] * li[k]
            if s <= 1e-12 or not math.isfinite(s):
                ok = False
                break
            li[i] = math.sqrt(s)
        if ok:
            y = [0.0] * n
            for i in range(n):
                s = b_vec[i]
                li = l_mat[i]
                for k in range(i):
                    s -= li[k] * y[k]
                y[i] = s / li[i]
            w = [0.0] * n
            for i in range(n - 1, -1, -1):
                s = y[i]
                for k in range(i + 1, n):
                    s -= l_mat[k][i] * w[k]
                val = s / l_mat[i][i]
                w[i] = val if math.isfinite(val) else 0.0
            if n < len(b_vec):
                w.extend([0.0] * (len(b_vec) - n))
            return w
        jitter = 1e-6 if jitter == 0.0 else jitter * 100.0
    return [0.0] * len(b_vec)


def _rel_ranks(values: list[float | None]) -> list[float]:
    indexed = [(v, i) for i, v in enumerate(values) if v is not None and math.isfinite(v)]
    m = len(indexed)
    out = [0.0] * len(values)
    if m <= 1:
        return out
    indexed.sort(key=lambda x: x[0])
    i = 0
    while i < m:
        j = i
        while j + 1 < m and indexed[j + 1][0] == indexed[i][0]:
            j += 1
        avg_rank = 0.5 * (i + j)
        val = 2.0 * (avg_rank / (m - 1)) - 1.0
        for k in range(i, j + 1):
            out[indexed[k][1]] = val
        i = j + 1
    return out


_dot = math.sumprod if hasattr(math, 'sumprod') else (lambda a, b: sum(x * y for x, y in zip(a, b)))


def _build_day_quad(day_pairs: list[tuple[list[list[float]], list[float]]], dim: int) -> tuple[list[list[float]], list[float], int]:
    """1日分の全グループから中心化済み2次統計量 (day_h, day_b, obs_count) を1回だけ構築する。"""
    day_h = [[0.0] * dim for _ in range(dim)]
    day_b = [0.0] * dim
    obs = 0
    for xs, ys in day_pairs:
        m = len(xs)
        if m < 2:
            continue
        obs += m
        inv_m = 1.0 / m
        mean_x = [sum(x[j] for x in xs) * inv_m for j in range(dim)]
        mean_y = sum(ys) * inv_m
        for x, y in zip(xs, ys):
            cy = (y - mean_y) * inv_m
            cx = [x[j] - mean_x[j] for j in range(dim)]
            for i in range(dim):
                cxi = cx[i]
                if cxi == 0.0:
                    continue
                day_b[i] += cxi * cy
                hi = day_h[i]
                scale = cxi * inv_m
                for j in range(i, dim):
                    hi[j] += scale * cx[j]
    for i in range(dim):
        for j in range(i):
            day_h[i][j] = day_h[j][i]
    return day_h, day_b, obs


class _QuadAccum:
    """忘却付き2次統計量 (H, b) の蓄積器。"""

    def __init__(self, dim: int, half_life: float):
        self.dim = dim
        self.decay_rate = math.pow(0.5, 1.0 / half_life)
        self.h = [[0.0] * dim for _ in range(dim)]
        self.b = [0.0] * dim
        self.last_ord: int | None = None

    def decay_to(self, cur_ord: int) -> None:
        if self.last_ord is not None and cur_ord > self.last_ord:
            f = math.pow(self.decay_rate, cur_ord - self.last_ord)
            for row in self.h:
                for j in range(self.dim):
                    row[j] *= f
            for i in range(self.dim):
                self.b[i] *= f
        self.last_ord = cur_ord

    def add_quad(self, day_h: list[list[float]], day_b: list[float]) -> None:
        d = self.dim
        for i in range(d):
            self.b[i] += day_b[i]
            hi = self.h[i]
            dhi = day_h[i]
            for j in range(d):
                hi[j] += dhi[j]

    def add_group(self, xs: list[list[float]], ys: list[float], weight: float = 1.0) -> None:
        day_h, day_b, _ = _build_day_quad([(xs, ys)], self.dim)
        if weight != 1.0:
            for i in range(self.dim):
                day_b[i] *= weight
                for j in range(self.dim):
                    day_h[i][j] *= weight
        self.add_quad(day_h, day_b)


def _rack_category_match(store: str, rack: int, machine: str, machine_count: int,
                         is_variety: bool, event_keys: list[str],
                         matched_machines: set[str]) -> tuple[float, list[str]]:
    """台が当日のイベント対象カテゴリに該当するか（0/1）と、該当するカテゴリ名一覧を返す。"""
    ev = set(event_keys)
    cats: list[str] = ['cat:store_all']
    if is_juggler(machine):
        cats.append('cat:juggler')
    if is_hanahana(machine):
        cats.append('cat:hanahana')
    if is_normal_machine(machine):
        cats.append('cat:normal')
    else:
        cats.append('cat:at_other')
    if machine_count == 3:
        cats.append('cat:size_3')
    if machine_count == 4:
        cats.append('cat:size_4')
    if machine_count in (7, 8):
        cats.append('cat:size_7_8')
    if is_variety:
        cats.append('cat:variety')
    if machine in matched_machines:
        cats.append('cat:machine_match')
    if store == PSTATION_STORE:
        if is_gogo3(machine):
            cats.append('cat:gogo3')
        if rack % 100 == 23 and is_juggler(machine):
            cats.append('cat:tail23_juggler')
    elif store == 'nagamachiminami' and is_variety:
        if 500 <= rack <= 599:
            cats.append('cat:block_500')
        elif 629 <= rack <= 660:
            cats.append('cat:block_629')
        elif 677 <= rack <= 696:
            cats.append('cat:block_677')

    hit = False
    if machine in matched_machines:
        hit = True
    if store == PSTATION_STORE:
        if ('cal:day5' in ev or 'ev:shingeki' in ev) and is_normal_machine(machine):
            hit = True
        if ('cal:day23' in ev or 'ev:reevo' in ev) and (is_normal_machine(machine) or (rack % 100 == 23 and is_juggler(machine))):
            hit = True
        if 'ev:seiretsu' in ev and machine_count == 3:
            hit = True
    elif store == 'nagamachiminami':
        if 'ev:variety' in ev and is_variety:
            hit = True
        if 'ev:four_racks' in ev and machine_count == 4:
            hit = True
        if 'ev:half_row' in ev and machine_count in (7, 8):
            hit = True
    elif store == 'saiwaichou':
        if ('cal:day30' in ev or 'ev:hananohi' in ev) and is_hanahana(machine):
            hit = True
        if ('cal:day5' in ev or 'cal:zorome' in ev) and is_juggler(machine):
            hit = True
    return (1.0 if hit else 0.0), cats


class EventAwareBlindModel:
    """段階3：イベント文脈7次元を追加した条件付きランキング・オンライン日次学習モデル（独立シャドー／参考表示）。"""

    def __init__(self, store: str):
        self.store = store
        self.trained_days = 0
        self.trained_event_days = 0
        self.trained_obs = 0
        # 2次統計量 (H, b) は忘却半減期ごとに共通（基準11次元は左上11x11部分行列をそのまま使用）
        self._accumulators = [_QuadAccum(STAGE3_NUM_FEATURES, h) for h in STAGE3_HORIZONS]
        self._expert_specs = [(hi, lam) for hi in range(len(STAGE3_HORIZONS)) for lam in STAGE3_LAMBDAS]
        self._bma_ev = [0.0] * len(self._expert_specs)
        self._bma_base = [0.0] * len(self._expert_specs)
        self._bma_last_ord: int | None = None
        self._weights_ev: list[float] = [0.0] * STAGE3_NUM_FEATURES
        self._weights_base: list[float] = [0.0] * STAGE3_NUM_FEATURES
        # 台別の逐次履歴（厳格に過去日のみ更新）
        self._rack_short_ema: dict[tuple[int, str], float] = {}
        self._rack_win_hist: dict[tuple[int, str], deque[int]] = defaultdict(lambda: deque(maxlen=28))
        self._rack_streak: dict[tuple[int, str], int] = defaultdict(int)
        # 機種別の基準当たり率（前日以前のみ）
        self._machine_hits: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])  # games, hits, rb
        # バラエティ週内最大差枚追跡 (week_monday, machine) -> max_net
        self._week_max_net: dict[tuple[str, str], float] = {}

    def _build_features_for_day(self, feat_day: str, target_day: str, day_rows: list[dict],
                                event_keys: list[str], matched_machines: set[str],
                                stage1: Stage1EventTrendLearner | None) -> tuple[dict[str, list[tuple[dict, list[float]]]], dict[int, list[float]]]:
        """feat_day（< target_day）の台行からグループ別の18次元特徴ベクトルを構築する。"""
        counts_by_m: dict[str, int] = defaultdict(int)
        by_rack: dict[int, dict] = {}
        valid_rows: list[dict] = []
        for r in day_rows:
            if not daily_learning_blind._is_valid_row(r):
                continue
            rk = r.get('rack')
            if not isinstance(rk, int) or isinstance(rk, bool) or rk <= 0:
                continue
            m = machine_identity(r.get('machine'))
            if not m:
                continue
            counts_by_m[m] += 1
            by_rack[rk] = r
            valid_rows.append(r)

        variety_set = {machine_identity(m) for m in core.variety_machines(valid_rows)} if self.store != PSTATION_STORE else set()
        groups_raw: dict[str, list[dict]] = defaultdict(list)
        for r in valid_rows:
            m = machine_identity(r.get('machine'))
            gname = '__VARIETY__' if m in variety_set else m
            groups_raw[gname].append(r)

        # 角台・隣台出玉の補助計算
        sorted_racks = sorted(by_rack.keys())
        rack_pos = {rk: idx for idx, rk in enumerate(sorted_racks)}
        net_by_rack = {rk: _row_net(r) for rk, r in by_rack.items()}
        strong_ev = 1.0 if is_strong_event_day(self.store, event_keys) else 0.0
        dt_t = date.fromisoformat(target_day)
        week_mon = (dt_t - timedelta(days=dt_t.weekday())).isoformat()
        is_variety_ev = 'ev:variety' in event_keys

        out_groups: dict[str, list[tuple[dict, list[float]]]] = {}
        feat_by_rack: dict[int, list[float]] = {}
        for gname, grows in groups_raw.items():
            if len(grows) < 2:
                continue
            perfs = [net_by_rack.get(r['rack']) for r in grows]
            games_list = [float(r.get('games') or 0) for r in grows]
            perf_rels = _rel_ranks(perfs)
            games_rels = _rel_ranks(games_list)

            g_items: list[tuple[dict, list[float]]] = []
            for idx, r in enumerate(grows):
                rk = int(r['rack'])
                m = machine_identity(r.get('machine'))
                g = float(r.get('games') or 0)
                bb = float(r.get('bb') or 0)
                rb = float(r.get('rb') or 0)
                net = perfs[idx]
                out_prev = daily_learning_blind.outcome(r)
                prev_win = 1.0 if out_prev == 1 else (-1.0 if out_prev == 0 else 0.0)
                perf_rel = perf_rels[idx]
                perf_mag = math.tanh((net or 0.0) / 2500.0) if net is not None else 0.0
                games_rel = games_rels[idx]

                # 合算・RB 当たり証拠（機種別の過去基準比）
                mh = self._machine_hits.get(m, [0.0, 0.0, 0.0])
                base_hit_rate = (mh[1] + 20.0) / (mh[0] + 4000.0)
                base_rb_rate = (mh[2] + 8.0) / (mh[0] + 4000.0)
                exp_hit = g * base_hit_rate
                exp_rb = g * base_rb_rate
                hit_ev = math.tanh(((bb + rb) - exp_hit) / math.sqrt(exp_hit + 9.0)) if g >= 500 else 0.0
                rb_ev = math.tanh((rb - exp_rb) / math.sqrt(exp_rb + 6.0)) if g >= 500 else 0.0

                rk_key = (rk, m)
                short_ema = math.tanh(self._rack_short_ema.get(rk_key, 0.0) / 2500.0)
                wh = self._rack_win_hist.get(rk_key)
                long_win = ((sum(wh) + 3.0 * 0.4) / (len(wh) + 3.0) - 0.4) * 2.0 if wh else 0.0
                streak = math.tanh(self._rack_streak.get(rk_key, 0) / 4.0)

                pos = rack_pos[rk]
                is_corner = 1.0 if (pos == 0 or pos == len(sorted_racks) - 1
                                    or abs(sorted_racks[pos] - sorted_racks[pos - 1]) > 2
                                    or abs(sorted_racks[pos + 1] - sorted_racks[pos]) > 2) else 0.0
                nb_nets = []
                for delta in (-1, 1):
                    np = pos + delta
                    if 0 <= np < len(sorted_racks) and abs(sorted_racks[np] - rk) <= 2:
                        nv = net_by_rack.get(sorted_racks[np])
                        if nv is not None:
                            nb_nets.append(nv)
                nb_perf = math.tanh((sum(nb_nets) / len(nb_nets)) / 2500.0) if nb_nets else 0.0

                # --- イベント文脈 7 次元（必ず target_day - 8 以前の成熟済み統計のみ参照） ---
                cat_match, cats = _rack_category_match(
                    self.store, rk, m, counts_by_m.get(m, 0), m in variety_set,
                    event_keys, matched_machines,
                )
                eb_lift = 0.0
                if stage1 is not None and event_keys:
                    lifts = []
                    for c in cats:
                        st_info = stage1.lookup(self.store, event_keys, c, as_of_day=target_day)
                        if st_info and st_info['n_eff'] >= 1.5:
                            lifts.append(float(st_info['lift']))
                    if lifts:
                        best_l = max(lifts, key=abs)
                        eb_lift = math.tanh(best_l * 10.0)

                ev_x_dip = strong_ev * (-perf_rel)
                ev_x_games = strong_ev * games_rel
                ev_x_nb = strong_ev * nb_perf
                ev_x_rb = strong_ev * rb_ev
                var_unexp = 0.0
                if is_variety_ev and m in variety_set and week_mon <= feat_day:
                    wmax = self._week_max_net.get((week_mon, m))
                    var_unexp = 0.0 if (wmax is not None and wmax >= 3000.0) else 1.0

                vec = [
                    prev_win, perf_rel, perf_mag, games_rel, hit_ev, rb_ev,
                    short_ema, long_win, streak, is_corner, nb_perf,
                    cat_match, eb_lift, ev_x_dip, ev_x_games, ev_x_nb, ev_x_rb, var_unexp,
                ]
                g_items.append((r, vec))
                feat_by_rack[rk] = vec
            if len(g_items) >= 2:
                out_groups[gname] = g_items
        return out_groups, feat_by_rack

    def _update_history(self, day: str, day_rows: list[dict]) -> None:
        dt = date.fromisoformat(day)
        week_mon = (dt - timedelta(days=dt.weekday())).isoformat()
        for r in day_rows:
            if not daily_learning_blind._is_valid_row(r):
                continue
            rk = r.get('rack')
            if not isinstance(rk, int) or isinstance(rk, bool) or rk <= 0:
                continue
            m = machine_identity(r.get('machine'))
            if not m:
                continue
            g = float(r.get('games') or 0)
            bb = float(r.get('bb') or 0)
            rb = float(r.get('rb') or 0)
            self._machine_hits[m][0] += g
            self._machine_hits[m][1] += bb + rb
            self._machine_hits[m][2] += rb

            net = _row_net(r)
            rk_key = (rk, m)
            if net is not None:
                prev_ema = self._rack_short_ema.get(rk_key, 0.0)
                self._rack_short_ema[rk_key] = 0.7 * prev_ema + 0.3 * net
                wkey = (week_mon, m)
                if wkey not in self._week_max_net or net > self._week_max_net[wkey]:
                    self._week_max_net[wkey] = net
            out = daily_learning_blind.outcome(r)
            if out is not None:
                self._rack_win_hist[rk_key].append(out)
                st = self._rack_streak[rk_key]
                if out == 1:
                    self._rack_streak[rk_key] = st + 1 if st > 0 else 1
                else:
                    self._rack_streak[rk_key] = st - 1 if st < 0 else -1

    def _bma_blend_at(self, bma_scores: list[float], target_ord: int, active_dims: int) -> list[float]:
        """蓄積器 (H, b) を破壊せず、等価スカラー減衰 (lam / f) で target_ord 時点の BMA 重みを算出する。"""
        mx = max(bma_scores) if bma_scores else 0.0
        raw = [math.exp(max(-30.0, min(30.0, STAGE3_BMA_TEMP * (s - mx)))) for s in bma_scores]
        total = sum(raw) or 1.0
        probs = [v / total for v in raw]
        blended = [0.0] * STAGE3_NUM_FEATURES
        for p, (hi, lam) in zip(probs, self._expert_specs):
            acc = self._accumulators[hi]
            if acc.last_ord is None:
                continue
            dt = max(0, target_ord - acc.last_ord)
            f = math.pow(acc.decay_rate, dt) if dt > 0 else 1.0
            eff_lam = lam / max(f, 1e-12)
            w = _solve_spd_ridge(acc.h, acc.b, eff_lam, STAGE3_PRIOR_DIAG, active_dims=active_dims)
            for j in range(STAGE3_NUM_FEATURES):
                blended[j] += p * w[j]
        return blended

    def fit_and_rank_many(self, rows_by_day: dict[str, list[dict]],
                          events: dict[tuple[str, str], dict],
                          target_pairs: list[tuple[str, str]],
                          stage1: Stage1EventTrendLearner | None) -> dict[str, dict[str, Any]]:
        """複数対象日 [(target_day, input_day), ...] を1回の時系列パスで厳格無リーク学習・順位付けする。"""
        if not target_pairs:
            return {}
        ordered_pairs = sorted(target_pairs, key=lambda p: (p[0], p[1]))
        cutoffs = {t: shift_day(t, -MATURITY_LAG) for t, _ in ordered_pairs}
        max_cutoff = max(cutoffs.values())
        max_input_day = max(inp for _, inp in ordered_pairs)
        by_input_day: dict[str, list[str]] = defaultdict(list)
        for t, inp in ordered_pairs:
            by_input_day[inp].append(t)

        sorted_days = sorted(d for d in rows_by_day.keys() if d <= max_input_day)
        bma_decay = math.pow(0.5, 1.0 / STAGE3_BMA_HALF_LIFE)

        snapshots: dict[str, tuple[list[float], list[float], int, int]] = {}
        pending_targets = [t for t, _ in ordered_pairs]

        def _snapshot_target(t_day: str) -> None:
            if t_day in snapshots:
                return
            t_ord = day_to_ord(t_day)
            if self.trained_days < 3:
                snapshots[t_day] = ([0.0] * STAGE3_NUM_FEATURES, [0.0] * STAGE3_NUM_FEATURES,
                                    self.trained_days, self.trained_event_days)
                return
            w_ev = self._bma_blend_at(self._bma_ev, t_ord, active_dims=STAGE3_NUM_FEATURES)
            w_bs = self._bma_blend_at(self._bma_base, t_ord, active_dims=STAGE3_BASE_FEATURES)
            snapshots[t_day] = (w_ev, w_bs, self.trained_days, self.trained_event_days)

        pred_features: dict[str, tuple[
            dict[str, list[tuple[dict, list[float]]]],
            list[str],
            dict[str, list[tuple[dict, list[float]]]] | None,
            list[str],
            bool,
        ]] = {}

        for d in sorted_days:
            day_rows = rows_by_day[d]
            # 1. 当日 d までの履歴を更新（特徴量日 d < next_d・d < target_day なので学習・推論とも同定義・無リーク）
            self._update_history(d, day_rows)

            # 2. d がいずれかの対象日の入力日なら、その時点の履歴状態で特徴量を構築
            if d in by_input_day:
                all_m_d = sorted({machine_identity(r.get('machine')) for r in day_rows if r.get('machine')})
                for t_day in by_input_day[d]:
                    ev_obj_t = events.get((self.store, t_day))
                    ev_name_t = str(ev_obj_t['name']) if isinstance(ev_obj_t, dict) and ev_obj_t.get('name') else ''
                    prior_t = entered_before_day(ev_obj_t, t_day)
                    matched_t = set(extract_event_machine_matches(ev_name_t, all_m_d)) if ev_name_t else set()
                    ev_keys_t = extract_event_keys(self.store, t_day, ev_obj_t,
                                                   require_prior_entry=False, matched_machines=list(matched_t))
                    groups_t, _ = self._build_features_for_day(d, t_day, day_rows, ev_keys_t, matched_t, stage1)
                    # 段階3の比較固定保存用（shadow）は前日入力済みイベント名と暦キーのみを使用する（2026-12-13 点検③）。
                    # 当日入力・時刻不明のイベント名しかない非特定日は比較記録を固定せず、暦キーがある日はイベント名を除いた特徴で固定する。
                    strict_ev_keys_t = extract_event_keys(
                        self.store, t_day, ev_obj_t,
                        require_prior_entry=True,
                        matched_machines=list(matched_t) if prior_t else [],
                    )
                    if ev_name_t and not prior_t:
                        if strict_ev_keys_t:
                            strict_groups_t, _ = self._build_features_for_day(
                                d, t_day, day_rows, strict_ev_keys_t, set(), stage1,
                            )
                            shadow_eligible = True
                        else:
                            strict_groups_t = None
                            shadow_eligible = False
                    else:
                        strict_groups_t = groups_t
                        shadow_eligible = True
                    pred_features[t_day] = (groups_t, ev_keys_t, strict_groups_t, strict_ev_keys_t, shadow_eligible)

            # 3. 連日ペア (d -> next_d) の成熟済み学習
            next_d = shift_day(d, 1)
            # まだ未確定のターゲットで next_d がその8日遅延カットオフを超えるなら、学習前に重みを確定
            while pending_targets and next_d > cutoffs[pending_targets[0]]:
                _snapshot_target(pending_targets.pop(0))

            if next_d <= max_cutoff and next_d in rows_by_day:
                next_rows = rows_by_day[next_d]
                next_out = {}
                for nr in next_rows:
                    nrk = nr.get('rack')
                    nm = machine_identity(nr.get('machine'))
                    if isinstance(nrk, int) and not isinstance(nrk, bool) and nm:
                        ov = daily_learning_blind.outcome(nr)
                        if ov is not None:
                            next_out[(nrk, nm)] = float(ov)
                if next_out:
                    ev_obj = events.get((self.store, next_d))
                    ev_name = str(ev_obj['name']) if entered_before_day(ev_obj, next_d) else ''
                    all_m = sorted({machine_identity(r.get('machine')) for r in day_rows if r.get('machine')})
                    matched = set(extract_event_machine_matches(ev_name, all_m)) if ev_name else set()
                    ev_keys = extract_event_keys(self.store, next_d, ev_obj,
                                                 require_prior_entry=True, matched_machines=list(matched))
                    groups, _ = self._build_features_for_day(d, next_d, day_rows, ev_keys, matched, stage1)

                    cur_ord = day_to_ord(next_d)
                    if self._bma_last_ord is not None and cur_ord > self._bma_last_ord:
                        bf = math.pow(bma_decay, cur_ord - self._bma_last_ord)
                        self._bma_ev = [s * bf for s in self._bma_ev]
                        self._bma_base = [s * bf for s in self._bma_base]
                    self._bma_last_ord = cur_ord

                    day_pairs: list[tuple[list[list[float]], list[float]]] = []
                    for g_items in groups.values():
                        xs, ys = [], []
                        for r, vec in g_items:
                            ov = next_out.get((int(r['rack']), machine_identity(r.get('machine'))))
                            if ov is not None:
                                xs.append(vec)
                                ys.append(ov)
                        if len(xs) >= 2 and len(set(ys)) >= 2:
                            day_pairs.append((xs, ys))

                    if day_pairs:
                        if self.trained_days >= 3:
                            inv_g = 1.0 / len(day_pairs)
                            for idx_e, (hi, lam) in enumerate(self._expert_specs):
                                acc = self._accumulators[hi]
                                w_ev = _solve_spd_ridge(acc.h, acc.b, lam, STAGE3_PRIOR_DIAG, active_dims=STAGE3_NUM_FEATURES)
                                w_bs = _solve_spd_ridge(acc.h, acc.b, lam, STAGE3_PRIOR_DIAG, active_dims=STAGE3_BASE_FEATURES)
                                score_ev = 0.0
                                score_bs = 0.0
                                for xs, ys in day_pairs:
                                    mean_y = sum(ys) / len(ys)
                                    best_ev_i = 0
                                    best_ev_s = _dot(w_ev, xs[0])
                                    best_bs_i = 0
                                    best_bs_s = _dot(w_bs, xs[0])
                                    for i in range(1, len(xs)):
                                        xi = xs[i]
                                        se = _dot(w_ev, xi)
                                        if se > best_ev_s:
                                            best_ev_s = se
                                            best_ev_i = i
                                        sb = _dot(w_bs, xi)
                                        if sb > best_bs_s:
                                            best_bs_s = sb
                                            best_bs_i = i
                                    score_ev += ys[best_ev_i] - mean_y
                                    score_bs += ys[best_bs_i] - mean_y
                                self._bma_ev[idx_e] += score_ev * inv_g
                                self._bma_base[idx_e] += score_bs * inv_g

                        # 日次行列を1回だけ算出して3ホライゾンへ加算
                        day_h, day_b, obs_cnt = _build_day_quad(day_pairs, STAGE3_NUM_FEATURES)
                        for acc in self._accumulators:
                            acc.decay_to(cur_ord)
                            acc.add_quad(day_h, day_b)
                        self.trained_obs += obs_cnt
                        self.trained_days += 1
                        if is_strong_event_day(self.store, ev_keys):
                            self.trained_event_days += 1

        while pending_targets:
            _snapshot_target(pending_targets.pop(0))

        def _rank_groups(groups_map: dict[str, list[tuple[dict, list[float]]]],
                         w_ev: list[float], w_bs: list[float]):
            ev_ranked: list[tuple[float, float, dict]] = []
            bs_ranked: list[tuple[float, dict]] = []
            for gname, g_items in groups_map.items():
                scored_ev = [(_dot(w_ev, vec), _dot(w_bs, vec), r) for r, vec in g_items]
                scored_ev.sort(key=lambda x: (-x[0], int(x[2]['rack'])))
                scored_bs = sorted(scored_ev, key=lambda x: (-x[1], int(x[2]['rack'])))
                k_pick = 3 if gname == '__VARIETY__' else 1
                for s_ev, s_bs, r in scored_ev[:k_pick]:
                    ev_ranked.append((s_ev, s_ev - s_bs, r))
                for _, s_bs, r in scored_bs[:k_pick]:
                    bs_ranked.append((s_bs, r))
            ev_ranked.sort(key=lambda x: (-x[0], -x[1], int(x[2]['rack'])))
            bs_ranked.sort(key=lambda x: (-x[0], int(x[1]['rack'])))
            return ev_ranked, bs_ranked

        results: dict[str, dict[str, Any]] = {}
        for t_day, _inp in ordered_pairs:
            w_ev, w_bs, tr_days, tr_ev_days = snapshots[t_day]
            self._weights_ev = w_ev
            self._weights_base = w_bs
            pf = pred_features.get(t_day)
            if not pf or tr_days < 3:
                results[t_day] = {
                    'ready': False,
                    'trained_days': tr_days,
                    'trained_event_days': tr_ev_days,
                    'event_top': [],
                    'baseline_top': [],
                    'event_racks': [],
                    'shadow_eligible': False,
                    'shadow_event_keys': [],
                    'shadow_event_top': [],
                    'shadow_baseline_top': [],
                }
                continue
            groups_t, ev_keys_t, strict_groups_t, strict_ev_keys_t, shadow_eligible = pf
            event_ranked, base_ranked = _rank_groups(groups_t, w_ev, w_bs)
            if not shadow_eligible or strict_groups_t is None:
                shadow_ev_top: list[int] = []
                shadow_bs_top: list[int] = []
            elif strict_groups_t is groups_t:
                shadow_ev_top = [int(r['rack']) for _, _, r in event_ranked[:12]]
                shadow_bs_top = [int(r['rack']) for _, r in base_ranked[:12]]
            else:
                s_ev_ranked, s_bs_ranked = _rank_groups(strict_groups_t, w_ev, w_bs)
                shadow_ev_top = [int(r['rack']) for _, _, r in s_ev_ranked[:12]]
                shadow_bs_top = [int(r['rack']) for _, r in s_bs_ranked[:12]]

            ready = (tr_days >= STAGE3_MIN_TRAIN_DAYS and tr_ev_days >= STAGE3_MIN_EVENT_DAYS)
            results[t_day] = {
                'ready': ready,
                'trained_days': tr_days,
                'trained_event_days': tr_ev_days,
                'event_keys': ev_keys_t,
                'event_top': [int(r['rack']) for _, _, r in event_ranked[:12]],
                'baseline_top': [int(r['rack']) for _, r in base_ranked[:12]],
                'shadow_eligible': shadow_eligible,
                'shadow_event_keys': strict_ev_keys_t,
                'shadow_event_top': shadow_ev_top,
                'shadow_baseline_top': shadow_bs_top,
                'event_racks': [
                    {
                        'rack': int(r['rack']),
                        'machine': display_machine_name(machine_identity(r.get('machine'))),
                        'score': round(s_ev, 4),
                        'lift_vs_base': round(diff, 4),
                        'row': r,
                    }
                    for s_ev, diff, r in event_ranked[:8]
                ],
                'event_feature_norm': round(math.sqrt(sum(w * w for w in w_ev[STAGE3_BASE_FEATURES:])), 4),
            }
        return results

    def fit_and_rank(self, rows_by_day: dict[str, list[dict]],
                     events: dict[tuple[str, str], dict],
                     target_day: str, input_day: str,
                     stage1: Stage1EventTrendLearner | None) -> dict[str, Any]:
        """target_day - 8 以前の成熟済みペアでオンライン学習し、target_day の台順位を返す。"""
        return self.fit_and_rank_many(rows_by_day, events, [(target_day, input_day)], stage1)[target_day]


# ---------------------------------------------------------------------------
# 統合コンテキスト・PC 側実行エントリ
# ---------------------------------------------------------------------------


class EventLearningContext:
    """event_candidates.build_document へ渡す段階1・2・3の学習結果コンテキスト。"""

    def __init__(self, *, stage1: Stage1EventTrendLearner, stage2: Stage2RuleWeightLearner,
                 stage3_by_store_target: dict[tuple[str, str], dict[str, Any]],
                 ref_day: str, fixable: set[tuple[str, str]] | None = None):
        self.stage1 = stage1
        self.stage2 = stage2
        self.stage3_by_store_target = stage3_by_store_target
        self.ref_day = ref_day
        self.fixable = fixable or set()   # 予測を固定してよい（店, 対象日）


def _load_extended_rows(data_dir: Path, first_day: str, ref_day: str, *,
                        include_archive: bool = True) -> dict[tuple[str, str], list[dict]]:
    """原本DB（読み取り専用）＋任意でアナスロ長期分析JSONから学習用の日別行マップを構築する。"""
    rows_by_sd: dict[tuple[str, str], list[dict]] = defaultdict(list)

    mdb = data_dir / 'database.sqlite3'
    if mdb.is_file():
        db = sqlite3.connect(mdb.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)
        try:
            db.execute('PRAGMA query_only=ON')
            for (payload,) in db.execute('SELECT payload FROM days WHERE day >= ?', (first_day,)):
                try:
                    r = json.loads(payload)
                except ValueError:
                    continue
                if not isinstance(r, dict):
                    continue
                st = r.get('store')
                d = r.get('day')
                if st not in ('nagamachiminami', 'saiwaichou') or not isinstance(d, str) or d < first_day:
                    continue
                if core.is_hidden_machine(st, r.get('machine') or ''):
                    continue
                if isinstance(r.get('graph'), str):
                    r.pop('graph', None)
                for drop in ('graph_image', 'graph_png'):
                    r.pop(drop, None)
                rows_by_sd[(st, d)].append(r)
        finally:
            db.close()

    pdb = data_dir / 'pscube.sqlite3'
    if pdb.is_file():
        db = sqlite3.connect(pdb.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)
        try:
            db.execute('PRAGMA query_only=ON')
            cur = db.execute(
                "SELECT payload FROM records WHERE key NOT LIKE '%\"]' OR substr(key, -12, 10) >= ?",
                (first_day,),
            )
            for (payload,) in cur:
                try:
                    r = json.loads(payload)
                except ValueError:
                    continue
                if not isinstance(r, dict):
                    continue
                if str(r.get('store')) != 'c740601' or str(r.get('rate')) != '20':
                    continue
                d = r.get('day')
                if not isinstance(d, str) or d < first_day:
                    continue
                if isinstance(r.get('graph'), str):
                    r.pop('graph', None)
                elif isinstance(r.get('graph'), dict):
                    try:
                        import daily_learning_archive
                        r['graph'] = daily_learning_archive.start_at_zero(r['graph'])
                    except Exception:  # noqa: BLE001
                        pass
                for drop in ('graph_image', 'graph_png'):
                    r.pop(drop, None)
                rows_by_sd[(PSTATION_STORE, d)].append({**r, 'store': PSTATION_STORE})
        finally:
            db.close()

    if include_archive:
        _add_archive_rows(rows_by_sd, first_day, ref_day)
    return rows_by_sd


def _add_archive_rows(rows_by_sd: dict[tuple[str, str], list[dict]], first_day: str, ref_day: str) -> None:
    # 任意：アナスロ長期分析JSON（幸町・P-STATIONの過去ノーマル履歴、読み取り専用・成熟済み過去日のみ）
    try:
        import daily_learning_archive
        archive_last = shift_day(ref_day, -MATURITY_LAG)
        if first_day <= archive_last:
            for st in ('saiwaichou', PSTATION_STORE):
                if not any(s == st for s, _ in rows_by_sd.keys()):
                    continue
                extra = daily_learning_archive.load(st, first_day, archive_last)
                if not extra:
                    continue
                valid_keys = {
                    (d, int(r['rack']))
                    for (s, d), rs in rows_by_sd.items()
                    if s == st
                    for r in rs
                    if isinstance(r.get('rack'), int) and not isinstance(r.get('rack'), bool)
                    and daily_learning_blind._is_valid_row(r)
                }
                for r in extra:
                    d = r.get('day') or ''
                    rk = r.get('rack')
                    if isinstance(rk, int) and (d, rk) not in valid_keys:
                        rows_by_sd[(st, d)].append(r)
                        valid_keys.add((d, rk))
    except Exception:  # noqa: BLE001 - 分析JSONが無い環境でも原本DBのみで続行
        pass


def fixable_targets(data_dir: Path, rows, targets, stores, now_iso: str) -> set[tuple[str, str]]:
    """答え合わせ用の予測を固定してよい（店, 対象日）（2026-12-23）。

    - 対象日は、いま日次学習が予測する日（23:30から翌日）だけ。その次の日はまだ固定しない。
    - 対象日の前日分がそろった店だけ。判定は日次学習と同じ ready()（直近7日の中央値の9割以上・使える台がある）。
    以前は最初に計算した時点で無条件に固定し、前日分が無い・取り込み途中のデータの予測が残った。
    """
    from daily_learning import prediction_target
    target = prediction_target(datetime.fromisoformat(now_iso))
    if target not in targets:
        return set()
    return {(st, target) for st in stores if day_complete(data_dir, rows, st, shift_day(target, -1))}


def day_complete(data_dir: Path, rows, store: str, day: str) -> bool:
    """その店のその日の分がそろったか（日次学習の ready() と同じ数え方。成績は見ない）。"""
    from daily_learning_runtime import ready, skipped_low_racks
    target, first = shift_day(day, 1), shift_day(day, -7)
    window = [r for r in rows if r.get('store') == store and first <= str(r.get('day') or '') <= day]
    return not ready(window, target, (store,), skipped_low_racks(data_dir, target))


def build_learning_context(rows_by_store_day: dict[tuple[str, str], list[dict]],
                           events: dict[tuple[str, str], dict],
                           target_days: list[str],
                           ref_day: str,
                           *,
                           state_store: EventLearningStore | None = None,
                           stores: tuple[str, ...] = STORES) -> EventLearningContext:
    """読み込み済みデータから段階1・段階2・段階3の学習コンテキストを構築する（純粋・テスト容易）。"""
    stage1 = Stage1EventTrendLearner.fit(rows_by_store_day, events, ref_day, store_cache=state_store)
    rule_outcomes = state_store.load_rule_outcomes(ref_day) if state_store else []
    stage2 = Stage2RuleWeightLearner.fit(rule_outcomes, ref_day)

    stage3_map: dict[tuple[str, str], dict[str, Any]] = {}
    unique_targets = sorted(set(target_days))
    for st in stores:
        st_by_day = {d: rs for (s, d), rs in rows_by_store_day.items() if s == st}
        if not st_by_day:
            continue
        all_days = sorted(st_by_day.keys())
        target_pairs: list[tuple[str, str]] = []
        for target in unique_targets:
            past = [d for d in all_days if d < target]
            if not past:
                continue
            input_day = past[-1]
            if (date.fromisoformat(target) - date.fromisoformat(input_day)).days > 4:
                continue
            target_pairs.append((target, input_day))
        if not target_pairs:
            continue
        model = EventAwareBlindModel(st)
        res_by_t = model.fit_and_rank_many(st_by_day, events, target_pairs, stage1)
        for target, res in res_by_t.items():
            stage3_map[(st, target)] = res

    return EventLearningContext(
        stage1=stage1,
        stage2=stage2,
        stage3_by_store_target=stage3_map,
        ref_day=ref_day,
    )


def update_and_prepare(data_dir: Path, events: dict[tuple[str, str], dict],
                       target_days: list[str], ref_day: str, now_iso: str,
                       *, active_stores: tuple[str, ...] = STORES,
                       include_archive: bool = True,
                       source_rows: list[dict] | None = None) -> tuple[EventLearningContext, EventLearningStore]:
    """成熟済み結果の答え合わせ＋段階1〜3の学習更新をまとめて実行する。

    source_rows：候補を作る側が先に読んだ原本の行。ルールの予測はこの行から作るので、こちらでも前日分がそろって
    いるときだけ固定する（2回の読み込みの間に取り込みが進むことがあるため）。
    """
    first_day = shift_day(ref_day, -LEARNING_LOOKBACK_DAYS)
    active_set = set(active_stores)
    all_rows_by_sd = _load_extended_rows(data_dir, first_day, ref_day, include_archive=False)
    # そろったかは、分析JSONで補う前の原本の行で数える（日次学習と同じ数え方）。
    raw_by_sd = {key: list(rs) for key, rs in all_rows_by_sd.items()}
    fixable = fixable_targets(data_dir, [r for rs in raw_by_sd.values() for r in rs], target_days, active_stores, now_iso)

    @lru_cache(maxsize=None)
    def complete(st: str, day: str) -> bool:
        return day_complete(data_dir, [r for n in range(8) for r in raw_by_sd.get((st, shift_day(day, -n)), ())], st, day)

    if source_rows is not None:
        fixable &= fixable_targets(data_dir, source_rows, target_days, active_stores, now_iso)
    if include_archive:
        _add_archive_rows(all_rows_by_sd, first_day, ref_day)
    # 取り込み中として除外された店舗は、採点・段階1集計・段階3学習のいずれにも途中の行を混ぜない（2026-12-13 点検⑤）。
    rows_by_sd = {(st, d): rs for (st, d), rs in all_rows_by_sd.items() if st in active_set}
    store = EventLearningStore(Path(data_dir) / STATE_DIR / STATE_DB)
    try:
        store.record_mature_outcomes(rows_by_sd, ref_day, now_iso, active_stores=active_stores, complete=complete)
        ctx = build_learning_context(rows_by_sd, events, target_days, ref_day,
                                     state_store=store, stores=active_stores)
        ctx.fixable = fixable
        # 段階3のシャドー予測を初回固定記録（上書き不可）。
        # 当日入力・時刻不明のイベント名だけを根拠とする日は固定せず、暦で成立する日もイベント名を除いた予測を固定する。
        for (st, target), res in ctx.stage3_by_store_target.items():
            if (st, target) not in fixable:
                continue
            shadow_ev_top = res.get('shadow_event_top')
            shadow_bs_top = res.get('shadow_baseline_top')
            if res.get('shadow_eligible', True) and shadow_ev_top and shadow_bs_top:
                store.save_model_prediction(
                    target, st, res.get('shadow_event_keys') or [],
                    {
                        'version': STAGE3_MODEL_VERSION,
                        'trained_days': res['trained_days'],
                        'trained_event_days': res['trained_event_days'],
                        'event_top': shadow_ev_top,
                        'baseline_top': shadow_bs_top,
                        'event_feature_norm': res.get('event_feature_norm', 0.0),
                    },
                    now_iso,
                )
        with store.db:
            store.db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)', ('last_updated', now_iso))
            store.db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)', ('version', VERSION))
        return ctx, store
    except Exception:
        store.close()
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=Path(__file__).with_name('data'))
    parser.add_argument('--no-sync', action='store_true')
    args = parser.parse_args()
    import event_candidates
    # PCアプリの起動中は計算しない・取り込み中の店は飛ばす（2026-12-05。event_candidates.run_manual）。
    result = event_candidates.run_manual(args.data_dir, sync=not args.no_sync)
    if result is not None:
        print(f'イベント学習と候補書き出しが完了しました（対象{result["days"]}日・同期{"済" if result["synced"] else "未"}）')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
