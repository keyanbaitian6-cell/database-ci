"""設定付きパチンコSAO（sao.py・daidata_sao.py、2026-12-23）。"""
from datetime import date, datetime, timedelta
import json
import math
from pathlib import Path
import random
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import daidata_sao  # noqa: E402
import sao  # noqa: E402

JST = sao.JST
RACKS = (308, 310, 321, 322)


class Log:
    def __init__(self):
        self.lines = []

    def write(self, kind, **fields):
        self.lines.append((kind, fields))


def svg(kind, points, labels=()):
    width, zero = (370, 190) if kind == 'day' else (340, 210)
    path = 'M' + ','.join(f'{x:.6f},{zero - y}' for x, y in points)
    texts = ''.join(f'<text x="1" y="1"><tspan>{t}</tspan></text>' * 2 for t in labels)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0,0,{width},400"><line x1="0" y1="{zero}" x2="{width}" y2="{zero}"'
            f' stroke="#808080"></line>{texts}<path stroke="#f00" d="{path}"></path></svg>')


def play(rng, hours=13):
    """1分ごとの玉の増減（1日分）。通常は1分100玉以内で減り、ときどき当りで大きく増える。"""
    total, line = 0.0, [0.0]
    burst = 0
    for _ in range(hours * 60):
        if burst:
            total += 700
            burst -= 1
        else:
            total -= rng.uniform(40, 95)
            if rng.random() < .006:
                burst = rng.randint(2, 30)
        line.append(total)
    # 閉店（最後の点はそのあと。実物の最後の点は23時半ごろ）。
    return line + [total] * 60


def drawn(line):
    """サイトと同じ目盛りで描いた日別の点と、最大持ち玉。"""
    xs = [i * 370 / (15 * 60) for i in range(len(line))]
    # 0のあと、開店から17分の点、そこから1時間おき（12/22の実物と同じ間隔）。
    picked = [(xs[i], line[i]) for i in (0, *range(17, len(line), 60))]
    step = max(1, math.ceil(max(abs(v) for _, v in picked) / 1000))
    unit = 500 * (step + 1) / 90
    low = best = 0.0
    for v in line:
        low = min(low, v)
        best = max(best, v - low)
    return [(x, round(v / unit)) for x, v in picked], int(best), picked


def unit_of(rack, hold, **changes):
    return {'台番号': rack, '累計スタート': 1421, '総大当り': 68, '初当り': 7, '確変当り': 61, '大当り確率': '1/20.9',
            '初当り確率': '1/203.0', '最大持ち玉': hold, '前日最終スタート': None, 'スタート回数': 46, **changes}


class Site:
    """作り物の台データオンライン。days は古い順、いちばん新しい日が hist_num=0。"""
    def __init__(self, days, seed=1, offset=0):
        rng = random.Random(seed)
        self.days, self.offset, self.opened = list(days), offset, []
        self.lines = {(d, r): play(rng) for d in self.days for r in RACKS}

    def truth(self, day, rack):
        line = self.lines[day, rack]
        return line[range(17, len(line), 60)[-1]]

    def week(self, rack):
        points, base, width = [], 0.0, 340 / len(self.days)
        for column, day in enumerate(self.days):
            _, _, picked = drawn(self.lines[day, rack])
            # 2日目からは、その日の始まりの0に当たる点は無い（12/22の実物。隣の点と組にして縮尺を決められなかった）。
            points += [(column * width + x * width / 370, base + v) for x, v in (picked[1:] if column else picked)]
            base = points[-1][1]
        step = max(1, math.ceil(max(abs(v) for _, v in points) / 1000))
        labels = [f'{int(d[5:7])}/{int(d[8:])}' for d in self.days]
        return svg('week', [(x, round(v * 180 / (1000 * step))) for x, v in points], labels)

    def page(self, hist):
        day = self.days[-1 - hist]
        items = []
        for rack in RACKS:
            points, hold, _ = drawn(self.lines[day, rack])
            items.append({'unit': unit_of(rack, hold), 'day': day.replace('-', '/'),
                          'svg': svg('day', points), 'week_svg': self.week(rack)})
        return {'url': daidata_sao.page_url(hist), 'title': 'P-STATION&Ⅱスロット館 - 台一覧',
                'heading': f'{daidata_sao.MODEL} (4円パチンコ)', 'items': items, 'ready': True,
                'days': [{'hist_num': str(i), 'label': f'{int(d[5:7])}/{int(d[8:])}'} for i, d in enumerate(reversed(self.days))]}

    def open(self, url):
        hist = next(h for h in range(8) if daidata_sao.page_url(h) == url)
        self.opened.append(hist)
        return self.page(hist)


