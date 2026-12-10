// ベガス名掛丁を日次学習に加えた（2026-12-11 利用者「今日からはじめていって」）。
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:database_android/daily_learning_fallback.dart';
import 'package:database_android/daily_learning_page.dart';

Map<String, dynamic> vegasFixture() => {
  'format': 'daily-learning',
  'version': 1,
  'updated_at': '2026-12-11T00:40:00+09:00',
  'status': 'ベガス名掛丁：12/11の事前予測を固定保存しました',
  'days': [
    {
      'target': '2026-12-11',
      'input_day': '2026-12-10',
      'saved_at': '2026-12-11T00:40:00+09:00',
      'groups': [
        {
          'store': 'vegasnakakecho',
          'name': 'ﾏｲｼﾞｬｸﾞﾗｰV',
          'active': 'current',
          'status': '学習データ不足・従来方式',
          'selected': [
            ['vegasnakakecho', '', 'ﾏｲｼﾞｬｸﾞﾗｰV', 525],
          ],
        },
      ],
    },
  ],
};

void main() {
  test('名掛丁の組を日次学習として読める', () {
    expect(dailyStoreNames['vegasnakakecho'], 'ベガス名掛丁');
    final doc = parseDailyLearning(jsonEncode(vegasFixture()));
    expect((doc['days'] as List).length, 1);
  });

  test('新しい読み方を先に使い、Googleのスクリプトが古ければ今までの読み方へ戻る', () async {
    final v2 = jsonEncode(vegasFixture());
    const legacy = '{"format":"daily-learning","legacy":true}';
    final calls = <String>[];
    Future<String> legacyRead() async {
      calls.add('legacy');
      return legacy;
    }

    expect(await pickDailyDocument(() async => v2, legacyRead), v2);
    expect(calls, isEmpty);
    // 古いスクリプトは知らない名前に {"error":"指定できないファイルです。"} を返す。
    expect(
      await pickDailyDocument(
        () async => '{"error":"指定できないファイルです。"}',
        legacyRead,
      ),
      legacy,
    );
    expect(
      await pickDailyDocument(() async => throw StateError('失敗'), legacyRead),
      legacy,
    );
    expect(await pickDailyDocument(() async => 'not json', legacyRead), legacy);
    expect(calls.length, 3);
  });

  testWidgets('名掛丁を選んで候補を出す（機種名は全角にそろえる）', (tester) async {
    tester.view.physicalSize = const Size(1000, 2400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      MaterialApp(
        home: DailyLearningPage(
          store: 'vegasnakakecho',
          load: () async => jsonEncode(vegasFixture()),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('ベガス名掛丁'), findsWidgets);
    expect(find.text('525番'), findsOneWidget);
    expect(find.textContaining('ﾏｲｼﾞｬｸﾞﾗｰ'), findsNothing);
    expect(find.textContaining('マイジャグラー'), findsWidgets);
    expect(tester.takeException(), isNull);
  });
}
