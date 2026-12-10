import 'dart:convert';

import 'package:database_android/capture_health.dart';
import 'package:database_android/daily_learning_page.dart';
import 'package:database_android/excluded_machines.dart';
import 'package:database_android/home_widget.dart';
import 'package:database_android/list_views.dart';
import 'package:database_android/models.dart';
import 'package:database_android/pscube_suffix.dart';
import 'package:database_android/rack_site_link.dart';
import 'package:database_android/viewer_data.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('ベガスベガス名掛丁店の店舗名・短縮名・対象外なし・台リンクがそろう', () {
    expect(storeNames['vegasnakakecho'], 'ベガスベガス名掛丁店');
    expect(storeDisplayName('vegasnakakecho'), 'ベガスベガス名掛丁店');
    expect(storeShortName('vegasnakakecho'), 'ベガス名掛丁');
    expect(homeWidgetStoreLabel('vegasnakakecho'), 'ベガス名掛丁');

    expect(isExcludedMachine('vegasnakakecho', 'マイジャグラーV'), isFalse);
    expect(isExcludedMachine('vegasnakakecho', '沖ドキ！GOLD'), isFalse);
    expect(isHiddenMachine('vegasnakakecho', '聖闘士星矢 海皇覚醒'), isFalse);

    final now = DateTime.parse('2026-12-10T10:00:00+09:00');
    expect(
      rackSiteUrl('vegasnakakecho', 348, '2026-12-09', now),
      'https://vegasmobile.pt.teramoba2.com/hl-117/standgraph/?rack_no=348&target_date=2026-12-09',
    );

    final lines = updateStatusLines(
      {
        'version': 1,
        'writes': [
          {
            'source': 'pc',
            'at': '2026-12-10T01:00:00+09:00',
            'drive_at': '2026-12-10T01:01:00+09:00',
            'stores': [
              {'store': 'vegasnakakecho', 'day': '2026-12-09', 'count': 294},
            ],
          },
        ],
      },
      exportedAt: '2026-12-10T01:05:00+09:00',
    );
    expect(lines.any((l) => l.contains('ベガス名掛丁 2026-12-09・294台')), isTrue);
  });

  test('末尾別データまとめがベガス名掛丁でも有効で0〜9とゾロ目を集計する', () {
    expect(hasSuffixPage('vegasnakakecho'), isTrue);
    expect(suffixesFor('vegasnakakecho'), meruhenSuffixes);
    expect(isZoromeAt('vegasnakakecho', 344), isTrue);

    final records = [
      SlotRecord(
        store: 'vegasnakakecho',
        day: '2026-12-09',
        machine: 'L北斗の拳',
        rack: 344,
        games: 5000,
        bb: 30,
        rb: 10,
        maxHold: 2000,
        graph: const GraphMeasurement(
          baselineY: 200.5,
          peakY: 110.5,
          troughY: 200.5,
          endY: 110.5,
          curve: [
            [0, 200.5],
            [100, 110.5],
          ],
        ),
      ),
      SlotRecord(
        store: 'vegasnakakecho',
        day: '2026-12-09',
        machine: 'L北斗の拳',
        rack: 349,
        games: 4000,
        bb: 15,
        rb: 8,
        maxHold: 1000,
      ),
    ];
    final report = summarizePscubeSuffixes(
      records,
      store: 'vegasnakakecho',
      day: '2026-12-09',
    );
    expect(report.records, 2);
    expect(report.summaries.firstWhere((s) => s.suffix == 4).records, 1);
    expect(report.summaries.firstWhere((s) => s.suffix == 9).records, 1);
    expect(report.summaries.firstWhere((s) => s.isZorome).records, 1);
  });

  test('ViewerData.parseがベガス名掛丁の記録・イベント・🌈を読み込める', () {
    final doc = {
      'format': 'database-backup',
      'version': 1,
      'source': 'pc-viewer',
      'exported_at': '2026-12-10T01:00:00+09:00',
      'records': [
        {
          'store': 'vegasnakakecho',
          'kind_code': 21,
          'day': '2026-12-09',
          'machine': 'マイジャグラーV',
          'rack': 348,
          'games': 6000,
          'bb': 25,
          'rb': 22,
          'max_hold': 2000,
          'rainbow': true,
          'rainbow_at': '2026-12-09T23:55:00+09:00',
        },
      ],
      'date_events': [
        {
          'store': 'vegasnakakecho',
          'day': '2026-12-09',
          'name': '特定日',
          'updated_at': '2026-12-09T10:00:00+09:00',
        },
      ],
    };
    final parsed = ViewerData.parse(jsonEncode(doc));
    expect(parsed.records, hasLength(1));
    expect(parsed.records.single.store, 'vegasnakakecho');
    expect(parsed.records.single.rainbow, isTrue);
    expect(parsed.dateEventFor('vegasnakakecho', '2026-12-09')?.name, '特定日');
    expect(viewerStoreNames(parsed.records)['vegasnakakecho'], 'ベガスベガス名掛丁店');
  });

  testWidgets('日次学習画面をベガス名掛丁選択中から開くと名掛丁で開く（候補が無ければ候補なしと出し、落ちない）', (tester) async {
    final doc = jsonEncode({
      'format': 'daily-learning',
      'version': 1,
      'updated_at': '2026-12-10T01:00:00+09:00',
      'status': '長町南：完了',
      'days': [
        {
          'target': '2026-12-10',
          'saved_at': '2026-12-10T00:30:00+09:00',
          'groups': [
            {
              'store': 'nagamachiminami',
              'name': 'L北斗の拳',
              'active': 'current',
              'status': '従来方式',
              'selected': [
                ['nagamachiminami', '2026-12-09', 'L北斗の拳', 501],
              ],
            },
          ],
        },
      ],
    });
    await tester.pumpWidget(
      MaterialApp(
        home: DailyLearningPage(
          store: 'vegasnakakecho',
          records: const [],
          load: () async => doc,
          now: () => DateTime.parse('2026-12-10T10:00:00+09:00'),
        ),
      ),
    );
    await tester.pumpAndSettle();
    // 2026-12-11 利用者「今日からはじめていって」で名掛丁も日次学習の対象にした（前は既存の店へ戻していた）。
    expect(find.text('ベガス名掛丁'), findsWidgets);
    expect(find.text('501番'), findsNothing);
    expect(tester.takeException(), isNull);
  });
}
