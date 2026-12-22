"""日次学習（盲検モデル）へ渡す台データオンラインのグラフを、サイトセブンと同じ縮尺にそろえる（2026-12-22 利用者の決定）。

盲検モデルは、差枚の無い行ではグラフの終点の高さ（画素）を成績の大きさに使う。サイトセブンはどの台も1px≒52枚だが、
台データオンラインは台ごとに1px＝11.1〜228枚と違い、そのまま渡すと約3倍の高さに見え、台どうしの大きさも比べられない。
- 縮尺は、推定差枚のある台はその段、無い台はグラフの形・最大持ち玉・大当たり回数・G数からいちばんありそうな段。
- プラス／マイナス（正解の符号）は変えない。終点が1px以内で判定不能の台も、判定不能のまま。
- 記録・画面・推定差枚は変えない。モデルへ渡す写しにだけ効く。
"""
from __future__ import annotations

import math

import anaslo_net
import daidata_net

SCALE_FIX = 'daidata-scale-20261222'    # P-STATION の方式の版に付ける
NAME_FIX = 'daidata-names-20261223'     # 同じく、機種名をそろえて候補の枠を作る（daily_learning_runtime.one_name）
# 対象日がこの日までの予測には台データオンラインの行が無く、そろえる前と後で計算が同じ（最初の行は 2026-12-21 の営業日）。
SAME_UNTIL = '2026-12-21'
COMMON = 10000.0 / 192.0                # サイトセブンの1pxの枚数（site777_net.SCALE）
MAX_LOSS = 2.0                          # 1Gで減る枚数の上限（50枚で25G）。段の選びすぎを防ぐ
EDGE = 1.0                              # 盲検モデルが判定不能にする終点の幅（px）


def _number(value):
    return float(value) if type(value) in (int, float) and math.isfinite(value) else None


def _heights(row):
    graph = row.get('graph')
    if not isinstance(graph, dict):
        return None
    zero = _number(graph.get('zero_y'))
    points = graph.get('points')
    if zero is None or not isinstance(points, (list, tuple)) or not points:
        return None
    out = []
    for point in points:
        y = _number(point[1]) if isinstance(point, (list, tuple)) and len(point) >= 2 else None
        if y is None:
            return None
        out.append(zero - y)
    return out


def ratio(row, heights, model=None) -> float:
    """この台のグラフの1pxの枚数。"""
    end, tiers = heights[-1], range(1, anaslo_net.MAX_TIER + 1)
    estimate = row.get('net_estimate')
    if daidata_net.valid(estimate) and abs(end) > EDGE and estimate['value'] * end > 0:
        return min((anaslo_net.ratio(k) for k in tiers), key=lambda q: abs(q - estimate['value'] / end))
    model = model or anaslo_net.load_model()
    games, bb, rb, my = (_number(row.get(k)) for k in ('games', 'bb', 'rb', 'my'))
    games = games or 0.0
    peak, rise = max(abs(y) for y in heights), daidata_net.max_rise(heights)
    features = anaslo_net.features(heights)
    counts = model['counts'].get(row.get('machine'))
    best = None
    for k in tiers:
        q = anaslo_net.ratio(k)
        if peak > anaslo_net.upper(k) + 1:
            continue
        # 線の谷から山までは最大持ち玉を超えない。1Gで減る枚数にも限りがある。
        if best and ((my is not None and (rise - 1) * q > my * 1.02) or -end * q > MAX_LOSS * games):
            continue
        prior = anaslo_net._prob(model, k, features)
        if peak < anaslo_net.lower(k) - 1:
            prior *= math.exp(-(anaslo_net.lower(k) - peak) / anaslo_net.TAU)
        score = math.log(max(prior, 1e-300))
        if counts and bb is not None and rb is not None:
            a, b, c, spread = counts
            z = (end * q - (a * bb + b * rb + c * games)) / max(spread * math.sqrt(max(games, 100.0)), 1.0)
            score -= (anaslo_net.NU + 1) / 2 * math.log(1 + z * z / anaslo_net.NU)
        if best is None or score > best[0]:
            best = (score, q)
    return best[1] if best else anaslo_net.ratio(1)


def learning_row(row, model=None):
    """台データオンラインの行なら、終点・最高の高さをサイトセブンの縮尺にした写し。ほかの行はそのまま返す。"""
    if row.get('source_site') != 'daidata':
        return row
    heights = _heights(row)
    if heights is None:
        return row
    factor = ratio(row, heights, model) / COMMON
    end, peak = heights[-1] * factor, max(heights) * factor
    if abs(heights[-1]) <= EDGE:
        end = max(-EDGE, min(EDGE, end))
    elif abs(end) <= EDGE:
        end = math.copysign(EDGE + 0.01, end)     # 小さなプラス・マイナスを判定不能に変えない
    return {**row, 'graph_measurement': {'baseline_y': 0.0, 'end_y': -end, 'peak_y': -max(peak, end)}}
