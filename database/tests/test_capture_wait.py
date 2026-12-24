"""取り込みの終わった店の学習を、開いたままの窓で待たせない（2026-12-24 利用者の決定）。

12/24 は、幸町・ベガス名掛丁の取り込みが 1:33 に残り0になったのに、人間認証待ちの窓と1つだけ開いた窓が朝まで残り、
3店の学習が 8:00 まで始まらなかった。実サイト・実データは使わない。"""
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock
from urllib.parse import quote

import browser_import as bi
import capture_wait
import core
import daily_learning_runtime as runtime
import forward_validation
from tests.test_meruhen_bulk import DAY as LIST_DAY, LIST, FakeBridge, FakeWindow
from tests.test_meruhen_review import app_functions

NOW = datetime.fromisoformat('2026-12-24T01:40:00+09:00')
DAY = '2026-12-23'
MERUHEN = {'nagamachiminami', 'saiwaichou', 'vegasnakakecho'}
DONE_AT = datetime.fromisoformat('2026-12-24T00:30:00+09:00').timestamp()


def row(store, rack, *, day=DAY, graph=True, machine='甲', captured='2026-12-24T00:30:00+09:00'):
    # 500G未満で大当たり0回の台はグラフ不要（済み）、当たりのある台はグラフが無ければ残り。
    return dict(store=store, kind_code=21, day=day, machine=machine, rack=rack, games=499 if graph else 3000,
                bb=0 if graph else 10, rb=0 if graph else 5, max_hold=0, captured_at=captured)


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)

    def save(self, *rows):
        db = core.Store(self.data / 'database.sqlite3')
        try:
            db.save(list(rows))
        finally:
            db.close()

    def finish(self, *stores, day=DAY):
        for store in stores:
            self.save(row(store, 1, day=day), row(store, 2, day=day))
            self.assertTrue(capture_wait.note_complete(self.data, store, day, DONE_AT))

    def held(self, held):
        return capture_wait.still_held(self.data, held, NOW)


class StillHeldTests(Folder):
    def test_the_night_of_dec_24_releases_the_two_finished_stores(self):
        self.finish('saiwaichou', 'vegasnakakecho')
        self.save(row('nagamachiminami', 1), row('nagamachiminami', 2, graph=False))
        # 1つだけ開いた窓（店が分からない）と、長町南の一括の窓
        self.assertEqual(self.held({'meruhen'}), {'nagamachiminami'})
        self.assertEqual(self.held({'nagamachiminami'}), {'nagamachiminami'})
        self.assertEqual(self.held({'saiwaichou', 'nagamachiminami'}), {'nagamachiminami'})
        self.assertEqual(self.held(set()), set())

    def test_nothing_waits_when_every_store_is_finished(self):
        self.finish(*MERUHEN)
        self.assertEqual(self.held({'meruhen'}), set())

    def test_rows_without_the_mark_still_wait(self):
        # 一覧の途中まで取った店は、保存した分だけ見れば残り0でも、まだ終わっていない。
        self.save(row('saiwaichou', 1), row('saiwaichou', 2))
        self.assertEqual(self.held({'meruhen'}), {'meruhen'})
        self.assertEqual(self.held({'saiwaichou'}), {'saiwaichou'})

    def test_a_graph_left_after_the_mark_waits_again(self):
        self.finish('saiwaichou')
        self.assertEqual(self.held({'saiwaichou'}), set())
        self.save(row('saiwaichou', 3, graph=False))
        self.assertEqual(self.held({'saiwaichou'}), {'saiwaichou'})

    def test_a_mark_for_another_day_does_not_count(self):
        self.finish('saiwaichou', day='2026-12-22')
        self.save(row('saiwaichou', 1))
        self.assertEqual(self.held({'saiwaichou'}), {'saiwaichou'})

    def test_daytime_numbers_that_a_window_would_take_again_leave_no_mark(self):
        noon = datetime.fromisoformat('2026-12-23T12:00:00+09:00').timestamp()
        late = datetime.fromisoformat('2026-12-23T23:00:00+09:00').timestamp()
        self.assertFalse(capture_wait.note_complete(self.data, 'saiwaichou', DAY, noon))
        self.assertFalse(capture_wait.note_complete(self.data, 'saiwaichou', DAY, late - 1))
        self.assertFalse(capture_wait.note_complete(self.data, 'saiwaichou', DAY, None))
        self.assertEqual(list(self.data.iterdir()), [])
        self.assertTrue(capture_wait.note_complete(self.data, 'saiwaichou', DAY, late))
        # 23:00 以降の表は、いつ開いた窓も「古い」とみない。
        for opened in ('2026-12-23T23:40:00+09:00', '2026-12-24T08:00:00+09:00', '2026-12-26T08:00:00+09:00'):
            self.assertLessEqual(core.stale_capture_cutoff(DAY, datetime.fromisoformat(opened)), late)

    def test_finishing_an_older_day_keeps_the_newer_mark(self):
        self.finish('saiwaichou')
        self.assertFalse(capture_wait.note_complete(self.data, 'saiwaichou', '2026-12-20', DONE_AT))
        self.assertEqual(self.held({'saiwaichou'}), set())

    def test_unreadable_marks_and_databases_wait(self):
        self.finish('saiwaichou')
        mark = self.data / capture_wait.FOLDER / 'saiwaichou.json'
        good = mark.read_text(encoding='utf-8')
        for broken in ('', '[]', '{"day": 5, "capture_floor": 1}', '{"day": "2026-12-23"}'):
            mark.write_text(broken, encoding='utf-8')
            self.assertEqual(self.held({'saiwaichou'}), {'saiwaichou'}, broken)
        mark.write_text(good, encoding='utf-8')
        with mock.patch.object(capture_wait.error_log, 'record') as record:
            (self.data / 'database.sqlite3').write_bytes('壊れた'.encode() * 500)
            self.assertEqual(self.held({'saiwaichou'}), {'saiwaichou'})
        record.assert_called_once()

    def test_learning_starts_for_the_finished_stores_while_the_window_stays_open(self):
        self.finish('saiwaichou', 'vegasnakakecho')
        # P-STATION は 1:23 に保存済みだった
        patcher = mock.patch.object(runtime, 'unsaved_stores', return_value=sorted(MERUHEN))
        patcher.start()
        self.addCleanup(patcher.stop)
        due, last = runtime.run_due(self.data, NOW, None, skip_sources=('meruhen',))
        self.assertFalse(due, '直す前：店の分からない窓が1つあるだけで3店とも待つ')
        skip = tuple(sorted(self.held({'meruhen'})))
        due, mark = runtime.run_due(self.data, NOW, last, skip_sources=skip)
        self.assertTrue(due)
        self.assertFalse(runtime.run_due(self.data, NOW, mark, skip_sources=skip)[0], '同じ状態で毎分くり返さない')
        self.assertTrue(runtime.run_due(self.data, NOW, mark, on_close=True, skip_sources=())[0],
                        '窓が閉じたら残りの店も動かす')


