import 'dart:convert';

import 'package:flutter/material.dart';

import 'daily_learning_page.dart' show dailyDateLabel, dailyTime;
import 'list_views.dart' show displayMachineName;
import 'theme.dart';

/// 端末の localStorage に控えるキャッシュ鍵（小さい公開JSONのみ）。
const eventCandidatesCacheKey = 'database-viewer-event-candidates-v1';

final _isoDayRe = RegExp(r'^\d{4}-\d{2}-\d{2}$');

/// `YYYY-MM-DD` の翌日を返す。不正な文字列は null。
String? nextIsoDay(String day) {
  if (!_isoDayRe.hasMatch(day)) return null;
  final parts = day.split('-');
  final y = int.tryParse(parts[0]);
  final m = int.tryParse(parts[1]);
  final d = int.tryParse(parts[2]);
  if (y == null || m == null || d == null) return null;
  final next = DateTime.utc(y, m, d + 1);
  return '${next.year.toString().padLeft(4, '0')}-'
      '${next.month.toString().padLeft(2, '0')}-'
      '${next.day.toString().padLeft(2, '0')}';
}

/// カレンダー画面「今日・明日」の切替基準日（日本時間 AM6:00 切替。共有カレンダーと共通）。
String eventCandidatesTodayJst(DateTime now) => now
    .toUtc()
    .add(const Duration(hours: 9 - 6))
    .toIso8601String()
    .substring(0, 10);

/// PC・閲覧ページ・共有カレンダーで共通のイベント名正規化（2026-12-05 レビュー⑪）。
/// 先頭・末尾の空白と ＊/* を外し、半角カナ・ローマ数字・全角英数記号・ひらがな→カタカナ・
/// 英字小文字化・空白除去をそろえる（`+` は機種検索と異なり除去しない）。
String normEventName(String? name) {
  final stripped = (name ?? '').replaceAll(
    RegExp(r'^[\s\u3000＊*]+|[\s\u3000＊*]+$'),
    '',
  );
  var s = displayMachineName(stripped);
  const compat = <String, String>{
    'Ⅰ': 'I',
    'Ⅱ': 'II',
    'Ⅲ': 'III',
    'Ⅳ': 'IV',
    'Ⅴ': 'V',
    'Ⅵ': 'VI',
    'Ⅶ': 'VII',
    'Ⅷ': 'VIII',
    'Ⅸ': 'IX',
    'Ⅹ': 'X',
    'ⅰ': 'i',
    'ⅱ': 'ii',
    'ⅲ': 'iii',
    'ⅳ': 'iv',
    'ⅴ': 'v',
    'ⅵ': 'vi',
    'ⅶ': 'vii',
    'ⅷ': 'viii',
    'ⅸ': 'ix',
    'ⅹ': 'x',
  };
  compat.forEach((k, v) => s = s.replaceAll(k, v));
  final buffer = StringBuffer();
  for (final code in s.runes) {
    if (code >= 0x3041 && code <= 0x3096) {
      buffer.writeCharCode(code + 0x60);
    } else if (code >= 0xFF01 && code <= 0xFF5E) {
      buffer.writeCharCode(code - 0xFEE0);
    } else {
      buffer.writeCharCode(code);
    }
  }
  return buffer.toString().toLowerCase().replaceAll(RegExp(r'[\s\u3000]+'), '');
}

class EventCandidateTag {
  const EventCandidateTag({required this.label, required this.tone});
  final String label;
  final String tone;
}

class EventCandidateMetric {
  const EventCandidateMetric({
    required this.label,
    required this.value,
    required this.tone,
  });
  final String label;
  final String value;
  final String tone;
}

class EventCandidateRack {
  const EventCandidateRack({
    required this.rack,
    required this.machine,
    required this.detail,
    required this.tags,
  });
  final int rack;
  final String machine;
  final String detail;
  final List<String> tags;
}

class EventCandidateGroup {
  const EventCandidateGroup({
    required this.title,
    required this.racks,
    required this.machine,
    required this.detail,
    required this.tags,
  });
  final String title;
  final List<int> racks;
  final String machine;
  final String detail;
  final List<String> tags;
}

