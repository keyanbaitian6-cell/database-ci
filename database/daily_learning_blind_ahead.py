"""盲検モデルの先回り学習（2026-12-10 利用者「クオリティを落とさずに…軽快に」「落としそうな場合は落とさない方法を
さらに検討し修正まで」）。

- 幸町・P-STATION の盲検モデル（daily_learning_blind、封印済みで中身は変えない）は、毎晩、入力の約210日を最初から
  学習し直していた（12/10 の写しで幸町 約9.7秒・P-STATION 約5.5秒）。
- 「前の晩の学習の続きから1日分だけ足す」は使えない。入力は直近210日で、毎晩いちばん古い日が外れる（両店とも分析用
  JSONが入力期間の初日から始まる）ので、続きから学ぶと外れた日の影響が残り、今の予測と同じにならない。
- そこで、対象日 T の予測に要る学習の状態（BlindModel._sync_to_target）が T - 2 日までの行だけで決まることを使う
  （履歴は T - 2、学習ペアは T - 9、EB は T - 8 が上限。T - 1 日＝特徴量の日の行は rank でだけ使う）。
  T - 1 の予測を保存したあと（T - 1 日の朝）に、T の入力期間（T - 210〜T - 2 日）で同期まで済ませて保存しておき、
  T の晩はそれを読み戻して T - 1 日の行を足し、rank する。全部を入れてから rank するのと同じ結果になる
  （試験 tests/test_daily_learning_blind_ahead.py で順位・重み・BMA確率・学習の進み具合が一致。12/7・12/10 の実データの
  写しでは、保存する予測の本文が最初から学習したときと一致）。
- 読み戻して使うのは、店・対象日・盲検モデルのコード（daily_learning_blind.py の指紋）・Python の版が同じで、
  T - 2 日までの各日の行（モデルがそろえたあとの全項目の値）が1日残らず同じときだけ。1つでも違えば None を返し、
  今までどおり最初から学習する（サイトセブンの取り直し・分析用JSONの更新・機種名のそろえ方の変更などで起きる）。
- 封印済みのモデルは変えないので、モデル自身の取り込み（ingest_day）・同期（_sync_to_target）をそのまま呼び、
  特徴量の日の行だけを、モデルが ingest_day でそろえたものと同じ形で置く（add_feature_day）。
- 保存は data/daily-learning/blind-ahead/（店ごとに1つ、12/10 の写しで幸町 約23MiB・P-STATION 約12MiB、毎晩上書き）。
  このアプリが書いたファイルだけを読む（pickle）。消しても次の晩は最初から学習するだけで、予測は変わらない。
"""
from __future__ import annotations

import hashlib
import pickle
import re
import sys
from pathlib import Path

import daily_learning_blind as blind
from file_io import atomic_writer

FOLDER = 'blind-ahead'
FORMAT = 1


def code_stamp():
    return hashlib.sha256(Path(blind.__file__).read_bytes()).hexdigest()


def _meta(store, target):
    return dict(format=FORMAT, store=store, target=target, version=blind.VERSION, code=code_stamp(), python=sys.version)


def path_for(folder, store):
    return Path(folder) / (re.sub(r'[^0-9A-Za-z_-]+', '_', store) + '.pickle')


def _signature(cleaned):
    """モデルがそろえた1日分の行の全項目の値。値が1つでも違えば別の日とみなす（NaN も違うとみなす）。"""
    return tuple(tuple(getattr(cr, name) for name in type(cr).__slots__) for cr in cleaned)


def _ingested(store, by_day, last):
    """last の日までの行を、モデル自身の ingest_day で取り込んだモデル（まだ同期しない）。"""
    model = blind.BlindModel(store)
    for day in sorted(by_day):
        if day <= last:
            model.ingest_day(day, by_day[day])
    return model


def _signatures(model):
    return {ordinal: _signature(rows) for ordinal, rows in model._days.items()}


def prepare_model(store, target, by_day):
    """target の予測のための状態を、target - 2 日までの行で同期したモデル（保存はしない）。"""
    from daily_learning import shift
    model = _ingested(store, by_day, shift(target, -2))
    model._sync_to_target(blind._day_to_ord(target))
    return model


def add_feature_day(model, store, day, rows):
    """同期済みのモデルに、特徴量の日（対象日の前日）の行を、ingest_day がそろえるのと同じ形で置く。同期した状態は変えない。"""
    ordinal = blind._day_to_ord(day)
    if (model._cached_target_ord != ordinal + 1 or ordinal in model._days or model._cached_nbr_map is not None
            or (model._hist_cursor is not None and model._hist_cursor >= ordinal)):
        raise ValueError('先回り学習のあとに足せるのは、対象日の前日の行だけです')
    single = blind.BlindModel(store)
    single.ingest_day(day, rows)
    model._days[ordinal] = single._days[ordinal]
    model._days_dirty = True


def prepare(folder, store, target, by_day):
    """target の予測のために、target - 2 日までの行で学習（同期）を済ませて保存する。by_day は 日 → 行（_blind_row 済み）。"""
    from daily_learning import shift
    model = _ingested(store, by_day, shift(target, -2))
    signatures = _signatures(model)
    model._sync_to_target(blind._day_to_ord(target))
    with atomic_writer(path_for(folder, store), binary=True) as out:
        pickle.dump(dict(meta=_meta(store, target), days=signatures, model=model), out, protocol=pickle.HIGHEST_PROTOCOL)
    return model


def restore(folder, store, target, by_day):
    """前の晩に済ませた学習が今夜の入力とそっくり同じなら、特徴量の日を足したモデルを返す。違えば None。"""
    from daily_learning import shift
    path = path_for(folder, store)
    if not path.is_file():
        return None
    with path.open('rb') as handle:
        saved = pickle.load(handle)
    if not isinstance(saved, dict) or saved.get('meta') != _meta(store, target):
        return None
    if saved.get('days') != _signatures(_ingested(store, by_day, shift(target, -2))):
        return None
    model = saved['model']
    feature_day = shift(target, -1)
    if feature_day in by_day:
        add_feature_day(model, store, feature_day, by_day[feature_day])
    return model
