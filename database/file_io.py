"""Publish complete local files without truncating the last good copy."""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import time

import error_log


_ATOMIC_JSON_TEMP = re.compile(r'\..*\.json(?:\.checking)?-[a-z0-9_]{8}\.tmp', re.DOTALL)
# 書き出して中身を確かめている途中のバックアップ（core.export_backup_or_rescue）。強制終了のときだけ残る。
_CHECKING_JSON = re.compile(r'\..*\.json\.checking', re.DOTALL)
# DBの写しを置く一時フォルダ（output_worker・core.snapshot_store・daily_learning_runtime）。中身は snapshot.sqlite3 だけ。
_SNAPSHOT_FOLDER = re.compile(r'database-(?:output|snapshot|daily-read)-[a-z0-9_]{8}')
_SNAPSHOT_FILE = re.compile(r'snapshot\.sqlite3(?:-wal|-shm|-journal)?')
LEFTOVER_AGE = 24 * 60 * 60   # 上の2つは、使っている最中のものに触らないよう1日を過ぎたものだけ片付ける（秒）
TEMP_CLEANUP_RETRY_MS = 2 * 60_000
TEMP_CLEANUP_INTERVAL_MS = 60 * 60_000

# Windows では、別のスレッド・別の窓が読んでいる最中のファイルへ置き換えると PermissionError（WinError 5・32）になる。
# 読む側はすぐ閉じるので、この秒数までは少しずつ待ってやり直す。設定（settings.json）を表で保存した瞬間に、裏の
# 書き出し（database-output）が同じ設定を読んでいて保存が落ちた（2026-12-03 CI 46998078245）。
SHARING_RETRY_SECONDS = 1.0
_SHARING_RETRY_STEP = 0.02


def retry_while_shared(action, seconds=None):
    """``action()`` を、PermissionError の間だけ ``seconds`` 秒まで待ってやり直す。待ちきれなければその例外を出す。"""
    deadline = time.monotonic() + (SHARING_RETRY_SECONDS if seconds is None else seconds)
    while True:
        try:
            return action()
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(_SHARING_RETRY_STEP)


