"""メルヘン2店舗の一括取り込みの親画面側（2026-11-28 利用者「メルヘン2店舗を一括取り込み」）。

1回押すと「長町南・上 → 長町南・下 → 長町南・10機種目から → 幸町の同じ3つ」の順に取り込み窓（browser_import.py）を
6つ（1店舗3窓）開く（2026-11-28 利用者「上から10機種目から取り込むを実装してほしい。つまり一店舗3画面」）。
対象の営業日は押したときに1回だけ決め（深夜3時までは前日）、全窓に同じ日を渡す。窓が開いたあとに3時をまたいでも、
窓は渡された日のまま取り込む。同じ店・営業日・向きの窓が動いている間は、もう1度押してもその窓は開かない。
窓の中の段取り（店の入口 → 機種一覧 → 上から／下から取り込む、確認画面での待機）は browser_import.BulkStart。
ここは起動・二重起動の防止・親画面に出す状態（準備中／人間認証待ち／取り込み中／完了／中断）だけを受け持つ。
"""
from __future__ import annotations

import sqlite3
import uuid
from pathlib import Path

import browser_import as bi
from meruhen_bulk_registry import BulkRegistry

LAUNCH_INTERVAL_MS = 2000


class BulkWindow:
    def __init__(self, store, day, direction, window_id, process):
        self.store, self.day, self.direction = store, day, direction
        self.window_id, self.process = window_id, process
        self.label = bi.bulk_label(store, direction)
        self.finished = None  # 親画面が受け取った完了の文（自分で閉じたとき）
        self.closed = False  # この親画面で終了監視を済ませたか
        self.failure = None

    @property
    def key(self):
        return self.store, self.day, self.direction

    def alive(self):
        return self.process is not None and self.process.poll() is None

    def status(self, data_dir):
        """(状態の名前, 表示の文)。窓が閉じたあとは、完了の知らせがあれば完了、無ければ中断（×・停止など）。"""
        report = bi.read_bulk_status(data_dir, self.window_id) or {}
        if self.failure:
            return 'stopped', f'起動失敗：{self.failure}'
        if self.closed or not self.alive():
            if self.finished or bi.finished_path(data_dir, self.window_id).exists() or report.get('state') == 'done':
                return 'done', self.finished or ''
            reason = report.get('message') if report.get('state') == 'stopped' else ''
            return 'stopped', reason or '窓が閉じられました'
        if report.get('state') not in bi.BULK_STATE_LABELS:
            return 'preparing', '取り込み窓を開いています'
        return report['state'], report.get('message') or ''

    def text(self, data_dir):
        state, message = self.status(data_dir)
        line = f'{self.label}　{bi.BULK_STATE_LABELS[state]}'
        if message and state != 'done':
            line += f'（{message.replace("ON・", "")}）'
        return state, line


class BulkLauncher:
    """一括取り込みの窓（1店舗3窓・計6窓）の起動と見張りの台帳。command_for(window_id) は1窓分の起動コマンド（店・日・向きは足す）。"""

    def __init__(self, data_dir, command_for, popen, today=bi.today_iso):
        self.data_dir = Path(data_dir)
        self.command_for = command_for
        self.popen = popen
        self.today = today
        self.registry = BulkRegistry(self.data_dir / bi.BULK_FOLDER)
        self.windows: dict[str, BulkWindow] = {}

    def recover(self):
        """以前の親画面が起動した窓と、閉じた直後の未処理の窓を登録する。"""
        added = []
        for record in self.registry.entries():
            if record.window_id not in self.windows:
                window = BulkWindow(record.store, record.day, record.direction, record.window_id, record)
                self.windows[record.window_id] = window
                added.append(window)
            elif record.entered:
                # 起動用Pythonの登録直後に復元した場合も、実際の窓が引き継いだPIDを監視する。
                self.windows[record.window_id].process = record
        return added

    def launch(self):
        """全枠を同期的に処理し、起動・省略・失敗の一覧を返す。"""
        started, skipped, failed = [], [], []
        for window, label, error in self.launch_slots():
            if window is not None:
                started.append(window)
            elif error is not None:
                failed.append((label, error))
            else:
                skipped.append(label)
        return started, skipped, failed

    def launch_slots(self):
        """呼び出し側が次の枠を要求するたびに、その場で台帳を調べて1窓だけ起動する。"""
        with self.registry.launching():
            yield from self._launch_slots()

    def _launch_slots(self):
        live = []
        for record in self.registry.entries():
            if record.poll() is None:
                live.append(record)
        # 起動中の組を補充するときは3時をまたいでもその組の営業日を使う。
        day = live[0].day if live else self.today()
        # 押した時に動いていた窓は、順番待ちの数秒で完了しても開き直さない。
        already_open = set()
        for record in live:
            already_open.add((record.store, record.direction))
        window_ids = {pair: uuid.uuid4().hex[:12] for pair in bi.BULK_ORDER}
        window_ids.update({(record.store, record.direction): record.window_id for record in live})
        # 起動済みの枠は先に通知する。1窓だけ補充する場合は、その窓を開いた時点で予約を終える。
        for store, direction in bi.BULK_ORDER:
            if (store, direction) in already_open:
                yield None, bi.bulk_label(store, direction), None
        for slot, ((store, direction), window_id) in enumerate(window_ids.items()):
            if (store, direction) in already_open:
                continue
            key = (store, day, direction)
            label = bi.bulk_label(store, direction)
            peers = [wid for (peer_store, _), wid in window_ids.items() if peer_store == store and wid != window_id]

            def spawn():
                command = list(self.command_for(window_id)) + [
                    '--store', store, '--day', day, '--direction', direction, '--slot', str(slot),
                    '--peers', ','.join(peers)]
                return self.popen(command)

            try:
                process = self.registry.launch(key, window_id, spawn)
            except (OSError, sqlite3.Error) as error:
                window = BulkWindow(store, day, direction, window_id, None)
                window.closed, window.failure = True, str(error)
                self.windows[window_id] = window
                yield None, label, error
                continue
            if process is None:
                yield None, label, None
                continue
            window = BulkWindow(store, day, direction, window_id, process)
            self.windows[window_id] = window
            yield window, label, None

    def rows(self):
        """稼働中の窓をすべて出す。店・向きごとに、終了した窓だけなら最新の一窓を出す。"""
        for store, direction in bi.BULK_ORDER:
            windows = [w for w in self.windows.values() if (w.store, w.direction) == (store, direction)]
            open_by_day = {w.day: w for w in windows if not w.closed}
            yield from open_by_day.values() if open_by_day else windows[-1:]
