import 'dart:convert';

import 'package:database_android/daily_learning_page.dart';
import 'package:database_android/event_candidates_card.dart';
import 'package:database_android/theme.dart';
import 'package:database_android/viewer_data.dart';
import 'package:database_android/viewer_main.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

final _halfKana = RegExp(r'[｡-ﾟ]');

String _sampleEventJson() => jsonEncode({
  'format': 'event-candidates',
  'version': 1,
  'updated_at': '2026-12-04T00:35:00+09:00',
  'days': [
    {
      'target': '2026-12-04',
      'input_day': '2026-12-03',
      'generated_at': '2026-12-04T00:35:00+09:00',
      'stores': [
        {
          'store': 'pscube:c740601:20',
          'event_name': '整列ドリラー取材',
          'tags': [
            {'label': '整列ドリラー取材', 'tone': 'info'},
          ],
          'sections': [
            {
              'title': '設置ちょうど3台機種（全台系候補・1機種）',
              'badge': '前向き検証中',
              'tone': 'strong',
              'note': '4・9欠番と500G未満台も含めて自動抽出しています。',
              'collapsed': false,
              'metrics': <Object>[],
              'racks': <Object>[],
              'groups': [
                {
                  'title': 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF',
                  'racks': [1233, 1235, 1236],
                  'machine': 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF',
                  'detail': '直近3日合計 -1,500枚・日次候補 2/3台',
                  'tags': ['設置3台', '採用2台'],
                },
              ],
            },
            {
              'title': '整列取材の立ち回り注意',
              'badge': '注意',
              'tone': 'caution',
              'note': '非対象台は弱めのメリハリ傾向でした。',
              'collapsed': true,
              'metrics': <Object>[],
              'racks': <Object>[],
              'groups': <Object>[],
            },
          ],
          'caveat': '過去の記録に基づく参考候補です。既存の採点・翌日候補・日次学習の判定には入っていません。',
        },
        {
          'store': 'nagamachiminami',
          'event_name': 'バラエティ週',
          'tags': [
            {'label': 'バラエティ週', 'tone': 'info'},
          ],
          'sections': [
            {
              'title': '島ブロック別の週内状況',
              'badge': '週内状況',
              'tone': 'info',
              'note': '今週の島別実績',
              'collapsed': false,
              'metrics': [
                {
                  'label': '500番台（A・BT）',
                  'value': '平均+250枚・+3千超 2機種',
                  'tone': 'plus',
                },
              ],
              'racks': <Object>[],
              'groups': <Object>[],
            },
            {
              'title': 'バラエティ注目候補（参考）',
              'badge': '参考（探索）',
              'tone': 'strong',
              'note': '島ブロック別の注目台',
              'collapsed': false,
              'metrics': <Object>[],
              'racks': [
                {
                  'rack': 501,
                  'machine': 'ﾏｲｼﾞｬｸﾞﾗｰV',
                  'detail': '前日 3,500G・-700枚・週+3千未達',
                  'tags': ['500番台', '高稼働不発'],
                },
              ],
              'groups': <Object>[],
            },
          ],
          'caveat': '過去の記録に基づく参考候補です。',
        },
      ],
    },
  ],
});

String _sampleDailyLearningJson() => jsonEncode({
  'format': 'daily-learning',
  'version': 1,
  'status': '長町南：12/4の事前予測は保存済みです',
  'updated_at': '2026-12-04T00:30:00+09:00',
  'days': [
    {
      'target': '2026-12-04',
      'input_day': '2026-12-03',
      'saved_at': '2026-12-04T00:30:00+09:00',
      'version': 'test',
      'groups': [
        {
          'store': 'nagamachiminami',
          'name': 'バラエティ',
          'active': 'current',
          'status': '学習済み・将来成績を比較中',
          'saved_at': '2026-12-04T00:30:00+09:00',
          'selected': [
            ['nagamachiminami', '', 'ﾏｲｼﾞｬｸﾞﾗｰV', 501],
          ],
          'current': [
            ['nagamachiminami', '', 'ﾏｲｼﾞｬｸﾞﾗｰV', 501],
          ],
          'learned': [
            ['nagamachiminami', '', 'ﾏｲｼﾞｬｸﾞﾗｰV', 501],
          ],
        },
      ],
    },
  ],
});

