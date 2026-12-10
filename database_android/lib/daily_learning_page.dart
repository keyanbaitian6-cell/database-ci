import 'dart:convert';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';

import 'daily_learning_transport.dart';
import 'event_candidates_card.dart';
import 'list_views.dart' show displayMachineName;
import 'models.dart' show SlotRecord;
import 'rack_site_link.dart' show rackModelCodes, rackSiteUrl, site777Today;
import 'viewer_bridge.dart' show openExternalUrl;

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

/// 最初に開く対象日（日本時間）。23:30以降は、その夜に保存される翌日の分（2026-11-12）。
String dailyDefaultTarget(DateTime now) {
  final local = now.toUtc().add(const Duration(hours: 9));
  final day = local.hour * 60 + local.minute >= 1410
      ? local.add(const Duration(days: 1))
      : local;
  return day.toIso8601String().substring(0, 10);
}

/// 最初に開く対象日の保存時間帯（その前日の23:30から）に入ってから、PCの処理結果が1回も届いていないか。
///
/// 2026-11-12：以前は「最終処理の日付が今日でない」で見ていたので、前の晩の23:30台に保存した正しい候補にも、
/// 0時を過ぎると「本日の処理結果は届いていません」と出ていた。
bool dailyStale(String updated, DateTime now) {
  final start = DateTime.parse('${dailyDefaultTarget(now)}T23:30:00+09:00')
      .subtract(const Duration(days: 1));
  final at = DateTime.tryParse(updated);
  return at == null || at.isBefore(start);
}

const _dailyWeek = '日月火水木金土';

/// 「11月12日（木）」。
String dailyDateLabel(String day) {
  final d = DateTime.parse('${day}T00:00:00Z');
  return '${d.month}月${d.day}日（${_dailyWeek[d.weekday % 7]}）';
}

/// 保存時刻などを日本時間の「11月12日 0:30」で出す。読めない値はそのまま。
String dailyTime(String stamp) {
  final parsed = DateTime.tryParse(stamp);
  if (parsed == null) return stamp;
  final d = parsed.toUtc().add(const Duration(hours: 9));
  return '${d.month}月${d.day}日 ${d.hour}:${d.minute.toString().padLeft(2, '0')}';
}

/// 状態の文（「長町南：…／幸町：…／同期先…」）を、この店舗の分と全体の分に分ける。
({List<String> mine, List<String> general}) dailyStatusParts(
  String status,
  String store,
) {
  final prefixes = [
    for (final e in dailyStoreNames.entries) ...['${e.key}：', '${e.value}：'],
  ];
  final own = ['${dailyStoreNames[store]}：', '$store：'];
  final mine = <String>[], general = <String>[];
  for (final raw in status.split('／')) {
    final part = raw.trim();
    if (part.isEmpty) continue;
    final hit = own.where(part.startsWith).firstOrNull;
    if (hit != null) {
      mine.add(part.substring(hit.length));
    } else if (!prefixes.any(part.startsWith)) {
      general.add(part);
    }
  }
  return (mine: mine, general: general);
}

final _dailyImportant = RegExp(r'処理失敗|取り込み待ち|同期先|書けません|読めません');

class DailyRack {
  const DailyRack(this.rack, this.machine);
  final int rack;

  /// バラエティのように機種名が組の名前と違うときだけ。
  final String? machine;
}

class DailyGroupView {
  const DailyGroupView({
    required this.name,
    required this.learned,
    required this.status,
    required this.saved,
    required this.racks,
  });
  final String name;
  final bool learned;
  final String status;
  final String saved;
  final List<DailyRack> racks;
}

