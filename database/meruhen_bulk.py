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
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

import browser_import as bi
from core import db_changed_at
from meruhen_bulk_registry import BulkRegistry

LAUNCH_INTERVAL_MS = 2000
SAO_NOTE = '続けてSAOを取り込み中'   # スロットが終わった窓（browser_import._Bridge.start_follow）
# 残った窓がすべて人間認証待ちのまま、この秒数たったら知らせて、保存済みの分を先に書き出す（2026-12-03 レビュー指摘1）。
AUTH_HOLD_SECONDS = 300
# 前の営業日の窓が残っているとき、その日で補充してよいのは、その翌日の3時〜この時刻まで（2026-12-03 レビュー指摘2）。
REFILL_UNTIL_HOUR = 12


class LeftoverWindows(Exception):
    """前の営業日などの窓が残っていて、今日の分の窓を開けない（押した人への案内の文を持つ）。"""


class AuthHold:
    """一括の窓のうち、開いている窓がすべて人間認証待ちのまま AUTH_HOLD_SECONDS たったかを見張る
    （2026-12-03 レビュー指摘1）。1窓でも認証待ちで残ると、ほかの窓が保存を終えて閉じても、バックアップ
    （Google への書き出し）・週表・日次学習がすべて待っていた。11/29〜12/2 の4晩とも、自動で終わらない窓があった。
    同じ組の窓には1回だけ知らせる。どれかが認証待ちを抜けたら・閉じたら、その組はまた知らせてよい。
    初めて見た認証待ちの窓は、窓が状態のファイルに書いた「認証待ちになった時刻」から数える（PCアプリを起動し直しても
    5分を数え直さない。12/2 は窓が残ったまま利用者がPCアプリを起動し直した）。"""

    def __init__(self, hold=AUTH_HOLD_SECONDS, clock=time.monotonic, wall=time.time):
        self.hold, self.clock, self.wall = hold, clock, wall
        self._since = {}
        self._told = set()

    def check(self, windows):
        """windows は開いている窓の (窓ID, 名前, 状態, 認証待ちになった時刻〔UNIX秒。分からなければ None〕) の並び。
        すべて認証待ちで hold 秒たち、まだ知らせていない組なら、その窓の名前の並びを返す。それ以外は None。"""
        now = self.clock()
        open_ids = {window_id for window_id, _, _, _ in windows}
        for window_id, _, state, entered in windows:
            if state != 'auth':
                self._since.pop(window_id, None)
            elif window_id not in self._since:
                waited = self.wall() - entered if entered is not None else 0.0
                self._since[window_id] = now - min(max(waited, 0.0), self.hold)  # 時計が狂っていても hold まで
        for window_id in list(self._since):
            if window_id not in open_ids:
                del self._since[window_id]
        # 認証待ちを抜けた・閉じた窓を含む組は、次に同じ組で止まったときにもう一度知らせる。
        self._told = {group for group in self._told if group <= set(self._since)}
        if not windows or any(state != 'auth' for _, _, state, _ in windows):
            return None
        if any(now - self._since[window_id] < self.hold for window_id, _, _, _ in windows):
            return None
        group = frozenset(open_ids)
        if group in self._told:
            return None
        self._told.add(group)
        return [label for _, label, _, _ in windows]


# 前回の書き出しが終わる前のこの秒数のうちに本体DBが変わっていたら、まだ書き出していない保存があるとみる
# （書き出しは写しを取ってから終わるまで十数秒〜1分。その間の保存を取りこぼさないよう、長めに取る）。
UNEXPORTED_MARGIN_SECONDS = 300


def has_unexported_saves(data_dir, db_path, margin=UNEXPORTED_MARGIN_SECONDS):
    """前回の書き出しの成功のあとに、本体DB（メルヘン）が変わったか。分からないときは True（書き出す方を取る）。
    全窓が初めから人間認証待ちで何も保存していないときに、同じ中身を Google へ書き直さないため（2026-12-03）。"""
    from backup_status import read_status
    try:
        changed = db_changed_at(db_path)  # WAL では保存がまず -wal に入る（2026-12-04）
        done = datetime.fromisoformat(read_status(data_dir, 'meruhen')['last_success_at']).timestamp()
    except (OSError, KeyError, TypeError, ValueError):
        return True
    return changed > done - margin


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
            if not reason and self.ended_unexpectedly(report):
                reason = bi.UNEXPECTED_EXIT
            return 'stopped', reason or '窓が閉じられました'
        if report.get('state') not in bi.BULK_STATE_LABELS:
            return 'preparing', '取り込み窓を開いています'
        if report['state'] == 'done' and report.get('sao') and not report.get('closed_at'):
            return 'done', SAO_NOTE
        return report['state'], report.get('message') or ''

    @staticmethod
    def ended_unexpectedly(report):
        """窓が自分で閉じた印（closed_at）を書く版の窓なのに、印が無いまま消えたか（2026-12-06）。
        ×で閉じた・自動で閉じた窓は印を書いてから終わる。印を書かない古い版の窓（diagnostics なし）は決めつけない。"""
        return bool(report.get('diagnostics')) and not report.get('closed_at') and report.get('state') != 'done'

    def auth_entered(self, data_dir):
        """窓が状態のファイルに書いた、人を待ち始めた時刻（UNIX秒）。人間認証待ちと、自動の再開をやめて止まった窓（2026-12-27）。
        どちらでもない・分からないときは None。"""
        report = bi.read_bulk_status(data_dir, self.window_id) or {}
        if report.get('state') != 'auth' and not (report.get('state') == 'stopped' and report.get('gave_up')):
            return None
        try:
            return datetime.fromisoformat(report['at']).timestamp()
        except (KeyError, TypeError, ValueError):
            return None

    def text(self, data_dir):
        state, message = self.status(data_dir)
        line = f'{self.label}　{bi.BULK_STATE_LABELS[state]}'
        if message and (state != 'done' or message == SAO_NOTE):
            line += f'（{message.replace("ON・", "")}）'
        return state, line


