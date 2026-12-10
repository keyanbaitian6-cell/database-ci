import 'dart:convert';

/// 日次学習の読み方を選ぶ（2026-12-11）。
///
/// ベガス名掛丁の組は、閲覧用のGoogleスクリプトの新しい読み方（`?file=daily-learning-v2`）にだけ入る。
/// 配布済みのアプリ・古い画面が使う `?file=daily-learning` は、知らない店の組で画面全体が止まらないよう、
/// 名掛丁を外して返す。Googleのスクリプトがまだ古く新しい読み方を知らないとき（`{"error":"指定できないファイルです。"}`
/// などの日次学習の形でない返事・失敗）は、今までの読み方で読み直す。
Future<String> pickDailyDocument(
  Future<String> Function() withLater,
  Future<String> Function() legacy,
) async {
  try {
    final text = await withLater();
    final value = jsonDecode(text);
    if (value is Map && value['format'] == 'daily-learning') return text;
  } catch (_) {
    // 新しい読み方で読めなければ、今までの読み方へ。
  }
  return legacy();
}
