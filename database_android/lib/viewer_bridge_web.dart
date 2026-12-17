import 'dart:convert';
import 'dart:js_interop';
import 'dart:js_interop_unsafe';

@JS('databaseViewer.pick')
external JSPromise<JSString?> _pick();

@JS('databaseViewer.fromUrl')
external JSPromise<JSString?> _fromUrl(JSString url);

@JS('databaseViewer.fromRemote')
external JSPromise<JSString?> _fromRemote(
  JSString url,
  JSString? known,
  JSString? windowFrom,
);

@JS('databaseViewer.getRemote')
external JSString? _getRemote();

@JS('databaseViewer.setRemote')
external void _setRemote(JSString? url);

@JS('databaseViewer.save')
external JSPromise<JSString?> _save(
  JSString text,
  JSBoolean meruhen,
  JSString? keepId,
);

@JS('databaseViewer.saveIf')
external JSPromise<JSString?> _saveIf(
  JSString text,
  JSString? keepId,
  JSString? expectRev,
);

@JS('databaseViewer.loadedId')
external JSString? _loadedId();

@JS('databaseViewer.loadedRev')
external JSString? _loadedRev();

@JS('databaseViewer.load')
external JSPromise<JSString?> _load();

@JS('databaseViewer.exportBackup')
external JSPromise<JSAny?> _exportBackup();

@JS('databaseViewer.setPscubeType')
external JSPromise<JSString?> _setPscubeType(
  JSString scope,
  JSString machine,
  JSString? type,
);

/// ファイルを選んで読んだ結果（軽くしたJSON）。選ばなければ null。
Future<String?> pickBackup() async => (await _pick().toDart)?.toDart;

@JS('databaseViewer.readEventMetadata')
external JSPromise<JSString> _readEventMetadata();

/// 端末に保存済みのイベントと、その本文を読んだ時点の版。
Future<({String? events, String? rev})> loadViewerEventMetadata() async {
  final text = (await _readEventMetadata().toDart).toDart;
  return (events: text, rev: (jsonDecode(text) as Map)['rev'] as String?);
}

/// 同じサイトの中のファイルを読む（手元での確認用）。
Future<String?> backupFromUrl(String url) async =>
    (await _fromUrl(url.toJS).toDart)?.toDart;

/// 本体を保存し、その本体の目印（2026-11-26 点検④。段階B1の差枚表を本体と対応させる）を返す。[keepId] を渡すと
/// その目印のまま（記録を変えないイベントだけの保存）。P’s CUBE・目印を返さない古い橋渡しは null。
Future<String?> saveViewerData(
  String text, {
  bool meruhen = false,
  String? keepId,
}) async => (await _save(text.toJS, meruhen.toJS, keepId?.toJS).toDart)?.toDart;

/// メルヘンの本体を、読んだときの書き込みの版 [expectRev]（[loadedViewerDataRev]・要約の `rev`。版の無い
/// 古い本体は null）が今も同じときだけ保存する（2026-12-15）。別のタブが先に保存していたら何も書かずに
/// `conflict: true` を返す。
Future<({bool conflict, String? id, String? rev})> saveViewerDataIf(
  String text, {
  String? keepId,
  String? expectRev,
}) async {
  final raw = (await _saveIf(
    text.toJS,
    keepId?.toJS,
    expectRev?.toJS,
  ).toDart)?.toDart;
  if (raw == null) return (conflict: false, id: null, rev: null);
  final map = jsonDecode(raw) as Map<String, dynamic>;
  if (map['conflict'] == true) {
    return (conflict: true, id: null, rev: null);
  }
  return (
    conflict: false,
    id: map['id'] is String ? map['id'] as String : null,
    rev: map['rev'] is String ? map['rev'] as String : null,
  );
}

Future<String?> loadViewerData() async => (await _load().toDart)?.toDart;