def span(first, count):
    base = date.fromisoformat(first)
    return [(base + timedelta(days=i)).isoformat() for i in range(count)]


class NetTest(unittest.TestCase):
    def test_true_net_is_inside_the_range_and_narrows_with_days(self):
        def widths(count):
            total, wide, missing = 0, 0.0, 0
            for seed in range(12):
                site = Site(span('2026-12-21', count), seed=seed)
                rows = [r for h in range(count) for r in daidata_sao.records(site.page(h))[1]]
                for rack in RACKS:
                    nets = sao.net_ranges([r for r in rows if r['rack'] == rack])
                    for day in site.days:
                        if day not in nets:
                            missing += 1
                            continue
                        net, truth = nets[day], site.truth(day, rack)
                        slack = 60 + abs(truth) * .02   # 終わりの高さは1px単位
                        unit = max(abs(net['low']), abs(net['high'])) * .03 + 250
                        self.assertLessEqual(net['low'] - slack - unit, truth, (seed, rack, day, net))
                        self.assertGreaterEqual(net['high'] + slack + unit, truth, (seed, rack, day, net))
                        wide += net['high'] - net['low']
                        total += 1
            self.assertLess(missing, total * .1)
            return wide / total
        self.assertLess(widths(6), widths(1))

    def test_no_value_without_a_matching_scale(self):
        rows = daidata_sao.records(Site(['2026-12-21']).page(0))[1]
        row = rows[0]
        self.assertEqual(sao.net_ranges([{**row, 'week': None}]), {})      # 週間グラフが無い
        self.assertEqual(sao.net_ranges([{**row, 'graph': None}]), {})
        self.assertEqual(sao.net_ranges([{**row, 'max_hold': 10}]), {})    # 線の山より小さい最大持ち玉


class RecordsTest(unittest.TestCase):
    def test_reads_numbers_and_graph(self):
        site = Site(['2026-12-20', '2026-12-21'])
        day, rows = daidata_sao.records(site.page(0), datetime(2026, 12, 22, 7, tzinfo=JST))
        self.assertEqual((day, [r['rack'] for r in rows]), ('2026-12-21', list(RACKS)))
        row = rows[0]
        self.assertEqual([row[k] for k in ('starts', 'hits', 'first_hits', 'chain_hits', 'last_start', 'hit_rate', 'first_rate')],
                         [1421, 68, 7, 61, 46, '1/20.9', '1/203.0'])
        self.assertEqual(row['week']['days'], ['2026-12-20', '2026-12-21'])
        self.assertEqual(row['graph']['zero_y'], 190.0)
        self.assertTrue(sao.is_final(row))

    def test_refuses_other_pages_and_unknown_numbers(self):
        good = Site(['2026-12-21']).page(0)
        for change in ({'url': good['url'].replace('ps=P', 'ps=S')}, {'url': good['url'].replace('4.00', '1.00')},
                       {'url': 'https://example.com/101200/unit_list'}, {'title': '別の店'}, {'heading': '別の機種'}, {'items': []}):
            with self.assertRaises(ValueError):
                daidata_sao.records({**good, **change})
        for unit in (unit_of(308, 1000, 総大当り='--'), unit_of(310, 1000), None):
            broken = {**good, 'items': [{**good['items'][0], 'unit': unit}, *good['items'][1:]]}
            with self.assertRaises(ValueError):
                daidata_sao.records(broken)
        mixed = {**good, 'items': [{**good['items'][0], 'day': '2026/12/20'}, *good['items'][1:]]}
        with self.assertRaises(ValueError):
            daidata_sao.records(mixed)


class CollectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log, self.waits = Log(), []

    def run_collect(self, site, now, days, **options):
        return daidata_sao.collect(site.open, self.tmp.name, days, self.log, now=lambda: now,
                                   wait=self.waits.append, **options)

    def rows(self):
        store = sao.SaoStore(Path(self.tmp.name) / sao.DB_NAME)
        try:
            return store.rows()
        finally:
            store.close()

    def test_takes_each_missing_day_once_with_a_wait_and_exports(self):
        site = Site(['2026-12-20', '2026-12-21', '2026-12-22'])
        now = datetime(2026, 12, 23, 1, tzinfo=JST)
        text = self.run_collect(site, now, ['2026-12-22', '2026-12-21', '2026-12-20'],
                                known={'2026-12-21': 1, '2026-12-22': 0})
        self.assertEqual(text, 'SAO：12/21 4台、12/22 4台を保存しました。')
        self.assertEqual(site.opened, [1, 0])                    # 導入前の12/20は開かない・1日1ページ
        self.assertEqual(len(self.waits), 1)
        self.assertTrue(3 <= self.waits[0] <= 5)
        self.assertIsNone(self.run_collect(site, now, ['2026-12-21', '2026-12-22']))
        self.assertEqual(site.opened, [1, 0])                    # 済んだ日はもう開かない
        doc = json.loads((Path(self.tmp.name) / sao.EXPORT_NAME).read_text(encoding='utf-8'))
        self.assertEqual((doc['format'], doc['version'], len(doc['records'])), ('database-sao', 1, 8))
        self.assertTrue(all(r['net'] and r['graph'] and r['final'] for r in doc['records']))
        self.assertFalse(any('week' in r for r in doc['records']))
        self.assertEqual([p.name for p in Path(self.tmp.name).glob('*.sqlite3')], [sao.DB_NAME])   # スロットのDBに触れない

    def test_fixes_the_day_number_when_the_site_has_not_turned_over(self):
        # 朝の開店前は、いちばん新しい日が前日のまま（hist_num=0 が 12/22）。暦の日数で数えると1つずれる。
        site = Site(['2026-12-21', '2026-12-22'])
        text = self.run_collect(site, datetime(2026, 12, 23, 7, tzinfo=JST), ['2026-12-22', '2026-12-21'])
        self.assertEqual(text, 'SAO：12/22 4台、12/21 4台を保存しました。')
        self.assertEqual(site.opened, [0, 1])      # 番号が分からなければ、いちばん新しい日から。導入前の日は開かない

    def test_uses_the_links_of_the_page_on_screen(self):
        site = Site(['2026-12-21', '2026-12-22', '2026-12-23'])

        def open_page(url):
            return site.open(url)
        open_page.links = lambda: site.page(0)['days']
        text = daidata_sao.collect(open_page, self.tmp.name, ['2026-12-21', '2026-12-22'], self.log,
                                   now=lambda: datetime(2026, 12, 23, 12, tzinfo=JST), wait=self.waits.append)
        self.assertEqual((text, site.opened), ('SAO：12/21 4台、12/22 4台を保存しました。', [2, 1]))   # 営業中の日は開かない

    def test_stops_at_the_first_failure_and_keeps_what_was_saved(self):
        site = Site(['2026-12-21', '2026-12-22'])
        real, calls = site.open, []

        def broken(url):
            calls.append(url)
            if len(calls) == 2:
                raise daidata_sao.SaoError('ページを読み取れませんでした')
            return real(url)
        site.open = broken
        text = self.run_collect(site, datetime(2026, 12, 23, 1, tzinfo=JST), ['2026-12-21', '2026-12-22'],
                                known={'2026-12-21': 1, '2026-12-22': 0})
        self.assertIn('12/21 4台を保存しました', text)
        self.assertIn('ページを読み取れませんでした', text)
        self.assertEqual(len(calls), 2)
        self.assertEqual({r['day'] for r in self.rows()}, {'2026-12-21'})

    def test_final_record_is_not_replaced_and_missing_graph_is_retried(self):
        site = Site(['2026-12-21'])
        page = site.page(0)
        page['items'][0].update(svg=None, week_svg=None)
        night = datetime(2026, 12, 22, 0, 30, tzinfo=JST)
        sao.save_rows(self.tmp.name, daidata_sao.records(page, night)[1])
        self.assertEqual(sao.missing_days(self.tmp.name, sao.PSTATION, ['2026-12-21']), ['2026-12-21'])
        sao.save_rows(self.tmp.name, daidata_sao.records(site.page(0), night)[1])
        self.assertEqual(sao.missing_days(self.tmp.name, sao.PSTATION, ['2026-12-21']), [])
        early = daidata_sao.records(site.page(0), datetime(2026, 12, 21, 20, tzinfo=JST))[1]
        for row in early:
            row['hits'] = 1
        self.assertEqual(sao.save_rows(self.tmp.name, early)[0], 0)
        self.assertEqual({r['hits'] for r in self.rows()}, {68})

    def test_a_rack_nobody_played_is_complete_without_a_graph(self):
        # 2026-12-23：0回転の台はグラフが出ないことがある。P-STATION の累計スタートは starts に入るので、いつまでも「まだ」だった。
        site = Site(['2026-12-21'])
        page = site.page(0)
        page['items'][0].update(svg=None, week_svg=None)
        page['items'][0]['unit'].update({'累計スタート': 0, '総大当り': 0, '初当り': 0, '確変当り': 0, '最大持ち玉': 0,
                                         'スタート回数': 0, '大当り確率': None, '初当り確率': None})
        rows = daidata_sao.records(page, datetime(2026, 12, 22, 0, 30, tzinfo=JST))[1]
        self.assertEqual([(r['starts'], bool(r.get('graph'))) for r in rows][0], (0, False))
        sao.save_rows(self.tmp.name, rows)
        self.assertEqual(sao.missing_days(self.tmp.name, sao.PSTATION, ['2026-12-21']), [])


