import 'models.dart';

/// 台番号を押したときに開く、データサイトのその台の対象日のページ（閲覧ページの狙い台一覧・日次学習・イベント別候補）。
///
/// 規則は共有カレンダーの `share_viewer/daily_learning.mjs` の `dailyRackUrl` と同じ（変えるときは両方）。
/// - メルヘン（長町南・幸町）・ベガス名掛丁：台のグラフ（取り込みと同じ standgraph?rack_no=&target_date=）。
/// - P-STATION：台データオンラインの台別詳細（https://daidata.goraggio.com/101200/detail?unit=&target_date=。
///   2026-12-22 サイトセブン閲覧不可に伴い切替）。日本時間3時切り替えの営業日から数えて当日〜7日前（8日分）が対象。
///   対象日が今日より先なら当営業日の分を開く。機種コードは不要で全308台にリンクできる。8日分より古い日・ほかの店はリンクにしない。
/// 押したときだけ開く（先読みしない。サイトへのアクセスは増えない）。サイトの確認画面は利用者が押す。
const _meruhen = 'https://meruhenworld.pt.teramoba2.com/';
const _teramobaStoreUrls = {
  'nagamachiminami': '${_meruhen}nagamachiminami',
  'saiwaichou': '${_meruhen}saiwaichou',
  'vegasnakakecho': 'https://vegasmobile.pt.teramoba2.com/hl-117',
};
const _daidataHalls = {'pscube:c740601:20': '101200'};
const site777VisibleDays = 8;

/// 形だけでなく実在する日か（2026-13-01 などを弾く）。
DateTime? _realDay(String day) {
  if (!RegExp(r'^\d{4}-\d{2}-\d{2}$').hasMatch(day)) return null;
  final parsed = DateTime.tryParse('${day}T00:00:00Z');
  if (parsed == null) return null;
  final back =
      '${parsed.year.toString().padLeft(4, '0')}-${parsed.month.toString().padLeft(2, '0')}-${parsed.day.toString().padLeft(2, '0')}';
  return back == day ? parsed : null;
}

/// P-STATION（台データオンライン）の今の営業日（日本時間3時切り替え。PCの business_day と同じ）。
String site777Today(DateTime now) => now
    .toUtc()
    .add(const Duration(hours: 9 - 3))
    .toIso8601String()
    .substring(0, 10);

/// 台のページのURL。リンクにしない台は null。[models] は旧サイトセブン互換用（台データオンラインでは不要）。
String? rackSiteUrl(
  String store,
  int rack,
  String day,
  DateTime now, {
  Map<int, String> models = const {},
}) {
  final target = _realDay(day);
  if (rack < 1 || target == null) return null;
  final base = _teramobaStoreUrls[store];
  if (base != null) {
    return '$base/standgraph/?rack_no=$rack&target_date=$day';
  }
  final hall = _daidataHalls[store];
  if (hall == null) return null;
  final todayText = site777Today(now);
  final today = DateTime.parse('${todayText}T00:00:00Z');
  final days = (today.difference(target).inHours / 24).round();
  if (days >= site777VisibleDays) return null;
  final linkDay = days < 0 ? todayText : day;
  return 'https://daidata.goraggio.com/$hall/detail?unit=$rack&target_date=$linkDay';
}

/// サイトセブンの記録の出典URL（大当り一覧 D3300）の機種の番号。サイトセブン以外・形が違うときは null。
String? site777ModelCode(SlotRecord record) {
  if (record.extra['source_site'] != 'site777') return null;
  final url = Uri.tryParse(record.extra['source_url']?.toString() ?? '');
  final mdc = url?.queryParameters['mdc'] ?? '';
  return url != null &&
          url.scheme == 'https' &&
          url.host == 'm.site777.jp' &&
          RegExp(r'^\d{1,10}$').hasMatch(mdc)
      ? mdc
      : null;
}

/// 台番号→機種の番号。同じ台は、いちばん新しい日のサイトセブンの記録を使う（入れ替えた台は新しい機種）。
Map<int, String> rackModelCodes(Iterable<SlotRecord> records, String store) {
  final latest = <int, (String, String)>{};
  for (final r in records) {
    if (r.store != store) continue;
    final code = site777ModelCode(r);
    if (code == null) continue;
    final seen = latest[r.rack];
    if (seen == null || r.day.compareTo(seen.$1) > 0) {
      latest[r.rack] = (r.day, code);
    }
  }
  return {for (final e in latest.entries) e.key: e.value.$2};
}
