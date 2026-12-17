import 'dart:convert';

import 'package:database_android/answer_check.dart';
import 'package:database_android/answer_day_check.dart';
import 'package:database_android/viewer_data.dart';
import 'package:flutter_test/flutter_test.dart';

import 'calendar_day_net_test.dart' show synthetic, viaJson;
import 'next_day_check_test.dart' show candidateData, parsed, shiftedDay;

/// 段階B6（VIEWER_DAY_STORE.md、2026-12-17 決め直し）の1つ目：日別キャッシュの窓（その日と前61暦日）だけで出した
/// 答え合わせが、全記録から出した答え合わせ（`AnswerCheckPage` と同じ [answerCheckFor]）と、候補の数・採点・当たりの台と
/// 点数・表の台・くらべる目安・プラスの数まで1件も違わないこと。合成データは B4 と同じ（バラエティ・★の付く台・幸町の
/// ジャグラー・ハナハナの予想の式が効く期間を含む）。

String minus(String d, int n) =>
    DateTime.parse(d)
        .subtract(Duration(days: n))
        .toIso8601String()
        .substring(0, 10);

void main() {
  for (final days in [108, 180]) {
    test('窓だけで出した答え合わせは、全記録からの答え合わせと全日一致（$days日）', () {
      final byDay = candidateData(days);
      final data = parsed(byDay);
      final check = AnswerDayCheck(data.records, byDay.keys, fullCurrent: true);
      for (final day in byDay.keys.toList()..sort()) {
        check.addDay(viaJson(byDay[day]!));
      }
      final result = check.finish();
      expect(result['mismatched'], 0, reason: '${result['examples']}');
      expect(result['status'], 'match');
      // 本番と同じ形（今の計算の側も本体の窓だけ）でも、全日で一致する。
      final windowed = AnswerDayCheck(data.records, byDay.keys);
      for (final day in byDay.keys.toList()..sort()) {
        windowed.addDay(viaJson(byDay[day]!));
      }
      expect(windowed.finish()['mismatched'], 0);
      // 空振りにならないよう、答え合わせのできた日・候補・当たりがあることを確かめる。
      expect(check.days, greaterThan(days), reason: '2店×ほぼ全日');
      expect(check.candidates, greaterThan(days * 5));
      final last = shiftedDay(days - 1);
      final a = answerCheckFor(data.records, 'saiwaichou', last)!;
      expect(a.hits, isNotEmpty, reason: '当たり（70点以上）の台がある（$last）');
      expect(a.baseCandidates, greaterThan(a.candidates));
      // 新規予測（試験）の候補も、全日で比べて空振りしていない。
      expect(check.exploratory, greaterThan(days * 2));
      expect(result['exploratory'], check.exploratory);
    });
  }

  test('新規予測の候補は前30暦日の記録で決まり、窓の日が欠けると変わる', () {
    final byDay = candidateData(80);
    final data = parsed(byDay);
    var differs = 0, nonEmpty = 0;
    for (var i = 60; i < 80; i++) {
      final d = shiftedDay(i);
      for (final store in ['nagamachiminami', 'saiwaichou']) {
        final rows = [
          for (final r in data.records)
            if (r.day == d && r.store == store) r,
        ];
        final full = exploratoryTexts(rows, data.records);
        if (full.isNotEmpty) nonEmpty++;
        final within30 = [
          for (final r in data.records)
            if (r.day.compareTo(d) <= 0 && r.day.compareTo(minus(d, 30)) >= 0)
              r,
        ];
        expect('${exploratoryTexts(rows, within30)}', '$full', reason: d);
        final gap = [
          for (final r in within30)
            if (r.day != minus(d, 1)) r,
        ];
        if ('${exploratoryTexts(rows, gap)}' != '$full') differs++;
      }
    }
    expect(nonEmpty, greaterThan(10), reason: '候補のある日が多くある');
    expect(differs, greaterThan(0), reason: '前の日が欠けると新規予測が変わる日がある');
  });

  test('窓を前31日で切ると答え合わせが変わる日がある（前61日まで入れる理由）', () {
    final byDay = candidateData(108);
    final data = parsed(byDay);
    var differs = 0;
    for (var i = 70; i < 108; i++) {
      final d = shiftedDay(i);
      final full = answerCheckTexts(
        answerCheckFor(data.records, 'saiwaichou', d),
      );
      final short = [
        for (final r in data.records)
          if (r.day.compareTo(d) <= 0 && r.day.compareTo(minus(d, 31)) >= 0) r,
      ];
      final window = [
        for (final r in data.records)
          if (keepForAnswer(r, d)) r,
      ];
      if ('${answerCheckTexts(answerCheckFor(short, 'saiwaichou', d))}' !=
          '$full') {
        differs++;
      }
      expect(
        '${answerCheckTexts(answerCheckFor(window, 'saiwaichou', d))}',
        '$full',
        reason: d,
      );
    }
    expect(differs, greaterThan(0), reason: '前31日で切ると変わる日がある');
  });

  test('当時保存した候補があれば、両方の側で同じ候補を使い、一致する', () {
    final byDay = candidateData(60);
    final data = parsed(byDay);
    final day = shiftedDay(50);
    final before = shiftedDay(49);
    final racks = [
      for (final r in data.records)
        if (r.store == 'nagamachiminami' && r.day == before) r.rack,
    ]..sort();
    final saved = <String, List<SavedCandidate>>{
      'nagamachiminami|$before': [
        for (final rack in racks.take(4))
          (rack: rack, index: 1.5, variety: false),
      ],
    };
    final check = AnswerDayCheck(
      data.records,
      [day],
      store: 'nagamachiminami',
      saved: saved,
    );
    for (final d in byDay.keys.toList()..sort()) {
      check.addDay(viaJson(byDay[d]!));
    }
    final result = check.finish();
    expect(result['mismatched'], 0, reason: '${result['examples']}');
    expect(result['candidates'], 4);
    final texts = answerCheckTexts(
      answerCheckFor(data.records, 'nagamachiminami', day, saved: saved),
    );
    expect(texts.first, contains('当時の候補'));
  });

  test('窓に足りない日があると答え合わせが変わり、一致しないとして数える', () {
    final byDay = candidateData(80);
    final data = parsed(byDay);
    final targets = [shiftedDay(75), shiftedDay(79)];
    final check = AnswerDayCheck(data.records, targets);
    for (final day in byDay.keys.toList()..sort()) {
      if (day == shiftedDay(74)) continue; // 75日目の「前の日」
      check.addDay(viaJson(byDay[day]!));
    }
    final result = check.finish();
    expect(result['status'], 'mismatch');
    final examples = (result['examples'] as List).cast<Map>();
    expect(examples, isNotEmpty);
    expect(examples.first['day'], shiftedDay(75));
    expect(examples.first['old'], isNot(examples.first['next']));
  });

  test('その日の1台の数値が違えば、その日の答え合わせが一致しない', () {
    final byDay = candidateData(50);
    final data = parsed(byDay);
    final day = shiftedDay(45);
    final changed = {
      for (final e in byDay.entries)
        e.key: (jsonDecode(jsonEncode(e.value)) as List)
            .cast<Map<String, dynamic>>(),
    };
    // 当たりがいつも軽い台を、その日だけ重くする（その日の点数が変わる）。
    final target = changed[day]!.firstWhere(
      (r) => r['store'] == 'nagamachiminami' && r['rack'] == 800,
    );
    target['bb'] = 1;
    target['rb'] = 1;
    final check = AnswerDayCheck(data.records, [day], store: 'nagamachiminami');
    for (final d in changed.keys.toList()..sort()) {
      check.addDay(viaJson(changed[d]!));
    }
    final result = check.finish();
    expect(result['status'], 'mismatch');
    expect(result['store'], 'nagamachiminami');
    final first = (result['examples'] as List).first as Map;
    expect(first['day'], day);
  });

  test('日別キャッシュに対象の日が無ければ、一致しないとして数える', () {
    final byDay = candidateData(40);
    final data = parsed(byDay);
    final check = AnswerDayCheck(data.records, [shiftedDay(39)]);
    for (final day in byDay.keys.toList()..sort()) {
      if (day != shiftedDay(39)) check.addDay(viaJson(byDay[day]!));
    }
    final result = check.finish();
    expect(result['status'], 'mismatch');
    expect(((result['examples'] as List).first as Map)['next'], '日別キャッシュに無し');
  });

  test('前の日の記録が無い日は答え合わせが無く、両方とも空で一致する', () {
    final byDay = candidateData(10);
    final data = parsed(byDay);
    final first = shiftedDay(0);
    expect(answerCheckFor(data.records, 'saiwaichou', first), isNull);
    final check = AnswerDayCheck(data.records, [first]);
    for (final day in byDay.keys.toList()..sort()) {
      check.addDay(viaJson(byDay[day]!));
    }
    final result = check.finish();
    expect(result['status'], 'match');
    expect(result['answer_days'], 0);
  });

  test('読み始める日は対象のいちばん古い日の61日前、対象が無ければ照合しない', () {
    final check = AnswerDayCheck(const [], ['2026-11-30', '2026-11-16']);
    expect(check.from, '2026-09-16');
    expect(AnswerDayCheck(const [], const []).from, isNull);
    expect(AnswerDayCheck(const [], const []).finish()['status'], 'match');
  });

  test('もとの合成データ（2026年1月〜、予想の式の前）でも一致する', () {
    final byDay = synthetic(60);
    final data = parsed(byDay);
    final check = AnswerDayCheck(data.records, byDay.keys, fullCurrent: true);
    for (final day in byDay.keys.toList()..sort()) {
      check.addDay(viaJson(byDay[day]!));
    }
    expect(check.finish()['mismatched'], 0);
  });
}
