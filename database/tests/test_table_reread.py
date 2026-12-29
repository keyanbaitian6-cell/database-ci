"""グラフの無い店の表を、3時を過ぎてから1回だけ読み直す（2026-12-30、名掛丁の表が23時半ごろの途中の値のまま残っていた）。

実際の窓で最後まで動かす試験は、手で流す `smoke_meruhen_table_reread.py`。"""
import gc
import json
import subprocess
import tempfile
import tkinter as tk
import types
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

import app
import browser_import
import table_reread
from browser_import import _Bridge, recent_days
from core import Store, save_settings

SHOP = 'vegasnakakecho'
DAY = '2026-12-29'
NIGHT, LATE = '2026-12-30T00:45:00+09:00', '2026-12-30T03:05:00+09:00'


def at(day, hour, minute=0):
    return datetime.fromisoformat(f'{day}T{hour:02d}:{minute:02d}:00+09:00')


def save(folder, machine, racks, captured_at, day=DAY, games=3000, store=SHOP, **extra):
    db = Store(Path(folder) / 'database.sqlite3')
    try:
        db.save([dict(store=store, kind_code=21, day=day, machine=machine, rack=rack, games=games, bb=9, rb=2,
                      captured_at=captured_at, **extra) for rack in racks])
    finally:
        db.close()


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parents[1])
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)


class WatchTests(Folder):
    def setUp(self):
        super().setUp()
        self.now, self.opened = at('2026-12-30', 3), []

    def tick(self, windows_open=False):
        return table_reread.Watch(self.data, lambda *args: self.opened.append(args), now=lambda: self.now).tick(windows_open)

    def test_one_window_a_day_after_three(self):
        save(self.data, '甲機', (1, 2), NIGHT)
        self.now = at('2026-12-30', 2, 59)
        self.assertEqual((self.tick(), self.opened), ([], []), '3時より前は待つ')
        self.now = at('2026-12-30', 3)
        self.assertEqual((self.tick(True), self.opened), ([], []), '取り込み窓が開いている間は待つ')
        self.assertIn('名掛丁の12/29の表を読み直す', self.tick()[0])
        self.assertEqual(self.opened, [(SHOP, DAY)])
        for _ in range(3):   # アプリを開き直しても、その日はもう開かない（失敗した晩も同じ）
            self.now += timedelta(hours=2)
            self.assertEqual(self.tick(), [])
        self.assertEqual(len(self.opened), 1)
        save(self.data, '甲機', (1, 2), '2026-12-31T00:45:00+09:00', day='2026-12-30')
        self.now = at('2026-12-31', 3)
        self.tick()
        self.assertEqual(self.opened[1:], [(SHOP, '2026-12-30')], '次の日はまた1回')

    def test_nothing_to_reread(self):
        self.assertEqual(self.tick(), [], 'まだ取っていない日')
        save(self.data, '甲機', (1, 2), LATE)
        self.assertEqual(self.tick(), [], '3時を過ぎて取った日')
        save(self.data, '甲機', (1,), NIGHT, store='nagamachiminami')
        self.assertEqual(self.tick(), [], 'グラフのある店')
        save(self.data, '乙機', (5,), NIGHT)
        with mock.patch('table_reread.core.has_graph', return_value=True):
            self.assertEqual(self.tick(), [], 'グラフを取れた日')
        self.now = at('2026-12-30', 23)
        self.assertEqual(self.tick(), [], '夜の取り込みと重ねない')
        self.assertEqual(self.opened, [])
        self.now = at('2026-12-30', 9)
        self.tick()
        self.assertEqual(self.opened, [(SHOP, DAY)], '朝にアプリを開いたときも読み直す')

    def test_a_note_that_cannot_be_written_opens_nothing(self):
        save(self.data, '甲機', (1,), NIGHT)
        with mock.patch('table_reread.atomic_writer', side_effect=OSError('書けない')), self.assertRaises(OSError):
            self.tick()
        self.assertEqual(self.opened, [])

    def test_a_window_that_cannot_start_is_told(self):
        save(self.data, '甲機', (1,), NIGHT)
        watch = table_reread.Watch(self.data, mock.Mock(side_effect=OSError('起動できない')), now=lambda: self.now)
        self.assertIn('始められませんでした', watch.tick(False)[0])
        self.assertIn('table_reread.open', (self.data / 'errors.log').read_text(encoding='utf-8'))

    def test_the_difference_counts_only_racks_with_new_numbers(self):
        before = {('甲', 1): (100, 1, 0), ('甲', 2): (50, 0, 0), ('乙', 3): (7, 0, 0)}
        after = {('甲', 1): (160, 2, 0), ('甲', 2): (50, 0, 0), ('丙', 4): (9, 0, 0)}
        self.assertIn('1台（G数の差の合計 +60G）', table_reread.difference(before, after))
        self.assertIn('ありません', table_reread.difference(after, after))


