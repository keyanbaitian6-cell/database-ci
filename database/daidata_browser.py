"""台データオンライン（daidata.goraggio.com/101200）をAndroidスマホとして開く取り込みブラウザ。

PCからスマホ表示で開くため、サイトセブン用ブラウザ（site777_browser.py）と同じ
Android Chrome の User-Agent・Client Hints・タッチ設定を使う。
利用規約の確認・同意や開始操作は利用者が行う。自動取り込みは起動時OFF。
Cookie は data/daidata-webview に保持し、既存サイト（site777・pscube・anaslo）と分離する。
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import threading
import time

import daidata_samples
from daidata_session import (
    BACKUP_NOTE_NAME,
    FINISHED_NAME,
    LAST_STOP_NAME,
    WAIT_NOTICE_NAME,
    Session,
)
from file_io import take_notice, write_notice
from site777_browser import (
    ANDROID_USER_AGENT,
    DiagnosticLog,
    WAITING_DELAY,
    WINDOW_SIZE,
    clean_window_id,
    keep_popups_here,
    notice_path,
    reload_page,
    runtime_root,
)

TOP_URL = 'https://daidata.goraggio.com/101200'
START_URL = 'https://daidata.goraggio.com/101200/list?mode=psModelNameSearch&ballPrice=20.00&ps=S'
TITLE = '台データオンライン（スマホとして表示）'
SAMPLE_SETTLE_SECONDS = 1.5
REMOVE_WAITING_JS = ("window.__daidataWaitingDone=true;"
                     "document.getElementById('database-daidata-waiting')?.remove();")


def webview_storage(data_dir) -> Path:
    """台データオンラインのCookie・同意状態を残す場所（dataの中、Git対象外）。"""
    folder = Path(data_dir).resolve() / 'daidata-webview'
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def close_when_finished(session, window, data_dir, window_id=None) -> bool:
    message = session._completed
    if not message or session._work_lock.locked():
        return False
    write_notice(notice_path(data_dir, FINISHED_NAME, window_id), message)
    window.destroy()
    return True


def take_finished_message(data_dir, window_id=None) -> str | None:
    return take_notice(notice_path(data_dir, FINISHED_NAME, window_id))


def take_backup_message(data_dir, window_id=None) -> str | None:
    return take_notice(notice_path(data_dir, BACKUP_NOTE_NAME, window_id))


def take_stop_message(data_dir, window_id=None) -> str | None:
    return take_notice(notice_path(data_dir, LAST_STOP_NAME, window_id))


def take_wait_message(data_dir, window_id=None) -> str | None:
    return take_notice(notice_path(data_dir, WAIT_NOTICE_NAME, window_id))


def backup_after_close(session, data_dir, log, window_id=None):
    try:
        note = session._backup_after_close()
    except Exception as error:  # noqa: BLE001
        log.write('backup_after_close_failed', error=type(error).__name__)
        note = f'バックアップに失敗（取り込みは保存済み）：{type(error).__name__}'
    finally:
        leave = getattr(session, '_leave_windows', None)
        if leave is not None:
            leave()
    if note:
        write_notice(notice_path(data_dir, BACKUP_NOTE_NAME, window_id),
                     f'{note}。本体の「バックアップ・同期」で状態を確かめてください（サイトへ戻る必要はありません）')
    return note


def waiting_card(window, layout, log=None, *, delay=WAITING_DELAY, wait=time.sleep, spawn=None, script=None):
    note = log.write if log else (lambda *a, **k: None)
    if spawn is None:
        spawn = lambda work: threading.Thread(target=work, name='daidata-waiting-card', daemon=True).start()  # noqa: E731
    if script is None:
        from capture_card import CARD_JS
        waiting = (Path(__file__).resolve().parent / 'assets' / 'daidata_waiting.js').read_text(encoding='utf-8')
        script = lambda: CARD_JS + '\n;window.__daidataLayout=' + json.dumps(layout()) + ';\n' + waiting  # noqa: E731

    def show(finished):
        def later():
            wait(delay)
            if finished() or not window.events.before_load.is_set():
                return
            try:
                shown = window.run_js(script())
            except Exception as error:  # noqa: BLE001
                note('waiting_card_failed', error=type(error).__name__)
                return
            if shown in (True, 'true'):
                note('waiting_card')
        spawn(later)
    return show


def run(data_dir, start_url=START_URL, window_id=None):
    import webview
    from capture_card import CARD_JS, wait_until_ready
    from pscube_import import keep_page_timers

    keep_page_timers()
    window_id = clean_window_id(window_id)
    log = DiagnosticLog(data_dir, name='daidata-browser.log', window=window_id or f'p{os.getpid()}')
    session = Session(data_dir, log, window_id=window_id)
    window = webview.create_window(TITLE, start_url, width=WINDOW_SIZE[0], height=WINDOW_SIZE[1],
                                   js_api=session)
    session._window = window
    handlers = []

    def install():
        try:
            handlers.extend(keep_popups_here(
                window, log,
                navigation_guard=session._navigation_starting,
                document_guard=session._document_allowed,
                document_filter='https://daidata.goraggio.com/*',
                navigation_done=session._navigation_done,
                content_loaded=waiting_card(window, session._layout, log),
            ))
            from site777_history import install as install_history
            handlers.extend(install_history(window, log))
        except Exception as error:  # noqa: BLE001
            log.write('setup_failed', error=str(error)[:200])

    if hasattr(window.events, 'before_show'):
        window.events.before_show += install

    closed = threading.Event()
    window.events.closed += closed.set
    load_serial = [0]

    def loaded():
        load_serial[0] += 1
        serial = load_serial[0]
        session._loaded()
        if wait_until_ready(window, 'state', lambda: load_serial[0] == serial) is None:
            return
        try:
            root = Path(__file__).resolve().parent / 'assets'
            window.evaluate_js(
                CARD_JS + '\n;'
                + (root / 'daidata_capture.js').read_text(encoding='utf-8')
                + '\n;window.__daidataLayout=' + json.dumps(session._layout()) + ';\n'
                + (root / 'daidata_overlay.js').read_text(encoding='utf-8')
                + '\n;' + (root / 'daidata_sao_card.js').read_text(encoding='utf-8')
            )
        except Exception:
            session.pause('取り込みカードを表示できませんでした。窓を開き直してください。', 'overlay_failed')
            log.write('overlay_failed')
            try:
                window.run_js(REMOVE_WAITING_JS)
            except Exception:  # noqa: BLE001
                pass
        if daidata_samples.enabled(data_dir):
            def capture_later():
                if closed.wait(SAMPLE_SETTLE_SECONDS):
                    return
                if load_serial[0] != serial or closed.is_set():
                    return
                daidata_samples.collect(window, data_dir, log)
            threading.Thread(target=capture_later, name='daidata-sample-capture', daemon=True).start()

    window.events.loaded += loaded
    take_finished_message(data_dir, window_id)
    take_stop_message(data_dir, window_id)
    take_backup_message(data_dir, window_id)
    take_wait_message(data_dir, window_id)

    def publish():
        try:
            stopped = session._publish_window()
        except Exception as error:  # noqa: BLE001
            log.write('window_state_failed', error=type(error).__name__)
            return
        if stopped:
            try:
                session._backup_if_handed_over()
            except Exception as error:  # noqa: BLE001
                log.write('backup_handed_over_failed', error=type(error).__name__)

    def capture_sao():
        from daidata_sao import page_reader
        return session._run_sao(page_reader(window, lambda url: reload_page(window, url), closed), closed.is_set)

    def watch_finished():
        sao_after_slots = False
        while not closed.wait(0.5):
            try:
                # スロットが最後まで終わったら、窓を閉じる前に SAO（4円パチンコ1機種）も続けて取る（2026-12-23 利用者の決定）。
                if session._completed and not sao_after_slots and not session._work_lock.locked():
                    sao_after_slots = True
                    text = capture_sao()
                    if text:
                        session._completed = f'{session._completed} {text}'
                elif session._sao_due():
                    capture_sao()
            except Exception as error:  # noqa: BLE001 - SAOの失敗でスロットの完了を止めない
                log.write('sao_failed', error=type(error).__name__)
            try:
                if close_when_finished(session, window, data_dir, window_id):
                    log.write('closed_when_finished')
                    return
            except Exception as error:  # noqa: BLE001
                log.write('close_failed', error=type(error).__name__)
            try:
                url = session._resume_if_due()
                if url and session._resume_reload_ok():
                    reload_page(window, url)
            except Exception as error:  # noqa: BLE001
                log.write('resume_failed', error=type(error).__name__)
            try:
                if session._return_if_due():
                    reload_page(window, start_url)
            except Exception as error:  # noqa: BLE001
                log.write('return_failed', error=type(error).__name__)
            try:
                session._check_hidden_wait()
            except Exception as error:  # noqa: BLE001
                log.write('hidden_wait_check_failed', error=type(error).__name__)
            publish()

    publish()
    threading.Thread(target=watch_finished, daemon=True).start()
    log.write('start')
    webview.start(gui='edgechromium', private_mode=False, user_agent=ANDROID_USER_AGENT,
                  storage_path=str(webview_storage(data_dir)))
    backup_after_close(session, data_dir, log, window_id)
    log.write('closed')


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else runtime_root() / 'data',
        window_id=sys.argv[2] if len(sys.argv) > 2 else None)
