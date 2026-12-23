"""一括取り込みの起動と終了を、PC本体のプロセスをまたいで管理する。"""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import sqlite3
import uuid


if os.name == 'nt':
    import ctypes
    from ctypes import wintypes

    _kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    _kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    _kernel.OpenProcess.restype = wintypes.HANDLE
    _kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    _kernel.WaitForSingleObject.restype = wintypes.DWORD
    _kernel.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
    _kernel.GetProcessTimes.restype = wintypes.BOOL
    _kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    _kernel.CloseHandle.restype = wintypes.BOOL

    def process_birth(pid):
        """実行中のプロセスの作成時刻。権限や照会の失敗は終了扱いにしない。"""
        query_and_synchronize = 0x1000 | 0x100000
        handle = _kernel.OpenProcess(query_and_synchronize, False, pid)
        if not handle:
            error = ctypes.get_last_error()
            if error == 87:  # ERROR_INVALID_PARAMETER（存在しないPID）
                return None
            raise ctypes.WinError(error)
        try:
            state = _kernel.WaitForSingleObject(handle, 0)
            if state == 0:  # WAIT_OBJECT_0（終了済み）
                return None
            if state != 258:  # WAIT_TIMEOUT（まだ実行中）
                raise ctypes.WinError(ctypes.get_last_error())
            created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
            if not _kernel.GetProcessTimes(handle, created, exited, kernel, user):
                raise ctypes.WinError(ctypes.get_last_error())
            return str((created.dwHighDateTime << 32) | created.dwLowDateTime)
        finally:
            _kernel.CloseHandle(handle)

else:
    def process_birth(pid):
        """Linuxのローカル試験用。起動IDとプロセス開始tickを含める。"""
        proc = Path('/proc')
        boot = (proc / 'sys/kernel/random/boot_id').read_text(encoding='ascii').strip()
        try:
            status = (proc / str(pid) / 'stat').read_text(encoding='utf-8', errors='replace')
        except FileNotFoundError:
            return None
        # comm が空白や括弧を含む場合がある。末尾の閉じ括弧の後が第3項（state）。
        fields = status.rsplit(')', 1)[1].split()
        if fields[0] in ('Z', 'X', 'x'):
            return None
        return f'{boot}:{fields[19]}'


@dataclass(frozen=True)
class Registration:
    window_id: str
    store: str
    day: str
    direction: str
    pid: int
    birth: str
    entered: int

    def poll(self):
        # 復元した窓では終了コードは不要。None は同じプロセスがまだ動いている場合だけ。
        return None if process_birth(self.pid) == self.birth else 0


