"""サイトセブン（m.site777.jp）を、Androidのスマホとして開くブラウザ（2026-11-07）。

利用者はスマホ会員で、PC会員は別の契約になる。PC版の画面からスマホ会員のまま見るため、
端末の名乗り（User-Agent）をAndroidのChromeにして、スマホ向けのページを開く。
ログインは利用者が自分で入力する。Cookieは data/site777-webview に残し、次からはログイン済みで開く。

起動直後の自動取り込みはOFF。利用者がオーバーレイで開始したときだけ、表示されたリンクを使い、
表・グラフ一覧を既存P’s CUBE用DBの未保存の台・日へ補完する。調査のための巡回や再読み込みはしない。

2026-11-07 追記：ログイン・機種一覧・グラフは開けたが「台番が押せない」（利用者）。
- スマホとしての見え方をそろえる：タッチの画面として振る舞い、マウスのクリックをタッチとして送る。
  名乗りの Client Hints（Sec-CH-UA-Platform など）も Android・mobile にする（DevTools の Emulation）。
- 新しい窓・別の枠を狙うリンクやフォームを、この窓で開く（フォームの送信内容を落とさないため、
  ページの中で target を _self に変える。window.open もこの窓の移動にする）。
- 押したもの・開こうとしたページを data/logs/site777-browser.log に残す（Cookie・入力値・URLの値は残さない）。
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from file_io import take_notice, write_notice

FINISHED_NAME = 'site777-capture-finished.json'
# 最後に自動取り込みが止まった理由（2026-11-08）。窓を閉じたとき親画面のログ欄に出す（止まった時刻・文が分からなかったため）。
LAST_STOP_NAME = 'site777-last-stop.json'
# 窓を閉じたあとのバックアップ・閲覧用ファイルの書き出しが失敗したときの文（2026-11-21）。親画面のログ欄に出す。
BACKUP_NOTE_NAME = 'site777-backup-note.json'
# 窓を最小化したままグラフの読み込みを待っている間の知らせ（2026-11-23）。窓が開いている間に親画面のログ欄へ出す。
WAIT_NOTICE_NAME = 'site777-wait-notice.json'


def clean_window_id(window_id) -> str | None:
    """2窓同時運用で知らせのファイルを分離する窓ID。英数字・_- のみ許可する。"""
    if not isinstance(window_id, str):
        return None
    value = window_id.strip()
    return value if re.fullmatch(r'[A-Za-z0-9_-]{1,40}', value) else None


def notice_path(data_dir, base_name: str, window_id=None) -> Path:
    wid = clean_window_id(window_id)
    if not wid:
        return Path(data_dir) / base_name
    base = Path(base_name)
    return Path(data_dir) / f'{base.stem}-{wid}{base.suffix}'


def close_when_finished(session, window, data_dir, window_id=None) -> bool:
    """自動取り込みが最後まで終わり、保存の処理も終わっていれば、結果の文を親画面への知らせに残して窓を閉じる
    （2026-11-07 利用者「取り込み終わったなら閉じる仕様にしてね」。メルヘン・P’s CUBEの close_when_finished と同じ。
    サイトのページを開いたままにしない）。手動の取り込み・途中で止まったときは閉じない。"""
    message = session._completed
    if not message or session._work_lock.locked():
        return False
    write_notice(notice_path(data_dir, FINISHED_NAME, window_id), message)
    window.destroy()
    return True


def take_finished_message(data_dir, window_id=None) -> str | None:
    """取り込み窓が閉じたあとに親画面が呼ぶ。自動で閉じたときの結果の文を返して知らせを消す（無ければ None）。"""
    return take_notice(notice_path(data_dir, FINISHED_NAME, window_id))


def take_backup_message(data_dir, window_id=None) -> str | None:
    """取り込み窓が閉じたあとに親画面が呼ぶ。閉じたあとの書き出しが失敗したときの文を返して知らせを消す（無ければ None）。"""
    return take_notice(notice_path(data_dir, BACKUP_NOTE_NAME, window_id))


def backup_after_close(session, data_dir, log, window_id=None):
    """窓が閉じたあと（webview.start が戻ったあと）に1回だけ、バックアップ・閲覧用ファイルを書き出す
    （2026-11-21 利用者「まとめて」。1機種ごとにDB全体を書き出していて取り込みが重かった。メルヘンと同じく閉じたときに1回）。
    失敗しても例外を出さず、文を親画面への知らせに残す。"""
    try:
        note = session._backup_after_close()
    except Exception as error:  # noqa: BLE001 - 書き出せなくてもDBへの保存は済んでいる
        log.write('backup_after_close_failed', error=type(error).__name__)
        note = f'バックアップに失敗（取り込みは保存済み）：{type(error).__name__}'
    finally:
        leave = getattr(session, '_leave_windows', None)
        if leave is not None:
            leave()  # 書き出しの前に失敗しても、ほかの窓に「開いている窓」と数えられたまま残さない
    if note:
        write_notice(notice_path(data_dir, BACKUP_NOTE_NAME, window_id),
                     f'{note}。本体の「バックアップ・同期」で状態を確かめてください（サイトへ戻る必要はありません）')
    return note


def take_stop_message(data_dir, window_id=None) -> str | None:
    """取り込み窓が閉じたあとに親画面が呼ぶ。最後に止まった時刻と理由の文を返して知らせを消す（無ければ None）。"""
    return take_notice(notice_path(data_dir, LAST_STOP_NAME, window_id))


def take_wait_message(data_dir, window_id=None) -> str | None:
    """取り込み窓が開いている間に親画面が定期的に呼ぶ。最小化中の待機・再開の知らせを返して消す（無ければ None）。"""
    return take_notice(notice_path(data_dir, WAIT_NOTICE_NAME, window_id))

# 開いたらすぐログイン画面（2026-11-07 利用者「ホームからサイトセブンクリックしたらそのままログイン画面にして
# 欲しい」「クレジットカード会員だからここね」）。利用者はスマホ会員のクレジットカード会員で、そのログイン画面。
# ログイン後はサイトの決まり（returnUrl）でマイページへ戻る。ログインの入力は利用者が行う。
START_URL = 'https://m.site777.jp/f/P0300.do?skskb=3&skver=2&returnUrl=%2FF0900.do%3Fcksc%3Dc%26latc%3D1'
# 利用者のスマホ（Galaxy A25 SM-A253C、Android 16、Chrome 156.0.8078.79）に合わせる。Chromeは
# User-Agent では端末名・Androidの版を「Android 10; K」に固定して送る（簡略化）ので、それに合わせる。
CHROME_VERSION = '156.0.8078.79'
ANDROID_USER_AGENT = ('Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 '
                      '(KHTML, like Gecko) Chrome/156.0.0.0 Mobile Safari/537.36')
USER_AGENT_METADATA = {
    'brands': [{'brand': 'Chromium', 'version': '156'}, {'brand': 'Google Chrome', 'version': '156'},
               {'brand': 'Not?A_Brand', 'version': '99'}],
    'fullVersion': CHROME_VERSION, 'platform': 'Android', 'platformVersion': '16.0.0',
    'architecture': '', 'model': 'SM-A253C', 'mobile': True,
}
# スマホの画面に近い幅（CSSの画素）。縦長にする。
WINDOW_SIZE = (430, 900)
TITLE = 'サイトセブン（スマホとして表示）'
LOG_LIMIT = 1024 * 1024
# 1MBごとに .log.1〜.log.5 へ送って残す（2026-11-08。1世代だけだと、1日に約700KB書くので2〜3日前の
# auto_off・auto_resume が消え、数日後に止まっていたと分かっても理由を追えなかった）。合わせて最大約6MB。
LOG_GENERATIONS = 5


def emulation_commands():
    """WebView2 の DevTools に送る命令（名前, 引数）。スマホのChromeと同じ見え方にする。"""
    return [
        ('Emulation.setUserAgentOverride', {'userAgent': ANDROID_USER_AGENT, 'platform': 'Linux armv8l',
                                            'acceptLanguage': 'ja-JP', 'userAgentMetadata': USER_AGENT_METADATA}),
        ('Emulation.setTouchEmulationEnabled', {'enabled': True, 'maxTouchPoints': 5}),
        ('Emulation.setEmitTouchEventsForMouse', {'enabled': True, 'configuration': 'mobile'}),
    ]


# ページが作られるたびに、サイトのスクリプトより先に実行する。
PAGE_SCRIPT = r'''(() => {
  if (window.__site777Browser) return;
  window.__site777Browser = true;
  const send = (kind, data) => {
    try { if (window.pywebview && window.pywebview.api) window.pywebview.api.note(JSON.stringify({kind, ...data})); } catch (_) {}
  };
  const here = (el) => { if (el && el.target && el.target !== '_self') { el.target = '_self'; return true; } return false; };
  const describe = (el) => el ? {
    tag: el.tagName, href: el.getAttribute('href') || '', target: el.getAttribute('target') || '',
    onclick: (el.getAttribute('onclick') || '').slice(0, 200),
    attrs: Array.from(el.attributes || []).map(a => a.name).join(' '),
    text: (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40)
  } : {};
  document.addEventListener('click', (e) => {
    const t = e.target && e.target.closest ? e.target : null;
    const el = t && (t.closest('a,area,button,input,label,[onclick],[role=button]') || t);
    const moved = here(t && t.closest('a[target],area[target]')) || here(t && t.closest('form'));
    send('click', {...describe(el), retargeted: moved});
    setTimeout(() => send('click_after', {prevented: e.defaultPrevented}), 0);
  }, true);
  document.addEventListener('submit', (e) => {
    const f = e.target;
    send('submit', {action: f.getAttribute('action') || '', method: f.method || '', target: f.getAttribute('target') || '', retargeted: here(f)});
  }, true);
  const submit = HTMLFormElement.prototype.submit;
  HTMLFormElement.prototype.submit = function () {
    send('form_submit', {action: this.getAttribute('action') || '', method: this.method || '', target: this.getAttribute('target') || '', retargeted: here(this)});
    return submit.apply(this, arguments);
  };
  const open = window.open;
  window.open = function (url) {
    send('window_open', {href: String(url || '')});
    if (url) { location.assign(url); return window; }
    return open.apply(this, arguments);
  };
})();'''


def safe_url(url) -> str:
    """記録に残すURL。ログインの番号などが入りうる値は落とし、場所と項目名だけにする。"""
    try:
        parts = urlsplit(str(url or ''))
    except ValueError:
        return '?'
    keys = [key for key, _ in parse_qsl(parts.query, keep_blank_values=True)]
    text = f'{parts.scheme}://{parts.netloc}{parts.path}' if parts.scheme else parts.path
    return text + ('?' + '&'.join(keys) if keys else '') + ('#…' if parts.fragment else '')


class DiagnosticLog:
    # name：data/logs の中のファイル名。メルヘンの取り込み窓も同じ形で meruhen-browser.log に残す（2026-12-06）。
    # window：窓の番号（2026-12-10）。同じファイルに複数の窓が書くので、行ごとに win として残す（無ければ付けない）。
    def __init__(self, data_dir, name='site777-browser.log', window=None):
        self.path = Path(data_dir).resolve() / 'logs' / name
        self.lock = threading.Lock()
        self.window = window

    def write(self, kind, **data):
        # 移動先（href）・フォームの送信先（action）は、場所と項目名だけ残す（action は 2026-11-08 から。値ごと残っていた）。
        for key in ('href', 'action'):
            if key in data:
                data[key] = safe_url(data[key])
        # t_ms：ミリ秒の時刻（2026-12-10）。at は秒までで、PC側の処理とサイトの待ちを分けて測れなかった。at の形は変えない。
        record = {'at': datetime.now().isoformat(timespec='seconds'), 'kind': kind, 't_ms': int(time.time() * 1000)}
        if self.window and 'win' not in data:
            record['win'] = self.window
        line = json.dumps({**record, **data}, ensure_ascii=False)
        with self.lock:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                if self.path.exists() and self.path.stat().st_size > LOG_LIMIT:
                    for n in range(LOG_GENERATIONS - 1, 0, -1):
                        older = self.path.with_suffix(f'.log.{n}')
                        if older.exists():
                            older.replace(self.path.with_suffix(f'.log.{n + 1}'))
                    self.path.replace(self.path.with_suffix('.log.1'))
                with self.path.open('a', encoding='utf-8') as f:
                    f.write(line + '\n')
            except OSError:
                pass


class Bridge:
    """ページから window.pywebview.api.note(...) で呼ばれる。"""

    def __init__(self, log):
        self._log = log

    def note(self, payload):
        try:
            data = json.loads(payload)
        except (TypeError, ValueError):
            return
        if isinstance(data, dict):
            kind = str(data.pop('kind', 'page'))
            self._log.write(kind, **{k: v for k, v in data.items() if k != 'at'})


def webview_storage(data_dir) -> Path:
    """サイトセブンのCookie・ログインを残す場所（data の中、Gitには入らない）。
    P’s CUBE（pscube-webview）・アナスロとは分ける。"""
    folder = Path(data_dir).resolve() / 'site777-webview'
    folder.mkdir(parents=True, exist_ok=True)
    return folder


# ページそのものではない部品（WebView2 の CoreWebView2WebResourceContext の名前）。
PART_CONTEXTS = frozenset({'Stylesheet', 'Image', 'Media', 'Font', 'Script'})


def keep_popups_here(window, log=None, *, navigation_guard=None, document_guard=None,
                     document_filter='https://m.site777.jp/f/*', document_context=None, navigation_done=None,
                     content_loaded=None):
    """スマホとしての見え方をそろえ、新しい窓を開くリンクを普段のブラウザ（ログインしていない、
    PCとして名乗る）ではなくこの窓で開く。pywebview は先に自分の処理（普段のブラウザで開く）を
    登録するので、それを外してから足す（anaslo_browser_host.install_handlers と同じ理由）。
    content_loaded は本文の読み込みが終わったとき（DOMContentLoaded）に、「その移動の読み込みが完了したか」を
    返す関数を渡して呼ぶ（読み込み待ちのカード、2026-11-30）。"""
    control = window.native.webview
    note = log.write if log else (lambda *a, **k: None)
    finished_navigations = deque(maxlen=64)  # 読み込みが完了した移動の番号（NavigationId）
    # いちばん新しく始まった移動の番号（2026-12-07 洗い出し#6）。それより前の移動の失敗は「次の移動に置き換わった
    # だけ」（同じリンクの移動が2回続いて前が ConnectionAborted になる、など）なので、記録に replaced を付ける。
    latest_navigation = [None]
    # 止めた部品の数（2026-12-22）。pywebview が全部の通信を見る設定（'*'・All）を先に足しているので、document_filter に
    # 関係なく広告・飾り・スクリプトもここを通る。台データオンラインで1件ずつ記録したら約5分で5,262行になり、診断ログが
    # 入れ替わって止まった前後が消えた。対象サイトのページ以外は数だけ数え、次の loaded に blocked として残す。
    blocked_parts = [0]
    guarded_host = urlsplit(document_filter).hostname

    def popup(sender, args):
        # ページの中の処理（PAGE_SCRIPT）で拾えなかった新しい窓。URLだけでこの窓を移動する。
        args.set_Handled(True)
        note('new_window', href=str(args.Uri))
        if navigation_guard is None or navigation_guard(str(args.Uri), False):
            sender.Navigate(str(args.Uri))

    def starting(sender, args):
        redirected = bool(getattr(args, 'IsRedirected', False))
        latest_navigation[0] = getattr(args, 'NavigationId', None)
        note('navigate', href=str(args.Uri), redirected=redirected)
        if navigation_guard is not None and not navigation_guard(str(args.Uri), redirected):
            args.set_Cancel(True)

    def document_requested(sender, args):
        if not document_guard(str(args.Request.Uri)):
            args.Response = sender.Environment.CreateWebResourceResponse(None, 403, 'Capture scope blocked', '')
            href = str(args.Request.Uri)
            if urlsplit(href).hostname == guarded_host and str(getattr(args, 'ResourceContext', '')) not in PART_CONTEXTS:
                note('document_blocked', href=href)
            else:
                blocked_parts[0] += 1

    def content(sender, args):
        navigation = getattr(args, 'NavigationId', None)
        try:
            content_loaded(lambda: navigation in finished_navigations)
        except Exception as failure:  # noqa: BLE001 - 待ちのカードが出せなくても窓は止めない
            note('content_loaded_failed', error=type(failure).__name__)

    def completed(sender, args):
        finished_navigations.append(getattr(args, 'NavigationId', None))
        ok, status = bool(args.IsSuccess), getattr(args, 'HttpStatusCode', None)
        error = None if ok else str(getattr(args, 'WebErrorStatus', '') or '')[:60] or None
        number = getattr(args, 'NavigationId', None)
        replaced = not ok and None not in (number, latest_navigation[0]) and number != latest_navigation[0]
        blocked, blocked_parts[0] = blocked_parts[0], 0
        note('loaded', ok=ok, status=status, error=error, **({'replaced': True} if replaced else {}),
             **({'blocked': blocked} if blocked else {}))
        if navigation_done is not None:
            try:
                navigation_done(ok, status if type(status) is int else None, error)
            except Exception as failure:  # noqa: BLE001 - 読み込みの知らせで窓を止めない
                note('navigation_done_failed', error=type(failure).__name__)

    def process_failed(sender, args):
        # ブラウザの部品が落ちた記録（2026-12-23。メルヘンの窓と同じ。窓が白くなったときの理由が残らなかった）。
        from pscube_connection import process_failure
        note('process_failed', **process_failure(args))

    def attach(core):
        try:
            core.ProcessFailed += process_failed
        except Exception:  # noqa: BLE001 - 記録だけ。付けられなくても窓は止めない
            pass
        for name, params in emulation_commands():
            core.CallDevToolsProtocolMethodAsync(name, json.dumps(params))
        core.AddScriptToExecuteOnDocumentCreatedAsync(PAGE_SCRIPT)
        core.NewWindowRequested -= window.native.browser.on_new_window_request
        core.NewWindowRequested += popup
        core.NavigationStarting += starting
        core.NavigationCompleted += completed
        if content_loaded is not None:
            core.DOMContentLoaded += content
        if document_guard is not None:
            context = document_context
            if context is None:
                from Microsoft.Web.WebView2.Core import CoreWebView2WebResourceContext
                context = CoreWebView2WebResourceContext.Document
            core.AddWebResourceRequestedFilter(document_filter, context)
            core.WebResourceRequested += document_requested

    def initialized(sender, args):
        if args.IsSuccess:
            attach(sender.CoreWebView2)

    if control.CoreWebView2 is None:
        control.CoreWebView2InitializationCompleted += initialized
    else:
        attach(control.CoreWebView2)
    return [popup, initialized, starting, content, completed, document_requested, process_failed]  # 窓が閉じるまで参照を保持


# 読み込み待ちのカード（2026-11-30 利用者「オーバーレイがなかなか立ち上がらないことがある」）。取り込みカードは、
# pywebview がページの部品をすべて読み終えて（NavigationCompleted）からページとPCをつなぐので、本文が出ていても
# サイトの部品が遅いとその間（11/30 19:35 は約21秒）カードが出なかった。本文が出て WAITING_DELAY 秒たっても
# 読み込みが終わらないときだけ、「読み込み待ち」のカードを先に出す。取り込みカードが入るときに消える。
# このカードはPCと話さず（ボタンも無い）、取り込みの時刻・動きは今までと同じ。読み込みの途中は、pywebview の
# evaluate_js は使えない（pywebview の部品がまだ無く、空の答えになる。実 WebView2 で確認）ので、そのまま実行する run_js で入れる。
WAITING_DELAY = 1.5
# 消すときは、このページではもう出さない印も立てる（2026-12-02 レビュー指摘9：遅れて動いた waiting_card が、
# overlay_failed で消した直後にカードを入れ直し、秒数を数え続けた）。印は site777_waiting.js が見る。
REMOVE_WAITING_JS = ("window.__site777WaitingDone=true;"
                     "document.getElementById('database-site777-waiting')?.remove();")


def waiting_card(window, layout, log=None, *, delay=WAITING_DELAY, wait=time.sleep, spawn=None, script=None):
    """keep_popups_here の content_loaded に渡す関数を返す。layout はカードの位置（取り込みカードと同じ場所に出す）。"""
    note = log.write if log else (lambda *a, **k: None)
    if spawn is None:
        spawn = lambda work: threading.Thread(target=work, name='site777-waiting-card', daemon=True).start()  # noqa: E731
    if script is None:
        from capture_card import CARD_JS
        waiting = (Path(__file__).resolve().parent / 'assets' / 'site777_waiting.js').read_text(encoding='utf-8')
        script = lambda: CARD_JS + '\n;window.__site777Layout=' + json.dumps(layout()) + ';\n' + waiting  # noqa: E731

    def show(finished):
        def later():
            wait(delay)
            # 最初のページ（pywebview の準備前）は run_js が読み込みの完了まで待つので、出さない。
            if finished() or not window.events.before_load.is_set():
                return
            try:
                shown = window.run_js(script())
            except Exception as error:  # noqa: BLE001 - 出せなくても、読み込み完了で取り込みカードが入る
                note('waiting_card_failed', error=type(error).__name__)
                return
            if shown in (True, 'true'):
                note('waiting_card')
        spawn(later)
    return show


def reload_page(window, url, invoke=None):
    """表示中のページを1回読み込み直す（3分後の自動の再開、2026-11-08）。
    window.load_url は WebView2 の Source に入れるだけで、表示中と同じURLでは読み込み直さない（2026-11-08、
    smoke_site777_session.py --failed-load の実 WebView2 で確認。再開しても「移動中」のまま90秒で止まっていた）。
    そのため CoreWebView2.Navigate を画面のスレッドで呼ぶ。移動の守り（NavigationStarting）はふだんどおり通る。
    invoke は試験用（画面のスレッドで呼ぶ関数を差し替える）。"""
    form = window.native

    def go():
        form.webview.CoreWebView2.Navigate(url)

    if invoke is None:
        from System import Func, Type
        invoke = lambda action: form.Invoke(Func[Type](action))  # noqa: E731
    invoke(go)


def run(data_dir, start_url=START_URL, window_id=None):
    import webview
    from pscube_import import keep_page_timers

    # 見えない窓でページの時計を1分に1回へ間引かせない・ほかの窓に覆われても見えている扱いにする（P’s CUBE と同じ起動設定。
    # 2026-11-21：2つ目の窓のグラフ待ちが毎分同じ秒にしか動いていなかった）。サイトへの間隔は Python 側の3〜5秒のまま。
    # 最小化はこれでも見えないままなので、グラフ待ちはカード側（prepare）が見えるまで待つ。
    keep_page_timers()
    window_id = clean_window_id(window_id)
    # 窓ごとに分けて測れるよう、行に窓の番号を付ける（窓の番号が無い単独の窓はプロセス番号。2026-12-10）。
    log = DiagnosticLog(data_dir, window=window_id or f'p{os.getpid()}')
    from site777_session import Session
    from capture_card import CARD_JS
    session = Session(data_dir, log, window_id=window_id)
    window = webview.create_window(TITLE, start_url, width=WINDOW_SIZE[0], height=WINDOW_SIZE[1],
                                   js_api=session)
    session._window = window
    handlers = []

    def install():
        try:
            handlers.extend(keep_popups_here(window, log, navigation_guard=session._navigation_starting,
                                             document_guard=session._document_allowed,
                                             navigation_done=session._navigation_done,
                                             content_loaded=waiting_card(window, session._layout, log)))
            from site777_history import install as install_history
            handlers.extend(install_history(window, log))
        except Exception as error:  # noqa: BLE001 - 表示は続ける。何が効かないかを残す
            log.write('setup_failed', error=str(error)[:200])

    if hasattr(window.events, 'before_show'):
        window.events.before_show += install
    # 明示的に有効にした開発時だけ、利用者が開いたページの資料を控える。
    # evaluate_js は表示済みDOMと画像を読むだけで、サイトへの要求は出さない。
    import site777_samples
    load_serial = [0]  # 読み込み完了の知らせの通し番号（待っている間に別の文書へ替わったかを見る）

    def loaded():
        load_serial[0] += 1
        serial = load_serial[0]
        session._loaded()
        # 重いときにページ・APIの準備より先に入れて失敗し、取り込みが止まっていた（2026-11-30、メルヘンと同じ）。
        from capture_card import wait_until_ready
        if wait_until_ready(window, 'state', lambda: load_serial[0] == serial) is None:
            return
        try:
            root = Path(__file__).resolve().parent / 'assets'
            window.evaluate_js(CARD_JS + '\n;' + (root / 'site777_capture.js').read_text(encoding='utf-8')
                + '\n;window.__site777Layout=' + json.dumps(session._layout()) + ';\n'
                + (root / 'site777_overlay.js').read_text(encoding='utf-8'))
        except Exception:
            session.pause('取り込みカードを表示できませんでした。窓を開き直してください。', 'overlay_failed')
            log.write('overlay_failed')
            try:
                window.run_js(REMOVE_WAITING_JS)  # 「読み込み待ち」のまま残さない
            except Exception:  # noqa: BLE001
                pass
        site777_samples.collect(window, data_dir, log)

    window.events.loaded += loaded
    take_finished_message(data_dir, window_id)  # この窓の古い知らせが残っていれば消す（別の窓の知らせは触らない）
    take_stop_message(data_dir, window_id)
    take_backup_message(data_dir, window_id)
    take_wait_message(data_dir, window_id)
    closed = threading.Event()
    window.events.closed += closed.set

    def watch_finished():
        while not closed.wait(0.5):
            try:
                if close_when_finished(session, window, data_dir, window_id):
                    log.write('closed_when_finished')
                    return
            except Exception as error:  # noqa: BLE001 - 閉じられなくても見張りは続ける
                log.write('close_failed', error=type(error).__name__)
            # 止まってから3分たったら自動で再開し、表示中のページを1回だけ読み込み直す（2026-11-08 利用者）。
            # 読み込み直しも移動の守り（別店舗・ログイン画面など）を通る。
            try:
                url = session._resume_if_due()
                # 再開のあとに利用者が止めたら、古い再開の読み込み直しはしない（2026-12-17 点検 03）。
                if url and session._resume_reload_ok():
                    reload_page(window, url)
            except Exception as error:  # noqa: BLE001 - 再開できなくても見張りは続ける
                log.write('resume_failed', error=type(error).__name__)
            try:
                session._check_hidden_wait()
            except Exception as error:  # noqa: BLE001 - 待機知らせで監視を止めない
                log.write('hidden_wait_check_failed', error=type(error).__name__)
            publish()

    def publish():
        # ほかの窓が閉じるときに「まだ取り込み中の窓があるか」を見られるよう、この窓の状態を残す（2026-12-03 指摘3）。
        try:
            stopped = session._publish_window()
        except Exception as error:  # noqa: BLE001 - 状態を残せなくても取り込みは続ける
            log.write('window_state_failed', error=type(error).__name__)
            return
        if stopped:
            # 取り込み中だったこの窓が閉じずに止まった。閉じたほかの窓が書き出しを譲っていれば、ここで書く。
            try:
                session._backup_if_handed_over()
            except Exception as error:  # noqa: BLE001 - 書けなくても印が残り、閉じたときに書く
                log.write('backup_handed_over_failed', error=type(error).__name__)

    publish()
    threading.Thread(target=watch_finished, daemon=True).start()
    log.write('start')
    # pywebview の初期設定はシークレットモード（閉じるとCookieが消える）なので、
    # private_mode=False と専用の保存先でログインを残す。
    webview.start(gui='edgechromium', private_mode=False, user_agent=ANDROID_USER_AGENT,
                  storage_path=str(webview_storage(data_dir)))
    backup_after_close(session, data_dir, log, window_id)


def runtime_root():
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else runtime_root() / 'data',
        window_id=sys.argv[2] if len(sys.argv) > 2 else None)
