import 'data_checks.dart';
import 'list_views.dart';
import 'models.dart';
import 'normal_next_day_model.dart';
import 'viewer_data.dart';

/// 段階B4（VIEWER_DAY_STORE.md、2026-12-01）：翌日候補（通常の機種・バラエティ・幸町のジャグラー・ハナハナ）と★
/// （候補のうち「狙い目」、`candidateIsFocus`）を、日別キャッシュの窓だけから計算し、今の計算（本体の記録から）と
/// 候補の台・並び順・指数・日数・確からしさ・★まで比べる。画面は変えない（照合だけ）。
///
/// 候補の計算が使う記録（2026-12-01 にコードで確かめた範囲）：
/// - 通常の機種の候補（`provisionalNextDayCandidates` → `nextDayEvidence`）：同じ店・機種の、その日と前30暦日。
/// - バラエティの候補（`varietyNextDayCandidates` → `varietyHitPercent` → `comparisonPool`）：前30暦日。
///   バラエティかどうか（`varietyMachines`）と終わり方（`varietyState`）は、その日の記録だけで決まる。
/// - ★（`candidateIsFocus`）：`nextDayEvidence`（前30暦日）と、その台の点数 `scoreRecord`（前30暦日）。
/// - 幸町のジャグラー・ハナハナの予想の式（`normalHistoryValues`・`normalModelFeatures`）：同じ機種の、その日と
///   前60暦日（`_longDays`。それより前の日は、どの特徴にも入らない）。
/// そこで窓は「その日と前30暦日」に、幸町のジャグラー・ハナハナだけ「前60暦日」までを足したものにする
/// （[keepInWindow]）。全記録で計算しても同じ結果になることは、[fullCurrent] を true にした試験で全日について
/// 確かめる（`test/next_day_check_test.dart`）。
class NextDayCheck {
  NextDayCheck(
    this.records,
    Iterable<String> targets, {
    this.store,
    this.fullCurrent = false,
  }) : targets = {...targets} {
    final from = this.from;
    final last = this.targets.isEmpty
        ? null
        : (this.targets.toList()..sort()).last;
    if (from == null || last == null) return;
    for (final r in records) {
      if ((store == null || r.store == store) &&
          r.day.compareTo(from) >= 0 &&
          r.day.compareTo(last) <= 0) {
        (_oldByDay[r.day] ??= []).add(r);
      }
    }
  }

  /// 照合する店（null なら全部）。
  final String? store;

  /// true なら、今の計算の側を全記録 [records] で計算する（試験用）。
  final bool fullCurrent;

  /// 今の計算に使う全記録（表示中の `ViewerData.records`）。
  final List<SlotRecord> records;

  /// 照合する日。
  final Set<String> targets;
  final Map<String, List<SlotRecord>> _oldByDay = {};
  final Set<String> _seenDays = {};
  List<SlotRecord> _window = const [];

  /// 比べた候補の数（今の計算の側）・そのうち★の数・一致しなかった数。
  int candidates = 0, focus = 0, mismatched = 0;
  final List<Map<String, String>> examples = [];

  /// 窓を作るために最初に読む日（対象のいちばん古い日の60日前）。対象が無ければ null。
  String? get from {
    if (targets.isEmpty) return null;
    return _minus((targets.toList()..sort()).first, 60);
  }