class AppTests(Folder):
    def env(self, **more):
        env = dict(capture_tracker=forward_validation.CaptureWindowTracker(), DATA_DIR=self.data, error_log=mock.Mock(),
                   meruhen_held=lambda: {'meruhen'}, capture_open=lambda source=None: False)
        env.update(more)
        app_functions({'open_sources'}, env)
        return env

    def test_open_sources_drops_the_finished_store(self):
        env = self.env()
        self.assertEqual(env['open_sources'](), ('meruhen',))
        with mock.patch.object(capture_wait, 'still_held', return_value={'nagamachiminami'}) as still:
            self.assertEqual(env['open_sources'](), ('nagamachiminami',))
        still.assert_called_once_with(self.data, {'meruhen'})
        self.assertEqual(env['open_sources'](exclude='meruhen'), ())

    def test_a_failure_while_checking_keeps_waiting(self):
        env = self.env()
        with mock.patch.object(capture_wait, 'still_held', side_effect=RuntimeError('模擬失敗')):
            self.assertEqual(env['open_sources'](), ('meruhen',))
        env['error_log'].record.assert_called_once()


class WaitingTextTests(Folder):
    def window(self, label, opened, *, source='meruhen', store=None):
        return {'label': label, 'source': source, 'store': store, 'opened': datetime.fromisoformat(opened)}

    def text(self, windows, skip, *, saved='2026-12-24T01:33:00+09:00', now=NOW):
        with mock.patch.object(core, 'db_changed_at', return_value=datetime.fromisoformat(saved).timestamp()):
            return capture_wait.waiting_text(self.data, windows, skip, now)

    def test_a_lone_window_is_named_with_the_time_it_was_opened(self):
        alone = self.window('メルヘン', '2026-12-24T01:05:00+09:00')
        self.assertEqual(self.text([alone], ('meruhen',)), '待っている窓：メルヘン（01:05から）')
        late = self.text([alone], ('meruhen',), now=datetime.fromisoformat('2026-12-24T07:33:00+09:00'))
        self.assertIn('360分間、新しい保存がありません', late)
        self.assertIn('窓を閉じてください', late)

    def test_only_windows_that_hold_an_unsaved_store_are_named(self):
        windows = [self.window('メルヘン（長町南・上）', '2026-12-24T01:31:00+09:00', store='nagamachiminami'),
                   self.window('メルヘン（幸町・上）', '2026-12-24T01:31:00+09:00', store='saiwaichou'),
                   self.window('台データオンライン', '2026-12-24T01:31:00+09:00', source='pscube')]
        self.assertEqual(self.text(windows, ('nagamachiminami',)), '待っている窓：メルヘン（長町南・上）（01:31から）')
        with mock.patch.object(runtime, 'unsaved_stores', return_value=['pscube:c740601:20']):
            self.assertEqual(self.text(windows, ('nagamachiminami',)), '')
        self.assertEqual(self.text(windows, ()), '')

    def test_a_window_opened_just_now_is_not_blamed_for_an_old_save(self):
        fresh = self.window('メルヘン', '2026-12-24T08:52:00+09:00')
        text = self.text([fresh], ('meruhen',), now=datetime.fromisoformat('2026-12-24T08:55:00+09:00'))
        self.assertNotIn('新しい保存がありません', text)

    def test_the_tracker_remembers_when_a_window_was_opened(self):
        tracker = forward_validation.CaptureWindowTracker()
        with mock.patch.object(forward_validation, '_clock', return_value=NOW):
            entry = tracker.add(object(), 'メルヘン')
        self.assertEqual(self.text(tracker.windows(), ('meruhen',)), '待っている窓：メルヘン（01:40から）')
        tracker.remove(entry)
        self.assertEqual(tracker.windows(), [])


