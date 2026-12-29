"""グラフの無い店（ベガス名掛丁）のスロットの表を、営業日の翌3時を過ぎてから1回だけ読み直す（2026-12-30 利用者
「3時過ぎに自動で読み直すように作って」）。

サイトの一覧の表は、夜中すぎても23時半ごろの途中の値のままのことがある（12/29の名掛丁。12/23は234台中14台で、台のページの方が
12〜714G多かった）。グラフのある店は台のページの値があとから入るが、名掛丁は表だけなので、途中の値が残っていた。

- 対象は、前の営業日の表のうち、3時より前に取ったきりの機種。3時を過ぎて取った機種は開かない（1機種1ページ、全部で約83ページ）。
- 窓を開くのは1日に1回だけ（失敗しても開き直さない。サイトへのアクセスを増やさないため）。
- メルヘンの取り込み窓が開いている間は待つ。夜の取り込みと重ならないよう、23時を過ぎたら始めない。
- 確認の画面・止まったときの再開・閉じ方は、一括の窓と同じ（browser_import.BulkStart）。その日の予測は作り直さない。
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import core
import error_log
import meruhen_sao
import sao
from file_io import atomic_writer

STORES = {store: meruhen_sao.FOLLOW_STORES[store] for store in sorted(meruhen_sao.NO_GRAPH_STORES)}
STATE = 'meruhen-table-reread.json'   # 店ごとに、最後に窓を開いた営業日
FOLDER = 'meruhen-table-reread'       # 読み直しの窓の状態（一括の窓の台帳とは混ぜない）
START_HOUR, END_HOUR = 3, 23


def floor(day):
    """[day] の表を、これより前に取ったきりなら読み直す時刻（UNIX秒）。翌日の3時。"""
    return (datetime.fromisoformat(f'{day}T00:00:00+09:00') + timedelta(days=1, hours=START_HOUR)).timestamp()


def status_path(data_dir):
    return Path(data_dir) / FOLDER / 'window.json'


def _rows(data_dir, store, day):
    path = Path(data_dir) / 'database.sqlite3'
    if not path.is_file():
        return []
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=1)
    try:
        return [json.loads(payload) for (payload,) in
                db.execute('SELECT payload FROM days WHERE day=? AND store=?', (day, store))]
    finally:
        db.close()


def _old(row, limit):
    try:
        return datetime.fromisoformat(row['captured_at']).timestamp() < limit
    except (KeyError, TypeError, ValueError):
        return True


def due(data_dir, store, day):
    """その日を表だけで取ってあり、3時より前に取ったきりの台が残っているか。まだ取っていない日・グラフのある日は読み直さない。"""
    rows = _rows(data_dir, store, day)
    return bool(rows) and not any(core.has_graph(r) for r in rows) and any(_old(r, floor(day)) for r in rows)


def numbers(data_dir, store, day):
    """{台: (G数, BB, RB)}。読み直しの前と後を比べる。"""
    return {(r['machine'], int(r['rack'])): (r.get('games'), r.get('bb'), r.get('rb')) for r in _rows(data_dir, store, day)}


def difference(before, after):
    """読み直しで数字が変わった台の数（窓が閉じたときの知らせに足す）。"""
    changed = [k for k in before if k in after and before[k] != after[k]]
    if not changed:
        return '読み直して数字が変わった台はありません。'
    games = sum((after[k][0] or 0) - (before[k][0] or 0) for k in changed)
    return f'読み直して数字が変わった台：{len(changed)}台（G数の差の合計 {games:+,}G）。'


class Watch:
    def __init__(self, data_dir, launch, now=None):
        """launch(store, day) は読み直しの窓を1つ開く。"""
        self.data_dir, self.launch = Path(data_dir), launch
        self._now = now or (lambda: datetime.now(sao.JST))

    def _load(self):
        try:
            state = json.loads((self.data_dir / STATE).read_text(encoding='utf-8'))
            return state if isinstance(state, dict) else {}
        except (OSError, ValueError):
            return {}

    def tick(self, windows_open):
        """PCアプリが1分ごとに呼ぶ。要れば窓を1つ開き、ログ欄に足す文の並びを返す。"""
        now = self._now()
        if windows_open or not START_HOUR <= now.hour < END_HOUR:
            return []
        day = (now.date() - timedelta(days=1)).isoformat()
        for store, name in STORES.items():
            state = self._load()   # ほかのPCアプリが開いた分も見る
            if state.get(store) == day or not due(self.data_dir, store, day):
                continue
            # 開く前に覚える。書けなければ開かない（1分ごとに開き続けないため）。
            state[store] = day
            with atomic_writer(self.data_dir / STATE) as out:
                json.dump(state, out, ensure_ascii=False)
            try:
                self.launch(store, day)
            except OSError as error:
                error_log.record(self.data_dir, 'table_reread.open', error)
                return [f'{name}の{sao.short(day)}の表の読み直しを始められませんでした（{error}）。']
            return [f'{name}の{sao.short(day)}の表を読み直す窓を開きました（3時より前に取った分だけ、1回）。終わると自分で閉じます。']
        return []