/// 表示する中身（4画面で同じ意味・順序。2026-11-12）。保存済みの selected の台と順番をそのまま使い、画面で計算し直さない。
class DailyView {
  DailyView(Map<String, dynamic> data, this.store, this.target, DateTime now) {
    final days = data['days'] as List;
    final day = days
        .cast<Map>()
        .where((d) => d['target'] == target)
        .firstOrNull;
    for (final g in (day?['groups'] as List? ?? const [])) {
      if (g['store'] != store) continue;
      final name = g['name'] as String;
      groups.add(
        DailyGroupView(
          name: name,
          learned: g['active'] == 'learned',
          status: g['status'] as String,
          saved: (g['saved_at'] ?? day!['saved_at']) as String,
          racks: [
            for (final id in g['selected'] as List)
              DailyRack(id[3] as int, id[2] == name ? null : id[2] as String),
          ],
        ),
      );
    }
    final parts = dailyStatusParts(data['status'] as String, store);
    mine = parts.mine;
    general = parts.general;
    updated = data['updated_at'] as String;
    final initial = dailyDefaultTarget(now);
    past = target.compareTo(initial) < 0;
    alerts.addAll([...mine, ...general].where(_dailyImportant.hasMatch));
    if (dailyStale(updated, now)) {
      alerts.add(
        '${dailyDateLabel(initial)}の分の処理結果は届いていません。古い候補をこの日の予測として使わないでください。',
      );
    }
    if (past) {
      alerts.add(
        '${dailyDateLabel(target)}は過去の対象日です。記録として表示しています。次の営業日の候補として使わないでください。',
      );
    }
    if (groups.isEmpty) {
      alerts.add('この日の保存済み候補はありません。データ不足・取り込み待ち・PC停止などを確認してください。');
    }
    dates = {
      initial,
      target,
      ...days.map((d) => d['target'] as String),
    }.toList()..sort((a, b) => b.compareTo(a));
  }
  final String store;
  final String target;
  final groups = <DailyGroupView>[];
  final alerts = <String>[];
  late final List<String> mine, general, dates;
  late final String updated;
  late final bool past;
  int get count => groups.fold(0, (n, g) => n + g.racks.length);
  String get scope {
    final machines = groups.where((g) => g.name != 'バラエティ').length;
    final variety = groups.any((g) => g.name == 'バラエティ');
    if (machines > 0 && variety) return '$machines機種とバラエティ';
    return variety ? 'バラエティ' : '$machines機種';
  }
}

const _dailyMethodText = {
  true: '日次学習版：毎晩データを学習して更新する方式です。完全盲検の過去検証または将来の成績判定で採用し、28日ごとに成績を監視して悪化時は自動で従来方式へ切り戻します。',
  false: '従来方式：これまでの翌日候補と同じ選び方です。この対象は、将来の成績で改善を確認するまで従来方式を維持します。',
};

/// 全端末でPCが固定した同じ候補を読む。画面側で再学習しない。
class DailyLearningPage extends StatefulWidget {
  const DailyLearningPage({
    super.key,
    this.load,
    this.store,
    this.records = const [],
    this.now,
    this.openSite,
    this.eventCandidates,
    this.eventCandidatesStatus,
    this.loadEventCandidates,
    this.onEventCandidatesLoaded,
    this.eventNameFor,
    this.eventUpdatedAtFor,
  });
  final Future<String> Function()? load;
  final String? store;
  // 閲覧ページが既に表示している台。リンクのために履歴を読み直さない。
  final List<SlotRecord> records;
  final DateTime Function()? now;
  final bool Function(String url)? openSite;
  // 閲覧ページから渡されるイベント別注目候補（PC独立生成・参考）。Androidアプリや既存利用では null のまま無影響。
  final EventCandidatesDoc? eventCandidates;
  final EventCandidatesStatus? eventCandidatesStatus;
  final Future<String> Function()? loadEventCandidates;
  final void Function(
    String raw,
    EventCandidatesDoc? doc,
    EventCandidatesStatus status,
  )?
  onEventCandidatesLoaded;
  final String? Function(String store, String day)? eventNameFor;
  // その日のイベントを入力した時刻（PCの計算より後かを見る。2026-12-05 レビュー⑤'）。
  final String? Function(String store, String day)? eventUpdatedAtFor;
  @override
  State<DailyLearningPage> createState() => _DailyLearningPageState();
}

