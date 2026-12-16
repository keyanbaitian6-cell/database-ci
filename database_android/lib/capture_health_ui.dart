import 'package:flutter/material.dart';

import 'capture_health.dart';
import 'list_views.dart' show displayMachineName;
import 'release_info.dart';
import 'models.dart';

Map<String, dynamic> healthRecord(SlotRecord r) => {
  ...r.extra,
  'store': r.store,
  'day': r.day,
  'machine': r.machine,
  'rack': r.rack,
};

Future<void> showCaptureHealth(
  BuildContext context, {
  required List<Map<String, dynamic>> records,
  dynamic syncStatus,
  String? exportedAt,
  String? loadedAt,
  String? checkedAt,
  String? store,
  String? day,
  // 以前の pscube（P’s CUBEの画面から開いたときだけ差枚の取得状況を出す）は、その行を 2026-11-15 に消したので外した。
  // 閲覧ページだけ：この端末の保存の診断（viewer_main.dart）。Androidアプリでは空。
  List<String> deviceLines = const [],
}) async {
  final stores = <String, String>{};
  for (final r in records) {
    final key =
            '${RegExp(r'^c\d+$').hasMatch('${r['store']}') ? 'P-STATION' : storeDisplayName('${r['store']}')}${r['rate'] == null ? '' : '・${r['rate']}スロ'}',
        d = '${r['day']}';
    if (!stores.containsKey(key) || d.compareTo(stores[key]!) > 0) {
      stores[key] = d;
    }
  }
  final lines = [
    'このアプリ・閲覧ページの版：$applicationRelease',
    ...updateStatusLines(
      syncStatus,
      exportedAt: exportedAt,
      loadedAt: loadedAt,
      checkedAt: checkedAt,
    ),
    '端末内の最新営業日：',
    for (final s in stores.entries) '${s.key}：${s.value}',
    if (day != null) '確認する営業日：$day',
    // P’s CUBEの「○台中○台差枚取得済み・未取得○台」と未取得の台の一覧は出さない（2026-11-15 利用者「P'SCUBEは
    // よほどのことがないともう取り込まないと思うので…この表記をすべてからなくしてほしい」）。
    ...deviceLines,
    'PC・Androidで書き出しただけでは、Driveへのアップロードや他の端末での読み込みは確認できません。',
  ];
  await showDialog<void>(
    context: context,
    builder: (context) => AlertDialog(
      title: const Text('更新・差枚の取得状況'),
      content: SizedBox(
        width: 560,
        // 端末の診断（照合の「一致しない」例など）や同期の状況には保存したままの機種名が入り、長町南・P-STATIONは
        // 半角カナで閲覧ページの字体に無く□になる。表示するときだけ全角にそろえる（点検15。元の文字列・照合は変えない）。
        child: SingleChildScrollView(
          child: Text(lines.map(displayMachineName).join('\n\n')),
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('閉じる'),
        ),
      ],
    ),
  );
}
