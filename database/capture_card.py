"""取り込み窓の共通カード。サイト固有の読取り・ボタンの処理は含めない。"""
import time
from pathlib import Path

CARD_JS = (Path(__file__).resolve().parent / 'assets' / 'capture_card.js').read_text(encoding='utf-8')

# カードを入れる前に、ページの body と pywebview の API（窓ごとの最初に使う関数）がそろうのを待つ（2026-11-30）。
# 窓を何枚も同時に開いて重いとき、読み込み完了の知らせが API の準備より先に届き、カードの差し込みが
# 「window.pywebview.api.get_auto_capture is not a function」「Cannot read properties of null (reading 'appendChild')」で
# 失敗して、その画面のまま取り込みが止まっていた（メルヘン 11/23〜11/30 に毎日2〜3回、data/errors.log）。
# 待つのは画面の中だけで、サイトへの要求は増えない。
READY_ATTEMPTS, READY_INTERVAL = 40, 0.25  # 最大約10秒


def ready_script(api_function):
    return ('!!(document.body && window.pywebview && window.pywebview.api && '
            f"typeof window.pywebview.api.{api_function} === 'function')")


def wait_until_ready(window, api_function, still_current=lambda: True, *, sleep=time.sleep,
                     attempts=READY_ATTEMPTS, interval=READY_INTERVAL):
    """カードを入れてよいか。True＝準備済み、False＝同じ文書のまま時間切れ（従来どおり入れてみる）、
    None＝待っている間に別の文書へ替わった（新しい文書の読み込み完了で入れ直すので、ここでは入れない）。"""
    script = ready_script(api_function)
    for _ in range(attempts):
        if not still_current():
            return None
        try:
            if window.evaluate_js(script) is True:
                return True
        except Exception:  # noqa: BLE001 - 読み込み途中で読めないときは次の回に見直す
            pass
        sleep(interval)
    return False if still_current() else None
