"""本体DB（data/database.sqlite3）を1回整理（VACUUM）し、書き込み方式を WAL にする。

2026-12-04 利用者「全部やるよ」（PCアプリを軽くする案①・⑤）。本体DB 509MB のうち約100MB（約2割）が空きの
ページで、書き出し前の写し・日次学習の写しが、その分も毎回写していた。整理すると約403MB になった（写しで実測）。

使い方（PCアプリと取り込み窓をすべて閉じてから。取り込みの時間帯は避ける）：
    database\\.venv\\Scripts\\python.exe database\\compact_database.py

- 先に data/backups/ へ整理前の写しを残す（SQLiteのバックアップ機能で取る一貫した写し）。
- 整理のあとに整合性を確かめ、表ごとの行数が写しと同じかを比べる。合わなければ知らせて終わる（写しは残る）。
- ほかの処理が本体DBを使っている最中なら、待たずに止める（本体DBは何も変えない）。
- 空き容量が足りなければ、何もせずに止める（写し・整理中の一時ファイル・控えで、多いときは本体DBのおよそ3倍が要る）。
"""
import argparse
import shutil
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

import core

ROOT = Path(__file__).resolve().parent
SPARE_BYTES = 64 * 1024 * 1024


class Refused(Exception):
    """整理を始めなかった（本体DBは変えていない）。"""


def _busy(error):
    return (getattr(error, 'sqlite_errorcode', 0) & 0xFF) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) \
        or 'locked' in str(error) or 'busy' in str(error)


def _counts(db):
    names = [name for (name,) in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    return {name: db.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in names}


def _pages(db):
    return tuple(db.execute(f'PRAGMA {name}').fetchone()[0] for name in ('page_count', 'freelist_count', 'page_size'))


def compact(path, backup_dir, *, now=None, disk_usage=shutil.disk_usage):
    """整理と WAL への切り替えをして、結果の dict を返す。始められなければ Refused。"""
    path = Path(path)
    if not path.is_file():
        raise Refused(f'{path} がありません')
    size = path.stat().st_size
    free = disk_usage(path.parent).free
    # 整理前の写し・整理中の一時DB・方式ごとの控え（ジャーナル／-wal）で、多いときは本体のおよそ3倍。
    need = size * 3 + SPARE_BYTES
    if free < need:
        raise Refused(f'空き容量が足りません（空き {free / 1e6:.0f}MB、要る量 約{need / 1e6:.0f}MB）')
    stamp = (now or datetime.now()).strftime('%Y%m%d-%H%M%S')
    backup = Path(backup_dir) / f'{path.stem}.pre-compact-{stamp}{path.suffix}'
    backup.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    with closing(sqlite3.connect(path, timeout=0, isolation_level=None)) as db:
        try:
            pages_before, free_before, page_size = _pages(db)
            with closing(sqlite3.connect(backup)) as target:
                db.backup(target)
        except sqlite3.OperationalError as error:
            backup.unlink(missing_ok=True)
            if _busy(error):
                raise Refused('ほかの処理が本体DBを使っています。PCアプリと取り込み窓を閉じてから流してください') from error
            raise
        with closing(sqlite3.connect(backup)) as copy:
            expected = _counts(copy)
        try:
            db.execute('VACUUM')
        except sqlite3.OperationalError as error:
            if _busy(error):
                raise Refused('ほかの処理が本体DBを使っています。PCアプリと取り込み窓を閉じてから流してください'
                              f'（整理前の写しは {backup} に残しました）') from error
            raise
        pages_after, free_after, _ = _pages(db)
        check = [row[0] for row in db.execute('PRAGMA integrity_check')]
        counts = _counts(db)
    wal = core.enable_wal(path)
    with closing(sqlite3.connect(path)) as db:
        mode = db.execute('PRAGMA journal_mode').fetchone()[0]
    return dict(backup=backup, seconds=time.perf_counter() - started,
                before_bytes=pages_before * page_size, before_free_bytes=free_before * page_size,
                after_bytes=pages_after * page_size, after_free_bytes=free_after * page_size,
                integrity=check, counts_match=counts == expected, counts=counts, expected=expected,
                wal=wal, journal_mode=mode)


def main(argv=None):
    parser = argparse.ArgumentParser(description='本体DBを1回整理（VACUUM）し、WAL にする')
    parser.add_argument('db', nargs='?', default=str(ROOT / 'data' / 'database.sqlite3'))
    parser.add_argument('--backup-dir', default=None, help='整理前の写しの置き場（既定は data/backups）')
    args = parser.parse_args(argv)
    path = Path(args.db)
    try:
        result = compact(path, Path(args.backup_dir) if args.backup_dir else path.parent / 'backups')
    except Refused as error:
        print(f'整理しませんでした：{error}')
        return 2
    print(f'整理前：{result["before_bytes"] / 1e6:.1f}MB（空き {result["before_free_bytes"] / 1e6:.1f}MB）')
    print(f'整理後：{result["after_bytes"] / 1e6:.1f}MB（空き {result["after_free_bytes"] / 1e6:.1f}MB）'
          f'、{result["seconds"]:.1f}秒')
    print(f'整合性：{"、".join(result["integrity"])}')
    print(f'行数：{"写しと同じ" if result["counts_match"] else "写しと違います"}'
          f'（{"、".join(f"{name} {count}" for name, count in result["counts"].items())}）')
    print(f'書き込み方式：{result["journal_mode"]}')
    print(f'整理前の写し：{result["backup"]}')
    ok = result['integrity'] == ['ok'] and result['counts_match'] and result['journal_mode'] == 'wal'
    if not ok:
        print('確かめが合いませんでした。PCアプリを開く前に、上の内容を知らせてください（整理前の写しは残っています）。')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
