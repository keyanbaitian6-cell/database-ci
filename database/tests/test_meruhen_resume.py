"""メルヘンの取り込み窓（長町南・幸町・ベガス名掛丁）が止まったら、1分後に自動で再開する。3回まで（2026-12-27 利用者の決定）。

時計を差し替えて、止まる理由ごとに確かめる。サイトには接続しない。実際の窓での確かめは smoke_meruhen_resume.py。"""
import functools
import json
import tempfile
import threading
import types
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock
from urllib.parse import urlparse

import browser_import as bi
import collector
import meruhen_bulk
import meruhen_resume
import meruhen_sao
from auto_capture import AutoCapture
from core import Store

DAY = bi.recent_days()[1]
STORES = tuple(bi.BROWSER_URLS)
CHALLENGE = {'error': 'ON・確認画面で待機中。手動で確認してください。'}


def slot(store, rack=None, machine='甲'):
    """スロットの機種の表（rack なし）か、台のページのURL。"""
    base = bi.machine_list_page(store)
    if rack is None:
        return base.replace('rack_info_kt', 'standlist_slot') + f'&machine_name={machine}&target_date={DAY}'
    return base.replace('rack_info_kt', 'standgraph') + f'&rack_no={rack}&target_date={DAY}'


def each_store(test):
    """3店とも同じように確かめる。"""
    @functools.wraps(test)
    def run(self):
        for store in STORES:
            with self.subTest(store=store):
                test(self, store)
    return run


def each_window(test):
    """一括取り込みの窓（3店×向き）を全部確かめる。"""
    @functools.wraps(test)
    def run(self):
        for store, direction in bi.ALL_BULK_ORDER:
            with self.subTest(store=store, direction=direction):
                test(self, store, direction)
    return run


class Child:
    """保存の別プロセス。"""
    code = None

    def poll(self):
        return self.code

    def wait(self):
        return self.code


class Window:
    """サイトの代わり。url が表示中のページ、loads は窓が自分で開いたページ（＝増えるアクセス）、moves は次のページへの移動。"""
    native = None

    def __init__(self, url):
        self.url, self.wait, self.probe = url, None, None
        self.loads, self.moves, self.scripts, self.destroyed = [], [], [], False
        self.can_move = True

    def get_current_url(self):
        return self.url

    def load_url(self, url):
        self.loads.append(url)
        self.url = url

    def destroy(self):
        self.destroyed = True

    def evaluate_js(self, script):
        self.scripts.append(script)
        if '__databaseAutoAdvance(' in script:
            if self.can_move:
                self.moves.append(json.loads(script.partition('__databaseAutoAdvance(')[2][:-1]))
            return self.can_move
        if '__databaseAutoWaitReason' in script:
            return self.wait or ({'ok': True} if '{ok: true}' in script else None)
        if '__databaseAutoProbe' in script:
            return self.wait or self.probe
        return '公開中の台データ情報はありません' not in script


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parents[1], ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.db = self.data / 'database.sqlite3'
        Store(self.db).close()
        self.now, self.notes = 1000.0, []
        patch = mock.patch('subprocess.Popen', side_effect=self.popen)
        patch.start()
        self.addCleanup(patch.stop)
        patch = mock.patch.object(bi, 'monotonic', side_effect=lambda: self.now)
        patch.start()
        self.addCleanup(patch.stop)
        # 名掛丁の区分の値は、窓が店の入口で覚える。実サイトで見た 'U' を覚えた状態にする。
        collector.LEARNED_KIND_CODES.clear()
        self.assertTrue(collector.learn_kind_code('vegasnakakecho', 'U'))
        self.addCleanup(collector.LEARNED_KIND_CODES.clear)
        self.addCleanup(collector.os.environ.pop, collector.LEARNED_KIND_ENV, None)

    def popen(self, command, env=None):
        self.child, self.env = Child(), env
        self.started.append(command)
        return self.child

    def open(self, store='saiwaichou', url=None, *, on=True, day=DAY, direction='bottom', **values):
        """窓を1つ用意する。on なら自動取り込みを始めておく。"""
        self.started = []
        self.bridge = bi._Bridge(self.db, self.data, 'x.py', start_url=bi.BROWSER_URLS[store])
        self.addCleanup(lambda bridge=self.bridge: bridge._signal_path.unlink(missing_ok=True))
        self.bridge._auto = AutoCapture(lambda: self.now)
        self.bridge._resume = meruhen_resume.Resume(lambda: self.now, lambda: datetime(2026, 12, 27, 7, 0, 0))
        self.bridge._note = lambda kind, **data: self.notes.append((kind, data))
        self.flashes = []
        self.bridge._flash = self.flashes.append
        self.window = self.bridge._window = Window(url or slot(store, 51))
        for name, value in values.items():
            setattr(self.bridge, name, value)
        if on:
            self.arrive(self.window.url)
            self.bridge.set_auto_capture(True, 3.5, day, direction)
        return self.bridge

    def arrive(self, url, probe=None, wait=None):
        """ページの読み込みが終わり、取り込みカードも入った。"""
        self.window.url, self.window.probe, self.window.wait = url, probe, wait
        self.bridge._loaded(url)

    def page(self, url=None, kind='graph', **extra):
        """取り込めるページの、カードの答え。"""
        url = url or self.window.url
        return dict(kind=kind, url=url, raw=json.dumps(dict(source_url=url, target_date=DAY, **extra)))

    def turn(self):
        """見張りの1周（run_session と同じ順）。"""
        self.bridge._check_resume()
        self.bridge.check_person()
        self.bridge.check_follow()
        if not self.bridge._poll_advance():
            self.bridge._auto_tick()

    def pass_time(self, seconds, step=1.0):
        end = self.now + seconds
        while self.now < end - 1e-6:
            self.now = min(end, self.now + step)
            self.turn()

    def reply(self, message='保存しました。', **values):
        """保存の別プロセスが終わり、結果を知らせた。"""
        with mock.patch('browser_import._advance_signal_path', return_value=self.bridge._signal_path):
            bi._write_advance_signal(message, **values)
        self.child.code = 0

    def capture(self):
        """表示中のページを保存に出す。"""
        before = len(self.started)
        self.pass_time(5)
        self.assertEqual(len(self.started), before + 1, self.message())

    def message(self):
        return self.bridge.get_auto_capture()['message']

    def enabled(self):
        return self.bridge.get_auto_capture()['enabled']

    def kinds(self):
        return [kind for kind, _ in self.notes]


