import 'dart:convert';
import 'dart:math';

import 'package:database_android/day_score_check.dart' show pickScoreDays;
import 'package:database_android/models.dart';
import 'package:database_android/next_day_check.dart';
import 'package:database_android/viewer_data.dart';
import 'package:flutter_test/flutter_test.dart';

import 'calendar_day_net_test.dart' show synthetic, viaJson;
import 'day_score_check_test.dart' show withNewMachine;

/// 段階B4（VIEWER_DAY_STORE.md、2026-12-01）：日別キャッシュの窓（その日と前30暦日、幸町のジャグラー・ハナハナは
/// 前60暦日）だけで出した翌日候補・★が、全記録から出した候補（日の画面・結果タブ・ジャグラー・ハナハナのおすすめ）と、
/// 台・並び順・指数・日数・確からしさ・★まで1件も違わないこと。
///
/// 合成データはB2と同じもの（新台を含む）の日付を 2026-09-01 からにずらし（幸町のジャグラー・ハナハナの予想の式は
/// 2026-10-17 以降）、バラエティの機種（グラフあり、よく回った台）と、当たりがいつも軽い台（★が付く）を足す。

const _start = '2026-09-01';

String shiftedDay(int i) => DateTime.parse(
  _start,
).add(Duration(days: i)).toIso8601String().substring(0, 10);

Map<String, List<Map<String, dynamic>>> candidateData(int days) {
  final base = withNewMachine(days);
  final keys = base.keys.toList()..sort();
  final rnd = Random(11);
  final out = <String, List<Map<String, dynamic>>>{};
  for (final (i, key) in keys.indexed) {
    final day = shiftedDay(i);
    final rows = out[day] = [
      for (final r in base[key]!)
        {...r, if (r['day'] == key) 'day': day},
    ];
    if (i % 37 == 5) continue; // もとのデータで台の無い日は、そのまま無い日にする。
    for (final store in ['nagamachiminami', 'saiwaichou']) {
      // バラエティ：幸町は1機種2台まで、長町南はそれより多くてもよい。2台ずつ3機種。
      for (final (m, machine) in ['バラA', 'バラB', 'バラC'].indexed) {
        for (var k = 0; k < 2; k++) {
          final games = 2000 + rnd.nextInt(6000);
          final end = 200.5 + (rnd.nextInt(160) - 80);
          rows.add({
            'store': store,
            'day': day,
            'machine': machine,
            'rack': 700 + 10 * m + k,
            'games': games,
            'bb': rnd.nextInt(30) + 1,
            'rb': rnd.nextInt(20) + 1,
            'max_hold': 300 + rnd.nextInt(2000),
            'graph_measurement': {
              'baseline_y': 200.5,
              'peak_y': min(end, 150.5),
              'end_y': end,
            },
          });
        }
      }
      // 当たりがいつも軽い台（★の判定を空振りにしない）。8台の機種で、800番だけ毎日いちばん軽い。
      for (var k = 0; k < 8; k++) {
        final games = 4000 + rnd.nextInt(3000);
        rows.add({
          'store': store,
          'day': day,
          'machine': store == 'saiwaichou' ? 'マイジャグラーテスト' : '軽い台テスト',
          'rack': 800 + k,
          'games': games,
          'bb': k == 0 ? games ~/ 120 : 8 + rnd.nextInt(12),
          'rb': k == 0 ? games ~/ 200 : 5 + rnd.nextInt(10),
        });
      }
    }
  }
  return out;
}

ViewerData parsed(Map<String, List<Map<String, dynamic>>> byDay) =>
    ViewerData.parse(
      jsonEncode({
        'records': [for (final rows in byDay.values) ...rows],
      }),
    );

