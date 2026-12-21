/// 段階B7（VIEWER_DAY_STORE.md、2026-12-17 利用者「日付ごとに分けて段階的に読み込む」→「はい」）：閲覧ページ
/// （メルヘン版）は起動時に端末の本体（全期間）を読まず、日別キャッシュから直近の日だけを段階的に読む。
/// ここは画面に関係しない決まり（どの日まで読めば値がそろうか・窓より前の日の小さな索引）だけを置く。
library;

import 'dart:convert';

import 'data_checks.dart' show slumpDays;
import 'models.dart';
import 'rainbow_marks.dart';
import 'viewer_bridge.dart';
import 'viewer_data.dart';

/// 表示する日の値が使う、前の暦日の数（答え合わせの窓 `answerWindowDays`。採点30日・翌日候補30〜60日もこの中）。
const windowExactDays = 61;

/// 最初に読む日数（暦日。いちばん新しい日を含む）：いちばん新しい日の値がそろう長さ。読めたらすぐ表示する。
const windowFirstDays = windowExactDays + 1;

/// 裏で読み足す日数（暦日）。日付の並びに直近31日が出る長さ。
const windowDays = 92;

/// 更新で記録を受け取らないときの読み始めの日（どの日よりも後）。橋渡しは日別キャッシュを全日更新し、記録は返さない。
const windowNoRecords = '9999-12-31';

/// [day]（YYYY-MM-DD）の [days] 日後（負なら前）。
String shiftDay(String day, int days) => DateTime.utc(
  int.parse(day.substring(0, 4)),
  int.parse(day.substring(5, 7)),
  int.parse(day.substring(8, 10)),
).add(Duration(days: days)).toIso8601String().substring(0, 10);

/// いちばん新しい日 [latest] を含めて [days] 暦日の、最初の日。
String windowStart(String latest, int days) => shiftDay(latest, -(days - 1));

/// [loadedFrom] より前を読んでいないとき（null は全日を読んだ）、[day] の値がすべてそろうか。
bool windowCovers(String? loadedFrom, String day) =>
    loadedFrom == null ||
    shiftDay(day, -windowExactDays).compareTo(loadedFrom) >= 0;

/// [day] の値をそろえるのに要る、読み始めの日。
String windowFromFor(String day) => shiftDay(day, -windowExactDays);

/// 窓より前の日（記録は持たない）から作る小さな索引。台の画面の最終🌈・スランプの帯（グラフのある直近5記録）と、
/// 台の推移が窓より前の記録を要るかの判断に使う。🌈は端末の印を当てた記録で数える（表示と同じ）。
class OlderIndex {
  OlderIndex(this.before, this.marks);

  /// この日より前の日を数えた（窓の最初の日）。
  final String before;
  final Map<String, RainbowMark> marks;

  /// 店ごとに、窓より前の🌈が1つでもあるか。
  final rainbowStores = <String>{};

  /// 店・台番号ごとの、窓より前の最後の🌈の日。
  final lastRainbow = <String, String>{};

  /// 窓より前にある台の組（店・機種・台番号）。
  final rackKeys = <String>{};

  /// 台の組ごとの、窓より前のグラフのある最後の5記録（古い順）。スランプの帯に使う（グラフが出なくなっても、
  /// 台の画面を開くたびに全期間を読まないで済む）。
  final slump = <String, List<SlotRecord>>{};

  var days = 0;

  /// 1日分の記録（日別キャッシュの行。[ViewerData.recordsOfRows] と同じ規則で読む）を数える。
  void addDay(String day, List<Object?> rows) {
    if (day.compareTo(before) >= 0) return;
    addRecords(day, ViewerData.recordsOfRows(rows));
  }

  void addRecords(String day, List<SlotRecord> rows) {
    if (day.compareTo(before) >= 0) return;
    days++;
    final records = applyRainbowMarks(rows, marks);
    for (final r in records) {
      final key = rackKey(r);
      rackKeys.add(key);
      if (r.graph != null) {
        final list = slump[key] ??= [];
        list.add(r);
        if (list.length > 5) list.removeAt(0);
      }
      if (!r.rainbow) continue;
      rainbowStores.add(r.store);
      final rack = '${r.store}|${r.rack}';
      final last = lastRainbow[rack];
      if (last == null || r.day.compareTo(last) > 0) lastRainbow[rack] = r.day;
    }
  }

  void addDayJson(String day, String rowsJson) =>
      addDay(day, jsonDecode(rowsJson) as List);

  static String rackKey(SlotRecord r) => '${r.store}|${r.machine}|${r.rack}';
}

/// 台の画面の最終🌈：窓の記録 [window] と、窓より前の索引 [older] から（全記録の [lastRainbowDay] と同じ）。
String? windowLastRainbowDay(
  List<SlotRecord> window,
  OlderIndex? older,
  String store,
  int rack,
  String day,
) {
  final inWindow = lastRainbowDay(window, store, rack, day);
  if (inWindow != null || older == null || day.compareTo(older.before) < 0) {
    return inWindow;
  }
  return older.lastRainbow['$store|$rack'];
}

