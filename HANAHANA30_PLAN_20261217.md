# 毎月30日のハナハナの前向き検証の計画（2026-12-17 固定、Claude）

利用者「両方固定して」（`NEXT_DAY_DEEPSEARCH_20261217.md` の案A）。**結果を見る前に固定した。** 規則・物差し・判定の基準を変えるときは利用者に相談し、変えた日以降を新しい検証として数え直す。本番の採点・翌日候補・日次学習は、判定が済むまで変えない。

## 経緯

- 2026-11-16 の検討（`NEXT_DAY_FABLE_REVIEW_20261116.md`）で、30日はハナハナの稼働（回転数）が幸町（8/30・9/30・10/30：1.59・2.24・2.08倍）だけでなく長町南（9/30・10/30：2.75・2.01倍）でも跳ねると分かった（稼働だけの探索の結果。当たり・差枚は見ていない）。稼働は客の読みの印で、設定の証拠ではない。
- 幸町の「華の日」は、イベントの日の検証（`EVENT_RANGE_PLAN_20261112.md` の R1、イベントの登録が要る）で別に確かめている。この計画は**日付だけで決める別の規則**で、R1 の判定には混ぜない（同じ日が両方に入ることはある）。

## 規則（1つ）

- **毎月30日（2月は無し）、長町南と幸町のハナハナシリーズの台**（機種名に「ハナハナ」を含む。NFKC で半角カナもそろえる）。
- 比べる相手：同じ店・同じ月の、30日以外の日のハナハナの台。

## 物差し

- 台日：その日の回転数 500G 以上、記録が有効なもの（`daily_learning.valid`）。
- **主**：店×月ごとの回のスコア＝log（30日の当たり合計÷回転数合計）− log（比べる日の当たり合計÷回転数合計）。当たり＝BB＋RB。比＝exp（平均）。
- **副**：プラス率の差（30日のプラス率 − 比べる日のプラス率、`daily_learning.outcome`）。
- 測れない回：30日の台が5台未満（取り込みが無い・欠けた）、比べる日が10日未満、30日か比べる日の当たりが50回未満。

## 判定（1回だけ）

- 前向きの対象：**2026-12-30・2027-01-30・03-30・04-30・05-30・06-30**（2店で12回）。判定は **2027-07-08 以降に1回だけ** `review.py forward`（それより前は実行を拒む。2回目も止まる）。途中の成績は見ない。
- 2店まとめ：回のスコアの平均と、回を単位にした両側95%のt区間。
  - **強い**：区間の下限が0を超え、比が1.05倍以上、プラス率の差の平均が0以上 → 30日のハナハナを翌日候補・カレンダーに出す案を利用者に提案。
  - **弱い**：区間の上限が0未満、比が0.95倍以下、プラス率の差が0以下 → 報告だけ（避ける注記には使わない）。
  - それ以外：差を確認できず（今のまま）。
  - 測れた回が8回未満なら「判定保留」。対象を **2027-09-30** まで延ばし（7/30・8/30・9/30 を足す）、**2027-10-08 以降に1回だけ** `review.py extended`。延長でも足りなければ「判定できず」で終える。
- 店舗ごと（参考、判定には使わない）：測れた回が3回以上の店だけ、両側97.5%（2店舗のボンフェローニ）のt区間。

## 見分けられる差と限界

- 2026-12-15 時点のハナハナは長町南 32台（2機種）・幸町 65台（5機種）。1回あたりの当たりは数百回あり、回の中の偶然より、月ごとの店の決め方のばらつきが区間の幅を決める。6か月×2店の12回で、1.05倍程度の差は見分けられないことがある（そのときは「差を確認できず」）。
- 当たりの率は、打たれ方（よく回される日ほど低設定でも回転数が増える）の影響を受けにくいが、ゼロではない。30日は稼働が増える日なので、プラス率の差を副の条件にした。
- BB・RB の率は設定の代わりで、設定そのもの・収支ではない。

## 実行と保存

- スクリプト：リポジトリの外 `../outputs/hanahana30-forward-20261217/review.py`（database フォルダで `.venv/Scripts/python.exe ../../outputs/hanahana30-forward-20261217/review.py forward`）。試験 `test_review.py`（架空データだけ、7件合格）。
- 固定時の SHA-256：review.py `9efd303bbbe4ef56bb3c56c84db62f2b4c47a2f3a1a9a8c844190e1e2e50670b`、test_review.py `fa79253540a0bde54289b348bfc9c65ad2932e189cda702648d77577e0ad4f8b`。
- 実データで確かめたのは、読み込みで台日の件数が出ることだけ（成績は計算していない）。

## 付録：review.py の全文（固定時）

