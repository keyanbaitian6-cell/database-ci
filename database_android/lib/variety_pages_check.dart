import 'data_checks.dart';
import 'event_history_model.dart';
import 'models.dart';
import 'rainbow_marks.dart';
import 'rainbow_today.dart';
import 'recommendations.dart';
import 'variety_idle.dart';
import 'variety_week.dart';
import 'viewer_data.dart';

/// 段階B5（VIEWER_DAY_STORE.md、2026-12-05）：入替・低稼働継続／🌈の週表／本日の🌈／イベント週表（自動の優・良と
/// 赤字が使う値）／4大おすすめを、日別キャッシュから1日ずつ作り、今の計算（本体の全記録から）と比べる。
/// 画面は変えない（照合だけ）。
///
/// それぞれが使う記録（2026-12-05 にコードで確かめた範囲）：
/// - 入替・低稼働（`idleVarietyRacks`）：店の記録のある日を、その日から過去へ、台ごとに回転数が下回る間だけ
///   たどる（期間の区切りが無い）。そこで日別キャッシュを古い日から読み、回転数の選択肢ごとに「その日まで
///   続いている台の最小集計（先頭日・最新の台・件数・最大回転数）」だけを持つ（[_runs]）。期間（日数）は
///   並びを絞るだけなので、最短の3日で比べればそれより長い期間の結果も同じになる。
/// - 🌈の週表（`varietyWeekRacks`、幸町）：機種一覧は店の記録のある最新14日（選んだ日に関係なく全体の最新）、
///   台の記録は選んだ日を含む7暦日、点数（`scoreRecord`）はその各日と前30暦日。
/// - 本日の🌈（`rainbowTodayRows`、幸町）：その日までの店の記録のある最新14日と、その日の記録。
/// - イベント週表：自動の優・良（`saiwaichouAutoWeeks`）と赤字（`saiwaichouGradeGap`）は、日ごとの機種名の一覧
///   （`historyRecordIndex`）と、機種ごとの「台数・差枚が全部分かるか・合計差枚」（`saiwaichouMachineNet`）だけで
///   決まる。週表は端末の別の保存なので、全日の日ごとの集計を比べる（どの週表でも同じ結果になる）。
/// - 4大おすすめ（`recommendationCandidates`・`recommendationRows`、長町南）：選んだ週の7日の記録と、週の最後の日
///   までで店の記録のある最新の日。週表の機種は端末の別の保存なので、その週に7台以上ある機種を全部比べる。
/// 🌈の印は本体と別に持つので、日別キャッシュの記録にも今の計算と同じ印（[rainbowMarks]）を当てる。
class VarietyPagesCheck {
  VarietyPagesCheck(
    this.records,
    Iterable<String> targets, {
    required this.store,
    this.rainbowMarks = const {},
    this.today,
  }) : targets = {...targets} {
    final racks = historyRacksByDay(records, store: store);
    final index = historyRecordIndex(records, store: store);
    for (final day in {...racks.keys, ...index.keys}) {
      _oldSummary[day] = daySummaryTexts(racks[day] ?? const [], index[day]);
    }
  }

  /// 照合する店。
  final String store;

  /// 今の計算に使う全記録（表示中の `ViewerData.records`。🌈の印は当て済み）。
  final List<SlotRecord> records;

  /// 本体と別に持つ🌈の印（表示中の `ViewerData.rainbowMarks`）。
  final Map<String, RainbowMark> rainbowMarks;

  /// 照合する日（入替・低稼働・🌈の週表・本日の🌈は、その日を選んだとき。4大おすすめは、その日を含む週）。
  final Set<String> targets;

  /// 本日の🌈は、画面と同じく今日（日本時間）も比べる。null なら比べない。
  final String? today;

  final Map<String, List<String>> _oldSummary = {};
  final Set<String> _seen = {};

  /// 入替・低稼働：回転数の選択肢ごとに、直前の店の記録のある日まで続いている台の最小集計（先頭日・最新の台・件数・最大回転数）。
  final Map<int, Map<(String, int), IdleRackSummary>> _runs = {};