class _DailyLearningPageState extends State<DailyLearningPage> {
  late String _store = dailyStoreNames.containsKey(widget.store)
      ? widget.store!
      : 'nagamachiminami';
  late final _models = rackModelCodes(widget.records, _pstationStore);
  String? _target;
  late Future<Map<String, dynamic>> _data = _read();
  EventCandidatesDoc? _eventDoc;
  EventCandidatesStatus? _eventStatus;

  @override
  void initState() {
    super.initState();
    _eventDoc = widget.eventCandidates;
    _eventStatus = widget.eventCandidatesStatus;
    _fetchEventCandidates();
  }

  Future<void> _fetchEventCandidates() async {
    final loader = widget.loadEventCandidates;
    if (loader == null) return;
    try {
      final raw = await loader();
      final parsed = EventCandidatesDoc.tryParse(raw);
      final status = eventCandidatesStatusOf(raw);
      widget.onEventCandidatesLoaded?.call(raw, parsed, status);
      if (mounted) {
        setState(() {
          if (parsed != null) _eventDoc = parsed;
          _eventStatus = status;
        });
      }
    } on Object {
      // 未更新GAS・未生成・通信エラー時も日次学習の表示は止めない。イベントのある日だけ理由を1行出す。
      widget.onEventCandidatesLoaded?.call('', null, EventCandidatesStatus.error);
      if (mounted) setState(() => _eventStatus = EventCandidatesStatus.error);
    }
  }

  Future<Map<String, dynamic>> _read() async =>
      parseDailyLearning(await (widget.load?.call() ?? loadDailyDocument()));
  void _refresh() {
    setState(() => _data = _read());
    _fetchEventCandidates();
  }