List<String> _allRenderedTexts(WidgetTester tester) {
  final out = <String>[];
  for (final widget in tester.allWidgets) {
    if (widget is Text) {
      if (widget.data != null) out.add(widget.data!);
      if (widget.textSpan != null) out.add(widget.textSpan!.toPlainText());
    } else if (widget is RichText) {
      out.add(widget.text.toPlainText());
    }
  }
  return out;
}

void main() {
  test('EventCandidatesDoc.tryParse は正常JSONを復元し、旧GASエラーや破損JSONは静かにnullを返す', () {
    expect(EventCandidatesDoc.tryParse(null), isNull);
    expect(EventCandidatesDoc.tryParse(''), isNull);
    expect(EventCandidatesDoc.tryParse('{broken'), isNull);
    expect(EventCandidatesDoc.tryParse('{"error":"指定できないファイルです。"}'), isNull);
    expect(nextIsoDay('2026-12-31'), '2027-01-01');
    expect(nextIsoDay('invalid'), isNull);

    final doc = EventCandidatesDoc.tryParse(_sampleEventJson());
    expect(doc, isNotNull);
    expect(doc!.entryFor('pscube:c740601:20', '2026-12-04'), isNotNull);
    expect(doc.entryFor('nagamachiminami', '2026-12-04'), isNotNull);
    expect(doc.entryFor('saiwaichou', '2026-12-04'), isNull);
    expect(doc.entryFor('nagamachiminami', '2026-12-05'), isNull);
  });

  testWidgets('EventCandidatesCard：半角カナ0文字・台番タップ・折りたたみ・イベント名変更注意が正しく動く', (
    tester,
  ) async {
    final doc = EventCandidatesDoc.tryParse(_sampleEventJson())!;
    final tapped = <int>[];
    final hitPs = doc.entryFor('pscube:c740601:20', '2026-12-04')!;

    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: Scaffold(
          body: ListView(
            children: [
              EventCandidatesCard(
                hit: hitPs,
                headingPrefix: '翌日',
                currentEventName: '別のイベント名',
                onTapRack: tapped.add,
              ),
            ],
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    // 半角カナが1文字も出ていないこと
    final texts = _allRenderedTexts(tester);
    for (final t in texts) {
      expect(_halfKana.hasMatch(t), isFalse, reason: '半角カナが残存: $t');
    }
    expect(find.text('L スマスロ東京リベンジャーズ ZF'), findsOneWidget);
    expect(
      find.byKey(const ValueKey('event-candidates-stale-notice')),
      findsOneWidget,
    );
    // 折りたたみセクションの本文は初期非表示、タップで表示
    expect(find.text('非対象台は弱めのメリハリ傾向でした。'), findsNothing);
    await tester.tap(find.text('整列取材の立ち回り注意'));
    await tester.pumpAndSettle();
    expect(find.text('非対象台は弱めのメリハリ傾向でした。'), findsOneWidget);

    // グループ内の台番チップタップ
    await tester.tap(find.text('1233番'));
    await tester.pump();
    expect(tapped, [1233]);
  });

  testWidgets('DailyLearningPage：イベント別候補カードが機種一覧より上に表示され、旧GASエラーでも壊れない', (
    tester,
  ) async {
    final now = DateTime.parse('2026-12-04T07:00:00+09:00');
    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: DailyLearningPage(
          store: 'nagamachiminami',
          now: () => now,
          load: () async => _sampleDailyLearningJson(),
          loadEventCandidates: () async => _sampleEventJson(),
          eventNameFor: (_, _) => 'バラエティ週',
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(
      find.byKey(
        const ValueKey('event-candidates-card-nagamachiminami-2026-12-04'),
      ),
      findsOneWidget,
    );
    // イベント名一致のためズレ注意は出ない
    expect(
      find.byKey(const ValueKey('event-candidates-stale-notice')),
      findsNothing,
    );
    for (final t in _allRenderedTexts(tester)) {
      expect(_halfKana.hasMatch(t), isFalse, reason: '半角カナが残存: $t');
    }

    // 旧GASエラー応答でも日次学習本体が正常に表示され、イベント別カードは出ないこと
    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: DailyLearningPage(
          key: const ValueKey('daily-old-gas'),
          store: 'nagamachiminami',
          now: () => now,
          load: () async => _sampleDailyLearningJson(),
          loadEventCandidates: () async => '{"error":"指定できないファイルです。"}',
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('バラエティ'), findsOneWidget);
    expect(find.text('イベント別の注目候補（参考）'), findsNothing);
  });

  testWidgets('ViewerHome：該当日だけイベント別候補が表示され、非該当日は非表示＆台番タップで詳細遷移', (
    tester,
  ) async {
    final rawBackup = jsonEncode({
      'format': 'database-backup',
      'version': 1,
      'exported_at': '2026-12-04T00:10:00+09:00',
      'records': [
        {
          'store': 'nagamachiminami',
          'day': '2026-12-03',
          'machine': 'ﾏｲｼﾞｬｸﾞﾗｰV',
          'rack': 501,
          'games': 3500,
          'bb': 10,
          'rb': 14,
          'max_hold': 900,
          'jo_net': -700,
        },
        {
          'store': 'saiwaichou',
          'day': '2026-12-03',
          'machine': 'ﾏｲｼﾞｬｸﾞﾗｰV',
          'rack': 701,
          'games': 4000,
          'bb': 14,
          'rb': 14,
          'max_hold': 1200,
          'jo_net': 400,
        },
      ],
    });
    final data = ViewerData.parse(rawBackup);
    final doc = EventCandidatesDoc.tryParse(_sampleEventJson())!;

    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: ViewerHome(initialData: data, initialEventCandidates: doc),
      ),
    );
    await tester.pumpAndSettle();

    // 長町南（12/3選択 → 翌日12/4がバラエティ週該当）にカードが表示される
    final cardFinder = find.byKey(
      const ValueKey('event-candidates-card-nagamachiminami-2026-12-04'),
    );
    final rackFinder = find.descendant(
      of: cardFinder,
      matching: find.text('501番'),
    );
    await tester.scrollUntilVisible(
      rackFinder,
      200,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.pumpAndSettle();
    expect(cardFinder, findsOneWidget);
    expect(rackFinder, findsOneWidget);
    for (final t in _allRenderedTexts(tester)) {
      expect(_halfKana.hasMatch(t), isFalse, reason: '半角カナが残存: $t');
    }

    // 501番のタイルをタップすると台の画面へ実際に遷移する
    await tester.tap(rackFinder);
    await tester.pumpAndSettle();
    expect(find.byType(BackButton), findsOneWidget);
    expect(find.textContaining('501番'), findsWidgets);

    // 戻って非該当店舗（幸町）はイベント別候補カードが出ないことも確認
    final saiwaiData = ViewerData.parse(
      jsonEncode({
        'format': 'database-backup',
        'version': 1,
        'exported_at': '2026-12-04T00:10:00+09:00',
        'records': [
          {
            'store': 'saiwaichou',
            'day': '2026-12-03',
            'machine': 'ﾏｲｼﾞｬｸﾞﾗｰV',
            'rack': 701,
            'games': 4000,
            'bb': 14,
            'rb': 14,
            'max_hold': 1200,
            'jo_net': 400,
          },
        ],
      }),
    );
    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: ViewerHome(
          key: const ValueKey('viewer-saiwai'),
          initialData: saiwaiData,
          initialEventCandidates: doc,
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('イベント別の注目候補（参考）'), findsNothing);
  });

  // 2026-12-05 レビュー③④⑤'の再発防止（iPhone閲覧ページ）。
  test('読み込みの状態と、イベントがあるのにカードが無い理由（該当なしは黙る）', () {
    expect(
      eventCandidatesStatusOf(_sampleEventJson()),
      EventCandidatesStatus.ok,
    );
    expect(
      eventCandidatesStatusOf('{"error":"イベント別候補の出力はまだありません"}'),
      EventCandidatesStatus.none,
    );
    expect(
      eventCandidatesStatusOf('{"error":"イベント別候補の保存先または形式を確認してください"}'),
      EventCandidatesStatus.error,
    );
    expect(eventCandidatesStatusOf('<html>'), EventCandidatesStatus.error);
    final doc = EventCandidatesDoc.tryParse(_sampleEventJson());
    String? notice(
      EventCandidatesDoc? d,
      EventCandidatesStatus? st,
      String? name,
      String? at, {
      String store = 'saiwaichou',
    }) => eventCandidatesNoticeText(
      doc: d,
      status: st,
      store: store,
      targetDay: '2026-12-04',
      eventName: name,
      eventUpdatedAt: at,
    );
    expect(
      notice(doc, EventCandidatesStatus.ok, '華の日', '2026-12-04T10:00:00+09:00'),
      contains('より後に入力されました'),
    );
    expect(
      notice(doc, EventCandidatesStatus.ok, '華の日', '2026-12-03T10:00:00+09:00'),
      isNull,
    );
    expect(notice(doc, EventCandidatesStatus.ok, null, null), isNull);
    expect(notice(doc, EventCandidatesStatus.ok, '', null), isNull);
    expect(
      notice(null, EventCandidatesStatus.none, '華の日', null),
      contains('まだ注目候補を書き出していません'),
    );
    expect(
      notice(null, EventCandidatesStatus.error, '華の日', null),
      contains('読み込めませんでした'),
    );
    expect(
      notice(
        doc,
        EventCandidatesStatus.none,
        '整列ドリラー取材',
        '2026-12-05T00:00:00+09:00',
        store: 'pscube:c740601:20',
      ),
      isNull,
      reason: 'カードがある日は理由を出さない',
    );
  });

  testWidgets('カード：消したイベント・入力日の違い・保存分の表示を出し、同じ名前なら注意しない', (tester) async {
    final doc = EventCandidatesDoc.tryParse(_sampleEventJson())!;
    final hit = doc.entryFor('pscube:c740601:20', '2026-12-04')!;
    Future<void> show(Widget card) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: buildAppTheme(),
          home: Scaffold(body: ListView(children: [card])),
        ),
      );
      await tester.pumpAndSettle();
    }

    await show(
      EventCandidatesCard(
        hit: hit,
        currentEventName: '整列ドリラー取材',
        viewDay: '2026-12-03',
      ),
    );
    expect(
      find.byKey(const ValueKey('event-candidates-stale-notice')),
      findsNothing,
    );
    expect(
      find.byKey(const ValueKey('event-candidates-input-notice')),
      findsNothing,
    );
    expect(find.textContaining('12/3までのデータ'), findsOneWidget);

    await show(
      EventCandidatesCard(
        hit: hit,
        currentEventName: '',
        viewDay: '2026-12-02',
        stale: true,
      ),
    );
    expect(find.textContaining('イベントがPC計算のあとで消されています'), findsOneWidget);
    expect(
      find.textContaining('12/3までのデータで計算しています（この日のデータは使っていません）'),
      findsOneWidget,
    );
    expect(find.textContaining('最新の読み込みに失敗・保存分'), findsOneWidget);
  });
}