  void _miss(String store, String day, String what, String old, String next) {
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

  /// 日別キャッシュの1日分の記録（古い日から順に渡す）。
  void addDay(Iterable<Object?> rows) {
    final today = [
      for (final r in ViewerData.recordsOfRows(rows))
        if (store == null || r.store == store) r,
    ];
    if (today.isEmpty) return;
    final day = today.first.day;
    // 候補・採点の索引（machineHistory・scoring.dart の _byMachine）は一覧そのものに紐づくので、日ごとに新しい一覧を作る。
    _window = [
      for (final r in _window)
        if (keepInWindow(r, day)) r,
      ...today,
    ];
    if (!targets.contains(day)) return;
    _seenDays.add(day);
    final current = fullCurrent
        ? records
        : [
            for (final e in _oldByDay.entries)
              if (e.key.compareTo(day) <= 0)
                for (final r in e.value)
                  if (keepInWindow(r, day)) r,
          ];
    final oldDay = _oldByDay[day] ?? const <SlotRecord>[];
    for (final s in {for (final r in [...oldDay, ...today]) r.store}) {
      _compareStore(
        s,
        day,
        [for (final r in oldDay) if (r.store == s) r],
        current,
        [for (final r in today) if (r.store == s) r],
        _window,
      );
    }
  }

  void _compareStore(
    String s,
    String day,
    List<SlotRecord> oldRows,
    List<SlotRecord> oldAll,
    List<SlotRecord> newRows,
    List<SlotRecord> newAll,
  ) {
    final was = candidateTexts(oldRows, oldAll);
    final next = candidateTexts(newRows, newAll);
    candidates += was.candidates;
    focus += was.focus;
    for (final key in {...was.lists.keys, ...next.lists.keys}) {
      final a = was.lists[key] ?? const <String>[];
      final b = next.lists[key] ?? const <String>[];
      final n = a.length > b.length ? a.length : b.length;
      for (var i = 0; i < n; i++) {
        final x = i < a.length ? a[i] : '候補無し';
        final y = i < b.length ? b[i] : '候補無し';
        if (x != y) _miss(s, day, '$key ${i + 1}番目', x, y);
      }
    }
  }

  /// 照合の結果。日別キャッシュに無かった対象の日も、一致しないとして数える。
  Map<String, Object?> finish() {
    for (final day in targets) {
      if (_seenDays.contains(day)) continue;
      final oldDay = _oldByDay[day] ?? const <SlotRecord>[];
      for (final s in {for (final r in oldDay) r.store}) {
        _miss(s, day, '日', '本体にあり', '日別キャッシュに無し');
      }
    }
    return {
      'status': mismatched == 0 ? 'match' : 'mismatch',
      'store': ?store,
      'targets': (targets.toList()..sort()),
      'candidates': candidates,
      'focus': focus,
      'mismatched': mismatched,
      'examples': examples,
    };
  }
}

/// [day] の候補の計算の窓に [r] が入るか：その日までで、前30暦日まで（幸町のジャグラー・ハナハナは前60暦日まで）。
bool keepInWindow(SlotRecord r, String day) {
  if (r.day.compareTo(day) > 0) return false;
  if (r.day.compareTo(_minus(day, 30)) >= 0) return true;
  return normalModelApplies(r.store, r.machine) &&
      r.day.compareTo(_minus(day, 60)) >= 0;
}

/// 1店・1日の記録 [dayRows] から、画面と同じ関数で出す候補の一覧を、比べられる文字にする。
/// `all`：日の画面の翌日候補（全機種、`dayCandidates`）と各候補の★、`main`：結果タブの候補（幸町のジャグラー・
/// ハナハナを除く、`excludeNormal: true`）、`normal`：「ジャグラー・ハナハナのおすすめ」（`normalDayCandidates`）。
/// 各一覧の先頭は機種数・判断できた機種数。
({Map<String, List<String>> lists, int candidates, int focus}) candidateTexts(
  List<SlotRecord> dayRows,
  List<SlotRecord> all,
) {
  String text(ProvisionalCandidate c, {bool? star}) =>
      '${c.record.machine} ${c.record.rack}番・指数${c.index.toStringAsFixed(6)}'
      '・${c.days}日・${c.confidence}${c.variety ? '・バラエティ' : ''}'
      '${star == null ? '' : star ? '・★' : ''}';
  String head(({int machines, int judged}) r) =>
      '機種${r.machines}・判断${r.judged}';
  final full = dayCandidates(dayRows, all);
  final main = dayCandidates(dayRows, all, excludeNormal: true);
  final normal = normalDayCandidates(dayRows, all);
  var focus = 0;
  final fullTexts = [
    head((machines: full.machines, judged: full.judged)),
    for (final c in full.candidates)
      () {
        final star = candidateIsFocus(c, all);
        if (star) focus++;
        return text(c, star: star);
      }(),
  ];
  return (
    lists: {
      '日の画面の候補': fullTexts,
      '結果タブの候補': [
        head((machines: main.machines, judged: main.judged)),
        for (final c in main.candidates) text(c),
      ],
      'ジャグラー・ハナハナのおすすめ': [
        head((machines: normal.machines, judged: normal.judged)),
        for (final c in normal.candidates) text(c),
      ],
    },
    candidates: full.candidates.length,
    focus: focus,
  );
}

String _minus(String day, int days) => DateTime.parse(day)
    .subtract(Duration(days: days))
    .toIso8601String()
    .substring(0, 10);
