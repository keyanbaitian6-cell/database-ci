import 'answer_check.dart';
import 'models.dart';
import 'viewer_data.dart';

/// 段階B6（VIEWER_DAY_STORE.md、2026-12-17 決め直し）の1つ目：答え合わせ（`AnswerCheckPage`）の1日分
/// （[answerCheckFor]）を、日別キャッシュの窓だけから計算し、今の計算（本体の記録から）と、候補の数・採点できた数・
/// 当たりの台と点数・表の台と点数・くらべる目安・プラスの数まで比べる。画面は変えない（照合だけ）。
///
/// 答え合わせの1日（その日 D）が使う記録（2026-12-17 にコードで確かめた範囲）：
/// - 前の日（D の暦の前日）の翌日候補（`dayCandidates`）と、くらべる目安の母集団（`machineHistory`・
///   `nextDayEvidence`・`varietyMachines`）：前の日と、その前30暦日（幸町のジャグラー・ハナハナは前60暦日）。
///   B4 の窓（`next_day_check.dart` の `keepInWindow`）と同じ。
/// - その日の台の点数（`scoreRecord`）：その日と前30暦日。B2 の窓と同じ。
/// そこで窓は「その日と前61暦日」（前の日の前60日まで）にする（[keepForAnswer]）。全記録で計算しても同じ結果に
/// なることは、[fullCurrent] を true にした試験で全日について確かめる（`test/answer_day_check_test.dart`）。
/// 当時保存した候補（[saved]、`ViewerData.answerCandidates`）は記録ではないので、両方の側に同じものを渡す。
class AnswerDayCheck {
  AnswerDayCheck(
    this.records,
    Iterable<String> targets, {
    this.store,
    this.saved = const {},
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

  /// 当時保存した翌日候補（{"店|日": 候補}）。
  final Map<String, List<SavedCandidate>> saved;

  /// true なら、今の計算の側を全記録 [records] で計算する（試験用）。
  final bool fullCurrent;

  /// 今の計算に使う全記録（表示中の `ViewerData.records`）。
  final List<SlotRecord> records;

  /// 照合する日。
  final Set<String> targets;
  final Map<String, List<SlotRecord>> _oldByDay = {};
  final Set<String> _seenDays = {};
  List<SlotRecord> _window = const [];

  /// 答え合わせができた日（前の日の記録があった日）の数・比べた候補の数（今の計算の側）・一致しなかった数。
  int days = 0, candidates = 0, mismatched = 0;
  final List<Map<String, String>> examples = [];

  /// 窓を作るために最初に読む日（対象のいちばん古い日の61日前）。対象が無ければ null。
  String? get from {
    if (targets.isEmpty) return null;
    return _minus((targets.toList()..sort()).first, answerWindowDays);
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
        if (keepForAnswer(r, day)) r,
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
                  if (keepForAnswer(r, day)) r,
          ];
    final oldDay = _oldByDay[day] ?? const <SlotRecord>[];
    for (final s in {
      for (final r in [...oldDay, ...today]) r.store,
    }) {
      final old = answerCheckFor(current, s, day, saved: saved);
      final was = answerCheckTexts(old);
      final next = answerCheckTexts(
        answerCheckFor(_window, s, day, saved: saved),
      );
      if (old != null) {
        days++;
        candidates += old.candidates;
      }
      final n = was.length > next.length ? was.length : next.length;
      for (var i = 0; i < n; i++) {
        final x = i < was.length ? was[i] : '無し';
        final y = i < next.length ? next[i] : '無し';
        if (x != y) _miss(s, day, '答え合わせ ${i + 1}行目', x, y);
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
      'answer_days': days,
      'candidates': candidates,
      'mismatched': mismatched,
      'examples': examples,
    };
  }
}

/// 答え合わせの窓の長さ（暦日）：前の日の翌日候補が前の日から前60暦日まで使うので、その日から61暦日前まで。
const answerWindowDays = 61;

/// [day] の答え合わせの窓に [r] が入るか：その日までで、前61暦日まで。
bool keepForAnswer(SlotRecord r, String day) =>
    r.day.compareTo(day) <= 0 &&
    r.day.compareTo(_minus(day, answerWindowDays)) >= 0;

/// 1店・1日の答え合わせ（画面と同じ [answerCheckFor] の結果 [a]）を、比べられる文字の行にする。前の日の記録が
/// 無ければ（[a] が null）空。1行目は数（候補・採点できた数・当たり・くらべる目安・プラス・当時の候補を使ったか）、
/// 続けて当たりの台、表の台。
List<String> answerCheckTexts(AnswerCheckDay? a) {
  if (a == null) return const [];
  String total(double? v) => v == null ? '採点なし' : v.toStringAsFixed(6);
  return [
    '前の日${a.predictedOn}・候補${a.candidates}・採点${a.scored}・当たり${a.hits.length}'
        '・目安${a.baseCandidates}/${a.baseScored}/${a.baseHits}'
        '・プラス${a.plusJudged}/${a.plusHits}・目安のプラス${a.basePlusJudged}/${a.basePlusHits}'
        '${a.saved ? '・当時の候補' : ''}',
    for (final h in a.hits)
      '当たり ${h.result.machine} ${h.result.rack}番・${total(h.score.total)}'
          '・指数${h.candidate.index.toStringAsFixed(6)}',
    for (final (r, s) in a.rows) '表 ${r.machine} ${r.rack}番・${total(s.total)}',
  ];
}

String _minus(String day, int days) =>
    DateTime.parse(day)
        .subtract(Duration(days: days))
        .toIso8601String()
        .substring(0, 10);
