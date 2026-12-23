"""台データオンライン（P-STATION 101200）の自動取り込みセッション。

機種一覧 → 台一覧（500G以上がある場合のみグラフ表示）→ SVGグラフ読取 → 保存 → 次の未取込機種。
通信はすべて表示ブラウザ内のリンク・ボタン操作のみ。独自HTTP取得・URL推測は行わない。
"""
from __future__ import annotations

from contextlib import ExitStack, closing, contextmanager
from datetime import date, datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import random
import re
import sqlite3
import threading
import time
from time import monotonic
from urllib.parse import parse_qsl, urlsplit

from anaslo_converter import read_catalog, suggestions
from browser_import import clean_overlay_layout
import daidata_import as source
from file_io import atomic_writer, write_notice
from pscube_import import (
    PscubeRandomCapture,
    PscubeStore,
    auto_backup,
    business_day,
    is_excluded_machine,
    recent_business_days,
    site777_final,
    site777_final_at,
)
import site777_absent
from site777_browser import Bridge, clean_window_id, notice_path

FINISHED_NAME = 'daidata-capture-finished.json'
LAST_STOP_NAME = 'daidata-last-stop.json'
BACKUP_NOTE_NAME = 'daidata-backup-note.json'
WAIT_NOTICE_NAME = 'daidata-wait-notice.json'
LAST_RUN_NAME = 'daidata-last-run.json'
BACKUP_DUE_NAME = 'daidata-backup-due.json'
WINDOWS_FOLDER = 'daidata-windows'
STAGING_FOLDER = 'daidata-staging'
BACKUP_LOCK_NAME = 'daidata-backup.lock'
SAVE_SERIAL_NAME = 'daidata-save-serial.json'
BACKUP_DONE_NAME = 'daidata-backup-done.json'
BACKUP_HANDOVER_NAME = 'daidata-backup-handover.json'

NAVIGATION_LIMIT = 90
HIDDEN_REMIND_SECONDS = 600
BACKUP_OK = 'バックアップ済み'
RESUME_DELAY = 180
RESUME_LIMIT = 5
STAGING_KEEP_DAYS = 14
MIN_SAVED_GAMES = 500
MAX_GRAPHLESS = 1
DB_WAIT = 30.0
BACKUP_LOCK_WAIT = 300.0

REASON_LABELS = {
    'graph_retry_limit': 'グラフ待ちの上限',
    'graph_retry_storage': 'グラフ待ち',
    'not_moved': '移動失敗（リンクで移動しない）',
    'navigation_timeout': '移動失敗（読み込みが終わらない）',
    'navigation_failed': '移動失敗（ページを読み込めない）',
    'access_denied': 'サイトがアクセスを断った',
    'agreement_required': '利用規約の確認が必要',
    'navigation_blocked': '対象外のページへの移動',
    'site_redirect': 'サイトが別のページへ転送',
    'capture_error': '読み取りの失敗',
    'card_error': '取り込みカードの失敗',
    'overlay_failed': '取り込みカードを出せない',
    'range_unknown': '次の日の機種一覧が分からない',
    'user_stop': '停止ボタン',
    'stopped': '停止',
}

RESUMABLE = frozenset({
    'not_moved', 'navigation_timeout', 'navigation_failed', 'capture_error',
    'graph_retry_limit', 'graph_retry_storage', 'card_error', 'overlay_failed',
    'range_unknown', 'site_redirect',
})

MACHINE_STARTS = {'tenth': 10, 'twentieth': 20}
DIRECTIONS = ('top', 'bottom', *MACHINE_STARTS)
DIRECTION_LABELS = {'top': '上から', 'bottom': '下から', 'tenth': '10機種目から', 'twentieth': '20機種目から'}

_low_thread_lock = threading.Lock()
_job_thread_lock = threading.Lock()
_backup_thread_lock = threading.Lock()
_serial_thread_lock = threading.Lock()


def graphless_limit(racks: int) -> int:
    """1機種でグラフなしにしてよい台数（未保存台数の半分、1〜2台なら1台）。"""
    return max(MAX_GRAPHLESS, int(racks) // 2)


def _model_slug(model_id: str) -> str:
    return hashlib.sha256(str(model_id).encode('utf-8')).hexdigest()[:16]


@contextmanager
def _file_lock(folder, name, thread_lock, timeout=DB_WAIT):
    path = Path(folder) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = monotonic() + timeout
    with thread_lock, path.open('a+b') as lock:
        if lock.seek(0, os.SEEK_END) == 0:
            lock.write(b'0')
            lock.flush()
        while True:
            lock.seek(0)
            try:
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if monotonic() >= deadline:
                    raise
                time.sleep(0.05)
        try:
            yield
        finally:
            lock.seek(0)
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_UN)


def _read_serial(path):
    try:
        value = json.loads(Path(path).read_text(encoding='utf-8')).get('serial')
    except (OSError, ValueError, AttributeError):
        return None
    return value if type(value) is int and value >= 0 else None


def _write_json(path, value):
    with atomic_writer(path) as out:
        out.write(json.dumps(value, ensure_ascii=False))


def next_save_serial(data_dir):
    folder = Path(data_dir)
    try:
        with _file_lock(folder, 'daidata-serial.lock', _serial_thread_lock):
            number = max(_read_serial(folder / SAVE_SERIAL_NAME) or 0, _read_serial(folder / BACKUP_DONE_NAME) or 0) + 1
            _write_json(folder / SAVE_SERIAL_NAME, {'serial': number})
            return number
    except OSError:
        return None


def current_save_serial(data_dir):
    folder = Path(data_dir)
    try:
        with _file_lock(folder, 'daidata-serial.lock', _serial_thread_lock):
            return _read_serial(folder / SAVE_SERIAL_NAME) or 0
    except OSError:
        return None


def backup_done_serial(data_dir):
    return _read_serial(Path(data_dir) / BACKUP_DONE_NAME)


def finish_backup(data_dir, serial):
    folder = Path(data_dir)
    if serial is not None:
        try:
            with _file_lock(folder, 'daidata-serial.lock', _serial_thread_lock):
                done = _read_serial(folder / BACKUP_DONE_NAME)
                if done is None or serial > done:
                    _write_json(folder / BACKUP_DONE_NAME, {'serial': serial})
        except OSError:
            pass
    for name in (BACKUP_DUE_NAME, BACKUP_HANDOVER_NAME):
        try:
            (folder / name).unlink(missing_ok=True)
        except OSError:
            pass


def _window_alive(state):
    from meruhen_bulk_registry import process_birth
    try:
        pid, birth = int(state['pid']), state['birth']
    except (KeyError, TypeError, ValueError):
        return False
    try:
        return birth is not None and process_birth(pid) == birth
    except OSError:
        return True


def open_windows(data_dir, exclude=None):
    found = {}
    folder = Path(data_dir) / WINDOWS_FOLDER
    try:
        paths = list(folder.glob('*.json'))
    except OSError:
        return found
    for path in paths:
        if path.stem == exclude:
            continue
        try:
            state = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if not isinstance(state, dict):
            continue
        if _window_alive(state):
            found[path.stem] = state
        else:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
    return found


def capturing_windows(data_dir, exclude=None):
    return sorted(name for name, state in open_windows(data_dir, exclude).items() if state.get('capturing'))


def backup_left_due(data_dir):
    return (Path(data_dir) / BACKUP_DUE_NAME).is_file() and not capturing_windows(data_dir)


class StaleRun(ValueError):
    """停止・再開の前に始まった古い処理。"""


def clean_reason(message):
    if not message:
        return None
    return re.sub(r'(?:https?|javascript):\S+', '（URL）', str(message))[:300]


def reason_code(value, default):
    return value if isinstance(value, str) and re.fullmatch(r'[a-z_]{1,40}', value) else default


# 過去の日を開いたら 404 だった機種を「その日には無い機種」として続けて飛ばす数。これより続いたらサイトの異常とみて止める。
MISSING_LIMIT = 5


class DaidataRandomCapture(PscubeRandomCapture):
    """台データオンラインの間隔：3〜5秒のランダム。"""
    LOW, HIGH = 3, 5


