// サイトセブンで「データのない台」だった日の1行（2026-12-07）。共有カレンダー（tool/test_absent_days.mjs）と同じ文。
import 'dart:convert';

import 'package:database_android/pscube_absent_days.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('P-STATIONのその日だけ1行を出す', () {
    final days = parsePscubeAbsentDays(jsonEncode({
      'format': 'pscube-absent-days',
      'version': 1,
      'store': 'pscube:c740601:20',
      'days': [
        {'day': '2026-12-06', 'machines': 23, 'racks': 69},
        {'day': 'x', 'machines': 1, 'racks': 1},
        {'day': '2026-12-05', 'machines': 0, 'racks': 0},
      ],
    }));
    expect(days, {
      '2026-12-06': 'サイトにデータが無い台：23機種・69台（取り込んでいません）',
    });
  });

  test('古いスクリプトの返事・形の違う文書・ほかの店は読まない', () {
    expect(parsePscubeAbsentDays('{"error":"指定できないファイルです。"}'), isEmpty);
    expect(parsePscubeAbsentDays('not json'), isEmpty);
    expect(parsePscubeAbsentDays(jsonEncode({
      'format': 'pscube-absent-days',
      'version': 1,
      'store': 'saiwaichou',
      'days': [
        {'day': '2026-12-06', 'machines': 1, 'racks': 1},
      ],
    })), isEmpty);
  });
}
