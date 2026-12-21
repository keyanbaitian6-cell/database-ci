import 'dart:async';
import 'dart:convert';

import 'package:database_android/models.dart';
import 'package:database_android/store_pattern_page.dart';
import 'package:database_android/theme.dart';
import 'package:database_android/viewer_data.dart';
import 'package:database_android/viewer_main.dart';
import 'package:database_android/viewer_window.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'next_day_check_test.dart' show shiftedDay;
import 'variety_pages_check_test.dart' show varietyData;

/// 段階B7（VIEWER_DAY_STORE.md、2026-12-17）：閲覧ページの最初の画面が、日別読み込みで直近の日だけを読んで開き、
/// 92日まで読み足し、窓より前の索引を作り、全期間を使う画面を開く前に全日を読み足すこと（保存先は偽物）。
class FakeDayStore extends ViewerDayStore {
  FakeDayStore(this.byDay, {this.meta0 = const {}});

  final Map<String, List<Map<String, dynamic>>> byDay;
  final Map<String, Object?> meta0;
  final reads = <(String?, String?)>[];
  final saved = <String>[];
  Completer<void>? hold;

  @override
  Future<String?> meta() async => jsonEncode({
    'text': jsonEncode({...meta0, 'records': const []}),
    'rev': 'r1',
  });

  @override
  Future<String> saveMetaIf(String text, String rev) async {
    saved.add(text);
    return jsonEncode({'rev': 'r${saved.length + 1}'});
  }

  @override
  Future<String?> days() async => jsonEncode(byDay.keys.toList()..sort());

  @override
  Future<String> read(
    String? from,
    String? to,
    void Function(String day, String rowsJson) onDay,
  ) async {
    reads.add((from, to));
    if (reads.length == 2 && hold != null) await hold!.future;
    var n = 0;
    for (final day in byDay.keys.toList()..sort()) {
      if (from != null && day.compareTo(from) < 0) continue;
      if (to != null && day.compareTo(to) > 0) continue;
      onDay(day, jsonEncode(byDay[day]));
      n++;
    }
    return jsonEncode({'status': 'ok', 'days': n});
  }
}

void main() {
  testWidgets('日別の読み足し中だけ手動更新を無効にして理由を表示する', (tester) async {
    final store = FakeDayStore(varietyData(130))..hold = Completer<void>();
    await tester.pumpWidget(MaterialApp(
      theme: buildAppTheme(),
      home: ViewerHome(dayStore: store, initialRemote: 'https://example.invalid'),
    ));
    await tester.pumpAndSettle();
    IconButton refresh() => tester.widget<IconButton>(
      find.widgetWithIcon(IconButton, Icons.refresh),
    );
    expect(refresh().tooltip, '日別データを読み込み中');
    expect(refresh().onPressed, isNull);
    store.hold!.complete();
    await tester.pumpAndSettle();
    expect(refresh().tooltip, 'Googleドライブの最新を読み込む');
    expect(refresh().onPressed, isNotNull);
  });

  testWidgets('直近62日で開き、92日まで読み足し、全期間の画面の前に全日を読む', (tester) async {
    await tester.binding.setSurfaceSize(const Size(393, 852));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    const days = 130;
    final byDay = varietyData(days);
    final store = FakeDayStore(
      byDay,
      meta0: {'file': 'Googleドライブ（自動）', 'source': 'pc'},
    );
    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: ViewerHome(dayStore: store),
      ),
    );
    await tester.pumpAndSettle();
    final latest = shiftedDay(days - 1);
    final from62 = windowStart(latest, windowFirstDays);
    final from92 = windowStart(latest, windowDays);
    // 1回目は直近62日、2回目は足りない古い30日だけ、3回目は窓より前の索引（書き出し時刻が無いので差枚表は作らない）。
    expect(store.reads.take(3).toList(), [
      (from62, null),
      (from92, shiftDay(from62, -1)),
      (null, shiftDay(from92, -1)),
    ]);
    final hooks = viewerWindowHooks!;
    expect(hooks.loadedFrom, from92);
    expect(hooks.older?.before, from92);
    expect(hooks.older?.days, days - windowDays);
    final data = hooks.current()!;
    // 読み足した内容は、92日を一度に読んだ内容と同じ（記録・点数）。
    final once = ViewerData.fromDocument({
      'file': 'Googleドライブ（自動）',
      'source': 'pc',
      'records': [
        for (final e in byDay.entries)
          if (e.key.compareTo(from92) >= 0)
            ...jsonDecode(jsonEncode(e.value)) as List,
      ],
    });
    String text(ViewerData d) => [
      for (final r in d.records)
        '${r.key}:${r.games}:${r.bb}:${r.rb}:${r.rainbow}:${d.displayScore(r).total}',
    ].join('\n');
    expect(text(data), text(once));
    // 日付の並びに出すのは、値がそろう日だけ。
    final all = byDay.keys.toList()..sort();
    expect(hooks.coveredDays(all).length, windowDays - windowExactDays);
    expect(find.textContaining('直近$windowDays日分（全$days日'), findsWidgets);

    // 全期間を使う画面（店の入れ方）は、開く前に全日を読み足す。
    final button = find.byKey(const ValueKey('open-store-pattern'));
    await tester.scrollUntilVisible(
      button,
      300,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.ensureVisible(button);
    await tester.pumpAndSettle();
    await tester.tap(button);
    await tester.pumpAndSettle();
    expect(find.byType(StorePatternPage), findsOneWidget);
    // 読み足すのは、窓より前の日だけ。
    expect(store.reads.last, (null, shiftDay(from92, -1)));
    expect(viewerWindowHooks!.loadedFrom, isNull);
    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(
      find.textContaining('全$days日分'),
      -300,
      scrollable: find.byType(Scrollable).first,
    );
    expect(find.textContaining('全$days日分'), findsWidgets);
    expect(
      viewerWindowHooks!.current()!.records.length,
      ViewerData.fromDocument({
        'records': [
          for (final rows in byDay.values)
            ...jsonDecode(jsonEncode(rows)) as List,
        ],
      }).records.length,
    );
    expect(tester.takeException(), isNull);
  });

  testWidgets('外枠が無ければ（日別読み込みでない）今までどおり本体で開き、決まりを置かない', (tester) async {
    final store = _NoWindow();
    await tester.pumpWidget(
      MaterialApp(
        theme: buildAppTheme(),
        home: ViewerHome(dayStore: store),
      ),
    );
    await tester.pumpAndSettle();
    expect(viewerWindowHooks, isNull);
    expect(tester.takeException(), isNull);
  });
}

class _NoWindow extends ViewerDayStore {
  @override
  Future<String?> meta() async => null;
}