class WindowMarksTests(Folder):
    """取り込み窓が、一覧の全機種を照合できたときだけ印を残す。"""

    def ask(self, names, *rows, tables_only=False):
        self.save(*rows)
        bridge = bi._Bridge(self.data / 'database.sqlite3', self.data, __file__)
        if tables_only:
            bridge.set_tables_only(True)
        bridge.set_auto_capture(True, 3.5, LIST_DAY, 'top')
        machines = [{'name': name, 'count': 1, 'url': LIST['saiwaichou'].replace('rack_info_kt', 'standlist_slot')
                     + '&machine_name=' + quote(name)} for name in names]
        with mock.patch.object(capture_wait, 'note_complete') as note:
            answer = json.loads(bridge.next_unimported_machine(dict(store='saiwaichou', machines=machines, auto=True)))
        return answer, note

    def rows(self, *names, **more):
        now = datetime.now().astimezone().isoformat()
        return [row('saiwaichou', i, day=LIST_DAY, machine=name, captured=now, **more)
                for i, name in enumerate(names, 1)]

    def test_a_fully_checked_list_leaves_the_mark(self):
        answer, note = self.ask(['甲', '乙'], *self.rows('甲', '乙'))
        self.assertEqual(answer['reason'], 'all_done')
        note.assert_called_once_with(self.data, 'saiwaichou', LIST_DAY, answer['capture_floor'])

    def test_a_missing_machine_or_graph_leaves_no_mark(self):
        answer, note = self.ask(['甲', '乙'], *self.rows('甲'))
        self.assertNotEqual(answer['reason'], 'all_done')
        note.assert_not_called()
        answer, note = self.ask(['甲'], *self.rows('甲', graph=False))
        self.assertIsNone(answer.get('capture_floor'))
        note.assert_not_called()

    def test_tables_only_capture_leaves_no_mark(self):
        answer, note = self.ask(['甲'], *self.rows('甲'), tables_only=True)
        self.assertEqual(answer['reason'], 'all_done')
        note.assert_not_called()


class CheckPageMessageTests(Folder):
    """確認の画面ごとに、利用者にしてもらうことを出す（12/7〜24 に規約21回・Cookieの案内17回）。"""

    def step(self, url):
        starter = bi.BulkStart('nagamachiminami', LIST_DAY, 'top', self.data / 'w.json')
        window = FakeWindow(url)
        self.assertFalse(starter.step(FakeBridge(), window))
        self.assertEqual(window.loads, [], 'サイトのページを開かない')
        return json.loads((self.data / 'w.json').read_text(encoding='utf-8'))

    def test_terms_page_says_what_to_press(self):
        status = self.step('https://meruhenworld.pt.teramoba2.com/nagamachiminami/protection_redirect')
        self.assertEqual(status['state'], 'auth')
        self.assertIn('「同意する」を押し、右下に出る「私はロボットではありません」', status['message'])

    def test_cookie_page_says_to_open_the_window_again(self):
        status = self.step('https://meruhenworld.pt.teramoba2.com/cookies_permission?request_url=SECRET')
        self.assertEqual(status['state'], 'auth')
        self.assertIn('この窓を閉じて、もう一度開いてください', status['message'])
        self.assertNotIn('SECRET', status['message'])

    def test_other_pages_keep_their_messages(self):
        self.assertIsNone(bi.check_page_message(LIST['saiwaichou']))
        self.assertIsNone(bi.check_page_message(None))


if __name__ == '__main__':
    unittest.main()
