"""プロセスをまたぐ鍵（2026-12-05）。

PCアプリ（app.py）と、手で動かすバッチ（run_event_learning.cmd など）は別のプロセスなので、
threading.Lock では互いを止められない。ファイルの1バイト目に鍵をかけて見分ける。
鍵はOSが持つので、落ちたプロセスの鍵は残らない（backup_status.output_lock と同じ作り）。
"""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import time

# PCアプリが起動しているあいだ、ずっと鍵をかけておくファイル（data フォルダの中）。
APP_LOCK_NAME = 'pc-app.lock'

_kept: dict[str, object] = {}


def _open(path: Path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open('a+b')
    if handle.seek(0, os.SEEK_END) == 0:
        handle.write(b'0')
        handle.flush()
    return handle


def _try_lock(handle) -> bool:
    handle.seek(0)
    try:
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock(handle) -> None:
    handle.seek(0)
    if os.name == 'nt':
        import msvcrt
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(handle, fcntl.LOCK_UN)


@contextmanager
def held(path, timeout: float, *, on_wait=None, message: str = '別の処理が終わらないため、順番を待ちきれませんでした。'):
    """鍵を取れるまで待ってから中の処理をする。timeout 秒たっても取れなければ TimeoutError。
    on_wait は、待ち始めたときに1回だけ呼ぶ（バッチの画面に「待っています」と出すため）。"""
    deadline = time.monotonic() + timeout
    with _open(Path(path)) as handle:
        waited = False
        while not _try_lock(handle):
            if not waited:
                waited = True
                if on_wait is not None:
                    on_wait()
            if time.monotonic() >= deadline:
                raise TimeoutError(message)
            time.sleep(0.2)
        try:
            yield
        finally:
            _unlock(handle)


def is_locked(path) -> bool:
    """ほかの持ち主（別のプロセス、または同じプロセスの別の開き方）が鍵をかけているか。
    ファイルを開けず確かめられないときも True（鍵がかかっている側に倒す）。"""
    try:
        handle = _open(Path(path))
    except OSError:
        return True
    with handle:
        if _try_lock(handle):
            _unlock(handle)
            return False
        return True


def hold(path) -> bool:
    """待たずに鍵を取り、release まで持ち続ける。同じプロセスで2回呼んでも1つだけ持つ。
    ほかのプロセスが先に持っていて取れなければ False（そのときは何もしない）。"""
    path = Path(path)
    key = str(path.resolve())
    if key in _kept:
        return True
    handle = _open(path)
    if not _try_lock(handle):
        handle.close()
        return False
    _kept[key] = handle
    return True


def release(path) -> None:
    """hold で持った鍵を手放す。持っていなければ何もしない。"""
    handle = _kept.pop(str(Path(path).resolve()), None)
    if handle is None:
        return
    try:
        _unlock(handle)
    except OSError:
        pass  # 閉じれば OS が手放す
    finally:
        handle.close()


def hold_app(data_dir) -> bool:
    """PCアプリの起動中、data/pc-app.lock の鍵を持ち続ける。"""
    return hold(Path(data_dir) / APP_LOCK_NAME)


def release_app(data_dir) -> None:
    """hold_app で持った鍵を手放す（PCアプリを閉じたとき）。"""
    release(Path(data_dir) / APP_LOCK_NAME)


def app_running(data_dir) -> bool:
    """PCアプリ（app.py）が起動しているか。手で動かすバッチが、計算をPCアプリに任せるかを決めるのに使う。"""
    return is_locked(Path(data_dir) / APP_LOCK_NAME)