@contextmanager
def atomic_writer(path, *, binary=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.' + path.name + '-', suffix='.tmp', dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'wb' if binary else 'w', **({} if binary else {'encoding': 'utf-8', 'newline': '\n'})) as out:
            yield out
            out.flush()
            os.fsync(out.fileno())
        # Same-directory rename: a reader sees the previous or the complete new file.
        retry_while_shared(lambda: os.replace(temporary, path))
    finally:
        temporary.unlink(missing_ok=True)


def atomic_copy(source, destination):
    with Path(source).open('rb') as source_file, atomic_writer(destination, binary=True) as out:
        shutil.copyfileobj(source_file, out)
    return Path(destination)


def remove_stale_temp_files(folder, *, older_than=3600, now=None, log_dir=None):
    """直下に残った古いJSON書き出し用の一時ファイルを消し、消した数を返す。
    確かめている途中のバックアップ（`.checking`）は1日を過ぎたものだけ（LEFTOVER_AGE、2026-12-23）。"""
    now = time.time() if now is None else now
    removed = 0
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if _ATOMIC_JSON_TEMP.fullmatch(entry.name):
                    cutoff = now - older_than
                elif _CHECKING_JSON.fullmatch(entry.name):
                    cutoff = now - max(older_than, LEFTOVER_AGE)
                else:
                    continue
                try:
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISREG(info.st_mode) and info.st_mtime < cutoff:
                        retry_while_shared(lambda: os.unlink(entry.path))
                        removed += 1
                except FileNotFoundError:
                    # 別の窓が書き出しや片付けを終えた場合は数えない。
                    pass
                except OSError as error:
                    if log_dir is not None:
                        error_log.record(log_dir, 'file_io.temp_cleanup', error)
    except FileNotFoundError:
        pass
    except OSError as error:
        if log_dir is not None:
            error_log.record(log_dir, 'file_io.temp_cleanup', error)
    return removed


def remove_stale_snapshot_folders(folder=None, *, now=None, log_dir=None):
    """強制終了で残ったDBの写し（1つで数百MB）のフォルダを消し、消した数を返す（2026-12-23）。

    ``folder`` は一時フォルダの場所（既定は %TEMP%）。名前が決まった形で、中が写しのファイルだけで、フォルダも中身も
    1日以上変わっていないものだけを消す。ほかのもの・リンクには触らない。"""
    cutoff = (time.time() if now is None else now) - LEFTOVER_AGE
    removed = 0

    def stale(info, kind):
        return kind(info.st_mode) and info.st_mtime < cutoff

    try:
        with os.scandir(tempfile.gettempdir() if folder is None else folder) as entries:
            places = [entry for entry in entries if _SNAPSHOT_FOLDER.fullmatch(entry.name)]
        for place in places:
            try:
                if not stale(place.stat(follow_symlinks=False), stat.S_ISDIR):
                    continue
                with os.scandir(place.path) as inside:
                    files = list(inside)
                if not all(_SNAPSHOT_FILE.fullmatch(f.name) and stale(f.stat(follow_symlinks=False), stat.S_ISREG)
                           for f in files):
                    continue
                for file in files:
                    os.unlink(file.path)
                os.rmdir(place.path)
                removed += 1
            except FileNotFoundError:
                pass   # 別の画面が先に片付けた
            except OSError as error:
                if log_dir is not None:
                    error_log.record(log_dir, 'file_io.snapshot_cleanup', error)
    except OSError as error:
        if log_dir is not None:
            error_log.record(log_dir, 'file_io.snapshot_cleanup', error)
    return removed


def start_snapshot_folder_cleanup(data_dir):
    """残ったDBの写しの片付けを裏のスレッドで始める。返す形は start_export_temp_cleanup と同じ。"""
    import threading
    result = {'removed': 0, 'sync_available': True}

    def run():
        result['removed'] = remove_stale_snapshot_folders(log_dir=data_dir)

    thread = threading.Thread(target=run, name='snapshot-folder-cleanup', daemon=True)
    thread.start()
    return thread, result


def cleanup_export_temp_files(data_dir, sync_folder):
    """PCの起動時に手元と同期先を片付け、削除数を合算する。日別バックアップの `backups` の中も見る
    （2026-12-23。直下だけを見ていて、書き終わらなかった一時ファイルが10個・約528MB残っていた）。"""
    def clean(folder):
        return sum(remove_stale_temp_files(place, log_dir=data_dir) for place in (Path(folder), Path(folder) / 'backups'))

    removed = clean(data_dir)
    try:
        folder = sync_folder(data_dir)
    except OSError as error:
        error_log.record(data_dir, 'file_io.temp_cleanup.sync_folder', error)
        return removed
    if folder is not None and Path(folder) != Path(data_dir):
        removed += clean(folder)
    return removed


def start_export_temp_cleanup(data_dir, sync_folder):
    """PCの起動時の片付けを裏のスレッドで始め、(スレッド, 結果) を返す。結果['removed'] に削除数が入る。

    同期フォルダの場所は、呼んだスレッド（表）で先に調べて渡す。調べるときに settings.json を開く（ドライブ文字が
    変わっていれば書き直すこともある）ので、裏で調べると、同じ時に起動時の同期が設定を保存したとき、Windows では
    開いているファイルを置き換えられず「アクセス拒否」で失敗した（2026-12-03 CI 46998078245、WinError 5）。
    裏のスレッドは、直下と `backups` の一時ファイルの名前と一覧の日時だけを見る（ほかのファイルは開かない）。"""
    import threading
    try:
        folder = sync_folder(data_dir)
    except OSError as error:
        error_log.record(data_dir, 'file_io.temp_cleanup.sync_folder', error)
        folder = None
    result = {'removed': 0, 'sync_available': folder is not None}

    def run():
        result['removed'] = cleanup_export_temp_files(data_dir, lambda _data_dir: folder)

    thread = threading.Thread(target=run, name='export-temp-cleanup', daemon=True)
    thread.start()
    return thread, result


def schedule_export_temp_cleanup(start, after, on_removed, closing):
    """起動時に加え、起動後に同期フォルダが使えるようになった場合も片付ける。"""
    def launch():
        if closing():
            return
        thread, result = start()

        def report():
            if closing():
                return
            if thread.is_alive():
                after(200, report)
                return
            if result['removed']:
                on_removed(result['removed'])
            interval = TEMP_CLEANUP_INTERVAL_MS if result['sync_available'] else TEMP_CLEANUP_RETRY_MS
            after(interval, launch)

        after(200, report)

    launch()


def write_notice(path, message):
    """取り込み窓（別プロセス）から親画面への1回だけの知らせ。書けなくても例外を出さず False を返す。"""
    import json
    from datetime import datetime
    try:
        with atomic_writer(path) as out:
            json.dump({'message': message, 'at': datetime.now().astimezone().isoformat(timespec='seconds')},
                      out, ensure_ascii=False)
        return True
    except OSError:
        return False


def take_notice(path):
    """`write_notice` の文を読んで消す。無い・読めないときは None（読めないファイルも消す）。"""
    import json
    path = Path(path)
    try:
        message = json.loads(path.read_text(encoding='utf-8')).get('message')
    except (OSError, ValueError, AttributeError):
        message = None
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass
    return message if isinstance(message, str) and message else None
