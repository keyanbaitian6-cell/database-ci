# 3店舗 DeepSearch 新規候補の前向き検証の計画（2026-12-03 固定、Gemini）

利用者「１を記録しておいて。」（2026-12-03）。**この計画は、前向き期間（2026-12-04〜）の結果を見る前に固定した。** 規則・物差し・判定の基準を途中で変えない。変えるときは利用者に相談し、変えた日以降を新しい検証として数え直す。

- 本番の採点・翌日候補・日次学習・元データは変えない。共有カレンダーへの参考注記は採点とは独立した表示専用のメモであり、本検証の判定結果が出るまで本番の採点・候補ロジックへ組み込まない。
- 判定のスクリプト：`../outputs/event-deepsearch-forward-20261203/review.py`（合成データ単体試験 `test_review.py` 5件すべて合格。リポジトリ外のため、`review.py` 全文をこの文書の末尾に写した）。
  - 固定時の指紋（sha256）：
    - `review.py` = `d5a0b13fa644a8d432f1cf442e3e5904dbe2c7c67cbe2deae8e33b23f23d141c`
    - `test_review.py` = `8c4e63a49cc3ea4b6de58bbe3daef9e0b858469fbe30ff8491e165d462248c27`
- 前の段階：3店舗（メルヘン長町南・幸町・P-STATION）のイベント別 DeepSearch（`../outputs/event-prediction-deepsearch-20261203/報告.md`、`AI_COLLABORATION.md` 2026-12-03 朝）。
- 進行中の既存前向き検証との棲み分け（重複させない・途中成績を見ない）：
  - `EVENT_RANGE_PLAN_20261112.md`（R1：幸町華の日、R2：長町南4台構成・半列、R3：機種名一致、R4：前回上位3機種、評価 2027-02-15 以降）はそのまま継続。
  - `../outputs/pstation-forward-20261108/PLAN.md`（v1：P-STATION 5の日ゴージャグ3・23日下2桁23、評価 2027-02-07・04-30 以降）はそのまま継続。
  - 本計画は上記に含まれない、今回の探索で新たに見つかった **4つの有望候補（D1〜D4）** のみを対象とする。

## 規則（4つ）

|規則|店舗|対象の日（前日までに決まる）|対象・測り方（物差し）|由来（〜2026-11-11 の探索結果）|
|---|---|---|---|---|
|D1|幸町|5のつく日（5・15・25日）|名前に「ジャグラー」を含む全機種（NFKC正規化）。同じ前向き期間の基準日（5の日・ゾロ目・毎月30日・華の日を除いた日）と比べた、**1日単位の当たり比スコア `ln(実当たり÷直前28日期待当たり)` の差**|長期421日中42回：プラス率 40.3% vs 37.0%（+3.3pt, p=0.0034・合算 p=0.0002）|
|D2|幸町|ゾロ目の日（11日・22日・月日一致）|D1と同じ対象機種・基準日・主指標|長期421日中40回：プラス率 40.2% vs 37.0%（+3.2pt, p=0.0034・合算 p=0.007）|
|D3|P-STATION|イベント名に「スロセレ」を含む日（`updated_at < day`、日本時間）|店全体（全設置台を台番昇順に並べた物理隣接、500G以上 `valid()` のみプラス判定）の **3台以上連続プラス塊の過剰度 `実測塊数 − 厳密期待塊数`**。同じ前向き期間の非スロセレ日との差|過去4回中2回で全台系＋有意な3連塊（10/9 マイV 22/28・p=0.018、10/30 ファンキー 8/8・p=0.005）|
|D4|P-STATION|イベント名に「整列」を含む日（`整列ドリラー取材`・`さぁ整列だ`、`updated_at < day`、日本時間）|対象日の前日（無ければ3日前まで）の機種構成で**設置ちょうど3台の全機種**。`EVENT_RANGE_PLAN` と同一の **同日内対比スコア `ln((対象当たり÷期待) ÷ (対象外当たり÷期待))`**|3回・答え合わせ27箇所で設置3台全台が 4/27（無作為の約4.5倍, p=0.009）|

## 入力と定義

