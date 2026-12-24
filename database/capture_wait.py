"""日次学習が取り込み窓を待つかどうかの、店ごとの判定と表示（2026-12-24 利用者の決定）。

窓が開いている間は学習を待つ決まりなので、人間認証待ちで残った窓や、1つだけ開いた店の分からない窓があると、もう取り込みの
終わった店の学習まで朝まで始まらなかった（12/24 は幸町・ベガス名掛丁が残り0のまま 1:33 から 8:00 まで待った）。

- 取り込み窓が、サイトの機種一覧の全機種を照合して「表もグラフも残り0」と確かめたら、店ごとに印を残す（note_complete）。
  保存済みの行を数えるだけでは、一覧のうち取りかけの分しか無い店を「残り0」と取り違えるので、窓の照合を元にする。
- 学習の側は、印があり、今の保存でも残り0の店だけ、窓が開いていても待たない（still_held）。印が無い・読めない・残りがある
  店は、今までどおり待つ。
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import core
import error_log
from file_io import atomic_writer

FOLDER = 'capture-complete'
# 待っている窓があり、この秒数だけ新しい保存が無ければ、窓を確かめるよう本体の画面に出す。
QUIET_NOTICE_SECONDS = 600


def final_cutoff(day):
    """これ以降に取った表は、どの取り込み窓も「古い」とみて取り直さない時刻（UNIX秒）。営業日の23:00。"""
    return core.stale_capture_cutoff(day, datetime.fromisoformat(f'{day}T00:00:00+09:00') + timedelta(days=2))


def _read(data_dir, store):
    try:
        mark = json.loads((Path(data_dir) / FOLDER / f'{store}.json').read_text(encoding='utf-8'))
        return (mark['day'], float(mark['capture_floor'])) if isinstance(mark['day'], str) else None
    except (OSError, ValueError, TypeError, KeyError):
        return None


def note_complete(data_dir, store, day, capture_floor):
    """窓が機種一覧の全機種を照合し、表もグラフも残り0と確かめた印。店ごとに一番新しい営業日の1つだけ残す。
    capture_floor は、その日の表のうち一番古い取り込み時刻。昼の数値（あとで取り直す分）では印を残さない。"""
    if capture_floor is None or capture_floor < final_cutoff(day):
        return False
    before = _read(data_dir, store)
    if before is not None and before[0] > day:
        return False  # 古い日を取り直しても、新しい日の印を消さない
    with atomic_writer(Path(data_dir) / FOLDER / f'{store}.json') as out:
        json.dump({'day': day, 'capture_floor': capture_floor,
                   'at': datetime.now().astimezone().isoformat(timespec='seconds')}, out)
    return True


def _nothing_left(data_dir, store, day):
    """今の保存で、その店・日の台がすべてグラフまで済んでいるか（印のあとに台が増えた・取り直した場合は待つ）。"""
    path = Path(data_dir) / 'database.sqlite3'
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=1)
    try:
        rows = [json.loads(payload) for (payload,) in
                db.execute('SELECT payload FROM days WHERE day=? AND store=?', (day, store))]
    finally:
        db.close()
    rows = [r for r in rows if not core.is_excluded_machine(store, r['machine'])]
    return bool(rows) and all(core.graph_done(r) for r in rows)


def complete_stores(data_dir, day, stores):
    """stores のうち、day の取り込みが表もグラフも終わっている店。確かめられない店は入れない。"""
    done = set()
    for store in stores:
        mark = _read(data_dir, store)
        if mark is None or mark[0] != day or mark[1] < final_cutoff(day):
            continue
        try:
            if _nothing_left(data_dir, store, day):
                done.add(store)
        except (sqlite3.Error, OSError, ValueError, TypeError, KeyError) as error:
            error_log.record(data_dir, 'capture_wait.count', error)
    return done


def still_held(data_dir, held, now=None):
    """held（窓が開いている店。店の分からない窓があれば {'meruhen'}）から、取り込みの終わった店を除く。"""
    from daily_learning import JST
    from daily_learning_runtime import SOURCES, prediction_target, shift
    held = set(held)
    waiting = {s for s, source in SOURCES.items() if source == 'meruhen'} if 'meruhen' in held else held
    day = shift(prediction_target(now or datetime.now(JST)), -1)
    done = complete_stores(data_dir, day, waiting)
    return waiting - done if done else held


def waiting_text(data_dir, windows, skip, now):
    """学習を待たせている窓の名前と、開いた時刻（本体の画面の「日次学習」の行に足す）。待たせていなければ空。

    windows は CaptureWindowTracker の並び。新しい保存がしばらく無ければ、窓を確かめるよう書く。"""
    from daily_learning_runtime import DB_FILES, SOURCES, held_store, prediction_target, unsaved_stores
    if not skip:
        return ''
    stores = [s for s in unsaved_stores(data_dir, prediction_target(now)) if held_store(s, skip)]
    waits = [w for w in windows
             if any(w['source'] == SOURCES[s] and w['store'] in (None, s) for s in stores)]
    if not waits:
        return ''
    names = '、'.join(f"{w['label']}（{w['opened'].astimezone(now.tzinfo):%H:%M}から）" for w in waits)
    latest = max(w['opened'].timestamp() for w in waits)
    for source in {w['source'] for w in waits}:
        try:
            latest = max(latest, core.db_changed_at(Path(data_dir) / DB_FILES[source]))
        except OSError:
            pass
    quiet = now.timestamp() - latest
    if quiet < QUIET_NOTICE_SECONDS:
        return f'待っている窓：{names}'
    return (f'待っている窓：{names}。{int(quiet // 60)}分間、新しい保存がありません。'
            '窓で確認が出ていないか見るか、窓を閉じてください')
