import 'dart:convert';

import 'package:database_android/models.dart';
import 'package:database_android/variety_idle.dart';
import 'package:database_android/variety_pages_check.dart';
import 'package:database_android/viewer_data.dart';
import 'package:flutter_test/flutter_test.dart';

import 'calendar_day_net_test.dart' show viaJson;
import 'next_day_check_test.dart' show candidateData, shiftedDay;

/// 段階B5（VIEWER_DAY_STORE.md、2026-12-05）：入替・低稼働継続／🌈の週表／本日の🌈／イベント週表の集計／4大おすすめを
/// 日別キャッシュから1日ずつ作ると、全記録から作った今の計算と1件も違わないこと。
///
/// 合成データはB4と同じもの（バラエティ・新台・★の付く台を含む、2026-09-01から）に、次を足す。
/// - 1台だけの機種（幸町の🌈の週表・本日の🌈の対象）。ときどき🌈。
/// - あまり回らない1台の機種（入替・低稼働）。300〜1,100Gで、11日に1回よく回り、17日に1回は記録が無い。
/// - 本体と別の🌈の印（最後の日の1台）。

Map<String, List<Map<String, dynamic>>> varietyData(int days) {
  final byDay = candidateData(days);
  final keys = byDay.keys.toList()..sort();
  for (final (i, day) in keys.indexed) {
    if (i % 37 == 5) continue;
    for (final store in ['nagamachiminami', 'saiwaichou']) {
      for (final (m, machine) in ['ひとつA', 'ひとつB', 'ひとつC'].indexed) {
        byDay[day]!.add({
          'store': store,
          'day': day,
          'machine': machine,
          'rack': 900 + m,
          'games': 3000 + (i * 131 + m * 977) % 5000,
          'bb': 5 + (i + m) % 20,
          'rb': 3 + (i * 7 + m) % 15,
          'max_hold': 500 + (i * 53 + m * 211) % 2500,
          if ((i + m) % 4 == 0) 'rainbow': true,
          'jo_net': (i * 37 + m * 11) % 3000 - 1500,
          'graph_measurement': {
            'baseline_y': 200.5,
            'peak_y': 150.5,
            'end_y': 200.5 + ((i * 29 + m * 13) % 120 - 60),
          },
        });
      }
      if (i % 17 == 3) continue;
      byDay[day]!.add({
        'store': store,
        'day': day,
        'machine': 'しずかテスト',
        'rack': 950,
        'games': i % 11 == 0 ? 5000 : 300 + (i * 7) % 5 * 200,
        'bb': 1 + i % 3,
        'rb': i % 2,
      });
    }
  }
  return byDay;
}

ViewerData parsedWithMarks(
  Map<String, List<Map<String, dynamic>>> byDay, {
  List<Map<String, Object>> marks = const [],
}) => ViewerData.parse(
  jsonEncode({
    'records': [for (final rows in byDay.values) ...rows],
    'rainbow_marks': marks,
  }),
);

List<Map<String, Object>> lastDayMark(int days) => [
  {
    'store': 'saiwaichou',
    'day': shiftedDay(days - 1),
    'rack': 901,
    'on': true,
    'updated_at': '2027-01-01T00:00:00+09:00',
  },
];

Map<String, Object?> run(
  ViewerData data,
  Map<String, List<Map<String, dynamic>>> byDay,
  Iterable<String> targets,
  String store, {
  String? today,
  bool Function(String day)? skip,
  Map<String, List<Map<String, dynamic>>>? cache,
  bool marks = true,
}) {
  final check = VarietyPagesCheck(
    data.records,
    targets,
    store: store,
    rainbowMarks: marks ? data.rainbowMarks : const {},
    today: today,
  );
  final source = cache ?? byDay;
  for (final day in source.keys.toList()..sort()) {
    if (skip?.call(day) == true) continue;
    check.addDay(viaJson(source[day]!));
  }
  return check.finish();
}