- **台データ**：原本DB（`database.sqlite3`・`pscube.sqlite3`、読み取り専用）を `daily_learning_runtime.load_inputs` で読み込み、`daily_learning.valid()` かつ 500G以上の台を対象とする（設置台数と物理並びの台位置には低稼働台も含める）。
- **イベント（D3・D4、およびD1/D2基準日の華の日除外）**：両DBの `date_events`。D3・D4 は**入力時刻（`updated_at`、日本時間）が対象日より前（前日まで）のものだけ**を使い、当日以降の入力・修正は除外する。
- **期待当たり（D1・D2・D4）**：各機種の直前28日の（BB＋RB）÷ゲーム数（合計5,000G以上のときだけ）に当日ゲーム数を掛けた値。期待当たりが10回未満の日は判定不能として数えるだけ。
- **3連塊の厳密期待値（D3）**：全設置台数 $N$ のうち 500G以上かつプラスの台数 $k$ を無作為配置したときの長さ3以上極大連の超幾何期待値 $E[B_3] = \frac{k(k-1)(k-2)(N-k+1)}{N(N-1)(N-2)}$。全設置台が50台未満または判定可能台が20台未満の日は判定不能。

## 判定（1回だけ）

- **前向きの対象日**：**2026-12-04 〜 2027-03-31**（過去探索・12/3以前の既知データと一切重ならない）。
- **初回の判定**：**2027-04-08 以降に1回だけ** `review.py forward`（それより前はスクリプトが実行を拒む）。途中の成績は見ない。
- **延長（回数不足の規則だけ1回）**：対象日を **2027-06-30** まで延ばし、**2027-07-08 以降に1回だけ** `review.py extended`。延長でも足りなければ「判定できず」で終える。
- **最小回数**：D1・D2・D3 は対象・基準とも各 **5日以上**、D4 は対象 **3日以上**。
- **多重比較補正**：4規則のボンフェローニ補正 **98.75% ブートストラップ区間**（日単位、10,000回、乱数の種 `20261203`）。
- **採用候補の条件**：98.75% 区間の下限が 0 を超え、かつ効果量が以下の基準以上であること（それ以外は不採用）。
  - D1・D2（幸町ジャグラー）：当たり比（`exp(差)`）が **1.02倍以上**
  - D3（P-STATION スロセレ）：非スロセレ日との過剰塊数差が **+1.5塊/日以上**
  - D4（P-STATION 整列取材×設置3台機種）：同日対象外比（`exp(スコア)`）が **1.05倍以上**

## 参考：計画前の既知期間（2026-08-01〜2026-11-07）での動作確認

判定には使わない。スクリプトが動くことの確認（`review.py past`、進行中前向き検証 11/8〜 を完全除外した期間、入力時刻条件なし）。

|規則|結果（動作確認用・判定外）|
|---|---|
|D1|対象10日・基準75日・判定不能0日、比 1.0284倍（98.75%区間 1.0108〜1.0468）|
|D2|対象9日・基準75日・判定不能0日、比 1.0109倍（98.75%区間 0.9908〜1.0379）|
|D3|対象4日・基準40日・判定不能0日、判定保留（回数不足）|
|D4|対象2日・判定不能0日、判定保留（回数不足）|

## 限界

- D1・D2 の主指標は全ゲーム合算の当たり比であり、稼働の極端な差（混雑による打ち切り差）の影響を完全には消せない（ただし過去の5の日・ゾロ目の稼働差は平日比+7〜15%程度）。必要なら評価時に `WEEKEND_SETTING_PLAN_20261116.md` の EM 最尤推定を参考確認として併用する。
- D3 は「3台以上連続プラス塊」という結果の偏りを測るもので、当日発表の対象機種名や設定そのものを直接測るものではない。
- D4 は設置ちょうど3台機種の優位性のみを測るもので、AT・A/BT の機種跨ぎ3台並びそのものは対象外（答え合わせ画像が集まれば `../outputs/pstation-seiretsu-20261202/analyze.py` で別途追跡する）。
- 店が営業方針を変えれば効かなくなる。採用候補となっても、本番の採点・候補や表示にどう活かすかは利用者と改めて決める。

## 付録：review.py の全文（固定時）

ファイルが失われたときの写し。指紋は上のとおり。