class ResumeTests(unittest.TestCase):
    """時刻と回数だけの部品。"""

    def setUp(self):
        self.now = 0.0
        self.resume = meruhen_resume.Resume(lambda: self.now, lambda: datetime(2026, 12, 27, 7, 0, 30))

    def test_the_users_numbers(self):
        self.assertEqual((meruhen_resume.RESUME_DELAY, meruhen_resume.RESUME_LIMIT), (60, 3), '1分後・3回まで（利用者の決定）')

    def test_time_starts_at_the_first_failure(self):
        self.now = 50
        self.assertTrue(self.resume.failed('保存できない'))
        self.now = 109
        self.assertFalse(self.resume.failed('保存できない'), '同じ理由が続いても、初めの時刻から数える')
        self.assertFalse(self.resume.due())
        self.now = 110
        self.assertTrue(self.resume.due())

    def test_the_plan_keeps_its_time(self):
        self.assertEqual(self.resume.plan(), '')
        self.resume.failed('保存できない')
        self.assertEqual(self.resume.plan(), '07:01ごろ自動で再開します（1/3回目）。')
        self.now = 40
        self.assertEqual(self.resume.plan(), '07:01ごろ自動で再開します（1/3回目）。', '表示がちらつかない')

    def test_staying_on_the_same_page_is_not_progress(self):
        self.resume.moving('B')
        self.resume.shown('A')
        for self.now in range(0, 61, 4):
            self.resume.shown('A')
            self.resume.moving('B')   # 移動の指示が効かず、同じ指示を繰り返している
            self.resume.loaded('A')
        self.assertTrue(self.resume.due())

    def test_only_a_page_saved_for_the_first_time_resets_the_count(self):
        self.assertEqual(self.resume.saved('表'), 0)
        for _ in range(2):
            self.resume.reopened('台')
        self.assertEqual(self.resume.saved('表'), 0, '同じ表を取り直しただけ')
        self.assertEqual(self.resume.count, 2)
        self.assertEqual(self.resume.saved('台'), 2, '続いたことを記録に残せるよう、それまでの回数を返す')
        self.assertEqual(self.resume.count, 0)

    def test_a_press_by_the_user_is_not_counted(self):
        self.resume.reopened('台', automatic=False)
        self.assertEqual(self.resume.count, 0)


