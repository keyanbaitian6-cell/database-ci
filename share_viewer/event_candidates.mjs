// 店舗別・イベント別の注目候補（参考・検証中）の共有カレンダー用表示部品。
// PCが独立生成した event-candidates.json をそのまま表示する。画面側で再学習・採点変更しない。
import {displayMachineName} from './data.mjs';
import {dailyDateLabel, dailyRackLinkDay, dailyRackUrl, dailyTime, rackModelCodes} from './daily_learning.mjs';

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;

function normEvent(name) {
  return String(name ?? '').replace(/^[＊*]+/, '').normalize('NFKC').replace(/[\s\u3000]+/g, '');
}

export function nextIsoDay(day) {
  if (typeof day !== 'string' || !ISO_DAY.test(day)) return null;
  const dt = new Date(day + 'T00:00:00Z');
  if (!Number.isFinite(+dt) || dt.toISOString().slice(0, 10) !== day) return null;
  return new Date(+dt + 86400000).toISOString().slice(0, 10);
}

/** 有効な event-candidates JSON なら正規化済みオブジェクト、未作成・旧GAS応答・不正形式は null を返す。 */
export function parseEventCandidates(raw) {
  if (!raw || typeof raw !== 'object' || raw.error) return null;
  if (raw.format !== 'event-candidates' || raw.version !== 1 || !Array.isArray(raw.days)) return null;
  return raw;
}

/** 指定店舗・対象日のエントリを返す。非該当日・未生成なら null。 */
export function eventCandidatesEntry(doc, store, targetDay) {
  const valid = parseEventCandidates(doc);
  if (!valid || !store || !ISO_DAY.test(String(targetDay ?? ''))) return null;
  const day = valid.days.find(d => d && d.target === targetDay && Array.isArray(d.stores));
  if (!day) return null;
  const entry = day.stores.find(s => s && s.store === store && Array.isArray(s.sections) && s.sections.length > 0);
  if (!entry) return null;
  return {target: day.target, inputDay: day.input_day ?? '', generatedAt: day.generated_at ?? valid.updated_at ?? '', entry};
}

/** カレンダー画面用：今日・明日のうち該当エントリがある日の配列を返す。 */
export function upcomingEventCandidates(doc, store, todayDay) {
  const tomorrow = nextIsoDay(todayDay);
  const out = [];
  for (const [when, day] of [['今日', todayDay], ['明日', tomorrow]]) {
    if (!day) continue;
    const hit = eventCandidatesEntry(doc, store, day);
    if (hit) out.push({when, ...hit});
  }
  return out;
}

const TONE = new Set(['strong', 'info', 'caution']);
const M_TONE = new Set(['plus', 'minus', 'neutral']);
const safeTone = t => (TONE.has(t) ? t : 'info');
const safeMetricTone = t => (M_TONE.has(t) ? t : 'neutral');

function renderRackChip(store, rack, targetDay, now, models, linkDay) {
  const url = dailyRackUrl(store, rack, targetDay, now, models);
  const text = `<span class="num">${esc(rack)}番</span>`;
  if (!url) return `<span class="event-cand-chip">${text}</span>`;
  return `<a class="event-cand-chip event-cand-chip-link" href="${esc(url)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(rack)}番の${esc(dailyDateLabel(linkDay))}のデータをサイトで開く">${text}</a>`;
}

