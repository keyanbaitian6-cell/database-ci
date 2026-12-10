"""日次学習をいつ動かすか（daily_learning_runtime.run_due、2026-11-14）。

11/13夜、メルヘンの取り込み窓が朝まで開いたままで「最後の窓が閉じたら」「窓が開いていなければ7:30に」のどちらも
動かず、PC本体を閉じて11/14の予測が保存されなかった（利用者「取り込みが終了したら勝手にやってくれるはずなのに
なぜかうまくいってない」）。取り込みが終わったかを、窓ではなく原本DBの書き込みで判断する。
"""
from contextlib import closing
from datetime import datetime
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import daily_learning_runtime as runtime  # noqa: E402
from daily_learning import JST  # noqa: E402

NIGHT = datetime(2026, 11, 14, 0, 30, tzinfo=JST)     # 対象日は 11/14
TARGET = '2026-11-14'


class RunDueTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name in runtime.DB_FILES.values():
            (self.root / name).write_bytes(b'')
        self.touch('meruhen', minutes_ago=30)
        self.touch('pscube', minutes_ago=30)

    def touch(self, source, minutes_ago, now=NIGHT):
        stamp = now.timestamp() - minutes_ago * 60
        os.utime(self.root / runtime.DB_FILES[source], (stamp, stamp))

    def save(self, *stores):
        folder = self.root / 'daily-learning'
        folder.mkdir(exist_ok=True)
        with closing(sqlite3.connect(folder / 'journal.sqlite3')) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS predictions (key TEXT PRIMARY KEY, body BLOB)')
            for store in stores:
                db.execute('INSERT OR REPLACE INTO predictions VALUES (?, ?)', (f'{TARGET}|{store}', b'{}'))

    def due(self, now=NIGHT, last=None, **kwargs):
        return runtime.run_due(self.root, now, last, **kwargs)

    def test_runs_once_the_capture_has_been_quiet_for_two_minutes_even_with_windows_open(self):
        self.touch('meruhen', minutes_ago=1)                       # メルヘンを取り込み中
        self.touch('pscube', minutes_ago=1)
        self.assertFalse(self.due()[0], '書き込みから2分たつまで待つ')
        self.touch('meruhen', minutes_ago=3)
        self.touch('pscube', minutes_ago=3)
        due, mark = self.due()
        self.assertTrue(due)
        # 同じ原本でもう一度は動かさない（「取り込み待ち」の日に1分ごとに読み直さない）。
        self.assertEqual(self.due(last=mark), (False, mark))
        # 取り込みを足したら（原本が変わったら）、また2分待ってから動かす。
        self.touch('meruhen', minutes_ago=1)
        self.assertFalse(self.due(last=mark)[0])
        self.touch('meruhen', minutes_ago=2.5)
        self.assertTrue(self.due(last=mark)[0])

    def test_one_recently_written_database_does_not_make_the_other_database_wait(self):
        # 1つの原本DBが2分以内に書かれていても、2分以上静穏な別の原本の店は先に動かす。
        self.touch('meruhen', minutes_ago=5)
        self.touch('pscube', minutes_ago=1)
        due, mark = self.due()
        self.assertTrue(due, '静穏なメルヘンを先に動かす')
        self.assertEqual(set(mark[1]), {'meruhen'}, '書き込み中のpscubeはまだ印に入れない')
        self.save('nagamachiminami', 'saiwaichou')
        # pscube がまだ2分たっていない間は待つ。
        self.assertFalse(self.due(last=mark)[0])
        # pscube が最後の書き込みから2分たったら、追加の書き込みが無くても動く。
        self.touch('pscube', minutes_ago=3)
        due2, mark2 = self.due(last=mark)
        self.assertTrue(due2)
        self.assertEqual(set(mark2[1]), {'meruhen', 'pscube'})

    def test_adding_only_low_games_record_for_site777_triggers_rerun_after_quiet(self):
        # サイトセブンで500G未満の控え（site777-staging/日付-low.json）だけが追加・更新され、
        # pscube.sqlite3 の更新時刻が変わらないときも、2分静穏後に再実行する。
        due, mark = self.due()
        self.assertTrue(due)
        self.save('nagamachiminami', 'saiwaichou')                 # P-STATION だけ90%未満で取り込み待ちだったとする
        self.assertFalse(self.due(last=mark)[0])
        staging = self.root / 'site777-staging'
        staging.mkdir(exist_ok=True)
        low_file = staging / '2026-11-13-low.json'
        low_file.write_text('{"123": [101, 102]}', encoding='utf-8')
        recent = NIGHT.timestamp() - 1 * 60
        os.utime(low_file, (recent, recent))
        self.assertFalse(self.due(last=mark)[0], '控えの書き込みから2分たつまでは待つ')
        quiet_stamp = NIGHT.timestamp() - 3 * 60
        os.utime(low_file, (quiet_stamp, quiet_stamp))
        due2, mark2 = self.due(last=mark)
        self.assertTrue(due2, 'pscube.sqlite3 が変わらなくても low.json の追加で再実行する')
        self.assertFalse(self.due(last=mark2)[0], '同じ控えでは繰り返さない')

    def test_transient_failure_is_retried_before_cutoff_while_waiting_for_capture_is_not(self):
        # 一時的な失敗（DBの鍵など）は原本DBの更新時刻が変わらなくても再試行し、
        # データ不足の「取り込み待ち」は5分ごとに読み直さない。
        import json
        due, mark = self.due()
        self.assertTrue(due)
        # 1. 長町南・幸町が「取り込み待ち」、P-STATION が「処理失敗（原本DBを読めません…）」だったとき
        status = ('長町南：取り込み待ち：長町南の前日データが不足しています／'
                  '幸町：取り込み待ち：幸町の前日データが不足しています／'
                  'P-STATION：処理失敗（原本DBを読めません（database is locked）。取り込み中なら、終わったあとに読み直します）。従来方式を使用してください')
        (self.root / runtime.FILE_NAME).write_text(
            json.dumps({'updated_at': NIGHT.isoformat(), 'status': status}, ensure_ascii=False), encoding='utf-8')
        due2, mark2 = self.due(last=mark)
        self.assertTrue(due2, '処理失敗の P-STATION は同じ原本でも再試行する')
        # app.py の daily_tick が使う clear_failed_mark でも、処理失敗の pscube だけ印が消え、取り込み待ちの meruhen は残る。
        cleared = runtime.clear_failed_mark(mark, status)
        self.assertEqual(set(cleared[1]), {'meruhen'})
        # 2. 再試行の結果、P-STATION も「取り込み待ち」に変わったら、同じ原本ではもう読み直さない。
        waiting_only = ('長町南：取り込み待ち：長町南の前日データが不足しています／'
                        '幸町：取り込み待ち：幸町の前日データが不足しています／'
                        'P-STATION：取り込み待ち：P-STATIONの前日データが不足しています')
        (self.root / runtime.FILE_NAME).write_text(
            json.dumps({'updated_at': NIGHT.isoformat(), 'status': waiting_only}, ensure_ascii=False), encoding='utf-8')
        self.assertFalse(self.due(last=mark2)[0], '取り込み待ちでは5分ごとに読み直さない')
        self.assertEqual(runtime.clear_failed_mark(mark2, waiting_only), mark2)
        # 3. 記録DBの鍵などで export の前に「失敗で終了」したときも、8:00を過ぎた日中も含め当日23:30未満なら再試行する。
        runtime.trace(self.root, '失敗で終了：OperationalError: database is locked', now=NIGHT)
        self.assertTrue(self.due(last=mark2)[0])
        daytime = datetime(2026, 11, 14, 12, 0, tzinfo=JST)
        self.assertTrue(self.due(now=daytime, last=mark2)[0], '8時締切撤廃により日中も再試行する')

    def test_only_unsaved_stores_and_their_own_database_count(self):
        self.save('nagamachiminami', 'saiwaichou')
        self.touch('meruhen', minutes_ago=1)                       # メルヘンは保存済みなので、書かれていても関係ない
        due, mark = self.due()
        self.assertTrue(due)
        self.assertEqual(set(mark[1]), {'pscube'})
        self.save('pscube:c740601:20')
        self.assertFalse(self.due()[0], '全部保存したら動かさない')

    def test_a_partial_save_does_not_rerun_the_same_inputs(self):
        due, mark = self.due()
        self.assertTrue(due)
        self.save('nagamachiminami', 'saiwaichou')                 # P-STATION だけ取り込み待ちで残った
        self.assertFalse(self.due(last=mark)[0])

    def test_runs_throughout_the_day_for_unsaved_stores_and_switches_at_2330(self):
        # 2026-11-25に8時締切を完全撤廃。未保存の店があれば08:00〜23:29でも動かし、23:30で翌日に切り替わる。
        for now in (datetime(2026, 11, 14, 8, 0, tzinfo=JST), datetime(2026, 11, 14, 12, 0, tzinfo=JST),
                    datetime(2026, 11, 14, 23, 29, tzinfo=JST)):
            with self.subTest(now=now):
                due, mark = self.due(now=now)
                self.assertTrue(due)
                self.assertEqual(mark[0], '2026-11-14')
        start = datetime(2026, 11, 13, 23, 30, tzinfo=JST)
        self.touch('meruhen', minutes_ago=30, now=start)
        self.touch('pscube', minutes_ago=30, now=start)
        due, mark = self.due(now=start)
        self.assertTrue(due, '23:30から（対象日は翌日）')
        self.assertEqual(mark[0], '2026-11-14')

    def test_closing_the_app_does_not_wait_for_ten_minutes(self):
        self.touch('meruhen', minutes_ago=1)
        self.touch('pscube', minutes_ago=1)
        self.assertFalse(self.due()[0])
        due, mark = self.due(on_close=True)
        self.assertTrue(due, 'PC本体を閉じる＝取り込みは終わった、とみる')
        self.assertFalse(self.due(last=mark, on_close=True)[0], '同じ原本で試したばかりなら、閉じるときも動かさない')

    def test_a_missing_or_unreadable_journal_counts_every_store_as_unsaved(self):
        self.assertEqual(runtime.unsaved_stores(self.root, TARGET), list(runtime.STORES))
        (self.root / 'daily-learning').mkdir()
        (self.root / 'daily-learning' / 'journal.sqlite3').write_bytes(b'not a database')
        self.assertEqual(runtime.unsaved_stores(self.root, TARGET), list(runtime.STORES))

    def test_the_pc_app_wires_the_check_into_the_tick_startup_window_close_and_closing(self):
        source = (Path(runtime.__file__).parent / 'app.py').read_text(encoding='utf-8')
        tick = source[source.index('def daily_tick'):source.index('def daily_on_start')]
        self.assertIn('run_due(DATA_DIR', tick)
        self.assertIn('drain_daily_results()', tick)
        drain = source[source.index('def drain_daily_results'):source.index('def daily_results_poll')]
        self.assertIn('clear_failed_mark(daily_last[0]', drain)
        self.assertNotIn('capture_open', tick, '取り込み窓が開いていても、原本DBで判断する')
        self.assertNotIn('now.hour in (7, 23)', tick)
        close = source[source.index('def close_app'):source.index("root.protocol('WM_DELETE_WINDOW', close_app)")]
        self.assertIn('on_close=True', close)
        self.assertIn('daily_worker.start(skip_sources=skip)', close)

    def test_run_with_quiet_skips_stores_whose_source_db_is_still_being_written(self):
        # 1つの原本DB（meruhen）が静穏で、もう1つ（pscube）が書き込み中（2分未満）のとき、
        # quiet 指定の run は書き込み中の原本を開かず、その店の予測も判定・固定保存しない。
        from unittest.mock import patch
        self.touch('meruhen', minutes_ago=5)
        self.touch('pscube', minutes_ago=1)
        loaded_sources = []
        built_stores = []

        def fake_load(data_dir, target, sources=('meruhen', 'pscube')):
            loaded_sources.append(tuple(sources))
            rows = []
            if 'meruhen' in sources:
                rows += [{'store': 'nagamachiminami', 'day': '2026-11-13', 'rack': 1, 'machine': 'M', 'games': 3000},
                         {'store': 'saiwaichou', 'day': '2026-11-13', 'rack': 1, 'machine': 'M', 'games': 3000},
                         {'store': 'vegasnakakecho', 'day': '2026-11-13', 'rack': 1, 'machine': 'M', 'games': 3000}]
            if 'pscube' in sources:
                rows += [{'store': 'pscube:c740601:20', 'day': '2026-11-13', 'rack': 1, 'machine': 'M', 'games': 3000}]
            return rows, {'records': [], 'machines': []}

        def fake_build(store_rows, ps, target, journal, node, history_rows=None, **_):
            store = store_rows[0]['store']
            built_stores.append(store)
            return {'target': target, 'input_day': '2026-11-13', 'version': 'test',
                    'groups': [{'store': store, 'name': 'M', 'active': 'current', 'status': 'current',
                                'selected': [1], 'current': [1], 'learned': [1]}]}

        with patch.object(runtime, 'load_inputs', side_effect=fake_load), \
                patch.object(runtime, 'ready', return_value=[]), \
                patch.object(runtime, 'build_prediction', side_effect=fake_build):
            doc = runtime.run(self.root, clock=lambda: NIGHT, sync=False, quiet=runtime.QUIET_SECONDS)
        self.assertEqual(loaded_sources, [('meruhen',)], '書き込み中のpscube原本は開かない')
        self.assertEqual(built_stores, ['nagamachiminami', 'saiwaichou', 'vegasnakakecho'], '静穏なメルヘン系の店だけを保存する')
        self.assertEqual(runtime.unsaved_stores(self.root, TARGET), ['pscube:c740601:20'])
        self.assertIn('P-STATION：取り込み中のため待機', doc['status'])

    def test_sync_export_failure_retries_export_only_without_recomputing(self):
        # 同期先（Googleドライブ）への書き出しに失敗したとき、全店舗が保存済みであっても
        # 次の確認で予測を再計算せず（原本DBも開かず）書き出しだけを再試行する。
        import json
        from unittest.mock import patch
        from daily_learning import Journal
        j = Journal(self.root / 'daily-learning' / 'journal.sqlite3')
        try:
            for store in runtime.STORES:
                j.freeze(TARGET, {'target': TARGET, 'input_day': '2026-11-13', 'version': 'test',
                                  'groups': [{'store': store, 'name': 'M', 'active': 'current', 'status': 'current',
                                              'selected': [1], 'current': [1], 'learned': [1]}]},
                         {'rows': []}, NIGHT, store=store)
        finally:
            j.close()
        missing_sync = self.root / 'drive-sync'
        with patch('core.resolve_sync_dir', return_value=missing_sync):
            doc = runtime.run(self.root, clock=lambda: NIGHT, sync=True)
        self.assertIn('同期先へ書けません', doc['status'])
        self.assertFalse((missing_sync / runtime.FILE_NAME).exists())
        self.assertTrue(runtime.needs_sync_retry(self.root))
        # 同期先フォルダーが復活したら、原本DBを開かずに書き出しだけ再試行して成功する
        missing_sync.mkdir()
        with patch('core.resolve_sync_dir', return_value=missing_sync), \
                patch.object(runtime, 'load_inputs', side_effect=AssertionError('原本を開いてはいけない')), \
                patch.object(runtime, 'build_prediction', side_effect=AssertionError('再計算してはいけない')):
            msg = runtime.retry_sync_export(self.root, clock=lambda: NIGHT)
        self.assertIsNotNone(msg)
        self.assertTrue((missing_sync / runtime.FILE_NAME).is_file())
        synced = json.loads((missing_sync / runtime.FILE_NAME).read_text(encoding='utf-8'))
        local = json.loads((self.root / runtime.FILE_NAME).read_text(encoding='utf-8'))
        self.assertNotIn('同期先へ書けません', synced['status'])
        self.assertNotIn('同期先へ書けません', local['status'])
        self.assertFalse(runtime.needs_sync_retry(self.root))

    def test_run_with_skip_sources_saves_finished_store_immediately_without_opening_open_window_db(self):
        # サイトセブン2窓が閉じた直後（メルヘン窓はまだ開いている＝skip_sources=('meruhen',)）に動かしたとき、
        # メルヘン原本を開かず待機にしつつ、P-STATION（pscube）だけを即座に固定保存する。
        from unittest.mock import patch
        self.touch('meruhen', minutes_ago=0)
        self.touch('pscube', minutes_ago=0)
        loaded_sources = []
        built_stores = []

        def fake_load(data_dir, target, sources=('meruhen', 'pscube')):
            loaded_sources.append(tuple(sources))
            rows = []
            if 'meruhen' in sources:
                rows += [{'store': 'nagamachiminami', 'day': '2026-11-13', 'rack': 1, 'machine': 'M', 'games': 3000},
                         {'store': 'saiwaichou', 'day': '2026-11-13', 'rack': 1, 'machine': 'M', 'games': 3000},
                         {'store': 'vegasnakakecho', 'day': '2026-11-13', 'rack': 1, 'machine': 'M', 'games': 3000}]
            if 'pscube' in sources:
                rows += [{'store': 'pscube:c740601:20', 'day': '2026-11-13', 'rack': 1, 'machine': 'M', 'games': 3000}]
            return rows, {'records': [], 'machines': []}

        def fake_build(store_rows, ps, target, journal, node, history_rows=None, **_):
            store = store_rows[0]['store']
            built_stores.append(store)
            return {'target': target, 'input_day': '2026-11-13', 'version': 'test',
                    'groups': [{'store': store, 'name': 'M', 'active': 'current', 'status': 'current',
                                'selected': [1], 'current': [1], 'learned': [1]}]}

        with patch.object(runtime, 'load_inputs', side_effect=fake_load), \
                patch.object(runtime, 'ready', return_value=[]), \
                patch.object(runtime, 'build_prediction', side_effect=fake_build):
            doc = runtime.run(self.root, clock=lambda: NIGHT, sync=False, skip_sources=('meruhen',))
        self.assertEqual(loaded_sources, [('pscube',)], '開いているメルヘン原本は開かない')
        self.assertEqual(built_stores, ['pscube:c740601:20'], '終わったP-STATIONだけ即座に保存する')
        self.assertEqual(runtime.unsaved_stores(self.root, TARGET), ['nagamachiminami', 'saiwaichou', 'vegasnakakecho'])
        self.assertIn('長町南：取り込み中のため待機（取り込み画面が閉じたあとに保存します）', doc['status'])

    def test_run_due_with_skip_sources_does_not_mark_skipped_source_as_checked(self):
        self.touch('meruhen', minutes_ago=1)
        self.touch('pscube', minutes_ago=0)
        due, mark = runtime.run_due(self.root, NIGHT, None, on_close=True, skip_sources=('meruhen',))
        self.assertTrue(due)
        self.assertIn('pscube', mark[1])
        self.assertNotIn('meruhen', mark[1], '除外したメルヘンは確認済みにしない')
        # 後でメルヘン窓が閉じたとき（on_close=True, skip_sources=()）、メルヘンが確実に実行対象になる
        due2, mark2 = runtime.run_due(self.root, NIGHT, mark, on_close=True)
        self.assertTrue(due2)
        self.assertIn('meruhen', mark2[1])