class EventCandidateSection {
  const EventCandidateSection({
    required this.title,
    required this.badge,
    required this.tone,
    required this.note,
    required this.collapsed,
    required this.metrics,
    required this.racks,
    required this.groups,
  });
  final String title;
  final String badge;
  final String tone;
  final String note;
  final bool collapsed;
  final List<EventCandidateMetric> metrics;
  final List<EventCandidateRack> racks;
  final List<EventCandidateGroup> groups;
}

class EventCandidateStoreEntry {
  const EventCandidateStoreEntry({
    required this.store,
    required this.eventName,
    required this.tags,
    required this.sections,
    required this.caveat,
  });
  final String store;
  final String eventName;
  final List<EventCandidateTag> tags;
  final List<EventCandidateSection> sections;
  final String caveat;
}

class EventCandidateDayHit {
  const EventCandidateDayHit({
    required this.target,
    required this.inputDay,
    required this.generatedAt,
    required this.entry,
  });
  final String target;
  final String inputDay;
  final String generatedAt;
  final EventCandidateStoreEntry entry;
}

class EventCandidatesDoc {
  const EventCandidatesDoc({
    required this.updatedAt,
    required this.entriesByKey,
  });
  final String updatedAt;
  final Map<String, EventCandidateDayHit> entriesByKey;

  /// 有効な event-candidates JSON なら復元する。古いGAS応答（error等）・空文字・破損JSONは静かに null を返す。
  static EventCandidatesDoc? tryParse(String? rawText) {
    if (rawText == null || rawText.trim().isEmpty) return null;
    try {
      final decoded = jsonDecode(rawText);
      if (decoded is! Map) return null;
      if (decoded['error'] != null) return null;
      if (decoded['format'] != 'event-candidates' || decoded['version'] != 1) {
        return null;
      }
      final days = decoded['days'];
      if (days is! List) return null;
      final updatedAt = decoded['updated_at'] is String
          ? decoded['updated_at'] as String
          : '';
      final map = <String, EventCandidateDayHit>{};
      for (final d in days) {
        if (d is! Map) continue;
        final target = d['target'];
        final stores = d['stores'];
        if (target is! String ||
            !_isoDayRe.hasMatch(target) ||
            stores is! List) {
          continue;
        }
        final inputDay = d['input_day'] is String
            ? d['input_day'] as String
            : '';
        final generatedAt = d['generated_at'] is String
            ? d['generated_at'] as String
            : updatedAt;
        for (final s in stores) {
          final entry = _parseStore(s);
          if (entry == null || entry.sections.isEmpty) continue;
          final storeMap = s as Map;
          final rawStoreInput = storeMap['input_day'];
          final storeInputDay =
              rawStoreInput is String && _isoDayRe.hasMatch(rawStoreInput)
              ? rawStoreInput
              : inputDay;
          final rawStoreGen = storeMap['generated_at'];
          final storeGeneratedAt =
              rawStoreGen is String && rawStoreGen.isNotEmpty
              ? rawStoreGen
              : generatedAt;
          map['${entry.store}|$target'] = EventCandidateDayHit(
            target: target,
            inputDay: storeInputDay,
            generatedAt: storeGeneratedAt,
            entry: entry,
          );
        }
      }
      return EventCandidatesDoc(updatedAt: updatedAt, entriesByKey: map);
    } on Object {
      return null;
    }
  }

  EventCandidateDayHit? entryFor(String store, String targetDay) =>
      entriesByKey['$store|$targetDay'];