/// 直前の [loadViewerData]（または [saveViewerData]）の本体の目印。目印の無い古い本体・P’s CUBEは null。
String? loadedViewerDataId() {
  try {
    return _loadedId()?.toDart;
  } on Object {
    return null;
  }
}

/// 直前の [loadViewerData]（または [saveViewerData]・[saveViewerDataIf]）の書き込みの版。
/// 無い・版の無い古い本体・P’s CUBEは null。
String? loadedViewerDataRev() {
  try {
    return _loadedRev()?.toDart;
  } on Object {
    return null;
  }
}

@JS('databaseViewer.loadSummary')
external JSPromise<JSString?> _loadSummary();

/// 端末に保存した本文の要約（`{envelope, days}` のJSON）。記録の中身は読み込まない。無い・読めない・
/// 調べられないときは null（その場合は [loadViewerData] で本文を読む）。
Future<String?> loadViewerSummary() async {
  try {
    return (await _loadSummary().toDart)?.toDart;
  } on Object {
    return null;
  }
}

@JS('databaseViewer.loadMarks')
external JSPromise<JSString?> _loadMarks();

@JS('databaseViewer.saveMarksIf')
external JSPromise<JSBoolean> _saveMarksIf(JSString text, JSString? expected);

@JS('databaseViewer.storageReport')
external JSPromise<JSString?> _storageReport();

@JS('databaseViewer.phase')
external JSPromise<JSAny?> _phase(JSString name, JSBoolean done);

/// この端末の保存の診断（web/storage_report.mjs、2026-10-31）。保存した内容は読み直さない。
/// 調べられなければ、その理由の1行。
Future<List<String>> viewerStorageLines() async {
  try {
    final text = (await _storageReport().toDart)?.toDart;
    return text == null
        ? const []
        : (jsonDecode(text) as List).map((e) => '$e').toList();
  } on Object catch (error) {
    return ['この端末の保存（診断）：確認できませんでした（$error）'];
  }
}

/// 重い読み込み（[name]：open・drive）の始まりと終わり。途中でページが終わったら次に開いたときに
/// 数える。記録できなくても読み込みは続ける。
Future<void> markViewerPhase(String name, {required bool done}) async {
  try {
    await _phase(name.toJS, done.toJS).toDart;
  } on Object {
    // 診断の記録だけなので、読み込みは止めない。
  }
}

@JS('databaseViewer.autoUpdateHold')
external JSPromise<JSString?> _autoUpdateHold();

/// 前回のGoogleドライブの更新が途中で終わっていたら、起動時の自動更新を止めている期限（ISO）。
/// 止めていない・調べられないときは null（その場合は今までどおり自動で更新する）。
Future<String?> autoUpdateHeldUntil() async {
  try {
    return (await _autoUpdateHold().toDart)?.toDart;
  } on Object {
    return null;
  }
}

@JS('databaseViewer.checkDayCache')
external JSPromise<JSString?> _checkDayCache();

/// 段階B0：端末の本体と日別キャッシュを日ごとに照合し、結果を診断に控える（読むだけ。表示・保存は変えない）。
/// 結果の状態（`match`・`mismatch` など）。照合しなかった・失敗したときは null。
Future<String?> checkViewerDayCache() async {
  try {
    return (await _checkDayCache().toDart)?.toDart;
  } on Object {
    return null;
  }
}

@JS('databaseViewer.checkCalendar')
external JSPromise<JSString?> _checkCalendar(
  JSFunction onDay,
  JSFunction finish,
);

/// 段階B1：日別キャッシュを1日ずつ読み、その日の記録（JSONの配列）を [onDay] に渡す。全部渡したら [finish]
/// を呼び、その返事（照合の結果のJSON）を診断に控える（読むだけ。表示・保存は変えない）。結果の状態
/// （`match`・`mismatch` など）。照合しなかった・失敗したときは null。
Future<String?> checkViewerCalendar({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
}) async {
  try {
    final result = await _checkCalendar(
      ((JSString day, JSString rows) => onDay(rows.toDart)).toJS,
      (() => finish().toJS).toJS,
    ).toDart;
    return result?.toDart;
  } on Object {
    return null;
  }
}

