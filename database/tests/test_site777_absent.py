"""サイトセブンで「データのない台」だった日の印（2026-12-07 利用者「PC・閲覧ページ・共有カレンダー」）。

2026-12-06 の P-STATION は 69台がサイトに数値の無い台で、台数が少ない日が「取り込み漏れ」か「サイトにデータが無い」かが
画面から分からなかった。覚え方・ログからの補い・書き出し・PC の保存データの画面の1行を確かめる。
"""
import json
from pathlib import Path
import re
import tempfile
import unittest

import site777_absent
from pscube_report import build_report
from test_pscube_local_report import seed


class AbsentDaysTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_remember_replaces_a_machine_and_drops_it_when_its_racks_have_data(self):
        self.assertTrue(site777_absent.remember(self.root, '2026-12-06', '120010', 'マイジャグラーV', [1325, 1323]))
        self.assertFalse(site777_absent.remember(self.root, '2026-12-06', '120010', 'マイジャグラーV', [1323, 1325]))
        self.assertTrue(site777_absent.remember(self.root, '2026-12-06', '119996', None, [1001]))
        self.assertEqual(site777_absent.summary(self.root), {'2026-12-06': {'machines': 2, 'racks': 3}})
        # 取り込み直しで数値が出た機種は外す（空の一覧）。日の機種が無くなれば日ごと消す。
        self.assertTrue(site777_absent.remember(self.root, '2026-12-06', '120010', 'マイジャグラーV', []))
        self.assertTrue(site777_absent.remember(self.root, '2026-12-06', '119996', None, []))
        self.assertEqual(site777_absent.summary(self.root), {})
        self.assertFalse(site777_absent.remember(self.root, '2026-12-07', '1', None, []))

    def test_broken_file_reads_as_empty(self):
        (self.root / site777_absent.FILE_NAME).write_text('{', encoding='utf-8')
        self.assertEqual(site777_absent.read(self.root), {})
        (self.root / site777_absent.FILE_NAME).write_text('{"x":{},"2026-12-06":{"1":{"racks":["a"]}}}', encoding='utf-8')
        self.assertEqual(site777_absent.read(self.root), {})

    def test_seed_from_log_takes_only_lines_read_after_the_day_was_final(self):
        logs = self.root / 'logs'
        logs.mkdir()
        line = lambda at, day, model, racks: json.dumps(
            {'at': at, 'kind': 'racks_without_data', 'day': day, 'model': model, 'machine': 'M' + model, 'racks': racks},
            ensure_ascii=False)
        (logs / 'site777-browser.log').write_text('\n'.join([
            line('2026-12-07T07:18:17', '2026-12-06', '120010', [1323, 1325]),
            line('2026-12-07T07:19:00', '2026-12-06', '120096', [1368]),
            line('2026-12-07T21:00:00', '2026-12-07', '120010', [1323]),  # 確定前（その日の23:30より前）
            '{"at": "2026-12-07T07:20:00", "kind": "table_read"}',
            'broken line {',
        ]) + '\n', encoding='utf-8')
        self.assertEqual(site777_absent.seed_from_log(self.root), 2)
        self.assertEqual(site777_absent.summary(self.root), {'2026-12-06': {'machines': 2, 'racks': 3}})
        self.assertEqual(site777_absent.seed_from_log(self.root), 0, '覚えている機種は変えない')

    def test_export_has_only_counts_per_day(self):
        site777_absent.remember(self.root, '2026-12-06', '120010', 'マイジャグラーV', [1323, 1325])
        path = site777_absent.write_export(self.root)
        self.assertEqual(path.name, 'pscube-absent-days.json')
        doc = json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual(doc, {'format': 'pscube-absent-days', 'version': 1, 'store': 'pscube:c740601:20',
                               'days': [{'day': '2026-12-06', 'machines': 1, 'racks': 2}]})
        self.assertNotIn('マイジャグラー', path.read_text(encoding='utf-8'), '機種名・台番号は出さない')

    def test_pc_saved_data_page_shows_the_line_for_that_day(self):
        path = self.root / 'pscube.sqlite3'
        seed(path, external=False)
        site777_absent.remember(self.root, '2026-08-02', '120010', 'マイジャグラーV', [1323, 1325])
        text = build_report(path, self.root / 'reports', '2026-08-02').read_text(encoding='utf-8')
        data = json.loads(re.search(r'id="data">(.*?)</script>', text, re.S)[1])
        self.assertEqual(data['absent'], {'2026-08-02': 'サイトにデータが無い台：1機種・2台（取り込んでいません）'})
        self.assertIn('id="absent"', text)
        self.assertIn("(data.absent||{})[day.value]", text)


if __name__ == '__main__':
    unittest.main()
