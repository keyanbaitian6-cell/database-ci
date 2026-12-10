// ベガス名掛丁を日次学習に加えた（2026-12-11 利用者「今日からはじめていって」）。
import 'dart:convert';

import 'package:database_android/daily_learning_fallback.dart';
import 'package:database_android/daily_learning_page.dart';
import 'package:database_android/models.dart';
import 'package:database_android/theme.dart';
import 'package:database_android/viewer_data.dart';
import 'package:database_android/viewer_main.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

Map<String, dynamic> vegasFixture() => {
  'format': 'daily-learning',
  'version': 1,
  'updated_at': '2026-12-11T00:40:00+09:00',
  'status': '長町南：12/11の事前予測は保存済みです／ベガス名掛丁：12/11の事前予測を固定保存しました',
  'days': [
    {
      'target': '2026-12-11',
      'input_day': '2026-12-10',
      'saved_at': '2026-12-11T00:40:00+09:00',
      'groups': [
        {
          'store': 'nagamachiminami',
          'name': 'L北斗の拳',
          'active': 'current',
          'status': '学習済み・将来成績を比較中',
          'selected': [
            ['nagamachiminami', '', 'L北斗の拳', 101],
          ],
        },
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

Map<String, dynamic> legacyFixture() => {
  'format': 'daily-learning',
  'version': 1,
  'updated_at': '2026-12-11T00:40:00+09:00',
  'status': '長町南：12/11の事前予測は保存済みです',
  'days': [
    {
      'target': '2026-12-11',
      'input_day': '2026-12-10',
      'saved_at': '2026-12-11T00:40:00+09:00',
      'groups': [
        {
          'store': 'nagamachiminami',
          'name': 'L北斗の拳',
          'active': 'current',
          'status': '学習済み・将来成績を比較中',
          'selected': [
            ['nagamachiminami', '', 'L北斗の拳', 101],
          ],
        },
      ],
    },
  ],
};

SlotRecord _viewerRecord(String store, int rack) => SlotRecord(
  store: store,
  day: '2026-12-10',
  machine: 'マイジャグラーV',
  rack: rack,
  games: 4000,
  bb: 18,
  rb: 12,
  maxHold: 1200,
);

void main() {
  test('名掛丁の組を日次学習として読める', () {
    expect(dailyStoreNames['vegasnakakecho'], 'ベガス名掛丁');
    final doc = parseDailyLearning(jsonEncode(vegasFixture()));
    expect((doc['days'] as List).length, 1);
  });

  test('新しい読み方を表示側と同じ検査に通し、不合格は今までの読み方へ戻り、正常なdays:[]は戻らない', () async {
    final v2 = jsonEncode(vegasFixture());
    final legacy = jsonEncode(legacyFixture());
    final emptyDays = jsonEncode({
      'format': 'daily-learning',
      'version': 1,
      'updated_at': '2026-12-11T00:40:00+09:00',
      'status': '保存済み',
      'days': <Object>[],
    });
    final calls = <String>[];
    Future<String> legacyRead() async {
      calls.add('legacy');
      return legacy;
    }

    // 正常な v2 と正常な days: [] は戻らず v2 を採用する。
    expect(await pickDailyDocument(() async => v2, legacyRead), v2);
    expect(await pickDailyDocument(() async => emptyDays, legacyRead), emptyDays);
    expect(calls, isEmpty);

    // 不合格のケースはすべて今までの読み方へ戻る。
    final badCases = <Future<String> Function()>[
      // 古いスクリプトのエラー応答
      () async => '{"error":"指定できないファイルです。"}',
      // 空の本文・JSON でない・通信例外
      () async => '',
      () async => 'not json',
      () async => throw StateError('失敗'),
      // version: 2
      () async => jsonEncode({...vegasFixture(), 'version': 2}),
      // days 欠損
      () async {
        final raw = vegasFixture()..remove('days');
        return jsonEncode(raw);
      },
      // status 欠損
      () async {
        final raw = vegasFixture()..remove('status');
        return jsonEncode(raw);
      },
      // updated_at 欠損
      () async {
        final raw = vegasFixture()..remove('updated_at');
        return jsonEncode(raw);
      },
      // 組の不正（active 不正）
      () async {
        final raw = vegasFixture();
        (((raw['days'] as List).first as Map)['groups'] as List).first['active'] =
            'broken';
        return jsonEncode(raw);
      },
      // 組の不正（saved_at にタイムゾーンなし）
      () async {
        final raw = vegasFixture();
        ((raw['days'] as List).first as Map)['saved_at'] = '2026-12-11T00:40:00';
        return jsonEncode(raw);
      },
      // 組の不正（selected の店舗キー不一致）
      () async {
        final raw = vegasFixture();
        (((raw['days'] as List).first as Map)['groups'] as List)
            .first['selected'] = [
          ['saiwaichou', '', 'L北斗の拳', 101],
        ];
        return jsonEncode(raw);
      },
    ];
    for (final bad in badCases) {
      expect(await pickDailyDocument(bad, legacyRead), legacy);
    }
    expect(calls.length, badCases.length);
  });

  testWidgets('名掛丁を選んで候補を出す（機種名は全角にそろえる）', (tester) async {
    tester.view.physicalSize = const Size(1000, 2400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      MaterialApp(
        home: DailyLearningPage(
          store: 'vegasnakakecho',
          now: () => DateTime.parse('2026-12-11T09:00:00+09:00'),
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

  testWidgets('ViewerHomeの実際のボタンからv2を先に読み名掛丁の台番号を出し、歯車を出さない', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(393, 1800));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final v2Text = jsonEncode(vegasFixture());
    final legacyText = jsonEncode(legacyFixture());
    final dailyCalls = <String>[];
    final data = ViewerData(records: [_viewerRecord('vegasnakakecho', 525)]);

    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: ViewerHome(
          initialData: data,
          initialRemote: 'https://script.google.com/macros/s/TEST_VEGAS/exec',
          now: () => DateTime.parse('2026-12-11T09:00:00+09:00'),
          fetchShared: (url, file) async {
            if (file.startsWith('daily-learning')) dailyCalls.add(file);
            if (file == 'daily-learning-v2') return v2Text;
            if (file == 'daily-learning') return legacyText;
            return '';
          },
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('日次学習・採用中の候補').first);
    await tester.pumpAndSettle();

    expect(dailyCalls, ['daily-learning-v2']);
    expect(find.text('525番'), findsOneWidget);
    expect(find.textContaining('マイジャグラーV'), findsWidgets);
    expect(find.byTooltip('読み込み先の設定'), findsNothing);
    expect(tester.takeException(), isNull);
  });

  testWidgets('ViewerHomeの実際のボタンからv2がエラーなら今までの読み方へ戻り、既存店の台番号を出し歯車を出さない', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(393, 1800));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final legacyText = jsonEncode(legacyFixture());
    final dailyCalls = <String>[];
    final data = ViewerData(records: [_viewerRecord('nagamachiminami', 101)]);

    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: ViewerHome(
          initialData: data,
          initialRemote: 'https://script.google.com/macros/s/TEST_LEGACY/exec',
          now: () => DateTime.parse('2026-12-11T09:00:00+09:00'),
          fetchShared: (url, file) async {
            if (file.startsWith('daily-learning')) dailyCalls.add(file);
            if (file == 'daily-learning-v2') {
              return '{"error":"指定できないファイルです。"}';
            }
            if (file == 'daily-learning') return legacyText;
            return '';
          },
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('日次学習・採用中の候補').first);
    await tester.pumpAndSettle();

    expect(dailyCalls, ['daily-learning-v2', 'daily-learning']);
    expect(find.text('101番'), findsOneWidget);
    expect(find.byTooltip('読み込み先の設定'), findsNothing);
    expect(tester.takeException(), isNull);
  });
}
