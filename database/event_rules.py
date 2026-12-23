"""イベント名・機種の拾い方・隣の台の規則（イベント別の注目候補と、イベント学習で共通）。

2026-12-23：候補側（event_candidates）と学習側（event_learning）が別々に持っていて、12/17の機種の拾い方の直しが
学習側に入らず、同じイベントも表記の違いで別の名前になっていた。ここだけを直せば両方に効く。
規則を変えたら RULES_VERSION を上げる（イベント学習の日別集計を作り直すため）。
"""
from __future__ import annotations

from functools import lru_cache
import re
import unicodedata

RULES_VERSION = 'event-rules-2'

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


@lru_cache(maxsize=8192)
def fold_text(value: str | None) -> str:
    return unicodedata.normalize('NFKC', str(value or '')).replace(' ', '').replace('\u3000', '')


def to_katakana(text: str) -> str:
    return ''.join(chr(ord(c) + 0x60) if '\u3041' <= c <= '\u3096' else c for c in text)


@lru_cache(maxsize=8192)
def norm_event_name(name: str | None) -> str:
    """PC・閲覧ページ・共有カレンダーで共通のイベント名正規化（2026-12-05 レビュー⑪）。

    先頭・末尾の空白と ＊/* を外し、NFKC・ひらがな→カタカナ・英字小文字化・空白除去する。
    """
    s = re.sub(r'^[\s\u3000＊*]+|[\s\u3000＊*]+$', '', str(name or ''))
    s = unicodedata.normalize('NFKC', s)
    s = to_katakana(s).lower()
    return re.sub(r'[\s\u3000]+', '', s)


# イベント名を機種ごとに分ける区切り（空白・括弧・中黒・読点・＆・＋・／など）。
_EVENT_SEGMENT_SPLIT = re.compile(r'[\s\u3000()（）\[\]［］【】「」『』・、，,&＆+＋/／|｜]+')


def _event_name_segments(event_name: str) -> list[str]:
    """イベント名を区切りで分け、正規化した区切りごとの文字列を返す（空は除く）。"""
    text = unicodedata.normalize('NFKC', str(event_name or ''))
    return [seg for seg in (norm_event_name(part) for part in _EVENT_SEGMENT_SPLIT.split(text)) if seg]


@lru_cache(maxsize=65536)
def _machine_match_length(segment_lower: str, machine: str, generic_norm: tuple[str, ...]) -> int:
    """区切り1つと機種名に共通する文字列のうち、条件（漢字2字以上 or 4字以上、汎用語除外）を満たすいちばん長いものの長さ。"""
    nfkc_m = unicodedata.normalize('NFKC', str(machine or '')).strip()
    if not nfkc_m:
        return 0
    # 機種名の先頭記号（スマスロ/パチスロ/L/S/P/e）と末尾の型式コードだけを外す。
    stripped = re.sub(r'^(?:スマスロ|パチスロ)\s*', '', nfkc_m)
    stripped = re.sub(r'^[LSPe](?=\s|[^\x00-\x7F])\s*', '', stripped)
    core_m = to_katakana(fold_text(stripped))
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


@lru_cache(maxsize=1)
def _generic_words() -> tuple[str, ...]:
    return tuple(norm_event_name(g) for g in _GENERIC_EVENT_WORDS)


def extract_event_machine_matches(event_name: str, machines: list[str]) -> list[str]:
    """R3準拠：イベント名と実在機種名の共通語一致（漢字2字以上 or カタカナ・漢字・英数4字以上、汎用語除外）。

    イベント名を区切り（空白・括弧・中黒など）ごとに分け、区切りごとにいちばん長く一致した機種（同じ長さなら全部）を
    出す（2026-12-17）。以前は少しでも一致した機種を全部出しており、「4大おススメ（カバネリ 戦国乙女5 マギアレコード
    番長番付）」で「番長」の2字から別の機種「いざ番長」まで拾っていた。前向き検証（EVENT_RANGE_PLAN の R3、
    `review.py`）の判定の規則はイベント名全体でいちばん長い一致で、この画面用の抽出とは別（変えていない）。"""
    segments = _event_name_segments(event_name)
    if not segments:
        return []
    generic_norm = _generic_words()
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


def physically_adjacent(store: str, rack_a: int, rack_b: int) -> bool:
    """隣の台か。P-STATIONは末尾4・9の欠番だけをまたぐ。メルヘンの店は続き番号だけ（欠番は島の切れ目）。"""
    return is_pscube_physical_adjacent(rack_a, rack_b) if store.startswith('pscube:') else rack_b == rack_a + 1