  static EventCandidateStoreEntry? _parseStore(Object? raw) {
    if (raw is! Map) return null;
    final store = raw['store'];
    final sectionsRaw = raw['sections'];
    if (store is! String || store.isEmpty || sectionsRaw is! List) return null;
    final eventName = raw['event_name'] is String
        ? raw['event_name'] as String
        : '';
    final caveat = raw['caveat'] is String ? raw['caveat'] as String : '';
    final tags = <EventCandidateTag>[];
    if (raw['tags'] is List) {
      for (final t in raw['tags'] as List) {
        if (t is Map && t['label'] is String) {
          tags.add(
            EventCandidateTag(
              label: t['label'] as String,
              tone: t['tone'] is String ? t['tone'] as String : 'info',
            ),
          );
        }
      }
    }
    final sections = <EventCandidateSection>[];
    for (final sec in sectionsRaw) {
      if (sec is! Map || sec['title'] is! String) continue;
      final metrics = <EventCandidateMetric>[];
      if (sec['metrics'] is List) {
        for (final m in sec['metrics'] as List) {
          if (m is Map && m['label'] is String && m['value'] is String) {
            metrics.add(
              EventCandidateMetric(
                label: m['label'] as String,
                value: m['value'] as String,
                tone: m['tone'] is String ? m['tone'] as String : 'neutral',
              ),
            );
          }
        }
      }
      final racks = <EventCandidateRack>[];
      if (sec['racks'] is List) {
        for (final r in sec['racks'] as List) {
          if (r is Map && r['rack'] is int && r['machine'] is String) {
            racks.add(
              EventCandidateRack(
                rack: r['rack'] as int,
                machine: r['machine'] as String,
                detail: r['detail'] is String ? r['detail'] as String : '',
                tags: _stringList(r['tags']),
              ),
            );
          }
        }
      }
      final groups = <EventCandidateGroup>[];
      if (sec['groups'] is List) {
        for (final g in sec['groups'] as List) {
          if (g is Map && g['title'] is String && g['racks'] is List) {
            final rks = [
              for (final rk in g['racks'] as List)
                if (rk is int && rk > 0) rk,
            ];
            groups.add(
              EventCandidateGroup(
                title: g['title'] as String,
                racks: rks,
                machine: g['machine'] is String ? g['machine'] as String : '',
                detail: g['detail'] is String ? g['detail'] as String : '',
                tags: _stringList(g['tags']),
              ),
            );
          }
        }
      }
      sections.add(
        EventCandidateSection(
          title: sec['title'] as String,
          badge: sec['badge'] is String ? sec['badge'] as String : '',
          tone: sec['tone'] is String ? sec['tone'] as String : 'info',
          note: sec['note'] is String ? sec['note'] as String : '',
          collapsed: sec['collapsed'] == true,
          metrics: metrics,
          racks: racks,
          groups: groups,
        ),
      );
    }
    return EventCandidateStoreEntry(
      store: store,
      eventName: eventName,
      tags: tags,
      sections: sections,
      caveat: caveat,
    );
  }

  static List<String> _stringList(Object? raw) {
    if (raw is! List) return const [];
    return [
      for (final item in raw)
        if (item is String && item.isNotEmpty) item,
    ];
  }
}

/// 現行の閲覧ページ（Apple風白カード・1px罫線・ピルバッジ・台番タイル）を踏襲した
/// 店舗別・イベント別の注目候補カード。PC独立生成の結果をそのまま表示する。
class EventCandidatesCard extends StatelessWidget {
  const EventCandidatesCard({
    super.key,
    required this.hit,
    this.headingPrefix = '',
    this.currentEventName,
    this.canTapRack,
    this.onTapRack,
    this.viewDay,
    this.stale = false,
  });

  final EventCandidateDayHit hit;
  final String headingPrefix;

  /// 今のカレンダーのイベント名（無ければ ''）。null は「比べない」（2026-12-05 レビュー③）。
  final String? currentEventName;
  final bool Function(int rack)? canTapRack;
  final ValueChanged<int>? onTapRack;

  /// 日の画面に出すとき、その画面の営業日。候補の入力日と違えば注記する（レビュー④）。
  final String? viewDay;

  /// 最新の読み込みに失敗し、保存分を出しているとき（レビュー⑤'）。
  final bool stale;

