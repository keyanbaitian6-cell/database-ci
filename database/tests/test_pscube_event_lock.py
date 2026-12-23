"""2026-12-23（点検の指摘13）：P-STATIONのイベントを2つの接続が同時に保存しても、別の日の分が消えない。"""
import json
from contextlib import closing
from pathlib import Path
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pscube_import  # noqa: E402
from pscube_import import SHARED_EVENTS_NAME, PscubeStore  # noqa: E402

STORE, RATE = 'c740601', '20'


def event(day, name, at='2026-12-20T00:00:00.000Z'):
    return {'store': STORE, 'rate': RATE, 'day': day, 'name': name, 'updated_at': at}


class EventLockTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / 'pscube.sqlite3'
        with closing(PscubeStore(self.path)) as store, store.db:
            store.db.execute('INSERT INTO machines VALUES (?,?)',
                             ('m', json.dumps({'store': STORE, 'rate': RATE, 'machine': '試験'})))

    def racing(self, action):
        """action がイベントを読んだ直後に、別の接続が 12/25 を保存しようとする。終わったあとの日 → 名前。"""
        with closing(PscubeStore(self.path)) as store:
            real, started, others = store.date_events, [], []

            def other():
                with closing(PscubeStore(self.path)) as second:
                    second.set_date_event_days(['2026-12-25'], '別の画面の取材')

            def read():
                got = real()
                if not started:
                    started.append(True)
                    thread = threading.Thread(target=other)
                    thread.start()
                    thread.join(.5)   # 鍵を取っていれば待たされ、取っていなければここで書き終わる
                    others.append(thread)
                return got

            store.date_events = read
            action(store)
            others[0].join(20)
            self.assertFalse(others[0].is_alive())
        with closing(PscubeStore(self.path)) as store:
            return {e['day']: e['name'] for e in store.date_events()}

    def test_saving_keeps_a_day_saved_at_the_same_time(self):
        self.assertEqual(self.racing(lambda store: store.set_date_event_days(['2026-12-24'], '取材')),
                         {'2026-12-24': '取材', '2026-12-25': '別の画面の取材'})

    def test_shared_file_import_keeps_a_day_saved_at_the_same_time(self):
        (self.root / SHARED_EVENTS_NAME).write_text(json.dumps({'events': [event('2026-12-24', '共有の取材')]}), encoding='utf-8')
        self.assertEqual(self.racing(lambda store: store.pull_shared_events(self.root)),
                         {'2026-12-24': '共有の取材', '2026-12-25': '別の画面の取材'})

    def test_backup_import_keeps_a_day_saved_at_the_same_time(self):
        backup = {'format': pscube_import.FORMAT, 'version': 1, 'kind': 'backup', 'machines': [], 'records': [],
                  'rack_captures': [], 'date_events': [event('2026-12-24', '控えの取材')]}
        self.assertEqual(self.racing(lambda store: store.import_backup(backup)),
                         {'2026-12-24': '控えの取材', '2026-12-25': '別の画面の取材'})

    def test_an_unchanged_shared_file_does_not_take_the_write_lock(self):
        with closing(PscubeStore(self.path)) as store, closing(PscubeStore(self.path)) as busy:
            store.set_date_event_days(['2026-12-24'], '取材')
            (self.root / SHARED_EVENTS_NAME).write_text(json.dumps({'events': store.date_events()}), encoding='utf-8')
            busy.db.execute('BEGIN IMMEDIATE')
            self.assertEqual(store.pull_shared_events(self.root), 0)
            busy.db.rollback()


if __name__ == '__main__':
    unittest.main()
