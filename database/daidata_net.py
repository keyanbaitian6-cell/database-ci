"""台データオンライン（P-STATION）の日別・週間グラフから、推定差枚を求める（2026-12-22 利用者「差枚もちゃんと導き出せるかどうか検討しつつ」）。

グラフの縦軸の数字はホールの設定で出ないが、目盛りの付け方は決まっている（保存済みの実画面と、同じ台・同じ日の
サイトセブンの記録、P’s CUBE の本当の差枚とアナスロのグラフの突き合わせで確かめた）。
- 日別グラフ：アナスロのグラフと同じ規則（anaslo_net.py）。その日の振れの最大が 1000(k-1)〜1000k 枚なら、500(k+1) 枚を 90px。
- 週間グラフ：8日分を足し続けた線。振れの最大を1,000枚単位で切り上げた 1000n 枚を 180px。
日別の線は、週間グラフのその日の区間と同じ点を別の縮尺で描いたもの。2つの縮尺の比 (k+1)/n と、表の「最大持ち玉」
（線の谷から山までは最大持ち玉を超えない）で段 k を絞り、残りはアナスロと同じ段の出やすさ・BB/RB/G数からの
推定（anaslo_net_model.json）で選ぶ。
1つに決められない台は sure=False（画面の「※」）。ジャグラー・ハナハナ以外は確かな台だけ値を付ける。
週間グラフを読めない・日別の線と合わないときは付けない（縮尺の根拠が片方だけになるため）。
"""
from __future__ import annotations

import math

import anaslo_net

METHOD = 'daidata-graph-v1'
HALF = 180.0            # 日別・週間とも、ゼロ線から上下の端まで
WEEK_DAYS = 8
WEEK_WIDTH = 340.0
DAY_WIDTH = 370.0
WEEK_MAX = 60           # 週間の目盛りの候補（1000n 枚）
SIGMA = 0.6             # 1px単位の丸めどうしのずれ
MIN_MATCH = 4
TIME_GAP = 6.0          # 同じ点とみなす時刻のずれ（日別の px。実画面では最大約4px、点の間隔は約25px）
MAX_RMS = 1.6           # 日別と週間の線が同じ曲線と言えるずれ（px）


def valid(value) -> bool:
    """記録に付いた推定差枚の形（PC・Android・閲覧ページ・共有カレンダーで同じ検査）。"""
    return (isinstance(value, dict) and set(value) == {'value', 'sure', 'method'} and type(value['value']) is int
            and abs(value['value']) <= 1000000 and type(value['sure']) is bool and value['method'] == METHOD)


def max_rise(ys) -> float:
    low, best = ys[0], 0.0
    for y in ys:
        low = min(low, y)
        best = max(best, y - low)
    return best


def pair_points(day, week, column):
    """日別の点と、週間グラフのその日の区間の点を時刻で対にする。[(日別の高さ, 週間の高さ)]。"""
    width = WEEK_WIDTH / WEEK_DAYS
    left = column * width
    inside = [((x - left) * DAY_WIDTH / width, y) for x, y in week if left - .05 <= x <= left + width + .05]
    pairs, used = [], set()
    for x, y in day:
        near = min(((abs(wx - x), i) for i, (wx, _) in enumerate(inside)), default=None)
        if near and near[0] <= TIME_GAP and near[1] not in used:
            used.add(near[1])
            pairs.append((y, inside[near[1]][1]))
    return pairs


def _ratio_loglik(pairs, rho):
    """週間の高さ = rho × 日別の高さ + 前日までの合計、としたときの (対数尤度, ずれpx)。"""
    diffs = [w - rho * d for d, w in pairs]
    mean = sum(diffs) / len(diffs)
    rss = sum((v - mean) ** 2 for v in diffs)
    sigma2 = SIGMA ** 2 * (1 + rho * rho) / 2
    return -rss / (2 * sigma2), math.sqrt(rss / len(diffs) / ((1 + rho * rho) / 2))


def estimate(day, week, column, row, machine, model=None):
    """推定差枚 {'value','sure','method'}。付けられなければ None。
    day・week は [(x, ゼロ線からの高さ。上が正)]。row は games・bb・rb・my。"""
    if not day or not week or len(day) < 2:
        return None
    games, bb, rb, my = (row.get(k) for k in ('games', 'bb', 'rb', 'my'))
    if not all(type(v) is int and v >= 0 for v in (games, bb, rb)):
        return None
    pairs = pair_points(day, week, column)
    if len(pairs) < MIN_MATCH:
        return None
    model = model or anaslo_net.load_model()
    ys = [y for _, y in day]
    peak, end, rise = max(abs(y) for y in ys), ys[-1], max_rise(ys)
    week_peak = max(abs(y) for _, y in week)
    normal = anaslo_net.is_normal(machine)
    counts = model['counts'].get(machine)
    features = anaslo_net.features(ys)
    movement = anaslo_net.total_variation(ys)
    scores, best_rms = [], math.inf
    for k in range(1, anaslo_net.MAX_TIER + 1):
        if peak > anaslo_net.upper(k) + 1:
            continue
        ratio = anaslo_net.ratio(k)
        if type(my) is int and (rise - 1) * ratio > my * 1.02:
            continue
        prior = anaslo_net._prob(model, k, features)
        if peak < anaslo_net.lower(k) - 1:
            prior *= math.exp(-(anaslo_net.lower(k) - peak) / anaslo_net.TAU)
        score = math.log(max(prior, 1e-300))
        net = end * ratio
        if counts:
            a, b, c, s = counts
            z = (net - (a * bb + b * rb + c * games)) / max(s * math.sqrt(max(games, 100)), 1.0)
            score -= (anaslo_net.NU + 1) / 2 * math.log(1 + z * z / anaslo_net.NU)
        t0, t1, t2, t3, spread = model['tv']
        if normal and movement > 0 and spread > 0:
            expected = t0 * bb + t1 * rb + t2 * games + t3
            score -= 0.5 * ((math.log(movement * ratio + 50) - expected) / spread) ** 2
        parts = []
        for n in range(1, WEEK_MAX + 1):
            fit, rms = _ratio_loglik(pairs, (k + 1) / n)
            best_rms = min(best_rms, rms)
            floor = HALF * (n - 1) / n
            hidden = max(0.0, floor - week_peak - 1)
            parts.append(fit - hidden / anaslo_net.TAU)
        top = max(parts)
        scores.append((score + top + math.log(sum(math.exp(v - top) for v in parts)), net, k))
    if not scores or best_rms > MAX_RMS:
        return None
    best = max(scores)
    confidence = 1 / sum(math.exp(score - best[0]) for score, _, _ in scores)
    sure = confidence >= anaslo_net.SURE and best[2] <= anaslo_net.SURE_MAX_TIER
    if not sure and not normal:
        return None
    return {'value': int(round(best[1])), 'sure': sure, 'method': METHOD}