  @override
  Widget build(BuildContext context) {
    final entry = hit.entry;
    final dayTitle =
        '${headingPrefix.isNotEmpty ? '$headingPrefix ' : ''}${dailyDateLabel(hit.target)}';
    final evChanged =
        currentEventName != null &&
        normEventName(currentEventName) != normEventName(entry.eventName);
    final evRemoved = evChanged && normEventName(currentEventName).isEmpty;
    final inputShort = _shortDay(hit.inputDay);
    final otherInput =
        viewDay != null && inputShort.isNotEmpty && hit.inputDay != viewDay;
    final caveatText = entry.caveat.isNotEmpty
        ? entry.caveat
        : '過去の記録に基づく参考候補です。既存の採点・翌日候補・日次学習の判定には入っていません。今後も続くとは限りません。';
    final calcParts = [
      if (hit.generatedAt.isNotEmpty) 'PC計算 ${dailyTime(hit.generatedAt)}',
      if (inputShort.isNotEmpty) '$inputShortまでのデータ',
      if (stale) '最新の読み込みに失敗・保存分',
    ];
    final calcLabel = calcParts.isEmpty ? '' : '（${calcParts.join('・')}）';
    final staleText = evRemoved
        ? '※カレンダーのイベントがPC計算のあとで消されています（次回のPC計算で更新）。'
        : evChanged
        ? '※カレンダーのイベント名がPC計算時から変更されています（次回のPC計算で更新）。'
        : null;

    return Card(
      key: ValueKey('event-candidates-card-${entry.store}-${hit.target}'),
      margin: const EdgeInsets.only(bottom: 10),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 14, 16, 14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'イベント別の注目候補（参考）',
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w700,
                color: AppColors.linkBlue,
              ),
            ),
            const SizedBox(height: 4),
            Wrap(
              spacing: 8,
              runSpacing: 4,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text(
                  dayTitle,
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                    color: AppColors.carbon,
                  ),
                ),
                if (entry.eventName.isNotEmpty)
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 8,
                      vertical: 2,
                    ),
                    decoration: BoxDecoration(
                      color: const Color(0xFFFEF3C7),
                      border: Border.all(color: const Color(0xFFEBD07C)),
                      borderRadius: BorderRadius.circular(6),
                    ),
                    child: Text(
                      displayMachineName(entry.eventName),
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: Color(0xFF5C3700),
                      ),
                    ),
                  ),
              ],
            ),
            if (entry.tags.isNotEmpty) ...[
              const SizedBox(height: 6),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: [
                  for (final tag in entry.tags)
                    _ToneBadge(label: tag.label, tone: tag.tone),
                ],
              ),
            ],
            for (final (key, text) in [
              if (staleText != null)
                ('event-candidates-stale-notice', staleText),
              if (otherInput)
                (
                  'event-candidates-input-notice',
                  '※この候補は$inputShortまでのデータで計算しています（この日のデータは使っていません）。',
                ),
            ]) ...[
              const SizedBox(height: 8),
              Container(
                key: ValueKey(key),
                width: double.infinity,
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 6,
                ),
                decoration: BoxDecoration(
                  color: const Color(0xFFFFF8E8),
                  border: Border.all(color: const Color(0xFFE8C97F)),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  text,
                  style: const TextStyle(
                    fontSize: 12,
                    color: Color(0xFF92400E),
                  ),
                ),
              ),
            ],
            for (final sec in entry.sections) ...[
              const Divider(height: 20, color: AppColors.hairline),
              _EventSectionView(
                section: sec,
                canTapRack: canTapRack,
                onTapRack: onTapRack,
              ),
            ],
            const SizedBox(height: 10),
            Text(
              displayMachineName('$caveatText$calcLabel'),
              style: const TextStyle(
                fontSize: 12,
                height: 1.45,
                color: AppColors.ash,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _EventSectionView extends StatelessWidget {
  const _EventSectionView({
    required this.section,
    required this.canTapRack,
    required this.onTapRack,
  });

  final EventCandidateSection section;
  final bool Function(int rack)? canTapRack;
  final ValueChanged<int>? onTapRack;

  @override
  Widget build(BuildContext context) {
    final header = Wrap(
      spacing: 6,
      runSpacing: 4,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        if (section.badge.isNotEmpty)
          _ToneBadge(label: section.badge, tone: section.tone),
        Text(
          displayMachineName(section.title),
          style: const TextStyle(
            fontSize: 14,
            fontWeight: FontWeight.w700,
            color: AppColors.carbon,
          ),
        ),
      ],
    );
    final body = _SectionBody(
      section: section,
      canTapRack: canTapRack,
      onTapRack: onTapRack,
    );
    if (!section.collapsed) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [header, const SizedBox(height: 6), body],
      );
    }
    return Theme(
      data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
      child: ExpansionTile(
        tilePadding: EdgeInsets.zero,
        childrenPadding: const EdgeInsets.only(top: 4, bottom: 4),
        expandedCrossAxisAlignment: CrossAxisAlignment.start,
        title: header,
        children: [body],
      ),
    );
  }
}