```python
"""毎月30日のハナハナは当たりやすいかの前向き検証（計画：リポジトリの HANAHANA30_PLAN_20261217.md）。

2026-12-17 に結果を見る前に固定した（利用者「両方固定して」）。規則・物差し・判定の基準を変えるときは、
計画書と同じく利用者に相談し、変えた日以降を新しい検証として数え直す（この版の判定には混ぜない）。

使い方（database フォルダで）：
  前向きの判定（2027-07-08 以降に1回だけ）：
    .venv/Scripts/python.exe ../../outputs/hanahana30-forward-20261217/review.py forward
  延長（前向きで判定保留のときだけ。2027-10-08 以降に1回だけ）：
    .venv/Scripts/python.exe ../../outputs/hanahana30-forward-20261217/review.py extended
結果は同じフォルダの result-<mode>.json と result-<mode>.txt。2回目は止まる。
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
JST = timezone(timedelta(hours=9))

# ---- 固定した条件（計画書と同じ） ----
PERIODS = {
    'forward': (('2026-12-30', '2027-06-30'), '2027-07-08'),    # 判定（12/30・1/30・3/30・4/30・5/30・6/30）
    'extended': (('2026-12-30', '2027-09-30'), '2027-10-08'),   # 前向きで判定保留のときだけ（7/30・8/30・9/30 を足す）
}
TARGET_DAY = 30          # 毎月30日（2月は無し）
MIN_GAMES = 500          # 台日の下限（当たり・プラス率とも）
MIN_RACKS = 5            # 30日に数える台の下限（店ごと）
MIN_HITS = 50            # 30日・比べる日のそれぞれの当たりの下限
MIN_COMPARE_DAYS = 10    # 比べる日（同じ店・同じ月の30日以外）の下限
MIN_EPISODES = 8         # 2店まとめの判定に要る回（店×月）
MIN_STORE_EPISODES = 3   # 店舗ごと（参考）に要る回
LIFT_UP, LIFT_DOWN = 1.05, 0.95
STORES = ('nagamachiminami', 'saiwaichou')
NAMES = {'nagamachiminami': '長町南', 'saiwaichou': '幸町'}


def shift(day, n):
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


def is_hanahana(machine):
    return 'ハナハナ' in unicodedata.normalize('NFKC', str(machine or ''))


# ---- t分布（scipy を使わない。new-machine-forward-20261116/review.py と同じ） ----
def _t_cdf(x, df):
    if x == 0:
        return .5
    # 正則化不完全ベータ関数を数値積分で（df が小さくても足りる精度）
    t = df / (df + x * x)
    a, b = df / 2, .5
    ln_beta = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
    n = 4000
    # u^(a-1) (1-u)^(b-1) を 0..t で積分。u = t*v^2 と置いて端の発散を消す（b=.5 側は u→1 で t<1 なので有限）
    total = 0.
    for i in range(n + 1):
        v = i / n
        u = t * v * v
        f = 2 * t * v * math.exp((a - 1) * math.log(u) + (b - 1) * math.log1p(-u)) if 0 < u < 1 else 0.
        total += f * (1 if i in (0, n) else 4 if i % 2 else 2)
    ib = total / (3 * n) / math.exp(ln_beta)
    return 1 - ib / 2 if x > 0 else ib / 2


def t_quantile(p, df):
    lo, hi = 0., 50.
    for _ in range(60):
        mid = (lo + hi) / 2
        if _t_cdf(mid, df) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def t_interval(values, conf):
    n = len(values)
    m = statistics.mean(values)
    if n < 2:
        return m, None, None
    se = statistics.stdev(values) / math.sqrt(n)
    q = t_quantile(1 - (1 - conf) / 2, n - 1)
    return m, m - q * se, m + q * se




# ---- データ ----
def load(data_dir, last_day):
    sys.path.insert(0, str(Path(data_dir).resolve().parent))
    from daily_learning import outcome, valid
    from daily_learning_names import learning_machine
    from daily_learning_runtime import load_inputs
    rows, _ = load_inputs(data_dir, shift(last_day, 1))
    out = []
    for r in rows:
        if r['store'] not in STORES or r['day'] > last_day:
            continue
        machine = learning_machine(r['store'], r['machine'])
        if not is_hanahana(machine) or not valid(r) or float(r['games']) < MIN_GAMES:
            continue
        out.append(dict(store=r['store'], day=r['day'], machine=machine, rack=str(r.get('rack')),
                        games=float(r['games']), hits=float((r.get('bb') or 0) + (r.get('rb') or 0)),
                        plus=outcome(r)))
    return out


def summarize(rows):
    games = sum(r['games'] for r in rows)
    hits = sum(r['hits'] for r in rows)
    plus = [r['plus'] for r in rows if r['plus'] is not None]
    return dict(racks=len(rows), games=games, hits=hits,
                plus_rate=(sum(1 for p in plus if p) / len(plus)) if plus else None)


def target_days(period):
    first, last = period
    y, m = int(first[:4]), int(first[5:7])
    out = []
    while True:
        try:
            d = date(y, m, TARGET_DAY).isoformat()
        except ValueError:
            d = None
        if d and first <= d <= last:
            out.append(d)
        if f'{y:04d}-{m:02d}' >= last[:7]:
            return out
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def evaluate(rows, period):
    by = defaultdict(list)
    for r in rows:
        by[(r['store'], r['day'])].append(r)
    records = []
    for store in STORES:
        for day in target_days(period):
            month = day[:7]
            target = summarize(by.get((store, day), []))
            compare_days = sorted({d for (s, d) in by if s == store and d[:7] == month and d != day})
            compare = summarize([r for d in compare_days for r in by[(store, d)]])
            rec = dict(store=store, day=day, target=target, compare=compare, compare_days=len(compare_days))
            reason = None
            if target['racks'] < MIN_RACKS:
                reason = '30日の台が足りない（取り込みが無い・欠けた）'
            elif len(compare_days) < MIN_COMPARE_DAYS:
                reason = '比べる日が足りない'
            elif target['hits'] < MIN_HITS or compare['hits'] < MIN_HITS:
                reason = '当たりが足りない'
            if reason:
                rec['not_measurable'] = reason
            else:
                rec['score'] = (math.log(target['hits'] / target['games'])
                                - math.log(compare['hits'] / compare['games']))
                if target['plus_rate'] is not None and compare['plus_rate'] is not None:
                    rec['plus_gap'] = target['plus_rate'] - compare['plus_rate']
            records.append(rec)
    return records


def summary(scored, conf):
    m, lo, hi = t_interval([r['score'] for r in scored], conf)
    gaps = [r['plus_gap'] for r in scored if 'plus_gap' in r]
    out = dict(measurable=len(scored), lift=math.exp(m),
               plus_shape=statistics.mean(gaps) if gaps else None)
    if lo is not None:
        out['ci'] = (math.exp(lo), math.exp(hi))
    return out, lo, hi


def judge(records):
    scored = [r for r in records if 'score' in r]
    v = dict(measurable=len(scored), not_measurable=len(records) - len(scored), stores_reference={})
    if len(scored) < MIN_EPISODES:
        v['verdict'] = f'判定保留（測れた回 {len(scored)} < {MIN_EPISODES}）'
    else:
        s, lo, hi = summary(scored, .95)
        v.update(s)
        ps = s['plus_shape']
        if lo > 0 and s['lift'] >= LIFT_UP and (ps is None or ps >= 0):
            v['verdict'] = '強い（30日のハナハナを候補に出す案を利用者に提案）'
        elif hi < 0 and s['lift'] <= LIFT_DOWN and (ps is None or ps <= 0):
            v['verdict'] = '弱い（参考。避ける注記には使わず報告だけ）'
        else:
            v['verdict'] = '差を確認できず'
    for store in STORES:
        own = [r for r in scored if r['store'] == store]
        item = dict(measurable=len(own))
        if len(own) >= MIN_STORE_EPISODES:
            s, _, _ = summary(own, .975)   # 2店舗のボンフェローニ
            item.update(s)
        v['stores_reference'][store] = item
    return v


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=('forward', 'extended'))
    p.add_argument('--data', default='data')
    p.add_argument('--today', default=None, help='試験用。省略時は日本時間の今日')
    a = p.parse_args(argv)
    today = a.today or datetime.now(JST).date().isoformat()
    period, opens = PERIODS[a.mode]
    if today < opens:
        raise SystemExit(f'{a.mode} は {opens} 以降に1回だけ（今日 {today}）。途中の成績は見ない。')
    out_json = HERE / f'result-{a.mode}.json'
    if out_json.exists():
        raise SystemExit(f'{out_json.name} があります。判定は1回だけ。')
    if a.mode == 'extended':
        first = json.loads((HERE / 'result-forward.json').read_text(encoding='utf-8'))
        if not first['verdict']['verdict'].startswith('判定保留'):
            raise SystemExit('延長は、前向きの判定が「判定保留」のときだけ。')
    rows = load(a.data, period[1])
    rec = evaluate(rows, period)
    verdict = judge(rec)
    result = dict(mode=a.mode, period=period, run_on=today, verdict=verdict, records=rec)
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    v = verdict
    lines = [f'{a.mode} 対象 {period[0]}〜{period[1]} の毎月30日（実行 {today}）',
             f"2店まとめ：{v['verdict']}　{v['measurable']}回（判定不能 {v['not_measurable']}回）"
             + (f"　比 {v['lift']:.3f}倍" + (f"（95%区間 {v['ci'][0]:.3f}〜{v['ci'][1]:.3f}）" if 'ci' in v else '')
                + f"　プラス率の差 {v['plus_shape'] if v['plus_shape'] is None else round(v['plus_shape'], 4)}"
                if 'lift' in v else '')]
    for s, item in v['stores_reference'].items():
        extra = (f"　比 {item['lift']:.3f}倍" + (f"（97.5%区間 {item['ci'][0]:.3f}〜{item['ci'][1]:.3f}）" if 'ci' in item else '')
                 if 'lift' in item else '　回数不足')
        lines.append(f"  参考 {NAMES[s]}：{item['measurable']}回{extra}")
    (HERE / f'result-{a.mode}.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
```