class StopReasonTests(Case):
    """単独の窓。止まる理由ごとに、3店とも同じように再開する。"""

    @each_store
    def test_a_page_that_never_becomes_ready(self, store):
        page = slot(store, 51)
        self.open(store, page)
        self.arrive(page, self.page(page))
        self.capture()
        self.reply(next_url=slot(store, 52))
        self.pass_time(1)
        self.assertEqual(self.window.moves, [slot(store, 52)])
        self.arrive(slot(store, 52), wait={'error': 'ON・読み込み完了待ち'})
        self.pass_time(29)
        self.assertNotIn('自動で再開', self.message(), 'ふつうの待ちでは予定を出さない')
        self.pass_time(2)
        self.assertIn('自動で再開します（1/3回目）', self.message())
        self.pass_time(27)
        self.assertEqual(self.window.loads, [], '1分たつまでは読み込み直さない')
        self.pass_time(3)
        self.assertEqual(self.window.loads, [slot(store, 52)], '止まったページを1回だけ読み込み直す')
        self.assertTrue(self.enabled())
        self.arrive(slot(store, 52), self.page(slot(store, 52)))
        self.capture()
        self.reply(next_url=slot(store, 53))
        self.pass_time(1)
        self.assertEqual(self.window.moves[-1], slot(store, 53))
        self.assertEqual(self.bridge._resume.count, 0, '1台保存できたら数え直す')
        self.assertEqual(self.kinds()[-2:], ['auto_resume', 'auto_recovered'])

    @each_store
    def test_gives_up_after_three_times_and_leaves_the_reason(self, store):
        self.notes.clear()
        page, table = slot(store, 51), slot(store)
        self.open(store, table)
        self.arrive(table, self.page(table, 'table', machine='甲', matrix=[['台番号']]))
        self.capture()
        self.reply(next_url=page)
        self.pass_time(1)
        self.arrive(page, wait={'error': 'ON・読み込み完了待ち'})
        for _ in range(3600):
            before = len(self.window.loads)
            self.pass_time(1)
            if len(self.window.loads) > before:
                self.arrive(self.window.url, wait={'error': 'ON・読み込み完了待ち'})
        lists = bi.machine_list_url(store, DAY)
        self.assertEqual(self.window.loads, [page, lists, lists], '1回目は同じページ、2回目からは機種一覧から。4回目は無い')
        self.assertFalse(self.enabled())
        for text in ('読み込み完了待ち', '3回読み込み直しても進みませんでした', '自動取り込みを止めました'):
            self.assertIn(text, self.message())
        self.assertEqual(self.kinds(), ['auto_resume'] * 3 + ['auto_gave_up'])
        self.assertIn('meruhen.auto.gave_up', (self.data / 'errors.log').read_text(encoding='utf-8'))

    @each_store
    def test_a_failed_save(self, store):
        page = slot(store, 51)
        self.open(store, page)
        for count in range(1, 4):
            self.arrive(page, self.page(page))
            self.capture()
            self.assertEqual(self.env[bi.UNATTENDED_ENV], '1', 'エラーの画面を開いて待たない')
            self.reply('取り込みできません：グラフ内の数値がまだ表示されていません。', failed=True)
            self.pass_time(1)
            self.assertIn(f'数値がまだ表示されていません。　07:01ごろ自動で再開します（{count}/3回目）', self.message())
            self.pass_time(50)
            self.assertEqual(len(self.window.loads), count - 1)
            self.assertEqual(len(self.started), count, '同じ内容を続けて保存に出さない')
            self.pass_time(10)
            self.assertEqual(len(self.window.loads), count)
        self.arrive(page, self.page(page))
        self.capture()
        self.reply('取り込みできません：グラフ内の数値がまだ表示されていません。', failed=True)
        self.pass_time(1)
        self.assertFalse(self.enabled())
        self.assertIn('3回読み込み直しても進みませんでした', self.message())
        self.pass_time(600)
        self.assertEqual(len(self.window.loads), 3)

    @each_store
    def test_on_was_pressed_on_a_page_that_is_already_stuck(self, store):
        """取り込むページをまだ一度も読めていなくても、いまの台・表・機種一覧を開き直す（実際の窓の試験で見つけた）。"""
        for page in (slot(store, 51), slot(store), bi.machine_list_page(store)):
            self.open(store, page, on=False)
            self.arrive(page, wait={'error': 'ON・読み込み完了待ち'})
            self.bridge.set_auto_capture(True, 3.5, DAY, 'top')
            self.pass_time(62)
            self.assertEqual(self.window.loads, [page])

    @each_store
    def test_a_page_whose_loading_never_ends(self, store):
        """読み込みの終わりの知らせが来ない（取り込みカードも入らない）。"""
        page, after = slot(store, 51), slot(store, 52)
        self.open(store, page)
        self.arrive(page, self.page(page))
        self.capture()
        self.reply(next_url=after)
        self.pass_time(1)
        self.window.url = after
        self.bridge._loading()
        self.pass_time(35)
        self.assertRegex(self.message(), '^ページの読み込みが終わりません。　07:0.ごろ自動で再開します（1/3回目）。$')
        self.pass_time(27)
        self.assertEqual(self.window.loads, [after])

    def test_an_unreadable_page_and_a_save_that_never_answers(self):
        for name, raw, code in (('読めない', json.dumps({'error': 'URL/ページ表示の日付が一致しません'}), None), ('返事が無い', None, 1)):
            with self.subTest(name):
                self.open()
                page = self.window.url
                self.arrive(page, dict(self.page(page), raw=raw) if raw else self.page(page))
                self.pass_time(6)
                if code is not None:
                    self.child.code = code      # 知らせを書かずに終わった
                self.pass_time(70)
                self.assertEqual(self.window.loads, [page])

    @each_store
    def test_connection_errors(self, store):
        page = slot(store, 51)
        self.open(store, page)
        self.arrive(page, self.page(page))
        connection = self.bridge._connection
        connection.start(slot(store, 52), 7)
        self.assertTrue(connection.navigation_completed(7, False, 'Timeout'))
        text = self.bridge._connection_failed()
        self.assertIn('ページの通信に失敗しました。　07:01ごろ自動で再開します（1/3回目）', text)
        self.assertNotIn('止めました', text)
        self.assertTrue(self.enabled())
        self.pass_time(59)
        self.assertEqual(self.window.loads, [])
        self.pass_time(2)
        self.assertEqual(self.window.loads, [slot(store, 52)], '開けなかったページを開き直す')
        self.assertIsNone(connection.failure)

    def test_server_error_resumes_but_refusal_does_not(self):
        for status in (500, 503, 403, 429):
            with self.subTest(status):
                self.open()
                page = self.window.url
                self.arrive(page, self.page(page))
                self.bridge._connection.start(page, 1)
                self.assertTrue(self.bridge._connection.http_error(page, status))
                text = self.bridge._connection_failed()
                self.arrive(page, self.page(page))
                self.pass_time(3600)
                self.assertIn(f'HTTP {status}', text)
                if status in (403, 429):
                    self.assertEqual((self.window.loads, self.enabled()), ([], False), '断られたら、時間を置く')
                    self.assertIn('時間を置いてから', self.message())
                else:
                    self.assertEqual(self.window.loads[0], page)
                    self.assertLessEqual(len(self.window.loads), 3)

    def test_refused_data_on_a_page_that_opened(self):
        self.open()
        self.arrive(self.window.url, wait={'error': 'ON・通信完了待ち'})
        self.pass_time(1)
        self.bridge._resume.shown(self.window.url)
        self.bridge._refused = 429
        self.pass_time(3600)
        self.assertEqual((self.window.loads, self.enabled()), ([], False))
        self.assertIn('HTTP 429', self.message())

    def test_browser_parts_that_died(self):
        for process, loads in (('RenderProcessExited', 1), ('BrowserProcessExited', 0)):   # ブラウザごと落ちたら開き直せない
            with self.subTest(process):
                self.open()
                page = self.window.url
                self.arrive(page, self.page(page))
                self.bridge._resume.shown(page)
                self.bridge._browser_failure = bi.browser_failure_message({'process': process, 'reason': 'Crashed'})
                self.bridge._browser_gone = process == 'BrowserProcessExited'
                self.window.probe = None
                self.pass_time(1)
                self.assertIn('異常終了しました（理由：異常）。', self.message())
                self.assertIn('自動で再開します（1/3回目）' if loads else '自動取り込みを止めました', self.message())
                self.pass_time(61)
                self.assertEqual(len(self.window.loads), loads)
                self.assertEqual(self.enabled(), bool(loads))

    def test_nothing_is_asked_of_a_page_whose_browser_part_died(self):
        """落ちた表示部分へ問い合わせると、返事を待ったまま見張りごと止まることがある。"""
        self.open()
        page = self.window.url
        self.arrive(page, self.page(page))
        self.bridge._resume.shown(page)
        self.bridge._browser_failure = bi.browser_failure_message({'process': 'RenderProcessExited', 'reason': 'Crashed'})
        self.window.scripts.clear()
        self.pass_time(59)
        self.assertEqual((self.window.scripts, self.window.loads), ([], []))
        self.pass_time(2)
        self.assertEqual(self.window.loads, [page])

    def test_two_reports_of_the_same_trouble_give_up_once(self):
        """見張りと、通信エラーの知らせ（別のスレッド）が同時に来る。"""
        for _ in range(30):
            self.notes.clear()
            self.open()
            page, connection = self.window.url, self.bridge._connection
            self.arrive(page, self.page(page))
            connection.start(page, 1)
            connection.http_error(page, 429)
            gate = threading.Barrier(2)
            threads = [threading.Thread(target=lambda act=act: (gate.wait(5), act()))
                       for act in (self.bridge._connection_failed, self.bridge._check_resume)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(5)
            self.bridge._loaded(page)
            self.assertEqual(self.kinds(), ['auto_gave_up'])
            self.assertIn('時間を置いてから', self.message())
            self.assertFalse(self.enabled())
        # そのあと利用者が開き直して、別の失敗になったら、その文を出す。
        connection.start(page, 2)
        connection.navigation_completed(2, False, 'HostNameNotResolved')
        self.assertIn('DNSエラー', self.bridge._connection_failed())

    @each_store
    def test_cookie_page_goes_back_to_its_own_store_and_then_to_the_page(self, store):
        page = slot(store, 51)
        self.open('nagamachiminami', page)        # 単独の窓の入口は、いつも長町南
        self.arrive(page, self.page(page))
        self.bridge._resume.shown(page)
        host = 'https://' + urlparse(page).hostname
        self.window.url = host + '/cookies_permission?request_url=x'
        self.assertEqual(self.bridge._outside_page(self.window.url), bi.BROWSER_URLS[store])
        self.assertIn('Cookieの案内の画面です。　07:01ごろ自動で再開します（1/3回目）', self.message())
        self.assertIsNone(self.bridge._outside_page(self.window.url), '入口も同じ画面なら、続けて開き直さない')
        self.arrive(bi.BROWSER_URLS[store], wait={'error': 'ON・対象ページ待ち（確認操作は行いません）'})
        self.assertIn('Cookieの案内の画面です。　07:01ごろ', self.message(), '入口へ戻っても、止まった理由と予定は残る')
        self.pass_time(59)
        self.assertEqual(self.window.loads, [])
        self.pass_time(2)
        self.assertEqual(self.window.loads, [page])


    def test_cookie_page_four_times_in_a_row_stops_at_the_entrance(self):
        self.open()
        page, entrance = self.window.url, bi.BROWSER_URLS['saiwaichou']
        self.arrive(page, self.page(page))
        self.bridge._resume.shown(page)
        cookie = 'https://meruhenworld.pt.teramoba2.com/cookies_permission'
        for count in range(1, 5):
            self.window.url = cookie
            self.assertEqual(self.bridge._outside_page(cookie), entrance, '押すところの無い画面には残さない')
            self.arrive(entrance, wait={'error': 'ON・対象ページ待ち（確認操作は行いません）'})
            self.pass_time(62)
            self.assertEqual((len(self.window.loads), self.enabled()), (min(count, 3), count < 4))
        self.assertIn('Cookieの案内の画面です。3回読み込み直しても進みませんでした。', self.message())
        self.pass_time(600)
        self.assertEqual(len(self.window.loads), 3)


class NeverReloadTests(Case):
    """読み込み直さないとき。"""

    def stalled(self, **values):
        self.open(**values)
        page = self.window.url
        self.arrive(page, self.page(page))
        self.bridge._resume.shown(page)
        return page

    def test_stop_button_cancels_the_plan(self):
        page = self.stalled()
        self.arrive(page, wait={'error': 'ON・読み込み完了待ち'})
        self.pass_time(45)
        self.assertIn('自動で再開', self.message())
        self.bridge.set_auto_capture(False, 3.5)
        self.pass_time(3600)
        self.assertEqual((self.window.loads, self.enabled()), ([], False))
        self.assertNotIn('自動で再開', self.message())
        self.assertEqual(self.kinds(), ['auto_resume_cancelled'])

    def test_screens_for_a_person(self):
        base = 'https://meruhenworld.pt.teramoba2.com/'
        for name, url, wait in (('人間認証', None, CHALLENGE), ('規約', base + 'saiwaichou/protection_redirect', CHALLENGE),
                                ('別の店', base + 'nagamachiminami/rack_info', {'error': 'ON・対象ページ待ち'}),
                                ('ログイン', base + 'login', None), ('別のサイト', 'https://example.com/check', None)):
            with self.subTest(name):
                page = self.stalled()
                self.arrive(url or page, wait=wait)
                self.pass_time(3600, step=5)
                self.assertEqual((self.window.loads, self.enabled()), ([], True), 'ONのまま待つ')
                self.assertNotIn('自動で再開', self.message())
                self.arrive(page, self.page(page))    # 人が済ませた
                self.capture()

    def test_a_check_screen_that_is_still_loading(self):
        """確認の画面の部品（画像認証など）は、読み込みが終わらないことがある。人が操作している途中で開き直さない。"""
        for place in ('saiwaichou/protection_redirect', 'login'):
            self.stalled()
            url = 'https://meruhenworld.pt.teramoba2.com/' + place
            self.bridge._loading()
            self.bridge._connection.start(url, 5)
            self.window.events = types.SimpleNamespace(loaded=threading.Event())
            self.window.get_current_url = lambda: self.fail('読み込みの終わりを待たない')
            self.pass_time(600, step=5)
            self.assertEqual((self.window.loads, self.enabled()), ([], True))

    def test_outside_page_is_not_followed_by_a_return_to_the_page(self):
        self.stalled()
        self.window.url = 'https://meruhenworld.pt.teramoba2.com/login'
        self.assertEqual(self.bridge._outside_page(self.window.url), bi.BROWSER_URLS['saiwaichou'], '今までどおり入口へ戻す')
        self.assertIsNone(self.bridge._outside_page(self.window.url), '入口からも移されるなら、続けて開き直さない')
        self.arrive(bi.BROWSER_URLS['saiwaichou'], wait={'error': 'ON・対象ページ待ち（確認操作は行いません）'})
        self.pass_time(3600, step=5)
        self.assertEqual((self.window.loads, self.enabled()), ([], True))

    def test_while_a_save_is_waiting_for_the_database(self):
        self.stalled()
        self.capture()
        self.pass_time(290)                           # 本体DBの空き待ちは最長5分
        self.assertEqual(self.window.loads, [])
        self.reply(next_url=slot('saiwaichou', 52))
        self.pass_time(1)
        self.assertEqual(self.window.moves, [slot('saiwaichou', 52)])

    def test_outside_page_with_auto_off_returns_every_time_as_before(self):
        self.open(on=False)
        for url in ('https://meruhenworld.pt.teramoba2.com/cookies_permission', 'https://example.com/ad'):
            for _ in range(3):
                self.assertEqual(self.bridge._outside_page(url), bi.BROWSER_URLS['saiwaichou'])

    def test_pages_the_user_chooses(self):
        self.open(url=bi.BROWSER_URLS['saiwaichou'])   # まだ取り込むページを開いていない
        self.arrive(self.window.url, wait={'error': 'ON・対象ページ待ち（確認操作は行いません）'})
        self.pass_time(3600, step=5)
        self.assertEqual((self.window.loads, self.enabled()), ([], True))
        pachi = 'https://meruhenworld.pt.teramoba2.com/saiwaichou/standlist_pachi?kind_code=4&target_date=' + DAY
        self.open(url=pachi)                           # 4円パチンコの台一覧：保存したら、次は利用者が選ぶ
        with mock.patch.object(bi.pachinko, 'is_pachinko_table', return_value=True):
            self.arrive(pachi, self.page(pachi, 'table', matrix=[['台番']]))
            self.capture()
        self.reply('40台を保存しました。')
        self.pass_time(3600, step=5)
        self.assertEqual((self.window.loads, self.enabled()), ([], True))
        self.assertNotIn('自動で再開', self.message())

    def test_low_rate_list_is_not_a_page_to_return_to(self):
        low = bi.machine_list_page('saiwaichou').replace('kind_code=21', 'kind_code=10')
        self.open(url=low)
        self.arrive(low, dict(kind='machines', url=low))
        self.pass_time(600)
        self.assertEqual(self.window.loads, [])

    def test_manual_save_error_still_shows_a_dialog(self):
        self.open(on=False)
        self.bridge.submit_graph(json.dumps({'source_url': self.window.url}))
        self.assertEqual(self.env[bi.UNATTENDED_ENV], '0')


class CallPersonTests(Case):
    """人を待つ画面で止まった単独の窓を、タスクバーの点滅で知らせて記録に残す（2026-12-28、確認の画面で約6時間待っていた）。"""

    def stop(self, store='saiwaichou', url=None, wait=CHALLENGE):
        self.open(store)
        page = self.window.url
        self.arrive(page, self.page(page))
        self.bridge._resume.shown(page)
        self.arrive(url or page, wait=wait)
        return page

    @each_store
    def test_flashes_once_until_the_screen_is_done(self, store):
        self.notes.clear()
        page = self.stop(store)
        self.pass_time(4)
        self.assertEqual(self.flashes, [], '進んでいないと分かるまでは調べない')
        self.pass_time(3)
        self.assertEqual((self.flashes, self.kinds()), ([True], ['auto_person']))
        self.assertIn('確認画面で待機中', self.notes[0][1]['reason'])
        self.assertTrue(self.notes[0][1]['place'])
        self.pass_time(6 * 3600, step=20)
        self.assertEqual((self.flashes, self.kinds(), self.window.loads), ([True], ['auto_person'], []), '6時間待っても1回だけ')
        self.arrive(page, self.page(page))            # 人が済ませた
        self.pass_time(2)
        self.assertEqual((self.flashes, self.kinds()), ([True, False], ['auto_person', 'auto_person_done']))

    def test_each_screen_for_a_person(self):
        base = 'https://meruhenworld.pt.teramoba2.com/'
        for url, wait, text in ((base + 'saiwaichou/protection_redirect', CHALLENGE, '利用規約'),
                                (base + 'nagamachiminami/rack_info', {'error': 'ON・対象ページ待ち'}, '別の店'),
                                (base + 'login', None, '対象外')):
            with self.subTest(text):
                self.notes.clear()
                self.stop(url=url, wait=wait)
                self.pass_time(10)
                self.assertEqual((self.flashes, self.kinds()), ([True], ['auto_person']))
                self.assertIn(text, self.notes[0][1]['reason'])

    def test_a_screen_that_reloads_itself_is_told_once(self):
        page = self.stop()
        self.pass_time(10)
        for _ in range(5):
            self.bridge._loading()
            self.pass_time(2)
            self.arrive(page, wait={'error': 'ON・読み込み完了待ち'})
            self.pass_time(2)
            self.arrive(page, wait=CHALLENGE)
            self.pass_time(10)
        self.assertEqual((self.flashes, self.kinds()), ([True], ['auto_person']))

    def test_nobody_is_called_while_it_resumes_by_itself_or_is_off(self):
        for wait in ({'error': 'ON・読み込み完了待ち'}, None):
            self.stop(wait=wait)
            self.pass_time(59)
            self.assertEqual(self.flashes, [], '1分後に自動で再開する')
        self.stop(url='https://meruhenworld.pt.teramoba2.com/cookies_permission', wait=None)
        self.pass_time(59)
        self.assertEqual(self.flashes, [], 'Cookieの案内も自動で再開する')
        self.stop()
        self.bridge.set_auto_capture(False, 3.5)
        self.pass_time(60)
        self.assertEqual(self.flashes, [], 'OFFなら、利用者が窓を使っている')

    def test_pressing_stop_ends_the_flash(self):
        self.stop()
        self.pass_time(10)
        self.bridge.set_auto_capture(False, 3.5)
        self.pass_time(2)
        self.assertEqual(self.flashes, [True, False])

    def test_giving_up_calls_a_person_too(self):
        page = self.stop(wait={'error': 'ON・読み込み完了待ち'})
        for _ in range(4):
            self.pass_time(62)
            self.arrive(self.window.url, wait={'error': 'ON・読み込み完了待ち'})
        self.pass_time(2)
        self.assertIsNotNone(self.bridge._gave_up)
        self.assertEqual((self.flashes, self.kinds().count('auto_gave_up'), 'auto_person' in self.kinds()), ([True], 1, False))
        self.arrive(page, self.page(page))
        self.bridge.set_auto_capture(True, 3.5, DAY, 'bottom')
        self.pass_time(2)
        self.assertEqual(self.flashes, [True, False])

    def test_a_window_that_opened_at_another_store(self):
        """単独の窓はどれも長町南の入口から開く。そこから名掛丁へ移ってONにした窓を「別の店」とみなすと、知らせが誤って出て、
        読めないページの自動の再開も働かない。"""
        self.open('nagamachiminami', on=False)
        url = bi.machine_list_url('vegasnakakecho', DAY)
        self.arrive(url, wait={'error': 'ON・読み込み完了待ち'})
        self.bridge.set_auto_capture(True, 3.5, DAY, 'bottom')
        self.pass_time(59)
        self.assertEqual((self.flashes, self.window.loads), ([], []))
        self.pass_time(3)
        self.assertEqual(self.window.loads, [url])

    def test_a_failure_to_flash_is_not_repeated(self):
        self.stop()
        self.bridge._flash = lambda on: 1 / 0
        with self.assertRaises(ZeroDivisionError):    # run_session が errors.log に残す
            self.pass_time(10)
        self.pass_time(60)


class KeepTests(Case):
    """再開しても、取り込んだ分を取り直さない。"""

    def test_settings_and_finished_work_stay(self):
        self.open()
        page = self.window.url
        self.arrive(page, self.page(page))
        self.capture()
        self.reply(next_url=slot('saiwaichou', 52))
        self.pass_time(1)
        self.bridge._graphless.add(('saiwaichou', DAY, 9))
        names = ('_fresh_since', '_saved_advances', '_graphless', '_graphless_run', '_target_day', '_direction', '_tables_only', '_auto_session')
        before = {name: getattr(self.bridge, name) for name in names}
        self.assertTrue(before['_saved_advances'])
        self.arrive(slot('saiwaichou', 52), wait={'error': 'ON・読み込み完了待ち'})
        self.pass_time(62)
        self.assertEqual(len(self.window.loads), 1)
        self.assertEqual({name: getattr(self.bridge, name) for name in names}, before)

    def test_a_save_that_finished_goes_on_to_the_next_page(self):
        """保存は済んだのに移れなかったら、同じ台を取り直さず、次に開くはずだったページから続ける。"""
        self.open()
        page = self.window.url
        self.arrive(page, self.page(page))
        self.capture()
        self.window.can_move = False
        self.reply(next_url=slot('saiwaichou', 52))
        self.pass_time(65)
        self.assertEqual(self.window.loads, [slot('saiwaichou', 52)])
        self.assertEqual(len(self.started), 1)

    def test_an_unread_answer_is_used_before_reloading(self):
        self.open()
        page = self.window.url
        self.arrive(page, self.page(page))
        self.capture()
        self.child.code = 0
        self.bridge._check_resume()
        self.now += 61
        with mock.patch('browser_import._advance_signal_path', return_value=self.bridge._signal_path):
            bi._write_advance_signal('保存しました。', next_url=slot('saiwaichou', 52))
        self.bridge._check_resume()
        self.assertEqual(self.window.loads, [], '届いていた知らせを先に使う')
        self.turn()
        self.assertEqual(self.window.moves, [slot('saiwaichou', 52)])

    def test_an_endless_loop_over_the_same_pages_still_ends(self):
        """読めない台のある機種：表は毎回保存できるので、数え直すと朝まで繰り返す。"""
        self.open()
        table, page = slot('saiwaichou'), slot('saiwaichou', 51)
        opened = 0
        self.arrive(table, self.page(table, 'table', matrix=[['台番号']]))
        for _ in range(20):
            if not self.enabled():
                break
            if self.window.url.startswith(bi.machine_list_page('saiwaichou')):
                self.arrive(table, self.page(table, 'table', matrix=[['台番号']]))   # 一覧から同じ機種の表へ
            if self.window.url == table:
                saves = len(self.started)
                self.pass_time(5)
                if len(self.started) > saves:      # 済んだ表なら、取り直さずに次の台へ進む
                    self.reply(next_url=page)
                    self.pass_time(1)
                self.assertEqual(self.window.moves[-1], page)
            self.arrive(page, self.page(page))
            self.capture()
            opened += 1
            self.reply('取り込みできません：ゼロ線を検出できません。', failed=True)
            self.pass_time(62)
        self.assertEqual((opened, len(self.window.loads), self.enabled()), (4, 3, False))

    def test_open_again_on_the_error_page_stays_on_and_is_not_counted(self):
        self.open()
        page = self.window.url
        self.arrive(page, self.page(page))
        self.bridge._connection.start(page, 1)
        self.bridge._connection.navigation_completed(1, False, 'HostNameNotResolved')
        self.bridge._connection_failed()
        self.assertTrue(self.bridge.retry_page())
        self.assertEqual((self.window.loads, self.enabled(), self.bridge._resume.count), ([page], True, 0))


class BulkTests(Case):
    """一括の窓（3店×3窓）。"""

    def window_for(self, store, direction, url=None, **values):
        self.open(store, url or bi.BROWSER_URLS[store], on=False, _bulk=True, _starting=True, **values)
        self.starter = bi.BulkStart(store, DAY, direction, bi.bulk_status_path(self.data, 'w1'), clock=lambda: self.now)
        self.starter.note = self.bridge._note
        self.flashes = []
        self.starter.flash = self.flashes.append
        self.bridge._on_reopen = self.starter.reopened
        self.bridge._loaded(self.window.url)

    def turn(self):
        self.bridge._check_resume()
        may = self.bridge._follow is not None
        if not may:
            if self.starter.quiet(self.bridge):
                return
            may = self.starter.step(self.bridge, self.window)
            if self.starter.person:
                self.bridge._resume.alive()
        self.bridge.check_follow()
        if may and not self.bridge._poll_advance():
            self.bridge._auto_tick()

    def report(self):
        return bi.read_bulk_status(self.data, 'w1')

    def cookie(self, store):
        self.window.url = f'https://{urlparse(bi.BROWSER_URLS[store]).hostname}/cookies_permission?request_url=SECRET'
        self.bridge._overlay_ready.clear()

    def start(self, store):
        """入口 → 機種一覧 → 取り込み開始。"""
        self.pass_time(2)
        self.assertEqual(self.window.loads.pop(), bi.machine_list_page(store))
        self.arrive(self.window.url, dict(kind='machines', url=self.window.url))
        self.pass_time(2)
        self.assertEqual(self.report()['state'], 'running')

    @each_window
    def test_cookie_page_before_the_start_opens_the_entrance_like_a_new_window(self, store, direction):
        self.window_for(store, direction)
        self.cookie(store)
        self.pass_time(1)
        report = self.report()
        self.assertEqual(report['state'], 'stopped')
        self.assertIn('Cookieの案内の画面です。　07:01ごろ自動で再開します（1/3回目）', report['message'])
        self.assertEqual(self.flashes, [], '自動で再開するので、利用者を呼ばない')
        self.pass_time(58)
        self.assertEqual(self.window.loads, [])
        self.pass_time(3)
        self.assertEqual(self.window.loads, [bi.BROWSER_URLS[store]])
        self.window.loads.clear()
        self.arrive(bi.BROWSER_URLS[store])
        self.start(store)
        state = self.bridge.get_auto_capture()
        self.assertEqual((state['target_day'], state['direction']), (DAY, direction))

    def test_cookie_page_three_times_waits_for_a_person_as_before(self):
        self.window_for('vegasnakakecho', 'top')
        for count in range(1, 4):
            self.cookie('vegasnakakecho')
            self.pass_time(62)
            self.assertEqual(len(self.window.loads), count)
        self.cookie('vegasnakakecho')
        self.pass_time(3600, step=5)
        self.assertEqual(len(self.window.loads), 3)
        self.assertEqual((self.report()['state'], self.flashes), ('auth', [True]))
        self.assertIn('この窓を閉じて、もう一度開いてください', self.report()['message'])
        self.window.loads.clear()
        url = bi.machine_list_page('vegasnakakecho')     # 人が機種一覧を開いたら、今までどおり始める
        self.arrive(url, dict(kind='machines', url=url))
        self.pass_time(3)
        self.assertEqual((self.report()['state'], self.enabled()), ('running', True))

    @each_window
    def test_cookie_page_in_the_middle_goes_on_without_starting_over(self, store, direction):
        self.window_for(store, direction)
        self.start(store)
        fresh = self.bridge._fresh_since
        page = slot(store, 51)
        self.arrive(page, self.page(page))
        self.capture()
        self.reply(next_url=slot(store, 52))
        self.pass_time(1)
        self.cookie(store)
        self.pass_time(62)
        self.assertEqual(self.window.loads, [bi.BROWSER_URLS[store]])
        self.window.loads.clear()
        self.arrive(bi.BROWSER_URLS[store])
        self.start(store)
        self.assertIs(self.bridge._fresh_since, fresh, '取り込みを始め直さない（済んだ機種を取り直さない）')

    def test_giving_up_before_the_start_is_reported(self):
        """取り込みを始める前にあきらめた窓も、親画面に「準備中」のまま残さない。"""
        self.window_for('vegasnakakecho', 'top')
        entrance, connection = self.window.url, self.bridge._connection
        for count in range(1, 5):
            connection.start(entrance, count)
            connection.navigation_completed(count, False, 'Timeout')
            self.bridge._overlay_ready.clear()
            self.bridge._connection_failed()
            self.pass_time(1)
            report = self.report()
            self.assertEqual((report['state'], report['gave_up']), ('stopped', count == 4), report)
            self.pass_time(61)
        self.assertEqual(self.window.loads, [entrance] * 3)
        self.assertIn('ページの通信に失敗しました。3回読み込み直しても進みませんでした。', report['message'])
        self.assertEqual(self.flashes, [True])

    def test_wrong_page_after_the_terms_screen(self):
        """規約を済ませたあと、機種一覧でないページに出た（名掛丁の /hl-117/rack_info、12/7〜27 に3回）。"""
        for store in STORES:
            with self.subTest(store=store):
                self.window_for(store, 'top')
                terms = bi.BROWSER_URLS[store].split('rack_info')[0].rstrip('/') + '/protection_redirect'
                self.arrive(terms, wait=CHALLENGE)
                self.pass_time(1800, step=5)
                self.assertEqual((self.window.loads, self.report()['state'], self.flashes), ([], 'auth', [True]),
                                 '規約の画面は、人が済ませるまで触らない')
                self.assertIn('「同意する」を押し', self.report()['message'])
                other = bi.machine_list_page(store).split('rack_info_kt')[0] + 'rack_info'
                self.arrive(other)
                self.pass_time(1)
                self.assertIn('機種一覧へ進めませんでした。　07:01ごろ自動で再開します（1/3回目）', self.report()['message'])
                self.pass_time(61)
                self.assertEqual(self.window.loads, [bi.BROWSER_URLS[store]])
                self.window.loads.clear()
                self.arrive(bi.BROWSER_URLS[store])
                self.start(store)

    def test_pages_for_a_person_are_never_reloaded(self):
        for url in ('https://meruhenworld.pt.teramoba2.com/login', bi.machine_list_page('nagamachiminami')):
            with self.subTest(url):
                self.window_for('saiwaichou', 'top')
                self.start('saiwaichou')
                self.arrive(url, wait={'error': 'ON・対象ページ待ち'})
                self.pass_time(3600, step=5)
                self.assertEqual((self.window.loads, self.report()['state']), ([], 'auth'))

    def give_up(self, store='saiwaichou'):
        self.window_for(store, 'top')
        self.start(store)
        page = slot(store, 51)
        for _ in range(4):
            self.arrive(page, self.page(page))
            self.capture()
            self.reply('取り込みできません：ゼロ線を検出できません。', failed=True)
            self.pass_time(62)

    def test_giving_up_calls_a_person_and_does_not_hold_the_export(self):
        self.give_up()
        report = self.report()
        self.assertEqual((report['state'], report['gave_up'], len(self.window.loads), self.flashes), ('stopped', True, 3, [True]))
        self.assertIn('ゼロ線を検出できません。3回読み込み直しても進みませんでした。自動取り込みを止めました。', report['message'])
        window = meruhen_bulk.BulkWindow('saiwaichou', DAY, 'top', 'w1', types.SimpleNamespace(poll=lambda: None))
        entered = window.auth_entered(self.data)
        self.assertIsNotNone(entered, '止まったまま朝まで書き出しを待たせない')
        self.starter.gave_up = False
        self.starter.report('stopped', '自動取り込みが止まりました。')      # 利用者が止めた窓は、今までどおり数えない
        self.assertIsNone(window.auth_entered(self.data))

    def test_a_window_that_gave_up_closes_when_the_others_finish(self):
        self.give_up()
        peer = bi.BulkStart('saiwaichou', DAY, 'bottom', bi.bulk_status_path(self.data, 'w2'))
        self.starter._peers = ('w2',)
        self.pass_time(5)
        self.assertIsNone(self.bridge._completed)
        peer.report('done', '未取り込みの機種・グラフはありません。', self.bridge._fresh_since.timestamp() + 1)
        self.pass_time(5)
        self.assertIn('別窓で完了を確認しました', self.bridge._completed)
        self.assertTrue(bi.close_when_finished(self.bridge, self.window, self.data, 'w1', self.starter))

    def test_a_window_the_user_stopped_stays_even_if_the_others_finish(self):
        self.window_for('saiwaichou', 'top')
        self.start('saiwaichou')
        self.bridge.set_auto_capture(False, 3.5)
        peer = bi.BulkStart('saiwaichou', DAY, 'bottom', bi.bulk_status_path(self.data, 'w2'))
        self.starter._peers = ('w2',)
        peer.report('done', '未取り込みの機種・グラフはありません。', self.bridge._fresh_since.timestamp() + 1)
        self.pass_time(3600, step=5)
        self.assertIsNone(self.bridge._completed)
        self.assertEqual((self.window.loads, self.report()['message']), ([], '自動取り込みが止まりました。'))


class FollowTests(Case):
    """スロットのあとに続けて取るSAO。"""
    LIST = 'https://meruhenworld.pt.teramoba2.com/saiwaichou/standlist_pachi?kind_code=4&machine_name=SAO&target_date='
    RACK = 'https://meruhenworld.pt.teramoba2.com/saiwaichou/standgraph?rack_no={}&kind_code=4&target_date='

    def follow(self, **values):
        self.open(on=False, **values)
        follow = meruhen_sao.Follow(self.data, 'saiwaichou', 'スロットの完了。', clock=lambda: self.now)
        follow.url = self.LIST + DAY
        self.bridge._slots_done, self.bridge._completed = 'saiwaichou', 'スロットの完了。'
        with mock.patch.object(meruhen_sao.Follow, 'start', return_value=follow):
            self.assertTrue(self.bridge.start_follow())
        self.assertEqual(self.window.loads, [follow.url])
        self.window.loads.clear()
        self.bridge._loading()

    def test_a_dead_connection_resumes_three_times_and_then_closes(self):
        self.follow()
        connection = self.bridge._connection
        for count in range(1, 4):
            connection.start(self.LIST + DAY, count)
            connection.navigation_completed(count, False, 'Timeout')
            self.assertIn(f'自動で再開します（{count}/3回目）', self.bridge._connection_failed())
            self.pass_time(61)
            self.assertEqual(self.window.loads, [self.LIST + DAY] * count)
            self.assertTrue(self.bridge.following())
        connection.start(self.LIST + DAY, 9)
        connection.navigation_completed(9, False, 'Timeout')
        self.assertIsNone(self.bridge._connection_failed(), '窓が閉じるので、エラーの画面は出さない')
        self.assertIn('取り切れませんでした（ページの通信に失敗しました。3回読み込み直しても進みませんでした。）', self.bridge._completed)
        self.assertTrue(bi.close_when_finished(self.bridge, self.window, self.data, 'w1'))

    def test_a_list_that_cannot_be_saved_resumes_but_a_rack_is_skipped(self):
        self.follow()
        page = self.LIST + DAY
        self.arrive(page, self.page(page, 'table', matrix=[['台番']]))
        with mock.patch.object(bi.pachinko, 'is_pachinko_table', return_value=True):
            self.capture()
        self.reply('取り込みできません：表を検出できません。', failed=True)
        self.pass_time(1)
        self.assertIn('自動で再開します（1/3回目）', self.message())
        self.pass_time(61)
        self.assertEqual(self.window.loads, [page], 'スロットの機種一覧へは戻らない')
        self.arrive(page, self.page(page, 'table', matrix=[['台番']]))
        with mock.patch.object(bi.pachinko, 'is_pachinko_table', return_value=True):
            self.capture()
        self.reply(next_url=self.RACK.format(51) + DAY)
        self.pass_time(1)
        rack = self.RACK.format(51) + DAY
        self.arrive(rack, self.page(rack))
        self.capture()
        self.reply('取り込みできません：数字がありません。', failed=True)
        with mock.patch.object(self.bridge._follow, '_after', return_value=('次は52番台。', self.RACK.format(52) + DAY)):
            self.pass_time(1)
        self.assertEqual(self.window.moves[-1], self.RACK.format(52) + DAY, '読めない台は、待たずに飛ばす')
        self.assertEqual(len(self.window.loads), 1)

    def test_cookie_page_returns_to_the_sao_page_in_a_bulk_window_too(self):
        for bulk in (False, True):
            with self.subTest(bulk=bulk):
                self.follow(_bulk=bulk)
                page = self.LIST + DAY
                self.arrive(page, self.page(page, 'table', matrix=[['台番']]))
                self.window.url = 'https://meruhenworld.pt.teramoba2.com/cookies_permission'
                self.bridge._overlay_ready.clear()
                self.assertEqual(self.bridge._outside_page(self.window.url), bi.BROWSER_URLS['saiwaichou'])
                self.arrive(bi.BROWSER_URLS['saiwaichou'], wait={'error': 'ON・対象ページ待ち'})
                self.pass_time(62)
                self.assertEqual(self.window.loads, [page])
                self.bridge._follow.close()

    def test_a_check_screen_still_ends_after_five_minutes(self):
        self.follow()
        page = self.LIST + DAY
        self.arrive(page, wait=CHALLENGE)
        self.pass_time(299)
        self.assertEqual(self.flashes, [True], '終わる前に知らせる')
        self.assertTrue(self.bridge.following() and not self.bridge._completed)
        self.pass_time(3)
        self.assertIn('5分間進みませんでした', self.bridge._completed)
        self.assertEqual(self.window.loads, [])


if __name__ == '__main__':
    unittest.main()