class StoreHoldTest(RunDueTest):
    """2026-12-11 利用者の決定（レビュー#3 案A）：書き込み先の店が分かる窓（名掛丁の一括の窓）だけが開いているときは、
    その店だけを待つ。名掛丁の窓が23:30を過ぎて開いていても、長町南・幸町の予測を先に保存する。"""

    def test_names_of_sources_and_stores(self):
        self.assertEqual(runtime.skip_as_sources(('vegasnakakecho', 'pscube')), ('meruhen', 'pscube'))
        self.assertTrue(runtime.held_store('vegasnakakecho', ('vegasnakakecho',)))
        self.assertFalse(runtime.held_store('nagamachiminami', ('vegasnakakecho',)))
        self.assertTrue(runtime.held_store('nagamachiminami', ('meruhen',)), '原本の名前なら今までどおり全部待つ')
        self.assertEqual(runtime.partly_held(('vegasnakakecho',)), {'meruhen'})
        self.assertEqual(runtime.partly_held(('vegasnakakecho', 'meruhen')), set())

    def test_wait_message_names_vegas(self):
        # 2026-12-11 レビュー#15：名掛丁だけが残っても「メルヘン（長町南・幸町）」と出ていた
        self.save('nagamachiminami', 'saiwaichou', 'pscube:c740601:20')
        self.touch('meruhen', minutes_ago=1)
        reasons = []
        self.assertFalse(self.due(reasons=reasons)[0])
        self.assertIn('メルヘン（長町南・幸町・ベガス名掛丁）は書き込みから2分待ち', reasons[0])
        ui = (Path(runtime.__file__).parent / 'daily_learning_ui.py').read_text(encoding='utf-8')
        self.assertIn('ベガス名掛丁は2026-12-11から学習を始めました', ui)

    def test_run_due_does_not_wait_for_the_held_store_windows_writes(self):
        self.touch('meruhen', minutes_ago=0)       # 名掛丁の窓が書いている
        due, mark = self.due(skip_sources=('vegasnakakecho',))
        self.assertTrue(due, '長町南・幸町は名掛丁の書き込みの2分を待たない')
        self.touch('meruhen', minutes_ago=0)
        self.assertEqual(self.due(last=mark, skip_sources=('vegasnakakecho',)), (False, mark),
                         '名掛丁の窓が書き続けても、毎分は読み直さない')
        # 名掛丁の窓が閉じたら、原本の更新時刻が同じでも判定し直す
        due, mark2 = self.due(last=mark, on_close=True)
        self.assertTrue(due)
        self.assertNotEqual(mark2[1]['meruhen'], mark[1]['meruhen'])
        # 原本の名前で待つ（店の分からない窓）ときは、今までどおりメルヘンの店を全部待つ
        self.save('pscube:c740601:20')
        self.assertFalse(self.due(skip_sources=('meruhen',))[0])

    def test_run_saves_other_meruhen_stores_and_holds_only_the_open_store(self):
        from unittest.mock import patch
        self.touch('meruhen', minutes_ago=0)
        built = []

        def fake_load(data_dir, target, sources=('meruhen', 'pscube')):
            rows = []
            if 'meruhen' in sources:
                rows += [{'store': s, 'day': '2026-11-13', 'rack': 1, 'machine': 'M', 'games': 3000}
                         for s in ('nagamachiminami', 'saiwaichou', 'vegasnakakecho')]
            if 'pscube' in sources:
                rows += [{'store': 'pscube:c740601:20', 'day': '2026-11-13', 'rack': 1, 'machine': 'M', 'games': 3000}]
            return rows, {'records': [], 'machines': []}

        def fake_build(store_rows, ps, target, journal, node, history_rows=None, **_):
            store = store_rows[0]['store']
            built.append(store)
            return {'target': target, 'input_day': '2026-11-13', 'version': 'test',
                    'groups': [{'store': store, 'name': 'M', 'active': 'current', 'status': 'current',
                                'selected': [1], 'current': [1], 'learned': [1]}]}

        with patch.object(runtime, 'load_inputs', side_effect=fake_load), \
                patch.object(runtime, 'ready', return_value=[]), \
                patch.object(runtime, 'build_prediction', side_effect=fake_build):
            doc = runtime.run(self.root, clock=lambda: NIGHT, sync=False, quiet=runtime.QUIET_SECONDS,
                              skip_sources=('vegasnakakecho',))
        self.assertEqual(sorted(built), ['nagamachiminami', 'pscube:c740601:20', 'saiwaichou'])
        self.assertEqual(runtime.unsaved_stores(self.root, TARGET), ['vegasnakakecho'])
        self.assertIn('ベガス名掛丁：取り込み中のため待機（取り込み画面が閉じたあとに保存します）', doc['status'])
        self.assertNotIn('長町南：取り込み中', doc['status'])


if __name__ == '__main__':
    unittest.main()
