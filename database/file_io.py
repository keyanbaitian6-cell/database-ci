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


_ATOMIC_JSON_TEMP = re.compile(r'\..*\.json-[a-z0-9_]{8}\.tmp', re.DOTALL)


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
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def atomic_copy(source, destination):
    with Path(source).open('rb') as source_file, atomic_writer(destination, binary=True) as out:
        shutil.copyfileobj(source_file, out)
    return Path(destination)


def remove_stale_temp_files(folder, *, older_than=3600, now=None, log_dir=None):
    """直下に残った古いJSON書き出し用の一時ファイルを消し、消した数を返す。"""
    cutoff = (time.time() if now is None else now) - older_than
    removed = 0
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if not _ATOMIC_JSON_TEMP.fullmatch(entry.name):
                    continue
                try:
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISREG(info.st_mode) and info.st_mtime < cutoff:
                        os.unlink(entry.path)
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


def cleanup_export_temp_files(data_dir, sync_folder):
    """PCの起動時に手元と同期先を片付け、削除数を合算する。"""
    removed = remove_stale_temp_files(data_dir, log_dir=data_dir)
    try:
        folder = sync_folder(data_dir)
    except OSError as error:
        error_log.record(data_dir, 'file_io.temp_cleanup.sync_folder', error)
        return removed
    if folder is not None and Path(folder) != Path(data_dir):
        removed += remove_stale_temp_files(folder, log_dir=data_dir)
    return removed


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
