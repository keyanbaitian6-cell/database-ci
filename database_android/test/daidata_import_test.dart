import 'dart:convert';
import 'dart:io';

import 'package:database_android/capture_health.dart';
import 'package:database_android/pscube_store.dart';
import 'package:database_android/viewer_data.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

Map<String, dynamic> fixture() =>
    jsonDecode(File('test/fixtures/daidata_backup.json').readAsStringSync())
        as Map<String, dynamic>;

void main() {
  test('台データオンラインのMY・グラフ・未知ART・差枚・出典が閲覧用の変換で保持される', () {
    final data = ViewerData.parse(jsonEncode(fixture()));
    expect(data.records.length, 2);
    final row = data.records.first;
    expect(row.my, 900);
    expect(row.extra['at_art'], isNull);
    expect(row.netMedals, isNull);
    expect(row.extra['source_site'], 'daidata');
    expect(row.graph, isNotNull);
    expect(row.extra['source_day_label'], '2026-12-21');
    expect((row.extra['source_graph'] as Map)['format'], 'daidata-svg-v1');
    expect(netCaptureLabel(fixture()['records'][0] as Map), '出典に差枚なし');

    final missing = fixture();
    missing['records'][1]['my'] = null;
    expect(ViewerData.parse(jsonEncode(missing)).records[1].my, isNull);
  });

  test('グラフから求めた推定差枚は、本当の差枚と分けて保存・表示する', () async {
    final value = fixture();
    const estimate = {
      'value': -767,
      'sure': true,
      'method': 'daidata-graph-v1',
    };
    value['records'][0]['net_estimate'] = estimate;
    final row = ViewerData.parse(jsonEncode(value)).records.first;
    expect(row.netMedals, isNull);
    expect(row.pscubeNetEstimate, isNotNull);
    expect(row.netValue, -767);
    expect(netCaptureLabel(value['records'][0] as Map), '出典に差枚なし（推定あり）');
  });

  test('別日・別店舗・架空の差枚・推定差枚・URL重複や不正タブを拒否する', () {
    final goodUrl = fixture()['records'][0]['source_url'] as String;
    for (final patch in <Map<String, dynamic>>[
      {'source_day_label': '2026-12-20'},
      {'rate': '5'},
      {'net_medals': 0},
      {
        'net_estimate': {'value': 100, 'sure': true, 'method': 'anaslo-graph-v1'},
      },
      {
        'net_estimate': {'value': 100, 'sure': true, 'method': 'site777-axis-pixels-v2'},
      },
      {
        'net_estimate': {'value': 100, 'sure': 1, 'method': 'daidata-graph-v1'},
      },
      {'my': '900'},
      {'source_captured_at': '2027-01-10T00:00:00+09:00'},
      {'source_url': goodUrl.replaceFirst('tab=graph', 'tab=list')},
      {'source_url': '$goodUrl&hist_num=2'},
      {'source_url': goodUrl.replaceFirst('/101200/', '/999999/')},
      {
        'source_graph': {
          'format': 'daidata-svg-v1',
          'width': 260,
          'height': 400,
          'svg_sha256': List.filled(64, 'a').join(),
        },
      },
    ]) {
      final data = fixture();
      (data['records'] as List).first.addAll(patch);
      expect(() => ViewerData.parse(jsonEncode(data)), throwsFormatException);
    }
  });

  test('SVGを解析できないときは理由付きの不明として読み込む', () {
    final data = fixture();
    final row = (data['records'] as List).first;
    row['graph'] = null;
    row['source_graph']['error'] = 'curve_unknown';
    expect(ViewerData.parse(jsonEncode(data)).records.first.graph, isNull);
    row['source_graph'].remove('error');
    expect(() => ViewerData.parse(jsonEncode(data)), throwsFormatException);
  });

  test('Android保存：アナスロ置換・確定前後更新・簡略曲線保護・正規優先', () async {
    sqfliteFfiInit();
    final directory = await Directory.systemTemp.createTemp('daidata-import-');
    final store = await PscubeStore.open(
      path: '${directory.path}/test.sqlite3',
      factory: databaseFactoryFfi,
    );
    try {
      // アナスロの別表記記録
      await store.importBackup(
        jsonEncode({
          'format': 'pscube-viewer',
          'version': 1,
          'machines': [
            {
              'store': 'c740601',
              'rate': '20',
              'machine': 'アナスロ別表記',
              'expected_count': null,
              'machine_type': null,
              'url': null,
              'source_site': 'anaslo',
            },
          ],
          'records': [
            {
              'store': 'c740601',
              'rate': '20',
              'machine': 'アナスロ別表記',
              'rack': 101,
              'day': '2026-12-21',
              'games': 1000,
              'bb': 1,
              'rb': 1,
              'at_art': 0,
              'my': null,
              'detail_url': null,
              'observed_at': null,
              'graph': null,
              'net_medals': null,
              'source_site': 'anaslo',
              'source_url': 'https://ana-slo.com/2026-12-21-p-stationii-data/',
              'source_sha256': List.filled(64, 'a').join(),
              'source_machine': 'アナスロ別表記',
            },
          ],
        }),
      );

      // 確定前（23:20）の daidata がアナスロを置換
      final early = fixture();
      for (final r in early['records'] as List) {
        r['source_captured_at'] = '2026-12-21T23:20:00+09:00';
      }
      early['records'][0]['games'] = 2500;
      await store.importBackup(jsonEncode(early));

      // 確定後（23:35）の daidata（簡略曲線）が確定前を更新しつつ詳細点列を保持
      final finalized = fixture();
      for (final r in finalized['records'] as List) {
        r['source_captured_at'] = '2026-12-21T23:35:00+09:00';
        r['source_sha256'] = List.filled(64, 'b').join();
      }
      finalized['records'][0]['games'] = 3500;
      finalized['records'][0]['graph'] = {
        'kind': 'daily',
        'zero_y': 190.0,
        'points': [
          [0.0, 190.0],
          [370.0, 145.0],
        ],
      };
      await store.importBackup(jsonEncode(finalized));

      // 確定後のさらに新しい daidata は無視
      final later = fixture();
      for (final r in later['records'] as List) {
        r['source_captured_at'] = '2026-12-22T09:00:00+09:00';
      }
      later['records'][0]['games'] = 4200;
      await store.importBackup(jsonEncode(later));

      final file = await store.exportViewer(path: '${directory.path}/out.json');
      final rows = jsonDecode(await file.readAsString())['records'] as List;
      expect(rows.length, 2);
      final r101 = rows.firstWhere((r) => r['rack'] == 101) as Map;
      expect(r101['source_site'], 'daidata');
      expect(r101['games'], 3500);
      expect((r101['graph']['points'] as List).length, 4);

      // 正規記録（別表記）が daidata を置き換え、再復元でも戻らない
      final native = {
        'format': 'pscube-viewer',
        'version': 1,
        'machines': [
          {
            'store': 'c740601',
            'rate': '20',
            'machine': '正規ジャグラー3',
            'expected_count': 2,
            'machine_type': null,
            'url':
                'https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c740601/cgi-bin/nc-v05-011.php?cd_ps=2&bai=20',
          },
        ],
        'records': [
          {
            'store': 'c740601',
            'rate': '20',
            'machine': '正規ジャグラー3',
            'rack': 101,
            'day': '2026-12-21',
            'games': 3600,
            'bb': 12,
            'rb': 9,
            'at_art': 0,
            'my': 1300,
            'net_medals': 450,
            'observed_at': '2026-12-21T23:50:00+09:00',
            'detail_url':
                'https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c740601/cgi-bin/nc-v06-001.php?cd_dai=101#20261221',
            'graph': null,
          },
        ],
      };
      await store.importBackup(jsonEncode(native));
      await store.importBackup(jsonEncode(finalized));
      final afterNative = await store.exportViewer(
        path: '${directory.path}/out2.json',
      );
      final rows2 =
          (jsonDecode(await afterNative.readAsString())['records'] as List)
              .where((r) => r['rack'] == 101)
              .toList();
      expect(rows2.length, 1);
      expect(rows2.first['source_site'], isNull);
      expect(rows2.first['net_medals'], 450);
    } finally {
      await store.close();
      await directory.delete(recursive: true);
    }
  });
}
