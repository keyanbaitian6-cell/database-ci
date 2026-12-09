"""PCのスリープの扱い（2026-11-06 利用者「取り込み中はスリープ禁止」。取り込み後の5分後のスリープは
2026-11-22 利用者「自動スリープは取り消そう」でやめた。取り込み後の確認の記録は残す）。"""
import contextlib
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import power  # noqa: E402
import pscube_import  # noqa: E402


class PowerTests(unittest.TestCase):
    def test_keep_awake_sets_and_clears_the_system_required_flag(self):
        kernel = mock.Mock()
        kernel.SetThreadExecutionState.return_value = 0x80000000
        self.assertTrue(power.keep_awake(True, kernel32=kernel))
        self.assertTrue(power.keep_awake(False, kernel32=kernel))
        self.assertEqual([c.args[0] for c in kernel.SetThreadExecutionState.call_args_list],
                         [0x80000001, 0x80000000], 'ONの間は ES_CONTINUOUS|ES_SYSTEM_REQUIRED、解くときは ES_CONTINUOUS だけ')

    def test_awake_while_holds_during_the_body_and_clears_after(self):
        # 2026-12-10：日次学習の計算中は眠らせない。解くのも同じ裏のスレッド（スレッドごとの設定のため）。
        kernel = mock.Mock()
        threads = []
        kernel.SetThreadExecutionState.side_effect = lambda flags: threads.append(threading.get_ident()) or 0x80000000
        with power.awake_while(60, kernel32=kernel):
            for _ in range(200):
                if kernel.SetThreadExecutionState.call_count:
                    break
                time.sleep(.01)
            self.assertEqual([c.args[0] for c in kernel.SetThreadExecutionState.call_args_list], [0x80000001])
        self.assertEqual([c.args[0] for c in kernel.SetThreadExecutionState.call_args_list], [0x80000001, 0x80000000])
        self.assertEqual(len(set(threads)), 1, '入れるのと解くのは同じスレッド')
        self.assertNotEqual(threads[0], threading.get_ident(), '呼んだ側のスレッドには残さない')

    def test_awake_while_clears_at_the_limit_even_if_the_body_is_still_running(self):
        kernel = mock.Mock()
        kernel.SetThreadExecutionState.return_value = 0x80000000
        hit = threading.Event()
        with power.awake_while(.05, kernel32=kernel, on_limit=hit.set):
            self.assertTrue(hit.wait(5), '上限で on_limit が呼ばれる')
            for _ in range(200):
                if kernel.SetThreadExecutionState.call_count >= 2:
                    break
                time.sleep(.01)
            self.assertEqual([c.args[0] for c in kernel.SetThreadExecutionState.call_args_list],
                             [0x80000001, 0x80000000], '中の処理が続いていても、上限で解く')

    def test_awake_while_does_nothing_without_windows(self):
        with mock.patch.object(power, '_kernel32', return_value=None):
            with power.awake_while(60):
                pass

    def test_daily_learning_runs_inside_awake_while(self):
        import daily_learning_runtime as runtime
        seen = []

        @contextlib.contextmanager
        def fake(limit, **kwargs):
            seen.append(('in', limit))
            yield
            seen.append(('out', limit))

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(runtime.power, 'awake_while', fake), \
                mock.patch.object(runtime, '_run', side_effect=lambda *a, **k: seen.append('run') or {'status': 'ok'}):
            runtime.run(tmp)
        self.assertEqual(seen, [('in', runtime.KEEP_AWAKE_SECONDS), 'run', ('out', runtime.KEEP_AWAKE_SECONDS)])
        self.assertLessEqual(runtime.KEEP_AWAKE_SECONDS, 30 * 60, '止まったままでも眠れるよう、上限は短く')

    def test_the_app_never_puts_the_pc_to_sleep_after_a_capture(self):
        # 2026-11-22 利用者「自動スリープは取り消そう」。取り込み窓が閉じると日次学習・前向き検証が裏で動き始めるので、
        # その途中で眠ると8:00・9:00の締切を逃す。スリープにする関数・呼び出し・5分の数え下げが戻っていないこと。
        root = Path(__file__).resolve().parents[1]
        self.assertFalse(hasattr(power, 'sleep_now'))
        self.assertFalse(hasattr(power, 'SLEEP_DELAY_SECONDS'))
        for path in [root / 'app.py', *root.glob('*_import.py'), *root.glob('site777_*.py'), root / 'power.py']:
            source = path.read_text(encoding='utf-8')
            for word in ('SetSuspendState', 'sleep_now', 'SLEEP_DELAY_SECONDS', 'sleep_after_pscube', 'Toplevel(root)\n        dialog.title(\'5分後'):
                self.assertNotIn(word, source, f'{path.name} に {word}')
        app = (root / 'app.py').read_text(encoding='utf-8')
        self.assertIn("save_forward_after('P’s CUBE', message)\n        check_after_pscube(message, since)", app)
        self.assertIn("error_log.note(DATA_DIR, 'pscube.after_check', result)", app, '取り込み後の確認の記録は残す')

    def test_capture_problems_reads_only_this_session_and_needs_a_complete_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'errors.log').write_text('\n'.join([
                '2026-11-06T05:00:00+09:00\tpscube.save\t前の窓の失敗\t',
                '2026-11-06T06:10:00+09:00\tpscube.net_missing\t差枚は未取得\t',
                '2026-11-06T06:20:00+09:00\tpscube.net_missing\t差枚は未取得\t',
                '2026-11-06T06:30:00+09:00\tpscube.auto.rest\t休憩\t',
                '2026-11-06T06:40:00+09:00\tmeruhen.save.graph\t別のサイト\t',
            ]) + '\n', encoding='utf-8')
            since = '2026-11-06T06:00:00+09:00'
            self.assertEqual(pscube_import.capture_problems(tmp, 'すべて取り込みました（自動取り込みを停止しました）', since),
                             ['差枚が未取得の台 2件'])
            self.assertEqual(pscube_import.capture_problems(tmp, '11/5の分をすべて取り込みました（自動取り込みを停止しました）',
                                                            '2026-11-06T07:00:00+09:00'), [], '問題なし')
            stopped = pscube_import.capture_problems(tmp, '自動取り込みを止めました（通信エラー：HTTP 403）', '2026-11-06T07:00:00+09:00')
            self.assertEqual(len(stopped), 1)
            self.assertTrue(stopped[0].startswith('最後まで取り込めていません'))


if __name__ == '__main__':
    unittest.main()