class _SectionBody extends StatelessWidget {
  const _SectionBody({
    required this.section,
    required this.canTapRack,
    required this.onTapRack,
  });

  final EventCandidateSection section;
  final bool Function(int rack)? canTapRack;
  final ValueChanged<int>? onTapRack;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (section.note.isNotEmpty)
          Text(
            displayMachineName(section.note),
            style: const TextStyle(
              fontSize: 12.5,
              height: 1.45,
              color: AppColors.ash,
            ),
          ),
        if (section.metrics.isNotEmpty) ...[
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [for (final m in section.metrics) _MetricBox(metric: m)],
          ),
        ],
        if (section.groups.isNotEmpty) ...[
          const SizedBox(height: 8),
          for (final g in section.groups)
            _GroupBox(group: g, canTapRack: canTapRack, onTapRack: onTapRack),
        ],
        if (section.racks.isNotEmpty) ...[
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final r in section.racks)
                _RackTile(
                  rack: r,
                  tappable:
                      onTapRack != null && (canTapRack?.call(r.rack) ?? true),
                  onTap: onTapRack == null ? null : () => onTapRack!(r.rack),
                ),
            ],
          ),
        ],
      ],
    );
  }
}

class _ToneBadge extends StatelessWidget {
  const _ToneBadge({required this.label, required this.tone});
  final String label;
  final String tone;

  @override
  Widget build(BuildContext context) {
    final (bg, fg, border) = switch (tone) {
      'strong' => (
        const Color(0xFFE8F1FD),
        const Color(0xFF0066CC),
        const Color(0xFFBCD6F9),
      ),
      'caution' => (
        const Color(0xFFFFF8E8),
        const Color(0xFF92400E),
        const Color(0xFFE8C97F),
      ),
      _ => (AppColors.ice, const Color(0xFF075985), const Color(0xFFCCE3EE)),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: bg,
        border: Border.all(color: border),
        borderRadius: BorderRadius.circular(999),
      ),
      child: Text(
        displayMachineName(label),
        style: TextStyle(
          fontSize: 11.5,
          fontWeight: FontWeight.w700,
          color: fg,
        ),
      ),
    );
  }
}

class _MetricBox extends StatelessWidget {
  const _MetricBox({required this.metric});
  final EventCandidateMetric metric;

  @override
  Widget build(BuildContext context) {
    final (bg, border) = switch (metric.tone) {
      'plus' => (const Color(0xFFF1F8F4), const Color(0xFFCBE7D6)),
      'minus' => (const Color(0xFFFDF4F4), const Color(0xFFF3D2D2)),
      _ => (AppColors.frost, AppColors.hairline),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
      decoration: BoxDecoration(
        color: bg,
        border: Border.all(color: border),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            displayMachineName(metric.label),
            style: const TextStyle(fontSize: 11.5, color: AppColors.ash),
          ),
          const SizedBox(height: 2),
          Text(
            displayMachineName(metric.value),
            style: const TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: AppColors.carbon,
              fontFeatures: [FontFeature.tabularFigures()],
            ),
          ),
        ],
      ),
    );
  }
}

class _GroupBox extends StatelessWidget {
  const _GroupBox({
    required this.group,
    required this.canTapRack,
    required this.onTapRack,
  });