void main() {
  for (final days in [108, 180]) {
    test('窓だけで出した翌日候補・★は、全記録からの候補と全日一致（$days日）', () {
      final byDay = candidateData(days);
      final data = parsed(byDay);
      final check = NextDayCheck(data.records, byDay.keys, fullCurrent: true);
      for (final day in byDay.keys.toList()..sort()) {
        check.addDay(viaJson(byDay[day]!));
      }
      final result = check.finish();
      expect(result['mismatched'], 0, reason: '${result['examples']}');
      expect(result['status'], 'match');
      // 本番と同じ形（今の計算の側も本体の窓だけ）でも、全日で一致する。
      final windowed = NextDayCheck(data.records, byDay.keys);
      for (final day in byDay.keys.toList()..sort()) {
        windowed.addDay(viaJson(byDay[day]!));
      }
      expect(windowed.finish()['mismatched'], 0);
      // 空振りにならないよう、候補・★・バラエティの候補・予想の式で並べた候補があることを確かめる。
      expect(check.candidates, greaterThan(days * 5));
      expect(check.focus, greaterThan(0), reason: '★の付く候補がある');
      final last = shiftedDay(days - 1);
      final lastRows = [
        for (final r in data.records)
          if (r.day == last && r.store == 'saiwaichou') r,
      ];
      final texts = candidateTexts(lastRows, data.records).lists;
      expect(
        texts['日の画面の候補']!.any((t) => t.contains('バラエティ')),
        isTrue,
        reason: 'バラエティの候補がある',
      );
      expect(
        texts['ジャグラー・ハナハナのおすすめ']!.length,
        greaterThan(1),
        reason: '予想の式で並べる幸町のジャグラー・ハナハナの候補がある（$last）',
      );
    });
  }

  test('前60日のうち31〜60日前の記録が欠けると、幸町のジャグラー・ハナハナの並びが変わりうるので窓に入れている', () {
    final byDay = candidateData(108);
    final data = parsed(byDay);
    final day = shiftedDay(100);
    // 31〜60日前は、幸町のジャグラー・ハナハナだけ窓に残り、ほかの機種は残らない。
    SlotRecord rec(String store, String machine) => data.records.firstWhere(
      (r) => r.store == store && r.machine == machine && r.day == shiftedDay(55),
    );
    expect(keepInWindow(rec('saiwaichou', 'ジャグラー'), day), isTrue);
    expect(keepInWindow(rec('saiwaichou', 'マイジャグラーテスト'), day), isTrue);
    expect(keepInWindow(rec('nagamachiminami', 'ジャグラー'), day), isFalse);
    expect(keepInWindow(rec('saiwaichou', 'バラA'), day), isFalse);
    expect(keepInWindow(rec('saiwaichou', 'ジャグラー'), shiftedDay(30)), isFalse,
        reason: 'その日より後の記録は入れない');
    // 前30日で切ると、予想の式の「直近60日」が変わって、おすすめの並びが全記録のときと変わる日がある
    // （60日まで入れる理由）。前60日まで入れた窓なら、どの日も全記録と同じ。
    String minus(String d, int n) => DateTime.parse(
      d,
    ).subtract(Duration(days: n)).toIso8601String().substring(0, 10);
    var differs = 0;
    for (var i = 70; i < 108; i++) {
      final d = shiftedDay(i);
      final rows = [
        for (final r in data.records)
          if (r.day == d && r.store == 'saiwaichou') r,
      ];
      final full = candidateTexts(rows, data.records).lists;
      final within30 = [
        for (final r in data.records)
          if (r.day.compareTo(d) <= 0 && r.day.compareTo(minus(d, 30)) >= 0) r,
      ];
      final window = [
        for (final r in data.records)
          if (keepInWindow(r, d)) r,
      ];
      const key = 'ジャグラー・ハナハナのおすすめ';
      if ('${candidateTexts(rows, within30).lists[key]}' != '${full[key]}') {
        differs++;
      }
      expect('${candidateTexts(rows, window).lists}', '$full', reason: d);
    }
    expect(differs, greaterThan(0), reason: '30日で切ると並びが変わる日がある');
  });

  test('窓に足りない日があると候補が変わり、一致しないとして数える', () {
    final byDay = candidateData(70);
    final data = parsed(byDay);
    final targets = [shiftedDay(60), shiftedDay(69)];
    final check = NextDayCheck(data.records, targets);
    for (final day in byDay.keys.toList()..sort()) {
      if (day == shiftedDay(58) || day == shiftedDay(69)) continue;
      check.addDay(viaJson(byDay[day]!));
    }
    final result = check.finish();
    expect(result['status'], 'mismatch');
    final examples = (result['examples'] as List).cast<Map>();
    expect(examples, isNotEmpty);
    expect(examples.first['old'], isNot(examples.first['next']));
  });

  test('1台の数値が違えば、その日の候補か★が一致しない', () {
    final byDay = candidateData(50);
    final data = parsed(byDay);
    final day = shiftedDay(45);
    final changed = {
      for (final e in byDay.entries)
        e.key: (jsonDecode(jsonEncode(e.value)) as List)
            .cast<Map<String, dynamic>>(),
    };
    // 当たりがいつも軽い台を、その日だけ重くする（その日の★・並びが変わる）。
    final target = changed[day]!.firstWhere(
      (r) => r['store'] == 'nagamachiminami' && r['rack'] == 800,
    );
    target['bb'] = 1;
    target['rb'] = 1;
    final check = NextDayCheck(data.records, [day], store: 'nagamachiminami');
    for (final d in changed.keys.toList()..sort()) {
      check.addDay(viaJson(changed[d]!));
    }
    final result = check.finish();
    expect(result['status'], 'mismatch');
    expect(result['store'], 'nagamachiminami');
    final first = (result['examples'] as List).first as Map;
    expect(first['day'], day);
    expect(first['store'], 'nagamachiminami');
  });

  test('日別キャッシュに対象の日が無ければ、一致しないとして数える', () {
    final byDay = candidateData(40);
    final data = parsed(byDay);
    final check = NextDayCheck(data.records, [shiftedDay(39)]);
    for (final day in byDay.keys.toList()..sort()) {
      if (day != shiftedDay(39)) check.addDay(viaJson(byDay[day]!));
    }
    final result = check.finish();
    expect(result['status'], 'mismatch');
    expect(
      ((result['examples'] as List).first as Map)['next'],
      '日別キャッシュに無し',
    );
  });

  test('読み始める日は対象のいちばん古い日の60日前、対象が無ければ照合しない', () {
    final check = NextDayCheck(const [], ['2026-11-30', '2026-11-16']);
    expect(check.from, '2026-09-17');
    expect(NextDayCheck(const [], const []).from, isNull);
    expect(NextDayCheck(const [], const []).finish()['status'], 'match');
  });

  test('照合する日の選び方はB2と同じ（最新の日と順に回す1日）', () {
    final days = {for (var i = 0; i < 5; i++) shiftedDay(i)};
    final pick = pickScoreDays(days, null, rotating: 1);
    expect(pick.targets, [shiftedDay(4), shiftedDay(3)]);
  });

  test('もとの合成データ（2026年1月〜、予想の式の前）でも一致する', () {
    final byDay = synthetic(60);
    final data = parsed(byDay);
    final check = NextDayCheck(data.records, byDay.keys, fullCurrent: true);
    for (final day in byDay.keys.toList()..sort()) {
      check.addDay(viaJson(byDay[day]!));
    }
    expect(check.finish()['mismatched'], 0);
  });
}
