# 長町南：木→金の翌日候補の上乗せは、水→木より大きいか（前向き検証の計画、2026-12-18 固定、Claude）

利用者「前向きの検証の計画を固定して」（2026-12-18）。**この計画は、対象の週（2026-12-23 以降）の結果を見る前に固定した。** 規則・物差し・判定の基準を途中で変えない。変えるときは利用者に相談し、変えた理由と日付をここに足す。

- 本番の候補・採点・画面・元データは変えない。確かめられても、何をどの画面に出すかは判定のあとで利用者と決める（出す画面は決まりどおりそのとき確かめる）。
- 前の段階（探索）：`AI_COLLABORATION.md` 2026-12-18 朝「長町南：水→木・木→金の翌日候補の的中率」。2026-09-23〜12-17 の25日で、的中率の差は確かめられなかった（日を単位にした並べ替え検定 p≈0.33）。ただ、同じ週の水→木と木→金を組にすると、候補10台以上の12週のうち10週で木→金の上乗せが大きかった（符号検定 両側 p=0.039。データを見たあとに選んだ検定で、6通り以上比べた中の1つ）。Codex（Astra）の独立集計とも件数が一致（`2d5b165`）。

## 問い（片側）

長町南で、**木曜に選んだ候補の金曜の上乗せ**は、**同じ週の水曜に選んだ候補の木曜の上乗せ**より大きいか。

## 物差し

- 候補：アプリと同じ `core.day_candidates`（選ぶ日 D までの記録だけで選ぶ。判定のときの PC のコードで作り直す。当時保存された候補ではない）。
- 的中：翌日 D+1 の、同じ機種・同じ台番号の合計点（`core.scored_rows` の採点）が60点以上（閲覧ページの答え合わせ `answerCheckThreshold` と同じ）。採点できない台（500G以下・異常値など）は数えない。
- 候補以外：D と D+1 の両方に記録があり、候補に入らなかった台（隠す機種は除く）。
- **上乗せ**＝候補の的中率 − 候補以外の的中率（同じ日）。
- **週の差**＝（木→金の上乗せ）−（水→木の上乗せ）。
- 使える日：候補・候補以外とも、採点できた台が10台以上。週は、水→木と木→金の両方が使えるときだけ使う。

## 対象の週

- 選ぶ水曜が **2026-12-23〜2027-07-28** の週。水・木・金のどれかが **2026-12-29〜2027-01-03** にかかる週（12/30 の週）は年末年始なので使わない。
- 使える週を古い順に数え、**最初の20週**だけを使う（最短で 2027-05-12 の週＝金曜 5/14 でそろう）。

## 判定（1回だけ）

- **主**：20週のうち、週の差が0の週を除いた n 週で、木→金が上の週の数 k の**片側の符号検定**（でたらめなら上と下が半々）。**p<0.05、かつ週の差の平均が正**なら「木→金の上乗せが大きいと確かめられた」。そうでなければ「差は確かめられない」。20週・同点なしなら k≥15 が必要（p=0.021）。木→金が上になる週が本当に8割なら、見分けられる確率は約80%。
- 参考（判定には使わない）：週の差の平均と95%区間（t、自由度19）、週ごとの候補・候補以外の的中数。
- 使える週が20週に届かなければ「判定保留」。期間の延長はしない。

## 時期と実行

- 判定は **2027-05-24 以降**、かつ **20週目の金曜の7日後以降**に1回だけ。20週そろわないときは、**2027-08-06 以降**に1回流して「判定保留」を記録する。途中の成績は見ない（週ごとの結果を数えない・開かない）。
- 実行：`python -X utf8 review.py forward <database/data/database.sqlite3>`（`../outputs/nagamachi-weekday-forward-20261218/`。期日の前・2回目は実行を拒む。結果は `result-forward.json`）。試験 `test_review.py` 6件。
- データサイトが止まったら `DATA_END_RULE_20261217.md` に従う：利用者がデータの終わりを確かめたら、`--data-end <最後に取り込めた日>` を付け、その7日後以降に1回だけ流す（20週に届かなければ判定保留）。
- **差枚・グラフが消えたら**（`DATA_END_RULE_20261217.md` 追記の広告宣伝ガイドライン第4版の件）：合計点はグラフ・差枚から出す項目を含むので、物差しが変わる。利用者が「消えた」と確かめたら、消えた日の前の日をデータの終わりとして `--data-end` で扱う（物差しを入れ替えない）。
- 判定のとき、`core.day_candidates`・`core.score` がこの計画を固定したとき（`fb34219`）から変わっていれば、そのことを結果に書く（候補の選び方が変わると、比べているものが変わるため）。