class BulkRegistry:
    def __init__(self, folder):
        self.path = Path(folder) / 'windows.sqlite3'

    @contextmanager
    def _transaction(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=3, isolation_level=None)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('''CREATE TABLE IF NOT EXISTS windows (
                window_id TEXT PRIMARY KEY, store TEXT NOT NULL, day TEXT NOT NULL,
                direction TEXT NOT NULL, pid INTEGER NOT NULL, birth TEXT NOT NULL,
                entered INTEGER NOT NULL DEFAULT 0)''')
            db.execute('''CREATE TABLE IF NOT EXISTS peers (
                window_id TEXT NOT NULL, peer_id TEXT NOT NULL,
                PRIMARY KEY (window_id, peer_id))''')
            db.execute('CREATE TABLE IF NOT EXISTS backup_ready (window_id TEXT PRIMARY KEY)')
            db.execute('CREATE TABLE IF NOT EXISTS launchers (token TEXT PRIMARY KEY, pid INTEGER, birth TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS backup_batch (id INTEGER PRIMARY KEY, epoch INTEGER, completed INTEGER)')
            db.execute('INSERT OR IGNORE INTO backup_batch VALUES (1, 0, 0)')
            yield db

    def _read(self, sql, args=()):
        """読むだけのとき（2026-12-23）。書き込みの鍵を取らず、ほかの窓が登録中でも待たない（前は3秒で諦めて
        `database is locked` が残った）。表がまだ無い・書きかけの片付けが要るときだけ、今までの取引で読む。"""
        try:
            with closing(sqlite3.connect(self.path.resolve().as_uri() + '?mode=ro', uri=True, timeout=3)) as db:
                return db.execute(sql, args).fetchall()
        except sqlite3.OperationalError:
            with self._transaction() as db:
                return db.execute(sql, args).fetchall()

    @contextmanager
    def launching(self):
        """未起動の枠がある間は、先に終了した子をバックアップの最終窓にしない。"""
        token, pid = uuid.uuid4().hex, os.getpid()
        with self._transaction() as db:
            db.execute('INSERT INTO launchers VALUES (?, ?, ?)', (token, pid, process_birth(pid)))
        try:
            yield
        finally:
            with self._transaction() as db:
                db.execute('DELETE FROM launchers WHERE token=?', (token,))

    def mark_backup_ready(self, window_id):
        with self._transaction() as db:
            db.execute('INSERT OR IGNORE INTO backup_ready VALUES (?)', (window_id,))

    def backup_state(self):
        """保存子が全て終わったか。親が先に終了した場合もOSの生存確認で予約を解放する。"""
        with self._transaction() as db:
            for token, pid, birth in db.execute('SELECT * FROM launchers').fetchall():
                if process_birth(pid) != birth:
                    db.execute('DELETE FROM launchers WHERE token=?', (token,))
            launching = db.execute('SELECT 1 FROM launchers LIMIT 1').fetchone() is not None
            pending = db.execute('''SELECT 1 FROM windows w LEFT JOIN backup_ready b USING(window_id)
                WHERE b.window_id IS NULL LIMIT 1''').fetchone() is not None
            epoch, completed = db.execute('SELECT epoch, completed FROM backup_batch WHERE id=1').fetchone()
            return epoch, completed, pending, launching

    def backup_done(self, epoch):
        with self._transaction() as db:
            db.execute('UPDATE backup_batch SET completed=MAX(completed, ?) WHERE id=1', (epoch,))

    def launch(self, key, window_id, spawn):
        """空いた枠だけを起動。起動が確定するまで、他の親と起動された子は同じ鍵を待つ。"""
        with self._transaction() as db:
            # 2つの親が3時の直前・直後に同時予約しても、同じ枠は営業日をまたいで1窓だけ。
            rows = db.execute('SELECT * FROM windows WHERE store=? AND direction=?', (key[0], key[2]))
            if any(Registration(*row).poll() is None for row in rows):
                return None
            process = spawn()
            birth = process_birth(process.pid) if process.poll() is None else None
            # 元の Popen の終了も確認し、照会中にPIDが再利用された別プロセスを登録しない。
            if process.poll() is not None or birth is None:
                raise OSError('取り込み窓が起動直後に終了しました。')
            db.execute('INSERT INTO windows (window_id, store, day, direction, pid, birth) VALUES (?, ?, ?, ?, ?, ?)',
                       (window_id, *key, process.pid, birth))
            db.execute('UPDATE backup_batch SET epoch=epoch+1 WHERE id=1')
            # 補充した窓と既存窓の両方向へ実在するIDを記録する。終了監視でwindowsから外れた後も
            # 完了通知の関係は保持する（以前の窓のコマンド引数は変更できない）。
            for (peer_id,) in db.execute('SELECT window_id FROM windows WHERE store=? AND day=? AND window_id<>?',
                                         (key[0], key[1], window_id)).fetchall():
                db.executemany('INSERT OR IGNORE INTO peers VALUES (?, ?)',
                               ((window_id, peer_id), (peer_id, window_id)))
            return process

    def peer_ids(self, window_id):
        """同じ店舗・営業日で実際に起動した関連窓。補充後のIDも既存窓から参照できる。"""
        if not self.path.exists():
            return ()
        return tuple(row[0] for row in self._read('SELECT peer_id FROM peers WHERE window_id=?', (window_id,)))

    def admits(self, key, window_id):
        """親が記録を確定できなかった子は、ブラウザーを開く前に終了する。"""
        pid = os.getpid()
        with self._transaction() as db:
            row = db.execute('SELECT * FROM windows WHERE window_id=? AND store=? AND day=? AND direction=?',
                             (window_id, *key)).fetchone()
            if row is None:
                return False
            boot = Registration(*row)
            # Windows の venv は実際に Python を動かす子を起動する。呼出元は同じ登録済みプロセスか、その直接の子。
            if boot.entered or boot.pid not in (pid, os.getppid()) or boot.poll() is not None:
                return False
            db.execute('UPDATE windows SET pid=?, birth=?, entered=1 WHERE window_id=?',
                       (pid, process_birth(pid), window_id))
            return True

    def entries(self):
        if not self.path.exists():
            return []
        return [Registration(*row) for row in self._read('SELECT * FROM windows ORDER BY rowid')]

    def has_pending(self):
        if not self.path.exists():
            return False
        return bool(self._read('SELECT 1 FROM windows LIMIT 1'))

    def has_active_capture(self):
        """取り込みの起動予約または、保存を終える前の窓が実際に動いているか。"""
        if not self.path.exists():
            return False
        with self._transaction() as db:
            for pid, birth in db.execute('SELECT pid, birth FROM launchers'):
                if birth is not None and process_birth(pid) == birth:
                    return True
            rows = db.execute('''SELECT w.* FROM windows w LEFT JOIN backup_ready b USING(window_id)
                                 WHERE b.window_id IS NULL''')
            return any(Registration(*row).poll() is None for row in rows)

    def active_capture_stores(self):
        """保存を終える前の窓が実際に動いている店（2026-12-11 レビュー#3）。起動予約が残っていれば、どの店の窓が
        開くか分からないので None（呼ぶ側はメルヘンの原本の店を全部待つ）。"""
        if not self.path.exists():
            return set()
        with self._transaction() as db:
            for pid, birth in db.execute('SELECT pid, birth FROM launchers'):
                if birth is not None and process_birth(pid) == birth:
                    return None
            rows = db.execute('''SELECT w.* FROM windows w LEFT JOIN backup_ready b USING(window_id)
                                 WHERE b.window_id IS NULL''')
            return {entry.store for entry in map(lambda row: Registration(*row), rows) if entry.poll() is None}

    def finish(self, window_id):
        """終了を受け取れたかと、ほかに終了処理待ちの窓があるかを同じ取引で返す。"""
        with self._transaction() as db:
            row = db.execute('SELECT * FROM windows WHERE window_id=?', (window_id,)).fetchone()
            if row is not None:
                if Registration(*row).poll() is None:
                    return None  # 起動用プロセスの終了後も、引き継いだ実プロセスが動作中
                db.execute('DELETE FROM windows WHERE window_id=?', (window_id,))
            remaining = db.execute('SELECT 1 FROM windows LIMIT 1').fetchone() is not None
            return row is not None, remaining


class EmptyMachineTables:
    """台情報が空だったリンクを共有する。窓の起動・終了用台帳とはDBを分ける。"""

    def __init__(self, folder):
        self.path = Path(folder) / 'empty-tables.sqlite3'

    def remember(self, store, day, link, observed_at):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=1)) as db, db:
            db.execute('''CREATE TABLE IF NOT EXISTS empty_tables (
                store TEXT NOT NULL, day TEXT NOT NULL, link TEXT NOT NULL, observed_at REAL NOT NULL,
                PRIMARY KEY (store, day, link))''')
            db.execute('''INSERT INTO empty_tables VALUES (?, ?, ?, ?)
                ON CONFLICT(store, day, link) DO UPDATE SET observed_at=MAX(observed_at, excluded.observed_at)''',
                       (store, day, link, observed_at))

    def for_day(self, store, day):
        if not self.path.exists():
            return {}
        with closing(sqlite3.connect(self.path.resolve().as_uri() + '?mode=ro', uri=True, timeout=1)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='empty_tables'").fetchone() is None:
                return {}
            return dict(db.execute('SELECT link, observed_at FROM empty_tables WHERE store=? AND day=?', (store, day)))