function renderSectionBody(sec, store, targetDay, now, models, linkDay) {
  const note = sec.note ? `<p class="event-cand-note">${esc(displayMachineName(sec.note))}</p>` : '';
  const metrics = Array.isArray(sec.metrics) && sec.metrics.length
    ? `<div class="event-cand-metrics">${sec.metrics.map(m =>
      `<div class="event-cand-metric tone-${safeMetricTone(m.tone)}"><span class="event-cand-metric-label">${esc(m.label)}</span><strong class="event-cand-metric-val num">${esc(m.value)}</strong></div>`).join('')}</div>`
    : '';
  const groups = Array.isArray(sec.groups) && sec.groups.length
    ? `<div class="event-cand-groups">${sec.groups.map(g => {
      const chips = (g.racks ?? []).map(rk => renderRackChip(store, rk, targetDay, now, models, linkDay)).join('');
      const gTags = (g.tags ?? []).map(t => `<span class="event-cand-mini-tag">${esc(t)}</span>`).join('');
      return `<div class="event-cand-group">
        <div class="event-cand-group-head"><strong class="event-cand-group-title">${esc(displayMachineName(g.title))}</strong>${gTags ? `<span class="event-cand-mini-tags">${gTags}</span>` : ''}</div>
        ${g.detail ? `<p class="event-cand-detail">${esc(displayMachineName(g.detail))}</p>` : ''}
        ${chips ? `<div class="event-cand-chips" aria-label="対象台番号">${chips}</div>` : ''}
      </div>`;
    }).join('')}</div>`
    : '';
  const racks = Array.isArray(sec.racks) && sec.racks.length
    ? `<ul class="daily-racks event-cand-racks" aria-label="イベント別の参考候補台">${sec.racks.map(r => {
      const url = dailyRackUrl(store, r.rack, targetDay, now, models);
      const rTags = (r.tags ?? []).map(t => `<span class="event-cand-mini-tag">${esc(t)}</span>`).join('');
      const body = `<span class="daily-rack num">${esc(r.rack)}<span class="daily-unit">番</span></span>`
        + `<span class="daily-rack-machine">${esc(displayMachineName(r.machine))}</span>`
        + (r.detail ? `<span class="event-cand-rack-detail">${esc(displayMachineName(r.detail))}</span>` : '')
        + (rTags ? `<span class="event-cand-mini-tags">${rTags}</span>` : '');
      return `<li${url ? ' class="daily-rack-linked"' : ''}>${url
        ? `<a class="daily-rack-link" href="${esc(url)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(r.rack)}番の${esc(dailyDateLabel(linkDay))}のデータをサイトで開く">${body}</a>`
        : body}</li>`;
    }).join('')}</ul>`
    : '';
  return `${note}${metrics}${groups}${racks}`;
}

/**
 * 1日・1店舗のイベント別候補カード HTML を返す。非該当日は空文字 ''。
 */
export function eventCandidatesCardHtml(doc, store, targetDay, {
  now = Date.now(),
  records = [],
  currentEventName = null,
  headingPrefix = '',
  inSheet = false,
} = {}) {
  const hit = eventCandidatesEntry(doc, store, targetDay);
  if (!hit) return '';
  const {entry, generatedAt} = hit;
  const models = rackModelCodes(records, store);
  const linkDay = dailyRackLinkDay(store, targetDay, now);
  const evChanged = currentEventName != null && normEvent(currentEventName) !== normEvent(entry.event_name);
  const tagsHtml = (entry.tags ?? [])
    .map(t => `<span class="trend-tag tone-${safeTone(t.tone)}">${esc(t.label)}</span>`).join(' ');
  const sectionsHtml = entry.sections.map(sec => {
    const badge = sec.badge ? `<span class="trend-tag tone-${safeTone(sec.tone)}">${esc(sec.badge)}</span>` : '';
    const title = esc(displayMachineName(sec.title));
    const body = renderSectionBody(sec, store, targetDay, now, models, linkDay);
    if (sec.collapsed) {
      return `<details class="more event-cand-more"><summary>${badge} <span>${title}</span></summary><div class="event-cand-sec-body">${body}</div></details>`;
    }
    return `<div class="event-cand-sec"><h4 class="event-cand-sec-title">${badge} <span>${title}</span></h4>${body}</div>`;
  }).join('');
  const dayTitle = `${headingPrefix ? `${headingPrefix} ` : ''}${dailyDateLabel(targetDay)}`;
  const cls = inSheet ? 'event-cand event-cand-sheet' : 'card event-cand';
  return `<section class="${cls}" data-event-candidates data-event-target="${esc(targetDay)}" aria-label="イベント別の注目候補（参考）">
    <div class="event-cand-head">
      <p class="event-cand-kicker">イベント別の注目候補（参考）</p>
      <p class="event-cand-day">${esc(dayTitle)}${entry.event_name ? ` <span class="trend-event-name">${esc(displayMachineName(entry.event_name))}</span>` : ''}</p>
      ${tagsHtml ? `<div class="event-cand-tags">${tagsHtml}</div>` : ''}
      ${evChanged ? '<p class="event-cand-stale">※カレンダーのイベント名がPC計算時から変更されています（次回PC同期で更新）。</p>' : ''}
    </div>
    ${sectionsHtml}
    <p class="trend-caveat">${esc(entry.caveat || '過去の記録に基づく参考候補です。既存の採点・翌日候補・日次学習の判定には入っていません。')}${generatedAt ? `（PC計算 ${esc(dailyTime(generatedAt))}）` : ''}</p>
  </section>`;
}
