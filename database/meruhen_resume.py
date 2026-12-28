"""メルヘンの取り込み窓（長町南・幸町・ベガス名掛丁）が止まったときの、自動の再開（2026-12-27 利用者「1分後に再開、3回までにして」）。

止まったとみなすのは、自動取り込みがONのまま、保存も次のページへの移動も無い時間が RESUME_DELAY 秒続いたとき。通信エラー・
保存の失敗・Cookieの案内のように理由がはっきりしていれば、その時から数える。時間が来たら、ページを1回だけ読み込み直す
（browser_import._Bridge._check_resume）。新しいページを1つも保存できないまま RESUME_LIMIT 回続いたら、止めて理由を残す。

ここは時刻・回数・開き直すページだけを持つ。読み込み直さないとき（停止ボタン・人が済ませる確認の画面・アクセスを断られたとき・
対象外のページ・保存中）は、_Bridge が確かめる。待ち時間・回数・対象を変えるのは、利用者が言ったときだけ（AGENTS.md）。
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta

RESUME_DELAY = 60.0
RESUME_LIMIT = 3
# 理由のはっきりしない待ちは、この秒数続いてから予定を表示する（グラフの数字・当り履歴を待つ間も約20秒かかる）。
NOTICE_AFTER = 30.0
# 人が済ませる画面（人間認証・規約など）を見に行くのは、この秒数進んでいないときだけ（動いている間は調べない）。
PERSON_AFTER = 5.0
# サイトがアクセスを断った番号。時間を置く決まりなので、自動では読み込み直さない。
REFUSED = frozenset({403, 429})


class Resume:
    def __init__(self, clock=time.monotonic, now=datetime.now):
        self._lock, self._clock, self._now = threading.RLock(), clock, now
        self.begin()

    def begin(self):
        """自動取り込みを始めた・止めた。"""
        with self._lock:
            self.count = 0        # 新しいページを保存できないまま、続けて再開した回数
            self.target = None    # 開き直すページ（取り込んでいたページか、次に開くと決めたページ）
            self._page = self._next = self._loaded = None
            self._saved = set()
            self._resting = False
            self.alive()

    def alive(self):
        """動いている。止まった時間を数え直す（回数はそのまま）。"""
        with self._lock:
            self.reason, self.announced = None, False
            self._since, self._at = self._clock(), None

    def shown(self, url):
        """取り込むページを読めた。同じページを読み続けているだけなら、数え直さない。"""
        with self._lock:
            if url != self._page:
                self._page = self.target = url
                self._resting = False
                self.alive()

    def moving(self, url):
        """次に開くページが決まった。同じ移動を繰り返しているだけなら、数え直さない。"""
        with self._lock:
            if url != self._next:
                self._next = self.target = url
                self._resting = False
                self.alive()

    def loaded(self, url):
        """ページの読み込みが終わった。同じページが自分で読み込み直しているだけなら、数え直さない。はっきり止まったあと
        （Cookieの案内から入口へ戻したときなど）も、取り込むページを読めるまでは止まったままとみなす。"""
        with self._lock:
            if url != self._loaded:
                self._loaded = url
                if self.reason is None:
                    self.alive()

    def saved(self, page):
        """保存できた。始めてから初めて保存したページのときだけ、回数を0に戻す（同じ表を取り直しながら、読めない台を
        朝まで開き続けないため）。戻したときは、それまでの回数を返す。"""
        with self._lock:
            recovered = 0
            if page not in self._saved:
                self._saved.add(page)
                recovered, self.count = self.count, 0
            self.alive()
            return recovered

    def rest(self):
        """保存できて、次に開くページが無い（4円パチンコの台一覧など、利用者がページを選ぶ取り込み）。次のページまで数えない。"""
        with self._lock:
            self._resting = True

    def failed(self, reason):
        """はっきり止まった。同じ理由が続けて来ても、初めの時刻から数える。初めてなら True。"""
        with self._lock:
            if self.reason == reason:
                return False
            self._resting = False
            self.alive()
            self.reason = reason
            return True

    def reopened(self, url, automatic=True):
        """ページを読み込み直した。利用者が押したときは、回数に数えない。"""
        with self._lock:
            self.count += bool(automatic)
            self._page = self._loaded = None
            self._next = self.target = url
            self._resting = False
            self.alive()

    def waited(self):
        with self._lock:
            return 0.0 if self._resting else self._clock() - self._since

    def due(self):
        """止まったまま1分たったか。"""
        return self.waited() >= RESUME_DELAY

    def unexplained(self):
        """理由の分からない待ちが続いていて、まだ予定を出していないか。"""
        with self._lock:
            return self.reason is None and not self.announced and self.waited() >= NOTICE_AFTER

    def announce(self):
        with self._lock:
            self.announced = True

    def spent(self):
        """再開を使い切ったか。"""
        return self.count >= RESUME_LIMIT

    def plan(self):
        """画面に出す予定の文。止まっていなければ空。時刻は1回決めたら変えない。"""
        with self._lock:
            if self._resting or (self.reason is None and not self.announced):
                return ''
            if self._at is None:
                left = max(0.0, RESUME_DELAY - self.waited())
                self._at = f'{self._now() + timedelta(seconds=left):%H:%M}'
            if self.spent():
                return f'{RESUME_LIMIT}回読み込み直しました。{self._at}ごろまでに進まなければ止めます。'
            return f'{self._at}ごろ自動で再開します（{self.count + 1}/{RESUME_LIMIT}回目）。'