@JS('databaseViewer.checkScores')
external JSPromise<JSString?> _checkScores(
  JSFunction onDay,
  JSFunction finish,
  JSString? from,
);

/// 段階B2：[checkViewerCalendar] と同じ形で、日・機種一覧の採点を日別キャッシュから照合し、診断に控える。
/// [from] より前の日は読まない（採点の対象の日と前30日だけ）。
Future<String?> checkViewerScores({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
  String? from,
}) async {
  try {
    final result = await _checkScores(
      ((JSString day, JSString rows) => onDay(rows.toDart)).toJS,
      (() => finish().toJS).toJS,
      from?.toJS,
    ).toDart;
    return result?.toDart;
  } on Object {
    return null;
  }
}

@JS('databaseViewer.checkTrend')
external JSPromise<JSString?> _checkTrend(JSFunction onDay, JSFunction finish);

/// 段階B3：[checkViewerCalendar] と同じ形で、台の推移を日別キャッシュ（全日）から照合し、診断に控える。
Future<String?> checkViewerTrend({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
}) async {
  try {
    final result = await _checkTrend(
      ((JSString day, JSString rows) => onDay(rows.toDart)).toJS,
      (() => finish().toJS).toJS,
    ).toDart;
    return result?.toDart;
  } on Object {
    return null;
  }
}

@JS('databaseViewer.checkNextDay')
external JSPromise<JSString?> _checkNextDay(
  JSFunction onDay,
  JSFunction finish,
  JSString? from,
);

/// 段階B4：[checkViewerScores] と同じ形で、翌日候補・★を日別キャッシュの窓から照合し、診断に控える。
/// [from] より前の日は読まない（対象の日と前60日だけ）。
Future<String?> checkViewerNextDay({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
  String? from,
}) async {
  try {
    final result = await _checkNextDay(
      ((JSString day, JSString rows) => onDay(rows.toDart)).toJS,
      (() => finish().toJS).toJS,
      from?.toJS,
    ).toDart;
    return result?.toDart;
  } on Object {
    return null;
  }
}

@JS('databaseViewer.checkAnswer')
external JSPromise<JSString?> _checkAnswer(
  JSFunction onDay,
  JSFunction finish,
  JSString? from,
);

/// 段階B6（2026-12-17 決め直し）：[checkViewerNextDay] と同じ形で、答え合わせと新規予測（試験）を日別キャッシュの窓（その日と
/// 前61暦日）から照合し、診断に控える。[from] より前の日は読まない。
Future<String?> checkViewerAnswer({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
  String? from,
}) async {
  try {
    final result = await _checkAnswer(
      ((JSString day, JSString rows) => onDay(rows.toDart)).toJS,
      (() => finish().toJS).toJS,
      from?.toJS,
    ).toDart;
    return result?.toDart;
  } on Object {
    return null;
  }
}

@JS('databaseViewer.checkVariety')
external JSPromise<JSString?> _checkVariety(
  JSFunction onDay,
  JSFunction finish,
);

/// 段階B5：[checkViewerTrend] と同じ形で、入替・低稼働／🌈の週表／本日の🌈／イベント週表の集計／4大おすすめを
/// 日別キャッシュ（全日。入替・低稼働とイベント週表の集計は期間を区切らない）から照合し、診断に控える。
Future<String?> checkViewerVariety({
  required void Function(String rowsJson) onDay,
  required String Function() finish,
}) async {
  try {
    final result = await _checkVariety(
      ((JSString day, JSString rows) => onDay(rows.toDart)).toJS,
      (() => finish().toJS).toJS,
    ).toDart;
    return result?.toDart;
  } on Object {
    return null;
  }
}