# 広告の配信元（2026-12-23 利用者「ひらくとすぐ広告でてくるけど、これをブロックすることって可能？」）。
# 自動取り込みがOFFの間（窓を開いた直後・止まったあと）も、ここだけは読み込まない。ONの間は今までどおり、
# 取り込みに要る対象店のページ以外を全部止める。2026-12-23 に一覧ページを1回開いて見えた通信先から作った。
# 表の並べ替え（jsdelivr・jquery）・字体・アクセス解析・台データオンライン自身は止めない。
AD_HOSTS = (
    'doubleclick.net', 'googlesyndication.com', 'adtrafficquality.google', 'amazon-adsystem.com',
    'flux-cdn.com', 'flux.jp', 'geniee.jp', 'genieesspv.jp', 'gsspcln.jp', 'gssprt.jp', 'gsspat.jp', 'glssp.net',
    'sp-gn.com', 'yads.c.yimg.jp', 'adnxs.com', 'criteo.com', 'criteo.net', 'creativecdn.com', 'rlcdn.com',
    'ladsp.com', 'ad-stir.com', 'adstirservice.com', 'id5-sync.com', 'fastclick.net', 'impact-ad.jp', 'adingo.jp',
    'im-apps.net', 'lmadps.jp', 'uncn.jp', 'inmobi.com', 'appier.net', 'ademon.net',
)


def is_ad(raw) -> bool:
    """広告の配信元への通信か。ホスト名だけで見る（URLの中の広告らしい文字では決めない）。"""
    try:
        host = (urlsplit(str(raw or '')).hostname or '').rstrip('.')
    except ValueError:
        return False
    return any(host == name or host.endswith('.' + name) for name in AD_HOSTS)


