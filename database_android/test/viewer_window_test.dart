import 'dart:convert';

import 'package:database_android/answer_check.dart';
import 'package:database_android/answer_day_check.dart';
import 'package:database_android/data_checks.dart';
import 'package:database_android/day_comment.dart';
import 'package:database_android/models.dart';
import 'package:database_android/next_day_check.dart';
import 'package:database_android/viewer_data.dart';
import 'package:database_android/viewer_window.dart';
import 'package:flutter_test/flutter_test.dart';

import 'calendar_day_net_test.dart' show viaJson;
import 'next_day_check_test.dart' show shiftedDay;
import 'variety_pages_check_test.dart' show varietyData;

/// 段階B7（VIEWER_DAY_STORE.md、2026-12-17）：日別読み込みの窓（直近92日）で、日付の並びに出す日（値がそろう日）の
/// 値が、全記録から出した値と1件も違わないこと。窓より前の索引（最終🌈）と、台の推移・スランプの帯の判断も確かめる。

const stores = ['nagamachiminami', 'saiwaichou'];

/// 窓より前の最後の日の近くに、記録の🌈を消す印と付ける印（索引にも印を当てないと最終🌈が変わる）。
/// 合成データ（varietyData）の🌈は、台900が i%4==0 の日、台902が (i+2)%4==0 の日。
List<Map<String, Object>> olderMarks(int days) {
  final fromIdx = days - windowDays;
  return [
    {
      'store': 'saiwaichou',
      'day': shiftedDay((fromIdx - 1) ~/ 4 * 4),
      'rack': 900,
      'on': false,
      'updated_at': '2027-01-01T00:00:00+09:00',
    },
    {
      'store': 'saiwaichou',
      'day': shiftedDay(fromIdx - 1),
      'rack': 902,
      'on': true,
      'updated_at': '2027-01-01T00:00:00+09:00',
    },
    {
      'store': 'saiwaichou',
      'day': shiftedDay(days - 1),
      'rack': 901,
      'on': true,
      'updated_at': '2027-01-01T00:00:00+09:00',
    },
  ];
}

ViewerData docOf(
  Map<String, List<Map<String, dynamic>>> byDay,
  List<Map<String, Object>> marks, {
  String? from,
}) => ViewerData.fromDocument({
  'records': [
    for (final e in byDay.entries)
      if (from == null || e.key.compareTo(from) >= 0)
        ...jsonDecode(jsonEncode(e.value)) as List,
  ],
  'rainbow_marks': marks,
});

String scoreText(ViewerData data, SlotRecord r) {
  final s = data.displayScore(r);
  return "${r.key}:${s.total}:${s.games}:${s.maxHold}:${s.hits}:${s.positive}:${s.retention}:${s.provisional}:${s.referenceCount}:${s.referenceDays}:${s.coverage}:${s.reasons}";
}