  /// 店の記録のある最新14日（数値に異常の無い台がある日だけ。🌈の週表・本日の🌈の機種一覧）。
  final List<List<SlotRecord>> _recent = [];

  /// 直近37暦日（🌈の週表の7日と、その各日の採点の前30日）の記録。
  List<SlotRecord> _rolling = const [];
  final Map<String, List<SlotRecord>> _weekWindows = {};

  /// 4大おすすめ：週ごとの、7日の記録と、週の最後の日までで店の記録のある最新の日。
  final Map<String, Map<String, List<SlotRecord>>> _weekDays = {};
  final Map<String, List<SlotRecord>> _weekLast = {};

  int summaryDays = 0, idle = 0, week = 0, rainbow = 0, recommend = 0;
  int mismatched = 0;
  final List<Map<String, String>> examples = [];

  void _miss(String day, String what, String old, String next) {
    mismatched++;
    if (examples.length < 3) {
      examples.add({
        'store': store,
        'day': day,
        'what': what,
        'old': old,
        'next': next,
      });
    }
  }

  void _compare(String day, String what, List<String> a, List<String> b) {
    final n = a.length > b.length ? a.length : b.length;
    for (var i = 0; i < n; i++) {
      final x = i < a.length ? a[i] : '無し';
      final y = i < b.length ? b[i] : '無し';
      if (x != y) _miss(day, '$what ${i + 1}番目', x, y);
    }
  }

  Iterable<String> get _weeks => {for (final t in targets) mondayOf(t)};

  /// 日別キャッシュの1日分の記録（古い日から順に渡す）。
  void addDay(Iterable<Object?> rows) {
    final dayRows = applyRainbowMarks([
      for (final r in ViewerData.recordsOfRows(rows))
        if (r.store == store) r,
    ], rainbowMarks);
    if (dayRows.isEmpty) return;
    final day = dayRows.first.day;
    _seen.add(day);

    // イベント週表：日ごとの機種名と、機種ごとの台数・差枚。
    summaryDays++;
    _compare(
      day,
      'イベント週表の集計',
      _oldSummary[day] ?? const ['記録なし'],
      daySummaryTexts(dayRows, {for (final r in dayRows) r.machine}),
    );

    // 入替・低稼働：回転数の選択肢ごとに、続いている台の最小集計だけを1日進める（この日に記録が無い台・回った台は切れる）。
    for (final g in idleGamesChoices) {
      final prev = _runs[g] ?? const <(String, int), IdleRackSummary>{};
      _runs[g] = {
        for (final r in dayRows)
          if (r.games < g)
            (r.machine, r.rack):
                prev[(r.machine, r.rack)]?.extend(r) ??
                IdleRackSummary(
                  from: r.day,
                  latest: r,
                  count: 1,
                  maxGames: r.games,
                ),
      };
    }

    // 🌈の週表・本日の🌈の機種一覧に使う、店の記録のある最新14日。
    if (dayRows.any((r) => !hasImplausibleNumbers(r))) {
      _recent.add(dayRows);
      if (_recent.length > 14) _recent.removeAt(0);
    }
    final first = minusDays(day, 36);
    _rolling = [
      for (final r in _rolling)
        if (r.day.compareTo(first) >= 0) r,
      ...dayRows,
    ];

    // 4大おすすめ：週の7日の記録と、週の最後の日までの最新の日。
    if (store == 'nagamachiminami') {
      for (final w in _weeks) {
        final days = recommendationDays(w);
        if (days.contains(day)) (_weekDays[w] ??= {})[day] = dayRows;
        if (day.compareTo(days.last) <= 0) _weekLast[w] = dayRows;
      }
    }

    if (!targets.contains(day)) return;
    _compareIdle(day, dayRows);
    if (store == 'saiwaichou') {
      _compareRainbowToday(day, 'その日');
      _weekWindows[day] = [
        for (final r in _rolling)
          if (r.day.compareTo(minusDays(day, 36)) >= 0) r,
      ];
    }
  }