## 注意

- 長町南は毎日イベントがあるので、確かめられても「曜日のせい」か「木・金のイベントの組み方のせい」かは分けられない。
- 期間は、日次学習の判定（初回 2027-03-11）・イベントの日の範囲（〜2027-02-07）などの「現行」側の期間と重なる。この計画の判定のときも、それらの判定の条件は変えない。

## 固定時の指紋（sha256）

- `review.py` = `1914a24c0b6c106a571659ef7315ad9355f79c4357d83833068ac2b4d95e2873`
- `test_review.py` = `8d07546022d28f37a24310b649432a00e575f2f316226c973cacf5606e21cc7d`

## review.py の全文（リポジトリの外に置くので、ここに写す）

```python
"""長町南：木→金の翌日候補の上乗せは水→木より大きいか（前向き検証、2026-12-18 固定、Claude）。

計画：database-main/NAGAMACHI_WEEKDAY_PLAN_20261218.md。判定は1回だけ。途中の成績は見ない。
使い方：python -X utf8 review.py forward <database.sqlite3> [--data-end YYYY-MM-DD]
"""
import argparse, json, math, sqlite3, sys, tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = Path(r'C:\Users\keyan\Documents\Codex\2026-09-24\a\work\database-main\database')
LOC = 'nagamachiminami'
FIRST_WED = date(2026, 12, 23)
LAST_WED = date(2027, 7, 28)
SKIP = (date(2026, 12, 29), date(2027, 1, 3))  # 年末年始：水・木・金のどれかがこの間なら使わない
NEEDED = 20           # 有効な週の数
EARLIEST = date(2027, 5, 24)  # 20週がそろう最短（2027-05-14 の金曜）の10日後
MIN_SCORED = 10       # 候補・候補以外とも、採点できた台がこの数以上の日だけ使う
ALPHA = 0.05
RESULT = HERE / 'result-forward.json'


def weeks():
    """対象の週（水曜の日付）。年末年始にかかる週は除く。"""
    out, w = [], FIRST_WED
    while w <= LAST_WED:
        if not (SKIP[0] <= w + timedelta(days=2) and w <= SKIP[1]):
            out.append(w)
        w += timedelta(days=7)
    return out


def sign_p(k, n):
    """片側の符号検定：n 週のうち k 週以上で木→金が上になる確率（でたらめなら）。"""
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n if n else 1.0


def decide(diffs):
    """diffs：週ごとの（木→金の上乗せ − 水→木の上乗せ）。最初の NEEDED 週だけを使う。"""
    used = diffs[:NEEDED]
    if len(used) < NEEDED:
        return dict(verdict='判定保留（有効な週が足りない）', weeks=len(used))
    nonzero = [d for d in used if d != 0]
    k, n = sum(d > 0 for d in nonzero), len(nonzero)
    p = sign_p(k, n)
    m = sum(used) / len(used)
    sd = math.sqrt(sum((d - m) ** 2 for d in used) / (len(used) - 1))
    t975 = 2.093  # 自由度19
    ok = p < ALPHA and m > 0
    return dict(verdict='木→金の上乗せが大きいと確かめられた' if ok else '差は確かめられない',
                weeks=len(used), ties=len(used) - n, k=k, n=n, p_one_sided=p,
                mean_diff=m, ci95=(m - t975 * sd / math.sqrt(len(used)), m + t975 * sd / math.sqrt(len(used))))


def jst_today():
    return datetime.now(timezone(timedelta(hours=9))).date()


def gate(today, data_end=None, last_friday=None):
    """実行してよいか。だめなら理由を返す。"""
    if RESULT.exists():
        return '判定は済んでいます（2回目は流しません）'
    if data_end is not None:
        return None if today >= data_end + timedelta(days=7) else f'データの終わり {data_end} の7日後まで待ってください'
    if today < EARLIEST:
        return f'{EARLIEST} より前は実行できません'
    if last_friday is not None and today < last_friday + timedelta(days=7):
        return f'20週目の金曜 {last_friday} の7日後まで待ってください'
    return None


def uplift(store, core, plus_outcome, d):
    """選ぶ日 d の候補の、翌日の的中率（60点以上）の上乗せ。使えない日は None。"""
    nxt = (date.fromisoformat(d) + timedelta(days=1)).isoformat()
    cands = {(c['row']['machine'], int(c['row']['rack'])) for c in core.day_candidates(store, d, LOC)}
    today = {(r['machine'], int(r['rack'])) for r in store.rows(d, None, LOC)
             if not core.is_hidden_machine(LOC, r['machine'])}
    c, o = [], []
    for m in sorted({k[0] for k in today}):
        for r in core.scored_rows(store, nxt, m, LOC):
            key = (m, int(r['rack']))
            t = r['score']['total']
            if key in today and t is not None:
                (c if key in cands else o).append(int(t >= 60))
    if len(c) < MIN_SCORED or len(o) < MIN_SCORED:
        return None
    return dict(cand=(sum(c), len(c)), other=(sum(o), len(o)), uplift=sum(c) / len(c) - sum(o) / len(o))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['forward'])
    ap.add_argument('db', type=Path)
    ap.add_argument('--data-end', type=date.fromisoformat, help='利用者がデータの終わりを確かめた日（DATA_END_RULE）')
    a = ap.parse_args(argv)
    today = jst_today()
    why = gate(today, a.data_end)
    if why:
        sys.exit(why)
    sys.path.insert(0, str(CORE))
    import core
    from backtest_candidates import plus_outcome
    tmp = Path(tempfile.mkdtemp()) / 'copy.sqlite3'
    with sqlite3.connect(a.db.resolve().as_uri() + '?mode=ro', uri=True) as s, sqlite3.connect(tmp) as t:
        s.backup(t)
    store = core.Store(tmp, recording=False)
    end = a.data_end or today - timedelta(days=7)
    rows, diffs = [], []
    for w in weeks():
        fri = w + timedelta(days=2)
        if fri > end or len(diffs) >= NEEDED:
            break
        wed = uplift(store, core, plus_outcome, w.isoformat())
        thu = uplift(store, core, plus_outcome, (w + timedelta(days=1)).isoformat())
        ok = wed is not None and thu is not None
        rows.append(dict(week=w.isoformat(), wed_thu=wed, thu_fri=thu, used=ok))
        if ok:
            diffs.append(thu['uplift'] - wed['uplift'])
    if a.data_end is None and len(diffs) < NEEDED and today < LAST_WED + timedelta(days=9):
        sys.exit(f'有効な週はまだ {len(diffs)} 週です（{NEEDED} 週そろうか、{LAST_WED + timedelta(days=9)} 以降に流してください）')
    if a.data_end is None and len(diffs) >= NEEDED:
        last_fri = date.fromisoformat([r for r in rows if r['used']][NEEDED - 1]['week']) + timedelta(days=2)
        why = gate(today, None, last_fri)
        if why:
            sys.exit(why)
    result = dict(decide(diffs), run_at=str(today), data_end=str(a.data_end) if a.data_end else None, rows=rows)
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'rows'}, ensure_ascii=False, indent=1))
    store.db.close()


if __name__ == '__main__':
    main()
```