void main() {
  test('日付の計算', () {
    expect(shiftDay('2026-03-01', -1), '2026-02-28');
    expect(windowStart('2026-12-17', 92), '2026-09-17');
    expect(windowCovers('2026-09-17', '2026-11-17'), isTrue);
    expect(windowCovers('2026-09-17', '2026-11-16'), isFalse);
    expect(windowCovers(null, '2020-01-01'), isTrue);
    expect(windowFromFor('2026-11-17'), '2026-09-17');
    // いちばん新しい日だけがそろう最初の段（62日）。
    final first = windowStart('2026-12-17', windowExactDays + 1);
    expect(windowCovers(first, '2026-12-17'), isTrue);
    expect(windowCovers(first, '2026-12-16'), isFalse);
  });

  for (final days in [120, 180, 365]) {
    test('窓の値は、値がそろう日について全記録の値と全部一致（$days日）', () {
      final byDay = varietyData(days);
      final marks = olderMarks(days);
      final full = docOf(byDay, marks);
      final latest = shiftedDay(days - 1);
      final from = windowStart(latest, windowDays);
      final window = docOf(byDay, marks, from: from);
      final older = OlderIndex(from, window.rainbowMarks);
      for (final day in byDay.keys.toList()..sort()) {
        older.addDay(day, viaJson(byDay[day]!));
      }
      expect(older.days, days - windowDays);
      var covered = 0, records = 0, trends = 0, notCovered = 0;
      for (final day in byDay.keys.toList()..sort()) {
        if (!windowCovers(from, day)) continue;
        covered++;
        for (final store in stores) {
          List<SlotRecord> rowsOf(ViewerData d) => [
            for (final r in d.records)
              if (r.store == store && r.day == day) r,
          ];
          final fullRows = rowsOf(full), winRows = rowsOf(window);
          expect(
            [for (final r in winRows) scoreText(window, r)],
            [for (final r in fullRows) scoreText(full, r)],
            reason: '$store $day の点数',
          );
          records += winRows.length;
          expect(
            candidateTexts(winRows, window.records).lists,
            candidateTexts(fullRows, full.records).lists,
            reason: '$store $day の翌日候補・★',
          );
          expect(
            storeDayComment(window.records, store, day),
            storeDayComment(full.records, store, day),
          );
          expect(
            answerCheckTexts(answerCheckFor(window.records, store, day)),
            answerCheckTexts(answerCheckFor(full.records, store, day)),
            reason: '$store $day の答え合わせ',
          );
          expect(
            exploratoryTexts(winRows, window.records),
            exploratoryTexts(fullRows, full.records),
          );
          for (final r in winRows) {
            final f = full.records.firstWhere((x) => x.key == r.key);
            expect(
              windowSlumpDays(
                r,
                window.records,
                older,
              ).map((e) => e.key).toList(),
              slumpDays(f, full.records).map((e) => e.key).toList(),
              reason: '$store ${r.rack} $day のスランプの帯',
            );
            expect(
              windowLastRainbowDay(window.records, older, store, r.rack, r.day),
              lastRainbowDay(full.records, store, r.rack, r.day),
              reason: '$store ${r.rack} $day の最終🌈',
            );
            if (!windowCoversRack(r, window.records, from, older)) {
              notCovered++;
              continue;
            }
            trends++;
            String trendText(List<(SlotRecord, ScoreResult)> t) =>
                t.map((e) => '${e.$1.key}:${e.$2.total}').join(',');
            expect(
              trendText(rackTrend(r, window.records)),
              trendText(rackTrend(f, full.records)),
              reason: '$store ${r.rack} $day の推移',
            );
          }
          expect(
            windowShowsRainbow(window.records, older, store),
            full.records.any((r) => r.store == store && r.rainbow),
          );
        }
      }
      expect(covered, windowDays - windowExactDays);
      expect(records, greaterThan(covered * 40));
      // ignore: avoid_print
      print(
        '$days日：値がそろう日$covered・台$records・推移が窓だけで出る$trends・全日を読む$notCovered',
      );
      expect(trends, greaterThan(records ~/ 3));
      // 窓だけでは足りない台（窓より前にも同じ台の組があり、窓の中に7件そろわない）がある合成データ。
      expect(notCovered, greaterThan(0));
    });
  }

  test('窓より前の印を当てないと最終🌈が変わる（索引に印を当てている）', () {
    const days = 120;
    final byDay = varietyData(days);
    final marks = olderMarks(days);
    final from = windowStart(shiftedDay(days - 1), windowDays);
    final window = docOf(byDay, marks, from: from);
    final withMarks = OlderIndex(from, window.rainbowMarks);
    final without = OlderIndex(from, const {});
    for (final day in byDay.keys) {
      withMarks.addDay(day, viaJson(byDay[day]!));
      without.addDay(day, viaJson(byDay[day]!));
    }
    expect(
      withMarks.lastRainbow,
      isNot(equals(without.lastRainbow)),
      reason: '合成データの印が窓より前の🌈を変える',
    );
  });

  test('索引が無い・窓の範囲と違うときは、推移がそろうとは言わない', () {
    const days = 120;
    final byDay = varietyData(days);
    final from = windowStart(shiftedDay(days - 1), windowDays);
    final window = docOf(byDay, const [], from: from);
    // 窓の最初の方の台は、7件そろわない。
    final early = window.records.lastWhere(
      (r) => r.day == from && r.machine == 'ひとつA',
    );
    expect(windowCoversRack(early, window.records, from, null), isFalse);
    expect(
      windowCoversRack(
        early,
        window.records,
        from,
        OlderIndex(shiftDay(from, -1), const {}),
      ),
      isFalse,
    );
    expect(windowCoversRack(early, window.records, null, null), isTrue);
  });

  group('更新の統合（prepareWindowMerge）は、全期間の統合（prepareMerge）と同じ外枠になる', () {
    Map<String, Object?> event(
      String store,
      String day,
      String name, {
      String? at,
    }) => {'store': store, 'day': day, 'name': name, 'updated_at': ?at};

    test('イベント・取得状況・🌈の印・保存した候補', () {
      const days = 120;
      final byDay = varietyData(days);
      final allDays = byDay.keys.toList()..sort();
      final storedDays = allDays.sublist(0, days - 1);
      final first = allDays.first;
      List<Object?> recordsOf(Iterable<String> days, {String? from}) => [
        for (final d in days)
          if (from == null || d.compareTo(from) >= 0)
            ...jsonDecode(jsonEncode(byDay[d])) as List,
      ];
      final stored = {
        'format': 'database-backup',
        'version': 1,
        'header': {'exported_at': '2026-12-16T23:50:00+09:00'},
        'history': true,
        'history_days': storedDays,
        'date_events': [
          // 記録より前の日の時刻の無いイベント（残る）・期間内の時刻の無いイベント（Driveに無いので消える）・時刻つき（残る）。
          event('saiwaichou', shiftDay(first, -3), '前の日'),
          event('saiwaichou', allDays[10], '期間内'),
          event(
            'nagamachiminami',
            allDays[20],
            '時刻つき',
            at: '2026-12-10T10:00:00+09:00',
          ),
        ],
        'rainbow_marks': [
          {
            'store': 'saiwaichou',
            'day': allDays[30],
            'rack': 901,
            'on': true,
            'updated_at': '2026-12-01T00:00:00+09:00',
          },
        ],
        'sync_status': null,
        'records': recordsOf(storedDays),
      };
      final latest = allDays.last;
      final from = windowStart(latest, windowDays);
      Map<String, Object?> incoming({String? windowFrom}) => {
        'format': 'database-backup',
        'version': 1,
        'header': {'exported_at': '2026-12-17T23:50:00+09:00'},
        'history': true,
        'history_days': allDays,
        'history_first': ?(windowFrom == null ? null : first),
        'date_events': [event('saiwaichou', allDays[50], 'PCのイベント')],
        'answer_candidates': {
          'saiwaichou|$latest': [
            [900, 1.5, 1],
          ],
        },
        'records': recordsOf(allDays, from: windowFrom),
      };
      final legacy = ViewerData.prepareMerge(
        jsonEncode(stored),
        jsonEncode(incoming()),
      );
      final meta = jsonEncode({...stored, 'records': const []});
      final windowed = ViewerData.prepareWindowMerge(
        meta,
        jsonEncode(incoming(windowFrom: from)),
      )!;
      String events(ViewerData d) => jsonEncode([
        for (final e
            in (d.dateEvents.values.toList()
              ..sort((a, b) => a.key.compareTo(b.key))))
          e.toJson(),
      ]);
      expect(events(windowed.data), events(legacy.data));
      expect(events(windowed.data), contains('前の日'));
      expect(events(windowed.data), isNot(contains('期間内')));
      expect(
        windowed.data.rainbowMarks.keys.toSet(),
        legacy.data.rainbowMarks.keys.toSet(),
      );
      expect(windowed.data.rainbowMarks, isNotEmpty);
      expect(
        windowed.data.answerCandidates.keys,
        legacy.data.answerCandidates.keys,
      );
      expect(windowed.data.exportedAtText, legacy.data.exportedAtText);
      expect(windowed.note, legacy.note);
      // 外枠は記録を持たず、次の更新でも同じ規則で使える。
      final savedMeta = jsonDecode(windowed.meta) as Map;
      expect(savedMeta['records'], isEmpty);
      expect(savedMeta['history_days'], allDays);
      // 窓の日の記録は、全期間の統合と同じ。
      String recs(ViewerData d) => [
        for (final r in d.records)
          if (r.day.compareTo(from) >= 0) r.key,
      ].join(',');
      expect(recs(windowed.data), recs(legacy.data));
      // history_first が無いと「記録より前の日」の判断が窓の最初の日になり、期間内のイベントが残ってしまう。
      final noFirst = Map<String, Object?>.from(incoming(windowFrom: from))
        ..remove('history_first');
      final wrong = ViewerData.prepareWindowMerge(meta, jsonEncode(noFirst))!;
      expect(events(wrong.data), contains('期間内'));
    });

    test('外枠の方が新しい書き出しなら置き換えない（null）', () {
      final meta = jsonEncode({
        'format': 'database-backup',
        'version': 1,
        'header': {'exported_at': '2026-12-18T00:00:00+09:00'},
        'records': const [],
      });
      final incoming = jsonEncode({
        'format': 'database-backup',
        'version': 1,
        'header': {'exported_at': '2026-12-17T00:00:00+09:00'},
        'records': const [],
      });
      expect(ViewerData.prepareWindowMerge(meta, incoming), isNull);
    });
  });

  test('イベントだけ替える（記録は読み直さない）', () {
    final data = docOf(varietyData(70), const []);
    final meta = jsonEncode({
      'records': const [],
      'date_events': [
        {'store': 'saiwaichou', 'day': shiftedDay(3), 'name': 'テスト'},
      ],
    });
    final next = data.withDateEventsOf(meta);
    expect(identical(next.records, data.records), isTrue);
    expect(next.dateEventFor('saiwaichou', shiftedDay(3))?.name, 'テスト');
  });
}