class BackupTest(unittest.TestCase):
    """控え（2026-12-23）：本体が消えたあとの保存で、控えと共有カレンダーを新しい分だけにしない。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data, self.sync = Path(self.tmp.name) / 'data', Path(self.tmp.name) / 'sync'
        self.data.mkdir()
        self.sync.mkdir()
        patch = mock.patch('core.resolve_sync_dir', return_value=str(self.sync))
        patch.start()
        self.addCleanup(patch.stop)

    def row(self, day, rack=306, **more):
        return dict(store='saiwaichou', day=day, rack=rack, machine='SAO', site='meruhen', hits=1, detail_url='u', hit_history=[1],
                    captured_at='2026-12-23T07:00:00+09:00', **more)

    def kept(self, name):
        found = [[(r['day'], r['rack']) for r in json.loads((f / name).read_text(encoding='utf-8'))['records']] for f in (self.data, self.sync)]
        self.assertEqual(*found)
        return found[0]

    def test_every_field_is_kept_in_both_places(self):
        self.assertEqual(sao.save_rows(self.data, [self.row('2026-12-21')]), (1, None))
        for folder in (self.data, self.sync):
            self.assertEqual(json.loads((folder / sao.BACKUP_NAME).read_text(encoding='utf-8'))['records'], [self.row('2026-12-21')])

    def test_lost_store_does_not_shrink_the_copies_and_can_be_restored(self):
        sao.save_rows(self.data, [self.row('2026-12-21'), self.row('2026-12-21', 307)])
        (self.data / sao.DB_NAME).unlink()
        (self.data / sao.BACKUP_NAME).unlink()            # PCの控えも無くなり、同期フォルダだけに残っている
        (self.data / sao.EXPORT_NAME).unlink()
        saved, note = sao.save_rows(self.data, [self.row('2026-12-22')])
        self.assertEqual(saved, 1)
        self.assertIn('2台分', note)
        self.assertEqual(len(json.loads((self.sync / sao.BACKUP_NAME).read_text(encoding='utf-8'))['records']), 2)
        self.assertEqual(len(json.loads((self.sync / sao.EXPORT_NAME).read_text(encoding='utf-8'))['records']), 2)
        self.assertEqual(sao.restore(self.data), (2, None))
        both = [('2026-12-21', 306), ('2026-12-21', 307), ('2026-12-22', 306)]
        self.assertEqual([self.kept(sao.BACKUP_NAME), self.kept(sao.EXPORT_NAME)], [both, both])
        self.assertEqual(sao.restore(self.data), (0, None))

    def test_first_run_after_the_update_checks_the_old_export(self):
        sao.save_rows(self.data, [self.row('2026-12-21')])
        for path in (self.data / sao.DB_NAME, self.data / sao.BACKUP_NAME, self.sync / sao.BACKUP_NAME):
            path.unlink()
        self.assertIn('1台分', sao.save_rows(self.data, [self.row('2026-12-22')])[1])
        self.assertEqual(self.kept(sao.EXPORT_NAME), [('2026-12-21', 306)])

    def test_unreadable_copy_is_left_alone_and_broken_store_is_reported(self):
        sao.save_rows(self.data, [self.row('2026-12-21')])
        (self.sync / sao.BACKUP_NAME).write_text('{', encoding='utf-8')
        saved, note = sao.save_rows(self.data, [self.row('2026-12-22')])
        self.assertEqual(saved, 1)
        self.assertIn('書けませんでした', note)
        self.assertEqual((self.sync / sao.BACKUP_NAME).read_text(encoding='utf-8'), '{')
        (self.data / sao.DB_NAME).write_bytes(b'broken' * 1000)
        with self.assertRaisesRegex(ValueError, '保存できませんでした'):
            sao.save_rows(self.data, [self.row('2026-12-22')])

    def test_broken_calendar_file_is_rebuilt_from_the_readable_backup(self):
        # 2026-12-23：共有カレンダー用だけが壊れても、控えが読めれば作り直す（前はずっと書けなかった）。
        for folder in (self.data, self.sync):
            sao.save_rows(self.data, [self.row('2026-12-21')])
            (folder / sao.EXPORT_NAME).write_text('{', encoding='utf-8')
            self.assertEqual(sao.save_rows(self.data, [self.row('2026-12-22')])[1], None)
            both = [('2026-12-21', 306), ('2026-12-22', 306)]
            self.assertEqual([self.kept(sao.BACKUP_NAME), self.kept(sao.EXPORT_NAME)], [both, both])

    def test_broken_copy_names_the_file_and_nothing_is_overwritten(self):
        sao.save_rows(self.data, [self.row('2026-12-21')])
        (self.sync / sao.BACKUP_NAME).write_text('{', encoding='utf-8')
        before = {f / n: (f / n).read_bytes() for f in (self.data, self.sync) for n in (sao.BACKUP_NAME, sao.EXPORT_NAME)}
        note = sao.save_rows(self.data, [self.row('2026-12-22')])[1]
        self.assertIn(f'同期フォルダの {sao.BACKUP_NAME}', note)
        self.assertIn('名前を変えて', note)
        self.assertNotIn('次の保存で書き直します', note)
        self.assertEqual({path: path.read_bytes() for path in before}, before)
        # 案内どおりに名前を変えれば、次の取り込みで作り直る。
        (self.sync / sao.BACKUP_NAME).rename(self.sync / 'old.json')
        self.assertIsNone(sao.save_rows(self.data, [self.row('2026-12-22', 307)])[1])
        self.assertEqual(len(self.kept(sao.BACKUP_NAME)), 3)

    def test_broken_calendar_file_without_any_backup_is_left_alone(self):
        (self.sync / sao.EXPORT_NAME).write_text('{', encoding='utf-8')
        self.assertIn(sao.EXPORT_NAME, sao.save_rows(self.data, [self.row('2026-12-22')])[1])
        self.assertEqual((self.sync / sao.EXPORT_NAME).read_text(encoding='utf-8'), '{')

    def test_two_windows_saving_together_do_not_report_a_loss(self):
        notes = []
        threads = [threading.Thread(target=lambda r=r: notes.append(sao.save_rows(self.data, [self.row('2026-12-21', r)])[1]))
                   for r in range(300, 312)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(notes, [None] * 12)
        self.assertEqual(len(self.kept(sao.BACKUP_NAME)), 12)


class SessionTest(unittest.TestCase):
    def test_button_waits_for_slots_and_only_final_days_are_taken(self):
        from daidata_session import Session
        with tempfile.TemporaryDirectory() as tmp:
            session = Session(tmp, Log(), now=lambda: datetime(2026, 12, 22, 20, tzinfo=JST))
            site = Site(['2026-12-21', '2026-12-22'])
            session._day_hist = {'2026-12-21': 1, '2026-12-22': 0}
            session._enabled = True
            session.start_sao()
            self.assertFalse(session._sao_due())
            session._enabled = False
            self.assertTrue(session.start_sao()['busy'])
            self.assertTrue(session._sao_due())
            text = session._run_sao(site.open, wait=lambda s: None)
            self.assertEqual(text, 'SAO：12/21 4台を保存しました。')   # 営業中の12/22は取らない
            self.assertEqual(session.sao_state(), {'busy': False, 'status': text})
            self.assertIsNone(session._run_sao(site.open, wait=lambda s: None))
            self.assertIn('取り込み済み', session.sao_state()['status'])

    def test_unreadable_store_is_not_reported_as_already_taken(self):
        from daidata_session import Session
        with tempfile.TemporaryDirectory() as tmp:
            log = Log()
            session = Session(tmp, log, now=lambda: datetime(2026, 12, 23, 1, tzinfo=JST))
            session._day_hist = {'2026-12-21': 1, '2026-12-22': 0}
            (Path(tmp) / sao.DB_NAME).write_bytes(b'broken' * 1000)
            text = session._run_sao(Site(['2026-12-21', '2026-12-22']).open, wait=lambda s: None)
            self.assertEqual(session.sao_state(), {'busy': False, 'status': text})
            self.assertIn('取り込んでいません', text)
            self.assertNotIn('取り込み済み', text)
            self.assertIn('sao_failed', [kind for kind, _ in log.lines])


class ReaderTest(unittest.TestCase):
    def reader(self, answers, seconds=5):
        class Window:
            def evaluate_js(self, code):
                if '__databaseSaoOld = true' in code:
                    return True
                return answers.pop(0) if answers else None

        class Closed:
            def wait(self, _):
                return False
        visited = []
        return daidata_sao.page_reader(Window(), visited.append, Closed(), seconds=seconds, script=''), visited

    def test_waits_until_every_graph_is_ready(self):
        half = json.dumps({'path': '/101200/unit_list', 'items': [{}], 'ready': False})
        full = json.dumps({'path': '/101200/unit_list', 'items': [{}], 'ready': True})
        open_page, visited = self.reader([None, half, full])
        self.assertTrue(open_page('u')['ready'])
        self.assertEqual(visited, ['u'])

    def test_agreement_page_and_empty_page_stop(self):
        open_page, _ = self.reader([json.dumps({'path': '/101200/accept', 'items': [], 'ready': False})])
        with self.assertRaisesRegex(daidata_sao.SaoError, '利用規約'):
            open_page('u')
        open_page, _ = self.reader([], seconds=0)
        with self.assertRaisesRegex(daidata_sao.SaoError, '読み取れません'):
            open_page('u')

    def test_closing_the_window_ends_it(self):
        closed = threading.Event()
        closed.set()

        class Window:
            def evaluate_js(self, code):
                return None
        with self.assertRaisesRegex(daidata_sao.SaoError, '窓が閉じた'):
            daidata_sao.page_reader(Window(), lambda url: None, closed, script='')('u')


if __name__ == '__main__':
    unittest.main()