class NextMachineTests(Folder):
    """読み直しの窓が次に開く機種。"""
    def setUp(self):
        super().setUp()
        self.day = recent_days()[1]
        self.next_day = (datetime.fromisoformat(self.day) + timedelta(days=1)).date().isoformat()
        self.bridge = _Bridge(self.data / 'database.sqlite3', self.data, 'x')
        self.bridge._window = mock.Mock()
        self.bridge._loaded()
        self.bridge._tables_only = self.bridge._tables_only_auto = True

    def ask(self, *machines):
        host = 'https://meruhenworld.pt.teramoba2.com/nagamachiminami'
        found = [dict(name=name, count=count, url=f'{host}/standlist_slot?kind_code=21&machine_name={name}') for name, count in machines]
        self.bridge._target_day = self.day
        answer = json.loads(self.bridge._next_unimported_machine(json.dumps(dict(store='nagamachiminami', day=self.day, machines=found))))
        return answer['reason'], answer.get('machine')

    def save(self, machine, racks, hour):
        save(self.data, machine, racks, at(self.next_day, hour).isoformat(), day=self.day, store='nagamachiminami')

    def test_only_tables_taken_before_three_are_opened(self):
        self.save('甲機', (1, 2), 0)
        self.save('乙機', (5,), 4)
        listed = (('乙機', 1), ('甲機', 2))
        self.assertEqual(self.ask(*listed), ('all_done', None), 'ふつうの窓は、夜中に取った表を取り直さない')
        self.bridge._reread = (self.day, table_reread.floor(self.day))
        self.bridge._fresh_since = at(self.next_day, 3, 30)
        self.assertEqual(self.ask(*listed), ('table', '甲機'))
        self.save('甲機', (1, 2), 4)
        self.assertEqual(self.ask(*listed), ('all_done', None), '読み直した表は、もう開かない')

    def test_the_next_table_opens_without_going_back_to_the_list(self):
        for machine in ('甲機', '乙機'):
            self.save(machine, (1,), 0)
        self.bridge._reread = (self.day, table_reread.floor(self.day))
        self.bridge._fresh_since = at(self.next_day, 3, 30)
        self.ask(('甲機', 1), ('乙機', 1))

        def saved(machine):
            save(self.data, machine, (1,), at(self.next_day, 4).isoformat(), day=self.day, store='nagamachiminami')
            self.bridge._signal_path.write_text(json.dumps(dict(message='保存', next_url='機種一覧')), encoding='utf-8')
            self.bridge._advance_generation, self.bridge._advance_session = 1, self.bridge._auto_session
            self.assertTrue(self.bridge._take_signal())
            return self.bridge._pending_advance[0]['next_url']
        self.assertIn('machine_name=乙機&target_date=' + self.day, unquote(saved('甲機')))
        self.assertEqual(saved('乙機'), '機種一覧', '残りが無ければ一覧へ戻り、残り0を確かめて終わる')

    def test_a_machine_that_grew_the_next_day_is_not_opened_again_and_again(self):
        self.save('甲機', (1, 2), 4)
        self.bridge._reread = (self.day, table_reread.floor(self.day))
        self.bridge._fresh_since = at(self.next_day, 3, 30)
        self.assertEqual(self.ask(('甲機', 5)), ('all_done', None))
        self.bridge._reread = None
        self.assertEqual(self.ask(('甲機', 5)), ('table', '甲機'), 'ふつうの窓は今までどおり取り直す')

    def test_a_clock_before_three_does_not_repeat_a_table(self):
        self.bridge._reread = (self.day, table_reread.floor(self.day))
        self.bridge._fresh_since = at(self.next_day, 1)
        self.save('甲機', (1, 2), 2)
        self.assertEqual(self.ask(('甲機', 2)), ('all_done', None))


