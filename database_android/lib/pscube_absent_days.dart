import 'dart:convert';

/// サイトセブンで「データのない台」だった日ごとの機種数・台数（2026-12-07）。
/// PC の database/site777_absent.py が書く pscube-absent-days.json を、Googleの閲覧用スクリプトの
/// ?file=pscube-absent で読む。共有カレンダーの share_viewer/data.mjs（parseAbsentDays・absentDayText）と同じ文。
/// 採点・翌日候補・日次学習の数え方には使わない（日の画面に1行出すだけ）。
const pscubeAbsentStore = 'pscube:c740601:20';

/// 日 → 画面に出す1行。形が違う・古いスクリプトの返事（error）なら空。
Map<String, String> parsePscubeAbsentDays(String text) {
  Object? raw;
  try {
    raw = jsonDecode(text);
  } on FormatException {
    return const {};
  }
  if (raw is! Map ||
      raw['error'] != null ||
      raw['format'] != 'pscube-absent-days' ||
      raw['version'] != 1 ||
      raw['days'] is! List) {
    return const {};
  }
  final store = raw['store'] is String ? raw['store'] as String : pscubeAbsentStore;
  if (store != pscubeAbsentStore) return const {};
  final days = <String, String>{};
  final pattern = RegExp(r'^\d{4}-\d{2}-\d{2}$');
  for (final d in raw['days'] as List) {
    if (d is! Map) continue;
    final day = d['day'], machines = d['machines'], racks = d['racks'];
    if (day is! String || !pattern.hasMatch(day)) continue;
    if (machines is! int || racks is! int || machines < 1 || racks < 1) continue;
    days[day] = pscubeAbsentText(machines, racks);
  }
  return days;
}

String pscubeAbsentText(int machines, int racks) =>
    'サイトにデータが無い台：$machines機種・$racks台（取り込んでいません）';
