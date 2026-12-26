"""設定付きパチンコ（SAO）の抜けの見張り（2026-12-26 利用者「不具合再発しない仕組みにしてからね」）。

幸町・名掛丁のSAOは、スロットを取り終えた窓のうち1つが続けて取る（meruhen_sao.Follow）。その1つが途中で閉じる・止まると、
ほかの窓はもう閉じているので、次の晩まで誰も取らなかった（12/26 未明、幸町の12/25）。PCアプリが1分ごとに保存済みの
データだけを見て、抜けが残っていれば、SAOだけの窓を1つ開いて取り直す。取れなければ、日付を画面に出したままにする。

- サイトには、取り直すときだけ触れる（まだの日の台一覧と台のページだけ。窓は店ごとに1つ）。
- 受け持ちの窓が動いている間は何もしない。ほかの窓が開いたままでも、その店の保存が60分止まっていれば取り直す。2回続けて（約1分）抜けたままなら開く。
- 同じ抜けで開くのは MAX_TRIES 回まで。失敗のあとは meruhen_sao.FOLLOW_REST（60分）空ける。
- 対象は、スロットのグラフを取った日と、サイトからグラフが消えた店の日（当り履歴で取れる。meruhen_sao.without_graphs）。
  利用者が「表だけ」を選んだ日は、開かない。
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import capture_wait
import core
import error_log
import meruhen_sao
import process_lock
import sao
from file_io import atomic_writer

STATE = 'meruhen-sao-watch.json'
MAX_TRIES = 2
RETRY_AFTER = timedelta(minutes=60)
IDLE_AFTER = timedelta(minutes=60)


def _idle(row, now):
    """保存から IDLE_AFTER 過ぎているか（時刻が分からなければ、過ぎていないとみなす）。"""
    try:
        return now - datetime.fromisoformat(row['captured_at']) >= IDLE_AFTER
    except (KeyError, TypeError, ValueError):
        return False


def slots_taken(data_dir, store, day, now, windows_open):
    """その店・日のスロットの取り込みが終わったと見てよいか。窓の照合の印があるか、翌日の3時を過ぎて、グラフのある台
    （グラフが消えた店は表だけでもよい）が保存されているとき。窓が開いている間は待つが、その店の保存が IDLE_AFTER 止まって
    いれば待たない（2026-12-27、朝まで残った窓のせいで名掛丁の12/26を一晩中取り直さなかった）。"""
    if store in capture_wait.complete_stores(data_dir, day, [store]):
        return True
    night_over = datetime.fromisoformat(f'{day}T03:00:00+09:00') + timedelta(days=1)
    if now < night_over:
        return False
    path = Path(data_dir) / 'database.sqlite3'
    if not path.is_file():
        return False
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=1)
    try:
        rows = [json.loads(payload) for (payload,) in db.execute('SELECT payload FROM days WHERE day=? AND store=?', (day, store))]
        if windows_open and not all(_idle(r, now) for r in rows):
            return False
        gone = meruhen_sao.without_graphs(data_dir, store, day)
        return any(gone or core.has_graph(r) for r in rows)
    finally:
        db.close()


class Watch:
    def __init__(self, data_dir, launch, now=None):
        """launch(store) はSAOだけの窓を1つ開く。"""
        self.data_dir, self.launch = Path(data_dir), launch
        self._now = now or (lambda: datetime.now(sao.JST))
        self._seen = {}   # 店 → 前の回に抜けていた日

    def _load(self):
        try:
            state = json.loads((self.data_dir / STATE).read_text(encoding='utf-8'))
            return state if isinstance(state, dict) else {}
        except (OSError, ValueError):
            return {}

    def _tries(self, store, days):
        """同じ抜けで開いた回数と、最後に開いた時刻。抜けている日が変わったら数え直す。"""
        entry = self._load().get(store)   # ほかのPCアプリが開いた分も数える
        try:
            if entry['days'] == days:
                return int(entry['tries']), datetime.fromisoformat(entry['at'])
        except (KeyError, TypeError, ValueError):
            pass
        return 0, None

    def _open(self, store, days, tries, now):
        # 開く前に数える。書けなければ開かない（起動し直すたびに開き続けないため）。
        state = self._load()
        state[store] = {'days': days, 'tries': tries + 1, 'at': now.isoformat(timespec='seconds')}
        with atomic_writer(self.data_dir / STATE) as out:
            json.dump(state, out, ensure_ascii=False)
        self.launch(store)

    def tick(self, windows_open):
        """抜けを確かめ、要れば窓を開く。（ログ欄に足す文の並び, 画面に出したままにする文）を返す。"""
        now, notes, left = self._now(), [], []
        for store, name in meruhen_sao.FOLLOW_STORES.items():
            days = [d for d in sao.missing_days(self.data_dir, store, sao.past_days(store, now))
                    if slots_taken(self.data_dir, store, d, now, windows_open)]
            before, self._seen[store] = self._seen.get(store), days
            follow = meruhen_sao.Follow(self.data_dir, store, '')
            if not days or process_lock.is_locked(follow.lock):
                self._seen[store] = None   # 受け持ちの窓が動いている間は数えない
                continue
            if before != days:
                continue
            text = f"{name}のSAO（{'・'.join(sao.short(d) for d in days)}）"
            tries, at = self._tries(store, days)
            if tries >= MAX_TRIES:
                left.append(f'{text}：取り直しても取れていません')
                continue
            left.append(f'{text}：まだ取れていません')
            if follow._rested() or (at is not None and now - at < RETRY_AFTER):
                continue
            try:
                self._open(store, days, tries, now)
            except OSError as error:
                error_log.record(self.data_dir, 'sao.watch.open', error)
                continue
            notes.append(f'{text}がまだなので、SAOだけの取り込み窓を1つ開きました（{tries + 1}回目）。終わると自分で閉じます。')
        return notes, '　'.join(left)