/// 台の画面で、その店に🌈の付いた台が1台でもあるか（窓と、窓より前の索引）。
bool windowShowsRainbow(
  List<SlotRecord> window,
  OlderIndex? older,
  String store,
) =>
    window.any((r) => r.store == store && r.rainbow) ||
    (older?.rainbowStores.contains(store) ?? false);

/// 窓より前の索引が、読み込んだ範囲 [loadedFrom] について数え終わっているか（全日を読んだときは要らない）。
bool olderReady(String? loadedFrom, OlderIndex? older) =>
    loadedFrom == null || older?.before == loadedFrom;

/// スランプの帯（グラフのある直近5記録）：窓の記録と、窓より前の索引のグラフのある直近5記録から（全記録の
/// [slumpDays] と同じ）。
List<SlotRecord> windowSlumpDays(
  SlotRecord record,
  List<SlotRecord> window,
  OlderIndex? older,
) => slumpDays(record, [
  for (final r in window)
    if (r.store == record.store &&
        r.rack == record.rack &&
        r.machine == record.machine)
      r,
  ...?older?.slump[OlderIndex.rackKey(record)],
]);

/// 台の推移（直近7記録と各日の点数）が、窓の記録 [window]（[loadedFrom] 以降）だけで今の計算と同じになるか。
/// 窓の中で7件そろい、各記録の採点の前30暦日も窓に入るか、窓より前に同じ台の組が無いとき。
bool windowCoversRack(
  SlotRecord record,
  List<SlotRecord> window,
  String? loadedFrom,
  OlderIndex? older,
) {
  if (loadedFrom == null) return true;
  final rows =
      window
          .where(
            (r) =>
                r.store == record.store &&
                r.rack == record.rack &&
                r.machine == record.machine &&
                r.day.compareTo(record.day) <= 0,
          )
          .toList()
        ..sort((a, b) => b.day.compareTo(a.day));
  bool scoredInside(Iterable<SlotRecord> list) =>
      list.every((r) => shiftDay(r.day, -30).compareTo(loadedFrom) >= 0);
  if (rows.length >= 7 && scoredInside(rows.take(7))) return true;
  // 窓より前を数え終えていない（索引が無い）ときは、そろうとは言えない。
  if (older == null || older.before != loadedFrom) return false;
  return !older.rackKeys.contains(OlderIndex.rackKey(record)) &&
      scoredInside(rows.take(7));
}

/// 日別読み込みの間だけ、閲覧ページの最初の画面（`viewer_main.dart`）が設定する（Android版・本体で表示中は null）。
class ViewerWindowHooks {
  const ViewerWindowHooks({
    required this.loadedFrom,
    required this.older,
    required this.ensureFrom,
    required this.current,
  });

  /// 読み込んだ最も古い日（null は全日）。
  final String? loadedFrom;

  /// 窓より前の日の索引（数え終えるまで null）。
  final OlderIndex? older;

  /// [from] 以降（null は全日）を読み足す。読めたら true。
  final Future<bool> Function(String? from) ensureFrom;

  /// 今表示している内容。
  final ViewerData? Function() current;

  /// 値がそろう日だけ（日付の並びに出す）。
  List<String> coveredDays(List<String> days) => loadedFrom == null
      ? days
      : [
          for (final d in days)
            if (windowCovers(loadedFrom, d)) d,
        ];
}

ViewerWindowHooks? viewerWindowHooks;

/// 日別読み込みの保存先（端末の IndexedDB と日別キャッシュ。橋渡しは `web/index.html`）。試験では差し替える。
class ViewerDayStore {
  const ViewerDayStore();

  /// 外枠と版（JSON `{text, rev}`）。日別読み込みでなければ null。
  Future<String?> meta() => loadWindowMeta();

  /// 外枠を版 [rev] が同じときだけ保存する。JSON `{rev}` か `{conflict: true}`。
  Future<String> saveMetaIf(String text, String rev) =>
      saveWindowMetaIf(text, rev);

  /// 本体の版が [bodyRev] のとき日別読み込みに入る。入ったら外枠の版。
  Future<String?> enter(String bodyRev) => enterViewerWindow(bodyRev);

  /// 日別キャッシュの全日（JSON の配列）。
  Future<String?> days() => viewerWindowDays();

  /// [from]〜[to] の日を古い日から1日ずつ [onDay] に渡す。結果のJSON（`{status, days, records}`）。
  Future<String> read(
    String? from,
    String? to,
    void Function(String day, String rowsJson) onDay,
  ) => readViewerDayRange(from: from, to: to, onDay: onDay);

  /// Googleドライブの最新を、記録は [windowFrom] 以降だけで読む（日別キャッシュは全日を更新する）。
  Future<String?> fetch(
    String url, {
    String? unlessExportedAt,
    required String windowFrom,
  }) => backupFromRemote(
    url,
    unlessExportedAt: unlessExportedAt,
    windowFrom: windowFrom,
  );
}