  final EventCandidateGroup group;
  final bool Function(int rack)? canTapRack;
  final ValueChanged<int>? onTapRack;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: AppColors.frost,
        border: Border.all(color: AppColors.hairline),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: 6,
            runSpacing: 4,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Text(
                displayMachineName(group.title),
                style: const TextStyle(
                  fontSize: 13.5,
                  fontWeight: FontWeight.w700,
                  color: AppColors.carbon,
                ),
              ),
              for (final t in group.tags) _MiniTag(t),
            ],
          ),
          if (group.detail.isNotEmpty) ...[
            const SizedBox(height: 3),
            Text(
              displayMachineName(group.detail),
              style: const TextStyle(fontSize: 12, color: AppColors.ash),
            ),
          ],
          if (group.racks.isNotEmpty) ...[
            const SizedBox(height: 6),
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: [
                for (final rk in group.racks)
                  _RackChip(
                    rack: rk,
                    tappable:
                        onTapRack != null && (canTapRack?.call(rk) ?? true),
                    onTap: onTapRack == null ? null : () => onTapRack!(rk),
                  ),
              ],
            ),
          ],
        ],
      ),
    );
  }
}

class _RackChip extends StatelessWidget {
  const _RackChip({
    required this.rack,
    required this.tappable,
    required this.onTap,
  });

  final int rack;
  final bool tappable;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final child = Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: tappable ? const Color(0xFFEAF1FB) : const Color(0xFFE8E8ED),
        borderRadius: BorderRadius.circular(8),
      ),
      child: Text(
        '$rack番',
        style: TextStyle(
          fontSize: 13,
          fontWeight: FontWeight.w700,
          color: tappable ? AppColors.linkBlue : AppColors.carbon,
          fontFeatures: const [FontFeature.tabularFigures()],
        ),
      ),
    );
    if (!tappable || onTap == null) return child;
    return InkWell(
      borderRadius: BorderRadius.circular(8),
      onTap: onTap,
      child: child,
    );
  }
}

class _RackTile extends StatelessWidget {
  const _RackTile({
    required this.rack,
    required this.tappable,
    required this.onTap,
  });

  final EventCandidateRack rack;
  final bool tappable;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final inner = Container(
      constraints: const BoxConstraints(minWidth: 120, maxWidth: 260),
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
      decoration: BoxDecoration(
        color: tappable ? const Color(0xFFEAF1FB) : const Color(0xFFF2F2F4),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text.rich(
            TextSpan(
              children: [
                TextSpan(
                  text: '${rack.rack}',
                  style: TextStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.w600,
                    color: tappable ? AppColors.linkBlue : AppColors.carbon,
                    fontFeatures: const [FontFeature.tabularFigures()],
                  ),
                ),
                const TextSpan(
                  text: '番',
                  style: TextStyle(fontSize: 12, color: AppColors.ash),
                ),
              ],
            ),
          ),
          Text(
            displayMachineName(rack.machine),
            style: const TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: AppColors.carbon,
            ),
          ),
          if (rack.detail.isNotEmpty)
            Text(
              displayMachineName(rack.detail),
              style: const TextStyle(fontSize: 11.5, color: AppColors.ash),
            ),
          if (rack.tags.isNotEmpty) ...[
            const SizedBox(height: 3),
            Wrap(
              spacing: 4,
              runSpacing: 3,
              children: [for (final t in rack.tags) _MiniTag(t)],
            ),
          ],
        ],
      ),
    );
    if (!tappable || onTap == null) return inner;
    return InkWell(
      borderRadius: BorderRadius.circular(10),
      onTap: onTap,
      child: inner,
    );
  }
}

class _MiniTag extends StatelessWidget {
  const _MiniTag(this.label);
  final String label;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1),
    decoration: BoxDecoration(
      color: const Color(0xFFE8F1FD),
      borderRadius: BorderRadius.circular(999),
    ),
    child: Text(
      displayMachineName(label),
      style: const TextStyle(
        fontSize: 11,
        fontWeight: FontWeight.w600,
        color: Color(0xFF0066CC),
      ),
    ),
  );
}

/// Googleスクリプトからの読み込みの状態（2026-12-05 レビュー⑤'）。
enum EventCandidatesStatus {
  /// 読めた。
  ok,

