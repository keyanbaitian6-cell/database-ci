import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:database_android/capture_health_ui.dart';

void main() {
  testWidgets('選んだ店舗・日だけの欠測理由を表示し、0枚や未確認の工程と区別する', (tester) async {
    final records = [
      {
        'store': 'pscube:c740601:20',
        'day': '2026-10-23',
        'rack': 1,
        'machine': '試験機種',
        'net_medals': 0,
      },
      {
        'store': 'pscube:c740601:20',
        'day': '2026-10-23',
        'rack': 2,
        'machine': '試験機種',
        'net_medals': null,
        'net_capture': {'reason': 'network'},
      },
      {
        'store': 'pscube:c740601:20',
        'day': '2026-10-22',
        'rack': 3,
        'machine': '別の日',
        'net_medals': null,
      },
    ];
    await tester.pumpWidget(
      MaterialApp(
        home: Builder(
          builder: (context) => Scaffold(
            body: TextButton(
              onPressed: () => showCaptureHealth(
                context,
                records: records,
                store: 'pscube:c740601:20',
                day: '2026-10-23',
              ),
              child: const Text('開く'),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('開く'));
    await tester.pumpAndSettle();
    final text = tester
        .widget<Text>(
          find.byWidgetPredicate(
            (w) => w is Text && (w.data?.contains('Google側の処理') ?? false),
          ),
        )
        .data!;
    // P’s CUBEの差枚の取得状況（○台中○台…・未取得の台の一覧）は出さない（2026-11-15 利用者「この表記をすべてからなくしてほしい」）。
    expect(text, isNot(contains('取得済み（0枚')));
    expect(text, isNot(contains('2番 試験機種')));
    expect(text, isNot(contains('3番')));
    expect(text, contains('P-STATION（20スロ）：2026-10-23'));
    expect(text, isNot(contains('P’s CUBE（20スロ）')));
    expect(text, contains('Google側の処理：未確認'));
    expect(text, contains('この端末の読み込み：未確認'));
  });
  testWidgets('端末の診断に入った半角カナの機種名は全角にそろえて出す（点検15）', (tester) async {
    // 照合の「一致しない」例（storage_report.mjs）には保存したままの機種名が入る。
    const lines = [
      '日・機種一覧の日別採点：一致しない台 1件（長町南・12/16・712台。例：ﾏｲｼﾞｬｸﾞﾗｰV 1101番）',
      '翌日候補・★の日別計算（窓内の比較）：一致しない 1件（P-STATION。例：ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3･候補）',
    ];
    await tester.pumpWidget(
      MaterialApp(
        home: Builder(
          builder: (context) => Scaffold(
            body: TextButton(
              onPressed: () => showCaptureHealth(
                context,
                records: const [],
                deviceLines: lines,
              ),
              child: const Text('開く'),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('開く'));
    await tester.pumpAndSettle();
    final text = tester
        .widget<Text>(
          find.byWidgetPredicate(
            (w) => w is Text && (w.data?.contains('日別採点') ?? false),
          ),
        )
        .data!;
    expect(text, contains('例：マイジャグラーV 1101番'));
    expect(text, contains('例：ゴーゴージャグラー3・候補'));
    expect(text, isNot(matches(RegExp(r'[ｦ-ﾟ･]'))));
  });
}