  Future<void> _configure() async {
    final controller = TextEditingController();
    final url = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('日次学習の読み込み先'),
        content: TextField(
          controller: controller,
          decoration: const InputDecoration(
            labelText: '既存の閲覧用GoogleスクリプトのURL',
            hintText: 'https://script.google.com/macros/s/…/exec',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('取消'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, controller.text.trim()),
            child: const Text('保存'),
          ),
        ],
      ),
    );
    controller.dispose();
    if (url == null || !mounted) return;
    try {
      await saveDailyUrl(url);
      _refresh();
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('URLを確認してください。設定は変更していません。')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: const Text('日次学習・採用中の候補'),
      actions: [
        if (widget.load == null)
          IconButton(
            onPressed: _configure,
            tooltip: '読み込み先の設定',
            icon: const Icon(Icons.settings),
          ),
        IconButton(
          onPressed: _refresh,
          tooltip: '日次学習を更新',
          icon: const Icon(Icons.refresh),
        ),
      ],
    ),
    body: FutureBuilder<Map<String, dynamic>>(
      future: _data,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const Center(child: CircularProgressIndicator());
        }
        if (snapshot.hasError) {
          return ListView(
            padding: const EdgeInsets.all(16),
            children: const [
              _DailyAlerts([
                '日次学習を読み込めません。PCの実行状況・同期先・閲覧用Googleスクリプトの更新を確認してください。従来候補は引き続き参考にできます。',
              ]),
            ],
          );
        }
        final data = snapshot.data!;
        final now = (widget.now ?? DateTime.now)();
        final initial = dailyDefaultTarget(now);
        final known = {
          initial,
          ...(data['days'] as List).map((d) => d['target'] as String),
        };
        final view = DailyView(
          data,
          _store,
          known.contains(_target) ? _target! : initial,
          now,
        );
        final linkRacks = kIsWeb && _store == _pstationStore;
        // イベント別注目候補の台番は閲覧ページ（Web）で全3店舗ともデータサイトへの外部リンクにする（2026-12-05）。
        final linkEventRacks = kIsWeb || widget.openSite != null;
        final today = site777Today(now);
        // 共有カレンダーの dailyRackLinkDay と同じく、未来日のリンクは当営業日を案内する。
        final linkDay = view.target.compareTo(today) > 0 ? today : view.target;
        final theme = Theme.of(context);
        final muted = theme.textTheme.bodySmall?.copyWith(
          color: theme.colorScheme.onSurfaceVariant,
        );
        final eventHit = _eventDoc?.entryFor(_store, view.target);
        final siteOpener = widget.openSite ?? openExternalUrl;
        String? siteUrlFor(int rack) => linkRacks
            ? rackSiteUrl(_store, rack, view.target, now, models: _models)
            : null;
        String? eventRackUrlFor(int rack) => linkEventRacks
            ? rackSiteUrl(_store, rack, view.target, now, models: _models)
            : null;
        // 4画面で同じ順：切り替え → 重要な注意 → 候補数 → （該当時のみイベント別参考候補）→ 機種ごとの候補 → 開閉式の説明（2026-11-12）。
        return ListView(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
          children: [
            _DailyFilters(
              store: _store,
              target: view.target,
              dates: view.dates,
              past: (d) => d.compareTo(initial) < 0,
              onStore: (v) => setState(() => _store = v),
              onTarget: (v) => setState(() => _target = v),
            ),
            const SizedBox(height: 12),
            if (view.alerts.isNotEmpty) ...[
              _DailyAlerts(view.alerts),
              const SizedBox(height: 12),
            ],
            Wrap(
              crossAxisAlignment: WrapCrossAlignment.end,
              spacing: 10,
              runSpacing: 2,
              children: [
                Text(
                  view.count > 0 ? '${view.count}台' : '候補なし',
                  style: theme.textTheme.headlineSmall?.copyWith(
                    fontWeight: FontWeight.w600,
                    fontFeatures: const [FontFeature.tabularFigures()],
                  ),
                ),
                Text(
                  '${dailyStoreNames[_store]}・${dailyDateLabel(view.target)}'
                  '${view.count > 0 ? '・${view.scope}の保存済み候補' : ''}',
                ),
              ],
            ),
            Text('最終処理 ${dailyTime(view.updated)}（日本時間）', style: muted),
            const SizedBox(height: 8),
            if (eventHit != null)
              EventCandidatesCard(
                hit: eventHit,
                currentEventName: widget.eventNameFor?.call(
                  _store,
                  view.target,
                ),
                stale: _eventStatus == EventCandidatesStatus.error,
                canTapRack: linkEventRacks
                    ? (rk) => eventRackUrlFor(rk) != null
                    : (_) => false,
                onTapRack: linkEventRacks
                    ? (rk) {
                        final u = eventRackUrlFor(rk);
                        if (u != null && !siteOpener(u)) {
                          final site = _store == _pstationStore
                              ? 'サイトセブン'
                              : 'メルヘン';
                          ScaffoldMessenger.of(context).showSnackBar(
                            SnackBar(
                              content: Text('$rk番の$siteのページを開けませんでした。'),
                            ),
                          );
                        }
                      }
                    : null,
              )
            else if (widget.loadEventCandidates != null ||
                _eventDoc != null ||
                _eventStatus != null)
              if (eventCandidatesNoticeText(
                    doc: _eventDoc,
                    status: _eventStatus,
                    store: _store,
                    targetDay: view.target,
                    eventName: widget.eventNameFor?.call(_store, view.target),
                    eventUpdatedAt: widget.eventUpdatedAtFor?.call(
                      _store,
                      view.target,
                    ),
                  )
                  case final notice?)
                EventCandidatesPendingNotice(
                  text: notice,
                  targetDay: view.target,
                ),
            for (final g in view.groups)
              _DailyGroupCard(
                g,
                rackUrl: linkRacks ? siteUrlFor : null,
                linkDay: linkDay,
                openSite: siteOpener,
              ),
            const SizedBox(height: 4),
            _DailyMore(
              title: '処理状況・日次学習について',
              lines: [
                for (final s in view.mine) '${dailyStoreNames[_store]}：$s',
                ...view.general,
                if (view.mine.isEmpty && view.general.isEmpty) '処理状況の記録はありません。',
                'PCで対象日の前日23:30〜当日23:30に保存した候補を表示します。画面を開いても予測を作り直しません。',
                '幸町（通常機種）・P-STATIONは完全盲検の過去検証に基づき日次学習版を採用し、28日ごとの自動切り戻しで監視しています。幸町バラエティと長町南は将来の成績で改善を確認するまで従来方式を維持します。ベガス名掛丁は2026-12-11から学習を始め、データがたまるまで従来方式です。',
              ],
            ),
            const SizedBox(height: 8),
            Text(
              '毎日学習しても、毎日の改善を保証しません。設定確率・勝率・期待収支を示すものではありません。',
              style: muted,
            ),
          ],
        );
      },
    ),
  );
}

