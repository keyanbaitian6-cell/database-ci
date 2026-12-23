"""共有フォルダへの書き出し結果。Driveへのアップロード完了とは区別する。"""
import json
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from file_io import atomic_writer, retry_while_shared


def status_path(data_dir, source):
    if source not in ('meruhen', 'pscube'):
        raise ValueError('書き出し元が不正です。')
    return Path(data_dir) / f'backup-output-{source}.json'


def read_status(data_dir, source):
    try:
        value = json.loads(status_path(data_dir, source).read_text(encoding='utf-8'))
        return value if (isinstance(value, dict) and value.get('version') == 1
                         and value.get('source') == source
                         and isinstance(value.get('products'), dict)
                         and isinstance(value.get('stores'), list)) else {}
    except (OSError, ValueError):
        return {}


class BackupStatus:
    """自動取り込み・手動再出力の双方から、完成した処理だけを記録する。"""

    def __init__(self, data_dir, source, folder=None):
        self.data_dir, self.source = data_dir, source
        self.folder = str(folder) if folder else None
        self.step = '書き出しの準備'
        self.completed = {}
        self.problems = []
        self.stores = []

    def done(self, product):
        self.completed[product] = datetime.now().astimezone().isoformat()

    def finish(self, state, message='', *, keep_stores=False):
        # 終了時に読み直し、別プロセスが直前に完了した成功時刻を失わない。
        old = read_status(self.data_dir, self.source)
        same_folder = old.get('folder') == self.folder
        success = old.get('last_success_at') if same_folder else None
        products = dict(old.get('products', {})) if same_folder else {}
        products.update(self.completed)
        at = datetime.now().astimezone().isoformat()
        value = dict(version=1, source=self.source, folder=self.folder,
                     state=state, at=at, message=message,
                     stores=old.get('stores', []) if keep_stores and same_folder else self.stores,
                     last_success_at=at if state == 'success' else success,
                     products=products, completed=list(self.completed))
        try:
            with atomic_writer(status_path(self.data_dir, self.source)) as out:
                json.dump(value, out, ensure_ascii=False)
            return True
        except OSError:
            # 状態記録の失敗で、本来のバックアップ処理や取得結果を失敗させない。
            return False


SOURCE_LABELS = {'meruhen': '長町南・幸町・ベガス名掛丁', 'pscube': 'P’s CUBE'}


def status_text(data_dir, source, folder):
    label = SOURCE_LABELS[source]
    status = read_status(data_dir, source)
    if not folder:
        return f'{label}：同期フォルダ未設定'
    if not Path(folder).is_dir():
        return f'{label}：同期フォルダが見つかりません（ドライブ・接続を確認してください）'
    if not status or status.get('folder') != str(folder):
        return f'{label}：この同期フォルダへの書き出し結果は未確認'

    def when(value):
        try:
            return datetime.fromisoformat(value).astimezone().strftime('%m/%d %H:%M:%S')
        except (TypeError, ValueError):
            return '時刻不明'

    state = {'success': '共有フォルダへ書き出し成功', 'partial': '一部の書き出しに失敗',
             'failed': '書き出し失敗', 'unavailable': '書き出し先を確認してください'}.get(status.get('state'), '結果は未確認')
    lines = [f'{label}：{state}（{when(status.get("at"))}）']
    if status.get('message'):
        lines.append(str(status['message']))
    if status.get('state') != 'success' and status.get('last_success_at'):
        lines.append(f'前回の成功：{when(status["last_success_at"])}')
    if status.get('state') == 'success':
        for item in status.get('stores', []):
            lines.append(f'{item["name"]}：最新の記録日 {item.get("day") or "なし"}・保存済み{item["count"]}件')
    for key, name in [('backup', '全期間バックアップ'), ('viewer', '閲覧用ファイル'),
                      ('history', 'イベント履歴'), ('recent', 'Android用の直近7日分')]:
        if key in status['products']:
            lines.append(f'{name}の最終書き出し：{when(status["products"][key])}')
    return '\n'.join(lines)


