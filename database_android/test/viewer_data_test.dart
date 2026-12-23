import 'dart:convert';

import 'package:database_android/machine_sections.dart';
import 'package:database_android/models.dart';
import 'package:database_android/scoring.dart';
import 'package:database_android/viewer_data.dart';
import 'package:database_android/viewer_main.dart';
import 'package:flutter_test/flutter_test.dart';

Map<String, dynamic> raw(
  int rack, {
  String machine = 'テスト',
  int games = 3000,
}) => const SlotRecord(
  store: 'saiwaichou',
  day: '2026-09-25',
  machine: 'テスト',
  rack: 1,
  games: 3000,
  bb: 10,
  rb: 5,
).copyWith(rack: rack, machine: machine, games: games).toJson();

void main() {
  // 2026-12-23 点検の指摘20：Driveから台が0件の内容が届くと、端末に覚えていた台が全部消えていた。
  group('Driveから届いた台が0件', () {
    String text(String at, List<Object?> records, [Map<String, Object?>? more]) =>
        jsonEncode({
          'header': {'exported_at': at},
          'records': records,
          ...?more,
        });
    const before = '2026-12-21T00:00:00+09:00';
    const after = '2026-12-22T00:00:00+09:00';

    for (final (name, more) in <(String, Map<String, Object?>)>[
      ('一覧だけ', {}),
      ('日の一覧も空', {'history_days': <String>[]}),
      ('日の一覧はある', {
        'history_days': ['2026-09-25'],
      }),
    ]) {
      test('端末の台を残して知らせる：$name', () {
        final stored = text(before, [raw(1), raw(2)]);
        final merged = ViewerData.prepareMerge(stored, text(after, [], more));
        expect(merged.data.records.length, 2);
        expect(merged.text, stored);
        expect(merged.note, contains('0件だった'));
      });
    }

    test('0件の内容に付いてきたイベントは入る', () {
      final merged = ViewerData.prepareMerge(
        text(before, [raw(1)]),
        text(after, [], {
          'date_events': [
            {
              'store': 'saiwaichou',
              'day': '2026-12-22',
              'name': '取材',
              'updated_at': '2026-12-22T00:00:00+09:00',
            },
          ],
        }),
      );
      expect(merged.data.records.length, 1);
      expect(merged.text, contains('取材'));
    });

    test('端末にも台が無ければ、届いた内容を使う', () {
      final incoming = text(after, []);
      final merged = ViewerData.prepareMerge(text(before, []), incoming);
      expect(merged.text, incoming);
      expect(merged.note, isNull);
    });
  });

  test('表示採点は同じ版で再利用し、訂正後の版で作り直す', () {
    final data = ViewerData.parse(
      jsonEncode({
        'records': [raw(1), raw(2)],
      }),
    );
    final record = data.records.first;
    final first = data.displayScore(record);
    expect(identical(first, data.displayScore(record)), isTrue);
    expect(
      first.total,
      scoreRecord(record, data.records, sameDayForNew: true).total,
    );
    final next = ViewerData(records: [record, ...data.records.skip(1)]);
    expect(identical(first, next.displayScore(record)), isFalse);
    final corrected = record.copyWith(games: 0);
    expect(data.displayScore(corrected).total, isNull);
    // たくさんの日を開いた後も、再計算で同じ値を返す。
    for (var i = 0; i < 1030; i++) {
      data.displayScore(record.copyWith(rack: 1000 + i));
    }
    expect(identical(first, data.displayScore(record)), isFalse);
    expect(data.displayScore(record).total, first.total);
  });

  test('履歴の完成日一覧で消した古い日を復活させず、対象外の日は保持する', () {
    final stored = jsonEncode({
      'records': [
        {...raw(1), 'day': '2025-01-01'},
        {...raw(2), 'day': '2025-01-02'},
        raw(3),
      ],
    });
    final incoming = jsonEncode({
      'history_days': ['2025-01-01', '2026-09-25'],
      'records': [raw(4)],
    });
    final result = ViewerData.parse(ViewerData.merge(stored, incoming).text);
    expect(result.records.map((r) => (r.day, r.rack)).toSet(), {
      ('2025-01-02', 2),
      ('2026-09-25', 4),
    });
  });

  test('閲覧ページはAndroid版と同じ規則で台をそろえ、壊れた台は飛ばす', () {
    final text = jsonEncode({
      'header': {
        'format': 'database-backup',
        'exported_at': '2026-09-26T00:33:01.668934',
        'source': 'android',
      },
      'records': [
        raw(1),
        raw(1, machine: 'テ+スト', games: 3100), // 表記ゆれの同じ台
        raw(1, machine: 'テ スト'),
        raw(2),
        {'store': 'other', 'day': '2026-09-25', 'machine': 'x', 'rack': 3},
        {'store': 'saiwaichou', 'day': '2026-02-30', 'machine': 'x', 'rack': 4},
        'broken',
      ],
      'candidates': [],
      'file': 'database-backup-android-20260926-003301.json',
      'loaded_at': '2026-09-27T07:00:00.000Z',
    });
    final data = ViewerData.parse(text);
    expect(data.records.map((r) => (r.machine, r.rack, r.games)).toSet(), {
      ('テスト', 1, 3000),
      ('テ スト', 1, 3100),
      ('テスト', 2, 3000),
    });
    expect(data.skipped, 3);
    expect(data.source, 'android');
    expect(data.exportedAt!.day, 26);
    // 採点はAndroid版と同じ関数で、その場で計算できる。
    expect(scoreRecord(data.records.first, data.records).total, isNotNull);
  });

  test('形の違うJSONは読まない', () {
    expect(() => ViewerData.parse('{"x": 1}'), throwsFormatException);
  });

  test('日付の型が壊れた1台は読み飛ばし、他の正常な台は表示する', () {
    final data = ViewerData.parse(
      jsonEncode({
        'records': [
          raw(1),
          {...raw(2), 'day': 20260925},
        ],
      }),
    );
    expect(data.records.single.rack, 1);
    expect(data.skipped, 1);
  });

  test('比較に使える前の日の数を数える（少なければ注意を出す）', () {
    SlotRecord on(String day, String store) =>
        SlotRecord.fromJson({...raw(1), 'day': day, 'store': store});
    final all = [
      on('2026-09-26', 'saiwaichou'),
      on('2026-09-25', 'saiwaichou'),
      on('2026-09-24', 'saiwaichou'),
      on('2026-08-01', 'saiwaichou'), // 30日より前
      on('2026-09-25', 'nagamachiminami'), // 別の店舗
    ];
    expect(historyDays(all, 'saiwaichou', '2026-09-26'), 2);
    expect(historyDays(all, 'saiwaichou', '2026-09-24'), 0);
  });

  group('Driveの自動読み込みと、前に読み込んだ内容を合わせる', () {
    String doc(String exportedAt, List<String> days, {String source = 'pc'}) =>
        jsonEncode({
          'header': {
            'format': 'database-backup',
            'exported_at': exportedAt,
            'source': source,
          },
          'records': [
            for (var i = 0; i < days.length; i++)
              {...raw(i + 1), 'day': days[i]},
          ],
          'date_events': [
            {'store': 'saiwaichou', 'day': days.first, 'name': source},
          ],
          'file': source,
        });

    test('前に読み込んだ全期間より新しいDriveの内容なら、Driveに無い古い日を残して足す', () {
      final stored = doc('2026-09-20T10:00:00', [
        '2026-06-01',
        '2026-07-01',
        '2026-08-01',
      ]);
      final incoming = doc('2026-09-27T12:00:00+09:00', [
        '2026-07-30',
        '2026-09-27',
      ], source: 'pc-viewer');
      final merged = ViewerData.merge(stored, incoming);
      final data = ViewerData.parse(merged.text);
      expect(data.records.map((r) => r.day).toSet(), {
        '2026-06-01',
        '2026-07-01',
        '2026-07-30',
        '2026-09-27',
      });
      expect(data.keptOlder, 2);
      expect(data.source, 'pc-viewer');
      expect(merged.note, contains('2台'));
      // 古い日のイベント名も残る。
      expect(data.dateEventFor('saiwaichou', '2026-06-01')?.name, 'pc');
    });

    test('前に読み込んだ方が新しく書き出されたものなら、置き換えない', () {
      final stored = doc('2026-09-28T01:00:00', ['2026-09-27']);
      final incoming = doc('2026-09-27T12:00:00+09:00', ['2026-09-26']);
      final merged = ViewerData.merge(stored, incoming);
      expect(merged.text, stored);
      expect(merged.note, contains('置き換えていません'));
    });

    test('前に読み込んだ内容が無い・壊れているときは、Driveの内容をそのまま使う', () {
      final incoming = doc('2026-09-27T12:00:00+09:00', ['2026-09-27']);
      expect(ViewerData.merge(null, incoming).text, incoming);
      expect(ViewerData.merge('{broken', incoming).text, incoming);
    });

    test('Driveの最新で解除したイベントは復活させず、残した古い日のイベントだけ引き継ぐ', () {
      final stored = jsonEncode({
        'header': {'exported_at': '2026-09-27T10:00:00+09:00'},
        'records': [
          {...raw(1), 'day': '2026-06-01'},
          raw(2),
        ],
        'date_events': [
          {'store': 'saiwaichou', 'day': '2026-06-01', 'name': '古い日のイベント'},
          {'store': 'saiwaichou', 'day': '2026-09-25', 'name': '解除したイベント'},
        ],
      });
      final incoming = jsonEncode({
        'header': {'exported_at': '2026-09-28T10:00:00+09:00'},
        'records': [raw(2)],
        'date_events': [],
      });
      final data = ViewerData.parse(ViewerData.merge(stored, incoming).text);
      expect(data.keptOlder, 1);
      expect(data.dateEventFor('saiwaichou', '2026-06-01')?.name, '古い日のイベント');
      expect(data.dateEventFor('saiwaichou', '2026-09-25'), isNull);
    });
  });

  group('閲覧ページはグラフの線（曲線）から描く', () {
    test('読み込んだ曲線を残し、画像と同じ縦横比の大きさで描く', () {
      final text = jsonEncode({
        'header': {'format': 'database-backup', 'source': 'pc-viewer'},
        'records': [
          {
            ...raw(1),
            'graph_measurement': {
              'baseline_y': 200.5,
              'peak_y': 87.5,
              'trough_y': 250.5,
              'end_y': 189.5,
              'preview_width': 420,
              'preview_height': 246,
              'curve': [
                [0.5, 200.5],
                [289.5, 200.5],
                [682.5, 189.5],
              ],
            },
          },
        ],
      });
      final graph = ViewerData.parse(text).records.single.graph!;
      expect(graph.curve, hasLength(3));
      // PC版の取り込みの一部は、曲線の方が保存した幅より広い。幅を曲線に合わせ、
      // 高さも同じ割合で広げる（246 × 682.5 / 420 ≒ 400）。
      final size = curveCanvasSize(graph)!;
      expect(size.width, 682.5);
      expect(size.height, closeTo(399.75, 0.01));
    });

    test('ふつうは保存した幅・高さのまま。曲線が無ければ概略図（null）', () {
      const inside = GraphMeasurement(
        baselineY: 100,
        peakY: 50,
        troughY: 150,
        endY: 80,
        previewWidth: 392,
        previewHeight: 400,
        curve: [
          [0, 100],
          [390, 80],
        ],
      );
      final size = curveCanvasSize(inside)!;
      expect((size.width, size.height), (392.0, 400.0));
      const none = GraphMeasurement(
        baselineY: 100,
        peakY: 50,
        troughY: 150,
        endY: 80,
      );
      expect(curveCanvasSize(none), isNull);
    });
  });
}
