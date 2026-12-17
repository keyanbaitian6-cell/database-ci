/// Web以外で使う、何もしない版（テスト用）。
Future<String?> pickBackup() async => null;

Future<({String? events, String? rev})> loadViewerEventMetadata() async =>
    (events: null, rev: null);

Future<String?> backupFromUrl(String url) async => null;

Future<String?> saveViewerData(
  String text, {
  bool meruhen = false,
  String? keepId,
}) async => null;

Future<({bool conflict, String? id, String? rev})> saveViewerDataIf(
  String text, {
  String? keepId,
  String? expectRev,
}) async => (conflict: false, id: null, rev: null);

Future<String?> loadViewerData() async => null;

String? loadedViewerDataId() => null;

String? loadedViewerDataRev() => null;

Future<String?> loadViewerSummary() async => null;

Future<String?> loadRainbowMarks() async => null;

Future<bool> saveRainbowMarksIf(String text, String? expected) async => true;

Future<List<String>> viewerStorageLines() async => const [];

Future<void> markViewerPhase(String name, {required bool done}) async {}

Future<String?> autoUpdateHeldUntil() async => null;

Future<String?> checkViewerDayCache() async => null;

Future<String?> checkViewerCalendar({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
}) async => null;

Future<String?> checkViewerScores({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
  String? from,
}) async => null;

Future<String?> checkViewerTrend({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
}) async => null;

Future<String?> checkViewerNextDay({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
  String? from,
}) async => null;

Future<String?> checkViewerVariety({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
}) async => null;

Future<String?> checkViewerAnswer({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
  String? from,
}) async => null;

Future<String?> backupFromRemote(
  String url, {
  String? unlessExportedAt,
  String? windowFrom,
}) async => null;

Future<String?> loadWindowMeta() async => null;

Future<String> saveWindowMetaIf(String text, String rev) async =>
    '{"conflict":true}';

Future<String?> enterViewerWindow(String bodyRev) async => null;

Future<String?> viewerWindowDays() async => null;

Future<String> readViewerDayRange({
  String? from,
  String? to,
  required void Function(String day, String rowsJson) onDay,
}) async => '{"status":"unavailable"}';

String? loadRemoteUrl() => null;

void saveRemoteUrl(String? url) {}

Future<void> exportPscubeBackup() async {}

void downloadText(String name, String text) {}

Future<String> fetchViewerCurves(String url, String refs) async =>
    throw UnsupportedError('グラフの線はWeb版だけで読みます。');

Future<String> fetchSharedEvents(String url, String file) async => '';

Future<String> postSharedEvents(String url, String text) async => '';

Future<String> pscubeTimedEvents() async => '[]';

Future<String?> mergePscubeSharedEvents(String text) async => null;

Future<String?> setPscubeMachineType(
  String scope,
  String machine,
  String? type,
) async => null;

Future<String?> setPscubeDateEvent(
  String scope,
  String day,
  String? name,
) async => null;

Future<String?> setPscubeDateEventDays(
  String scope,
  List<String> days,
  String? name,
) async => null;

/// 画面の選択（例：回っていない台の期間）。テストでは覚えるだけ。
final _settings = <String, String>{};

String? loadViewerSetting(String key) => _settings[key];

void saveViewerSetting(String key, String value) => _settings[key] = value;

/// 別のタブでサイトのページを開く（Web以外・テストでは開かない）。
bool openExternalUrl(String url) => false;