class Session(Bridge):
    def __init__(self, data_dir, log, *, now=None, store_factory=None, window_id=None):
        super().__init__(log)
        self._folder = Path(data_dir)
        self._window_id = clean_window_id(window_id)
        self._db_path = self._folder / 'pscube.sqlite3'
        self._now = now or (lambda: datetime.now(source.JST))
        self._store_factory = store_factory or (lambda path: PscubeStore(path, timeout=DB_WAIT))
        self._window = None
        self._state_lock = threading.Lock()
        self._work_lock = threading.Lock()
        self._day_switch = None   # (機種, 日)：日付の切り替えを頼んだばかりの組
        self._epoch = 0
        self._pace = DaidataRandomCapture()
        self._direction = 'top'
        self._opening = None      # (機種ID, 日)：過去の日のページを開くように頼んだ機種
        self._missing = {}        # (日, 機種ID) → 機種名。その日のページが無かった（404）機種
        self._missing_run = 0     # 続けて 404 だった数。台一覧を読めたら0に戻す
        self._return_at = None    # 404 のあと機種一覧へ戻る時刻
        self._return_epoch = None
        self._day_hist = {}   # 日 → サイトの日付の番号（hist_num。当日が0）。最後に開いた台一覧のもの
        self._enabled = False
        self._days = recent_business_days(self._now(), count=8)
        self._day = next((d for d in self._days if d < self._unfinished_from()), self._days[-1])
        self._today_ok = False
        self._until = None
        self._queue = []
        self._finished_days = []
        self._completed = None
        self._status = 'P-STATION（20円スロット）の機種一覧を開き、取り込む日付を確認してください。'
        self._models = {}
        self._listed = {}
        self._done = set()
        self._done_unfinished = set()
        self._updated = 0
        self._job = None
        self._added = 0
        self._kept = 0
        self._unknown = 0
        self._active_url = None
        self._pending_navigation = False
        self._pending_since = 0.0
        self._blocked_navigation = False
        self._blocked_url = None
        self._stage = None
        self._backup_due = self._backup_due_path().is_file()
        self._published = None
        self._last_save = None
        self._closing = False
        self._window_file_lock = threading.Lock()
        self._resume_at = None
        self._resume_label = None
        self._resume_plan = None
        self._resume_count = 0
        self._resume_serial = 0
        self._resume_reload_epoch = None
        self._own_saves = 0
        self._sao_wanted = False   # SAO（4円パチンコ、daidata_sao.py）のボタンが押された
        self._sao_busy = False
        self._sao_status = '確定した日のうち、まだ取っていない日を取り込みます（1日1ページ）。'
        self._hidden_since = None
        self._hidden_next_remind = None
        self._hidden_reminded = False
        self._hidden_wait_day = None
        self._run_start = self._run_until = None
        self._previous = None
        self._load_previous()
        self._prune_staging()

    def _write(self, path, value):
        with atomic_writer(path) as out:
            out.write(json.dumps(value, ensure_ascii=False))

    def _backup_due_path(self):
        return self._folder / BACKUP_DUE_NAME

    def _set_backup_due(self, due):
        self._backup_due = bool(due)
        try:
            if due:
                self._write(self._backup_due_path(), {'due': True})
            else:
                self._backup_due_path().unlink(missing_ok=True)
        except OSError:
            pass

    def _window_state_path(self):
        name = self._window_id or f'pid{os.getpid()}'
        return self._folder / WINDOWS_FOLDER / f'{name}.json'

    def _capturing(self):
        return bool(self._enabled or self._resume_at is not None)

    def _publish_window(self):
        from meruhen_bulk_registry import process_birth
        with self._window_file_lock:
            capturing = self._capturing()
            if self._closing or capturing == self._published:
                return False
            try:
                path = self._window_state_path()
                path.parent.mkdir(parents=True, exist_ok=True)
                self._write(path, {'pid': os.getpid(), 'birth': process_birth(os.getpid()), 'capturing': capturing,
                                   'at': self._now().isoformat(timespec='seconds')})
            except OSError:
                return False
            stopped = self._published is True and not capturing
            self._published = capturing
            return stopped

    def _mark_saved(self):
        self._set_backup_due(True)
        serial = next_save_serial(self._folder)
        self._last_save = serial if serial is not None else float('inf')

    def _saves_written(self):
        if self._last_save is None:
            return True
        done = backup_done_serial(self._folder)
        return done is not None and done >= self._last_save

    def _leave_windows(self):
        with self._window_file_lock:
            self._closing = True
            self._published = None
            try:
                self._window_state_path().unlink(missing_ok=True)
            except OSError:
                pass

    def _prune_staging(self):
        cutoff = (date.fromisoformat(self._days[0]) - timedelta(days=STAGING_KEEP_DAYS)).isoformat()
        removed = 0
        try:
            for path in (self._folder / STAGING_FOLDER).glob('*.json'):
                match = re.fullmatch(r'(\d{4}-\d{2}-\d{2})-(?:[0-9a-f]{16}|low|racks)\.json', path.name)
                if match and match[1] < cutoff:
                    path.unlink()
                    removed += 1
        except OSError:
            pass
        if removed:
            self._log.write('staging_pruned', removed=removed, before=cutoff)

    def note(self, payload):
        super().note(payload)
        try:
            data = json.loads(payload)
        except (TypeError, ValueError):
            return
        if not isinstance(data, dict):
            return
        kind = data.get('kind')
        if kind == 'graph_hidden':
            self._on_graph_hidden(data)
        elif kind == 'graph_visible':
            self._on_graph_visible(data)

    def _window_label(self):
        md = self._day[5:].replace('-', '/') if isinstance(self._day, str) and len(self._day) >= 10 else ''
        way = DIRECTION_LABELS.get(self._direction, '上から')
        return f'{md}・{way}' if md else way

    def _clear_hidden_wait(self):
        self._hidden_since = None
        self._hidden_next_remind = None
        self._hidden_reminded = False
        self._hidden_wait_day = None

    def _on_graph_hidden(self, data):
        with self._state_lock:
            if self._hidden_since is not None:
                return
            now_mono = monotonic()
            self._hidden_since = now_mono
            self._hidden_next_remind = now_mono + HIDDEN_REMIND_SECONDS
            self._hidden_reminded = False
            self._hidden_wait_day = data.get('day') or self._day
            label = self._window_label()
            stamp = f'{self._now():%H:%M}'
        message = (f'{stamp} 窓が最小化されているため、グラフの読み込みを待っています（{label}・このままでは進みません）。'
                   'タスクバーから窓を元に戻すと続きます（ほかの窓の後ろに置くのは問題ありません）。')
        write_notice(notice_path(self._folder, WAIT_NOTICE_NAME, self._window_id), message)

    def _on_graph_visible(self, data):
        with self._state_lock:
            if self._hidden_since is None:
                return
            reminded = self._hidden_reminded
            self._clear_hidden_wait()
            label = self._window_label()
            stamp = f'{self._now():%H:%M}'
        path = notice_path(self._folder, WAIT_NOTICE_NAME, self._window_id)
        if not reminded and path.exists():
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            return
        write_notice(path, f'{stamp} 窓が戻ったため、グラフの読み込みを続けます（{label}）。')

    def _check_hidden_wait(self):
        with self._state_lock:
            if self._hidden_since is None or self._hidden_next_remind is None:
                return None
            now_mono = monotonic()
            if now_mono < self._hidden_next_remind:
                return None
            minutes = max(1, int((now_mono - self._hidden_since) // 60))
            self._hidden_next_remind = now_mono + HIDDEN_REMIND_SECONDS
            self._hidden_reminded = True
            day, label = self._hidden_wait_day, self._window_label()
            stamp = f'{self._now():%H:%M}'
        message = (f'{stamp} 窓が最小化されたまま約{minutes}分待っています（{label}）。'
                   'タスクバーから窓を元に戻すと続きます。')
        write_notice(notice_path(self._folder, WAIT_NOTICE_NAME, self._window_id), message)
        self._log.write('graph_hidden_waiting', minutes=minutes, day=day)
        return message

    def _layout(self):
        path = self._folder / 'daidata-overlay-layout.json'
        try:
            return clean_overlay_layout(json.loads(path.read_text(encoding='utf-8')))
        except (OSError, ValueError):
            return {}

    def save_overlay_layout(self, raw):
        try:
            value = clean_overlay_layout(json.loads(raw))
        except (TypeError, ValueError):
            return {}
        try:
            self._write(self._folder / 'daidata-overlay-layout.json', value)
        except OSError:
            pass
        return value

    def _unfinished_from(self, now=None):
        now = now or self._now()
        day = business_day(now)
        if now >= site777_final_at(day):
            day = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
        return day

    @staticmethod
    def _unfinished(days, first):
        return [d for d in days if d and d >= first]

    @staticmethod
    def _counts_as_saved(r):
        src = r.get('source_site')
        if src == 'anaslo':
            return False
        if src in ('site777', 'daidata'):
            return site777_final(r)
        return True

    def state(self):
        self._watch_navigation()
        with self._state_lock:
            return {
                'enabled': self._enabled,
                'epoch': self._epoch,
                'day': self._day,
                'until': self._until,
                'queue': list(self._queue),
                'finished_days': list(self._finished_days),
                'days': self._days,
                'status': self._status,
                'added': self._added,
                'kept': self._kept,
                'ready': self._pace.due() is not None and not self._pending_navigation,
                'navigating': self._pending_navigation,
                'unknown_graphs': self._unknown,
                'direction': self._direction,
                'resume_at': self._resume_label if self._resume_at else None,
                'resume_serial': self._resume_serial,
                'previous': self._previous,
                'unfinished_from': self._unfinished_from(),
                'today_ok': self._today_ok,
            }

    # ---- 設定付きパチンコSAO（daidata_sao.py、2026-12-23）。スロットの取り込みとは別に、見張りのスレッドで動く。
    def sao_state(self):
        return {'busy': self._sao_wanted or self._sao_busy, 'status': self._sao_status}

    def start_sao(self):
        if self._capturing():
            self._sao_status = 'スロットの自動取り込み中です。終わったあとに、続けてSAOも取り込みます。'
        elif not self._sao_busy:
            self._sao_wanted = True
            self._sao_status = 'SAOを取り込んでいます…'
        return self.sao_state()

    def _sao_due(self):
        return self._sao_wanted and not self._sao_busy and not self._capturing()

    def _run_sao(self, open_page, cancelled=lambda: False, **options):
        """SAOの、確定した（23:30を過ぎた）営業日のうちまだの日を取り込む。結果の一言（取る日が無ければ None）。"""
        import daidata_sao
        self._sao_wanted, self._sao_busy = False, True
        self._sao_status = 'SAOを取り込んでいます…'
        text = None
        try:
            first = self._unfinished_from()
            days = [d for d in recent_business_days(self._now(), count=daidata_sao.DAYS) if d < first]
            text = daidata_sao.collect(open_page, self._folder, days, self._log, now=self._now,
                                       known={d: int(h) for d, h in self._day_hist.items()}, cancelled=cancelled, **options)
        except Exception as error:  # noqa: BLE001 - SAOの失敗でスロットの完了を止めない
            # 取り終えた日を確かめられなかった（記録のファイルが壊れた・使用中など）。「取り込み済み」とは出さない（2026-12-23）。
            self._log.write('sao_failed', error=f'{type(error).__name__}: {error}'[:200])
            text = f'SAO：記録を確かめられなかったため、取り込んでいません（{type(error).__name__}）。'
        finally:
            self._sao_status = text or 'SAOは、確定した日まで取り込み済みです。'
            self._sao_busy = False
        return text

    def _save_run(self, stopped=None, completed=False, remaining=None, locked=False):
        if not locked:
            with self._state_lock:
                return self._save_run(stopped, completed, remaining, locked=True)
        if self._run_start is None:
            return None
        if remaining is None:
            remaining = [] if completed else [self._day, *self._queue]
        data = {
            'at': self._now().isoformat(timespec='minutes'),
            'start': self._run_start,
            'until': self._run_until,
            'finished_days': list(self._finished_days),
            'remaining': list(remaining),
            'direction': self._direction,
            'stopped': stopped,
            'completed': bool(completed),
        }
        try:
            self._write(self._folder / LAST_RUN_NAME, data)
        except (OSError, ValueError, TypeError):
            pass
        return None

    def _load_previous(self):
        try:
            data = json.loads((self._folder / LAST_RUN_NAME).read_text(encoding='utf-8'))
            start, until, at = data['start'], data.get('until') or data['start'], datetime.fromisoformat(data['at'])
            finished = [str(d) for d in data.get('finished_days', [])]
            remaining = [str(d) for d in data.get('remaining', [])]
            for value in (start, until, *remaining):
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError(value)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return
        md = lambda d: d[5:].replace('-', '/')  # noqa: E731
        span = md(start) if start == until else f'{md(start)}〜{md(until)}'
        head = f'前回（{at:%m/%d %H:%M}）：{span}'
        if data.get('completed'):
            self._previous = f'{head}を最後まで取り込みました。'
            return
        why = (f'【{data["stopped"]}】' if isinstance(data.get('stopped'), str) and data['stopped']
               else '（止まった理由の記録なし。取り込み中に窓を閉じたなど）')
        text = f'{head}を取り込む途中で止まりました{why}。済み：{"、".join(finished) or "なし"}。'
        if remaining and all(d in self._days for d in remaining):
            ordered = sorted(remaining)
            self._day, self._queue = ordered[0], ordered[1:]
            self._until = ordered[-1] if len(ordered) > 1 else None
            if data.get('direction') in DIRECTIONS:
                self._direction = data['direction']
            rest = md(ordered[0]) if len(ordered) == 1 else f'{md(ordered[0])}〜{md(ordered[-1])}'
            text += f'残りの{rest}を選んであります（開始を押すと続きから。保存済みの台は飛ばします）。'
        elif remaining:
            text += f'残りの{"、".join(md(d) for d in remaining)}には、掲載が終わった日があります。日付を選び直してください。'
        self._previous = text

    def _watch_navigation(self):
        with self._state_lock:
            if not self._pending_navigation or monotonic() - self._pending_since < NAVIGATION_LIMIT:
                return
            was_on = self._enabled
            self._pending_navigation = False
            self._pending_since = 0.0
            self._enabled = False
            self._pace.configure(False, 15)
            self._epoch += 1
            self._status = 'ページの読み込みが終わらないため停止しました。画面を確認してください。'
        self._stopped('navigation_timeout', self._status, was_on=was_on)

    def _loaded(self):
        with self._state_lock:
            if not self._returning():   # 404 のページは読まず、機種一覧へ戻るまで「移動中」のままにする
                self._pending_navigation = False
                self._pending_since = 0.0
            self._blocked_navigation = False
            self._blocked_url = None
        self._pace.loaded()   # 間隔は読み込みが終わってから数える（応答が遅いときに続けて開かない）

    def _navigation_done(self, ok, status=None, error=None):
        cancelled = 'OperationCanceled' in str(error or '')
        with self._state_lock:
            if self._blocked_navigation:
                self._blocked_navigation = False
                return
            if not ok and cancelled:
                return   # 別の移動に置き換わっただけ。待っている移動はそのまま見張る（90秒で navigation_timeout）
            self._pending_navigation = False
            self._pending_since = 0.0
            if ok or not self._enabled:
                return
            if status == 404 and self._skip_missing():
                return
            self._enabled = False
            self._pace.configure(False, 15)
            self._epoch += 1
            detail = f'HTTP {status}' if status and status >= 400 else (error or '読み込み失敗')
            # 403・429 はサイトがアクセスを断った印。自動でつなぎ直さない（CAPTURE_APP_DEVELOPMENT.md）。
            denied = status in (403, 429)
            self._status = (f'サイトがアクセスを断ったため停止しました（{detail}）。自動では再開しません。'
                            '窓を閉じて、時間をおいてください。' if denied else
                            f'ページを読み込めなかったため停止しました（{detail}）。画面を確認してください。')
        self._stopped('access_denied' if denied else 'navigation_failed', self._status,
                      status=status, error=error, was_on=True)

    def _skip_missing(self):
        """過去の日のページが 404 だった機種を飛ばす（_state_lock の中で呼ぶ）。飛ばしたら True。

        2026-12-23：12/21に入った機種の12/20のページはサイトに無く 404 になる。止まって再開しても同じページを
        開き直すだけで、その先の機種へ進めなかった。機種一覧へ1回戻り、次の機種から続ける。"""
        model, day = self._opening or (None, None)
        machine = self._models.get(model)
        if not machine or day != self._day or self._missing_run >= MISSING_LIMIT:
            return False
        self._opening = None
        self._missing_run += 1
        self._missing[(day, model)] = machine['name']
        self._done.add(model)
        self._job = None
        self._pending_navigation = True
        self._pending_since = monotonic()
        self._return_at = monotonic() + random.uniform(DaidataRandomCapture.LOW, DaidataRandomCapture.HIGH)
        self._return_epoch = self._epoch
        self._status = (f'{machine["name"]}：{day[5:].replace("-", "/")}のページがサイトに無いため飛ばしました'
                        '（その日にまだ無かった機種など）。機種一覧へ戻ります。')
        self._log.write('machine_missing', day=day, model=model, status=404, run=self._missing_run)
        return True

    def _returning(self):
        return self._return_at is not None and self._enabled and self._return_epoch == self._epoch

    def _return_if_due(self):
        """404 のあと、ふだんと同じ間隔を空けて機種一覧へ戻る時刻なら True（1回だけ）。"""
        with self._state_lock:
            if not self._returning():
                self._return_at = None
                return False
            if monotonic() < self._return_at:
                return False
            self._return_at = None
            self._pending_since = monotonic()
            return True

    def _missing_text(self):
        names = [name for (day, _), name in self._missing.items() if day == self._day]
        return f'・この日のページが無い機種{len(names)}（{"、".join(names)}）' if names else ''

    def _allowed_while_auto(self, raw) -> bool:
        # 店舗トップ・貸玉一覧には取り込みカードが出ない。自動中に移ると無言で止まるので通さない。
        try:
            return source.page_kind(source.source_url(raw)) in ('index', 'list', 'graphs')
        except (TypeError, ValueError):
            return False

    def _navigation_starting(self, raw, redirected=False) -> bool:
        with self._state_lock:
            enabled = self._enabled
            protected = enabled or self._blocked_navigation
        if not protected:
            return True
        u = urlsplit(str(raw or ''))
        path = u.path.rstrip('/') or '/'
        if u.scheme == 'https' and u.netloc == 'daidata.goraggio.com' and path == source.ACCEPT_PATH:
            if not enabled:
                return True
            with self._state_lock:
                self._enabled = False
                self._pace.configure(False, 15)
                self._epoch += 1
                self._pending_navigation = False
                self._status = '利用規約の確認画面です。内容を確認して同意ボタンを押してから再開してください。'
            self._stopped('agreement_required', self._status, was_on=True)
            return True  # 規約画面自体は表示する
        if self._allowed_while_auto(raw):
            return True
        with self._state_lock:
            if not self._enabled:
                return False   # 止めた直後の続きの転送。止めた理由はそのまま残す
            self._blocked_navigation = True
            self._blocked_url = raw
            self._pending_navigation = False
            self._pending_since = 0.0
            self._enabled = False
            self._pace.configure(False, 15)
            self._epoch += 1
            if redirected:
                self._status = 'サイトが対象外のページへ転送したため、移動を止めました。'
                code = 'site_redirect'
            else:
                self._status = '対象外のページへの移動を止めて停止しました。P-STATIONの20円スロットの画面を確認してください。'
                code = 'navigation_blocked'
        self._stopped(code, self._status, was_on=True)
        return False

    def _document_allowed(self, raw) -> bool:
        with self._state_lock:
            protected = self._enabled or self._blocked_navigation
        if not protected:
            return not is_ad(raw)   # 自動取り込みの前後も、広告だけは読み込まない（2026-12-23）
        if self._allowed_while_auto(raw):
            return True
        u = urlsplit(str(raw or ''))
        path = u.path.rstrip('/')
        if u.scheme == 'https' and u.netloc == 'daidata.goraggio.com' and path in (source.ACCEPT_PATH, f'/{source.HALL}/unit_list/graph'):
            return True
        return False

    def _stopped(self, code, message, *, was_on=False, left_days=None, **extra):
        code = reason_code(code, 'stopped')
        label = REASON_LABELS.get(code, '停止')
        clean = clean_reason(message) or label
        self._log.write('auto_off', reason=code, label=label, stage=self._stage, day=self._day,
                        message=clean, **extra)
        with self._state_lock:
            self._clear_hidden_wait()
            if code in RESUMABLE and was_on and self._resume_count < RESUME_LIMIT:
                self._resume_count += 1
                self._resume_at = monotonic() + RESUME_DELAY
                at = self._now() + timedelta(seconds=RESUME_DELAY)
                self._resume_label = f'{at:%H:%M}'
                self._resume_plan = {
                    'day': self._day, 'until': self._until, 'direction': self._direction,
                    'today_ok': self._today_ok, 'reason': code,
                }
                self._status = (f'{clean} {self._resume_label}に自動で再開します'
                                f'（{self._resume_count}/{RESUME_LIMIT}回目）。')
                stop_text = f'{self._now():%H:%M} 停止【{label}】→ {self._resume_label}に自動再開予定'
            else:
                self._resume_at = None
                self._resume_label = None
                self._resume_plan = None
                if code in RESUMABLE and was_on:
                    clean = f'{clean} 自動の再開を{RESUME_LIMIT}回続けても進まなかったため、これ以上は再開しません。'
                    self._status = clean
                stop_text = f'{self._now():%H:%M} 停止【{label}】：{clean}'
        write_notice(notice_path(self._folder, LAST_STOP_NAME, self._window_id), stop_text)
        self._save_run(stopped=label, remaining=left_days)

    def _resume_if_due(self):
        with self._state_lock:
            if (self._enabled or self._resume_at is None or monotonic() < self._resume_at
                    or self._work_lock.locked()):
                return None
            plan = self._resume_plan or {}
            self._resume_at = None
            self._resume_label = None
            self._resume_plan = None
            self._resume_serial += 1
            self._epoch += 1
            self._resume_reload_epoch = self._epoch
            self._enabled = True
            self._pace.configure(True, 15)
            self._pending_navigation = True
            self._pending_since = monotonic()
            self._status = f'自動で再開します（{self._resume_count}/{RESUME_LIMIT}回目）。表示中のページを読み込み直しています…'
            target_url = self._window.get_current_url() if self._window else None
            if plan.get('direction') in DIRECTIONS:
                self._direction = plan['direction']
        self._log.write('auto_resume', attempt=self._resume_count, serial=self._resume_serial, day=self._day)
        return target_url

    def _resume_reload_ok(self):
        with self._state_lock:
            return self._enabled and self._resume_reload_epoch == self._epoch

    def pause(self, message=None, reason=None, retries=None):
        with self._state_lock:
            was_on = self._enabled or self._resume_at is not None
            self._enabled = False
            self._resume_at = None
            self._resume_label = None
            self._resume_plan = None
            self._pace.configure(False, 15)
            self._epoch += 1
            self._pending_navigation = False
            self._pending_since = 0.0
            self._clear_hidden_wait()
            code = reason_code(reason, 'user_stop' if not message else 'stopped')
            if message:
                self._status = str(message)
            else:
                self._status = '自動取り込みを停止しました。'
        if was_on or reason:
            self._stopped(code, self._status, was_on=was_on and code != 'user_stop',
                          **({'retries': retries} if retries is not None else {}))
        return self.state()

    def configure(self, enabled, day=None, until=None, direction=None, today_ok=False):
        now = self._now()
        with self._state_lock:
            self._days = recent_business_days(now, count=8)
            first = day if day in self._days else self._day
            if first not in self._days:
                first = self._days[0]
            end = until if until in self._days else first
            ordered = sorted({d for d in self._days if min(first, end) <= d <= max(first, end)})
            unfinished = self._unfinished(ordered, self._unfinished_from(now))
            if enabled and unfinished and not today_ok:
                raise ValueError('まだ確定していない日が含まれています。カードの確認から開始してください。')
            self._epoch += 1
            self._resume_at = None
            self._resume_label = None
            self._resume_plan = None
            self._resume_count = 0
            self._completed = None
            self._previous = None
            self._day_switch = None
            self._opening = None
            self._missing.clear()
            self._missing_run = 0
            self._pending_navigation = False
            self._pending_since = 0.0
            self._blocked_navigation = False
            self._blocked_url = None
            self._clear_hidden_wait()
            if direction in DIRECTIONS:
                self._direction = direction
            old_day = self._day
            self._day = ordered[0]
            self._queue = ordered[1:]
            self._until = ordered[-1] if len(ordered) > 1 else None
            self._today_ok = bool(today_ok) or not unfinished
            if self._day != old_day:
                self._done.clear()
                self._done_unfinished.clear()
                self._job = None
                self._added = self._kept = self._unknown = self._updated = 0
            elif self._day < self._unfinished_from(now) and self._done_unfinished:
                self._done -= self._done_unfinished
                self._done_unfinished.clear()
            self._enabled = bool(enabled)
            self._pace.configure(self._enabled, 15)
            if self._enabled:
                self._run_start = ordered[0]
                self._run_until = ordered[-1]
                self._finished_days = []
                way = DIRECTION_LABELS.get(self._direction, '上から')
                span = ordered[0] if len(ordered) == 1 else f'{ordered[0]}〜{ordered[-1]}'
                self._status = f'自動取り込みON（{span}・{way}）。次の処理を待っています…'
                self._save_run(locked=True)
            else:
                self._status = f'対象日：{self._day}' + (f'〜{self._until}' if self._until else '')
        return self.state()

    def _check(self, epoch):
        with self._state_lock:
            if epoch != self._epoch:
                raise StaleRun('取り込みの設定が変わったため停止しました。')

    def _low_path(self, day=None):
        return self._folder / STAGING_FOLDER / f'{day or self._day}-low.json'

    def _low_racks(self, day=None):
        try:
            data = json.loads(self._low_path(day).read_text(encoding='utf-8'))
            if isinstance(data, dict):
                return {str(k): {int(r) for r in v} for k, v in data.items() if isinstance(v, list)}
        except (OSError, ValueError, TypeError):
            pass
        return {}

    def _remember_low(self, model, racks, at=None):
        if not racks or self._day >= self._unfinished_from(at or self._now()):
            return False
        path = self._low_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with _file_lock(self._folder, 'daidata-low.lock', _low_thread_lock):
                data = self._low_racks()
                old = set(data.get(model, set()))
                merged = sorted(old | {int(r) for r in racks})
                if set(merged) == old:
                    return False
                data[model] = merged
                self._write(path, {k: sorted(v) for k, v in data.items()})
                return True
        except OSError:
            return False   # 書けなくても取り込みは続ける（次にその機種を開き直すだけ）

    def _known_path(self, day=None):
        return self._folder / STAGING_FOLDER / f'{day or self._day}-racks.json'

    def _known_racks(self, day=None):
        """その日に台一覧を開いた機種の、全台の台番号（機種ID → 集合）。

        このサイトの機種一覧には台数が無い（2026-12-22、60機種すべて不明）。台数が分からないと「済み」を判断できず、
        続きから取り込むたびに保存済みの機種も全部開き直していたので、1度開いた機種の台番号を控える。"""
        try:
            data = json.loads(self._known_path(day).read_text(encoding='utf-8'))
            if isinstance(data, dict):
                return {str(k): {int(r) for r in v} for k, v in data.items() if isinstance(v, list) and v}
        except (OSError, ValueError, TypeError):
            pass
        return {}

    def _remember_known(self, model, racks, at=None):
        # 確定前の日は台数が増えうるので控えない（確定後に開き直す）。
        if not racks or self._day >= self._unfinished_from(at or self._now()):
            return
        path, racks = self._known_path(), sorted({int(r) for r in racks})
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with _file_lock(self._folder, 'daidata-low.lock', _low_thread_lock):
                data = self._known_racks()
                if sorted(data.get(model, ())) == racks:
                    return
                data[model] = racks
                self._write(path, {k: sorted(v) for k, v in data.items()})
        except OSError:
            pass   # 書けなくても取り込みは続ける（次にその機種を開き直すだけ）

    def _remember_absent(self, model, machine, racks, at=None):
        if self._day >= self._unfinished_from(at or self._now()):
            return
        try:
            # サイトセブンの窓と同じファイルへ書くので、鍵も同じものを使う（別の鍵だと片方の書き込みが消える）。
            with _file_lock(self._folder, 'site777-low.lock', _low_thread_lock):
                site777_absent.remember(self._folder, self._day, f'dd:{model}', machine, racks)
        except (OSError, ValueError):
            pass

    def _job_path(self, model):
        return self._folder / STAGING_FOLDER / f'{self._day}-{_model_slug(model)}.json'

    def _read_job(self, model):
        with _file_lock(self._folder, 'daidata-job.lock', _job_thread_lock):
            try:
                data = json.loads(self._job_path(model).read_text(encoding='utf-8'))
                return data if isinstance(data, dict) else {}
            except (OSError, ValueError):
                return {}

    def _write_job(self, model, job):
        path = self._job_path(model)
        path.parent.mkdir(parents=True, exist_ok=True)
        with _file_lock(self._folder, 'daidata-job.lock', _job_thread_lock):
            self._write(path, job)

    def _occupied(self):
        if not self._db_path.is_file():
            return set()
        with closing(sqlite3.connect(self._db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=DB_WAIT)) as db:
            return {r['rack'] for r in (json.loads(row[0]) for row in db.execute(
                "SELECT payload FROM records WHERE json_extract(payload,'$.store')=? "
                "AND json_extract(payload,'$.rate')='20' AND json_extract(payload,'$.day')=?",
                (source.SHOP, self._day))) if self._counts_as_saved(r)}

    def _saved_racks(self):
        if not self._db_path.is_file():
            return set()
        with closing(sqlite3.connect(self._db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=DB_WAIT)) as db:
            rows = [json.loads(r[0]) for r in db.execute(
                "SELECT payload FROM records WHERE json_extract(payload,'$.store')=? "
                "AND json_extract(payload,'$.rate')='20' AND json_extract(payload,'$.day')=?",
                (source.SHOP, self._day))]
        return {r['rack'] for r in rows if not is_excluded_machine(r.get('machine')) and self._counts_as_saved(r)}

    def _machine_counts(self, models):
        rows = []
        if self._db_path.is_file():
            with closing(sqlite3.connect(self._db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=DB_WAIT)) as db:
                rows = [json.loads(r[0]) for r in db.execute(
                    "SELECT payload FROM records WHERE json_extract(payload,'$.store')=? "
                    "AND json_extract(payload,'$.rate')='20' AND json_extract(payload,'$.day')=?",
                    (source.SHOP, self._day))]
        rows = [r for r in rows if self._counts_as_saved(r) and not is_excluded_machine(r.get('machine'))]
        by_name = {}
        racks = {}
        known, saved = self._known_racks(), {r['rack'] for r in rows}
        for r in rows:
            by_name.setdefault(r.get('machine'), set()).add(r['rack'])
            if r.get('source_site') == 'daidata':
                try:
                    model = dict(parse_qsl(urlsplit(r.get('source_url') or '').query)).get('model')
                except (TypeError, ValueError):
                    model = None
                if model:
                    racks.setdefault(model, set()).add(r['rack'])
        for model, low in self._low_racks().items():
            racks.setdefault(model, set()).update(low)
            saved |= low
        catalog = read_catalog(self._db_path) if by_name else []
        result = {}
        for model, m in models.items():
            name = suggestions(m['name'], catalog)['automatic'] or m['name']
            done, total = racks.get(model, set()) | by_name.get(name, set()), m.get('count')
            if type(total) is not int and model in known:
                # 台一覧を開いたときの全台が、保存済みか500G未満・データなしなら済み（_build_job の「取り込む台なし」と同じ）。
                done, total = known[model] & saved, len(known[model])
            result[model] = (
                len(done),
                total,
                is_excluded_machine(name) or is_excluded_machine(m['name']),
            )
        return result

    def _covered_models(self):
        return {model: count for model, (done, count, _) in self._machine_counts(self._models).items()
                if type(count) is int and count >= 1 and done >= count}

    def machine_status(self, raw):
        try:
            machines = json.loads(raw).get('machines')
            models = {str(m['model_id']): {'name': str(m['name']), 'count': m.get('count')}
                      for m in machines if isinstance(m.get('model_id'), str) and m['model_id'].strip()}
        except (TypeError, ValueError, AttributeError, KeyError):
            return {'day': self._day, 'status': []}
        try:
            counts = self._machine_counts(models)
        except (OSError, sqlite3.Error, ValueError):
            counts = {}
        status = []
        for m in machines:
            done, total, excluded = counts.get(str(m.get('model_id', '')), (0, m.get('count'), False))
            if type(total) is int and total >= 1:
                done = min(done, total)
            status.append({'done': done, 'total': total if type(total) is int else None, 'excluded': excluded})
        return {'day': self._day, 'status': status}

    def _skip_saved_machines(self, keep_status=False):
        skipped = 0
        for model, count in self._covered_models().items():
            if model in self._done:
                continue
            self._done.add(model)
            self._kept += count
            skipped += 1
        if skipped:
            self._log.write('machines_skipped', day=self._day, skipped=skipped)
            left = sum(1 for key in self._models if key not in self._done)
            text = f'保存済みの{skipped}機種は開かずに飛ばしました。残り{left}機種を取り込みます。'
            self._status = f'{self._status} {text}' if keep_status and self._status else text
        return None

    def _skip_complete_days(self):
        while True:
            counts = [total for _, total, _ in self._machine_counts(self._models).values()]
            known = [c for c in counts if type(c) is int and c >= 1]
            total, saved = sum(known), len(self._saved_racks())
            covered = self._covered_models() if counts and len(known) == len(counts) else {}
            self._log.write('day_check', day=self._day, machines=len(counts),
                            unknown_counts=len(counts) - len(known), total=total, saved=saved, covered=len(covered))
            if not counts or len(known) != len(counts) or len(covered) < len(self._models):
                return None
            with self._state_lock:
                finished = f'{self._day[5:].replace("-", "/")}（全{total}台が保存済み・機種ページを開かずに飛ばした）'
                self._finished_days.append(finished)
                self._kept = saved
                if not self._queue:
                    automatic = self._enabled
                    self._enabled = False
                    self._pace.configure(False, 15)
                    self._until = None
                    self._status = ('範囲の取り込みが完了しました。' + '、'.join(self._finished_days)
                                    if len(self._finished_days) > 1 else
                                    f'{finished}。取り込む台はありませんでした。')
                    if automatic:
                        self._completed = self._status
                    self._log.write('auto_finished', day=self._day, automatic=automatic)
                    self._save_run(completed=True, locked=True)
                    return {'complete': True}
                self._day = self._queue.pop(0)
                if not self._queue:
                    self._until = None
                self._done.clear()
                self._done_unfinished.clear()
                self._job = None
                self._added = self._kept = self._unknown = self._updated = 0
                self._status = f'{finished}。次は{self._day}を確かめます。'

    def _next(self, index_url=None):
        if self._models:
            self._skip_saved_machines(keep_status=True)
        remaining = [m for key, m in self._models.items() if key not in self._done]
        if remaining:
            pick = remaining[-1] if self._direction == 'bottom' else remaining[0]
            if self._direction in MACHINE_STARTS:
                listed = sorted(self._listed, key=self._listed.get)
                start = min(MACHINE_STARTS[self._direction] - 1, max(len(listed) - 1, 0))
                order = listed[start:] + listed[:start]
                pick = next((self._models[key] for key in order
                             if key in self._models and key not in self._done), pick)
            # 直前に見た日付の並びから、対象日の台一覧を直接開く（2026-12-22）。当日の一覧を経由すると1機種3回の
            # 読み込みになり、サイトの負担が増える（同じ夜に HTTP 429）。0時で並びがずれたら _switch_day が直す。
            hist = self._day_hist.get(self._day)
            self._opening = (pick['model_id'], self._day) if hist not in (None, 0, '0') else None
            return {'action': {'type': 'listed', 'url': pick['url'],
                               **({'hist_num': str(hist)} if hist is not None else {})}}
        if not self._models and index_url:
            return {'action': {'type': 'link', 'url': index_url}}
        with self._state_lock:
            updated = f'・確定に更新{self._updated}台' if self._updated else ''
            finished = (f'{self._day[5:].replace("-", "/")}（追加{self._added}台{updated}・既存{self._kept}台・'
                        f'グラフ不明{self._unknown}台{self._missing_text()}）')
            self._finished_days.append(finished)
            if self._queue and index_url:
                self._day = self._queue.pop(0)
                if not self._queue:
                    self._until = None
                self._models.clear()
                self._listed.clear()
                self._done.clear()
                self._done_unfinished.clear()
                self._job = None
                self._added = self._kept = self._unknown = self._updated = 0
                self._status = f'{finished}が完了。次は{self._day}を取り込みます。'
                return {'action': {'type': 'link', 'url': index_url}}
            automatic = self._enabled
            self._enabled = False
            self._pace.configure(False, 15)
            left = len(self._queue)
            left_days = list(self._queue)
            self._queue = []
            self._until = None
            if left:
                self._status = (f'{finished}まで完了しました。機種一覧のページが分からないため、残りの{left}日は'
                                '取り込んでいません。機種一覧を開いてから、残りの日を選んで再開してください。')
            elif len(self._finished_days) > 1:
                self._status = '範囲の取り込みが完了しました。' + '、'.join(self._finished_days)
            else:
                md = self._day[5:].replace('-', '/')
                updated_text = f'確定の数値に更新{self._updated}台、' if self._updated else ''
                self._status = (f'指定日（{md}）の取り込みが完了しました。追加{self._added}台、{updated_text}'
                                f'既存を保持{self._kept}台、グラフ不明{self._unknown}台{self._missing_text()}。')
            if automatic and not left:
                self._completed = self._status
            status = self._status
        if left:
            self._save_run(stopped=REASON_LABELS['range_unknown'], remaining=left_days)
            self._stopped('range_unknown', status, left=left, was_on=automatic, left_days=left_days)
        else:
            self._log.write('auto_finished', day=self._day, automatic=automatic)
            self._save_run(completed=True)
        return {'complete': True}

    def skip_graph(self, rack, epoch):
        """3回読み込み直してもグラフが出ない1台を、グラフなしで保存する対象へ移す。"""
        with self._work_lock:
            try:
                self._check(epoch)
                job = self._job
                if not job or type(rack) is not int or not self._enabled or self._stage != 'graphs' or str(rack) in job['graphs']:
                    return {'ok': False}
                wanted_racks = [r['rack'] for r in job['rows']]
                if rack not in wanted_racks:
                    return {'ok': False}
                no_graph = list(job.get('no_graph', []))
                if rack not in no_graph:
                    if len(no_graph) >= graphless_limit(len(wanted_racks)):
                        return {'ok': False}
                    no_graph.append(rack)
                job['no_graph'] = sorted(no_graph)
                self._write_job(job['table']['model_id'], job)
                self._log.write('graph_skipped', day=self._day, model=job['table']['model_id'], rack=rack,
                                total_skipped=len(job['no_graph']))
                self._status = f'{rack}番台はグラフなしで保存して続けます。'
                return {'ok': True, 'state': self.state()}
            except StaleRun:
                return {'ok': False}

    def _build_job(self, payload, table_at):
        absent = []
        rows = source.unit_records(payload, self._day, absent)
        model = payload['model_id']
        occupied = self._occupied()
        if absent:
            self._log.write('racks_without_data', day=self._day, model=model, machine=payload.get('machine'),
                            racks=sorted(absent), total=payload.get('count'))
        low = [r['rack'] for r in rows if r['games'] < MIN_SAVED_GAMES]
        self._remember_absent(model, payload.get('machine'), absent, table_at)
        self._remember_known(model, [r['rack'] for r in rows] + absent, table_at)
        if self._remember_low(model, low + absent, table_at):
            self._own_saves += 1
        wanted = [r for r in rows if r['rack'] not in occupied and r['games'] >= MIN_SAVED_GAMES]
        skipped = f'（{MIN_SAVED_GAMES}G未満の{len(low)}台は取り込まず）' if low else ''
        if absent and rows:
            skipped += f'（データのない{len(absent)}台は取り込まず）'
        if not wanted:
            self._mark_done(model)
            self._kept += len(rows) - len(low)
            self._status = (f'{payload["machine"]}：{len(absent)}台すべてデータがないため飛ばしました。' if not rows
                            else f'{payload["machine"]}：{len(rows) - len(low)}台は既存の記録を保持しました{skipped}。')
            return None
        digest = hashlib.sha256(json.dumps({'model': model, 'day': self._day, 'rows': rows},
                                           ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()
        old = self._read_job(model)
        job = {
            'table': {
                'url': payload['url'],
                'model_id': model,
                'machine': payload['machine'],
                'count': payload.get('count') or len(rows) + len(absent),
                'selected_day': self._day,
                'hist_num': payload.get('hist_num', 0),
            },
            'table_at': table_at.isoformat(timespec='seconds'),
            'rows': wanted,
            'all_racks': [r['rack'] for r in rows] + absent,
            'graphs': old.get('graphs', {}) if old.get('table_sha') == digest else {},
            'table_sha': digest,
            'no_graph': old.get('no_graph', []) if old.get('table_sha') == digest else [],
        }
        self._write_job(model, job)
        self._job = job
        return job

    def capture(self, raw, epoch):
        if not isinstance(raw, str) or len(raw) > 12 * 1024 * 1024:
            raise ValueError('読み取り資料が大きすぎるか不正です。')
        if not self._work_lock.acquire(blocking=False):
            return {'error': '前の読み取りの処理中です。'}
        try:
            self._active_url = None
            self._check(epoch)
            payload = json.loads(raw)
            actual = self._window.get_current_url() if self._window else payload.get('url')
            if not source.same_page(actual, payload.get('url')):
                raise ValueError('表示中のページと読み取り元が違います。')
            url = source.source_url(payload.get('url'))
            self._active_url = url
            kind = source.page_kind(url)
            if payload.get('kind') != kind:
                raise ValueError('読み取り資料のページ種類が違います。')
            self._stage = kind
            saves_before = self._own_saves
            started = monotonic()
            result = self._capture(payload, epoch)
            pc_ms = round((monotonic() - started) * 1000)
            with self._state_lock:
                current = epoch == self._epoch
                if current and result.get('action'):
                    self._pending_navigation = True
                    self._pending_since = monotonic()
                if current and self._own_saves > saves_before:
                    self._resume_count = 0
            if not current:
                raise StaleRun('取り込みの設定が変わったため停止しました。')
            self._pace.pause('次のページを待ちます。')
            self._log.write('captured', page=kind, pc_ms=pc_ms, saved=self._own_saves - saves_before,
                            wait=self._pace.state()['seconds'], next=bool(result.get('action')))
            result['state'] = self.state()
            return result
        except Exception as error:
            with self._state_lock:
                stale = isinstance(error, StaleRun) or epoch != self._epoch
                was_on = self._enabled
                if not stale:
                    self._enabled = False
                    self._pace.configure(False, 15)
                    self._status = str(error)
            if stale:
                self._log.write('stale_result_dropped', error_type=type(error).__name__)
                return {'error': str(error), 'stale': True, 'state': self.state()}
            self._log.write('capture_stopped', error_type=type(error).__name__)
            self._stopped('capture_error', str(error), error_type=type(error).__name__, was_on=was_on)
            return {'error': str(error), 'state': self.state()}
        finally:
            self._active_url = None
            self._work_lock.release()

    def _capture(self, payload, epoch):
        kind = payload['kind']
        if kind == 'index':
            machines = payload.get('machines')
            if not isinstance(machines, list) or not machines:
                raise ValueError('機種一覧を読み取れません。0機種を完了とは扱いません。')
            self._models.clear()
            self._listed.clear()
            for position, m in enumerate(machines):
                url = source.source_url(m.get('url'), 'list')
                model = dict(parse_qsl(urlsplit(url).query)).get('model')
                if not model or model != m.get('model_id') or not isinstance(m.get('name'), str) or not m['name']:
                    raise ValueError('掲載機種の情報が不正です。')
                self._listed.setdefault(model, position)
                if not is_excluded_machine(m['name']):
                    self._models[model] = {**m, 'url': url}
            return self._skip_complete_days() or (self._skip_saved_machines() or self._next(payload.get('index_url')))

        if kind == 'list':
            table_at = self._now()
            days_map = {d['day']: d['hist_num'] for d in payload.get('days', []) if source.valid_day(d.get('day'))}
            if not days_map:
                raise ValueError('掲載日付がありません。')
            with self._state_lock:
                self._opening = None
                self._missing_run = 0
                self._days = sorted(days_map, reverse=True)
                self._day_hist = days_map
                self._day = self._day or self._days[0]
            if self._day not in days_map:
                raise ValueError('指定した日付はこの機種のページにありません。')
            if self._unfinished([self._day], self._unfinished_from(table_at)) and not self._today_ok:
                raise ValueError(f'{self._day[5:].replace("-", "/")}の分はまだ確定していないため、取り込みませんでした'
                                 '（その日の23:30より前）。取り込むときはカードの確認から（23:30以降に取り込み直すと置き換わります）。')
            if payload.get('selected_day') != self._day:
                return self._switch_day(payload.get('model_id'), days_map[self._day])
            self._day_switch = None
            job = self._build_job(payload, table_at)
            if job is None:
                return self._next(payload.get('index_url'))
            needed = {r['rack'] for r in job['rows']} - set(job.get('no_graph', []))
            if needed <= {int(k) for k in job['graphs']}:
                return self._finish(job, epoch, payload.get('index_url'))
            if not payload.get('has_graph_tab'):
                raise ValueError('グラフ表示への切り替えボタンが見つかりません。')
            self._status = f'{payload["machine"]}：表{len(job["all_racks"])}台、未保存{len(job["rows"])}台のグラフを読みます。'
            return {'action': {'type': 'tab_graph'}}

        if kind != 'graphs':
            raise ValueError('機種一覧・台一覧・グラフ表示の画面を開いてください。')

        now = self._now()
        if self._unfinished([self._day], self._unfinished_from(now)) and not self._today_ok:
            raise ValueError(f'{self._day[5:].replace("-", "/")}の分はまだ確定していないため、取り込みませんでした'
                             '（その日の23:30より前）。取り込むときはカードの確認から（23:30以降に取り込み直すと置き換わります）。')
        if payload.get('selected_day') != self._day:
            target_md = f'{int(self._day[5:7])}/{int(self._day[8:10])}'
            hit = next((d for d in payload.get('day_links', []) if d.get('label') == target_md), None)
            if hit:
                return self._switch_day(payload.get('model_id'), hit['hist_num'])
            raise ValueError('指定した日付はこの機種のグラフ一覧にありません。')

        self._day_switch = None
        model = payload.get('model_id')
        if not self._job or self._job['table']['model_id'] != model or self._job['table']['selected_day'] != self._day:
            job = self._build_job(payload, now)
            if job is None:
                return self._next(payload.get('index_url'))
        else:
            job = self._job
            # 出典URLをグラフ表示ページのURLへ更新
            job['table']['url'] = payload['url']
            job['table']['hist_num'] = payload.get('hist_num', job['table'].get('hist_num', 0))

        needed = {r['rack'] for r in job['rows']} - set(job.get('no_graph', []))
        remaining = needed - {int(k) for k in job['graphs']}
        page_racks = payload.get('graph_racks')
        if page_racks is not None:
            if (not isinstance(page_racks, list) or not page_racks
                    or any(type(r) is not int or r not in job['all_racks'] for r in page_racks)
                    or len(set(page_racks)) != len(page_racks)):
                raise ValueError('グラフ一覧の台番号が不明・重複、または一覧と一致しません。')
        if payload.get('deferred_graphs'):
            if not remaining:
                return self._finish(job, epoch, payload.get('index_url'))
            return {'prepare_graphs': True, 'wanted_racks': sorted(remaining)}

        got = source.graph_records(payload, self._day, model, set(job['all_racks']))
        if payload.get('partial_graphs') is True:
            if not got or not set(got) <= remaining:
                raise ValueError('途中保存の台が必要な台と一致しません。')
            self._check_unknown_graphs(job, got)
            staged = {**job, 'graphs': {**job['graphs'], **{str(r): g for r, g in got.items()}}}
            self._check(epoch)
            self._write_job(model, staged)
            self._job = staged
            self._log.write('graphs_staged', day=self._day, model=model, racks=sorted(got))
            return {'partial_saved': True}

        if not remaining <= set(got):
            raise ValueError('表示中の必要な台のグラフがそろっていません。完了とは扱いません。')
        got = {r: g for r, g in got.items() if r in remaining}
        self._check_unknown_graphs(job, got)
        for rack, graph in got.items():
            job['graphs'][str(rack)] = graph
        self._check(epoch)
        self._write_job(model, job)
        return self._finish(job, epoch, payload.get('index_url'))

    def _switch_day(self, model, hist_num):
        """日付を切り替える。頼んだのに切り替わらなければ、同じページを開き続けずに止める。"""
        if self._day_switch == (model, self._day):
            raise ValueError(f'{self._day[5:].replace("-", "/")}へ切り替えても、サイトの日付が変わらないため停止しました。')
        self._day_switch = (model, self._day)
        self._opening = (model, self._day) if str(hist_num) != '0' else None
        return {'action': {'type': 'select_day', 'hist_num': hist_num}}

    def _check_unknown_graphs(self, job, got):
        """形が違って読めないグラフが多い機種は、サイトの表示が変わったとみて保存しない（確定すると取り直せないため）。"""
        unknown = {int(r) for r, g in {**job['graphs'], **got}.items() if g['graph'] is None} | set(job.get('no_graph', []))
        if len(unknown) > graphless_limit(len(job['rows'])):
            raise ValueError(f'グラフを読み取れない台が{len(unknown)}台あるため、保存せずに停止しました。画面を確認してください。')

    def _table_time(self, job):
        try:
            value = datetime.fromisoformat(job.get('table_at', ''))
            if value.tzinfo is not None:
                return value
        except (TypeError, ValueError, AttributeError):
            pass
        return self._now()

    def _mark_done(self, model):
        self._done.add(model)
        if self._day and self._day >= self._unfinished_from():
            self._done_unfinished.add(model)

    def _finish(self, job, epoch, index_url):
        model = job['table']['model_id']
        catalog = read_catalog(self._db_path)
        name = job['table']['machine']
        name = suggestions(name, catalog)['automatic'] or name
        graphs = {int(k): v for k, v in job['graphs'].items()}
        for rack in job.get('no_graph', []):
            graphs.setdefault(rack, source.missing_graph())
        backup = source.make_backup(job['table'], job['rows'], graphs, self._day, name, catalog, self._table_time(job))
        self._check(epoch)
        store = self._store_factory(self._db_path)
        try:
            self._check(epoch)
            summary = store.import_backup(backup)
        finally:
            store.close()
        self._mark_saved()
        finalized = summary['updated'] if backup['records'] and all(site777_final(r) for r in backup['records']) else 0
        if summary['added'] > 0 or finalized > 0:
            self._own_saves += 1
        self._mark_done(model)
        self._added += summary['added']
        self._updated += finalized
        self._kept += summary['kept_local']
        unknown = sum(r['graph'] is None for r in backup['records'])
        self._unknown += unknown
        updated_text = f'確定の数値に更新{finalized}台、' if finalized else ''
        self._status = (f'{name}：追加{summary["added"]}台、{updated_text}既存を保持{summary["kept_local"]}台、'
                        f'グラフ不明{unknown}台。')
        self._job = None
        with self._state_lock:
            self._clear_hidden_wait()
        self._check(epoch)
        return self._next(index_url)

    def _backup_after_close(self):
        self._leave_windows()
        return self._write_backup('close')

    def _backup_if_handed_over(self):
        if self._completed or not (self._folder / BACKUP_HANDOVER_NAME).is_file():
            return None
        return self._write_backup('idle')

    def _write_backup(self, reason):
        with self._work_lock, ExitStack() as turn:
            try:
                turn.enter_context(_file_lock(self._folder, BACKUP_LOCK_NAME, _backup_thread_lock,
                                              timeout=BACKUP_LOCK_WAIT))
            except OSError:
                self._log.write('backup_lock_timeout', reason=reason)
            if reason == 'idle' and not (self._folder / BACKUP_HANDOVER_NAME).is_file():
                return None
            if not self._backup_due_path().is_file() and self._saves_written():
                self._backup_due = False
                return None
            others = capturing_windows(self._folder, exclude=self._window_state_path().stem)
            if others:
                if reason == 'close':
                    self._set_backup_due(True)
                    try:
                        self._write(self._folder / BACKUP_HANDOVER_NAME, {'handover': True})
                    except OSError:
                        pass
                    self._log.write('backup_deferred', windows=len(others))
                return None
            serial = current_save_serial(self._folder)
            try:
                store = self._store_factory(self._db_path)
                try:
                    written = str(auto_backup(store, self._folder / 'pscube-viewer.json'))
                finally:
                    store.close()
            except (OSError, ValueError, sqlite3.Error) as error:
                written = f'バックアップに失敗（取り込みは保存済み）：{type(error).__name__}'
            ok = written.startswith(BACKUP_OK)
            if ok:
                finish_backup(self._folder, serial)
            self._set_backup_due(not ok)
        self._log.write('backup_after_close' if reason == 'close' else 'backup_handed_over', ok=ok, result=written[:200])
        return None if ok else written