# ---- 出力の順番（2026-11-08 保存とバックアップのレビュー1） ----
# PCの出力ワーカーと取り込み窓（別プロセス）は、どちらも「本体DBの写しを取る → 写しから書き出す」。
# 先に写しを取った方が後から書き終えると、新しい全期間・直近7日・閲覧用を古い内容で置き換えていた。
# 写しを取るときに番号（増えるだけ）を受け取り、書き出しの直前に「これより新しい番号の出力が
# もう始まっていないか」を確かめる。番号の発行と写しの取得・書き出しの開始は、
# 書き出し元（メルヘン・P’s CUBE）ごとのファイルの鍵で1つずつにする。時計は使わない
# （時刻の補正で戻ると、新しい写しを古いと誤る）。


def _order_path(data_dir, source):
    status_path(data_dir, source)  # 書き出し元の名前を確かめる
    return Path(data_dir) / f'backup-output-{source}-order.json'


def _read_order(data_dir, source):
    try:
        value = json.loads(_order_path(data_dir, source).read_text(encoding='utf-8'))
        written = int(value.get('written', 0))
        return int(value.get('issued', 0)), written, int(value.get('full_written', written))
    except (OSError, ValueError, TypeError, AttributeError):
        return 0, 0, 0


def _write_order(data_dir, source, issued, written, full_written):
    with atomic_writer(_order_path(data_dir, source)) as out:
        json.dump(dict(issued=issued, written=written, full_written=full_written), out)


ORDER_WAIT_SECONDS = 600


@contextmanager
def output_lock(data_dir, source, timeout=None):
    """同じ書き出し元の出力の鍵（プロセスをまたぐ）。OSが鍵を持つので、落ちたプロセスの鍵は残らない。"""
    import os
    import time
    if source != 'output-log':
        status_path(data_dir, source)
    path = Path(data_dir) / f'backup-output-{source}.lock'
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + (ORDER_WAIT_SECONDS if timeout is None else timeout)
    with path.open('a+b') as lock:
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
            except OSError as error:
                if time.monotonic() >= deadline:
                    raise OSError('別の書き出しが終わらないため、順番を待ちきれませんでした。次の保存でもう一度書き出します。') from error
                time.sleep(0.2)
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


def issue_ticket(data_dir, source):
    """写しの番号を1つ発行する。output_lock の中で、写しを取る直前に呼ぶ。"""
    issued, written, full_written = _read_order(data_dir, source)
    _write_order(data_dir, source, issued + 1, written, full_written)
    return issued + 1


@contextmanager
def output_turn(data_dir, source, ticket=None, *, full=None, seen=None):
    """書き出しの順番。もっと新しい写しからの出力がもう始まっていれば False を渡す（書かずに戻る）。

    ``ticket`` は写しを取ったときの番号。本体DBをそのまま読んで書くとき（写しでない）は None で、
    鍵を取った時点の番号になる（その時点の本体は、それまでのどの写しよりも新しい）。

    メルヘンで full を渡す場合は (閲覧・直近・履歴, 全期間) の可否を返す。
    新しい軽量出力は、先に写した全期間バックアップを追い越しても、その出力枠までは消費しない。
    ``seen``（dict）には、この出力の番号を ``ticket`` として入れる（書き出し済みの内容の記録に使う）。
    """
    with output_lock(data_dir, source):
        issued, written, full_written = _read_order(data_dir, source)
        if ticket is None:
            issued += 1
            ticket = issued
        if seen is not None:
            seen['ticket'] = ticket
        shared = ticket >= written
        complete = (full is None or full) and ticket >= full_written
        if shared or complete:
            _write_order(data_dir, source, max(issued, ticket),
                         ticket if shared else written, ticket if complete else full_written)
        yield shared if full is None else (shared, complete)