  void _compareIdle(String day, List<SlotRecord> dayRows) {
    final variety = varietyMachines(dayRows);
    final minDays = idleDayChoices.first;
    for (final g in idleGamesChoices) {
      final was = idleVarietyRacks(
        records,
        store,
        day,
        minDays: minDays,
        gamesLimit: g,
      );
      final runs = _runs[g]!;
      final next = <IdleRackSummary>[
        for (final r in dayRows)
          if (variety.contains(r.machine))
            if (runs[(r.machine, r.rack)] case final run?)
              if (run.spanDays >= minDays) run,
      ]..sort(
          (a, b) => b.spanDays != a.spanDays
              ? b.spanDays.compareTo(a.spanDays)
              : a.latest.rack.compareTo(b.latest.rack),
        );
      if (g == idleDefaultGames) idle += was.length;
      _compare(
        day,
        '入替・低稼働（${g}G未満・$minDays日以上）',
        idleTexts(was),
        idleSummaryTexts(next),
      );
    }
  }

  void _compareRainbowToday(String day, String label) {
    final was = rainbowTodayRows(
      ViewerData(records: records, rainbowMarks: rainbowMarks),
      store,
      day,
    );
    final window = [
      for (final rows in _recent)
        if (rows.first.day.compareTo(day) <= 0) ...rows,
    ];
    final next = rainbowTodayRows(
      ViewerData(records: window, rainbowMarks: rainbowMarks),
      store,
      day,
    );
    rainbow += was.rows.length;
    _compare(
      day,
      '本日の🌈（$label）',
      rainbowTodayTexts(was),
      rainbowTodayTexts(next),
    );
  }

  /// 照合の結果。日別キャッシュに無かった日も、一致しないとして数える。
  Map<String, Object?> finish() {
    for (final day in _oldSummary.keys) {
      if (!_seen.contains(day)) _miss(day, '日', '本体にあり', '日別キャッシュに無し');
    }
    if (store == 'saiwaichou') {
      final t = today;
      if (t != null && !targets.contains(t)) _compareRainbowToday(t, '今日');
      // 🌈の週表の機種一覧は、選んだ日に関係なく全体の最新14日から作る（読み終えてから比べる）。
      for (final e in _weekWindows.entries) {
        final byDay = <String, List<SlotRecord>>{};
        for (final r in e.value) {
          (byDay[r.day] ??= []).add(r);
        }
        for (final rows in _recent) {
          byDay[rows.first.day] = rows;
        }
        final was = varietyWeekRacks(records, store, e.key);
        final next = varietyWeekRacks(
          [for (final rows in byDay.values) ...rows],
          store,
          e.key,
        );
        week += was.length;
        _compare(
          e.key,
          '🌈の週表',
          varietyWeekTexts(was),
          varietyWeekTexts(next),
        );
      }
    }
    if (store == 'nagamachiminami') {
      for (final w in _weeks) {
        _compareRecommendations(w);
      }
    }
    return {
      'status': mismatched == 0 ? 'match' : 'mismatch',
      'store': store,
      'targets': (targets.toList()..sort()),
      'summary_days': summaryDays,
      'idle': idle,
      'week': week,
      'rainbow': rainbow,
      'recommend': recommend,
      'mismatched': mismatched,
      'examples': examples,
    };
  }

  void _compareRecommendations(String w) {
    final days = recommendationDays(w);
    final oldWeek = [
      for (final r in records)
        if (r.store == 'nagamachiminami' && days.contains(r.day)) r,
    ];
    final newWeek = [
      for (final rows in (_weekDays[w] ?? const {}).values) ...rows,
    ];
    final was = recommendationCandidates(records, w);
    final next = recommendationCandidates(_weekLast[w] ?? const [], w);
    _compare(
      w,
      '4大おすすめの機種一覧',
      ['元の日 ${was.day}', for (final e in was.machines.entries) '${e.key} ${e.value}台'],
      ['元の日 ${next.day}', for (final e in next.machines.entries) '${e.key} ${e.value}台'],
    );
    // 週表に選べる機種（その週のどこかの日に7台以上ある機種）を全部比べる。
    final machines = <String>{};
    for (final list in [oldWeek, newWeek]) {
      final racks = <(String, String), Set<int>>{};
      for (final r in list) {
        (racks[(r.day, r.machine)] ??= {}).add(r.rack);
      }
      for (final e in racks.entries) {
        if (e.value.length >= 7) machines.add(e.key.$2);
      }
    }
    for (final m in machines.toList()..sort()) {
      final a = recommendationRows(oldWeek, w, m);
      recommend++;
      _compare(
        w,
        '4大おすすめ $m',
        recommendationTexts(a),
        recommendationTexts(recommendationRows(newWeek, w, m)),
      );
    }
  }
}

