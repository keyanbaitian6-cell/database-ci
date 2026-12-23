import 'dart:async';
import 'dart:convert';

import 'capture_health_ui.dart';

import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart';

import 'answer_check.dart';
import 'calendar_day_net.dart';
import 'candidate_list_page.dart';
import 'day_score_check.dart';
import 'day_comment.dart';
import 'data_checks.dart';
import 'exploratory_page.dart';
import 'list_views.dart';
import 'machine_sections.dart';
import 'models.dart';
import 'next_day_check.dart';
import 'variety_pages_check.dart';
import 'answer_day_check.dart';
import 'rainbow_today.dart' show rainbowTodayDay;
import 'daily_net_page.dart';
import 'daily_learning_fallback.dart';
import 'daily_learning_page.dart';
import 'date_events.dart';
import 'event_calendar_page.dart';
import 'event_candidates_card.dart';
import 'event_history.dart';
import 'event_name_dialog.dart';
import 'pscube_calendar_note.dart';
import 'pscube_suffix.dart' show meruhenSuffixStores;
import 'pscube_suffix_page.dart';
import 'pscube_validation_page.dart';
import 'rack_site_link.dart' show rackModelCodes, rackSiteUrl;
import 'rack_suffix.dart';
import 'rack_trend_check.dart';
import 'rainbow_marks.dart';
import 'remote_curve.dart';
import 'setting_estimate_presentation.dart';
import 'shared_widgets.dart';
import 'store_pattern_page.dart';
import 'theme.dart';
import 'variety_idle.dart';
import 'variety_week.dart';
import 'pscube_absent_days.dart';
import 'viewer_bridge.dart';
import 'viewer_data.dart';
import 'viewer_pages.dart';
import 'viewer_window.dart';

/// iPhoneなどで見るための閲覧専用ページ（Web）。
///
/// `flutter build web -t lib/viewer_main.dart` で作る。取り込み・保存はしない。
/// DriveなどにあるバックアップJSONを端末の中だけで読み、Android版と同じ
/// 採点・翌日候補・表とグラフ（画像は使わず、保存したグラフの線から描く）で見せる。
void main() {
  // 画面試験（tool/test_*_browser.mjs）が `?semantics` を付けて開いたときだけ、読み上げ用の木（文字を探すのに
  // 使う）を起動の最初から有効にする（2026-11-28）。試験が途中で入口を押して有効にすると、自動更新の描き直しと
  // 重なった回に、その後の画面の変化が木に届かなくなり、CI の試験が時々落ちた（画面そのものは正しく出ている）。
  // 利用者の端末は `?semantics` を付けないので、今までどおり。
  if (Uri.base.queryParameters.containsKey('semantics')) {
    WidgetsFlutterBinding.ensureInitialized();
    _semantics = SemanticsBinding.instance.ensureSemantics();
  }
  runApp(const ViewerApp());
}

/// 試験のときに有効にした読み上げ用の木を保つ（手放すと無効に戻る）。
// ignore: unused_element
SemanticsHandle? _semantics;

class ViewerApp extends StatelessWidget {
  const ViewerApp({super.key});

  @override
  Widget build(BuildContext context) => SettingEstimatePresentation(
    child: MaterialApp(
      title: 'database 閲覧',
      debugShowCheckedModeBanner: false,
      theme: buildAppTheme(),
      home: const ViewerHome(),
    ),
  );
}

/// [store] の [day] より前の30日間に、記録がある日の数（採点の比較に使える日数）。
int historyDays(List<SlotRecord> all, String store, String day) {
  final first = DateTime.parse(day)
      .subtract(const Duration(days: 30))
      .toIso8601String()
      .substring(0, 10);
  return {
    for (final r in all)
      if (r.store == store &&
          r.day.compareTo(first) >= 0 &&
          r.day.compareTo(day) < 0)
        r.day,
  }.length;
}

/// この閲覧ページが [store] のカレンダーイベントを保持しているか。
/// メルヘン版とP-STATION版は別データのため、別サイトの店舗には空文字ではなく null（比較しない）を渡す（2026-12-05 レビュー⑩）。
bool viewerHasEventsForStore(ViewerData data, String store) =>
    data.source == 'pscube' ? isPscubeStore(store) : !isPscubeStore(store);

class ViewerHome extends StatefulWidget {
  const ViewerHome({
    super.key,
    this.initialData,
    this.initialEventCandidates,
    this.initialEventCandidatesStatus,
    this.initialRemote,
    this.fetchShared,
    this.now,
    this.openSite,
    this.savePscubeType,
    this.dayStore = const ViewerDayStore(),
  });

  /// 段階B7：日別読み込みの保存先（試験では差し替える）。
  final ViewerDayStore dayStore;

  /// 読み込み済みの内容で開く場合に指定する（通常はブラウザ内の保存内容を読む）。
  final ViewerData? initialData;

  /// テスト・初期表示用：読み込み済みのイベント別注目候補（PC独立生成・参考）。
  final EventCandidatesDoc? initialEventCandidates;

  /// テスト用：イベント別注目候補の読み込み状態。
  final EventCandidatesStatus? initialEventCandidatesStatus;

  /// テスト用：Driveの読み込み先URLの初期値。null は通常どおりブラウザ保存から読む。
  final String? initialRemote;

  /// テスト用：共有ファイル取得の差し替え。null は通常の [fetchSharedEvents]。
  final Future<String> Function(String url, String file)? fetchShared;

  /// テスト用：現在時刻。null は端末の時刻。
  final DateTime Function()? now;

  /// テスト用：外部データサイトを開く関数。null はブラウザの新しいタブで開く。
  final bool Function(String url)? openSite;

  /// テスト用：P’s CUBE機種タイプ変更の差し替え。null は通常の [setPscubeMachineType]。
  final Future<String?> Function(String scope, String machine, String? type)?
  savePscubeType;
  @override
  State<ViewerHome> createState() => _ViewerHomeState();
}

class _ViewerHomeState extends State<ViewerHome> {
  ViewerData? _data;

  /// 表示中の本体の、端末に保存した本体の目印（2026-11-26 点検④。段階B1の差枚表を本体と対応させる。
  /// [dayNetStamp]）。目印の無い古い本体・手元確認の ?load= は null（差枚表を使わない）。
  String? _bodyId;
  var _loading = true;

  /// Driveの自動読み込みに使う、Googleのスクリプトのアドレス（未設定なら null）。
  String? _remote;
  var _syncing = false;

  /// サイトにデータが無い台の日ごとの1行（P-STATION、2026-12-07）。読み込むたびに取り直す。
  Map<String, String> _absentDays = const {};
  String? _absentFor;

  void _loadAbsentDays(String url) {
    _absentFor = url;
    fetchSharedEvents(url, 'pscube-absent').then((text) {
      final days = parsePscubeAbsentDays(text);
      if (mounted && _absentFor == url) setState(() => _absentDays = days);
    }, onError: (Object _) {});
  }

  /// Driveの最新かどうかを最後に確かめた時刻（中身が同じで読み直さなかったときも）。
  DateTime? _checkedAt;
  String? _error;
  String? _store;
  String? _day;
  final _query = TextEditingController();

  /// 結果のリスト（右下の「一番上へ」ボタンで戻す）。
  final _scroll = ScrollController();

  // 表示中の日の採点（読み込んだ内容・店舗・日付が変わったときだけ計算し直す）。
  // 読み込んだ内容は、読み込むたびに1つ進む番号で見分ける。
  Object? _scoredFor;

  /// 選んでいる日のお店のひとこと（day_comment.dart、2026-11-04）。採点と同じく、データ・店・日が
  /// 変わったときだけ作り直す。
  String _comment = '';
  var _dataVersion = 0;
  List<(SlotRecord, ScoreResult)> _digest = const [];
  ({List<ProvisionalCandidate> candidates, int machines, int judged})?
  _candidates;

  /// PC独立生成の店舗別・イベント別注目候補（参考・検証中）。未更新GASや未生成時は null。
  EventCandidatesDoc? _eventCandidates;

  /// 最後の読み込みの状態（null は未読み込み。保存分だけを出している）。2026-12-05 レビュー⑤'。
  EventCandidatesStatus? _eventCandidatesStatus;
  int? _sharedEventsSaveConflicts;

  /// 本体と別に置いた🌈の印（端末の 'rainbow_marks'、2026-10-29）。起動時に読み、付け外し・共有の
  /// 取り込みで更新する。表示する内容には [_show] で必ず当てる（本体に前から入っている印とは
  /// 付け外しした時刻の新しい方）。
  Map<String, RainbowMark> _deviceMarks = const {};
  final _suffixPick = ValueNotifier<RackSuffixPick?>(null);

  // 段階B7（VIEWER_DAY_STORE.md、2026-12-17）：日別読み込み。[_windowMeta] が null のときは今までどおり本体で表示する。
  /// 外枠（本体から記録を除いたもの）と、その書き込みの版。
  String? _windowMeta;
  String? _windowMetaRev;

  /// 日別キャッシュにある全日（古い順）。
  List<String> _windowAll = const [];

  /// 読み込んだ最も古い日（null は全日）。
  String? _windowFrom;

  /// 窓より前の日の索引（数え終えるまで null）。
  OlderIndex? _older;

  /// 読み足し中の処理（同時に1つ）。
  Future<bool>? _windowTask;

  /// 窓より前の索引を作る処理（同時に1つ）。
  Future<void>? _indexTask;
  var _windowLoading = false;
  var _hooksInstalled = false;

  Future<String> _fetchShared(String url, String file) =>
      (widget.fetchShared ?? fetchSharedEvents)(url, file);

  @override
  void initState() {
    super.initState();
    _remote = widget.initialRemote;
    // 台の画面の🌈のボタン（RAINBOW.md「iPhoneから付ける」）。
    viewerRainbowEditor = _editRainbow;
    // 差枚の一覧で選んだ台番の末尾（rack_suffix.dart。閲覧ページだけ）。
    viewerSuffixPick = _suffixPick;
    _eventCandidates =
        widget.initialEventCandidates ??
        EventCandidatesDoc.tryParse(loadViewerSetting(eventCandidatesCacheKey));
    _eventCandidatesStatus = widget.initialEventCandidatesStatus;
    if (widget.initialData case final data?) {
      _show(data);
      _loading = false;
    } else {
      _start();
    }
  }