class BulkLauncher:
    """一括取り込みの窓（1店舗3窓・計6窓）の起動と見張りの台帳。command_for(window_id) は1窓分の起動コマンド（店・日・向きは足す）。"""

    def __init__(self, data_dir, command_for, popen, today=bi.today_iso, clock=datetime.now):
        self.data_dir = Path(data_dir)
        self.command_for = command_for
        self.popen = popen
        self.today = today
        self.clock = clock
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

    def launch(self, order=None):
        """全枠を同期的に処理し、起動・省略・失敗の一覧を返す。"""
        started, skipped, failed = [], [], []
        for window, label, error in self.launch_slots(order):
            if window is not None:
                started.append(window)
            elif error is not None:
                failed.append((label, error))
            else:
                skipped.append(label)
        return started, skipped, failed

    def launch_slots(self, order=None):
        """呼び出し側が次の枠を要求するたびに、その場で台帳を調べて1窓だけ起動する。"""
        with self.registry.launching():
            yield from self._launch_slots(order)

    def _launch_slots(self, order=None):
        target_order = tuple(bi.BULK_ORDER if order is None else order)
        live = []
        for record in self.registry.entries():
            if record.poll() is None:
                live.append(record)
        day = self._refill_day(live)
        # 押した時に動いていた窓は、順番待ちの数秒で完了しても開き直さない。
        already_open = set()
        for record in live:
            already_open.add((record.store, record.direction))
        window_ids = {pair: uuid.uuid4().hex[:12] for pair in target_order}
        window_ids.update({
            (record.store, record.direction): record.window_id
            for record in live if (record.store, record.direction) in window_ids
        })
        # 起動済みの枠は先に通知する。1窓だけ補充する場合は、その窓を開いた時点で予約を終える。
        for store, direction in target_order:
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

    def _refill_day(self, live):
        """窓を開く営業日。起動中の組を補充するときは、3時をまたいでもその組の営業日を使う（2026-12-02 指摘6）。
        ただし、それは前の営業日の窓が残っていて、いまが翌日の3時〜正午のとき（3時またぎの朝）だけ。前の晩の窓が
        残ったまま次の晩に押すと、残りの5窓が前の晩の日で開き、その晩の分が取り込まれなかった（2026-12-03 指摘2）。
        それ以外で別の日の窓が残っているときは、窓を開かずに案内の文を出す（LeftoverWindows）。
        窓が残っていなくても、3時〜正午に押したときは前の営業日で開く（2026-12-07 洗い出し#1）。その時間はサイトが
        まだ前の日を出していて、当日の日付で開いた6窓が「URL/ページ表示の日付が一致しません」で保存待機のまま止まった。"""
        today = self.today()
        now = self.clock()
        if now.date().isoformat() == today and now.hour < REFILL_UNTIL_HOUR:
            today = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
        days = {record.day for record in live}
        if not days or days == {today}:
            return today
        left = [record for record in live if record.day != today]
        labels = '、'.join(bi.bulk_label(record.store, record.direction) for record in left)
        raise LeftoverWindows(f'{_month_day(min(record.day for record in left))}の取り込み窓が残っています（{labels}）。'
                              f'{_month_day(today)}の分を開くには、その窓を閉じてからもう一度押してください。')

    def rows(self):
        """稼働中の窓をすべて出す。店・向きごとに、終了した窓だけなら最新の一窓を出す。"""
        for store, direction in bi.ALL_BULK_ORDER:
            windows = [w for w in self.windows.values() if (w.store, w.direction) == (store, direction)]
            open_by_day = {w.day: w for w in windows if not w.closed}
            yield from open_by_day.values() if open_by_day else windows[-1:]


def _month_day(day):
    """2026-12-02 → 12/02（案内の文に出す日付）。"""
    return day[5:].replace('-', '/')