/// イベント週表が使う、1店・1日の値：機種名ごとの台数・差枚が全部分かるか（数値異常の台なし）・合計差枚。
/// [names] は `historyRecordIndex` のその日の機種名（台の無い日は null）。差枚不明と0を区別する。
List<String> daySummaryTexts(List<SlotRecord> rows, Set<String>? names) {
  final byMachine = <String, List<SlotRecord>>{};
  for (final r in rows) {
    (byMachine[r.machine] ??= []).add(r);
  }
  final all = {...?names, ...byMachine.keys}.toList()..sort();
  return [
    '機種${all.length}',
    for (final m in all)
      () {
        final mine = byMachine[m] ?? const <SlotRecord>[];
        final valid = mine.every(
          (r) => !hasImplausibleNumbers(r) && r.netValue != null,
        );
        final net = valid
            ? '差${mine.fold<int>(0, (s, r) => s + r.netValue!)}'
            : '差枚不明';
        return '$m ${mine.length}台・$net${names?.contains(m) == true ? '' : '・索引に無し'}';
      }(),
  ];
}

String _record(SlotRecord r) =>
    '${r.day} ${r.machine} ${r.rack}番・${r.games}G・BB${r.bb}・RB${r.rb}'
    '・差${r.netValue ?? '不明'}${r.rainbow ? '・🌈' : ''}';

List<String> idleTexts(List<IdleRack> racks) =>
    idleSummaryTexts([for (final x in racks) IdleRackSummary.fromRack(x)]);

List<String> idleSummaryTexts(List<IdleRackSummary> racks) => [
  '${racks.length}台',
  for (final x in racks)
    '${x.latest.machine} ${x.latest.rack}番・${x.spanDays}日・${x.count}件'
        '・${x.from}〜${x.latest.day}・最大${x.maxGames}G',
];

List<String> rainbowTodayTexts(
  ({String? lineupDay, List<RainbowTodayRack> rows}) report,
) => [
  '機種一覧 ${report.lineupDay}',
  for (final x in report.rows)
    '${x.marker.machine} ${x.marker.rack}番・${x.marker.day}'
        '${x.marker.rainbow ? '・🌈' : ''}${x.imported ? '・取り込み済み' : '・未取得'}',
];

List<String> varietyWeekTexts(List<VarietyWeekRack> racks) => [
  '${racks.length}台',
  for (final x in racks)
    '${_record(x.current)}｜7日：${x.records.map(_record).join('／')}'
        '｜🌈${x.rainbowDays}日｜70点以上：'
        '${x.high.map((h) => '${h.record.day} ${h.score.total}点').join('／')}',
];

List<String> recommendationTexts(
  List<({int rack, List<SlotRecord?> cells})> rows,
) => [
  '${rows.length}台',
  for (final row in rows)
    '${row.rack}番：${row.cells.map((c) => c == null ? '-' : _record(c)).join('／')}',
];

/// [day] を含む週の月曜（4大おすすめの週）。
String mondayOf(String day) {
  final d = DateTime.parse('${day}T00:00:00Z');
  return d
      .subtract(Duration(days: d.weekday - 1))
      .toIso8601String()
      .substring(0, 10);
}

String minusDays(String day, int days) => DateTime.parse('${day}T00:00:00Z')
    .subtract(Duration(days: days))
    .toIso8601String()
    .substring(0, 10);