class SessionTests(Folder):
    def run_window(self, during, **options):
        events = mock.MagicMock()
        window = mock.Mock(events=events)
        titles, made, original = [], [], browser_import._Bridge

        def create(title, *args, **kwargs):
            titles.append(title)
            return window

        def bridge(*args, **kwargs):
            made.append(original(*args, **kwargs))
            return made[-1]
        webview = types.SimpleNamespace(create_window=create, start=lambda func, **kw: during(made[0], window))
        with mock.patch.dict('sys.modules', webview=webview), mock.patch.object(browser_import, '_Bridge', side_effect=bridge), \
             mock.patch.object(browser_import, 'backup_after_session') as backup, mock.patch('pscube_import.use_system_dns'):
            browser_import.run_session(self.data / 'database.sqlite3', self.data, 'w1', store=SHOP,
                                       bulk={'day': DAY, 'direction': 'top'}, **options)
        return titles, backup

    def test_the_window_is_not_one_of_the_bulk_windows(self):
        save(self.data, '甲機', (1, 2), NIGHT)
        seen = []

        def during(bridge, window):
            seen.append((bridge._tables_only, bridge._tables_only_auto, bridge._reread))
            save(self.data, '甲機', (1,), LATE, games=3200)
            bridge._completed = '未取り込みの表はありません。'
            self.assertTrue(browser_import.close_when_finished(bridge, window, self.data, 'w1'))
        titles, backup = self.run_window(during, reread=True)
        self.assertEqual(seen, [(True, True, (DAY, at('2026-12-30', 3).timestamp()))])
        self.assertIn('ベガス名掛丁の表の読み直し', titles[0])
        self.assertIsNone(backup.call_args.kwargs['bulk_window_id'], '一括取り込みの最後の窓の数え方に入れない')
        self.assertFalse((self.data / browser_import.BULK_FOLDER / 'w1.json').exists())
        self.assertEqual(json.loads(table_reread.status_path(self.data).read_text(encoding='utf-8'))['day'], DAY)
        self.assertIn('変わった台：1台（G数の差の合計 +200G）', browser_import.take_finished_message(self.data, 'w1'))

    def test_a_bulk_window_still_needs_its_registration(self):
        titles, _ = self.run_window(lambda *args: self.fail('台帳に無い窓は開かない'))
        self.assertEqual(titles, [])

    def test_the_window_needs_a_day(self):
        with self.assertRaises(ValueError):
            browser_import.run_session(self.data / 'x.sqlite3', self.data, 'w1', store=SHOP, reread=True)


class AppTests(Folder):
    def tearDown(self):
        gc.collect()  # 破棄した Tk を別スレッドの GC へ持ち越さない（test_app_startup と同じ）

    def test_the_app_opens_the_window_once_and_says_so(self):
        data = self.data / 'data'
        save(data, '甲機', (1, 2), NIGHT)
        save_settings(data, auto_sync_on_start=False, sync_dir='')
        original_tk, original_popen, original_watch = tk.Tk, subprocess.Popen, table_reread.Watch
        roots, commands, process = [], [], mock.Mock(pid=1)
        process.poll.return_value = None

        def popen(command, *args, **kwargs):
            if '--reread' not in command:
                return original_popen(command, *args, **kwargs)
            commands.append(command)
            return process

        def make_root():
            root = original_tk()
            roots.append(root)
            root.withdraw()
            ticks, after = [], root.after

            def later(ms, func=None, *args):
                if getattr(func, '__name__', '') == 'sao_tick':
                    ticks.append(func)
                    return ''
                return after(ms, func, *args)
            root.after = later

            def mainloop():
                for _ in range(3):   # 1分ごとの見張りを3回分
                    ticks.pop()()
                    root.update()
                shown = []

                def look(widget):
                    for child in widget.winfo_children():
                        if isinstance(child, tk.Text):
                            shown.append(child.get('1.0', 'end'))
                        look(child)
                look(root)
                self.assertEqual(len(ticks), 1, '見張りは続く')
                self.assertIn('名掛丁の12/29の表を読み直す窓を開きました', ''.join(shown))
            root.mainloop = mainloop
            return root
        try:
            with mock.patch.object(app, 'ROOT', self.data), mock.patch.object(app, 'DATA_DIR', data), \
                 mock.patch('daily_learning_runtime.run_due', return_value=(False, None)), mock.patch.object(app.tk, 'Tk', make_root), \
                 mock.patch.object(subprocess, 'Popen', side_effect=popen), \
                 mock.patch('sao_watch.Watch.tick', return_value=([], '')), \
                 mock.patch('table_reread.Watch', lambda folder, launch: original_watch(folder, launch, now=lambda: at('2026-12-30', 3, 1))):
                app.main()
        finally:
            for root in roots:
                root.destroy()
        self.assertEqual(len(commands), 1)
        self.assertEqual(commands[0][-7:], ['--store', SHOP, '--day', DAY, '--direction', 'top', '--reread'])
        parsed = browser_import.parse_session_args(commands[0][2:-1])
        self.assertEqual((parsed[1], parsed[2]), (SHOP, {'day': DAY, 'direction': 'top'}))


if __name__ == '__main__':
    unittest.main()
