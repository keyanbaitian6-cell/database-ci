"""台データオンライン確認用ブラウザ・資料控え（daidata_browser / daidata_samples）の単体試験。実サイトには接続しない。"""
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import daidata_browser  # noqa: E402
import daidata_samples  # noqa: E402


class DaidataBrowserAndSamplesTest(unittest.TestCase):
    def payload(self, **changes):
        return {
            'url': 'https://daidata.goraggio.com/101200/unit_list?model=%EF%BE%8F%EF%BD%B2&ballPrice=20.00&ps=S',
            'title': 'P-STATION&Ⅱスロット館',
            'html': '<h1>P-STATION&Ⅱスロット館</h1><table><tr><td>1286</td></tr></table>',
            'images': [],
            'canvases': [],
            **changes,
        }

    def test_storage_is_isolated_under_data_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage = daidata_browser.webview_storage(tmp)
            self.assertEqual(storage.name, 'daidata-webview')
            self.assertTrue(storage.is_dir())
            self.assertEqual(daidata_browser.TOP_URL, 'https://daidata.goraggio.com/101200')
            self.assertEqual(
                daidata_browser.START_URL,
                'https://daidata.goraggio.com/101200/list?mode=psModelNameSearch&ballPrice=20.00&ps=S',
            )

    def test_waiting_card_and_close_when_finished(self):
        with tempfile.TemporaryDirectory() as tmp:
            done = []
            events = SimpleNamespace(before_load=SimpleNamespace(is_set=lambda: True))
            window = SimpleNamespace(
                events=events,
                run_js=lambda script: (done.append(script), True)[1],
                destroy=lambda: done.append('destroyed'),
            )
            notes = []
            show = daidata_browser.waiting_card(
                window, lambda: {'left': 10, 'top': 20},
                log=SimpleNamespace(write=lambda *a, **k: notes.append((a, k))),
                delay=0, wait=lambda _: None, spawn=lambda fn: fn(),
                script=lambda: 'waiting-script',
            )
            show(lambda: False)
            self.assertEqual(done, ['waiting-script'])
            self.assertEqual(notes, [(('waiting_card',), {})])

            # 完了時は通知を書いて窓を閉じる
            import threading
            session = SimpleNamespace(_completed='指定日（12/21）の取り込みが完了しました。', _work_lock=threading.Lock())
            self.assertTrue(daidata_browser.close_when_finished(session, window, tmp, window_id='w1'))
            self.assertIn('destroyed', done)
            self.assertEqual(daidata_browser.take_finished_message(tmp, 'w1'), session._completed)
            self.assertIsNone(daidata_browser.take_finished_message(tmp, 'w1'))

    def test_app_daidata_browser_command(self):
        import app
        cmd, folder = app.daidata_browser_command('win1')
        self.assertEqual(Path(cmd[1]).name, 'daidata_browser.py')
        self.assertEqual(cmd[-1], 'win1')
        self.assertEqual(folder, Path(cmd[1]).parent)
        self.assertEqual(Path(cmd[2]), folder / 'data')

    def test_same_page_normalizes_query_order_percent_encoding_and_fragment(self):
        a = 'https://daidata.goraggio.com/101200/unit_list?model=L%E6%9D%B1%E4%BA%AC%E5%96%B0%E7%A8%AE&ballPrice=20.00&ps=S'
        b = 'https://daidata.goraggio.com/101200/unit_list?ps=S&ballPrice=20.00&model=L東京喰種#top'
        c = 'https://daidata.goraggio.com/101200/detail?unit=1286&target_date=2026-12-21'
        d = 'https://daidata.goraggio.com/101200/detail?unit=1286&target_date=2026-12-20'
        self.assertTrue(daidata_samples.same_page(a, b))
        self.assertFalse(daidata_samples.same_page(c, d))
        self.assertFalse(daidata_samples.same_page(a, 'https://daidata.goraggio.com/999999/unit_list?ps=S'))

    def test_accept_and_non_target_pages_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for bad_url in (
                'https://daidata.goraggio.com/101200/accept',
                'https://daidata.goraggio.com/101200/agreement',
                'https://daidata.goraggio.com/999999/list?ps=S',
                'https://example.com/101200',
            ):
                self.assertIsNone(daidata_samples.save_sample(tmp, self.payload(url=bad_url)))
            self.assertIsNone(daidata_samples.save_sample(tmp, self.payload(html='<input type="password">')))
            self.assertFalse((Path(tmp) / 'daidata-samples').exists())

    def test_valid_pstation_sample_is_saved_and_page_change_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = daidata_samples.save_sample(tmp, self.payload())
            self.assertIsNotNone(saved)
            self.assertTrue(saved.is_file())
            self.assertEqual(saved.parent.name, 'daidata-samples')

            # 期限切れ・無効時は読まない
            daidata_samples.collect(object(), tmp, object())
            flag = Path(tmp) / 'daidata-samples.enabled'
            flag.touch()
            os.utime(flag, (1, 1))
            self.assertFalse(daidata_samples.enabled(tmp))

            # 作った直後の印は、時計の刻みの違いでわずかに未来に見えても有効。大きく未来なら無効（2026-12-22、WindowsのCI）
            for ahead, expected in ((0.02, True), (1, True), (60, False)):
                with patch.object(daidata_samples.time, 'time', return_value=1_000_000.0):
                    os.utime(flag, (1_000_000.0 + ahead,) * 2)
                    self.assertEqual(daidata_samples.enabled(tmp), expected, ahead)

            # 読み取り中のページ切替は拒否
            os.utime(flag, None)
            payload = self.payload()
            notes = []

            class MovingWindow:
                def __init__(self):
                    self.calls = 0

                def get_current_url(self):
                    self.calls += 1
                    return payload['url'] if self.calls == 1 else 'https://daidata.goraggio.com/101200/detail?unit=1'

                def evaluate_js(self, _):
                    return payload

            result = daidata_samples.collect(MovingWindow(), tmp, SimpleNamespace(write=lambda kind, **kw: notes.append((kind, kw))))
            self.assertIsNone(result)
            self.assertEqual(notes, [('sample_skipped', {'reason': 'page_changed'})])


if __name__ == '__main__':
    unittest.main()