# ---- 書き出し済みの内容（2026-12-05 同時取り込みの軽量化） ----
# 一括取り込みの終わりには、窓を閉じたあとの書き出しと一括の終わりの書き出しが続けて3回走り、同じ内容の
# 全期間・日別バックアップ（各約240MB）と閲覧用を書き直して、Googleドライブへも毎回送っていた（12/5 0:06・0:22、
# output-runs.jsonl）。共有フォルダの今の中身を書いた出力を、範囲（shared＝閲覧・履歴・直近7日、full＝日別・全期間）
# ごとに残し、窓の書き出しが次のどちらかに当たるときだけ省く（core._backup_from_snapshot）。
#   1. 依頼の時点（request_mark）より後に写しを取った出力が、その範囲を書き終えて成功している（covered_since）。
#      その写しは依頼の前の保存をすべて含み、日付・同期フォルダなどもその時点以降のもの。
#   2. 写しのファイルが、今の中身を書いた出力の写しとバイト単位で同じで、日付と同期フォルダも同じ（unchanged_since）。
# 書き始める前に記録を消し（begin_publish）、成功して書き終えたときだけ入れ直す（finish_publish）。途中で落ちた・
# 一部失敗した出力のあとは記録が無いので、次の依頼は省かずに書く。どれも output_lock の中で呼ぶ（request_mark を除く）。
PUBLISHED_SCOPES = ('shared', 'full')


def _published_path(data_dir, source):
    status_path(data_dir, source)
    return Path(data_dir) / f'backup-output-{source}-published.json'


def _read_published(data_dir, source):
    try:
        value = json.loads(_published_path(data_dir, source).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    if not isinstance(value, dict):
        return {}
    return {scope: item for scope, item in value.items()
            if scope in PUBLISHED_SCOPES and isinstance(item, dict) and type(item.get('ticket')) is int}


def _write_published(data_dir, source, published):
    with atomic_writer(_published_path(data_dir, source)) as out:
        json.dump(published, out, ensure_ascii=False)


def request_mark(data_dir, source):
    """書き出しの依頼の時点。依頼のもとになった保存をすべて終えてから呼ぶ（鍵は要らない）。

    これより大きい番号の写しは、この時点より後に取った写し（番号を出してから写すので）。
    読めないとき（まだ一度も書き出していない・置き換えの最中など）は None（省かない）。0 にすると、
    どの出力にも「後から写した」と誤って省いてしまう。"""
    path = _order_path(data_dir, source)
    try:
        value = json.loads(retry_while_shared(lambda: path.read_text(encoding='utf-8')))
        issued = value['issued']
    except (OSError, ValueError, TypeError, KeyError):
        return None
    return issued if type(issued) is int and issued >= 0 else None


def _scopes(shared, full):
    return [scope for scope, wanted in (('shared', shared), ('full', full)) if wanted]


def covered_since(data_dir, source, mark, *, shared=True, full=True):
    """依頼の時点 ``mark`` より後に写しを取った出力が、求める範囲をすべて書き終えて成功しているか。

    番号の記録が読めずに数え直しになった後（記録の番号が今の発行数より大きい）は、古い記録なので使わない。"""
    if type(mark) is not int:
        return False
    issued = _read_order(data_dir, source)[0]
    if mark > issued:
        return False
    published = _read_published(data_dir, source)
    scopes = _scopes(shared, full)
    return bool(scopes) and all(scope in published and mark < published[scope]['ticket'] <= issued
                                for scope in scopes)


def unchanged_since(data_dir, source, *, digest, day, folder, shared=True, full=True):
    """共有フォルダの今の中身が、同じ写し（digest）・同じ日・同じ同期フォルダから書いたものか。"""
    if not digest:
        return False
    published = _read_published(data_dir, source)
    scopes = _scopes(shared, full)
    return bool(scopes) and all(
        scope in published and published[scope].get('digest') == digest and published[scope].get('day') == day
        and published[scope].get('folder') == folder for scope in scopes)


def begin_publish(data_dir, source, *, shared, full):
    """これから書く範囲の記録を消す（書いている途中・失敗のあとは、中身が分からないので省かない）。"""
    published = _read_published(data_dir, source)
    if any(scope in published for scope in _scopes(shared, full)):
        for scope in _scopes(shared, full):
            published.pop(scope, None)
        _write_published(data_dir, source, published)


def finish_publish(data_dir, source, *, ticket, digest, day, folder, shared, full):
    """成功して書き終えた範囲を残す。"""
    scopes = _scopes(shared, full)
    if not scopes:
        return
    published = _read_published(data_dir, source)
    for scope in scopes:
        published[scope] = dict(ticket=ticket, digest=digest, day=day, folder=folder)
    _write_published(data_dir, source, published)
