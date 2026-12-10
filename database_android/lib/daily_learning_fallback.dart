import 'dart:convert';

const _pstationStore = 'pscube:c740601:20';

const dailyStoreNames = {
  'nagamachiminami': '長町南',
  'saiwaichou': '幸町',
  _pstationStore: 'P-STATION',
  // 2026-12-11 利用者「今日からはじめていって」。閲覧用スクリプトの新しい読み方（daily_learning_fallback.dart）でだけ届く。
  'vegasnakakecho': 'ベガス名掛丁',
};

Map<String, dynamic> parseDailyLearning(String text) {
  final value = jsonDecode(text);
  if (value is! Map ||
      value['format'] != 'daily-learning' ||
      value['version'] != 1 ||
      value['days'] is! List ||
      value['status'] is! String ||
      value['updated_at'] is! String) {
    throw const FormatException('日次学習の形式が違います');
  }
  for (final day in value['days'] as List) {
    if (day is! Map ||
        day['target'] is! String ||
        day['groups'] is! List ||
        !RegExp(r'^\d{4}-\d{2}-\d{2}$').hasMatch(day['target'] as String)) {
      throw const FormatException('対象日の形式が違います');
    }
    for (final g in day['groups'] as List) {
      if (g is! Map ||
          !dailyStoreNames.containsKey(g['store']) ||
          g['name'] is! String ||
          g['status'] is! String ||
          !['current', 'learned'].contains(g['active']) ||
          g['selected'] is! List) {
        throw const FormatException('候補の形式が違います');
      }
      final raw = g['saved_at'] ?? day['saved_at'];
      // 2026-11-25 利用者の決定で閲覧側の保存時間帯チェックを撤廃（対象日の保存時刻はPC側だけで管理し、ここでは日時形式のみ検査）。
      if (raw is! String ||
          !RegExp(r'(Z|[+-]\d\d:\d\d)$').hasMatch(raw) ||
          DateTime.tryParse(raw) == null) {
        throw const FormatException('保存時刻が不明です');
      }
      for (final id in g['selected'] as List) {
        if (id is! List ||
            id.length != 4 ||
            id[0] != g['store'] ||
            id[2] is! String ||
            id[3] is! int) {
          throw const FormatException('台の形式が違います');
        }
      }
    }
  }
  return Map<String, dynamic>.from(value);
}

/// 日次学習の読み方を選ぶ（2026-12-11）。
///
/// ベガス名掛丁の組は、閲覧用のGoogleスクリプトの新しい読み方（`?file=daily-learning-v2`）にだけ入る。
/// 配布済みのアプリ・古い画面が使う `?file=daily-learning` は、知らない店の組で画面全体が止まらないよう、
/// 名掛丁を外して返す。Googleのスクリプトがまだ古く新しい読み方を知らないときや、v2の返事が表示側の検査
/// （[parseDailyLearning]）に不合格のときは、今までの読み方で読み直す（正常な `days: []` は合格として採用する）。
Future<String> pickDailyDocument(
  Future<String> Function() withLater,
  Future<String> Function() legacy,
) async {
  try {
    final text = await withLater();
    parseDailyLearning(text);
    return text;
  } catch (_) {
    // 新しい読み方が使えない・形式が不合格なら、今までの読み方へ。
  }
  return legacy();
}