/// 本体と別に置いた🌈の印（JSONの配列）。無ければ null。
Future<String?> loadRainbowMarks() async => (await _loadMarks().toDart)?.toDart;

Future<bool> saveRainbowMarksIf(String text, String? expected) async =>
    (await _saveMarksIf(text.toJS, expected?.toJS).toDart).toDart;

/// Googleのスクリプト（…/exec）から、Driveの最新を読む。ファイルの書き出し
/// 時刻が [unlessExportedAt]（表示中の内容の時刻）と同じなら、先頭の1行だけで
/// 読むのをやめて null を返す（中身が同じなので読み直さない）。
Future<String?> backupFromRemote(
  String url, {
  String? unlessExportedAt,
  String? windowFrom,
}) async => (await _fromRemote(
  url.toJS,
  unlessExportedAt?.toJS,
  windowFrom?.toJS,
).toDart)?.toDart;

@JS('databaseViewer.windowMeta')
external JSPromise<JSString?> _windowMeta();

@JS('databaseViewer.saveWindowMetaIf')
external JSPromise<JSString> _saveWindowMetaIf(JSString text, JSString rev);

@JS('databaseViewer.enterWindow')
external JSPromise<JSString?> _enterWindow(JSString bodyRev);

@JS('databaseViewer.windowDays')
external JSPromise<JSString?> _windowDays();

@JS('databaseViewer.readDays')
external JSPromise<JSString> _readDays(
  JSString? from,
  JSString? to,
  JSFunction onDay,
);

/// 段階B7：日別読み込みの外枠と版（JSON `{text, rev}`）。日別読み込みでなければ null。
Future<String?> loadWindowMeta() async => (await _windowMeta().toDart)?.toDart;

/// 段階B7：外枠を版 [rev] が同じときだけ保存する。JSON `{rev}` か `{conflict: true}`。
Future<String> saveWindowMetaIf(String text, String rev) async =>
    (await _saveWindowMetaIf(text.toJS, rev.toJS).toDart).toDart;

/// 段階B7：本体の版が [bodyRev] のとき、日別読み込みに入る。入ったら外枠の版、入らなければ null。
Future<String?> enterViewerWindow(String bodyRev) async =>
    (await _enterWindow(bodyRev.toJS).toDart)?.toDart;

/// 段階B7：日別キャッシュの全日（JSON の配列）。無ければ null。
Future<String?> viewerWindowDays() async =>
    (await _windowDays().toDart)?.toDart;

/// 段階B7：日別キャッシュの [from]〜[to] を古い日から1日ずつ [onDay] に渡す。結果のJSON（`{status, days, records}`）。
Future<String> readViewerDayRange({
  String? from,
  String? to,
  required void Function(String day, String rowsJson) onDay,
}) async => (await _readDays(
  from?.toJS,
  to?.toJS,
  ((JSString day, JSString rows) => onDay(day.toDart, rows.toDart)).toJS,
).toDart).toDart;

/// 自動読み込みに使うスクリプトのURL（この端末に覚える）。
String? loadRemoteUrl() => _getRemote()?.toDart;

void saveRemoteUrl(String? url) => _setRemote(url?.toJS);

Future<void> exportPscubeBackup() async => await _exportBackup().toDart;

@JS('databaseViewer.fetchShared')
external JSPromise<JSString> _fetchShared(JSString url, JSString file);

@JS('databaseViewer.postShared')
external JSPromise<JSString> _postShared(JSString url, JSString text);

@JS('databaseViewer.pscubeEvents')
external JSPromise<JSString> _pscubeEvents();

@JS('databaseViewer.mergePscubeShared')
external JSPromise<JSString?> _mergePscubeShared(JSString text);

@JS('databaseViewer.curves')
external JSPromise<JSString> _curves(JSString url, JSString refs);

/// 1日分のグラフの線（[通し番号, 線] の一覧のJSON）を、Googleのスクリプトから読む。
Future<String> fetchViewerCurves(String url, String refs) async =>
    (await _curves(url.toJS, refs.toJS).toDart).toDart;

