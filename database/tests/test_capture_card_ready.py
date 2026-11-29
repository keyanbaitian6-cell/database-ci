"""取り込みカードを入れる前の準備待ち（2026-11-30、多重起動で重いときにカードが入らず止まっていた）。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import capture_card  # noqa: E402


class Window:
    def __init__(self, answers):
        self.answers = list(answers)
        self.scripts = []

    def evaluate_js(self, script):
        self.scripts.append(script)
        answer = self.answers.pop(0) if self.answers else True
        if isinstance(answer, Exception):
            raise answer
        return answer


class WaitUntilReadyTests(unittest.TestCase):
    def wait(self, window, still_current=lambda: True, attempts=5):
        sleeps = []
        result = capture_card.wait_until_ready(window, 'get_auto_capture', still_current,
                                               sleep=sleeps.append, attempts=attempts, interval=0.25)
        return result, sleeps

    def test_waits_until_body_and_the_api_function_exist(self):
        window = Window([False, RuntimeError('読み込み途中'), None, True])
        result, sleeps = self.wait(window)
        self.assertIs(result, True)
        self.assertEqual(sleeps, [0.25, 0.25, 0.25])
        self.assertIn('document.body', window.scripts[0])
        self.assertIn("typeof window.pywebview.api.get_auto_capture === 'function'", window.scripts[0])

    def test_ready_page_is_not_delayed(self):
        result, sleeps = self.wait(Window([True]))
        self.assertEqual((result, sleeps), (True, []))

    def test_times_out_on_the_same_document_so_the_caller_still_tries_once(self):
        result, sleeps = self.wait(Window([False] * 10), attempts=3)
        self.assertIs(result, False)
        self.assertEqual(len(sleeps), 3)

    def test_gives_up_when_another_document_has_loaded(self):
        current = iter([True, False])
        window = Window([False] * 10)
        result, _ = self.wait(window, lambda: next(current, False))
        self.assertIsNone(result)
        self.assertEqual(len(window.scripts), 1, '新しい文書の読み込み完了で入れ直すので、古い方では待たない')

    def test_both_capture_windows_use_the_wait(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIn("wait_until_ready(window, 'get_auto_capture'",
                      (root / 'browser_import.py').read_text(encoding='utf-8'))
        self.assertIn("wait_until_ready(window, 'state'", (root / 'site777_browser.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
