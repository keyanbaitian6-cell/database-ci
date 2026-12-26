"""SAOの当り履歴（時刻・スタート・出玉・種別）と、履歴だけから描く推定グラフ（2026-12-26 利用者の依頼）。

12/25 からベガス名掛丁のサイトがスランプグラフを出さなくなった。台のページの「当り履歴」の表（一覧表示）には、当りごとの
時刻・スタート・出玉・種別（大当／確変）が全部あるので、利用者の決めた数え方で線を引く。

- 通常時は回転ぶん減り、当りの出玉はそのまま足す。「確変」の当りまでの回転では減らさない。
- 履歴はサイトの数字と突き合わせ、当りの回数・総回転数・累計出玉数のどれかが合わなければ使わない（rows_from_page）。
- 推定した線から出した最大持ち玉が、サイトの最大持ち玉と合わない台は、線も差玉も出さない（estimate）。
- 線の形は今までのグラフと同じ：30分ごとの点を結ぶ。横軸・縦軸の作りもサイトのグラフにそろえる。
- 保存するのは履歴（wins）だけ。推定は書き出すたびに計算するので、率を直せば過去の日も直る（sao.export_document）。
"""
from __future__ import annotations

import re
from datetime import date

METHOD = 'sao-history-v1'
STEPS = (1000,) + tuple(range(2000, 20001, 2000)) + tuple(range(40000, 400001, 20000))
# 250玉で回る回転数。グラフの残っている名掛丁の 12/23・12/24 の12台日で、履歴の線と本物の差玉を比べた
# （18.7回転：差玉のずれは平均的に約820玉、18.0回転：約1,420玉。台ごとの実際は 16.9〜19.3回転）。
SPINS_PER_250 = 18.7
SPINS_RANGE = (16.8, 19.5)      # 差玉の幅に使う
HOLD_GAP = 1500                 # 最大持ち玉のずれを許す分（12台日では最大190玉、12/25 の6台では最大530玉）
# サイトのグラフの横軸：0〜370 が 7:42〜24:12 で、点は 9:00 から30分ごと、23:30 のあとは右端（12台日の点と履歴で確認）。
AXIS_START, AXIS_MINUTES, WIDTH = 462.5, 990.0, 370.0
SAMPLES = tuple(range(9 * 60, 23 * 60 + 31, 30))
OPEN = 8 * 60
ZERO_Y, HALF = 200.5, 180.0
SPINS_PER_MINUTE = 6.0          # 最後の当りのあと、回し終わるまでの時間の見当
KINDS = {'大当': 0, '確変': 1}


def _number(text):
    text = str(text).strip().replace(',', '')
    return int(text) if re.fullmatch(r'\d{1,7}', text) else None


def _minutes(text):
    found = re.fullmatch(r'(\d{1,2}):(\d{2})', str(text).strip())
    if not found or int(found[1]) > 29 or int(found[2]) > 59:
        return None
    minutes = int(found[1]) * 60 + int(found[2])
    return minutes + 24 * 60 if minutes < 6 * 60 else minutes


def rows_from_page(found, day, *, hits, total, last, exact=True):
    """ページの当り履歴 → [[時刻（分）, スタート, 出玉, 確変なら1], …]。読めない・数が合わないときは ValueError。
    exact：総回転数が全部の回転の合計の店（名掛丁）。幸町の総回転数は確変中の回転の一部を数えないので、間に入るかを見る。"""
    if not isinstance(found, dict) or not isinstance(found.get('rows'), list):
        raise ValueError('当り履歴の表を読めません。')
    d = date.fromisoformat(day)
    if not str(found.get('day') or '').strip().startswith(f'{d:%Y/%m/%d}'):
        raise ValueError('当り履歴の日付が、取り込む日と違います。')
    rows = []
    for number, cells in enumerate(found['rows'], 1):
        if not isinstance(cells, list) or len(cells) != 5 or _number(cells[0]) != number:
            raise ValueError('当り履歴の表の並びが違います。')
        row = [_minutes(cells[1]), _number(cells[2]), _number(cells[3]), KINDS.get(str(cells[4]).strip())]
        if None in row or (rows and row[0] < rows[-1][0]):
            raise ValueError(f'当り履歴の{number}回目を読めません。')
        rows.append(row)
    if len(rows) != hits:
        raise ValueError(f'当り履歴（{len(rows)}回）が、大当りの回数（{hits}回）と合いません。')
    spun = sum(r[1] for r in rows) + last
    if not (spun if exact else normal_starts(rows, last)) <= total <= spun:
        raise ValueError('当り履歴の回転数の合計が、総回転数と合いません。')
    paid = _number(found.get('paid'))
    if paid is not None and paid != sum(r[2] for r in rows):
        raise ValueError('当り履歴の出玉の合計が、累計出玉数と合いません。')
    return rows


def normal_starts(wins, last):
    """通常時の回転数（確変の当りまでの回転を除く）。"""
    return sum(start for _, start, _, sure in wins if not sure) + last


def _curve(wins, last, spins):
    """(時刻, 差玉) の折れ線と、線から出した最大持ち玉（谷からの上がり幅）。"""
    use, value, low, hold = 250 / spins, 0.0, 0.0, 0.0
    line = [(min(OPEN, wins[0][0]) if wins else OPEN, 0.0)]
    for at, start, paid, sure in wins:
        value -= 0 if sure else start * use
        line.append((at, value))
        low = min(low, value)
        value += paid
        line.append((at, value))
        hold = max(hold, value - low)
    if last:
        line.append((line[-1][0] + last / SPINS_PER_MINUTE, value - last * use))
    return line, hold


def _at(line, minute):
    before = line[0]
    for point in line:
        if point[0] > minute:
            span = point[0] - before[0]
            return before[1] + (point[1] - before[1]) * (minute - before[0]) / span if minute > before[0] and span else before[1]
        before = point
    return before[1]


def estimate(row):
    """履歴のある台 → {'graph', 'net', 'hold'}。履歴が無い・最大持ち玉と合わないときは None。"""
    wins, last, hold = row.get('wins'), row.get('last_start'), row.get('max_hold')
    if wins is None or last is None or hold is None or not (wins or last):
        return None
    line, reached = _curve(wins, last, SPINS_PER_250)
    lower, upper = (_curve(wins, last, spins) for spins in SPINS_RANGE)
    if not lower[1] - HOLD_GAP <= hold <= upper[1] + HOLD_GAP:
        return None
    end = line[-1][1]
    points = [(0.0, 0.0)] + [((m - AXIS_START) * WIDTH / AXIS_MINUTES, _at(line, m)) for m in SAMPLES] + [(WIDTH, end)]
    peak = max(abs(v) for _, v in points)
    top = next((s for s in STEPS if peak <= s), peak)
    return {'graph': {'zero_y': ZERO_Y, 'points': [[round(x, 1), round(ZERO_Y - v * HALF / top, 1)] for x, v in points]},
            'net': {'value': int(round(end, -1)), 'low': int(round(lower[0][-1][1], -1)), 'high': int(round(upper[0][-1][1], -1)),
                    'method': METHOD},
            'hold': int(round(reached, -1))}