class _DailyFilters extends StatelessWidget {
  const _DailyFilters({
    required this.store,
    required this.target,
    required this.dates,
    required this.past,
    required this.onStore,
    required this.onTarget,
  });
  final String store, target;
  final List<String> dates;
  final bool Function(String) past;
  final ValueChanged<String> onStore, onTarget;

  @override
  Widget build(BuildContext context) {
    final storeField = DropdownButtonFormField<String>(
      key: const ValueKey('daily-store'),
      initialValue: store,
      isExpanded: true,
      decoration: const InputDecoration(
        labelText: '店舗',
        border: OutlineInputBorder(),
      ),
      items: [
        for (final e in dailyStoreNames.entries)
          DropdownMenuItem(value: e.key, child: Text(e.value)),
      ],
      onChanged: (v) => onStore(v!),
    );
    final dayField = DropdownButtonFormField<String>(
      key: ValueKey('daily-day-$target'),
      initialValue: target,
      isExpanded: true,
      decoration: const InputDecoration(
        labelText: '対象日',
        border: OutlineInputBorder(),
      ),
      items: [
        for (final d in dates)
          DropdownMenuItem(
            value: d,
            child: Text(
              '${dailyDateLabel(d)}${past(d) ? '・過去日' : ''}',
              overflow: TextOverflow.ellipsis,
            ),
          ),
      ],
      onChanged: (v) => onTarget(v!),
    );
    return LayoutBuilder(
      builder: (context, box) => box.maxWidth < 420
          ? Column(children: [storeField, const SizedBox(height: 12), dayField])
          : Row(
              children: [
                Expanded(child: storeField),
                const SizedBox(width: 12),
                Expanded(child: dayField),
              ],
            ),
    );
  }
}

/// 折りたたまない重要な注意（処理失敗・取り込み待ち・過去日・未更新・候補なし・読み込み失敗）。
class _DailyAlerts extends StatelessWidget {
  const _DailyAlerts(this.alerts);
  final List<String> alerts;

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    child: Container(
      width: double.infinity,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: const Color(0xFFFFF8E8),
        border: Border.all(color: const Color(0xFFB37413)),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          for (final (i, a) in alerts.indexed)
            Padding(
              padding: EdgeInsets.only(top: i == 0 ? 0 : 6),
              child: Text(a, style: const TextStyle(color: Color(0xFF1D1D1F))),
            ),
        ],
      ),
    ),
  );
}

