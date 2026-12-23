"""Opt-in Windows/WebView2 check: py tests/smoke_browser_lifecycle.py.

Uses an empty local page and a disposable database, never the shop or user data.
The parent bounds the test so a regression in JS API injection cannot hang CI.

2つの窓を別々のプロセスで開いて閉じる。
- 保存した窓：保存の処理がまだ終わらないうちに閉じても、終わりを待ってから、その台も入れて書き出す。
- 何も保存しなかった窓：書き出さない（2026-12-07 洗い出し#8）。
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def machine(rack):
    return dict(store='nagamachiminami', kind_code=21, day='2026-09-27', machine='テスト', rack=rack,
                games=3000, bb=10, rb=5, max_hold=500)


def save_process(payload, db_path):
    """窓が起こす保存の処理の代わり。窓が閉じたあとに保存が終わるよう、少し待ってから1台を保存する。"""
    from core import Store

    Path(payload).unlink()
    time.sleep(3)
    db = Store(db_path)
    db.save([machine(2)])
    db.close()


def child(folder, saves):
    import browser_import
    import webview
    from core import (AUTO_BACKUP_NAME, Store, VIEWER_FILE_NAME, VIEWER_STORE_FILE_NAMES, save_settings)
    from output_log import FILE_NAME as OUTPUT_LOG

    folder = Path(folder)
    db_path = folder / 'data' / 'database.sqlite3'
    db_path.parent.mkdir()
    sync = folder / 'sync'
    sync.mkdir()
    save_settings(db_path.parent, sync_dir=str(sync))
    db = Store(db_path)
    db.save([machine(1)])
    db.close()
    original_create = webview.create_window
    observed = {}

    def create(title, url, **kwargs):
        window = original_create(title, html='<html><body>Local lifecycle test</body></html>',
                                 hidden=True, **kwargs)

        def closed():
            if 'saving' in observed:
                observed['closed_while_saving'] = observed['saving'].poll() is None

        def loaded():
            try:
                observed['api'] = window.evaluate_js('Object.keys(window.pywebview.api)')
                observed['checked'] = json.loads(kwargs['js_api']._checked(json.dumps(
                    dict(store='nagamachiminami', day='2026-09-27'))))
                if saves:
                    # 保存の処理の起動・数え方は本物を使い、起動するプログラムだけをこのファイルに替える。
                    bridge = kwargs['js_api']
                    bridge._script_path = str(Path(__file__).resolve())
                    observed['spawned'] = bridge._spawn('table', '{}')
                    observed['saving'] = bridge._children[-1]
            except Exception as exc:
                observed['error'] = repr(exc)
            finally:
                # Let other loaded handlers (the real overlay) finish first.
                threading.Timer(0.5, window.destroy).start()

        window.events.loaded += loaded
        window.events.closed += closed
        return window

    webview.create_window = create
    browser_import.is_allowed_url = lambda url: True  # only this local test page
    browser_import.run_session(db_path, folder / 'reports')
    assert 'error' not in observed, observed
    assert 'submit_table' in observed.get('api', []), observed
    assert 'submit_graph' in observed['api'], observed
    assert all('.' not in name for name in observed['api']), observed
    browser_log = [json.loads(line) for line in
                   (db_path.parent / 'logs' / browser_import.BROWSER_LOG).read_text(encoding='utf-8').splitlines()]
    skipped = [entry.get('reason') for entry in browser_log if entry['kind'] == 'backup_skipped']
    if not saves:
        assert skipped == ['no_saves'], browser_log
        assert not list(sync.iterdir()), list(sync.iterdir())
        assert not (db_path.parent / OUTPUT_LOG).exists()
        print('PASS: nothing saved, browser closed, no backup written', flush=True)
        return
    assert observed.get('spawned') is True, observed
    assert observed.get('closed_while_saving') is True, observed
    assert skipped == [], browser_log
    viewer = json.loads((sync / VIEWER_FILE_NAME).read_text(encoding='utf-8'))
    store_viewer = sync / VIEWER_STORE_FILE_NAMES['nagamachiminami']
    records = json.loads(store_viewer.read_text(encoding='utf-8'))['records']
    assert sorted(record['rack'] for record in records) == [1, 2], records
    assert any(e['day'] == '2026-09-27' and e['name'] == '超探す楽しみ'
               for e in viewer['date_events'])
    full = sync / AUTO_BACKUP_NAME
    assert full.is_file()
    entry = json.loads((db_path.parent / OUTPUT_LOG).read_text(encoding='utf-8'))
    assert entry['reasons'] == ['取り込み窓を閉じたあと'], entry
    assert entry['stages']['meruhen_full_backup']['shared_bytes'] == full.stat().st_size, entry
    print('PASS: API ready, browser closed while saving, backup completed with that save, event exported', flush=True)


if __name__ == '__main__':
    if len(sys.argv) == 5 and sys.argv[1] == '--confirm-table':
        save_process(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 4 and sys.argv[1] == '--child':
        child(sys.argv[2], sys.argv[3] == 'save')
    else:
        for case in ('save', 'no-save'):
            with tempfile.TemporaryDirectory(prefix='tmp-browser-smoke-', dir=ROOT) as folder:
                subprocess.run([sys.executable, str(Path(__file__).resolve()), '--child', folder, case],
                               cwd=ROOT, timeout=45, check=True)
