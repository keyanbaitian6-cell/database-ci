"""Meruhen PC：サイトが機種の表の代わりに「該当する台情報が見つかりませんでした」を出す機種は、
その日は飛ばして次の機種へ進む（2026-10-11 利用者「その仕様に両方作り替えて」）。

長町南の10/10、下から取り込む途中で Sハイパーラッシュ SLC8 の表が「台情報なし」になり、
アプリはその機種を「未取込」として案内し続けて先へ進めなかった。Android版は
`test/meruhen_no_racks_test.dart`、画面のJSは `tool/test_meruhen_no_racks_browser.mjs`。"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import quote, unquote

from browser_import import NO_RACKS_PATTERN, _Bridge, no_racks_notice, recent_days, with_target_date
from core import Store

HOST = 'https://meruhenworld.pt.teramoba2.com/nagamachiminami'
DAY = '2026-10-10'
MISSING = 'SﾊｲﾊﾟｰﾗｯｼｭSLC8'


def table_url(name):
    return f'{HOST}/standlist_slot?kind_code=21&machine_name={quote(name)}'


class NoRacksTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parents[1])
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.bridge = _Bridge(self.folder / 'test.db', self.folder, 'x')
        self.machines = [dict(name=name, url=table_url(name), count=1)
                         for name in ('S武装神姫PF', 'SﾊｲﾊﾟｰﾗｯｼｭSLC8', 'S押忍!番長ZERO PC1')]

    def ask(self, **extra):
        payload = {'store': 'nagamachiminami', 'day': DAY, 'machines': self.machines, **extra}
        return json.loads(self.bridge.next_unimported_machine(json.dumps(payload)))

    def skip(self, **extra):
        payload = {'store': 'nagamachiminami', 'day': DAY, 'machine': MISSING,
                   'rack': None, 'url': table_url(MISSING), **extra}
        return json.loads(self.bridge.skip_machine_without_racks(json.dumps(payload, ensure_ascii=False)))

    def test_the_site_wording(self):
        for text in ('個別台情報一覧\n該当する台情報が見つかりませんでした。', '該当する台情報がありません'):
            self.assertTrue(NO_RACKS_PATTERN.search(text), text)
        self.assertFalse(NO_RACKS_PATTERN.search('台番号 BB RB 総回転数'))
        self.assertEqual(no_racks_notice(DAY, 'SﾊｲﾊﾟｰﾗｯｼｭSLC8'),
                         '10/10のSﾊｲﾊﾟｰﾗｯｼｭSLC8は、サイトに台情報がありません（該当する台情報が見つかりませんでした）。'
                         'この日は飛ばして、次の機種へ進みます。')

    def test_the_machine_is_skipped_for_that_day_only(self):
        self.bridge.set_target_day(recent_days()[0], 'bottom')
        self.bridge.set_target_day('', None)
        self.assertEqual(self.ask()['machine'], 'S押忍!番長ZERO PC1', '下から：一番下の機種')
        # 一番下の機種は済んだとして、次（ハイパーラッシュ）の表が「台情報なし」だった。
        result = self.skip()
        self.assertIn('database_next_machine=1', result['url'])
        self.assertIn(f'database_day={DAY}', result['url'])
        self.assertEqual(unquote(result['url'].split('database_after=')[1]), 'SﾊｲﾊﾟｰﾗｯｼｭSLC8',
                         '手動なら、戻った一覧でこの機種の次から探す')
        self.assertIn('この日は飛ばして', result['message'])
        nxt = self.ask(after='SﾊｲﾊﾟｰﾗｯｼｭSLC8')
        self.assertEqual(nxt['machine'], 'S武装神姫PF', '飛ばした機種の次へ進む')
        # 自動（印なし）でも、一覧を最初から見直しても、その日は戻らない。
        self.machines = self.machines[1:]          # 武装神姫は済んだとして一覧から外す
        self.assertNotEqual(self.ask().get('machine'), 'SﾊｲﾊﾟｰﾗｯｼｭSLC8')
        self.assertEqual(self.ask(after='S押忍!番長ZERO PC1').get('machine'), 'S押忍!番長ZERO PC1',
                         '取りこぼしを見直しても、飛ばした機種には戻らない')
        # 別の日は飛ばさない（その日のデータが無いだけ）。
        self.bridge.set_target_day(None, 'top')
        self.assertEqual(self.ask(day='2026-10-09')['machine'], 'SﾊｲﾊﾟｰﾗｯｼｭSLC8')
        # 別窓や再開後も、同じ営業日に空だったリンクは開かない。
        fresh = _Bridge(self.folder / 'test.db', self.folder, 'x')
        payload = dict(store='nagamachiminami', day=DAY, machines=self.machines)
        self.assertEqual(json.loads(fresh.next_unimported_machine(payload))['machine'], 'S押忍!番長ZERO PC1')

    def test_same_day_and_exact_link_only_across_auto_windows(self):
        day, tomorrow = recent_days()[1], recent_days()[0]
        observed_url = with_target_date(table_url(MISSING), day)
        # 観測より先に開いた別窓と、停止後に開き直した窓の両方に効く。
        peer = _Bridge(self.folder / 'test.db', self.folder, 'x')
        self.skip(day=day, url=observed_url)
        fresh = _Bridge(self.folder / 'test.db', self.folder, 'x')
        same = dict(name=MISSING, url=table_url(MISSING), count=1)
        other_link = dict(same, url=table_url('別の符号化') + '&pattern=2')
        for bridge in (peer, fresh):
            bridge.set_target_day(day, 'bottom')
            request = dict(store='nagamachiminami', machines=[same])
            seen = json.loads(bridge.next_unimported_machine(request))
            self.assertEqual((seen['url'], seen['reason']), (None, 'all_done'))
            self.assertIsNone(seen.get('capture_floor'))
            alternative = json.loads(bridge.next_unimported_machine(dict(request, machines=[other_link, same])))
            self.assertEqual(alternative['url'], with_target_date(other_link['url'], day))
        fresh.set_target_day(tomorrow, 'top')
        self.assertEqual(json.loads(fresh.next_unimported_machine(request))['url'],
                         with_target_date(same['url'], tomorrow))
        fresh.set_target_day(day, 'top')
        other_store = dict(same, url=same['url'].replace('nagamachiminami', 'saiwaichou'))
        self.assertEqual(json.loads(fresh.next_unimported_machine(dict(store='saiwaichou', machines=[other_store])))['url'],
                         with_target_date(other_store['url'], day))
        # 成功した保存履歴と同じ日付なしのリンクは、日付指定で失敗したリンクと別扱い。
        fresh.set_target_day('', None)
        self.assertEqual(json.loads(fresh.next_unimported_machine(dict(request, day=day)))['url'], same['url'])

    def test_the_site_rewritten_table_url_still_matches_the_listed_link(self):
        """2026-12-08 幸町：一覧は `standlist_slot/?kind_code=…`（機種名は二重の%）で開き、サイトは
        `standlist_slot?kind_code=…` に書き換えて表示した。飛ばしたのに同じ機種へ15分で25回戻った。"""
        day = recent_days()[0]
        name = 'S パチスロ盾の勇者の成り上がり'
        encoded = quote(quote(name, safe=''), safe='')
        listed = f'{HOST}/standlist_slot/?kind_code=21&machine_name={encoded}'
        shown = f'{HOST}/standlist_slot?kind_code=21&machine_name={encoded}&target_date={day}'
        reordered = f'{HOST}/standlist_slot?target_date={day}&machine_name={encoded}&kind_code=21'
        self.machines = [dict(name=name, url=listed, count=1)]
        self.bridge.set_target_day(day, 'top')
        self.assertEqual(self.ask()['url'], with_target_date(listed, day), '最初は開く')
        self.skip(day=day, machine=name, url=shown)
        self.assertEqual(self.ask()['reason'], 'all_done', '書き換えた形で飛ばしても、一覧の形と同じ表')
        other = _Bridge(self.folder / 'test.db', self.folder, 'x')
        other.set_target_day(day, 'bottom')
        self.assertEqual(json.loads(other.next_unimported_machine(
            dict(store='nagamachiminami', machines=self.machines)))['reason'], 'all_done', '別窓にも効く')
        from browser_import import empty_table_link
        self.assertEqual(empty_table_link(reordered, 'nagamachiminami', day),
                         empty_table_link(shown, 'nagamachiminami', day), '項目の並びは問わない')
        single = shown.replace(encoded, quote(name, safe=''))
        self.assertNotEqual(empty_table_link(single, 'nagamachiminami', day),
                            empty_table_link(shown, 'nagamachiminami', day), '機種名の符号化の違いは別の表')

    def test_an_empty_table_link_does_not_hide_a_saved_rack_graph(self):
        day = recent_days()[0]
        detail = f'{HOST}/standgraph/?rack_no=863&target_date={day}'
        db = Store(self.folder / 'test.db')
        try:
            db.save([dict(store='nagamachiminami', kind_code=21, day=day, machine=MISSING,
                          rack=863, games=175, bb=10, rb=1, detail_url=detail)], log_candidates=False)
        finally:
            db.close()
        self.skip(day=day)
        self.bridge = _Bridge(self.folder / 'test.db', self.folder, 'x')
        self.machines = [self.machines[1]]
        for requested_day in (day, None):
            result = self.ask(day=requested_day)
            self.assertEqual((result['url'], result['reason']), (detail, 'graph'))

    def test_undated_machine_list_does_not_reopen_an_empty_link(self):
        day = recent_days()[0]
        self.skip(day=day)
        self.machines = [self.machines[1]]
        self.assertEqual(self.ask(day=None)['reason'], 'all_done')

    def test_skipped_machine_is_kept_in_errors_log(self):
        # 2026-11-01：入れ替えの日に後から確かめられるよう、飛ばした機種を data/errors.log に残す。
        import error_log
        error_log.forget()
        self.addCleanup(error_log.forget)
        self.skip()
        [line] = (self.folder / 'errors.log').read_text(encoding='utf-8').splitlines()
        self.assertEqual(line.split('\t')[1:3], ['meruhen.no_racks', 'メルヘンワールド長町南店：' + no_racks_notice(DAY, 'SﾊｲﾊﾟｰﾗｯｼｭSLC8')])

    def test_spacing_and_width_do_not_matter(self):
        self.skip(machine='Sﾊｲﾊﾟｰﾗｯｼｭ SLC8')
        self.machines = [m for m in self.machines if m['name'] == 'SﾊｲﾊﾟｰﾗｯｼｭSLC8']
        self.assertEqual(self.ask()['reason'], 'all_done')

    def test_unknown_pages_are_not_skipped(self):
        for bad in (dict(store='other'), dict(day='2026-02-30'), dict(day=None), dict(machine=''), dict(url=None),
                    dict(url=with_target_date(table_url(MISSING), '2026-10-09')),
                    dict(url=table_url(MISSING).replace('kind_code=21', 'kind_code=10')),
                    dict(url=table_url(MISSING).replace('nagamachiminami', 'saiwaichou')),
                    dict(url=table_url(MISSING).replace('standlist_slot', 'standgraph'))):
            result = self.skip(**bad)
            self.assertIsNone(result['url'], bad)
            self.assertIn('飛ばせませんでした', result['message'])
        self.assertEqual(json.loads(self.bridge.skip_machine_without_racks('x'))['url'], None)
        self.assertFalse(self.bridge._shared_empty_tables.path.exists())

    def test_late_observation_cannot_mark_a_page_after_navigation(self):
        self.bridge._window = mock.Mock()
        self.bridge._window.get_current_url.return_value = table_url('別機種')
        self.assertIsNone(self.skip()['url'])
        self.assertFalse(self.bridge._shared_empty_tables.path.exists())

    def test_manual_skip_continues_from_the_list_and_auto_does_not_set_manual_continuation(self):
        self.bridge._manual_continuation = False
        self.skip()
        self.assertTrue(self.bridge._manual_continuation, '手動：戻った一覧で次の機種を探す')
        self.bridge.set_auto_capture(True, 3.5)
        self.skip(machine='S武装神姫PF')
        self.assertFalse(self.bridge._manual_continuation, '自動：移動は自動取り込みが受け持つ')

    def test_auto_capture_skips_and_returns_to_the_list(self):
        """自動取り込み：確認（probe）が「台情報なし」なら保存せず、機種一覧へ戻る。"""
        self.bridge.set_auto_capture(True, 3.5)
        window = mock.Mock()
        page = with_target_date(table_url(MISSING), DAY)
        window.get_current_url.return_value = page
        probe = dict(kind='no_racks', url=page, store='nagamachiminami', day=DAY,
                     machine='SﾊｲﾊﾟｰﾗｯｼｭSLC8', rack=None)
        scripts = []

        def evaluate(script):
            scripts.append(script)
            return probe if 'AutoProbe' in script else True
        window.evaluate_js.side_effect = evaluate
        self.bridge._window = window
        self.bridge._overlay_ready.set()
        self.bridge._auto._deadline = 0
        with mock.patch.object(self.bridge, '_spawn') as spawn:
            self.bridge._auto_tick()
        spawn.assert_not_called()
        advance = [s for s in scripts if '__databaseAutoAdvance(' in s]
        self.assertEqual(len(advance), 1, scripts)
        self.assertIn('rack_info_kt', advance[0])
        self.assertIn('この日は飛ばして', self.bridge.get_auto_capture()['message'])


if __name__ == '__main__':
    unittest.main()
