"""2026-12-23：長町南・幸町のイベントを2つの接続が同時に保存しても、別の日の分が消えない（P-STATION は test_pscube_event_lock）。"""
import json
from contextlib import closing
from pathlib import Path
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import SHARED_EVENTS_NAME, Store, pull_shared_events  # noqa: E402

STORE = 'saiwaichou'


class EventLockTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / 'database.sqlite3'
        with closing(Store(self.path)):
            pass

    def share(self, events):
        (self.root / SHARED_EVENTS_NAME).write_text(json.dumps({'events': events}, ensure_ascii=False), encoding='utf-8')

    def racing(self, action):
        """action がイベントを読んだ直後に、別の接続が 12/25 を保存しようとする。終わったあとの、試した日 → 名前。"""
        with closing(Store(self.path)) as store:
            real, started, others = store.date_events, [], []

            def other():
                with closing(Store(self.path)) as second:
                    second.set_date_event_days(STORE, ['2026-12-25'], '別の画面の取材')

            def read(*args, **options):
                got = real(*args, **options)
                if not started:
                    started.append(True)
                    thread = threading.Thread(target=other)
                    thread.start()
                    thread.join(.5)   # 鍵を取っていれば待たされ、取っていなければここで書き終わる
                    others.append(thread)
                return got

            store.date_events = read
            action(store)
            self.assertTrue(others, '別の画面の保存を割り込ませられなかった')
            others[0].join(20)
            self.assertFalse(others[0].is_alive())
        with closing(Store(self.path)) as store:
            return {e['day']: e['name'] for e in store.date_events() if e['store'] == STORE and e['day'] >= '2026-12-24'}

    def test_saving_keeps_a_day_saved_at_the_same_time(self):
        self.assertEqual(self.racing(lambda store: store.set_date_event_days(STORE, ['2026-12-24'], '取材')),
                         {'2026-12-24': '取材', '2026-12-25': '別の画面の取材'})

    def test_shared_file_import_keeps_a_day_saved_after_the_first_look(self):
        self.share([{'store': STORE, 'day': '2026-12-24', 'name': '共有の取材', 'updated_at': '2026-12-20T00:00:00.000Z'}])
        self.assertEqual(self.racing(lambda store: pull_shared_events(store, self.root)),
                         {'2026-12-24': '共有の取材', '2026-12-25': '別の画面の取材'})

    def test_an_unchanged_shared_file_does_not_take_the_write_lock(self):
        with closing(Store(self.path)) as store, closing(Store(self.path)) as busy:
            store.set_date_event_days(STORE, ['2026-12-24'], '取材')
            self.share(store.date_events(include_removed=True))
            busy.db.execute('BEGIN IMMEDIATE')
            self.assertEqual(pull_shared_events(store, self.root), 0)
            busy.db.rollback()


if __name__ == '__main__':
    unittest.main()
