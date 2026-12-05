import 'dart:convert';

import 'package:database_android/daily_learning_page.dart';
import 'package:database_android/event_candidates_card.dart';
import 'package:database_android/theme.dart';
import 'package:database_android/viewer_data.dart';
import 'package:database_android/viewer_main.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'pscube_viewer_test.dart' as ps_fixture;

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

  // 2026-12-05 レビュー⑩⑪の再発防止（閲覧ページ）。
  test('正規化・AM6時切替・店舗別入力日・取得状況の1行がPC/共有カレンダーと揃う', () {
    expect(normEventName('整列ドリラー取材＊'), normEventName('整列ドリラー取材'));
    expect(normEventName(' ＊4大おススメ＊ '), normEventName('4大オススメ'));
    expect(normEventName('RE evolution'), normEventName('ｒｅ　ｅｖｏｌｕｔｉｏｎ'));
    expect(normEventName('ﾏｲｼﾞｬｸﾞﾗｰⅤ'), normEventName('マイジャグラーV'));
    expect(normEventName('華の日＊'), '華ノ日');
    expect(normEventName('極＊'), '極');
    expect(normEventName('  ＊＊  '), '');
    expect(normEventName(null), '');
    expect(normEventName('A+B'), isNot(normEventName('AB')));

    // 日本時間 AM6:00 切替
    expect(
      eventCandidatesTodayJst(DateTime.parse('2026-12-05T05:59:59+09:00')),
      '2026-12-04',
    );
    expect(
      eventCandidatesTodayJst(DateTime.parse('2026-12-05T06:00:00+09:00')),
      '2026-12-05',
    );

    // 店舗別 input_day / generated_at が日単位より優先されること
    final raw = jsonDecode(_sampleEventJson()) as Map<String, dynamic>;
    final stores = ((raw['days'] as List).first as Map)['stores'] as List;
    (stores[1] as Map)['input_day'] = '2026-12-02';
    (stores[1] as Map)['generated_at'] = '2026-12-03T23:50:00+09:00';
    final doc = EventCandidatesDoc.tryParse(jsonEncode(raw))!;
    final psHit = doc.entryFor('pscube:c740601:20', '2026-12-04')!;
    final nmHit = doc.entryFor('nagamachiminami', '2026-12-04')!;
    expect(psHit.inputDay, '2026-12-03');
    expect(nmHit.inputDay, '2026-12-02');
    expect(nmHit.generatedAt, '2026-12-03T23:50:00+09:00');

    // 取得状況1行
    expect(
      eventCandidatesStatusLine(doc, EventCandidatesStatus.ok),
      contains('PC計算'),
    );
    expect(
      eventCandidatesStatusLine(doc, EventCandidatesStatus.error),
      contains('最新の読み込みに失敗'),
    );
    expect(
      eventCandidatesStatusLine(null, EventCandidatesStatus.error),
      contains('次に読み込むときにまた試します'),
    );
    expect(
      eventCandidatesStatusLine(null, EventCandidatesStatus.none),
      contains('まだ書き出していません'),
    );
  });

  testWidgets('EventCandidatesCard：タグ・バッジ・指標・ミニタグ・注意書きも displayMachineName を通る', (
    tester,
  ) async {
    final doc = EventCandidatesDoc.tryParse(
      jsonEncode({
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
                'store': 'nagamachiminami',
                'event_name': 'ﾊﾞﾗｴﾃｨ週',
                'tags': [
                  {'label': 'ﾊﾞﾗｴﾃｨﾀｸﾞ', 'tone': 'info'},
                ],
                'sections': [
                  {
                    'title': 'ﾊﾞﾗｴﾃｨ候補',
                    'badge': 'ﾊﾞｯｼﾞﾃｽﾄ',
                    'tone': 'strong',
                    'note': 'ﾒﾓﾃｽﾄ',
                    'collapsed': false,
                    'metrics': [
                      {'label': 'ｱｲﾃﾑ', 'value': 'ﾌﾟﾗｽ500', 'tone': 'plus'},
                    ],
                    'racks': [
                      {
                        'rack': 501,
                        'machine': 'ﾏｲｼﾞｬｸﾞﾗｰV',
                        'detail': 'ﾃﾞｰﾀﾃｽﾄ',
                        'tags': ['ﾐﾆﾀｸﾞ'],
                      },
                    ],
                    'groups': <Object>[],
                  },
                ],
                'caveat': 'ﾁｭｳｲﾃｽﾄ',
              },
            ],
          },
        ],
      }),
    )!;
    final hit = doc.entryFor('nagamachiminami', '2026-12-04')!;
    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: Scaffold(
          body: ListView(
            children: [
              EventCandidatesCard(hit: hit, currentEventName: 'バラエティ週＊'),
            ],
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    for (final t in _allRenderedTexts(tester)) {
      expect(_halfKana.hasMatch(t), isFalse, reason: '半角カナが残存: $t');
    }
    expect(find.text('バラエティタグ'), findsOneWidget);
    expect(find.text('バッジテスト'), findsOneWidget);
    expect(find.text('ミニタグ'), findsOneWidget);
    expect(find.textContaining('チュウイテスト'), findsOneWidget);
    // 半角カナ・末尾＊の違いではズレ警告を出さない
    expect(
      find.byKey(const ValueKey('event-candidates-stale-notice')),
      findsNothing,
    );
  });

  testWidgets('DailyLearningPage：メルヘン台番は外部リンクを開き、別サイト店切替で誤って「消された」を出さない', (
    tester,
  ) async {
    final now = DateTime.parse('2026-12-04T07:00:00+09:00');
    final opened = <String>[];
    final loadedCallbacks = <EventCandidatesStatus>[];
    final meruhenData = ViewerData.parse(
      jsonEncode({
        'format': 'database-backup',
        'version': 1,
        'exported_at': '2026-12-04T00:10:00+09:00',
        'records': [
          {
            'store': 'nagamachiminami',
            'day': '2026-12-03',
            'machine': 'マイジャグラーV',
            'rack': 501,
            'games': 3500,
            'bb': 10,
            'rb': 14,
            'max_hold': 900,
            'jo_net': -700,
          },
        ],
        'date_events': [
          {
            'store': 'nagamachiminami',
            'day': '2026-12-04',
            'name': 'バラエティ週',
            'updated_at': '2026-12-03T20:00:00+09:00',
          },
        ],
      }),
    );
    expect(viewerHasEventsForStore(meruhenData, 'nagamachiminami'), isTrue);
    expect(viewerHasEventsForStore(meruhenData, 'pscube:c740601:20'), isFalse);

    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: DailyLearningPage(
          store: 'nagamachiminami',
          now: () => now,
          openSite: (url) {
            opened.add(url);
            return true;
          },
          load: () async => _sampleDailyLearningJson(),
          loadEventCandidates: () async => _sampleEventJson(),
          onEventCandidatesLoaded: (_, _, st) => loadedCallbacks.add(st),
          eventNameFor: (s, d) => viewerHasEventsForStore(meruhenData, s)
              ? (meruhenData.dateEventFor(s, d)?.name ?? '')
              : null,
          eventUpdatedAtFor: (s, d) => viewerHasEventsForStore(meruhenData, s)
              ? meruhenData.dateEventFor(s, d)?.updatedAt
              : null,
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(loadedCallbacks, [EventCandidatesStatus.ok]);

    // 長町南の501番タップ → メルヘン外部リンクを開く
    final card = find.byKey(
      const ValueKey('event-candidates-card-nagamachiminami-2026-12-04'),
    );
    await tester.tap(find.descendant(of: card, matching: find.text('501番')));
    await tester.pump();
    expect(opened, hasLength(1));
    expect(
      opened.first,
      contains('meruhenworld.pt.teramoba2.com/nagamachiminami/standgraph/?rack_no=501&target_date=2026-12-04'),
    );

    // 店舗をP-STATIONへ切り替えても「消されています」誤警告が出ないこと
    await tester.tap(find.byType(DropdownButtonFormField<String>).first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('P-STATION').last);
    await tester.pumpAndSettle();
    expect(
      find.byKey(
        const ValueKey('event-candidates-card-pscube:c740601:20-2026-12-04'),
      ),
      findsOneWidget,
    );
    expect(
      find.byKey(const ValueKey('event-candidates-stale-notice')),
      findsNothing,
    );
  });

  testWidgets('ViewerHome：P-STATION日の画面は重複注記を隠し、取得状況・カレンダーにも注目候補を出す', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(393, 2400));
    addTearDown(() => tester.binding.setSurfaceSize(null));

    // P-STATION 12/04 データ（翌日 12/05 は5のつく日 → 通常は pscubeCalendarNoteWidgets が出る）
    final rawPs = ps_fixture.fixture(rate: '20');
    final last = DateTime.parse('2026-12-04');
    for (final r in (rawPs['records'] as List).cast<Map<String, dynamic>>()) {
      final ago = DateTime(2026, 10, 1).difference(DateTime.parse(r['day'] as String)).inDays;
      final day = last.subtract(Duration(days: ago)).toIso8601String().substring(0, 10);
      final rack = r['rack'] as int;
      r['day'] = day;
      r['machine'] = 'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3';
      r['detail_url'] =
          'https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c740601/cgi-bin/nc-v06-001.php?cd_dai=$rack#${day.replaceAll('-', '')}';
    }
    ((rawPs['machines'] as List).first as Map<String, dynamic>)['machine'] =
        'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3';
    final psData = ViewerData.parse(jsonEncode(rawPs));
    expect(viewerHasEventsForStore(psData, 'pscube:c740601:20'), isTrue);
    expect(viewerHasEventsForStore(psData, 'nagamachiminami'), isFalse);

    // 1) 12/05 のイベント別候補があるとき：pscubeCalendarNoteWidgets（旧暦注記）は重複させず非表示
    final psDoc = EventCandidatesDoc.tryParse(
      jsonEncode({
        'format': 'event-candidates',
        'version': 1,
        'updated_at': '2026-12-05T00:35:00+09:00',
        'days': [
          {
            'target': '2026-12-05',
            'input_day': '2026-12-04',
            'generated_at': '2026-12-05T00:35:00+09:00',
            'stores': [
              {
                'store': 'pscube:c740601:20',
                'event_name': '5のつく日',
                'tags': [
                  {'label': '5のつく日', 'tone': 'strong'},
                ],
                'sections': [
                  {
                    'title': 'ゴーゴージャグラー3注目',
                    'badge': '最優先',
                    'tone': 'strong',
                    'note': '5のつく日候補',
                    'collapsed': false,
                    'metrics': <Object>[],
                    'racks': [
                      {
                        'rack': 1301,
                        'machine': 'ゴーゴージャグラー3',
                        'detail': '前日 5,000G',
                        'tags': ['最優先'],
                      },
                    ],
                    'groups': <Object>[],
                  },
                ],
                'caveat': '参考候補です。',
              },
            ],
          },
        ],
      }),
    )!;

    final opened = <String>[];
    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: ViewerHome(
          initialData: psData,
          initialEventCandidates: psDoc,
          initialEventCandidatesStatus: EventCandidatesStatus.ok,
          now: () => DateTime.parse('2026-12-05T05:30:00+09:00'),
          openSite: (u) {
            opened.add(u);
            return true;
          },
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(
      find.byKey(
        const ValueKey('event-candidates-card-pscube:c740601:20-2026-12-05'),
      ),
      findsOneWidget,
    );
    expect(find.byKey(const ValueKey('pscube-calendar-note-0')), findsNothing);

    // 2) 「更新・差枚の取得状況」にイベント別候補の1行が出ること
    await tester.tap(find.text('更新・差枚の取得状況'));
    await tester.pumpAndSettle();
    expect(find.textContaining('イベント別の注目候補：PC計算'), findsOneWidget);
    await tester.tap(find.text('閉じる'));
    await tester.pumpAndSettle();

    // 3) イベントカレンダーを開くと、AM6時前（12/05 05:30）は12/04が「今日」、12/05が「明日」としてカードが出る
    await tester.tap(find.text('イベントカレンダー'));
    await tester.pumpAndSettle();
    expect(find.textContaining('明日 12月5日'), findsOneWidget);

    // 4) イベント別候補が無いときは従来の pscubeCalendarNoteWidgets が出る
    await tester.pumpWidget(
      MaterialApp(
        key: const ValueKey('app-ps-no-ec'),
        theme: buildAppTheme(),
        home: ViewerHome(
          key: const ValueKey('viewer-ps-no-ec'),
          initialData: psData,
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('pscube-calendar-note-0')), findsOneWidget);
  });

  testWidgets('ViewerHome：メルヘンのイベントカレンダーでAM6時切替と外部リンクが動く', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(393, 1800));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    final meruhenData = ViewerData.parse(
      jsonEncode({
        'format': 'database-backup',
        'version': 1,
        'exported_at': '2026-12-04T00:10:00+09:00',
        'records': [
          {
            'store': 'nagamachiminami',
            'day': '2026-12-03',
            'machine': 'マイジャグラーV',
            'rack': 501,
            'games': 3500,
            'bb': 10,
            'rb': 14,
            'max_hold': 900,
            'jo_net': -700,
          },
        ],
      }),
    );
    final doc = EventCandidatesDoc.tryParse(_sampleEventJson())!;
    final opened = <String>[];
    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: ViewerHome(
          initialData: meruhenData,
          initialEventCandidates: doc,
          initialEventCandidatesStatus: EventCandidatesStatus.ok,
          now: () => DateTime.parse('2026-12-04T06:00:00+09:00'),
          openSite: (u) {
            opened.add(u);
            return true;
          },
        ),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('イベントカレンダー'));
    await tester.pumpAndSettle();
    final card = find.byKey(
      const ValueKey('event-candidates-card-nagamachiminami-2026-12-04'),
    );
    final rackFinder = find.descendant(of: card, matching: find.text('501番'));
    await tester.scrollUntilVisible(
      rackFinder,
      200,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.pumpAndSettle();
    expect(find.textContaining('今日 12月4日'), findsOneWidget);
    await tester.tap(rackFinder);
    await tester.pump();
    expect(opened, hasLength(1));
    expect(
      opened.first,
      contains('meruhenworld.pt.teramoba2.com/nagamachiminami/standgraph/?rack_no=501&target_date=2026-12-04'),
    );
  });
}