```python
"""3店舗 DeepSearch 新規候補の前向き検証（計画：リポジトリの EVENT_DEEPSEARCH_PLAN_20261203.md）。

2026-12-03 に前向き期間（2026-12-04〜）の結果を見る前に固定した。
規則・物差し・判定基準は途中で変えない。変えるときは利用者に相談し、変えた日以降を新しい検証として数え直す。
既存の進行中検証（EVENT_RANGE_PLAN_20261112.md、pstation-forward-20261108）の途中成績とは重ならない新規4規則（D1〜D4）だけを扱う。

使い方（database フォルダで）：
  単体試験（合成データ）：
    .venv/Scripts/python.exe ../../outputs/event-deepsearch-forward-20261203/test_review.py -v
  前向きの判定（2027-04-08 以降に1回だけ）：
    .venv/Scripts/python.exe ../../outputs/event-deepsearch-forward-20261203/review.py forward
  延長の判定（回数不足の規則だけ、2027-07-08 以降に1回だけ）：
    .venv/Scripts/python.exe ../../outputs/event-deepsearch-forward-20261203/review.py extended
  参考（計画前の過去期間 2026-08-01〜2026-11-07 での動作確認。判定には使わない）：
    .venv/Scripts/python.exe ../../outputs/event-deepsearch-forward-20261203/review.py past
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sqlite3
import statistics
import sys
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
JST = timezone(timedelta(hours=9))

# ---- 固定した条件（計画書と同じ） ----
FORWARD = ('2026-12-04', '2027-03-31')        # 前向きの対象日（既存データと重複なし）
FORWARD_REVIEW = '2027-04-08'                 # これより前は forward を実行しない
EXTENDED = ('2026-12-04', '2027-06-30')       # 回数が足りない規則だけ、1回だけ延長
EXTENDED_REVIEW = '2027-07-08'
PAST = ('2026-08-01', '2026-11-07')           # 計画前に見た期間（進行中前向き検証11/8〜を完全除外）
MIN_GAMES = 500
BASE_DAYS = 28
BASE_MIN_GAMES = 5000
MIN_EXP = 10.0
MIN_DAYS = {'D1': 5, 'D2': 5, 'D3': 5, 'D4': 3}
MIN_EFFECT = {
    'D1': math.log(1.02),                     # 幸町 5の日×ジャグラー：当たり比 1.02倍以上
    'D2': math.log(1.02),                     # 幸町 ゾロ目×ジャグラー：当たり比 1.02倍以上
    'D3': 1.5,                                # P-STATION スロセレ：3連プラス塊の過剰度が +1.5塊/日以上
    'D4': math.log(1.05),                     # P-STATION 整列ドリラー×設置3台：同日対象外比 1.05倍以上
}
CONF = 1 - 0.05 / 4                           # 4規則のボンフェローニ補正（98.75%）
BOOT = 10000
SEED = 20261203
STORES = ('saiwaichou', 'pscube:c740601:20')
NAMES = {'saiwaichou': '幸町', 'pscube:c740601:20': 'P-STATION'}
RULES = {
    'D1': '幸町 5のつく日（5・15・25日）→ ジャグラー全機種の当たり比（対通常日）',
    'D2': '幸町 ゾロ目の日（11・22・月日一致）→ ジャグラー全機種の当たり比（対通常日）',
    'D3': 'P-STATION スロセレ → 物理連番3台以上プラス塊の過剰度（対非スロセレ日）',
    'D4': 'P-STATION 整列取材 → 設置ちょうど3台機種の同日当たり比（対対象外機種）',
}


def shift(day: str, n: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


def norm(text: str) -> str:
    return unicodedata.normalize('NFKC', str(text or '')).replace(' ', '').replace('　', '')


def is_juggler(machine: str) -> bool:
    return 'ジャグラー' in norm(machine)


def is_day5(day: str) -> bool:
    return int(day[8:10]) in (5, 15, 25)


def is_zorome(day: str) -> bool:
    m, d = int(day[5:7]), int(day[8:10])
    return d in (11, 22) or m == d


def is_day30(day: str) -> bool:
    return int(day[8:10]) == 30


def entered_before(updated_at, day: str) -> bool:
    if not updated_at:
        return False
    t = datetime.fromisoformat(str(updated_at).replace('Z', '+00:00'))
    if t.tzinfo is None:
        t = t.replace(tzinfo=JST)
    return t.astimezone(JST).date().isoformat() < day


def triple_block_excess(rack_states: list[tuple[int, bool]]) -> tuple[int, float, float]:
    """全設置台（台番昇順）の (rack, is_valid_plus) から、3台以上連続プラス塊数・理論期待値・過剰度を返す。

    超幾何分布による厳密期待値：長さ N の列に k 個のプラスを無作為配置したとき、
    長さ3以上の極大連（塊）の期待個数は k(k-1)(k-2)(N-k+1) / (N(N-1)(N-2))。
    """
    ordered = sorted(rack_states, key=lambda x: x[0])
    n = len(ordered)
    if n < 3:
        return 0, 0.0, 0.0
    flags = [bool(p) for _, p in ordered]
    k = sum(flags)
    blocks = 0
    run = 0
    for f in flags:
        if f:
            run += 1
        else:
            if run >= 3:
                blocks += 1
            run = 0
    if run >= 3:
        blocks += 1
    if k < 3:
        expected = 0.0
    else:
        expected = (k * (k - 1) * (k - 2) * (n - k + 1)) / (n * (n - 1) * (n - 2))
    return blocks, expected, blocks - expected


def load(data_dir: str | Path, last_day: str):
    """読み取り専用で原本DBから対象2店舗の台データ・設置構成・イベントを読む。"""
    sys.path.insert(0, str(Path(data_dir).resolve().parent))
    from daily_learning import outcome, valid
    from daily_learning_names import learning_machine
    from daily_learning_runtime import load_inputs

    rows, _ = load_inputs(data_dir, shift(last_day, 1))
    racks = []
    composition = defaultdict(lambda: defaultdict(int))
    floor_states = defaultdict(dict)  # (store, day) -> {rack: is_valid_plus}

    for r in rows:
        store = r.get('store')
        if store not in STORES:
            continue
        day = r['day']
        machine = learning_machine(store, r['machine'])
        composition[(store, day)][machine] += 1
        rack_no = int(r['rack'])
        ok = valid(r) and r['games'] >= MIN_GAMES
        plus = outcome(r) if ok else None
        floor_states[(store, day)][rack_no] = bool(plus == 1)
        if ok:
            racks.append(dict(
                store=store,
                day=day,
                rack=rack_no,
                machine=machine,
                games=float(r['games']),
                hits=float((r.get('bb') or 0) + (r.get('rb') or 0)),
                plus=plus,
            ))

    events = {}
    for path, query in (
        (Path(data_dir) / 'database.sqlite3', "select value from app_state where state_key='date_events'"),
        (Path(data_dir) / 'pscube.sqlite3', "select value from state where key='date_events'"),
    ):
        db = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
        try:
            row = db.execute(query).fetchone()
        finally:
            db.close()
        for e in json.loads(row[0]) if row else []:
            store = e['store'] if e['store'] in NAMES else f"pscube:{e['store']}:{e.get('rate', '20')}"
            if store not in STORES:
                continue
            key = (store, e['day'])
            if key not in events or str(e.get('updated_at', '')) > str(events[key].get('updated_at', '')):
                events[key] = e

    events = {
        k: dict(name=norm(v['name']), updated_at=v.get('updated_at'))
        for k, v in events.items()
        if v.get('name')
    }
    floor_lists = {k: list(v.items()) for k, v in floor_states.items()}
    return racks, {k: dict(v) for k, v in composition.items()}, floor_lists, events


def with_expected(racks: list[dict]):
    """各機種の直前28日の合算率（5,000G以上）から当日の期待当たりを付与する。"""
    md = defaultdict(lambda: [0.0, 0.0])
    for r in racks:
        x = md[(r['store'], r['machine'], r['day'])]
        x[0] += r['games']
        x[1] += r['hits']
    seqs = defaultdict(list)
    for (s, m, d), v in md.items():
        seqs[(s, m)].append((d, v))
    base = {}
    for (s, m), seq in seqs.items():
        seq.sort()
        for i, (d, _) in enumerate(seq):
            first = shift(d, -BASE_DAYS)
            g = sum(v[0] for dd, v in seq[:i] if dd >= first)
            h = sum(v[1] for dd, v in seq[:i] if dd >= first)
            if g >= BASE_MIN_GAMES and h > 0:
                base[(s, m, d)] = h / g
    index = defaultdict(list)
    for r in racks:
        b = base.get((r['store'], r['machine'], r['day']))
        if b:
            index[(r['store'], r['day'])].append({**r, 'expected': r['games'] * b})
    return index


def previous_composition(composition: dict, store: str, day: str):
    for k in range(1, 4):
        c = composition.get((store, shift(day, -k)))
        if c:
            return c
    return None


def evaluate(racks, composition, floor_lists, events, period, require_entered=True):
    """4規則それぞれの対象日・基準日レコードを組み立てる。"""
    index = with_expected(racks)
    first, last = period
    out = {rule: dict(target=[], control=[]) for rule in RULES}

    # --- D1・D2：幸町 ジャグラー全機種（5の日／ゾロ目 vs 基準日）---
    sai_days = sorted({d for (s, d) in index if s == 'saiwaichou' and first <= d <= last})
    for day in sai_days:
        rows = [r for r in index[('saiwaichou', day)] if is_juggler(r['machine'])]
        hits = sum(r['hits'] for r in rows)
        exp = sum(r['expected'] for r in rows)
        known = [r['plus'] for r in rows if r['plus'] is not None]
        ev = events.get(('saiwaichou', day))
        is_hana_ev = bool(ev and '華の日' in ev['name'])
        d5 = is_day5(day)
        dz = is_zorome(day)
        d30 = is_day30(day) or is_hana_ev
        rec = dict(
            store='saiwaichou',
            day=day,
            racks=len(rows),
            expected=round(exp, 1),
            plus_rate=(sum(known) / len(known)) if known else None,
            avg_games=round(sum(r['games'] for r in rows) / len(rows)) if rows else 0,
            score=math.log(hits / exp) if exp >= MIN_EXP and hits > 0 else None,
        )
        if d5:
            out['D1']['target'].append(rec)
        if dz:
            out['D2']['target'].append(rec)
        if not d5 and not dz and not d30:
            out['D1']['control'].append(rec)
            out['D2']['control'].append(rec)

    # --- D3：P-STATION スロセレ（物理連番3連塊の過剰度 vs 非スロセレ日）---
    pst_days = sorted({d for (s, d) in floor_lists if s == 'pscube:c740601:20' and first <= d <= last})
    for day in pst_days:
        ev = events.get(('pscube:c740601:20', day))
        ev_valid = bool(ev and (not require_entered or entered_before(ev['updated_at'], day)))
        is_slosele = ev_valid and ('スロセレ' in ev['name'])
        states = floor_lists[('pscube:c740601:20', day)]
        valid_rows = [r for r in racks if r['store'] == 'pscube:c740601:20' and r['day'] == day]
        known = [r['plus'] for r in valid_rows if r['plus'] is not None]
        if len(states) < 50 or len(known) < 20:
            score = None
            blocks = 0
            expected = 0.0
        else:
            blocks, expected, excess = triple_block_excess(states)
            score = excess
        rec = dict(
            store='pscube:c740601:20',
            day=day,
            event=ev['name'] if ev else '',
            total_racks=len(states),
            blocks=blocks,
            expected_blocks=round(expected, 2),
            plus_rate=(sum(known) / len(known)) if known else None,
            score=score,
        )
        if is_slosele:
            out['D3']['target'].append(rec)
        else:
            out['D3']['control'].append(rec)

    # --- D4：P-STATION 整列取材（設置ちょうど3台機種 vs 同日対象外機種）---
    for (s, day), ev in sorted(events.items()):
        if s != 'pscube:c740601:20' or not first <= day <= last:
            continue
        if require_entered and not entered_before(ev['updated_at'], day):
            continue
        if '整列' not in ev['name']:
            continue
        comp = previous_composition(composition, s, day)
        targets = {m for m, cnt in comp.items() if cnt == 3} if comp else set()
        if not targets:
            continue
        day_rows = index.get((s, day), [])
        t_rows = [r for r in day_rows if r['machine'] in targets]
        o_rows = [r for r in day_rows if r['machine'] not in targets]
        th, te = sum(r['hits'] for r in t_rows), sum(r['expected'] for r in t_rows)
        oh, oe = sum(r['hits'] for r in o_rows), sum(r['expected'] for r in o_rows)
        tk = [r['plus'] for r in t_rows if r['plus'] is not None]
        ok = [r['plus'] for r in o_rows if r['plus'] is not None]
        rec = dict(
            store=s,
            day=day,
            event=ev['name'],
            targets=sorted(targets),
            target_exp=round(te, 1),
            plus_target=(sum(tk) / len(tk)) if tk else None,
            plus_other=(sum(ok) / len(ok)) if ok else None,
            score=math.log((th / te) / (oh / oe)) if te >= MIN_EXP and oe >= MIN_EXP and th > 0 and oh > 0 else None,
        )
        out['D4']['target'].append(rec)

    return out


def judge(bucket: dict, rule: str, rng=None) -> dict:
    rng = rng or random.Random(SEED)
    t_vals = [r['score'] for r in bucket['target'] if r['score'] is not None]
    c_vals = [r['score'] for r in bucket['control'] if r['score'] is not None]
    is_two_group = rule in ('D1', 'D2', 'D3')
    res = dict(
        rule=rule,
        rule_text=RULES[rule],
        target_days=len(t_vals),
        control_days=len(c_vals) if is_two_group else 0,
        not_measurable=sum(1 for r in bucket['target'] if r['score'] is None),
    )
    if len(t_vals) < MIN_DAYS[rule] or (is_two_group and len(c_vals) < MIN_DAYS[rule]):
        res['verdict'] = '判定保留（回数不足）'
        return res

    if is_two_group:
        est = statistics.mean(t_vals) - statistics.mean(c_vals)
        boots = sorted(
            statistics.mean(rng.choices(t_vals, k=len(t_vals)))
            - statistics.mean(rng.choices(c_vals, k=len(c_vals)))
            for _ in range(BOOT)
        )
    else:
        est = statistics.mean(t_vals)
        boots = sorted(statistics.mean(rng.choices(t_vals, k=len(t_vals))) for _ in range(BOOT))

    lo = boots[int(BOOT * (1 - CONF) / 2)]
    hi = boots[int(BOOT * (1 + CONF) / 2) - 1]
    res['diff'] = round(est, 5)
    res['ci_diff'] = (round(lo, 5), round(hi, 5))
    if rule in ('D1', 'D2', 'D4'):
        res['lift'] = round(math.exp(est), 4)
        res['ci_lift'] = (round(math.exp(lo), 4), round(math.exp(hi), 4))
    else:
        res['excess_diff'] = round(est, 3)
        res['ci_excess_diff'] = (round(lo, 3), round(hi, 3))

    res['verdict'] = '採用候補（差を確認）' if lo > 0 and est >= MIN_EFFECT[rule] else '不採用（差を確認できず）'
    return res


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=('forward', 'extended', 'past'))
    p.add_argument('--data', default='data')
    p.add_argument('--today', default=None, help='試験用。省略時は日本時間の今日')
    a = p.parse_args(argv)
    today = a.today or datetime.now(JST).date().isoformat()
    if a.mode == 'forward' and today < FORWARD_REVIEW:
        raise SystemExit(f'前向きの判定は {FORWARD_REVIEW} 以降に1回だけ（今日 {today}）。途中の成績は見ない。')
    if a.mode == 'extended' and today < EXTENDED_REVIEW:
        raise SystemExit(f'延長の判定は {EXTENDED_REVIEW} 以降に1回だけ（今日 {today}）。')

    period = dict(forward=FORWARD, extended=EXTENDED, past=PAST)[a.mode]
    racks, composition, floor_lists, events = load(a.data, period[1])
    buckets = evaluate(racks, composition, floor_lists, events, period, require_entered=a.mode != 'past')
    verdicts = [judge(buckets[r], r) for r in RULES]
    if a.mode == 'extended':
        first = json.loads((HERE / 'result-forward.json').read_text(encoding='utf-8'))
        held = {v['rule'] for v in first['verdicts'] if v['verdict'].startswith('判定保留')}
        verdicts = [v for v in verdicts if v['rule'] in held]

    result = dict(mode=a.mode, period=period, run_on=today, verdicts=verdicts, records=buckets)
    (HERE / f'result-{a.mode}.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    lines = [f'{a.mode} {period[0]}〜{period[1]}（実行 {today}）']
    for v in verdicts:
        if 'lift' in v:
            extra = f" 比 {v['lift']:.4f}倍（{CONF:.2%}区間 {v['ci_lift'][0]:.4f}〜{v['ci_lift'][1]:.4f}）"
        elif 'excess_diff' in v:
            extra = f" 過剰塊数差 {v['excess_diff']:+.3f}塊/日（{CONF:.2%}区間 {v['ci_excess_diff'][0]:+.3f}〜{v['ci_excess_diff'][1]:+.3f}）"
        else:
            extra = ''
        ctrl = f"・基準{v['control_days']}日" if v['control_days'] else ''
        lines.append(
            f"{v['rule']} {v['rule_text']}：{v['verdict']}　対象{v['target_days']}日{ctrl}・判定不能{v['not_measurable']}日{extra}"
        )
    (HERE / f'result-{a.mode}.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
```