class _DailyGroupCard extends StatelessWidget {
  const _DailyGroupCard(
    this.group, {
    required this.rackUrl,
    required this.linkDay,
    required this.openSite,
  });
  final DailyGroupView group;
  final String? Function(int rack)? rackUrl;
  final String linkDay;
  final bool Function(String url) openSite;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final muted = theme.textTheme.bodySmall?.copyWith(
      color: theme.colorScheme.onSurfaceVariant,
    );
    final learned = group.learned;
    return Card(
      margin: const EdgeInsets.symmetric(vertical: 6),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(14, 12, 14, 4),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              // 2026-11-12 iPhoneで半角カナの機種名が□になった（閲覧ページの字体に無い）。ほかの画面と同じく全角にそろえる。
              displayMachineName(group.name),
              style: theme.textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 6),
            // ラベルは1行のまま左に置き、台数は右端（以前は Flexible と Spacer で幅を半分ずつ取り、320px幅でラベルが2行に折れた）。
            Row(
              children: [
                Expanded(
                  child: Align(
                    alignment: Alignment.centerLeft,
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 10,
                        vertical: 3,
                      ),
                      decoration: BoxDecoration(
                        color: learned
                            ? const Color(0xFFE8F1FD)
                            : const Color(0xFFE6E6E8),
                        borderRadius: BorderRadius.circular(999),
                      ),
                      child: Text(
                        '採用中 ${learned ? '日次学習版' : '従来方式'}',
                        style: TextStyle(
                          fontSize: 13,
                          color: learned
                              ? const Color(0xFF0066CC)
                              : const Color(0xFF1D1D1F),
                          fontWeight: learned ? FontWeight.w600 : null,
                        ),
                      ),
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                Text('${group.racks.length}台', style: muted),
              ],
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final r in group.racks)
                  Container(
                    constraints: const BoxConstraints(minWidth: 76),
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 6,
                    ),
                    decoration: BoxDecoration(
                      color: const Color(0xFFF2F2F4),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        _DailyRackNumber(
                          r.rack,
                          url: rackUrl?.call(r.rack),
                          linkDay: linkDay,
                          openSite: openSite,
                        ),
                        if (r.machine != null)
                          Text(
                            displayMachineName(r.machine!),
                            style: const TextStyle(
                              fontSize: 12,
                              color: Color(0xFF707070),
                            ),
                          ),
                      ],
                    ),
                  ),
              ],
            ),
            _DailyMore(
              title: '採用方式の説明・保存時刻',
              lines: [
                group.status,
                _dailyMethodText[learned]!,
                '保存 ${dailyTime(group.saved)}（日本時間）',
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _DailyRackNumber extends StatelessWidget {
  const _DailyRackNumber(
    this.rack, {
    required this.url,
    required this.linkDay,
    required this.openSite,
  });
  final int rack;
  final String? url;
  final String linkDay;
  final bool Function(String url) openSite;

  @override
  Widget build(BuildContext context) {
    final target = url;
    final linkColor = Theme.of(context).colorScheme.primary;
    final text = Text.rich(
      TextSpan(
        children: [
          TextSpan(
            text: '$rack',
            style: TextStyle(
              fontSize: 26,
              fontWeight: FontWeight.w600,
              color: target == null ? const Color(0xFF1D1D1F) : linkColor,
              decoration: target == null ? null : TextDecoration.underline,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
          const TextSpan(
            text: '番',
            style: TextStyle(fontSize: 13, color: Color(0xFF707070)),
          ),
        ],
      ),
    );
    if (target == null) return text;
    return Tooltip(
      message: '$rack番の${dailyDateLabel(linkDay)}のデータをサイトセブンで開く',
      child: Semantics(
        link: true,
        child: InkWell(
          onTap: () {
            if (openSite(target)) return;
            ScaffoldMessenger.of(context).showSnackBar(
              SnackBar(content: Text('$rack番のサイトセブンのページを開けませんでした。')),
            );
          },
          child: text,
        ),
      ),
    );
  }
}

/// 開閉式の説明。最初は閉じている。
class _DailyMore extends StatelessWidget {
  const _DailyMore({required this.title, required this.lines});
  final String title;
  final List<String> lines;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Theme(
      data: theme.copyWith(dividerColor: Colors.transparent),
      child: ExpansionTile(
        tilePadding: EdgeInsets.zero,
        childrenPadding: const EdgeInsets.only(bottom: 8),
        expandedCrossAxisAlignment: CrossAxisAlignment.start,
        title: Text(
          title,
          style: TextStyle(fontSize: 15, color: theme.colorScheme.primary),
        ),
        children: [
          for (final line in lines)
            Padding(
              padding: const EdgeInsets.only(bottom: 4),
              child: Text(
                line,
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ),
        ],
      ),
    );
  }
}
