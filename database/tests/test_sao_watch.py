"""SAOの抜けの見張り：受け持ちの窓が途中で消えても、PCアプリが取り直す（2026-12-26、幸町の12/25が抜けた）。"""
import json
import tempfile
import threading
import types
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

import browser_import
import meruhen_sao
import process_lock
import sao
import sao_watch
from core import Store

SHOP = 'saiwaichou'
NOW = datetime(2026, 12, 26, 1, 43, tzinfo=sao.JST)


class WatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parents[1])
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.now, self.opened = NOW, []
        self.missing = {SHOP: ['2026-12-25']}
        self.taken = {(SHOP, '2026-12-25')}
        for target, value in (('sao_watch.sao.missing_days', lambda data, store, days: self.missing.get(store, [])),
                              ('sao_watch.slots_taken', lambda data, store, day, now, opened: (store, day) in self.taken)):
            patch = mock.patch(target, side_effect=value)
            patch.start()
            self.addCleanup(patch.stop)
        self.watch = self.make()

    def make(self):
        return sao_watch.Watch(self.data, self.opened.append, now=lambda: self.now)

    def ticks(self, count=2, watch=None):
        for _ in range(count):
            result = (watch or self.watch).tick(False)
            self.now += timedelta(minutes=1)
        return result

    def test_a_missed_day_opens_one_window_after_two_looks(self):
        self.assertEqual(self.ticks(1), ([], ''))
        notes, left = self.ticks(1)
        self.assertEqual(self.opened, [SHOP])
        self.assertIn('幸町のSAO（12/25）', notes[0])
        self.assertIn('まだ取れていません', left)
        self.ticks(20)
        self.assertEqual(self.opened, [SHOP], '続けて何度も開かない')
        self.missing = {}
        self.assertEqual(self.ticks(1), ([], ''), '取れたら表示も消える')

    def test_nothing_opens_while_a_window_is_taking_it(self):
        lock = meruhen_sao.Follow(self.data, SHOP, '').lock
        self.addCleanup(process_lock.release, lock)
        self.assertTrue(process_lock.hold(lock))
        self.assertEqual(self.ticks(5), ([], ''))
        process_lock.release(lock)
        self.ticks(1)
        self.assertEqual(self.opened, [], '終わった直後の1回では開かない')
        self.ticks(1)
        self.assertEqual(self.opened, [SHOP])

    def test_two_tries_an_hour_apart_then_only_the_message_stays(self):
        self.ticks(2)
        self.now += timedelta(minutes=61)
        self.ticks(2, self.make())   # アプリを開き直しても数え直さない
        self.assertEqual(self.opened, [SHOP, SHOP])
        self.now += timedelta(hours=5)
        notes, left = self.ticks(3)
        self.assertEqual((self.opened, notes), ([SHOP, SHOP], []))
        self.assertIn('取り直しても取れていません', self.ticks(2, self.make())[1])
        self.missing[SHOP].append('2026-12-26')
        self.taken.add((SHOP, '2026-12-26'))
        self.ticks(2, self.make())
        self.assertEqual(len(self.opened), 3, '次の日の抜けは、また取り直す')

    def test_a_failed_window_rests_first(self):
        with mock.patch.object(meruhen_sao.Follow, '_rested', return_value=True):
            self.ticks(4)
        self.assertEqual(self.opened, [])

    def test_days_without_slots_are_left_alone(self):
        self.taken = set()
        self.assertEqual(self.ticks(4), ([], ''))
        self.assertEqual(self.opened, [])

    def test_a_note_that_cannot_be_written_opens_nothing(self):
        with mock.patch('sao_watch.atomic_writer', side_effect=OSError('disk full')):
            self.ticks(3)
        self.assertEqual(self.opened, [])


class SlotsTakenTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parents[1])
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)

    def save(self, **extra):
        db = Store(self.data / 'database.sqlite3')
        try:
            db.save([dict(store=SHOP, kind_code=21, day='2026-12-25', machine='甲機', rack=1, games=3000, bb=9, rb=3,
                          max_hold=900, **extra)])
        finally:
            db.close()

    def taken(self, now, windows_open=False):
        return sao_watch.slots_taken(self.data, SHOP, '2026-12-25', now, windows_open)

    def test_the_mark_or_a_finished_night(self):
        morning = datetime(2026, 12, 26, 9, tzinfo=sao.JST)
        self.assertFalse(self.taken(morning), '保存が無い')
        self.save()
        self.assertFalse(self.taken(morning), '利用者が表だけで取った日')
        meruhen_sao.note_graph_gone(self.data, SHOP, '2026-12-26')
        self.assertFalse(self.taken(morning), 'グラフが消えたのは次の日から')
        meruhen_sao.note_graph_gone(self.data, SHOP, '2026-12-25')
        self.assertTrue(self.taken(morning), 'サイトからグラフが消えた日は、当り履歴で取れるので取り直す')
        (self.data / meruhen_sao.GONE_NOTE).unlink()
        with mock.patch('sao_watch.core.has_graph', return_value=True):
            self.assertTrue(self.taken(morning))
            self.assertFalse(self.taken(NOW), '夜のうちは、窓の照合の印を待つ')
            self.assertFalse(self.taken(morning, windows_open=True))
    def test_a_window_left_open_all_night_does_not_block_the_retake(self):
        """2026-12-27：動いていない窓が朝まで残り、名掛丁の12/26を一晩中取り直さなかった。保存が60分止まっていれば待たない。"""
        self.save(captured_at='2026-12-26T01:35:17+09:00')
        meruhen_sao.note_graph_gone(self.data, SHOP, '2026-12-25')
        at = lambda hour, minute=0: datetime(2026, 12, 26, hour, minute, tzinfo=sao.JST)
        self.assertFalse(self.taken(at(2, 50), windows_open=True), '3時までは待つ')
        self.assertTrue(self.taken(at(3, 1), windows_open=True))
        self.save(captured_at='2026-12-26T06:20:00+09:00')
        self.assertFalse(self.taken(at(6, 30), windows_open=True), 'まだ取り込んでいる')
        self.assertTrue(self.taken(at(6, 30)), '窓が無ければ待たない')
        self.assertTrue(self.taken(at(7, 20), windows_open=True))

    def test_the_mark_is_enough_with_other_windows_open(self):
        self.save()
        with mock.patch('sao_watch.capture_wait.complete_stores', return_value={SHOP}):
            self.assertTrue(self.taken(NOW, windows_open=True), '印があれば、ほかの窓が開いていてもよい')


