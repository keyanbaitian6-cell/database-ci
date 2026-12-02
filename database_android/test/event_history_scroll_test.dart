// イベント履歴（閲覧ページの並べ方）で機種のデータを開いて戻ったときの位置（2026-12-01 利用者「閲覧ブラウザでバラエティの
// 各機種のデータ見て、もどったら1番下にいく。しかも上に戻るボタンもない」）。
import 'package:database_android/event_history.dart';
import 'package:database_android/event_history_model.dart';
import 'package:database_android/models.dart';
import 'package:database_android/viewer_data.dart';
import 'package:database_android/viewer_pages.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const monday = '2026-11-30';
  final names = [for (var i = 0; i < 30; i++) '機種${i.toString().padLeft(2, '0')}'];

  Future<void> pumpHistory(WidgetTester tester) async {
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = const Size(390, 844);
    addTearDown(tester.view.reset);
    final base = <String, dynamic>{
      'version': 2,
      'store': historyStore,
      'symbols': ['😀', '😍', '😌', '🥶'],
      'weeks': [
        {
          'type': 'バラエティ',
          'from': monday,
          'to': '2026-12-06',
          'machines': [
            for (final n in names)
              {
                'name': n,
                'record_name': n,
                'count': 1,
                'results': ['🥶', '', '', '', '', '', ''],
              },
          ],
        },
      ],
    };
    await tester.pumpWidget(
      MaterialApp(
        home: EventHistoryPage(
          store: historyStore,
          browserLayout: true,
          edits: emptyHistoryEdits(),
          data: ViewerData(
            records: [
              for (final (i, n) in names.indexed)
                SlotRecord(
                  store: historyStore,
                  day: monday,
                  machine: n,
                  rack: i + 1,
                  games: 1000,
                  bb: 4,
                  rb: 2,
                ),
            ],
          ),
          loadBase: () async => base,
        ),
      ),
    );
    await tester.pumpAndSettle();
    final kind = tester.widget<DropdownButtonFormField<String>>(
      find.byWidgetPredicate(
        (w) =>
            w is DropdownButtonFormField<String> &&
            w.decoration.labelText == 'イベント種別',
      ),
    );
    kind.onChanged!('バラエティ');
    await tester.pumpAndSettle();
  }

  ScrollPosition position(WidgetTester tester) =>
      tester.state<ScrollableState>(find.byType(Scrollable).first).position;

  testWidgets('機種のデータを開いて戻っても、開く前の位置のまま', (tester) async {
    await pumpHistory(tester);
    final tile = find.byKey(ValueKey('history-day:$monday:${names[8]}:0'));
    await tester.scrollUntilVisible(tile, 300, scrollable: find.byType(Scrollable).first);
    await tester.pumpAndSettle();
    final before = position(tester).pixels;
    expect(before, greaterThan(0));
    await tester.tap(tile);
    await tester.pumpAndSettle();
    expect(find.byType(ViewerMachinePage), findsOneWidget);
    // 開いている間に表の位置が動いても（実機で戻ると一番下になっていた。手元では再現しない）、戻ったら元の位置へ戻す。
    position(tester).jumpTo(position(tester).maxScrollExtent);
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(position(tester).pixels, before);
    expect(position(tester).pixels, lessThan(position(tester).maxScrollExtent));
  });

  testWidgets('下へ進んだら「いちばん上へ」のボタンが出て、押すと一番上へ戻る', (tester) async {
    await pumpHistory(tester);
    final top = find.byKey(const ValueKey('history-top'));
    expect(top, findsNothing, reason: '一番上では出さない');
    position(tester).jumpTo(2000);
    await tester.pumpAndSettle();
    expect(top, findsOneWidget);
    expect(find.byTooltip('いちばん上へ'), findsOneWidget);
    await tester.tap(top);
    await tester.pumpAndSettle();
    expect(position(tester).pixels, 0);
    expect(top, findsNothing);
  });

  testWidgets('いちばん下までスクロールしても最下行のセルに「いちばん上へ」ボタンが重ならない', (tester) async {
    await pumpHistory(tester);
    position(tester).jumpTo(position(tester).maxScrollExtent);
    await tester.pumpAndSettle();
    final top = find.byKey(const ValueKey('history-top'));
    expect(top, findsOneWidget);
    final lastCell = find.byKey(ValueKey('history-day:$monday:${names.last}:0'));
    expect(lastCell, findsOneWidget);
    final cellRect = tester.getRect(lastCell);
    final fabRect = tester.getRect(top);
    expect(cellRect.bottom, lessThanOrEqualTo(fabRect.top));
  });
}
