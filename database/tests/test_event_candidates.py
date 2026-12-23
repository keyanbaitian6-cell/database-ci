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


def _write_meruhen_db(data_dir, rows, events=()):
    mdb = sqlite3.connect(data_dir / 'database.sqlite3')
    mdb.execute('CREATE TABLE IF NOT EXISTS days (store TEXT, day TEXT, rack INT, payload TEXT)')
    mdb.execute('CREATE TABLE IF NOT EXISTS app_state (state_key TEXT PRIMARY KEY, value TEXT)')
    mdb.execute('DELETE FROM days')
    for r in rows:
        mdb.execute('INSERT INTO days VALUES (?,?,?,?)', (r['store'], r['day'], r['rack'], json.dumps(r)))
    mdb.execute('INSERT OR REPLACE INTO app_state VALUES (?,?)', ('date_events', json.dumps(list(events))))
    mdb.commit()
    mdb.close()


def _event(store, day, name, at='2026-12-04T20:00:00+09:00'):
    return {'store': store, 'day': day, 'name': name, 'updated_at': at}


class TestEventCandidatesReview20261205(unittest.TestCase):
    """2026-12-05 レビュー①〜⑨の再発防止。"""

    def _four_rows(self, day, racks_a=8):
        rows = [_meruhen_row('nagamachiminami', day, 700 + i, 'マシンA', 3500) for i in range(racks_a)]
        rows += [_meruhen_row('nagamachiminami', day, 720 + i, 'マシンB', 3500) for i in range(4)]
        return rows

    def _machines(self, doc, store='nagamachiminami'):
        return {r['machine'] for d in doc['days'] for s in d['stores'] if s['store'] == store
                for sec in s['sections'] for r in sec['racks']}

    def test_capturing_store_keeps_previous_candidates_instead_of_partial_day(self):
        # ① メルヘンの取り込みが途中（12/5 は機種Aの4台だけ）でも、取り込み中なら前回の候補を残す。
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            ev = [_event('nagamachiminami', '2026-12-06', '4台構成')]
            _write_meruhen_db(data_dir, self._four_rows('2026-12-04'), ev)
            clock = lambda: datetime(2026, 12, 5, 23, 45, tzinfo=ec.JST)  # noqa: E731 - 対象日は12/6
            first = ec.run(data_dir, sync=False, clock=clock)
            self.assertEqual(self._machines(first['document']), {'マシンB'})
            partial = self._four_rows('2026-12-04') + self._four_rows('2026-12-05', racks_a=4)[:4]
            _write_meruhen_db(data_dir, partial, ev)
            kept = ec.run(data_dir, sync=False, clock=clock, skip_sources=('meruhen',))
            self.assertEqual(self._machines(kept['document']), {'マシンB'})
            self.assertEqual(kept['document']['days'][0]['input_day'], '2026-12-04')
            # 取り込み中でなければ途中の日で計算してしまう（skip を渡す理由）。
            naive = ec.run(data_dir, sync=False, clock=clock)
            self.assertIn('マシンA', self._machines(naive['document']))

    def test_app_passes_capturing_sources_and_retries_candidate_sync(self):
        # ①⑦ PCアプリが取り込み中の原本を渡し、候補だけの同期失敗もやり直すこと。
        text = (Path(__file__).resolve().parents[1] / 'app.py').read_text(encoding='utf-8')
        # 日次学習は店の単位で待つことがあるが、イベント別候補は原本の単位で待つ（2026-12-11 レビュー#3）
        self.assertIn('event_candidates.run(self.data_dir, sync=True, skip_sources=skip_as_sources(current_skip))', text)
        self.assertIn('capturing = skip_as_sources(open_sources())', text)
        self.assertIn('event_candidates.run(DATA_DIR, sync=True, skip_sources=capturing)', text)
        self.assertIn('event_candidates.needs_sync(DATA_DIR)', text)

    def test_history_keeps_later_version_with_same_key(self):
        # ② 同じ対象日・店・入力日・イベント名でも、中身の違う版は両方残す。
        with tempfile.TemporaryDirectory() as tmp:
            def doc(title, at):
                return {'days': [{'target': '2026-12-06', 'input_day': '2026-12-05', 'generated_at': at,
                                  'stores': [{'store': 'nagamachiminami', 'event_name': '4台構成',
                                              'sections': [{'title': title}]}]}]}
            self.assertEqual(ec._append_history(Path(tmp), doc('partial', 'a')), 1)
            self.assertEqual(ec._append_history(Path(tmp), doc('full', 'b')), 1)
            self.assertEqual(ec._append_history(Path(tmp), doc('full', 'c')), 0)
            lines = (Path(tmp) / ec.HISTORY_DIR / ec.HISTORY_FILE).read_text(encoding='utf-8').splitlines()
            self.assertEqual([json.loads(x)['sections'][0]['title'] for x in lines], ['partial', 'full'])
            self.assertTrue(all(json.loads(x)['content_hash'] for x in lines))

    def test_detail_names_the_input_day_when_it_is_not_the_day_before(self):
        # ④ 入力日が対象日の前日でないときは「前日」ではなく日付を書く。
        rows = [_meruhen_row('saiwaichou', '2026-12-03', 11, 'マイジャグラーV', 4000)]
        src = {'rows': rows, 'events': {}, 'history_weeks': {}, 'low_racks_by_day': {}, 'daily_doc': None}
        doc = ec.build_document(src, now=datetime(2026, 12, 4, 23, 40, tzinfo=ec.JST), target_days=['2026-12-05'])
        details = [r['detail'] for d in doc['days'] for s in d['stores'] for sec in s['sections'] for r in sec['racks']]
        self.assertTrue(details)
        self.assertTrue(all(x.startswith('12/3 4,000G') and '前日' not in x for x in details), details)
        doc2 = ec.build_document({**src, 'rows': [{**rows[0], 'day': '2026-12-04'}]},
                                 now=datetime(2026, 12, 4, 23, 40, tzinfo=ec.JST), target_days=['2026-12-05'])
        details2 = [r['detail'] for s in doc2['days'][0]['stores'] for sec in s['sections'] for r in sec['racks']]
        self.assertTrue(details2 and all(x.startswith('前日 ') for x in details2), details2)

    def test_output_always_fits_the_google_script_projection(self):
        # ⑤ 台番0や長すぎる文字があっても、外れた台だけを落として全体は公開できる形にする。
        rows = [_meruhen_row('saiwaichou', '2026-12-04', None, 'マイジャグラーV', 4000),
                _meruhen_row('saiwaichou', '2026-12-04', 11, 'マイジャグラーV' + 'ー' * 300, 4000)]
        src = {'rows': rows, 'events': {('saiwaichou', '2026-12-05'): {'name': 'x' * 500}},
               'history_weeks': {}, 'low_racks_by_day': {}, 'daily_doc': None}
        doc = ec.build_document(src, now=datetime(2026, 12, 4, 23, 40, tzinfo=ec.JST), target_days=['2026-12-05'])
        racks = [r for d in doc['days'] for s in d['stores'] for sec in s['sections'] for r in sec['racks']]
        self.assertEqual([r['rack'] for r in racks], [11])
        self.assertLessEqual(len(racks[0]['machine']), 160)
        self.assertLessEqual(len(doc['days'][0]['stores'][0]['event_name']), 200)
        bad = {'format': 'event-candidates', 'version': 1, 'updated_at': 'x', 'days': [{
            'target': '2026-12-05', 'input_day': '2026-12-04', 'generated_at': 'x', 'stores': [{
                'store': 'unknown', 'sections': [{'tone': 'info'}]}, {
                'store': 'saiwaichou', 'tags': [{'label': 'a', 'tone': 'bad'}], 'sections': [
                    {'tone': 'info', 'title': 't\x01', 'groups': [{'racks': [0, 3, 100000]}, {'racks': [0]}],
                     'metrics': [{'label': 'l', 'value': 'v', 'tone': 'odd'}]}]}]}]}
        out = ec.conform_document(bad)
        store = out['days'][0]['stores']
        self.assertEqual([s['store'] for s in store], ['saiwaichou'])
        sec = store[0]['sections'][0]
        self.assertEqual(store[0]['tags'], [])
        self.assertEqual(sec['title'], 't')
        self.assertEqual([g['racks'] for g in sec['groups']], [[3]])
        self.assertEqual(sec['metrics'][0]['tone'], 'neutral')

    def test_parallel_runs_do_not_duplicate_history(self):
        # ⑥ 手動の共有更新と日次学習のあとの書き出しが重なっても、履歴は1行。
        import threading
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            _write_meruhen_db(data_dir, self._four_rows('2026-12-04'),
                              [_event('nagamachiminami', '2026-12-05', '4台構成')])
            clock = lambda: datetime(2026, 12, 5, 0, 30, tzinfo=ec.JST)  # noqa: E731
            threads = [threading.Thread(target=ec.run, args=(data_dir,), kwargs={'sync': False, 'clock': clock})
                       for _ in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            lines = (data_dir / ec.HISTORY_DIR / ec.HISTORY_FILE).read_text(encoding='utf-8').splitlines()
            self.assertEqual(len(lines), 1)

    def test_sync_failure_is_remembered_and_retried(self):
        # ⑦ 同期フォルダが無い（切断中）なら印を残し、戻ったら sync_existing で書いて印を消す。
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir, sync_dir = root / 'data', root / 'sync'
            data_dir.mkdir()
            core.save_settings(data_dir, sync_dir=str(sync_dir))
            _write_meruhen_db(data_dir, self._four_rows('2026-12-04'),
                              [_event('nagamachiminami', '2026-12-05', '4台構成')])
            res = ec.run(data_dir, sync=True, clock=lambda: datetime(2026, 12, 5, 0, 30, tzinfo=ec.JST))
            self.assertFalse(res['synced'])
            self.assertTrue(ec.needs_sync(data_dir))
            sync_dir.mkdir()
            self.assertTrue(ec.sync_existing(data_dir))
            self.assertFalse(ec.needs_sync(data_dir))
            self.assertEqual((sync_dir / ec.FILE_NAME).read_text(encoding='utf-8'),
                             (data_dir / ec.FILE_NAME).read_text(encoding='utf-8'))
            # 同期できる状態で中身が同じなら、書き直さない。
            res2 = ec.run(data_dir, sync=True, clock=lambda: datetime(2026, 12, 5, 0, 40, tzinfo=ec.JST))
            self.assertTrue(res2['unchanged'])
            self.assertTrue(res2['synced'])

    def test_unchanged_content_is_not_rewritten_but_event_change_is(self):
        # ⑧ 時刻だけ違う同じ内容は書き直さない。イベント名が変わったら（候補が同じでも）書き直す。
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            rows = self._four_rows('2026-12-04')
            _write_meruhen_db(data_dir, rows, [_event('nagamachiminami', '2026-12-05', '4台構成')])
            first = ec.run(data_dir, sync=False, clock=lambda: datetime(2026, 12, 5, 0, 30, tzinfo=ec.JST))
            second = ec.run(data_dir, sync=False, clock=lambda: datetime(2026, 12, 5, 1, 30, tzinfo=ec.JST))
            self.assertTrue(second['unchanged'])
            self.assertEqual(second['document']['updated_at'], first['document']['updated_at'])
            _write_meruhen_db(data_dir, rows, [_event('nagamachiminami', '2026-12-05', '4台構成'),
                                               _event('saiwaichou', '2026-12-05', 'ただのお知らせ')])
            third = ec.run(data_dir, sync=False, clock=lambda: datetime(2026, 12, 5, 2, 30, tzinfo=ec.JST))
            self.assertFalse(third['unchanged'])
            self.assertNotEqual(third['document']['updated_at'], first['document']['updated_at'])

    def test_pscube_records_are_narrowed_by_day_in_sql(self):
        # ⑧ P’s CUBE の保存は日付で絞って読む（鍵の形が違う記録は従来どおり読む）。
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            pdb = sqlite3.connect(data_dir / 'pscube.sqlite3')
            pdb.execute('CREATE TABLE records (key TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            pdb.execute('CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
            for day, rack in (('2026-10-01', 1), ('2026-12-04', 2)):
                r = {'store': 'c740601', 'rate': '20', 'machine': 'm', 'rack': rack, 'day': day}
                key = json.dumps(['c740601', '20', 'm', rack, day], ensure_ascii=False, separators=(',', ':'))
                pdb.execute('INSERT INTO records VALUES (?,?)', (key, json.dumps(r)))
            odd = {'store': 'c740601', 'rate': '20', 'machine': 'm', 'rack': 3, 'day': '2026-12-03'}
            pdb.execute('INSERT INTO records VALUES (?,?)', ('odd-key', json.dumps(odd)))
            pdb.commit()
            pdb.close()
            rows = ec.load_source_data(data_dir, first_day='2026-11-01')['rows']
            self.assertEqual(sorted(r['rack'] for r in rows), [2, 3])

    def test_default_run_outputs_only_today_and_tomorrow_targets(self):
        # ⑨ 過去の対象日（後から作り直した候補）は出さない。
        rows = []
        for day in ('2026-11-29', '2026-11-30', '2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04'):
            rows += [_meruhen_row('saiwaichou', day, 11, 'マイジャグラーV', 4000)]
        src = {'rows': rows, 'events': {}, 'history_weeks': {}, 'low_racks_by_day': {}, 'daily_doc': None}
        doc = ec.build_document(src, now=datetime(2026, 12, 4, 23, 40, tzinfo=ec.JST))
        self.assertTrue(doc['days'])
        self.assertTrue(all(d['target'] in ('2026-12-05', '2026-12-06') for d in doc['days']))


class TestEventCandidatesUnification20261205(unittest.TestCase):
    """2026-12-05 レビュー⑩⑪の再発防止（イベント統合・正規化・店舗別入力日）。"""

    def test_norm_event_name_shared_vectors(self):
        # PC・閲覧ページ・共有カレンダーで一致させる共通ベクトル
        self.assertEqual(ec.norm_event_name('整列ドリラー取材＊'), ec.norm_event_name('整列ドリラー取材'))
        self.assertEqual(ec.norm_event_name(' ＊4大おススメ＊ '), ec.norm_event_name('4大オススメ'))
        self.assertEqual(ec.norm_event_name('RE evolution'), ec.norm_event_name('ｒｅ　ｅｖｏｌｕｔｉｏｎ'))
        self.assertEqual(ec.norm_event_name('ﾏｲｼﾞｬｸﾞﾗｰⅤ'), ec.norm_event_name('マイジャグラーV'))
        self.assertEqual(ec.norm_event_name('華の日＊'), '華ノ日')
        self.assertEqual(ec.norm_event_name('極＊'), '極')
        self.assertEqual(ec.norm_event_name('  ＊＊  '), '')
        self.assertEqual(ec.norm_event_name(None), '')
        # `+` は機種検索と異なり除去しない
        self.assertNotEqual(ec.norm_event_name('A+B'), ec.norm_event_name('AB'))

    def test_meruhen_event_merge_uses_core_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir, sync_dir = root / 'data', root / 'sync'
            data_dir.mkdir()
            sync_dir.mkdir()
            core.save_settings(data_dir, sync_dir=str(sync_dir))
            # DB側：通常イベント + 消去対象 + 時差なし不正タイムスタンプ
            _write_meruhen_db(data_dir, [], [
                _event('nagamachiminami', '2026-12-05', '4台構成', '2026-12-04T10:00:00+09:00'),
                _event('nagamachiminami', '2026-12-06', 'バラエティ週', '2026-12-04T10:00:00+09:00'),
                {'store': 'nagamachiminami', 'day': '2026-12-07', 'name': '時差なし', 'updated_at': '2026-12-04T10:00:00'},
                {'store': 'saiwaichou', 'day': '2026-12-08', 'name': '華の日'},
            ])
            # 共有側：
            # - 12/05 に時刻なし消去（無視されるべき）
            # - 12/06 に新しい時差あり消去（DB側を消すべき）
            # - 12/09 に時刻なし共有イベント（共有は updated_at 必須なので無視）
            # - 12/10 に新しい時差あり共有イベント（反映されるべき）
            (sync_dir / 'database-events-shared.json').write_text(json.dumps({
                'format': 'database-events', 'version': 1, 'kind': 'meruhen',
                'events': [
                    {'store': 'nagamachiminami', 'day': '2026-12-05', 'name': None},
                    {'store': 'nagamachiminami', 'day': '2026-12-06', 'name': None,
                     'updated_at': '2026-12-04T12:00:00+09:00'},
                    {'store': 'saiwaichou', 'day': '2026-12-09', 'name': '時刻なし共有'},
                    {'store': 'saiwaichou', 'day': '2026-12-10', 'name': '華の日',
                     'updated_at': '2026-12-04T12:00:00+09:00'},
                ],
            }, ensure_ascii=False), encoding='utf-8')
            events = ec.load_source_data(data_dir, sync_dir=sync_dir)['events']
            self.assertEqual(events[('nagamachiminami', '2026-12-05')]['name'], '4台構成')
            self.assertNotIn(('nagamachiminami', '2026-12-06'), events)
            self.assertEqual(events[('saiwaichou', '2026-12-08')]['name'], '華の日')
            self.assertNotIn(('saiwaichou', '2026-12-09'), events)
            self.assertEqual(events[('saiwaichou', '2026-12-10')]['name'], '華の日')
            # 時差なし updated_at は _parse_iso_time でも None
            self.assertIsNone(ec._parse_iso_time('2026-12-04T10:00:00'))
            self.assertIsNotNone(ec._parse_iso_time('2026-12-04T10:00:00+09:00'))

    def test_pscube_event_merge_reads_suffix_events_and_shared_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data_dir, sync_dir = root / 'data', root / 'sync'
            data_dir.mkdir()
            sync_dir.mkdir()
            core.save_settings(data_dir, sync_dir=str(sync_dir))
            pdb = sqlite3.connect(data_dir / 'pscube.sqlite3')
            try:
                pdb.execute('CREATE TABLE records (key TEXT PRIMARY KEY, payload TEXT NOT NULL)')
                pdb.execute('CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
                # suffix_events の実形式（enabled: True → 末尾イベ）と date_events の両方を置く
                pdb.execute('INSERT INTO state VALUES (?,?)', (
                    'suffix_events',
                    json.dumps([
                        {'store': 'c740601', 'rate': '20', 'day': '2026-12-05', 'enabled': True,
                         'updated_at': '2026-12-04T09:00:00+09:00'},
                        {'store': 'c740601', 'rate': '20', 'day': '2026-12-06', 'enabled': True,
                         'updated_at': '2026-12-04T09:00:00+09:00'},
                    ], ensure_ascii=False),
                ))
                pdb.execute('INSERT INTO state VALUES (?,?)', (
                    'date_events',
                    json.dumps([
                        {'store': 'c740601', 'rate': '20', 'day': '2026-12-06', 'name': '消される予定',
                         'updated_at': '2026-12-04T10:00:00+09:00'},
                    ], ensure_ascii=False),
                ))
                pdb.commit()
            finally:
                pdb.close()
            (sync_dir / 'pscube-events-shared.json').write_text(json.dumps({
                'format': 'pscube-events', 'version': 1,
                'events': [
                    {'store': 'c740601', 'rate': '20', 'day': '2026-12-06', 'name': None,
                     'updated_at': '2026-12-04T12:00:00+09:00'},
                    {'store': 'c740601', 'rate': '20', 'day': '2026-12-07', 'name': '時刻なし共有'},
                    {'store': 'c740601', 'rate': '20', 'day': '2026-12-08', 'name': 'RE evolution',
                     'updated_at': '2026-12-04T12:00:00+09:00'},
                ],
            }, ensure_ascii=False), encoding='utf-8')
            events = ec.load_source_data(data_dir, sync_dir=sync_dir)['events']
            self.assertEqual(events[(ec.PSTATION_STORE, '2026-12-05')]['name'], '末尾イベ')
            self.assertNotIn((ec.PSTATION_STORE, '2026-12-06'), events)
            self.assertNotIn((ec.PSTATION_STORE, '2026-12-07'), events)
            self.assertEqual(events[(ec.PSTATION_STORE, '2026-12-08')]['name'], 'RE evolution')

    def test_per_store_input_day_and_generated_at_separate_when_one_store_capturing(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            rows_m04 = (
                [_meruhen_row('nagamachiminami', '2026-12-04', 700 + i, 'マシンA', 3500) for i in range(8)]
                + [_meruhen_row('nagamachiminami', '2026-12-04', 720 + i, 'マシンB', 3500) for i in range(4)]
            )
            _write_meruhen_db(data_dir, rows_m04, [_event('nagamachiminami', '2026-12-06', '4台構成')])
            pdb = sqlite3.connect(data_dir / 'pscube.sqlite3')
            try:
                pdb.execute('CREATE TABLE records (key TEXT PRIMARY KEY, payload TEXT NOT NULL)')
                pdb.execute('CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT NOT NULL)')

                def put_ps(day, rack, machine):
                    r = {'store': 'c740601', 'rate': '20', 'machine': machine, 'rack': rack, 'day': day,
                         'games': 4000, 'bb': 14, 'rb': 12, 'net_medals': 500}
                    key = json.dumps(['c740601', '20', machine, rack, day], ensure_ascii=False, separators=(',', ':'))
                    pdb.execute('INSERT OR REPLACE INTO records VALUES (?,?)', (key, json.dumps(r)))

                for rack in (1233, 1235, 1236):
                    put_ps('2026-12-04', rack, 'Lテスト3台機')
                pdb.execute('INSERT INTO state VALUES (?,?)', ('date_events', json.dumps([
                    {'store': 'c740601', 'rate': '20', 'day': '2026-12-06', 'name': '整列ドリラー取材',
                     'updated_at': '2026-12-04T20:00:00+09:00'},
                ], ensure_ascii=False)))
                pdb.commit()

                t1 = datetime(2026, 12, 5, 23, 45, tzinfo=ec.JST)
                first = ec.run(data_dir, sync=False, clock=lambda: t1)
                day1 = next(d for d in first['document']['days'] if d['target'] == '2026-12-06')
                by1 = {s['store']: s for s in day1['stores']}
                self.assertEqual(by1['nagamachiminami']['input_day'], '2026-12-04')
                self.assertEqual(by1[ec.PSTATION_STORE]['input_day'], '2026-12-04')

                # メルヘンは取り込み途中（12/05を4台だけ）、P-STATIONは12/05まで完了
                rows_m05_partial = rows_m04 + [_meruhen_row('nagamachiminami', '2026-12-05', 700 + i, 'マシンA', 3500) for i in range(4)]
                _write_meruhen_db(data_dir, rows_m05_partial, [_event('nagamachiminami', '2026-12-06', '4台構成')])
                for rack in (1233, 1235, 1236):
                    put_ps('2026-12-05', rack, 'Lテスト3台機')
                pdb.commit()
            finally:
                pdb.close()

            t2 = datetime(2026, 12, 6, 0, 10, tzinfo=ec.JST)
            second = ec.run(data_dir, sync=False, clock=lambda: t2, skip_sources=('meruhen',))
            self.assertFalse(second['unchanged'])
            day2 = next(d for d in second['document']['days'] if d['target'] == '2026-12-06')
            by2 = {s['store']: s for s in day2['stores']}
            # 長町南は前回の 12/04・23:45 を保ち、P-STATION は 12/05・00:10 に進む
            self.assertEqual(by2['nagamachiminami']['input_day'], '2026-12-04')
            self.assertEqual(by2['nagamachiminami']['generated_at'], t1.isoformat(timespec='seconds'))
            self.assertEqual(by2[ec.PSTATION_STORE]['input_day'], '2026-12-05')
            self.assertEqual(by2[ec.PSTATION_STORE]['generated_at'], t2.isoformat(timespec='seconds'))
            # 日単位の後方互換 input_day も残る
            self.assertEqual(day2['input_day'], '2026-12-05')

            # 同じ条件で再実行しても時刻差だけで書き直さない
            t3 = datetime(2026, 12, 6, 0, 20, tzinfo=ec.JST)
            third = ec.run(data_dir, sync=False, clock=lambda: t3, skip_sources=('meruhen',))
            self.assertTrue(third['unchanged'])

    def test_trailing_asterisk_event_triggers_kiwami_hana_and_osusume(self):
        rows = [
            _pscube_row('2026-12-03', 1201, 'L北斗の拳', 4000, 14, 0, 500),
            _meruhen_row('saiwaichou', '2026-12-03', 601, 'ドラゴンハナハナ閃光', 5000, 20, 15, 1000),
            _meruhen_row('nagamachiminami', '2026-12-03', 701, 'マイジャグラーV', 5000, 20, 18, 900),
        ]
        src = {
            'rows': rows,
            'events': {
                (ec.PSTATION_STORE, '2026-12-04'): {'name': '極＊'},
                ('saiwaichou', '2026-12-04'): {'name': '華の日＊'},
                ('nagamachiminami', '2026-12-04'): {'name': '4大おススメ＊'},
            },
            'history_weeks': {},
            'low_racks_by_day': {},
            'daily_doc': None,
        }
        doc = ec.build_document(src, now=datetime(2026, 12, 4, 1, 0, tzinfo=ec.JST), target_days=['2026-12-04'])
        by_store = {s['store']: s for s in doc['days'][0]['stores']}
        self.assertEqual(by_store[ec.PSTATION_STORE]['sections'][0]['tone'], 'caution')
        self.assertEqual(by_store['saiwaichou']['sections'][0]['racks'][0]['rack'], 601)
        self.assertEqual(by_store['nagamachiminami']['sections'][0]['tone'], 'caution')

    def test_pstation_public_report_events_and_gas_projection(self):
        import shutil
        import subprocess
        base_racks = (
            (1168, 'L戦国乙女5', 5500, 18, 0, 1400),
            (1170, 'L東京喰種', 6000, 20, 0, 1800),
            (1171, 'L東京喰種', 5200, 15, 0, 900),
            (1201, 'ｽﾏｽﾛ北斗の拳', 5000, 18, 0, 1100),
            (1202, 'ｽﾏｽﾛ北斗の拳', 4800, 16, 0, 700),
            (1301, 'ﾏｲｼﾞｬｸﾞﾗｰV', 6500, 26, 22, 1300),
            (1302, 'ﾏｲｼﾞｬｸﾞﾗｰV', 6100, 24, 21, 900),
            (1303, 'ｼﾞｬｸﾞﾗｰｶﾞｰﾙｽﾞSS', 5000, 18, 16, 400),
        )
        rows = [
            _pscube_row(day, rk, m, g, bb, rb, net)
            for day in ('2026-12-10', '2026-12-15')
            for rk, m, g, bb, rb, net in base_racks
        ]
        dl = {
            'format': 'daily-learning', 'version': 1,
            'days': [
                {'target': d, 'groups': [
                    {'store': ec.PSTATION_STORE, 'name': 'L東京喰種', 'active': 'learned',
                     'selected': [[ec.PSTATION_STORE, '20', 'L東京喰種', 1170],
                                  [ec.PSTATION_STORE, '20', 'L東京喰種', 1171]],
                     'learned': [], 'current': []},
                    {'store': ec.PSTATION_STORE, 'name': 'ﾏｲｼﾞｬｸﾞﾗｰV', 'active': 'learned',
                     'selected': [[ec.PSTATION_STORE, '20', 'ﾏｲｼﾞｬｸﾞﾗｰV', 1301],
                                  [ec.PSTATION_STORE, '20', 'ﾏｲｼﾞｬｸﾞﾗｰV', 1302]],
                     'learned': [], 'current': []},
                ]}
                for d in ('2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-16', '2026-12-17', '2026-12-18')
            ],
        }
        source = {
            'rows': rows,
            'events': {
                (ec.PSTATION_STORE, '2026-12-11'): {'name': '天照大御神(マイジャグ全)'},
                (ec.PSTATION_STORE, '2026-12-12'): {'name': 'スロパチガール来店S'},
                (ec.PSTATION_STORE, '2026-12-13'): {'name': '終末への挑戦'},
                (ec.PSTATION_STORE, '2026-12-14'): {'name': '超 Re PLAY取材'},
                (ec.PSTATION_STORE, '2026-12-16'): {'name': 'ツキヌケ取材（北斗）'},
                (ec.PSTATION_STORE, '2026-12-17'): {'name': 'スロパチステーション来店取材(赤)'},
                (ec.PSTATION_STORE, '2026-12-18'): {'name': 'COME BACK取材'},
            },
            'history_weeks': {},
            'low_racks_by_day': {},
            'daily_doc': dl,
        }
        targets = ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-16', '2026-12-17', '2026-12-18']
        doc = ec.build_document(source, now=datetime(2026, 12, 16, 1, 0, tzinfo=ec.JST), target_days=targets)
        self.assertIsNone(HALF_KANA_RE.search(json.dumps(doc, ensure_ascii=False)))
        by_day = {d['target']: d['stores'][0] for d in doc['days']}

        # 12/11：機種名一致（マイジャグ）が先頭、大和の神は折りたたみで併記
        d11 = by_day['2026-12-11']
        self.assertIn('対象機種のピックアップ', d11['sections'][0]['title'])
        yamato_sec = next(s for s in d11['sections'] if '大和の神' in s['title'])
        self.assertTrue(yamato_sec['collapsed'])
        self.assertGreaterEqual(len(yamato_sec['groups']), 1)

        # 12/12：スロパチガール来店S → 物理3連番候補（AT機種跨ぎ可・ジャグ跨ぎ除外）、ジャグラーガールズへ誤爆しない
        d12 = by_day['2026-12-12']
        self.assertFalse(any('対象機種のピックアップ' in s['title'] for s in d12['sections']))
        girl_sec = next(s for s in d12['sections'] if 'スロパチガール来店S' in s['title'])
        girl_racks = [g['racks'] for g in girl_sec['groups']]
        self.assertIn([1168, 1170, 1171], girl_racks)
        self.assertNotIn([1301, 1302, 1303], girl_racks)

        # 12/13：終末への挑戦は caution
        self.assertEqual(by_day['2026-12-13']['sections'][0]['tone'], 'caution')
        # 12/14：超 Re PLAY取材
        self.assertIn('超RePlay取材', by_day['2026-12-14']['sections'][0]['title'])
        # 12/16：ツキヌケ取材（北斗）→ 機種名一致が先頭、ツキヌケは折りたたみ
        d16 = by_day['2026-12-16']
        self.assertIn('対象機種のピックアップ', d16['sections'][0]['title'])
        tsuki_sec = next(s for s in d16['sections'] if 'ツキヌケ取材' in s['title'])
        self.assertTrue(tsuki_sec['collapsed'])
        # 12/17：スロパチ来店取材(赤) → 候補集中グループあり（ガールには誤爆しない）
        d17 = by_day['2026-12-17']
        self.assertEqual(len(d17['sections']), 1)
        self.assertIn('スロパチ来店取材', d17['sections'][0]['title'])
        self.assertGreaterEqual(len(d17['sections'][0]['groups']), 1)
        # 12/18：COME BACK取材
        self.assertIn('COME BACK取材', by_day['2026-12-18']['sections'][0]['title'])

        # GAS 射影（event_candidates_projection.js）で上限・スキーマ違反が無いこと
        if shutil.which('node'):
            proj_js = Path(__file__).resolve().parents[2] / 'database_android' / 'tool' / 'event_candidates_projection.js'
            node_code = (
                f"const fs = require('fs'), vm = require('vm');"
                f"const ctx = {{}};"
                f"vm.runInNewContext(fs.readFileSync({json.dumps(str(proj_js))}, 'utf8'), ctx);"
                f"const raw = JSON.parse(fs.readFileSync(0, 'utf8'));"
                f"const out = ctx.projectEventCandidates(raw);"
                f"if (!out || out.days.length !== {len(targets)}) process.exit(2);"
            )
            proc = subprocess.run(
                ['node', '-e', node_code],
                input=json.dumps(doc, ensure_ascii=False),
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f'GAS射影失敗: stdout={proc.stdout} stderr={proc.stderr}')

    def test_site777_low_racks_model_code_resolves_from_same_day_source_and_never_displays_code(self):
        # 2026-12-13 点検④：サイトセブン実保存形式（日付-low.json = {"76543":[1236]}）を同日出典の mdc で対応付け、
        # 設置ちょうど3台に数え、機種コードを表示名にしない。対応不明・全台控えのみ・架空数値なしも検証する。
        import site777_absent
        import site777_session

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            # 1) 実保存経路 _remember_low で 2026-12-02-low.json を作成
            dummy_log = type('DummyLog', (), {'write': lambda self, *a, **kw: None})()
            sess = site777_session.Session(
                data_dir,
                dummy_log,
                now=lambda: datetime(2026, 12, 3, 0, 10, tzinfo=ec.JST),
            )
            sess._day = '2026-12-02'
            self.assertTrue(sess._remember_low('76543', [1236], datetime(2026, 12, 3, 0, 10, tzinfo=ec.JST)))
            # 同日の対応が不明な機種コード（全3台控えのみ）と、全欠測で site777-absent.json に名前がある機種
            self.assertTrue(sess._remember_low('99999', [1401, 1402, 1403], datetime(2026, 12, 3, 0, 10, tzinfo=ec.JST)))
            self.assertTrue(sess._remember_low('55555', [1501, 1502, 1503], datetime(2026, 12, 3, 0, 10, tzinfo=ec.JST)))
            site777_absent.remember(data_dir, '2026-12-02', '55555', 'L全欠測3台', [1501, 1502, 1503])

            # 2) pscube.sqlite3 に 1233・1235番（Lテスト、mdc=76543、各3500G）を保存
            pdb = sqlite3.connect(data_dir / 'pscube.sqlite3')
            try:
                pdb.execute('CREATE TABLE records (key TEXT PRIMARY KEY, payload TEXT NOT NULL)')
                pdb.execute('CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
                for rk, net in ((1233, 600), (1235, 400)):
                    payload = {
                        'store': 'c740601',
                        'rate': '20',
                        'machine': 'Lテスト',
                        'rack': rk,
                        'day': '2026-12-02',
                        'bb': 14,
                        'rb': 8,
                        'at_art': None,
                        'games': 3500,
                        'my': 1200,
                        'net_medals': None,
                        'net_estimate': {'value': net, 'sure': True, 'method': 'site777-axis-pixels-v2'},
                        'source_site': 'site777',
                        'source_url': 'https://m.site777.jp/f/D3300.do?pmc=04034001&urt=2000&mdc=76543&dtdd=0&pan=1',
                    }
                    key = json.dumps(['c740601', '20', 'Lテスト', rk, '2026-12-02'], ensure_ascii=False, separators=(',', ':'))
                    pdb.execute('INSERT INTO records VALUES (?,?)', (key, json.dumps(payload, ensure_ascii=False)))
                pdb.execute(
                    'INSERT INTO state VALUES (?,?)',
                    ('date_events', json.dumps([
                        {'store': 'c740601', 'rate': '20', 'day': '2026-12-03',
                         'name': '整列ドリラー取材', 'updated_at': '2026-12-02T21:00:00+09:00'},
                    ], ensure_ascii=False)),
                )
                pdb.commit()
            finally:
                pdb.close()

            source = ec.load_source_data(data_dir, first_day='2026-11-20')
            # 1236番に架空の行は作られていないこと
            self.assertEqual({r['rack'] for r in source['rows']}, {1233, 1235})

            doc = ec.build_document(
                source,
                now=datetime(2026, 12, 3, 1, 0, tzinfo=ec.JST),
                target_days=['2026-12-03'],
            )
            raw_text = json.dumps(doc, ensure_ascii=False)
            self.assertNotIn('76543', raw_text, '機種コード76543を表示名に出さない')
            self.assertNotIn('99999', raw_text, '対応不明コード99999を表示名に出さない')
            self.assertNotIn('55555', raw_text, '機種コード55555を表示名に出さない')
            self.assertNotIn('__unknown_model__', raw_text, '内部識別子を表示に出さない')
            self.assertIsNone(HALF_KANA_RE.search(raw_text))

            st = doc['days'][0]['stores'][0]
            sec3 = next(s for s in st['sections'] if '設置ちょうど3台' in s['title'])
            groups3 = {g['title']: g for g in sec3['groups']}
            self.assertIn('Lテスト', groups3, '1233・1235・1236の3台を同一機種として数える')
            self.assertEqual(groups3['Lテスト']['racks'], [1233, 1235, 1236])
            self.assertIn('+1,000枚', groups3['Lテスト']['detail'])
            # 全欠測の3台機種は site777-absent.json の名前で設置3台に入り、架空差枚（+0枚等）は作らない
            self.assertIn('L全欠測3台', groups3)
            self.assertEqual(groups3['L全欠測3台']['racks'], [1501, 1502, 1503])
            self.assertIn('同じ台番号の3日合計 差枚不明', groups3['L全欠測3台']['detail'])
            # 対応不明コード（99999）は設置3台へ誤出力しない
            self.assertFalse(any(g['racks'] == [1401, 1402, 1403] for g in sec3['groups']))

            # 3台並び候補：Lテスト単一機種（機種内・設置3台全台）として出て、架空の0Gで平均を下げない
            sec_cl = next(s for s in st['sections'] if '3台並び候補' in s['title'])
            cl = next(g for g in sec_cl['groups'] if g['racks'] == [1233, 1235, 1236])
            self.assertEqual(cl['machine'], 'Lテスト')
            self.assertIn('機種内', cl['tags'])
            self.assertNotIn('機種跨ぎ', cl['tags'])
            self.assertIn('設置3台全台', cl['tags'])
            self.assertIn('3,500G（記録2/3台）', cl['detail'])

    def test_site777_low_racks_unknown_code_adjacent_avoids_misassignment_and_hides_code(self):
        # 2026-12-13 点検④：1233・1235番が Lテスト（mdc=76543）、1236番が別コード88888（同日対応不明）のとき、
        # 1236番を Lテスト へ誤割り当てせず（設置2台のまま）、並び表示でも「88888」ではなく「機種未特定」にする。
        rows = [
            {
                **_pscube_row('2026-12-02', 1233, 'Lテスト', 3500, 14, 8, 600),
                'source_site': 'site777',
                'source_url': 'https://m.site777.jp/f/D3300.do?pmc=04034001&urt=2000&mdc=76543&dtdd=0&pan=1',
            },
            {
                **_pscube_row('2026-12-02', 1235, 'Lテスト', 3500, 12, 6, 400),
                'source_site': 'site777',
                'source_url': 'https://m.site777.jp/f/D3300.do?pmc=04034001&urt=2000&mdc=76543&dtdd=0&pan=1',
            },
        ]
        source = {
            'rows': rows,
            'events': {(ec.PSTATION_STORE, '2026-12-03'): {'name': '整列ドリラー取材', 'updated_at': '2026-12-02T21:00:00+09:00'}},
            'history_weeks': {},
            'low_racks_by_day': {'2026-12-02': {'88888': [1236]}},
            'daily_doc': None,
        }
        doc = ec.build_document(source, now=datetime(2026, 12, 3, 1, 0, tzinfo=ec.JST), target_days=['2026-12-03'])
        raw_text = json.dumps(doc, ensure_ascii=False)
        self.assertNotIn('88888', raw_text)
        self.assertNotIn('__unknown_model__', raw_text)
        st = doc['days'][0]['stores'][0]
        self.assertFalse(any('設置ちょうど3台' in s['title'] for s in st['sections']), '別コードを誤って3台機種にしない')
        sec_cl = next(s for s in st['sections'] if '3台並び候補' in s['title'])
        cl = next(g for g in sec_cl['groups'] if g['racks'] == [1233, 1235, 1236])
        self.assertEqual(cl['machine'], 'Lテスト ／ 機種未特定')
        self.assertIn('機種跨ぎ', cl['tags'])



class TestEventMachineMatchSegments20261217(unittest.TestCase):
    """2026-12-17：機種名入りイベントの機種抽出を、区切りごとのいちばん長い一致にした。"""

    NAGAMACHI = [
        'L 甲鉄城のカバネリ 海門決戦 XX', 'L/いざ番長/SB8', 'L/スマスロマギアレコード/RN', 'L/押忍番長番付/PA7',
        'L戦国コレクション6KS', 'L戦国乙女4S3', 'L戦国乙女5L8', 'L押忍!番長4 A3', 'Sパチスロ甲鉄城のカバネリZR',
        'S戦国恋姫FC', 'S押忍!番長ZERO PC1', 'L スマスロ化物語 KH', 'L スマスロ東京リベンジャーズ ZF',
        'LプリズムナナCC', 'L東京喰種CT', 'Sアイムジャグラー', 'L北斗 転生の章2',
    ]

    def test_four_machine_event_picks_only_the_named_machines(self):
        got = ec._extract_event_machine_matches('4大おススメ（カバネリ 戦国乙女5 マギアレコード 番長番付）', self.NAGAMACHI)
        self.assertEqual(got, ['L 甲鉄城のカバネリ 海門決戦 XX', 'L/スマスロマギアレコード/RN', 'L/押忍番長番付/PA7',
                               'L戦国乙女5L8', 'Sパチスロ甲鉄城のカバネリZR'])
        for wrong in ('L/いざ番長/SB8', 'L押忍!番長4 A3', 'S押忍!番長ZERO PC1', 'L戦国乙女4S3',
                      'L戦国コレクション6KS', 'S戦国恋姫FC'):
            self.assertNotIn(wrong, got, '「番長」「戦国」の短い一致で別の機種を拾わない')

    def test_full_width_spaces_split_the_machines_too(self):
        got = ec._extract_event_machine_matches('4大おススメ(東京喰種\u3000化物語\u3000プリズムナナ\u3000DMC)', self.NAGAMACHI)
        self.assertEqual(got, ['L スマスロ化物語 KH', 'LプリズムナナCC', 'L東京喰種CT'])
        self.assertNotIn('L スマスロ東京リベンジャーズ ZF', got, '「東京」の2字だけで東京リベンジャーズを拾わない')

    def test_single_machine_names_still_match(self):
        self.assertEqual(ec._extract_event_machine_matches('ツキヌケ取材（北斗）', self.NAGAMACHI), ['L北斗 転生の章2'])
        self.assertEqual(ec._extract_event_machine_matches('アイム全', self.NAGAMACHI), [])
        self.assertEqual(ec._extract_event_machine_matches('半列', self.NAGAMACHI), [])
        self.assertEqual(ec._extract_event_machine_matches('', self.NAGAMACHI), [])


if __name__ == '__main__':
    unittest.main()