class SessionTests(unittest.TestCase):
    """窓の側：閉じたら受け持ちの鍵をすぐ手放す・SAOだけの窓・単独の窓も操作の返事を待ち続けない。"""

    def run_session(self, during, **options):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parents[1])
        self.addCleanup(tmp.cleanup)
        data = Path(tmp.name)
        events = mock.MagicMock()
        closed = []

        class Hook:
            def __iadd__(self, handler):
                closed.append(handler)
                return self
        events.closed = Hook()
        window = mock.Mock(events=events)
        window.evaluate_js.return_value = True
        window.destroy.side_effect = lambda: [handler() for handler in closed]
        made = []
        original = browser_import._Bridge

        def bridge(*args, **kwargs):
            made.append(original(*args, **kwargs))
            return made[-1]
        webview = types.SimpleNamespace(create_window=lambda *args, **kw: window,
                                        start=lambda func, **kw: during(func, made[0], window, closed, data))
        with mock.patch.dict('sys.modules', webview=webview), \
             mock.patch.object(browser_import, '_Bridge', side_effect=bridge), \
             mock.patch.object(browser_import, 'install_bounded_webview2_evaluation') as bounded, \
             mock.patch.object(browser_import, 'install_webview2_handlers', return_value=[]), \
             mock.patch.object(browser_import, 'backup_after_session') as backup, \
             mock.patch('pscube_import.use_system_dns'):
            events.before_show.__iadd__ = mock.Mock(side_effect=lambda handler: handler())
            browser_import.run_session(data / 'database.sqlite3', data, 'w1', store=SHOP, **options)
        return made[0], window, bounded, backup

    def test_closing_the_window_frees_the_store_before_the_backup(self):
        def during(func, bridge, window, closed, data):
            bridge._follow = meruhen_sao.Follow(data, SHOP, '')
            self.lock = bridge._follow.lock
            self.assertTrue(process_lock.hold(self.lock))
            window.destroy()
            self.assertFalse(process_lock.is_locked(self.lock), '書き出しの前に手放す')
        _, _, bounded, backup = self.run_session(during)
        backup.assert_called_once()
        bounded.assert_called_once()

    def test_the_sao_only_window_goes_straight_to_the_missing_day(self):
        def during(func, bridge, window, closed, data):
            self.addCleanup(lambda: bridge._follow and bridge._follow.close())
            thread = threading.Thread(target=func, daemon=True)
            thread.start()
            bridge._overlay_ready.set()
            for _ in range(100):
                if window.load_url.called:
                    break
                thread.join(.05)
            window.destroy()
            thread.join(5)
        _, window, _, _ = self.run_session(during, sao_only=True)
        self.assertIn('standlist_pachi', window.load_url.call_args.args[0])

    def test_the_sao_only_window_waits_until_the_entrance_opens(self):
        """入口が HTTP 500 だったのに準備ができたとみなし、SAOを1台も取らずに閉じていた（2026-12-27、実際の窓の模擬試験で見つけた）。"""
        def during(func, bridge, window, closed, data):
            self.addCleanup(lambda: bridge._follow and bridge._follow.close())
            connection = bridge._connection
            connection.start(bridge._start_url, 1)
            self.assertTrue(connection.http_error(bridge._start_url, 500))
            bridge._overlay_ready.set()
            thread = threading.Thread(target=func, daemon=True)
            thread.start()
            thread.join(1.5)
            window.load_url.assert_not_called()
            window.destroy.assert_not_called()
            self.assertIn('自動で再開します（1/3回目）', bridge.get_auto_capture()['message'])
            connection.start(bridge._start_url, 2)   # 開き直せた
            for _ in range(100):
                if window.load_url.called:
                    break
                thread.join(.05)
            window.destroy()
            thread.join(5)
        _, window, _, _ = self.run_session(during, sao_only=True)
        self.assertIn('standlist_pachi', window.load_url.call_args.args[0])

    def test_an_unanswered_check_page_closes_with_a_reason(self):
        def during(func, bridge, window, closed, data):
            func()
            log = (data / 'errors.log').read_text(encoding='utf-8')
            self.assertIn('SAOを取り直せませんでした', log)
        with mock.patch.object(browser_import, 'SAO_ONLY_WAIT_SECONDS', 0):
            _, window, _, _ = self.run_session(during, sao_only=True)
        window.load_url.assert_not_called()


if __name__ == '__main__':
    unittest.main()