## test_review.py の全文

```python
import unittest
from datetime import date
import review


class ReviewTest(unittest.TestCase):
    def test_weeks_skip_new_year(self):
        w = review.weeks()
        self.assertEqual(w[0], date(2026, 12, 23))
        self.assertNotIn(date(2026, 12, 30), w)
        self.assertEqual(w[1], date(2027, 1, 6))
        self.assertEqual(w[review.NEEDED - 1], date(2027, 5, 12))  # 20週目の金曜は 5/14

    def test_threshold_is_15_of_20(self):
        self.assertLess(review.sign_p(15, 20), 0.05)
        self.assertGreater(review.sign_p(14, 20), 0.05)

    def test_decide_needs_20(self):
        self.assertTrue(review.decide([1.0] * 19)['verdict'].startswith('判定保留'))

    def test_decide_positive(self):
        r = review.decide([0.05] * 15 + [-0.01] * 5)
        self.assertEqual(r['k'], 15)
        self.assertTrue(r['verdict'].startswith('木→金'))

    def test_decide_uses_first_20_and_ties(self):
        r = review.decide([0.0] * 6 + [0.05] * 14 + [0.1] * 5)
        self.assertEqual((r['n'], r['ties'], r['k']), (14, 6, 14))
        self.assertTrue(r['verdict'].startswith('木→金'))
        self.assertTrue(review.decide([0.05] * 14 + [-0.05] * 6)['verdict'].startswith('差は'))

    def test_gate(self):
        self.assertIsNotNone(review.gate(date(2027, 5, 23)))
        self.assertIsNone(review.gate(date(2027, 5, 24)))
        self.assertIsNotNone(review.gate(date(2027, 5, 24), last_friday=date(2027, 5, 21)))
        self.assertIsNotNone(review.gate(date(2027, 2, 10), data_end=date(2027, 2, 5)))
        self.assertIsNone(review.gate(date(2027, 2, 12), data_end=date(2027, 2, 5)))


if __name__ == '__main__':
    unittest.main()
```
