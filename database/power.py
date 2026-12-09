"""PCのスリープの扱い（2026-11-06 利用者「取り込み中はスリープ禁止」「取り込み後問題なかったか確認し、5分後にスリープ」）。

- 取り込み窓（P’s CUBE）の自動取り込みがON（休憩・拒否のあとの待機中も）の間は、PCを自動でスリープさせない
  （`keep_awake`、Windows の SetThreadExecutionState。呼んだスレッドが終わると自動で解ける）。画面の消灯は止めない。
- 取り込み後にPCをスリープにする仕組み（11/6の「5分後にスリープ」）は、2026-11-22 利用者「自動スリープは取り消そう」でやめた。
  窓が閉じると日次学習・前向き検証が裏で動き始め、その途中で眠ると前向き検証の9:00の締切を逃すため（日次学習の
  8:00締切は2026-11-25に撤廃）。このアプリからは
  スリープにしない（Windowsの電源設定の自動スリープは、このアプリでは変えない）。
- 日次学習の計算中も、PCを自動でスリープさせない（2026-12-10 利用者の依頼、`awake_while`。上限15分で必ず解く）。
- Windows 以外では何もしない（試験・別の環境で止めない）。
"""
import contextlib
import sys
import threading

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def _kernel32():
    if sys.platform != 'win32':
        return None
    import ctypes
    return ctypes.windll.kernel32


def keep_awake(on, kernel32=None):
    """このスレッドが動いている間、PCを自動でスリープさせない（on=False で解く）。できたらTrue。"""
    kernel32 = kernel32 or _kernel32()
    if kernel32 is None:
        return False
    flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0)
    return bool(kernel32.SetThreadExecutionState(flags))


@contextlib.contextmanager
def awake_while(limit_seconds, *, kernel32=None, on_limit=None):
    """with の中の処理の間、PCを自動でスリープさせない。ただし limit_seconds で必ず解く（2026-12-10）。

    12/10 は日次学習で幸町の計算を始めた 01:08:39 にPCが眠り、保存が 06:44 の復帰後までずれた。
    スリープの禁止は、専用の裏のスレッドが持つ（SetThreadExecutionState はスレッドごとで、そのスレッドが
    終われば解ける）。中の処理が止まったままでも、上限の時間でこのスレッドが解いて終わるので、
    PCが眠れないままにはならない。画面の消灯は止めない。上限に達したら on_limit() を1回呼ぶ。
    """
    done = threading.Event()

    def hold():
        if not keep_awake(True, kernel32):
            return
        try:
            if not done.wait(limit_seconds) and on_limit is not None:
                try:
                    on_limit()
                except Exception:  # noqa: BLE001 - 記録の失敗でスリープの解除を止めない
                    pass
        finally:
            keep_awake(False, kernel32)

    holder = threading.Thread(target=hold, name='keep-awake', daemon=True)
    holder.start()
    try:
        yield
    finally:
        done.set()
        holder.join(5)