void main() {
  for (final days in [108, 180]) {
    for (final store in ['saiwaichou', 'nagamachiminami']) {
      test('日別キャッシュから作ったバラエティ・イベントの画面の値は、全記録からの値と全日一致（$days日・$store）', () {
        final byDay = varietyData(days);
        final data = parsedWithMarks(byDay, marks: lastDayMark(days));
        final result = run(
          data,
          byDay,
          byDay.keys,
          store,
          today: shiftedDay(days + 2),
        );
        expect(result['mismatched'], 0, reason: '${result['examples']}');
        expect(result['status'], 'match');
        // 空振りにならないよう、どの比較にも中身があることを確かめる。
        final storeDays = {
          for (final r in data.records)
            if (r.store == store) r.day,
        };
        expect(result['summary_days'], storeDays.length);
        expect(result['idle'] as int, greaterThan(days ~/ 6), reason: '入替・低稼働の台がある');
        if (store == 'saiwaichou') {
          expect(result['week'] as int, greaterThan(days), reason: '🌈の週表の台がある');
          expect(result['rainbow'] as int, greaterThan(days), reason: '本日の🌈の台がある');
          expect(result['recommend'], 0);
        } else {
          expect(result['recommend'] as int, greaterThan(0), reason: '4大おすすめの機種がある');
          expect(result['week'], 0);
        }
      });
    }
  }

  test('本番と同じ選び方（最新の日＋順に回す1日）でも一致し、🌈の印・🌈の週表・今日の本日の🌈まで比べる', () {
    final byDay = varietyData(70);
    final data = parsedWithMarks(byDay, marks: lastDayMark(70));
    final last = shiftedDay(69);
    final marked = data.records.firstWhere(
      (r) => r.store == 'saiwaichou' && r.day == last && r.rack == 901,
    );
    expect(marked.rainbow, isTrue, reason: '本体と別の🌈の印が当たっている');
    final result = run(
      data,
      byDay,
      [shiftedDay(40), last],
      'saiwaichou',
      today: shiftedDay(70),
    );
    expect(result['status'], 'match', reason: '${result['examples']}');
    expect(result['week'] as int, greaterThan(0));
  });

  test('🌈の印を日別キャッシュに当てないと、🌈の週表か本日の🌈が一致しない', () {
    final byDay = varietyData(70);
    final data = parsedWithMarks(byDay, marks: lastDayMark(70));
    final result = run(data, byDay, [shiftedDay(69)], 'saiwaichou', marks: false);
    expect(result['status'], 'mismatch');
    final what = [for (final e in (result['examples'] as List).cast<Map>()) e['what'] as String];
    expect(what.any((w) => w.startsWith('本日の🌈') || w.startsWith('🌈の週表')), isTrue, reason: '$what');
  });

  test('日が欠けると一致しないとして数える（全日の集計と、入替・低稼働の続き）', () {
    final byDay = varietyData(60);
    final data = parsedWithMarks(byDay);
    final result = run(
      data,
      byDay,
      [shiftedDay(59)],
      'nagamachiminami',
      skip: (day) => day == shiftedDay(55),
    );
    expect(result['status'], 'mismatch');
    final what = [for (final e in (result['examples'] as List).cast<Map>()) e['what'] as String];
    expect(what.any((w) => w.startsWith('入替・低稼働') || w == '日'), isTrue, reason: '$what');
  });

  test('1台の回転数が違えば、入替・低稼働とイベント週表の集計が一致しない', () {
    final byDay = varietyData(60);
    final data = parsedWithMarks(byDay);
    final day = shiftedDay(58);
    final cache = {
      for (final e in byDay.entries)
        e.key: (jsonDecode(jsonEncode(e.value)) as List).cast<Map<String, dynamic>>(),
    };
    final quiet = cache[day]!.firstWhere(
      (r) => r['store'] == 'saiwaichou' && r['rack'] == 950,
    );
    quiet['games'] = 4000;
    final result = run(data, byDay, [day], 'saiwaichou', cache: cache);
    expect(result['status'], 'mismatch');
    final what = [for (final e in (result['examples'] as List).cast<Map>()) e['what'] as String];
    expect(what.any((w) => w.startsWith('入替・低稼働')), isTrue, reason: '$what');
  });

  test('4大おすすめは、週の7日のうち1日の1台が違っても一致しない', () {
    final byDay = varietyData(60);
    final data = parsedWithMarks(byDay);
    final target = shiftedDay(50);
    final week = mondayOf(target);
    final cache = {
      for (final e in byDay.entries)
        e.key: (jsonDecode(jsonEncode(e.value)) as List).cast<Map<String, dynamic>>(),
    };
    // 週の中の、対象の日より後の日（週の記録は対象の日の後も使う）。
    final later = [
      for (var i = 0; i < 7; i++) minusDays(week, -i),
    ].firstWhere((d) => d.compareTo(target) > 0 && cache.containsKey(d));
    final row = cache[later]!.firstWhere(
      (r) => r['store'] == 'nagamachiminami' && r['machine'] == '軽い台テスト',
    );
    row['games'] = (row['games'] as int) + 1;
    final result = run(data, byDay, [target], 'nagamachiminami', cache: cache);
    expect(result['status'], 'mismatch');
    final what = [for (final e in (result['examples'] as List).cast<Map>()) e['what'] as String];
    expect(what.any((w) => w.startsWith('4大おすすめ')), isTrue, reason: '$what');
  });

  test('イベント週表の集計は、差枚不明と0を区別し、機種ごとの台数と合計差枚を出す', () {
    final byDay = varietyData(20);
    final data = parsedWithMarks(byDay);
    final day = shiftedDay(10);
    final rows = [
      for (final r in data.records)
        if (r.store == 'saiwaichou' && r.day == day) r,
    ];
    final texts = daySummaryTexts(rows, {for (final r in rows) r.machine});
    expect(texts.any((t) => t.contains('差枚不明')), isTrue, reason: 'グラフの無い台の機種');
    expect(texts.any((t) => RegExp(r'差-?\d').hasMatch(t)), isTrue, reason: '差枚の分かる機種');
    final raw = byDay[day]!.firstWhere(
      (r) => r['store'] == 'saiwaichou' && r['machine'] == 'ひとつA',
    );
    List<SlotRecord> one(Map<String, dynamic> r) => parsedWithMarks({day: [r]}).records;
    final zero = one({...raw, 'jo_net': 0});
    final unknown = one({...raw}..remove('jo_net')..remove('graph_measurement'));
    expect(zero.single.netValue, 0);
    expect(unknown.single.netValue, isNull);
    expect(daySummaryTexts(zero, {'ひとつA'}), ['機種1', 'ひとつA 1台・差0']);
    expect(daySummaryTexts(unknown, {'ひとつA'}), ['機種1', 'ひとつA 1台・差枚不明']);
  });

  test('週の月曜と日付の引き算', () {
    expect(mondayOf('2026-12-05'), '2026-11-30');
    expect(mondayOf('2026-11-30'), '2026-11-30');
    expect(minusDays('2026-12-05', 36), '2026-10-30');
  });

  test('入替・低稼働の最小集計（180日連続・店の欠日・欠台・機種変更・しきい値境界）が全件計算と全日一致（点検14）', () {
    const store = 'saiwaichou';
    final byDay = <String, List<Map<String, dynamic>>>{};
    for (var i = 0; i < 180; i++) {
      // 店の記録自体が無い日（サイト落ち等）：期間に含まれ、連続は切れない。
      if (i == 40 || i == 41 || i == 120) continue;
      final day = shiftedDay(i);
      final rows = <Map<String, dynamic>>[];
      Map<String, dynamic> rec(String machine, int rack, int games) => {
        'store': store,
        'day': day,
        'machine': machine,
        'rack': rack,
        'games': games,
        'bb': 1,
        'rb': 0,
      };
      // 1) 180日間ずっと500G未満で最大回転数が途中の日（i==77 で 499G）に出る台。
      rows.add(rec('長期低稼働A', 801, i == 77 ? 499 : 100 + (i % 7) * 50));
      // 2) 店の記録がある日に1日だけ欠台（i==90）し、そこで連続が切れる台。
      if (i != 90) {
        rows.add(rec('欠台テストB', 802, 200 + (i % 5) * 40));
      }
      // 3) 同じ台番号で途中（i>=100）から機種が入れ替わり、別機種と混ざらない台。
      rows.add(rec(i < 100 ? '入替前C' : '入替後C', 803, 300));
      // 4) しきい値境界（i==60 でちょうど 500G、i==110 でちょうど 1000G）。
      final g4 = i == 60
          ? 500
          : i == 110
          ? 1000
          : 450;
      rows.add(rec('境界テストD', 804, g4));
      byDay[day] = rows;
    }
    final data = parsedWithMarks(byDay);
    final result = run(data, byDay, byDay.keys, store);
    expect(result['mismatched'], 0, reason: '${result['examples']}');
    expect(result['status'], 'match');

    // 最終日の全件計算結果とも直接照合する（長期連続・欠台リセット・機種変更・境界）。
    final lastDay = shiftedDay(179);
    final full500 = idleVarietyRacks(
      data.records,
      store,
      lastDay,
      minDays: idleDayChoices.first,
      gamesLimit: 500,
    );
    final byRack = {for (final x in full500) x.latest.rack: x};
    expect(byRack[801]!.spanDays, 180);
    expect(byRack[801]!.days.length, 177, reason: '店欠日3日を除いた記録件数');
    expect(byRack[801]!.maxGames, 499);
    expect(byRack[802]!.from, shiftedDay(91), reason: '欠台の翌日から再開');
    expect(byRack[803]!.from, shiftedDay(100), reason: '機種変更の日から再開');
    expect(byRack[804]!.from, shiftedDay(111), reason: '1000Gの翌日から再開');
    expect(
      idleTexts(full500),
      idleSummaryTexts([for (final x in full500) IdleRackSummary.fromRack(x)]),
    );
  });
}