  /// PCがまだ書き出していない。
  none,

  /// 読めない（通信・形式・古いスクリプト）。
  error,
}

/// Googleスクリプトの返事の文字から状態を決める。
EventCandidatesStatus eventCandidatesStatusOf(String? raw) {
  if (EventCandidatesDoc.tryParse(raw) != null) return EventCandidatesStatus.ok;
  try {
    final decoded = jsonDecode(raw ?? '');
    if (decoded is Map &&
        decoded['error'] is String &&
        (decoded['error'] as String).contains('まだありません')) {
      return EventCandidatesStatus.none;
    }
  } on Object {
    // 読めない返事は error。
  }
  return EventCandidatesStatus.error;
}

/// 「更新・差枚の取得状況」に出す1行（共有カレンダーの eventCandidatesStatusLine と同じ文言）。
String? eventCandidatesStatusLine(
  EventCandidatesDoc? doc,
  EventCandidatesStatus? status,
) {
  final at = (doc != null && doc.updatedAt.isNotEmpty)
      ? 'PC計算 ${dailyTime(doc.updatedAt)}'
      : '';
  if (status == EventCandidatesStatus.none) {
    return 'イベント別の注目候補：PCがまだ書き出していません。';
  }
  if (status == EventCandidatesStatus.error) {
    return at.isNotEmpty
        ? 'イベント別の注目候補：最新の読み込みに失敗（保存分・$atを表示）。'
        : 'イベント別の注目候補：読み込めませんでした（次に読み込むときにまた試します）。';
  }
  return at.isNotEmpty ? 'イベント別の注目候補：$at。' : null;
}

/// その日にイベントがあるのに注目候補のカードが無いときの理由（無ければ null）。
/// 「該当なし」（PCが計算したうえで候補が無い）は null（2026-12-05 レビュー⑤'）。
String? eventCandidatesNoticeText({
  required EventCandidatesDoc? doc,
  required EventCandidatesStatus? status,
  required String store,
  required String targetDay,
  required String? eventName,
  required String? eventUpdatedAt,
}) {
  if (eventName == null || eventName.trim().isEmpty) return null;
  if (doc?.entryFor(store, targetDay) != null) return null;
  if (status == EventCandidatesStatus.none) {
    return 'PCがまだ注目候補を書き出していません。';
  }
  if (status == EventCandidatesStatus.error && doc == null) {
    return '注目候補を読み込めませんでした（次に読み込むときにまた試します）。';
  }
  final eventAt = DateTime.tryParse(eventUpdatedAt ?? '');
  final pcAt = DateTime.tryParse(doc?.updatedAt ?? '');
  if (doc != null && eventAt != null && pcAt != null && eventAt.isAfter(pcAt)) {
    return 'このイベントはPCの計算（${dailyTime(doc.updatedAt)}）より後に入力されました。'
        'PCが次に計算すると、該当すれば注目候補が出ます。';
  }
  return null;
}

/// イベントがあるのに注目候補が無い理由の1行。
class EventCandidatesPendingNotice extends StatelessWidget {
  const EventCandidatesPendingNotice({
    super.key,
    required this.text,
    required this.targetDay,
    this.headingPrefix = '',
  });

  final String text;
  final String targetDay;
  final String headingPrefix;

  @override
  Widget build(BuildContext context) {
    final day =
        '${headingPrefix.isNotEmpty ? '$headingPrefix ' : ''}${dailyDateLabel(targetDay)}';
    return Container(
      key: const ValueKey('event-candidates-pending'),
      width: double.infinity,
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: const Color(0xFFF5F5F7),
        border: Border.all(color: AppColors.hairline),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Text(
        'イベント別の注目候補（$day）：$text',
        style: const TextStyle(
          fontSize: 12.5,
          height: 1.5,
          color: AppColors.ash,
        ),
      ),
    );
  }
}

String _shortDay(String day) => _isoDayRe.hasMatch(day)
    ? '${int.parse(day.substring(5, 7))}/${int.parse(day.substring(8, 10))}'
    : '';
