"""店舗別・イベント別の注目候補（database/event_candidates.py）の単体試験。"""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core  # noqa: E402
import event_candidates as ec  # noqa: E402

HALF_KANA_RE = re.compile(r'[｡-ﾟ]')


def _meruhen_row(store, day, rack, machine, games=3500, bb=12, rb=10, net=500):
    return {
        'store': store,
        'day': day,
        'rack': rack,
        'machine': machine,
        'games': games,
        'bb': bb,
        'rb': rb,
        'jo_net': net,
    }


def _pscube_row(day, rack, machine, games=4000, bb=15, rb=12, net=600):
    return {
        'store': ec.PSTATION_STORE,
        'day': day,
        'rack': rack,
        'machine': machine,
        'games': games,
        'bb': bb,
        'rb': rb,
        'net_medals': net,
    }


class TestEventCandidates(unittest.TestCase):
    def test_pscube_physical_adjacent_handles_4_and_9_gaps(self):
        self.assertTrue(ec.is_pscube_physical_adjacent(1232, 1233))
        self.assertTrue(ec.is_pscube_physical_adjacent(1233, 1235))  # 1234 欠番
        self.assertTrue(ec.is_pscube_physical_adjacent(1168, 1170))  # 1169 欠番
        self.assertFalse(ec.is_pscube_physical_adjacent(1233, 1236))  # 1235 が間にあり島区切り
        self.assertFalse(ec.is_pscube_physical_adjacent(1235, 1237))  # 1236 が間にあり島区切り
        self.assertFalse(ec.is_pscube_physical_adjacent(1235, 1235))

    def test_pstation_seiretsu_three_racks_and_cross_machine_rules(self):
        # 1233, 1235, 1236: 設置ちょうど3台 AT（1236は500G未満の控えのみ）
        # 1168(L北斗), 1170(L北斗), 1171(Lからくり): AT機種跨ぎの物理3連番
        # 1301(ﾏｲｼﾞｬｸﾞﾗｰV), 1302(ﾏｲｼﾞｬｸﾞﾗｰV), 1303(ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3): ジャグ機種跨ぎ → 禁止されること
        rows = [
            _pscube_row('2026-12-02', 1233, 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF', 4200, 10, 5, -900),
            _pscube_row('2026-12-02', 1235, 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF', 3800, 8, 4, -600),
            _pscube_row('2026-12-02', 1168, 'L北斗の拳', 5000, 20, 0, 1200),
            _pscube_row('2026-12-02', 1170, 'L北斗の拳', 4500, 18, 0, 800),
            _pscube_row('2026-12-02', 1171, 'Lからくりサーカス', 4800, 15, 0, -300),
            _pscube_row('2026-12-02', 1301, 'ﾏｲｼﾞｬｸﾞﾗｰV', 6000, 24, 20, 1000),
            _pscube_row('2026-12-02', 1302, 'ﾏｲｼﾞｬｸﾞﾗｰV', 5500, 20, 18, 600),
            _pscube_row('2026-12-02', 1303, 'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3', 5200, 18, 17, 400),
            _pscube_row('2026-12-02', 1305, 'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3', 4800, 16, 15, 200),
            _pscube_row('2026-12-02', 1306, 'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3', 4600, 15, 14, 100),
        ]
        low = {'2026-12-02': {'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF': [1236]}}
        dl = {
            'format': 'daily-learning',
            'version': 1,
            'days': [{
                'target': '2026-12-03',
                'groups': [
                    {
                        'store': ec.PSTATION_STORE,
                        'name': 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF',
                        'active': 'learned',
                        'selected': [[ec.PSTATION_STORE, '20', 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF', 1233],
                                     [ec.PSTATION_STORE, '20', 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF', 1235]],
                        'learned': [[ec.PSTATION_STORE, '20', 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF', 1233],
                                    [ec.PSTATION_STORE, '20', 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF', 1235]],
                        'current': [[ec.PSTATION_STORE, '20', 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF', 1233]],
                    },
                    {
                        'store': ec.PSTATION_STORE,
                        'name': 'L北斗の拳',
                        'active': 'learned',
                        'selected': [[ec.PSTATION_STORE, '20', 'L北斗の拳', 1168],
                                     [ec.PSTATION_STORE, '20', 'L北斗の拳', 1170]],
                        'learned': [[ec.PSTATION_STORE, '20', 'L北斗の拳', 1168],
                                    [ec.PSTATION_STORE, '20', 'L北斗の拳', 1170]],
                        'current': [[ec.PSTATION_STORE, '20', 'L北斗の拳', 1168]],
                    },
                    {
                        'store': ec.PSTATION_STORE,
                        'name': 'Lからくりサーカス',
                        'active': 'learned',
                        'selected': [[ec.PSTATION_STORE, '20', 'Lからくりサーカス', 1171]],
                        'learned': [[ec.PSTATION_STORE, '20', 'Lからくりサーカス', 1171]],
                        'current': [],
                    },
                    {
                        'store': ec.PSTATION_STORE,
                        'name': 'ﾏｲｼﾞｬｸﾞﾗｰV',
                        'active': 'learned',
                        'selected': [[ec.PSTATION_STORE, '20', 'ﾏｲｼﾞｬｸﾞﾗｰV', 1301],
                                     [ec.PSTATION_STORE, '20', 'ﾏｲｼﾞｬｸﾞﾗｰV', 1302]],
                        'learned': [[ec.PSTATION_STORE, '20', 'ﾏｲｼﾞｬｸﾞﾗｰV', 1301],
                                    [ec.PSTATION_STORE, '20', 'ﾏｲｼﾞｬｸﾞﾗｰV', 1302]],
                        'current': [],
                    },
                    {
                        'store': ec.PSTATION_STORE,
                        'name': 'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3',
                        'active': 'learned',
                        'selected': [[ec.PSTATION_STORE, '20', 'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3', 1303],
                                     [ec.PSTATION_STORE, '20', 'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3', 1305]],
                        'learned': [[ec.PSTATION_STORE, '20', 'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3', 1303],
                                    [ec.PSTATION_STORE, '20', 'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3', 1305]],
                        'current': [],
                    },
                ],
            }],
        }
        source = {
            'rows': rows,
            'events': {(ec.PSTATION_STORE, '2026-12-03'): {'name': '整列ドリラー取材'}},
            'history_weeks': {},
            'low_racks_by_day': low,
            'daily_doc': dl,
        }
        doc = ec.build_document(source, now=datetime(2026, 12, 3, 1, 0, tzinfo=ec.JST), target_days=['2026-12-03'])
        self.assertEqual(len(doc['days']), 1)
        st = doc['days'][0]['stores'][0]
        self.assertEqual(st['store'], ec.PSTATION_STORE)
        # 半角カナが出力JSONに1文字も混入していないこと
        self.assertIsNone(HALF_KANA_RE.search(json.dumps(doc, ensure_ascii=False)))

        # 設置ちょうど3台機種に500G未満控え含む東京リベンジャーズ（1233,1235,1236）とゴージャグ3（1303,1305,1306）が入る
        sec3 = next(s for s in st['sections'] if '設置ちょうど3台' in s['title'])
        three_racks = [g['racks'] for g in sec3['groups']]
        self.assertIn([1233, 1235, 1236], three_racks)
        self.assertIn([1303, 1305, 1306], three_racks)

        # 3台並びクラスタ：AT機種跨ぎ [1168,1170,1171] と同一機種 [1233,1235,1236], [1303,1305,1306] は含まれ、
        # ジャグラー機種跨ぎ [1301,1302,1303]・[1302,1303,1305] は絶対に含まれない
        sec_cl = next(s for s in st['sections'] if '3台並び候補' in s['title'])
        cl_racks = [g['racks'] for g in sec_cl['groups']]
        self.assertIn([1168, 1170, 1171], cl_racks)
        self.assertIn([1233, 1235, 1236], cl_racks)
        self.assertIn([1303, 1305, 1306], cl_racks)
        self.assertNotIn([1301, 1302, 1303], cl_racks)
        self.assertNotIn([1302, 1303, 1305], cl_racks)

    def test_pstation_day5_day23_r3_and_caution_events(self):
        rows = [
            _pscube_row('2026-12-04', 1323, 'マイジャグラーV', 7000, 30, 28, 1800),
            _pscube_row('2026-12-04', 1310, 'ゴーゴージャグラー3', 6500, 25, 25, 1200),
            _pscube_row('2026-12-04', 1201, 'L北斗の拳', 5000, 20, 0, 1000),
            _pscube_row('2026-12-22', 1323, 'マイジャグラーV', 7000, 30, 28, 1800),
            _pscube_row('2026-12-22', 1310, 'ゴーゴージャグラー3', 6500, 25, 25, 1200),
            _pscube_row('2026-12-10', 1201, 'L北斗の拳', 5000, 20, 0, 1000),
            _pscube_row('2026-12-11', 1201, 'L北斗の拳', 5000, 20, 0, 1000),
        ]
        dl = {
            'format': 'daily-learning', 'version': 1,
            'days': [
                {'target': '2026-12-05', 'groups': [
                    {'store': ec.PSTATION_STORE, 'name': 'ゴーゴージャグラー3', 'active': 'learned',
                     'selected': [[ec.PSTATION_STORE, '20', 'ゴーゴージャグラー3', 1310]], 'learned': [], 'current': []},
                    {'store': ec.PSTATION_STORE, 'name': 'マイジャグラーV', 'active': 'learned',
                     'selected': [[ec.PSTATION_STORE, '20', 'マイジャグラーV', 1323]], 'learned': [], 'current': []},
                ]},
                {'target': '2026-12-11', 'groups': [
                    {'store': ec.PSTATION_STORE, 'name': 'L北斗の拳', 'active': 'learned',
                     'selected': [[ec.PSTATION_STORE, '20', 'L北斗の拳', 1201]], 'learned': [], 'current': []},
                ]},
            ],
        }
        source = {
            'rows': rows,
            'events': {
                (ec.PSTATION_STORE, '2026-12-11'): {'name': '北斗の拳取材'},
                (ec.PSTATION_STORE, '2026-12-12'): {'name': 'THE CENTER A'},
            },
            'history_weeks': {},
            'low_racks_by_day': {},
            'daily_doc': dl,
        }
        doc = ec.build_document(source, now=datetime(2026, 12, 23, 1, 0, tzinfo=ec.JST),
                                target_days=['2026-12-05', '2026-12-23', '2026-12-11', '2026-12-12'])
        by_day = {d['target']: d['stores'][0] for d in doc['days']}
        # 5のつく日：ゴーゴージャグラー3（1310）が先頭最優先
        racks5 = by_day['2026-12-05']['sections'][0]['racks']
        self.assertEqual(racks5[0]['rack'], 1310)
        self.assertIn('最優先', racks5[0]['tags'])
        # 23日：下2桁23のジャグラー（1323）が先頭
        racks23 = by_day['2026-12-23']['sections'][0]['racks']
        self.assertEqual(racks23[0]['rack'], 1323)
        self.assertIn('下2桁23', racks23[0]['tags'])
        # 機種名入り取材：L北斗の拳（1201）を抽出
        self.assertEqual(by_day['2026-12-11']['sections'][0]['racks'][0]['rack'], 1201)
        # 注意イベント：THE CENTER A は caution
        self.assertEqual(by_day['2026-12-12']['sections'][0]['tone'], 'caution')

    def test_nagamachi_variety_blocks_picks_traps_and_history_leak_prevention(self):
        # 2026-12-03（木）向け：今週は 11/30(月)〜12/02(水)
        # 501番(500番台A・BT)：前日3,500G・マイナス → 高稼働不発で注目
        # 635番(中央バラ)：週内未+3,000超＆前日+1,500枚 → 注目
        # 680番(奥スマスロ)：前日5,600G＆-1,800枚 → 警戒帯（注目候補に入れない）
        # 640番(中央バラ)：12/01 に履歴「優」が付いている → 今週優/良済表示
        # 12/03 当日の履歴「優」や12/03実データはリーク防止で無視されること
        rows = [
            # バラエティ判定のため、通常機種（4台）も1つ置く
            *[_meruhen_row('nagamachiminami', '2026-12-02', 700 + i, '通常4台機', 4000, 15, 10, 200) for i in range(4)],
            _meruhen_row('nagamachiminami', '2026-12-01', 640, 'バラ機種D', 4500, 20, 10, 3500),
            _meruhen_row('nagamachiminami', '2026-12-02', 501, 'ﾊﾞﾗAﾀｲﾌﾟ', 3500, 10, 14, -700),
            _meruhen_row('nagamachiminami', '2026-12-02', 635, 'バラ機種B', 4200, 18, 6, 1500),
            _meruhen_row('nagamachiminami', '2026-12-02', 680, 'バラ機種C', 5600, 10, 2, -1800),
            _meruhen_row('nagamachiminami', '2026-12-02', 640, 'バラ機種D', 3000, 12, 8, 1200),
            # 未来データ（target当日 12/03）：絶対に参照されないこと
            _meruhen_row('nagamachiminami', '2026-12-03', 635, 'バラ機種B', 8000, 40, 20, 9999),
        ]
        history_weeks = {
            'nagamachiminami': [{
                'type': 'バラエティ',
                'from': '2026-11-30',
                'to': '2026-12-06',
                'machines': [
                    # idx=1 (12/01) に '優'、idx=3 (12/03=当日) にバラ機種Bへ '優'（未来セルは無視されること）
                    {'name': 'バラ機種D', 'count': 1, 'record_name': 'バラ機種D', 'results': ['', '優', '', '', '', '', '']},
                    {'name': 'バラ機種B', 'count': 1, 'record_name': 'バラ機種B', 'results': ['', '', '', '優', '', '', '']},
                ],
            }],
        }
        source = {
            'rows': rows,
            'events': {('nagamachiminami', '2026-12-03'): {'name': 'バラエティ週'}},
            'history_weeks': history_weeks,
            'low_racks_by_day': {},
            'daily_doc': None,
        }
        doc = ec.build_document(source, now=datetime(2026, 12, 3, 1, 0, tzinfo=ec.JST), target_days=['2026-12-03'])
        st = doc['days'][0]['stores'][0]
        self.assertIsNone(HALF_KANA_RE.search(json.dumps(doc, ensure_ascii=False)))

        blk_sec = next(s for s in st['sections'] if '島ブロック別' in s['title'])
        self.assertEqual(len(blk_sec['metrics']), 3)
        pick_sec = next(s for s in st['sections'] if 'バラエティ注目候補' in s['title'])
        pick_racks = {r['rack']: r for r in pick_sec['racks']}
        self.assertIn(501, pick_racks)
        self.assertIn(635, pick_racks)
        # 635番は未来(12/03)の「優」を拾わず「週+3千未達」であること
        self.assertIn('週+3千未達', pick_racks[635]['detail'])
        # 680番（5,600G＆マイナス）は注目候補から除外され、警戒帯に入る
        self.assertNotIn(680, pick_racks)
        trap_sec = next(s for s in st['sections'] if '警戒帯' in s['title'])
        self.assertEqual([r['rack'] for r in trap_sec['racks']], [680])

    def test_saiwaichou_hana_day5_zorome_weekend_and_normal_day_hidden(self):
        rows = [
            _meruhen_row('saiwaichou', '2026-11-29', 601, 'ドラゴンハナハナ閃光', 6000, 25, 20, 1500),
            _meruhen_row('saiwaichou', '2026-11-29', 701, 'マイジャグラーV', 5500, 20, 18, 800),
            _meruhen_row('saiwaichou', '2026-12-01', 601, 'ドラゴンハナハナ閃光', 5000, 20, 15, 500),
            _meruhen_row('saiwaichou', '2026-12-01', 701, 'マイジャグラーV', 5000, 20, 18, 600),
            _meruhen_row('saiwaichou', '2026-12-04', 701, 'マイジャグラーV', 5500, 22, 19, 900),
            _meruhen_row('saiwaichou', '2026-12-11', 701, 'マイジャグラーV', 5500, 22, 19, 900),
        ]
        source = {
            'rows': rows,
            'events': {},
            'history_weeks': {},
            'low_racks_by_day': {},
            'daily_doc': None,
        }
        # 2026-11-30(月・30日華の日), 2026-12-02(水・通常平日→非表示!), 2026-12-05(土・5の日+土日), 2026-12-12(土・月日ゾロ目+土日)
        doc = ec.build_document(source, now=datetime(2026, 12, 12, 1, 0, tzinfo=ec.JST),
                                target_days=['2026-11-30', '2026-12-02', '2026-12-05', '2026-12-12'])
        by_day = {d['target']: d['stores'][0] for d in doc['days']}
        # 通常平日（12/02）は該当イベント無しで出力されない
        self.assertNotIn('2026-12-02', by_day)
        # 30日はハナハナピックアップ（601番）
        self.assertEqual(by_day['2026-11-30']['sections'][0]['racks'][0]['rack'], 601)
        # 5の日（12/05）と月日ゾロ目（12/12）はジャグラーピックアップ（701番）＋土日注意
        self.assertEqual(by_day['2026-12-05']['sections'][0]['racks'][0]['rack'], 701)
        self.assertTrue(any('土日' in s['title'] for s in by_day['2026-12-05']['sections']))
        self.assertEqual(by_day['2026-12-12']['sections'][0]['racks'][0]['rack'], 701)

    def test_end_to_end_run_writes_local_sync_and_history_without_touching_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir = root / 'data'
            sync_dir = root / 'sync'
            data_dir.mkdir()
            sync_dir.mkdir()
            core.save_settings(data_dir, sync_dir=str(sync_dir))

            # メルヘンDB作成
            mdb = sqlite3.connect(data_dir / 'database.sqlite3')
            mdb.execute('CREATE TABLE days (store TEXT, day TEXT, rack INT, payload TEXT)')
            mdb.execute('CREATE TABLE app_state (state_key TEXT PRIMARY KEY, value TEXT)')
            for i in range(4):
                r = _meruhen_row('nagamachiminami', '2026-12-03', 800 + i, 'Lテスト4台機', 4200, 18, 6, 900)
                mdb.execute('INSERT INTO days VALUES (?,?,?,?)', (r['store'], r['day'], r['rack'], json.dumps(r)))
            mdb.execute('INSERT INTO app_state VALUES (?,?)', ('date_events', json.dumps([])))
            mdb.commit()
            mdb.close()

            # 同期フォルダ側の共有イベントで翌日の「4台構成」を反映できること
            (sync_dir / 'database-events-shared.json').write_text(json.dumps({
                'format': 'database-events',
                'version': 1,
                'kind': 'meruhen',
                'events': [{
                    'store': 'nagamachiminami',
                    'day': '2026-12-04',
                    'name': '4台構成',
                    'updated_at': '2026-12-03T20:00:00+09:00',
                }],
            }, ensure_ascii=False), encoding='utf-8')

            res = ec.run(data_dir, sync=True, clock=lambda: datetime(2026, 12, 4, 0, 30, tzinfo=ec.JST))
            self.assertTrue(res['synced'])
            self.assertTrue((data_dir / ec.FILE_NAME).is_file())
            self.assertTrue((sync_dir / ec.FILE_NAME).is_file())
            # 同じ条件で2回実行しても履歴ログは重複追記しない
            ec.run(data_dir, sync=True, clock=lambda: datetime(2026, 12, 4, 0, 35, tzinfo=ec.JST))
            hist_lines = (data_dir / ec.HISTORY_DIR / ec.HISTORY_FILE).read_text(encoding='utf-8').splitlines()
            self.assertEqual(len(hist_lines), 1)
            # journal.sqlite3 を作ったり触ったりしていないこと
            self.assertFalse((data_dir / 'daily-learning' / 'journal.sqlite3').exists())


if __name__ == '__main__':
    unittest.main()