  @override
  void dispose() {
    if (viewerRainbowEditor == _editRainbow) viewerRainbowEditor = null;
    if (viewerSuffixPick == _suffixPick) viewerSuffixPick = null;
    if (_hooksInstalled) viewerWindowHooks = null;
    _suffixPick.dispose();
    _query.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _start() async {
    _remote ??= loadRemoteUrl();
    await _readDeviceMarks();
    // 手元での確認用：同じサイト内のファイルを ?load= で読む。
    final loadUrl = Uri.base.queryParameters['load'];
    // 起動時の旧本文（数十MB）は表示データを作って画面へ渡したら手放す。自動更新を待つ関数と分けることで、
    // 後続の更新・照合まで旧本文がフレームに残らないようにする（2026-12-15）。
    await _openInitialBody(loadUrl);
    if (mounted) setState(() => _loading = false);
    // 日別読み込み：いちばん新しい日の値がそろう分（62日）を出したら、直近92日まで読み足す（その間も画面は使える）。
    if (_windowMeta != null && _windowAll.isNotEmpty && mounted) {
      await _ensureFrom(windowStart(_windowAll.last, windowDays));
    }
    // 前の内容をすぐ出してから、Driveの最新を読みに行く。
    if (_remote != null && loadUrl == null) {
      // 前回の更新が途中で止まっていたら、しばらく自動では更新しない（落ち続けて開けなくなるのを防ぐ）。
      // 手動の更新ボタンは、いつでも使える。
      if (await autoUpdateHeldUntil() != null) {
        if (mounted) {
          setState(() {
            const hold = '前回の更新が途中で止まったため、自動更新を止めています（更新ボタンで試せます）。';
            _error = _error == null ? hold : '$_error\n$hold';
          });
        }
      } else {
        await _refreshFromDrive();
      }
    }
    // 日別読み込み：窓より前の日の小さな索引（最終🌈など）と、カレンダーの差枚表（控えが無いとき）を裏で作る。
    if (_windowMeta != null && mounted) await _buildWindowIndex();
  }

  /// 起動時に保存済みの本文（または `?load=` のファイル）を読んで表示データを作る段。
  /// 読み込んだ本文文字列を後続の自動更新へ持ち越さないよう [_start] から分離する。
  Future<void> _openInitialBody(String? loadUrl) async {
    // 保存の診断（web/storage_report.mjs）：端末の内容を開く間にページが終わったら、次に開いたときに数える。
    await markViewerPhase('open', done: false);
    try {
      if (loadUrl == null && await _openWindow()) return;
      String? text = loadUrl != null
          ? await backupFromUrl(loadUrl)
          : await loadViewerData();
      _bodyId = loadUrl != null ? null : loadedViewerDataId();
      if (text != null) {
        final parsed = ViewerData.parse(text);
        text = null;
        _show(parsed);
      }
    } catch (error) {
      _error = '前に読み込んだ内容を開けませんでした。もう一度読み込んでください。\n$error';
    } finally {
      await markViewerPhase('open', done: true);
    }
  }

  /// 段階B7：日別読み込みで開く。外枠と日別キャッシュの全日が読め、いちばん新しい日の値がそろう分（62暦日）を
  /// 読めたら表示して true。日別読み込みでない・読めないときは false（呼び出し側は今までどおり本体を読む）。
  Future<bool> _openWindow() async {
    try {
      final metaJson = await widget.dayStore.meta();
      if (metaJson == null) return false;
      final decoded = jsonDecode(metaJson);
      if (decoded is! Map ||
          decoded['text'] is! String ||
          decoded['rev'] is! String) {
        return false;
      }
      final days = await _readWindowDays();
      if (days == null || days.isEmpty) return false;
      _windowMeta = decoded['text'] as String;
      _windowMetaRev = decoded['rev'] as String;
      _windowAll = days;
      final from = _clampFrom(windowStart(days.last, windowFirstDays));
      final data = await _readWindow(from);
      if (data == null) {
        _leaveWindow();
        return false;
      }
      _windowFrom = from;
      _bodyId = null;
      _show(data);
      return true;
    } on Object {
      _leaveWindow();
      return false;
    }
  }

  Future<List<String>?> _readWindowDays() async {
    final text = await widget.dayStore.days();
    if (text == null) return null;
    final decoded = jsonDecode(text);
    if (decoded is! List) return null;
    return [
      for (final d in decoded)
        if (d is String && isValidRecordDay(d)) d,
    ]..sort();
  }

  /// [from] が全日の最初の日以前なら null（全日）。
  String? _clampFrom(String? from) =>
      from == null ||
          _windowAll.isEmpty ||
          from.compareTo(_windowAll.first) <= 0
      ? null
      : from;

  /// 外枠に、日別キャッシュの [from] 以降の記録を入れた内容。読めなければ null。
  /// [to] まで（null は最後の日まで）を読み、読んだ記録の後ろに [keep]（表示中の記録。読み足しのとき）を足す。
  /// 読み足しで表示中の範囲を読み直さないので、同じ日の記録を2組持たない（メモリの山を下げる）。
  Future<ViewerData?> _readWindow(
    String? from, {
    String? to,
    List<SlotRecord> keep = const [],
  }) async {
    final meta = _windowMeta;
    if (meta == null) return null;
    final rows = <Object?>[];
    final result = jsonDecode(
      await widget.dayStore.read(
        from,
        to,
        (day, json) => rows.addAll(ViewerData.decodeDayRows(json)),
      ),
    );
    if (result is! Map || result['status'] != 'ok') return null;
    final doc = Map<String, dynamic>.from(jsonDecode(meta) as Map)
      ..['records'] = (rows..addAll(keep));
    return ViewerData.fromDocument(doc);
  }

  /// 日別読み込みをやめる（本体に戻る・読めない）。
  void _leaveWindow() {
    _windowMeta = null;
    _windowMetaRev = null;
    _windowAll = const [];
    _windowFrom = null;
    _older = null;
    _installWindowHooks();
  }

  /// 日別読み込みの間だけ、ほかの画面が使う決まり（日付の並び・最終🌈・読み足し）を置く。
  void _installWindowHooks() {
    if (_windowMeta == null) {
      if (_hooksInstalled) viewerWindowHooks = null;
      _hooksInstalled = false;
      return;
    }
    viewerWindowHooks = ViewerWindowHooks(
      loadedFrom: _windowFrom,
      older: _older,
      ensureFrom: _ensureFrom,
      current: () => _data,
    );
    _hooksInstalled = true;
  }

  /// 日別読み込みで、[from] 以降（null は全日）の記録をそろえる。そろったら true（本体で表示中はいつも true）。
  Future<bool> _ensureFrom(String? from) {
    if (_windowMeta == null) return Future.value(true);
    final want = _clampFrom(from);
    final loaded = _windowFrom;
    if (loaded == null) return Future.value(true);
    if (want != null && want.compareTo(loaded) >= 0) return Future.value(true);
    final running = _windowTask;
    if (running != null) return running.then((_) => _ensureFrom(from));
    final task = _extendWindow(want);
    _windowTask = task;
    return task.whenComplete(() => _windowTask = null);
  }

  Future<bool> _extendWindow(String? from) async {
    // 画面を組み立てている途中に呼ばれても、組み立てが終わってから状態を変える。
    await Future<void>.delayed(Duration.zero);
    // Googleドライブの更新と重ねない（更新は読んだときの範囲の記録で表示を差し替えるため）。
    while (_syncing && mounted) {
      await Future<void>.delayed(const Duration(milliseconds: 200));
    }
    if (!mounted || _windowMeta == null) return false;
    setState(() => _windowLoading = true);
    await markViewerPhase('open', done: false);
    try {
      // 表示中の範囲（[loaded] 以降）は読み直さず、足りない古い日だけを読んで、表示中の記録に足す。
      final loaded = _windowFrom, shown = _data;
      final data = loaded != null && shown != null
          ? await _readWindow(
              from,
              to: shiftDay(loaded, -1),
              keep: shown.records,
            )
          : await _readWindow(from);
      if (data == null || !mounted || _windowMeta == null) return false;
      setState(() {
        _windowFrom = from;
        if (_older?.before != from) _older = null;
        _show(data);
      });
      if (from != null && _older == null) unawaited(_buildWindowIndex());
      return true;
    } on Object catch (error) {
      _say('古い日の記録を読み込めませんでした：$error');
      return false;
    } finally {
      await markViewerPhase('open', done: true);
      if (mounted) setState(() => _windowLoading = false);
    }
  }

  /// カレンダーの差枚表の目印（日別読み込み）。記録が変わる（Googleの書き出し・日が増える）と変わる。
  String? _windowNetStamp(ViewerData data) {
    final at = data.exportedAtText;
    if (at == null || at.isEmpty || _windowAll.isEmpty) return null;
    return 'window|$at|${_windowAll.length}|${_windowAll.last}';
  }

  /// 日別キャッシュを古い日から1日ずつ読み、窓より前の日の索引と、（控えが無いとき・[tableAlso]）カレンダーの
  /// 差枚表を作る。記録は持たない。
  /// 同時に1つだけ（続けて呼ばれたら順に。要らなくなった分は下の判断で何もしない）。[force]：🌈の印が変わったなど。
  Future<void> _buildWindowIndex({bool tableAlso = false, bool force = false}) {
    final task = (_indexTask ?? Future<void>.value()).then(
      (_) => _buildWindowIndexNow(tableAlso: tableAlso, force: force),
    );
    _indexTask = task;
    return task.whenComplete(() {
      if (identical(_indexTask, task)) _indexTask = null;
    });
  }

  Future<void> _buildWindowIndexNow({
    required bool tableAlso,
    required bool force,
  }) async {
    final data = _data;
    if (_windowMeta == null || data == null || !mounted) return;
    final from = _windowFrom;
    final stamp = _windowNetStamp(data);
    final needTable =
        stamp != null &&
        (tableAlso ||
            StoredDayNets.decode(loadViewerSetting(dayNetTableKey), stamp) ==
                null);
    if (!needTable && (from == null || (!force && _older?.before == from))) {
      return;
    }
    final older = from == null ? null : OlderIndex(from, data.rainbowMarks);
    final table = needTable ? DayNetTable() : null;
    try {
      final result = jsonDecode(
        await widget.dayStore.read(
          null,
          needTable || from == null ? null : shiftDay(from, -1),
          (day, json) {
            final records = ViewerData.recordsOfRows(jsonDecode(json) as List);
            table?.addRecords(records);
            older?.addRecords(day, records);
          },
        ),
      );
      if (result is! Map || result['status'] != 'ok') {
        throw StateError('$result');
      }
    } on Object {
      // 索引を作れないと、台の画面の最終🌈・推移が出せない。全日を読み足して、全記録で出す。
      if (mounted && _windowMeta != null && from != null) {
        unawaited(_ensureFrom(null));
      }
      return;
    }
    if (_windowMeta == null || !mounted) return;
    if (table != null && stamp != null) {
      saveViewerSetting(dayNetTableKey, encodeDayNetTable(table, stamp));
    }
    setState(() {
      if (_windowFrom == from) _older = older;
      _netData = null;
      _installWindowHooks();
      viewerDataRevision.value++;
    });
  }

  /// 段階B0が全日一致したあと、日別読み込みに入る（次に開いたときから）。本体の版が照合のときと同じときだけ。
  /// [rev] は照合（B0）を始める前に控えた本体の版。照合のあとで別のタブ・同じページが本体を書き替えていたら
  /// 版が違うので入らない（照合したのと違う本体のまま日別読み込みに入らない）。
  Future<void> _enterWindow(String? rev) async {
    if (rev == null || _data?.source == 'pscube') return;
    try {
      await widget.dayStore.enter(rev);
    } on Object {
      // 入れなければ、次の更新でまた試す。
    }
  }

  /// 日別読み込みの外枠を [change] で変えて保存し、表示のイベントを替える（記録は読み直さない）。変えなければ false。
  /// 別のタブが先に保存していたら、最新の外枠に当て直す（3回まで）。
  Future<bool> _saveWindowEvents(String? Function(String meta) change) async {
    var meta = _windowMeta, rev = _windowMetaRev;
    for (var attempt = 0; attempt < 3; attempt++) {
      if (meta == null || rev == null) break;
      final text = change(meta);
      if (text == null || text == meta) {
        if (attempt > 0) _windowMeta = meta;
        return false;
      }
      final saved = jsonDecode(await widget.dayStore.saveMetaIf(text, rev));
      if (saved is Map && saved['rev'] is String) {
        _windowMeta = text;
        _windowMetaRev = saved['rev'] as String;
        final shown = _data;
        if (shown != null && mounted) {
          setState(() => _show(shown.withDateEventsOf(text)));
        }
        return true;
      }
      final latest = await widget.dayStore.meta();
      final decoded = latest == null ? null : jsonDecode(latest);
      if (decoded is! Map) break;
      meta = decoded['text'] as String?;
      rev = decoded['rev'] as String?;
    }
    throw StateError(
      'ほかの画面で同時に保存されたため、イベントを保存できませんでした。ページを開き直してから、もう一度保存してください。',
    );
  }

  /// 全期間を使う画面を開く。日別読み込みなら、先に全日を読み足す。
  Future<void> _openFull(Widget Function(ViewerData data) page) async {
    if (!await _ensureFrom(null) || !mounted) return;
    final data = _data;
    if (data == null) return;
    await Navigator.of(context)
        .push(MaterialPageRoute<void>(builder: (_) => page(data)));
  }

  /// 要約JSON（`{envelope, days, rev}`）から、読み取り時点の書き込みの版を取り出す。
  static String? _summaryRev(String summary) {
    try {
      final decoded = jsonDecode(summary);
      if (decoded is Map && decoded['rev'] is String) {
        return decoded['rev'] as String;
      }
    } on Object {
      // 要約が壊れているときは prepareMergeFromSummary も null になる。
    }
    return null;
  }

  /// 共有ファイル読み込み（web/shared_events.mjs の fetchShared）の中止期限切れか。
  static bool _isSharedTimeout(Object error) =>
      '$error'.contains('終わらなかったため、やめました');

  /// Googleドライブの最新を取得・統合・保存して画面表示を更新する段。
  /// 旧表示データや本文文字列を後続の共有データ取得・段階B0〜B5の照合へ持ち越さないよう
  /// [_refreshFromDrive] から分離し、保存の成否と続行可否だけを返す（2026-12-15）。
  Future<({bool saved, bool continueAfter})> _syncDriveBody(
    String url, {
    required bool manual,
  }) async {
    // 保存の診断：Driveの内容を読み・合わせ・保存する間（メモリの山）にページが終わったら数える。
    await markViewerPhase('drive', done: false);
    var saved = false;
    try {
      final knownExportedAtText = _data?.exportedAtText;
      final knownExportedAt = _data?.exportedAt;
      final windowed = _windowMeta != null;
      String? incoming = windowed
          ? await widget.dayStore.fetch(
              url,
              unlessExportedAt: knownExportedAtText,
              // 記録は受け取らない（日別キャッシュは橋渡しが全日を更新する）。合わせたあとで1日ずつ読み直す。
              windowFrom: windowNoRecords,
            )
          : await backupFromRemote(url, unlessExportedAt: knownExportedAtText);
      if (!mounted) return (saved: false, continueAfter: false);
      _checkedAt = DateTime.now();
      if (incoming == null) {
        if (manual && mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(
                'Googleドライブの内容は変わっていません'
                '${knownExportedAt == null ? '' : '（${_when(knownExportedAt)}書き出し）'}。',
              ),
            ),
          );
        }
      } else if (windowed) {
        // 段階B7：日別キャッシュは橋渡しが全日を更新済み。外枠だけを今の統合と同じ規則で合わせて保存する（本体は書かない）。
        final merged = await _mergeWindow(incoming);
        incoming = null;
        if (!mounted) return (saved: false, continueAfter: false);
        final data = merged == null ? null : await _readWindow(_windowFrom);
        if (!mounted) return (saved: false, continueAfter: false);
        if (merged != null) {
          saved = true;
          if (data == null) throw StateError('日別キャッシュを読めませんでした。');
          setState(() => _show(data));
          _say(merged.note ?? 'Googleドライブの最新を読み込みました（直近の日を表示しています）。');
        }
      } else {
        // 前に読み込んだ内容と合わせる（新しい方を使い、Driveに無い古い日は残す）。
        // 端末の本文の記録の日がすべてDriveの内容に含まれるときは、本文の記録（数十MB）を読み込まず、要約だけで
        // 合わせる（更新1回のメモリの山を下げる）。そうでなければ、今までどおり本文を読んで合わせる。
        String? saveText;
        String? expectRev;
        late ViewerData data;
        String? note;
        {
          String? stored;
          var summarized = false;
          ({String text, String? note, ViewerData data})? merged;
          try {
            final summary = await loadViewerSummary();
            if (summary != null) {
              expectRev = _summaryRev(summary);
              merged = ViewerData.prepareMergeFromSummary(summary, incoming);
              summarized = merged != null;
            }
          } on Object {
            merged = null;
          }
          if (merged == null) {
            // 2026-11-26 点検②：端末の本文を読めない・壊れているときは、初回（本文が無い）と同じ扱いにしない。
            // Driveの新着だけを保存すると、端末だけにあった古い日を失う。保存せずに見送り、次の更新でまた試す。
            try {
              stored = await loadViewerData();
            } on Object catch (error) {
              throw StoredBodyUnreadable('端末に保存した内容を読めませんでした（$error）。');
            }
            expectRev = loadedViewerDataRev();
            merged = ViewerData.prepareMerge(stored, incoming);
          }
          data = merged.data;
          note = merged.note;
          if (summarized || merged.text != stored) saveText = merged.text;
          incoming = null;
          stored = null;
          merged = null;
        }
        if (saveText != null) {
          if (data.source == 'pscube') {
            await saveViewerData(saveText, meruhen: false);
            saveText = null;
            _bodyId = null;
            saved = true;
          } else {
            // メルヘン本体：読み取り時点の書き込みの版（expectRev）と照合して保存する（2026-12-15）。
            // 別のタブが先にイベントや新版を保存していたら最新の本文を読み直して再統合し、先の保存を巻き戻さない。
            const maxAttempts = 3;
            var currentRev = expectRev;
            for (var attempt = 0; attempt < maxAttempts; attempt++) {
              final result = await saveViewerDataIf(
                saveText!,
                expectRev: currentRev,
              );
              if (!result.conflict) {
                saveText = null;
                _bodyId = result.id;
                saved = true;
                break;
              }
              if (attempt == maxAttempts - 1) {
                throw StateError(
                  'ほかの画面で同時に保存されたため、今回の更新を保存しませんでした。もう一度更新してください。',
                );
              }
              String? latest;
              try {
                latest = await loadViewerData();
              } on Object catch (error) {
                throw StoredBodyUnreadable('端末に保存した内容を読めませんでした（$error）。');
              }
              final latestId = loadedViewerDataId();
              currentRev = loadedViewerDataRev();
              final remerged = ViewerData.prepareMerge(latest, saveText);
              data = remerged.data;
              note = remerged.note;
              if (remerged.text == latest) {
                // 別のタブがさらに新しい本体を保存済み：巻き戻さず、その最新を表示する。
                saveText = null;
                _bodyId = latestId;
                saved = false;
                break;
              }
              saveText = remerged.text;
            }
          }
        }
        if (!mounted) return (saved: saved, continueAfter: false);
        final message =
            note ?? 'Googleドライブの最新（${data.records.length}台）を読み込みました。';
        // 共有取得・B0〜B5の前に画面も新しい表示データへ切り替え、ウィジェット木から旧表示データへの参照を切る。
        setState(() => _show(data));
        if (mounted) {
          ScaffoldMessenger.of(context)
              .showSnackBar(SnackBar(content: Text(message)));
        }
      }
    } on StoredBodyUnreadable catch (error) {
      _error =
          '$error Googleドライブの最新は、端末の履歴を消さないよう保存せずに見送りました'
          '${_data == null ? '' : '（前に読み込んだ内容を表示しています）'}。もう一度更新してください。'
          '続くときは「バックアップを読み込む」で全期間のバックアップを読み込んでください。';
    } catch (error) {
      _error = 'Googleドライブから読めませんでした（前に読み込んだ内容を表示しています）。\n$error';
    } finally {
      await markViewerPhase('drive', done: true);
    }
    return (saved: saved, continueAfter: true);
  }

  /// 段階B7：Driveの窓の内容 [incoming] と外枠を合わせて保存する。外枠の方が新しいときは null（保存しない）。
  /// 別のタブが先に外枠を保存していたら、最新の外枠と合わせ直す（3回まで）。
  Future<({ViewerData data, String? note})?> _mergeWindow(
    String incoming,
  ) async {
    var meta = _windowMeta, rev = _windowMetaRev;
    for (var attempt = 0; attempt < 3; attempt++) {
      if (meta == null || rev == null) break;
      final merged = ViewerData.prepareWindowMerge(meta, incoming);
      if (merged == null) return null;
      final saved = jsonDecode(
        await widget.dayStore.saveMetaIf(merged.meta, rev),
      );
      if (saved is Map && saved['rev'] is String) {
        _windowMeta = merged.meta;
        _windowMetaRev = saved['rev'] as String;
        _windowAll = await _readWindowDays() ?? _windowAll;
        return (data: merged.data, note: merged.note);
      }
      final latest = await widget.dayStore.meta();
      final decoded = latest == null ? null : jsonDecode(latest);
      if (decoded is! Map) break;
      meta = decoded['text'] as String?;
      rev = decoded['rev'] as String?;
    }
    throw StateError('ほかの画面で同時に保存されたため、今回の更新を保存しませんでした。ページを開き直してください。');
  }

  /// Googleのスクリプト経由で、Driveの最新（database-viewer.json）を読む。
  /// 表示中の内容と同じ書き出しなら、先頭の1行だけで読むのをやめ、組み立て直し・
  /// 保存し直し・採点のやり直しもしない（開くたびに同じ中身を丸ごと読み直すと、
  /// 通信と計算で電池を使うため）。読めなければ、前に読み込んだ内容のまま理由を
  /// 出す。[manual] は利用者が押したとき（変わっていなくても知らせる）。
  Future<void> _refreshFromDrive({bool manual = false}) async {
    final url = _remote;
    if (url == null || _syncing || _loading || _windowLoading) return;
    setState(() {
      _syncing = true;
      _error = null;
    });
    try {
      final sync = await _syncDriveBody(url, manual: manual);
      if (!sync.continueAfter) return;
      // 共有カレンダー：Driveの中身が変わっていなくても、ほかの端末で入れたイベントは取り込む。
      await _pullShared(url);
      // 段階B7：日別読み込みの間は本体を使わないので、B0〜B6の照合はしない。カレンダーの差枚表は日別キャッシュから
      // 作り直し、窓より前の索引も数え直す（読むだけ）。
      if (_windowMeta != null) {
        if (sync.saved) await _buildWindowIndex(tableAlso: true);
        return;
      }
      // 段階B0（VIEWER_DAY_STORE.md）：本体を保存し直したら、日別キャッシュと日ごとに同じかを照合して診断に控える。
      // 読むだけで表示は変えない。更新と重ならないよう、更新中の印（_syncing）を外す前に行う。
      final checkedRev = sync.saved ? loadedViewerDataRev() : null;
      final dayCache = sync.saved ? await checkViewerDayCache() : null;
      // 段階B1（VIEWER_DAY_STORE.md）：カレンダーの日ごとの差枚を日別キャッシュから1日ずつ計算し、今の計算と
      // 照合して診断に控える。カレンダーに出す値は今までの計算のまま（読み先はまだ切り替えない）。
      if (sync.saved) await _checkCalendarFromCache();
      // 段階B2：日・機種一覧の台の点数を、日別キャッシュの「その日と前30暦日」だけから計算して照合する（表示は変えない）。
      if (sync.saved) await _checkScoresFromCache();
      // 段階B3：台の推移（直近7記録と各日の点数）を、日別キャッシュから作って照合する（表示は変えない）。
      if (sync.saved) await _checkTrendFromCache();
      // 段階B4：翌日候補・★を、日別キャッシュの窓（その日と前30暦日、幸町のジャグラー・ハナハナは前60暦日）から出して照合する（表示は変えない）。
      if (sync.saved) await _checkNextDayFromCache();
      // 段階B5：入替・低稼働／🌈の週表／本日の🌈／イベント週表の集計／4大おすすめを、日別キャッシュ（全日）から作って照合する（表示は変えない）。
      if (sync.saved) await _checkVarietyFromCache();
      // 段階B6（2026-12-17 決め直し）：答え合わせと新規予測（試験）を、日別キャッシュの窓（その日と前61暦日）から出して照合する（表示は変えない）。
      if (sync.saved) await _checkAnswerFromCache();
      // 段階B7：本体と日別キャッシュが全日一致したら、次に開いたときから日別読み込みで開く。
      if (dayCache == 'match') await _enterWindow(checkedRev);
    } finally {
      if (mounted) setState(() => _syncing = false);
    }
  }

  Future<void> _checkScoresFromCache() async {
    final data = _data;
    if (data == null || data.source == 'pscube') return;
    // 1回の更新で比べるのは1店の、最新の日と順に回す1日だけ（採点は1日730台で数秒かかり、窓の記録がメモリを
    // 使う。day_score_check.dart）。店は更新のたびに交互にし、順に回す日は店ごとに「最後に比べた日」で覚える
    // （2026-11-22：以前は全店共通の並びの位置で覚え、新しい日が入るたびにずれて一巡しなかった）。
    const storeKey = 'database-viewer-b2-store';
    final stores = {for (final r in data.records) r.store}.toList()..sort();
    if (stores.isEmpty) return;
    final storeAt =
        (int.tryParse(loadViewerSetting(storeKey) ?? '') ?? 0) % stores.length;
    final store = stores[storeAt];
    final key = 'database-viewer-b2-day:$store';
    final pick = pickScoreDays(
      {
        for (final r in data.records)
          if (r.store == store) r.day,
      },
      loadViewerSetting(key),
      rotating: 1,
    );
    final check = DayScoreCheck(data.records, pick.targets, store: store);
    final status = await checkViewerScores(
      onDay: (rowsJson) => check.addDay(jsonDecode(rowsJson) as List),
      finish: () => jsonEncode(check.finish()),
      from: check.from,
    );
    if (status == 'match' || status == 'mismatch') {
      saveViewerSetting(storeKey, '${(storeAt + 1) % stores.length}');
      final next = pick.next;
      if (next != null) saveViewerSetting(key, next);
    }
  }

  Future<void> _checkNextDayFromCache() async {
    final data = _data;
    if (data == null || data.source == 'pscube') return;
    // B2と同じく、1回の更新で比べるのは1店の、最新の日と順に回す1日だけ。店は更新のたびに交互にし、順に回す日は
    // 店ごとに「最後に比べた日」で覚える（next_day_check.dart）。
    const storeKey = 'database-viewer-b4-store';
    final stores = {for (final r in data.records) r.store}.toList()..sort();
    if (stores.isEmpty) return;
    final storeAt =
        (int.tryParse(loadViewerSetting(storeKey) ?? '') ?? 0) % stores.length;
    final store = stores[storeAt];
    final key = 'database-viewer-b4-day:$store';
    final pick = pickScoreDays(
      {
        for (final r in data.records)
          if (r.store == store) r.day,
      },
      loadViewerSetting(key),
      rotating: 1,
    );
    final check = NextDayCheck(data.records, pick.targets, store: store);
    final status = await checkViewerNextDay(
      onDay: (rowsJson) => check.addDay(jsonDecode(rowsJson) as List),
      finish: () => jsonEncode(check.finish()),
      from: check.from,
    );
    if (status == 'match' || status == 'mismatch') {
      saveViewerSetting(storeKey, '${(storeAt + 1) % stores.length}');
      final next = pick.next;
      if (next != null) saveViewerSetting(key, next);
    }
  }

  Future<void> _checkVarietyFromCache() async {
    final data = _data;
    if (data == null || data.source == 'pscube') return;
    // B2・B4と同じく、1回の更新で比べるのは1店の、最新の日と順に回す1日だけ。入替・低稼働とイベント週表の集計は
    // 期間を区切らないので、日別キャッシュは全日を読む（variety_pages_check.dart）。店は更新のたびに交互にし、
    // 順に回す日は店ごとに「最後に比べた日」で覚える。
    const storeKey = 'database-viewer-b5-store';
    final stores = {for (final r in data.records) r.store}.toList()..sort();
    if (stores.isEmpty) return;
    final storeAt =
        (int.tryParse(loadViewerSetting(storeKey) ?? '') ?? 0) % stores.length;
    final store = stores[storeAt];
    final key = 'database-viewer-b5-day:$store';
    final pick = pickScoreDays(
      {
        for (final r in data.records)
          if (r.store == store) r.day,
      },
      loadViewerSetting(key),
      rotating: 1,
    );
    final check = VarietyPagesCheck(
      data.records,
      pick.targets,
      store: store,
      rainbowMarks: data.rainbowMarks,
      today: rainbowTodayDay(DateTime.now()),
    );
    final status = await checkViewerVariety(
      onDay: (rowsJson) => check.addDay(jsonDecode(rowsJson) as List),
      finish: () => jsonEncode(check.finish()),
    );
    if (status == 'match' || status == 'mismatch') {
      saveViewerSetting(storeKey, '${(storeAt + 1) % stores.length}');
      final next = pick.next;
      if (next != null) saveViewerSetting(key, next);
    }
  }

  Future<void> _checkAnswerFromCache() async {
    final data = _data;
    if (data == null || data.source == 'pscube') return;
    // B2・B4と同じく、1回の更新で比べるのは1店の、最新の日と順に回す1日だけ。店は更新のたびに交互にし、
    // 順に回す日は店ごとに「最後に比べた日」で覚える（answer_day_check.dart）。
    const storeKey = 'database-viewer-b6-store';
    final stores = {for (final r in data.records) r.store}.toList()..sort();
    if (stores.isEmpty) return;
    final storeAt =
        (int.tryParse(loadViewerSetting(storeKey) ?? '') ?? 0) % stores.length;
    final store = stores[storeAt];
    final key = 'database-viewer-b6-day:$store';
    final pick = pickScoreDays(
      {
        for (final r in data.records)
          if (r.store == store) r.day,
      },
      loadViewerSetting(key),
      rotating: 1,
    );
    final check = AnswerDayCheck(
      data.records,
      pick.targets,
      store: store,
      saved: data.answerCandidates,
    );
    final status = await checkViewerAnswer(
      onDay: (rowsJson) => check.addDay(jsonDecode(rowsJson) as List),
      finish: () => jsonEncode(check.finish()),
      from: check.from,
    );
    if (status == 'match' || status == 'mismatch') {
      saveViewerSetting(storeKey, '${(storeAt + 1) % stores.length}');
      final next = pick.next;
      if (next != null) saveViewerSetting(key, next);
    }
  }

  Future<void> _checkTrendFromCache() async {
    final data = _data;
    if (data == null || data.source == 'pscube') return;
    // 1回の更新で比べるのは1店の、いちばん新しい日の30台だけ（推移は期間を区切らないので日別キャッシュは全日を読む。
    // 台ごとに7日分を採点する）。店は更新のたびに交互にし、台は店ごとに「最後に比べた台番号」で覚えて一巡する。
    const storeKey = 'database-viewer-b3-store';
    final stores = {for (final r in data.records) r.store}.toList()..sort();
    if (stores.isEmpty) return;
    final storeAt =
        (int.tryParse(loadViewerSetting(storeKey) ?? '') ?? 0) % stores.length;
    final store = stores[storeAt];
    final key = 'database-viewer-b3-rack:$store';
    final pick = pickTrendRacks(
      data.records,
      store,
      after: int.tryParse(loadViewerSetting(key) ?? ''),
    );
    if (pick.targets.isEmpty) return;
    final check = RackTrendCheck(data.records, pick.targets);
    final status = await checkViewerTrend(
      onDay: (rowsJson) => check.addDay(jsonDecode(rowsJson) as List),
      finish: () => jsonEncode({
        ...check.finish(),
        'store': store,
        'day': pick.targets.first.day,
      }),
    );
    if (status == 'match' || status == 'mismatch') {
      saveViewerSetting(storeKey, '${(storeAt + 1) % stores.length}');
      saveViewerSetting(key, pick.next == null ? '' : '${pick.next}');
    }
  }

  Future<void> _checkCalendarFromCache() async {
    final data = _data;
    if (data == null || data.source == 'pscube') return;
    final table = DayNetTable();
    // 照合する本体の目印は、照合を始める前に決める（照合中に本体が替わったら、控えた表はその本体には使われない）。
    final stamp = dayNetStamp(data, _bodyId);
    final status = await checkViewerCalendar(
      onDay: (rowsJson) => table.addDay(jsonDecode(rowsJson) as List),
      finish: () {
        final result = compareDayNets(table, data.records);
        // 一致した表だけをカレンダーに使う（2026-11-25 段階B1の切り替え）。診断にも、表で表示していることを出す。
        if (result['status'] == 'match' && stamp != null) {
          result['switched'] = true;
        }
        return jsonEncode(result);
      },
    );
    // 一致したら差枚表を控えて、カレンダーはその表から出す。一致しない・照合できなかったときは控えを消し、今の計算に戻す。
    // 照合しなかった（止めている間・日別キャッシュの無い端末）ときは触らない（本体の目印が違えば表は使われない）。
    if (status == 'match' && stamp != null) {
      saveViewerSetting(dayNetTableKey, encodeDayNetTable(table, stamp));
    } else if (status != null) {
      saveViewerSetting(dayNetTableKey, '');
    }
    _netData = null; // 次にカレンダーを開くとき、控えを読み直す。
  }

  Future<void> _pullEventCandidates(String url) async {
    try {
      final raw = await fetchSharedEvents(url, 'event-candidates');
      final parsed = EventCandidatesDoc.tryParse(raw);
      final status = eventCandidatesStatusOf(raw);
      if (parsed != null) saveViewerSetting(eventCandidatesCacheKey, raw);
      if (mounted) {
        setState(() {
          if (parsed != null) _eventCandidates = parsed;
          _eventCandidatesStatus = status;
        });
      }
    } on Object {
      // 古いスクリプト・未生成・通信の失敗では、保存分をそのまま出し、イベントのある日に理由を1行出す。
      if (mounted) {
        setState(() => _eventCandidatesStatus = EventCandidatesStatus.error);
      }
    }
  }

  /// 共有イベントの反映（メルヘン）：最新の本文と書き込みの版を読み、別のタブが先に保存していれば
  /// 読み直して再適用することで、別タブの新しい本体やイベントを巻き戻さない（2026-12-15）。
  Future<void> _applyMeruhenSharedEvents(String shared) async {
    if (_windowMeta != null) {
      // 段階B7：日別読み込みの間は外枠のイベントに足す（本体は書かない）。
      try {
        await _saveWindowEvents(
          (meta) => ViewerData.withSharedEvents(meta, shared),
        );
        _sharedEventsSaveConflicts = null;
      } on StateError {
        _sharedEventsSaveConflicts = 3;
      }
      return;
    }
    const maxAttempts = 3;
    for (var attempt = 0; attempt < maxAttempts; attempt++) {
      final stored = await loadViewerData();
      if (stored == null) return;
      final keepId = loadedViewerDataId();
      final rev = loadedViewerDataRev();
      final text = ViewerData.withSharedEvents(stored, shared);
      if (text == null) {
        _sharedEventsSaveConflicts = null;
        if (attempt > 0) {
          _bodyId = keepId;
          if (mounted) setState(() => _show(ViewerData.parse(stored)));
        }
        return;
      }
      // イベントだけを足した保存は記録を変えないので、最新の本文と同じ本体の目印（keepId）を保つ。
      final saved = await saveViewerDataIf(
        text,
        keepId: keepId,
        expectRev: rev,
      );
      if (!saved.conflict) {
        _sharedEventsSaveConflicts = null;
        _bodyId = saved.id;
        if (mounted) setState(() => _show(ViewerData.parse(text)));
        return;
      }
    }
    _sharedEventsSaveConflicts = maxAttempts;
  }

  /// 共有カレンダー（EVENT_CALENDAR.md）：ほかの端末で入れたイベントを取り込む。共有ファイルが
  /// 無い・古いスクリプト・通信の失敗では何もしない（次に読むときにまた試す）。
  /// 1つが中止期限で切れたときは同じGoogleスクリプトへの残りの共有読み込みを省き、待ちを重ねない。
  Future<void> _pullShared(String url) async {
    final source = _data?.source;
    if (_data == null) return;
    try {
      if (source == 'pscube') {
        try {
          final text = await mergePscubeSharedEvents(
            await fetchSharedEvents(url, 'pscube-events'),
          );
          if (text != null && mounted) {
            setState(() => _show(ViewerData.parse(text)));
          }
        } on Object catch (error) {
          if (_isSharedTimeout(error)) {
            if (mounted) {
              setState(
                () => _eventCandidatesStatus = EventCandidatesStatus.error,
              );
            }
            return;
          }
          // 期限切れ以外の失敗ではイベント別候補も読む。
        }
        await _pullEventCandidates(url);
        return;
      }
      try {
        final shared = await fetchSharedEvents(url, 'events');
        // 表示中のイベントで変わらないと分かれば、端末の本体は読まない。
        final currentEvents = _data?.dateEvents;
        if (currentEvents != null &&
            ViewerData.sharedEventsChange(currentEvents, shared)) {
          await _applyMeruhenSharedEvents(shared);
        } else {
          _sharedEventsSaveConflicts = null;
        }
      } on Object catch (error) {
        if (_isSharedTimeout(error)) {
          if (mounted) {
            setState(
              () => _eventCandidatesStatus = EventCandidatesStatus.error,
            );
          }
          return;
        }
        // 期限切れ以外の失敗では🌈・イベント別候補も読む。
      }
      // ほかの端末（別のiPhoneなど）で付け外しした🌈。PCが取り込む前でも表示に入れる。本体とは別の
      // 印だけを書き、本体は読み直さない（本体の書き直しと読み直しで、iPhoneが落ちた、2026-10-29）。
      try {
        final shared = sharedRainbowMarks(
          await fetchSharedEvents(url, 'rainbow'),
        );
        if (shared != null && shared.isNotEmpty) {
          await _addDeviceMarks((_) => shared.values);
        }
      } on Object catch (error) {
        if (_isSharedTimeout(error)) {
          if (mounted) {
            setState(
              () => _eventCandidatesStatus = EventCandidatesStatus.error,
            );
          }
          return;
        }
        // 古いスクリプト（🌈を足す前）・通信の失敗では何もしない。
      }
      await _pullEventCandidates(url);
    } on Object {
      // 表示中の内容はそのまま。
    }
  }

  /// 起動時に印を読む。読み取りに失敗しても本体は表示できるようにする。
  Future<void> _readDeviceMarks() async {
    try {
      _deviceMarks = rainbowMarksFromText(await loadRainbowMarks());
    } on Object {
      // 保存時は改めて読み、壊れていればその時点でエラーを返す。
    }
  }

  /// 印を足して端末に保存し、表示へ当てる。本体（数十MB）は読み書きしない。全部の印を返す。
  /// 別タブが先に書いた場合は、最新の印に操作を当て直す。
  Future<Map<String, RainbowMark>> _addDeviceMarks(
    Iterable<RainbowMark> Function(Map<String, RainbowMark>) changes,
  ) async {
    const maxAttempts = 3;
    for (var attempt = 0; attempt < maxAttempts; attempt++) {
      final stored = await loadRainbowMarks();
      final current = mergeRainbowMarks(
        _data?.rainbowMarks ?? const {},
        rainbowMarksFromText(stored).values,
      ).marks;
      final marks = mergeRainbowMarks(current, changes(current)).marks;
      final text = rainbowMarksText(marks);
      if (text == stored && text == rainbowMarksText(_deviceMarks)) {
        return marks;
      }
      if (text != stored && !await saveRainbowMarksIf(text, stored)) continue;
      _deviceMarks = marks;
      final shown = _data;
      if (shown != null && mounted) {
        setState(() => _show(shown.withRainbowMarks(marks), rainbowOnly: true));
      }
      // 日別読み込み：窓より前の日の🌈の印も変わりうるので、索引を数え直す（裏で）。
      if (_windowMeta != null && _windowFrom != null) {
        unawaited(_buildWindowIndex(force: true));
      }
      return marks;
    }
    throw StateError(
      'ほかの画面で同時に保存されたため、$rainbowMarkの印を保存できませんでした。もう一度操作してください。',
    );
  }

  /// 台の画面の🌈のボタン（RAINBOW.md「iPhoneから付ける」）：端末に保存してすぐ表示に入れ、
  /// 共有ファイルへ送る（PCは開いたとき・カレンダーやバラエティ🌈のタブを開いたときに取り込む）。
  Future<ViewerData?> _editRainbow(SlotRecord record, bool on) async {
    final data = _data;
    if (data == null || data.source == 'pscube') return null;
    // 印は本体（数十MB）と別の 'rainbow_marks' に書く。本体は読み書きしない（2026-10-29。それまでは
    // 付け外しのたびに本体をまるごと読み書きし、iPhoneで🌈を付けると落ちた）。
    final marks = await _addDeviceMarks(
      (current) => [nextRainbowMark(current, record, on, DateTime.now())],
    );
    final next = _data;
    final done = on
        ? '${record.rack}番台に$rainbowMarkを付けました。'
        : '${record.rack}番台の$rainbowMarkを外しました。';
    final url = _remote;
    if (url == null) {
      _say('$done（この端末だけ。PCへ届けるには、Googleドライブの自動読み込みを設定してください）');
      return next;
    }
    try {
      final result = await sendSharedRainbowMarks(
        marks,
        (body) => postSharedEvents(url, body),
        canBatch: () async =>
            sharedRainbowCanBatch(await fetchSharedEvents(url, 'diagnostic')),
      );
      _say(
        result.ok
            ? '$done PCへ送りました（PCで開いたときに取り込みます）。'
            : '$done PCへは送れませんでした（次に付け外しするときにまた送ります）：${result.message}',
      );
    } catch (error) {
      _say('$done PCへは送れませんでした（次に付け外しするときにまた送ります）：$error');
    }
    return next;
  }

  /// 共有カレンダーへ、この端末の入力時刻つきイベントを全部送る（前に送れなかった分も届く）。
  Future<void> _pushShared({required bool pscube}) async {
    final url = _remote;
    final data = _data;
    const saved = 'イベントはこの端末に保存しました。';
    if (url == null || data == null) {
      _say('$saved ほかの端末と共有するには、Googleドライブの自動読み込みを設定してください。');
      return;
    }
    try {
      final body = pscube
          ? jsonEncode({
              'file': 'pscube-events',
              'events': jsonDecode(await pscubeTimedEvents()),
            })
          : ViewerData.sharedEventsBody(data.dateEvents.values);
      final result = ViewerData.sharedResult(await postSharedEvents(url, body));
      _say(
        result.ok
            ? result.message
            : '$saved 共有には送れませんでした（次に保存するときにまた送ります）：${result.message}',
      );
    } catch (error) {
      _say('$saved 共有には送れませんでした（次に保存するときにまた送ります）：$error');
    }
  }

  void _say(String text) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  Future<void> _editRemote() async {
    if (_loading || _syncing) return;
    final field = TextEditingController(text: _remote ?? '');
    final result = await showDialog<String>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Googleドライブの自動読み込み'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Googleのスクリプト（Apps Script）の「ウェブアプリのURL」（…/exec）を貼ると、'
              '開くたびにGoogleドライブの最新を読みます。URLはこの端末にだけ覚えます。'
              '人には教えないでください。',
              style: TextStyle(fontSize: 13, color: AppColors.ash),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: field,
              keyboardType: TextInputType.url,
              decoration: const InputDecoration(
                labelText: 'ウェブアプリのURL',
                hintText: 'https://script.google.com/macros/s/…/exec',
              ),
            ),
          ],
        ),
        actions: [
          if (_remote != null)
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(''),
              child: const Text('自動読み込みをやめる'),
            ),
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(),
            child: const Text('閉じる'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(dialogContext).pop(field.text.trim()),
            child: const Text('保存して読み込む'),
          ),
        ],
      ),
    );
    field.dispose();
    if (result == null || !mounted) return;
    final url = result.isEmpty ? null : result;
    saveRemoteUrl(url);
    setState(() => _remote = url);
    if (url != null) await _refreshFromDrive(manual: true);
  }

  /// [rainbowOnly]：🌈の印だけを変えた内容（[ViewerData.withRainbowMarks]）。線パーツと取得先は
  /// 同じなので、読んだ線と取得処理をそのまま使う（付け外しのたびに線を読み直していた、2026-10-29
  /// Codexのレビュー）。写した記録にも同じ取得処理を結び付ける。
  void _show(ViewerData data, {bool rainbowOnly = false}) {
    if (_deviceMarks.isNotEmpty && data.source != 'pscube') {
      final merged = mergeRainbowMarks(data.rainbowMarks, _deviceMarks.values);
      if (merged.changed > 0) data = data.withRainbowMarks(merged.marks);
    }
    _data = data;
    _installWindowHooks();
    _netData = null;
    _netLookup = null;
    _dayRecords = const {};
    _storedNets = null;
    if (rainbowOnly) {
      bindRemoteCurves(data.records, remoteCurveFetcher);
    } else {
      _attachRemoteCurves(data);
    }
    _dataVersion++;
    if (!rainbowOnly && data.source == 'pscube' && _remote != null) {
      _loadAbsentDays(_remote!);
    }
    viewerDataRevision.value++;
    _scoredFor = null;
    final first = data.records.firstOrNull;
    if (!data.records.any((r) => r.store == _store)) _store = first?.store;
  }

  void _attachRemoteCurves(ViewerData data) {
    // グラフの線は台の画面を開いたときにその日の分だけ読む（remote_curve.dart）。
    clearRemoteCurves();
    final curveUrl = _remote;
    final curveParts = data.curveParts;
    remoteCurveFetcher = data.curveParts.isEmpty
        ? null
        : (day) async {
            final url = curveUrl;
            if (url == null) throw StateError('Googleドライブの自動読み込みが設定されていません。');
            final refs = [
              for (final c in curveParts)
                if (c['day'] == day) c,
            ];
            if (refs.isEmpty) throw StateError('この日のグラフの線がありません。');
            final rows = jsonDecode(
              await fetchViewerCurves(url, jsonEncode(refs)),
            ) as List;
            return {
              for (final row in rows)
                (row as List)[0] as int: SavedCurve(row[1] as List),
            };
          };
    bindRemoteCurves(data.records, remoteCurveFetcher);
  }

  Future<void> _pick() async {
    if (_loading || _syncing) return;
    setState(() {
      _error = null;
      _loading = true;
    });
    try {
      final picked = await pickBackup();
      if (picked != null && mounted) {
        final saved = await _savePickedBackup(picked);
        final data = saved.data;
        _bodyId = saved.id;
        // 本体を書いたので、日別読み込みはやめた（橋渡しが外枠を消した）。全期間の本体で表示する。
        if (data.source != 'pscube') _leaveWindow();
        if (!mounted) return;
        _show(data);
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text('${data.records.length}台を読み込みました。')),
          );
        }
      }
    } catch (error) {
      if (mounted) _error = 'バックアップを読み込めませんでした。\n$error';
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<({String? id, ViewerData data})> _savePickedBackup(
    String picked,
  ) async {
    final doc = ViewerData.decodePicked(picked);
    if (doc['format'] == 'pscube-viewer') {
      final prepared = ViewerData.preparePicked(picked, null, decoded: doc);
      await saveViewerData(prepared.text);
      return (id: null, data: prepared.data);
    }
    const maxAttempts = 3;
    for (var attempt = 0; attempt < maxAttempts; attempt++) {
      // 古い台データは読み直さず、先に保存されたイベントと削除印だけを引き継ぐ。
      final snapshot = await loadViewerEventMetadata();
      // 段階B7：日別読み込みの間のイベントは外枠にある（本体のイベントは古い）。
      final windowMeta = _windowMeta;
      final prepared = ViewerData.preparePicked(
        picked,
        null,
        events: windowMeta ?? snapshot.events,
        decoded: doc,
      );
      final saved = await saveViewerDataIf(
        prepared.text,
        expectRev: snapshot.rev,
      );
      if (!saved.conflict) return (id: saved.id, data: prepared.data);
    }
    throw StateError('ほかの画面で同時に保存されたため、バックアップを保存できませんでした。もう一度読み込んでください。');
  }

  Future<void> _exportPscube() async {
    try {
      await exportPscubeBackup();
      if (!mounted) return;
      final supported = _data?.syncStatus?['supplement_supported'] == true;
      await showDialog<void>(
        context: context,
        builder: (context) => AlertDialog(
          title: const Text('スマホの補完を共有する'),
          content: Text(
            '書き出した pscube-backup-browser-…json をGoogleドライブの「database共有」に保存してください。'
            '${supported ? 'Google側の次の自動処理で、数値が一致する記録の空欄差枚だけを補完します。' : 'Google側がスマホ補完に対応しているか未確認です。既存のApps Scriptの更新が必要です。'}'
            '取得済みの差枚・回転数・BB/RB・機種設定・イベントは変更しません。'
            '保存しただけで反映済みとは限りません。「更新・差枚の取得状況」でGoogle側の補完結果を確認してください。',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(context).pop(),
              child: const Text('閉じる'),
            ),
          ],
        ),
      );
    } catch (error) {
      if (mounted) setState(() => _error = 'バックアップを書き出せませんでした。\n$error');
    }
  }

  Future<void> _editPscubeType() async {
    final records =
        _data?.records.where((r) => r.store == _store).toList() ?? [];
    final names = records.map((r) => r.machine).toSet().toList()
      ..sort(compareMachineNames);
    if (names.isEmpty) return;
    var machine = names.first;
    String typeOf(String name) =>
        records.firstWhere((r) => r.machine == name).extra['machine_type']
            as String? ??
        '';
    var type = typeOf(machine);
    final result = await showDialog<(String, String)>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, update) => AlertDialog(
          title: const Text('機種タイプ'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<String>(
                initialValue: machine,
                isExpanded: true,
                decoration: const InputDecoration(labelText: '機種'),
                items: [
                  for (final name in names)
                    DropdownMenuItem(
                      value: name,
                      child: Text(displayMachineName(name)),
                    ),
                ],
                onChanged: (value) {
                  if (value != null) {
                    update(() {
                      machine = value;
                      type = typeOf(machine);
                    });
                  }
                },
              ),
              const SizedBox(height: 16),
              DropdownButtonFormField<String>(
                key: ValueKey(machine),
                initialValue: type,
                decoration: const InputDecoration(labelText: 'タイプ'),
                items: const [
                  DropdownMenuItem(value: '', child: Text('機種名から自動判定')),
                  DropdownMenuItem(value: 'normal', child: Text('ノーマルタイプ')),
                  DropdownMenuItem(value: 'other', child: Text('その他')),
                ],
                onChanged: (value) => update(() => type = value ?? ''),
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('閉じる'),
            ),
            FilledButton(
              onPressed: () => Navigator.pop(context, (machine, type)),
              child: const Text('保存'),
            ),
          ],
        ),
      ),
    );
    if (result == null || !mounted || _store == null) return;
    try {
      final updateType = widget.savePscubeType ?? setPscubeMachineType;
      final text = await updateType(
        _store!,
        result.$1,
        result.$2.isEmpty ? null : result.$2,
      );
      // setPscubeMachineType は IndexedDB の単一取引で保存確定済みの最新本文を返すため、
      // ここで古い本文を再保存（saveViewerData）して別タブの追加分を潰さない（2026-12-13 点検②）。
      if (text != null && mounted) {
        setState(() => _show(ViewerData.parse(text)));
      }
    } catch (error) {
      if (mounted) setState(() => _error = '機種タイプを保存できませんでした。\n$error');
    }
  }

  void _recordEventCandidates(
    String raw,
    EventCandidatesDoc? parsed,
    EventCandidatesStatus status,
  ) {
    if (parsed != null && raw.isNotEmpty) {
      saveViewerSetting(eventCandidatesCacheKey, raw);
    }
    if (mounted) {
      setState(() {
        if (parsed != null) _eventCandidates = parsed;
        _eventCandidatesStatus = status;
      });
    }
  }

  /// 閲覧ページのイベントカレンダー直下に出す、今日・明日（日本時間 AM6:00 切替）のイベント別注目候補。
  List<Widget> _calendarEventCandidates(String calStore, DateTime today) {
    final data = _data;
    if (data == null) return const [];
    final now = widget.now?.call() ?? today;
    final todayDay = eventCandidatesTodayJst(now);
    final tomorrowDay = nextIsoDay(todayDay);
    final models = isPscubeStore(calStore)
        ? rackModelCodes(data.records, calStore)
        : const <int, String>{};
    final opener = widget.openSite ?? openExternalUrl;
    final widgets = <Widget>[];
    for (final (label, targetDay) in [
      ('今日', todayDay),
      if (tomorrowDay != null) ('明日', tomorrowDay),
    ]) {
      final hit = _eventCandidates?.entryFor(calStore, targetDay);
      if (hit != null) {
        String? urlFor(int rk) =>
            rackSiteUrl(calStore, rk, targetDay, now, models: models);
        widgets.add(
          EventCandidatesCard(
            hit: hit,
            headingPrefix: label,
            currentEventName: viewerHasEventsForStore(data, calStore)
                ? (data.dateEventFor(calStore, targetDay)?.name ?? '')
                : null,
            stale: _eventCandidatesStatus == EventCandidatesStatus.error,
            canTapRack: (rk) => urlFor(rk) != null,
            onTapRack: (rk) {
              final u = urlFor(rk);
              if (u != null && !opener(u)) {
                final site = isPscubeStore(calStore) ? '台データオンライン' : 'メルヘン';
                _say('$rk番の$siteのページを開けませんでした。');
              }
            },
          ),
        );
      } else if (eventCandidatesNoticeText(
            doc: _eventCandidates,
            status: _eventCandidatesStatus,
            store: calStore,
            targetDay: targetDay,
            eventName: viewerHasEventsForStore(data, calStore)
                ? data.dateEventFor(calStore, targetDay)?.name
                : null,
            eventUpdatedAt: viewerHasEventsForStore(data, calStore)
                ? data.dateEventFor(calStore, targetDay)?.updatedAt
                : null,
          )
          case final notice?) {
        widgets.add(
          EventCandidatesPendingNotice(
            text: notice,
            targetDay: targetDay,
            headingPrefix: label,
          ),
        );
      }
    }
    return widgets;
  }

  // 日別読み込みでは直近の範囲にない店も保存済み差枚表から補う。
  Map<String, String> _calendarLatestDays() {
    final data = _data;
    if (data == null) return const {};
    final latest = latestRecordDays(data.records);
    if (_windowFrom != null) {
      for (final store in storeNames.keys) {
        final day = _storedDaysFor(store)?.firstOrNull?.day;
        if (day != null && day.compareTo(latest[store] ?? '') > 0) {
          latest[store] = day;
        }
      }
    }
    return latest;
  }

  /// メルヘンのイベントカレンダー（先の日にも入れられる、EVENT_CALENDAR.md）。
  /// 入れたイベントは端末に保存し、書き出したファイルでPC・Androidへ渡す。
  void _openEventCalendar(String store) => Navigator.of(context).push(
    MaterialPageRoute<void>(
      builder: (_) => ListenableBuilder(
        listenable: viewerDataRevision,
        builder: (_, _) => EventCalendarPage(
          latestDays: _calendarLatestDays(),
          stores: storeNames,
          initialStore: store,
          today: widget.now?.call(),
          eventFor: (store, day) => _data?.dateEventFor(store, day),
          namesFor: (store) => dateEventNames(
            _data?.dateEvents.values ?? const [],
            store: store,
          ),
          onSave: _saveMeruhenEvents,
          netFor: _netFor,
          netNote: dailyNetNote(store),
          recordsFor: _recordsFor,
          prepareDay: (store, day) => _ensureFrom(windowFromFor(day)),
          onOpenRecord: (record) => _openRecord(record, null),
          afterCalendarBuilder: _calendarEventCandidates,
          actions: [
            IconButton(
              tooltip: 'イベントを書き出す',
              onPressed: _exportMeruhenEvents,
              icon: const Icon(Icons.file_download_outlined),
            ),
          ],
          note:
              'ここで入れたイベントは、この端末に保存し、Googleドライブの自動読み込みを設定していれば'
              '共有カレンダーにも送ります（PCは次に開いたときなどに取り込み、Androidへは'
              'PCのバックアップで届きます）。PCで入れたイベントは、Googleドライブの自動読み込みで届きます。'
              '同じ日は、あとから入れた方が残ります。送れないときは、右上の「イベントを書き出す」で'
              '作ったファイルをGoogleドライブの database共有 に保存しても渡せます。',
        ),
      ),
    ),
  );

  /// P’s CUBEのイベントカレンダー（2026-10-08、メルヘンと同じ画面）。店舗・貸玉ごと。
  void _openPscubeCalendar(String store) => Navigator.of(context).push(
    MaterialPageRoute<void>(
      builder: (_) => ListenableBuilder(
        listenable: viewerDataRevision,
        builder: (_, _) => EventCalendarPage(
          latestDays: _calendarLatestDays(),
          stores: {
            for (final e in viewerStoreNames(
              _data?.records ?? const [],
            ).entries)
              if (isPscubeStore(e.key)) e.key: e.value,
          },
          initialStore: store,
          today: widget.now?.call(),
          eventFor: (store, day) => _data?.dateEventFor(store, day),
          namesFor: (store) => _data?.eventNames[store] ?? const [],
          onSave: _savePscubeEvents,
          netFor: _netFor,
          netNote: dailyNetNote(store),
          recordsFor: _recordsFor,
          prepareDay: (store, day) => _ensureFrom(windowFromFor(day)),
          onOpenRecord: (record) => _openRecord(record, null),
          afterCalendarBuilder: _calendarEventCandidates,
          note:
              'ここで入れたイベントは、この端末に保存し、Googleドライブの自動読み込みを設定していれば'
              '共有カレンダーにも送ります（PCは「カレンダー」を開いたときなどに取り込みます）。'
              '同じ日は、あとから入れた方が残ります。',
        ),
      ),
    ),
  );

  Future<void> _savePscubeEvents(
    String store,
    List<String> days,
    String? name,
  ) async {
    final text = await setPscubeDateEventDays(store, days, name);
    if (text == null) return;
    await saveViewerData(text);
    if (mounted) setState(() => _show(ViewerData.parse(text)));
    await _pushShared(pscube: true);
  }

  /// カレンダーの差枚（その店・その日の総差枚）と、日付を押したときのその日の台。
  /// 読み込んだデータが変わったときだけ数え直す。
  ViewerData? _netData;
  DayNet? Function(String store, String day)? _netLookup;
  Map<String, List<SlotRecord>> _dayRecords = const {};

  /// 段階B1の切り替え（2026-11-25）：日別キャッシュから作り、今の計算と一致した差枚表（メルヘンだけ）。
  /// 本体の目印が違う・無いときは null で、今の計算（[dailyNetLookup]）を使う。
  StoredDayNets? _storedNets;
  void _indexCalendar(ViewerData data) {
    if (identical(data, _netData)) return;
    _netData = data;
    _storedNets = data.source == 'pscube'
        ? null
        : StoredDayNets.decode(
            loadViewerSetting(dayNetTableKey),
            _windowMeta != null
                ? _windowNetStamp(data)
                : dayNetStamp(data, _bodyId),
          );
    final stored = _storedNets;
    _netLookup = stored != null ? stored.lookup : dailyNetLookup(data.records);
    final byDay = <String, List<SlotRecord>>{};
    for (final r in data.records) {
      (byDay['${r.store}|${r.day}'] ??= []).add(r);
    }
    _dayRecords = byDay;
  }

  /// 日別差枚の月表に渡す、控えた差枚表の [store] の日々（控えが使えないときは null で、月表が今の計算をする）。
  List<DayNet>? _storedDaysFor(String store) {
    final data = _data;
    if (data == null) return null;
    _indexCalendar(data);
    return _storedNets?.days(store);
  }

  DayNet? _netFor(String store, String day) {
    final data = _data;
    if (data == null) return null;
    _indexCalendar(data);
    return _netLookup!(store, day);
  }

  List<SlotRecord> _recordsFor(String store, String day) {
    final data = _data;
    if (data == null) return const [];
    _indexCalendar(data);
    return _dayRecords['$store|$day'] ?? const [];
  }

  Future<void> _saveMeruhenEvents(
    String store,
    List<String> days,
    String? name,
  ) async {
    final at = DateTime.now();
    if (_windowMeta != null) {
      // 段階B7：日別読み込みの間は外枠のイベントに書く（本体は書かない）。
      final changed = await _saveWindowEvents((meta) {
        final text = ViewerData.setEvents(meta, store, days, name, at);
        return identical(text, meta) ? null : text;
      });
      if (changed) await _pushShared(pscube: false);
      return;
    }
    const maxAttempts = 3;
    for (var attempt = 0; attempt < maxAttempts; attempt++) {
      final stored = await loadViewerData();
      if (stored == null) throw StateError('先にバックアップを読み込んでください。');
      final keepId = loadedViewerDataId();
      final rev = loadedViewerDataRev();
      final text = ViewerData.setEvents(stored, store, days, name, at);
      if (identical(text, stored)) {
        if (attempt > 0) {
          _bodyId = keepId;
          if (mounted) setState(() => _show(ViewerData.parse(stored)));
        }
        return;
      }
      // イベントだけを変えた保存は記録を変えないので、最新の本文と同じ本体の目印（keepId）を保つ。
      final saved = await saveViewerDataIf(
        text,
        keepId: keepId,
        expectRev: rev,
      );
      if (!saved.conflict) {
        _bodyId = saved.id;
        if (mounted) setState(() => _show(ViewerData.parse(text)));
        await _pushShared(pscube: false);
        return;
      }
    }
    throw StateError('ほかの画面で同時に保存されたため、イベントを保存できませんでした。もう一度保存してください。');
  }

  void _exportMeruhenEvents() {
    final data = _data;
    if (data == null) return;
    final now = DateTime.now();
    downloadText(
      ViewerData.eventsBackupFileName(now),
      ViewerData.eventsOnlyBackup(data.dateEvents.values, now),
    );
  }

  /// P’s CUBEのその日のイベント名を付ける・変える・消す（自由記入、今までの名前はプルダウン）。
  Future<void> _editPscubeEvent(String store, String day) async {
    final data = _data;
    if (data == null) return;
    final name = await showEventNameDialog(
      context,
      title: '${dayWithWeekday(day)} のイベント',
      current: data.dateEventFor(store, day)?.name,
      names: data.eventNames[store] ?? const [],
    );
    if (name == null || !mounted) return;
    try {
      final text = await setPscubeDateEvent(
        store,
        day,
        name.isEmpty ? null : name,
      );
      if (text != null && mounted) {
        await saveViewerData(text);
        setState(() => _show(ViewerData.parse(text)));
      }
    } catch (error) {
      if (mounted) setState(() => _error = 'イベント名を保存できませんでした。\n$error');
      return;
    }
    await _pushShared(pscube: true);
  }

  void _openRecord(
    SlotRecord record,
    ScoreResult? score, {
    ValueChanged<String>? onDayChanged,
  }) => Navigator.of(context).push(
    MaterialPageRoute<void>(
      builder: (_) => ViewerRecordPage(
        data: _data!,
        record: record,
        onDayChanged: (day) {
          setState(() {
            _store = record.store;
            _day = day;
          });
          onDayChanged?.call(day);
        },
      ),
    ),
  );

  void _openEventHistory([String location = 'nagamachiminami']) => _openFull(
    (data) => EventHistoryPage(store: location, data: data, remoteUrl: _remote),
  );

  void _openMachine(String machine) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => ViewerMachinePage(
          data: _data!,
          store: _store!,
          machine: machine,
          day: _day!,
          // バラエティを機種名で絞り込んで開いたときは、その機種の台だけを出す。
          query: _query.text,
          onDayChanged: (day) => setState(() => _day = day),
        ),
      ),
    );
  }

  static String _two(int v) => v.toString().padLeft(2, '0');

  /// 「9/30 01:19」の形。
  static String _when(DateTime at) =>
      '${at.month}/${at.day} ${_two(at.hour)}:${_two(at.minute)}';

  String _sourceText(ViewerData data) {
    final at = data.exportedAt;
    final when = at == null ? '' : '${_when(at)}書き出し・';
    final from = switch (data.source) {
      'android' => 'Android版',
      'pc' || 'pc-deleted' => 'PC版',
      'pc-viewer' => 'PC版（閲覧用・直近60日）',
      'pscube' => 'P-STATION・',
      _ => '',
    };
    if (data.file == 'Googleドライブ（自動）') {
      final older = data.keptOlder > 0
          ? '（うち${data.keptOlder}台は前に読み込んだ古い日の記録）'
          : '';
      final checked = _checkedAt == null
          ? ''
          : '・${_two(_checkedAt!.hour)}:${_two(_checkedAt!.minute)}に最新か確認';
      if (_windowMeta != null) {
        // 段階B7：日別読み込みでは、読み込んだ日の範囲を出す（古い日は開くと読み足す）。
        final shown = _windowFrom == null
            ? '全${_windowAll.length}日分'
            : '直近${_windowAll.where((d) => d.compareTo(_windowFrom!) >= 0).length}日分'
                  '（全${_windowAll.length}日。古い日はカレンダーから開くと読み込みます）';
        return 'Googleドライブから自動で読み込み：$from$when$shown$checked'
            '（グラフは保存した線から描画。線の無い台は概略図）';
      }
      return 'Googleドライブから自動で読み込み：$from$when${data.records.length}台$older'
          '$checked（グラフは保存した線から描画。線の無い台は概略図）';
    }
    return '読み込んだバックアップ：$from$when${data.records.length}台'
        '（グラフは保存した線から描画。線の無い台は概略図）';
  }

  @override
  Widget build(BuildContext context) {
    final data = _data;
    final days = data == null
        ? <String>[]
        : viewerDays(data.records, _store ?? '');
    if (!days.contains(_day)) _day = days.firstOrNull;
    return Scaffold(
      appBar: AppBar(
        title: const Text('database 閲覧'),
        bottom: days.isEmpty
            ? null
            : ViewerDateBar(
                days: days,
                day: _day,
                event: data?.dateEventFor(_store!, _day!)?.name,
                eventFor: (day) => data?.dateEventFor(_store!, day)?.name,
                onChanged: (day) => setState(() => _day = day),
              ),
        actions: [
          if (data?.source == 'pscube') ...[
            IconButton(
              tooltip: '機種タイプ',
              onPressed: _editPscubeType,
              icon: const Icon(Icons.tune),
            ),
            IconButton(
              tooltip: 'バックアップを書き出す',
              onPressed: _exportPscube,
              icon: const Icon(Icons.file_download_outlined),
            ),
          ],
          if (_remote != null)
            IconButton(
              tooltip: _windowLoading ? '日別データを読み込み中' : 'Googleドライブの最新を読み込む',
              onPressed: _syncing || _loading || _windowLoading
                  ? null
                  : () => _refreshFromDrive(manual: true),
              icon: const Icon(Icons.refresh),
            ),
          IconButton(
            tooltip: 'Googleドライブの自動読み込み',
            onPressed: _loading || _syncing || _windowLoading
                ? null
                : _editRemote,
            icon: Icon(
              _remote == null ? Icons.link : Icons.cloud_done_outlined,
            ),
          ),
          IconButton(
            tooltip: 'バックアップを読み込む',
            onPressed: _loading || _syncing || _windowLoading ? null : _pick,
            icon: const Icon(Icons.file_open_outlined),
          ),
        ],
      ),
      // Android版の結果タブと同じく、下へスクロールしたら右下に出す。
      floatingActionButton: ScrollTopButton(controller: _scroll),
      body: SafeArea(
        child: _loading && data == null
            ? const Center(child: CircularProgressIndicator())
            : data == null || data.records.isEmpty
            ? _welcome()
            : _results(data),
      ),
    );
  }

  Widget _welcome() => ListView(
    padding: const EdgeInsets.all(16),
    children: [
      // 知らせは文ごとに別の部品にする（2026-11-28）。目印が無いと、一度消えて出し直した知らせ（開くときの知らせ →
      // 更新の始まりで消す → 更新の知らせ）が、Web の読み上げ用の木に入らなかった（画面には出る。試験で再現、
      // tool/test_viewer_history_guard_browser.mjs の②b）。結果の一覧の知らせも同じ。
      if (_error != null) Notice(key: ValueKey(_error), text: _error!),
      EmptyState(
        icon: Icons.cloud_download_outlined,
        title: 'バックアップを読み込んでください',
        body:
            '「バックアップを読み込む」を押し、「ファイル」からGoogleドライブの'
            '${Uri.base.path.contains('/pscube/') ? 'P-STATIONのバックアップJSONまたはWebArchive' : 'バックアップJSON'} を選びます。読み込んだ内容はこの端末の中だけで'
            '使い、どこにも送りません。次からは選び直さなくても開けます。',
      ),
      const SizedBox(height: 12),
      Center(
        child: TextButton.icon(
          onPressed: _loading || _syncing ? null : _editRemote,
          icon: const Icon(Icons.link),
          label: const Text('Googleドライブの自動読み込みを設定する'),
        ),
      ),
      const SizedBox(height: 12),
      const Notice(
        text:
            'Googleドライブが出ないとき：Googleドライブのアプリを入れてログインし、'
            '「ファイル」アプリの「ブラウズ」→右上の「…」→「編集」でGoogleドライブを'
            'オンにします。それでも開けないときは、Googleドライブのアプリでファイルの'
            '「…」→「アプリで開く」→「"ファイル"に保存」でiCloud Driveに保存し、'
            'そこから選んでください。',
      ),
      const SizedBox(height: 16),
      Center(
        child: FilledButton.icon(
          onPressed: _loading || _syncing ? null : _pick,
          icon: const Icon(Icons.file_open_outlined),
          label: Text(_loading ? '読み込み中…' : 'バックアップを読み込む'),
        ),
      ),
    ],
  );

  Widget _dailyNetButton(
    List<SlotRecord> all,
    String store,
    String day,
    String label, {
    String? Function(String day)? eventFor,
  }) => OutlinedButton.icon(
    onPressed: () => _openFull(
      (data) => DailyNetPage(
        records: data.records,
        days: _storedDaysFor(store),
        store: store,
        day: day,
        onDayChanged: (changed) => setState(() => _day = changed),
        eventFor: eventFor,
      ),
    ),
    icon: const Icon(Icons.calendar_month_outlined),
    label: Text(label),
  );

  Widget _results(ViewerData data) {
    final all = data.records;
    final store = _store ?? all.first.store;
    final storeRows = [
      for (final r in all)
        if (r.store == store) r,
    ];
    final days = storeRows.map((r) => r.day).toSet().toList()
      ..sort((a, b) => b.compareTo(a));
    if (!days.contains(_day)) _day = days.firstOrNull;
    final day = _day;
    final dayRows = [
      for (final r in storeRows)
        if (r.day == day) r,
    ];
    final key = (_dataVersion, store, day);
    if (_scoredFor != key) {
      _digest = [for (final r in dayRows) (r, data.displayScore(r))];
      _candidates = dayCandidates(dayRows, all, excludeNormal: true);
      _comment = day == null
          ? ''
          : storeDayComment(
              all,
              store,
              day,
              event: data.dateEventFor(store, day)?.name,
            );
      _scoredFor = key;
    }
    // 店や日付を変えたら、選んだ末尾は解除（描き終えてから。開いている機種の表も聞いている）。
    final pick = _suffixPick.value;
    if (pick != null && (pick.store != store || pick.day != day)) {
      WidgetsBinding.instance.addPostFrameCallback(
        (_) => clearSuffixPickUnless(_store, _day),
      );
    }
    // 1〜3台の機種は「バラエティ」1つにまとめる。
    final summaries = summarizeMachines(_digest);
    final grouped = groupForList(_digest);
    final machineCount = {for (final e in _digest) e.$1.machine}.length;
    final history = day == null ? 0 : historyDays(all, store, day);
    final shown = [
      for (final s in summaries)
        if (filterForList(s, grouped[s.machine]!, _query.text) != null) s,
    ];
    return ListView(
      controller: _scroll,
      // 下は、最後の行が「一番上へ」ボタンに隠れないだけ空ける。
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 88),
      children: [
        if (_error != null) Notice(key: ValueKey(_error), text: _error!),
        Notice(text: _sourceText(data)),
        Align(
          alignment: Alignment.centerLeft,
          child: TextButton.icon(
            onPressed: () async {
              // 保存の診断（2026-10-31、VIEWER_DAY_STORE.md の次の手順①）。件数・大きさだけを読む。
              final storage = await viewerStorageLines();
              if (!mounted) return;
              await showCaptureHealth(
                context,
                records: data.records.map(healthRecord).toList(),
                syncStatus: data.syncStatus,
                exportedAt: data.exportedAtText,
                loadedAt: data.loadedAt?.toIso8601String(),
                checkedAt: _checkedAt?.toIso8601String(),
                store: store,
                day: day,
                deviceLines: [
                  '表示中の記録：${data.records.length}件・'
                      '${{for (final r in data.records) r.day}.length}日分',
                  ?eventCandidatesStatusLine(
                    _eventCandidates,
                    _eventCandidatesStatus,
                  ),
                  if (data.source != 'pscube' &&
                      _sharedEventsSaveConflicts != null)
                    '共有イベント：別のタブと$_sharedEventsSaveConflicts回保存が競合し、反映できませんでした。',
                  ...storage,
                ],
              );
            },
            icon: const Icon(Icons.info_outline),
            label: const Text('更新・差枚の取得状況'),
          ),
        ),
        if (day != null && history < 3)
          Notice(
            text:
                'このバックアップには、この日より前の記録が$history日分しかありません。'
                '採点は前の30日分と比べるため、点数が中立（50〜60点前後）に寄っています。'
                '${data.source == 'pscube' ? '以前の日付も含むP-STATIONのバックアップを追加で読み込んでください。' : '全期間のバックアップ（PC版の「database共有」にある database-backup-auto.json か、Android版で「すべての日付」を選んで書き出したもの）を読み込んでください。'}',
          ),
        if (_loading) const LinearProgressIndicator(),
        // Driveの確認中は動く表示にしない（動いている間は画面を描き直し続け、
        // 電池を使うため）。90秒間なにも届かなければ打ち切る（web/index.html）。
        if (_syncing)
          const Padding(
            padding: EdgeInsets.only(bottom: 8),
            child: Text(
              'Googleドライブの最新を確認しています…',
              style: TextStyle(fontSize: 12, color: AppColors.ash),
            ),
          ),
        storeDropdown(
          store,
          (v) => setState(() {
            _store = v;
            _day = null;
          }),
          short: true,
          stores: viewerStoreNames(all),
        ),
        const SizedBox(height: 10),
        if (_comment.isNotEmpty) ...[
          Card(
            key: const ValueKey('day-comment'),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'ひとこと',
                    style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    _comment,
                    style: const TextStyle(fontSize: 14, height: 1.45),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 10),
        ],
        if (isPscubeStore(store)) ...[
          OutlinedButton.icon(
            onPressed: () => _openPscubeCalendar(store),
            icon: const Icon(Icons.calendar_month_outlined),
            label: const Text('イベントカレンダー'),
          ),
          const SizedBox(height: 8),
        ],
        OutlinedButton.icon(
          onPressed: () => Navigator.of(context).push(
            MaterialPageRoute<void>(
              builder: (_) => DailyLearningPage(
                store: store,
                records: all,
                load: () {
                  final url = _remote;
                  if (url == null) throw StateError('Driveの読み込み先を設定してください');
                  // load を渡したまま共通の v2→今までの順を通す（load を消すと Android 用の設定歯車が出る）。
                  return pickDailyDocument(
                    () => _fetchShared(url, 'daily-learning-v2'),
                    () => _fetchShared(url, 'daily-learning'),
                  );
                },
                now: widget.now,
                openSite: widget.openSite,
                eventCandidates: _eventCandidates,
                eventCandidatesStatus: _eventCandidatesStatus,
                loadEventCandidates: () {
                  final url = _remote;
                  if (url == null) return Future.value('');
                  return _fetchShared(url, 'event-candidates');
                },
                onEventCandidatesLoaded: _recordEventCandidates,
                // 自サイトの店舗だけ比較する（無いときは ''）。別サイトの店舗はデータを持たないため null（比べない。2026-12-05 レビュー⑩）。
                eventNameFor: (s, d) => viewerHasEventsForStore(data, s)
                    ? (data.dateEventFor(s, d)?.name ?? '')
                    : null,
                eventUpdatedAtFor: (s, d) => viewerHasEventsForStore(data, s)
                    ? data.dateEventFor(s, d)?.updatedAt
                    : null,
              ),
            ),
          ),
          icon: const Icon(Icons.model_training),
          label: const Text('日次学習・採用中の候補'),
        ),
        const SizedBox(height: 8),
        if (store == pscubeValidationStore) ...[
          OutlinedButton.icon(
            onPressed: () {
              final url = _remote;
              if (url == null) {
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(content: Text('先にDriveの自動読み込みを設定してください。')),
                );
                return;
              }
              Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => PscubeValidationPage(
                    load: () => fetchSharedEvents(url, 'pscube-validation'),
                  ),
                ),
              );
            },
            icon: const Icon(Icons.fact_check_outlined),
            label: const Text('検証候補'),
          ),
          const SizedBox(height: 8),
        ],
        if (isPscubeStore(store) && day != null) ...[
          if (_absentDays[day] case final absent?
              when store == pscubeAbsentStore) ...[
            Text(
              absent,
              key: const ValueKey('pscube-absent-racks'),
              style: const TextStyle(fontSize: 13),
            ),
            const SizedBox(height: 8),
          ],
          OutlinedButton.icon(
            onPressed: () => _editPscubeEvent(store, day),
            icon: const Icon(Icons.event_note_outlined),
            label: Text(
              'イベント：${data.dateEventFor(store, day)?.name ?? 'なし'}（編集）',
            ),
          ),
          const SizedBox(height: 8),
          OutlinedButton.icon(
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => PscubeSuffixPage(
                  data: data,
                  store: store,
                  day: day,
                  onDayChanged: (changed) => setState(() => _day = changed),
                  onDataChanged: (updated) {
                    if (mounted) setState(() => _show(updated));
                  },
                ),
              ),
            ),
            icon: const Icon(Icons.table_chart_outlined),
            label: const Text('末尾別データまとめ'),
          ),
          const SizedBox(height: 8),
          _dailyNetButton(
            all,
            store,
            day,
            '日別の差枚',
            eventFor: (changed) => data.dateEventFor(store, changed)?.name,
          ),
          const SizedBox(height: 8),
        ],
        if (!isPscubeStore(store)) ...[
          OutlinedButton.icon(
            onPressed: () => _openEventCalendar(store),
            icon: const Icon(Icons.calendar_month_outlined),
            label: const Text('イベントカレンダー'),
          ),
          const SizedBox(height: 8),
          if (store == 'nagamachiminami' || store == 'saiwaichou') ...[
            OutlinedButton.icon(
              onPressed: () => _openEventHistory(store),
              icon: const Icon(Icons.history),
              label: Text(store == 'saiwaichou' ? '幸町のバラエティ履歴' : '長町南のイベント履歴'),
            ),
            const SizedBox(height: 8),
          ],
        ],
        // メルヘンは保存したグラフと最大持玉からの推定差枚（P’s CUBEと同じ画面）。
        if (!isPscubeStore(store) && day != null) ...[
          _dailyNetButton(
            all,
            store,
            day,
            '日別の差枚（推定）',
            eventFor: (changed) => data.dateEventFor(store, changed)?.name,
          ),
          const SizedBox(height: 8),
          // 幸町の末尾別データまとめ（2026-10-12 利用者「幸町にもつくってもらうだけでいい」。P’s CUBEと同じ画面）。
          if (meruhenSuffixStores.contains(store)) ...[
            OutlinedButton.icon(
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => PscubeSuffixPage(
                    data: data,
                    store: store,
                    day: day,
                    onDayChanged: (changed) => setState(() => _day = changed),
                  ),
                ),
              ),
              icon: const Icon(Icons.table_chart_outlined),
              label: const Text('末尾別データまとめ'),
            ),
            const SizedBox(height: 8),
          ],
        ],
        if (store == 'saiwaichou' && day != null) ...[
          OutlinedButton.icon(
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => VarietyWeekPage(
                  data: data,
                  store: store,
                  day: day,
                  currentData: () => _data!,
                  onDayChanged: (changed) => setState(() => _day = changed),
                ),
              ),
            ),
            icon: const Icon(Icons.view_week_outlined),
            label: const Text('バラエティの候補（7日間🌈なし）'),
          ),
          const SizedBox(height: 8),
        ],
        OutlinedButton.icon(
          onPressed: () => _openFull(
            (data) => AnswerCheckPage(
              records: data.records,
              store: store,
              onOpen: _openRecord,
              eventFor: (store, day) => data.dateEventFor(store, day)?.name,
              saved: data.answerCandidates,
            ),
          ),
          icon: const Icon(Icons.fact_check_outlined),
          label: const Text('答え合わせ（前の日の候補の結果）'),
        ),
        if (day != null) ...[
          const SizedBox(height: 8),
          OutlinedButton.icon(
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => ExploratoryForecastPage(
                  data: data,
                  store: store,
                  day: day,
                  onOpen: (record) => _openRecord(record, null),
                  onOpenWithDayChange: (record, changed) =>
                      _openRecord(record, null, onDayChanged: changed),
                  onSelectionChanged: (store, day) => setState(() {
                    _store = store;
                    _day = day;
                  }),
                ),
              ),
            ),
            icon: const Icon(Icons.science_outlined),
            label: const Text('新規予測（試験中の別の選び方）'),
          ),
          const SizedBox(height: 8),
          OutlinedButton.icon(
            onPressed: () => _openFull(
              (data) => VarietyIdlePage(
                records: data.records,
                store: store,
                day: day,
                onOpen: (record) => _openRecord(record, null),
                onDayChanged: (changed) => setState(() => _day = changed),
                eventFor: (changed) => data.dateEventFor(store, changed)?.name,
              ),
            ),
            icon: const Icon(Icons.hourglass_empty),
            label: const Text('バラエティの回っていない台（期間・ゲーム数を選べる）'),
          ),
        ],
        // 店の入れ方のふり返り（全台系・末尾・並び。2026-11-17 利用者「２だけ作る。iPhoneブラウザ版の2種類のみで」。
        // 閲覧ページだけ、全店。計算は store_pattern.dart、探索の結果で候補・採点には使わない）。
        if (day != null) ...[
          const SizedBox(height: 8),
          OutlinedButton.icon(
            key: const ValueKey('open-store-pattern'),
            onPressed: () => _openFull(
              (data) => StorePatternPage(
                data: data,
                store: store,
                day: day,
                onDayChanged: (changed) => setState(() => _day = changed),
              ),
            ),
            icon: const Icon(Icons.insights_outlined),
            label: const Text('店の入れ方のふり返り（全台系・末尾・並び）'),
          ),
        ],
        const SizedBox(height: 14),
        if (dayRows.isEmpty || day == null)
          const EmptyState(
            icon: Icons.inbox_outlined,
            title: 'この店舗の記録はありません',
            body: '別の店舗を選ぶか、新しいバックアップを読み込んでください。',
          )
        else ...[
          // 狙い台一覧（台番号順。2026-11-17 利用者の希望、閲覧ページだけ。メルヘン系・P’s CUBEの全店）。
          FilledButton.icon(
            key: const ValueKey('open-candidate-list'),
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => CandidateListPage(
                  store: store,
                  day: day,
                  records: all,
                  onPick: (record) => _openRecord(record, null),
                ),
              ),
            ),
            icon: const Icon(Icons.format_list_numbered),
            label: const Text('狙い台一覧（台番号順）'),
          ),
          const SizedBox(height: 10),
          if (hasNormalRecommendations(store)) ...[
            FilledButton.tonalIcon(
              key: const ValueKey('open-normal-recommendations'),
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => NormalRecommendationsPage(
                    store: store,
                    day: day,
                    records: all,
                    onPick: (record) => _openRecord(record, null),
                  ),
                ),
              ),
              icon: const Icon(Icons.recommend_outlined),
              label: const Text('ジャグラー・ハナハナのおすすめ'),
            ),
            const SizedBox(height: 10),
          ],
          // P-STATION【20】スロだけ：翌日が5・15・25日・23日のときの暦の注記（2026-11-11、閲覧ページだけ）。
          // イベント別注目候補カードが出る日は内容が重複するため省く（2026-12-05 利用者決定）。
          if (nextIsoDay(day) == null ||
              _eventCandidates?.entryFor(store, nextIsoDay(day)!) == null)
            ...pscubeCalendarNoteWidgets(store, day, dayRows),
          if (nextIsoDay(day) case final targetDay?)
            if (_eventCandidates?.entryFor(store, targetDay) case final hit?)
              EventCandidatesCard(
                hit: hit,
                headingPrefix: '翌日',
                currentEventName:
                    data.dateEventFor(store, targetDay)?.name ?? '',
                viewDay: day,
                stale: _eventCandidatesStatus == EventCandidatesStatus.error,
                canTapRack: (rk) => dayRows.any((r) => r.rack == rk),
                onTapRack: (rk) {
                  final rec = dayRows.where((r) => r.rack == rk).firstOrNull;
                  if (rec == null) return;
                  _openRecord(
                    rec,
                    _digest.where((e) => e.$1.key == rec.key).firstOrNull?.$2,
                  );
                },
              )
            else if (eventCandidatesNoticeText(
                  doc: _eventCandidates,
                  status: _eventCandidatesStatus,
                  store: store,
                  targetDay: targetDay,
                  eventName: data.dateEventFor(store, targetDay)?.name,
                  eventUpdatedAt: data
                      .dateEventFor(store, targetDay)
                      ?.updatedAt,
                )
                case final notice?)
              EventCandidatesPendingNotice(
                text: notice,
                targetDay: targetDay,
                headingPrefix: '翌日',
              ),
          NextDayCandidatesCard(
            normalSeparated: true,
            store: store,
            allRecords: all,
            day: day,
            candidates: _candidates!.candidates,
            machines: _candidates!.machines,
            judged: _candidates!.judged,
            onPick: (record) => _openRecord(
              record,
              _digest.where((e) => e.$1.key == record.key).firstOrNull?.$2,
            ),
          ),
          const SizedBox(height: 14),
          DaySummaryCard(entries: _digest, onPick: _openRecord),
          const SizedBox(height: 18),
          Text(
            'この日の機種一覧　$machineCount機種'
            '・${_digest.length}台',
            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
          ),
          const SizedBox(height: 6),
          const Text(
            '選んだ日の取り込み済みデータです。入れ替え前の機種・台番号は、日付を戻して確認できます。',
            style: TextStyle(fontSize: 12, color: AppColors.ash),
          ),
          const SizedBox(height: 8),
          // バラエティ以外の全機種の台を1つの表で（2026-11-01、機種はプルダウンで絞る）。
          Align(
            alignment: Alignment.centerLeft,
            child: FilledButton.tonalIcon(
              key: const ValueKey('open-all-machines'),
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => ViewerMachinePage(
                    data: _data!,
                    store: _store!,
                    machine: allMachinesName,
                    day: _day!,
                    onDayChanged: (day) => setState(() => _day = day),
                  ),
                ),
              ),
              icon: const Icon(Icons.table_rows_outlined),
              label: const Text('全機種の台一覧'),
            ),
          ),
          const SizedBox(height: 8),
          // 1機種だけでも台番号から探せる。
          MachineSearchField(
            controller: _query,
            onChanged: () => setState(() {}),
          ),
          const SizedBox(height: 8),
          MachineSummaryList(summaries: shown, onPick: _openMachine),
        ],
      ],
    );
  }
}