/// 共有カレンダー（EVENT_CALENDAR.md）：共有ファイル（[file] は events・pscube-events）を読む。
Future<String> fetchSharedEvents(String url, String file) async =>
    (await _fetchShared(url.toJS, file.toJS).toDart).toDart;

/// イベントをスクリプトへ送り、返事の文字を返す。
Future<String> postSharedEvents(String url, String text) async =>
    (await _postShared(url.toJS, text.toJS).toDart).toDart;

/// P’s CUBEの端末のイベント（JSON）。
Future<String> pscubeTimedEvents() async =>
    (await _pscubeEvents().toDart).toDart;

/// P’s CUBEの共有ファイルを端末に足す。変わらなければ null。
Future<String?> mergePscubeSharedEvents(String text) async =>
    (await _mergePscubeShared(text.toJS).toDart)?.toDart;

@JS('databaseViewer.download')
external void _download(JSString name, JSString text);

/// [text] を [name] のファイルとして保存する（iPhoneでは「ファイル」に保存できる）。
void downloadText(String name, String text) => _download(name.toJS, text.toJS);

Future<String?> setPscubeMachineType(
  String scope,
  String machine,
  String? type,
) async =>
    (await _setPscubeType(scope.toJS, machine.toJS, type?.toJS).toDart)?.toDart;

@JS('databaseViewer.setDateEvent')
external JSPromise<JSString?> _setDateEvent(
  JSString scope,
  JSString day,
  JSString? name,
);

/// P’s CUBEの日付のイベント名を閲覧ページの端末に保存する（null・空はイベントなし）。
Future<String?> setPscubeDateEvent(
  String scope,
  String day,
  String? name,
) async =>
    (await _setDateEvent(scope.toJS, day.toJS, name?.toJS).toDart)?.toDart;

@JS('databaseViewer.setDateEventDays')
external JSPromise<JSString?> _setDateEventDays(
  JSString scope,
  JSArray<JSString> days,
  JSString? name,
);

/// P’s CUBEのイベントカレンダー：先の日・期間にも同じ名前を付ける（null・空はイベントなし）。
Future<String?> setPscubeDateEventDays(
  String scope,
  List<String> days,
  String? name,
) async => (await _setDateEventDays(
  scope.toJS,
  [for (final d in days) d.toJS].toJS,
  name?.toJS,
).toDart)?.toDart;

// 画面の選択（例：回っていない台の期間・ゲーム数）を端末に覚える。メルヘン・P’s CUBEの
// どちらのページでも使えるよう、橋渡し（databaseViewer）を通さず localStorage を直接使う。
// 覚えられない（プライベートブラウズなど）ときは、覚えずに既定の値で動く。
@JS('localStorage.getItem')
external JSString? _settingGet(JSString key);

@JS('localStorage.setItem')
external void _settingSet(JSString key, JSString value);

String? loadViewerSetting(String key) {
  try {
    return _settingGet(key.toJS)?.toDart;
  } catch (_) {
    return null;
  }
}

void saveViewerSetting(String key, String value) {
  try {
    _settingSet(key.toJS, value.toJS);
  } catch (_) {}
}

@JS('window.open')
external JSObject? _windowOpen(JSString url, JSString target);

/// 別のタブでサイトのページを開く（狙い台一覧の台番号、2026-11-17）。開いたタブから閲覧ページを
/// 操作されないよう opener を外す（noopener を指定すると開けたかどうかが分からなくなるため、開いたあとで外す）。
/// 開けなかった（ポップアップを止められた）ら false。
bool openExternalUrl(String url) {
  try {
    final opened = _windowOpen(url.toJS, '_blank'.toJS);
    if (opened == null) return false;
    try {
      opened.setProperty('opener'.toJS, null);
    } catch (_) {}
    return true;
  } catch (_) {
    return false;
  }
}
