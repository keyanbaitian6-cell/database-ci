// 設定付きパチンコ「SAO」（eソードアート・オンライン ファントム、4円）の記録（2026-12-23 利用者の依頼）。
// PC の database/sao.py が書く sao-records.json を、閲覧用スクリプトの ?file=sao で読む。スロットの集計・候補には混ぜない。
import {compactSigned, displayMachineName, signed, storeLabel} from './data.mjs';
import {COUNT_FROM, LINE, learnSaoPatterns, nextDay} from './sao_patterns.mjs';

const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
const count = (n) => n.toLocaleString('en-US');
const tone = (n) => (n > 0 ? 'plus' : n < 0 ? 'minus' : 'zero');
const whole = (n, max = 10_000_000) => (Number.isSafeInteger(n) && Math.abs(n) <= max ? n : null);
const natural = (n) => (whole(n) != null && n >= 0 ? n : null);

// 利用者から受け取った設定差の表（2026-12-23）：通常時実質大当り確率の分母・LT突入率（%）・出玉率（%）。設定3は無い。
export const SAO_SPECS = [
  {setting: '1', hit: 229, lt: 50.0, payout: 97.5},
  {setting: '2', hit: 225, lt: 50.8, payout: 100.1},
  {setting: '4', hit: 219, lt: 52.2, payout: 107.2},
  {setting: '5', hit: 208, lt: 54.4, payout: 114.9},
  {setting: '6', hit: 189, lt: 57.5, payout: 133.3},
];
export const SAO_FEW_STARTS = 500;

/**
 * 初当り確率だけから、合う順の設定（ノーマルタイプの推定設定と同じ計算・同じ注記。どの設定も同じだけありうるとして比べる）。
 * LT突入率は、突入した回数が記録に無いので使わない。計算できなければ null。
 */
export function saoSetting(starts, firstHits) {
  if (natural(starts) == null || natural(firstHits) == null || starts <= 0 || firstHits > starts || starts > 20000) return null;
  const logs = SAO_SPECS.map(({hit}) => firstHits * Math.log(1 / hit) + (starts - firstHits) * Math.log1p(-1 / hit));
  const peak = Math.max(...logs), raw = logs.map(v => Math.exp(v - peak)), total = raw.reduce((a, b) => a + b, 0);
  const fits = SAO_SPECS.map((s, i) => ({...s, weight: raw[i] / total}));
  const ranked = [...fits].sort((a, b) => b.weight - a.weight);
  const topTwo = ranked[0].weight + ranked[1].weight;
  return {fits, pair: `${ranked[0].setting}／${ranked[1].setting}`, topTwo,
    caution: starts <= SAO_FEW_STARTS ? '少数回転・参考' : topTwo <= .5 ? '候補外も大きい' : '参考'};
}

/**
 * 初当り確率の分母と回数。P-STATION は累計スタートと初当り（累計スタートは通常時の回転だけ。321番台の 12/21・12/22 の当り履歴で、
 * 初当りまでの回転の合計＋今のスタートが 1,835 対 1,804、3,433 対 3,436。連チャン中の回転は入っていない。2026-12-23）。幸町の総回転数は電サポ中の回転も含むので、
 * 当り履歴（新しい10回分まで）に全部の初当りがあれば、その回転数の合計＋今のスタート＝通常時の回転を使う。
 * 初当りが履歴より多い日は、総回転数から連チャン1回につき約1.2回転を引いた概算で、全部の初当りを使う（履歴が全部ある
 * 3台日で、差は連チャン81回に93回転。機種の作りも1回の当りまで最大3回転。2026-12-23 利用者了承）。分からなければ null。
 */
const CHAIN_SPINS = 1.2;
export function saoBasis(r) {
  if (r.first == null) return null;
  if (r.starts != null) return {starts: r.starts, hits: r.first};
  if (r.normalStarts != null && r.normalHits === r.first) return {starts: r.normalStarts, hits: r.first};
  if (r.total == null || r.chain == null) return null;
  return {starts: Math.max(0, r.total - Math.round(CHAIN_SPINS * r.chain)), hits: r.first, rough: true};
}

function basisSum(rows) {
  const all = rows.map(saoBasis);
  return all.length && all.every(Boolean) ? all.reduce((a, b) => ({starts: a.starts + b.starts, hits: a.hits + b.hits})) : null;
}

const fitOf = (r) => { const b = saoBasis(r); return b ? saoSetting(b.starts, b.hits) : null; };
const oddsOf = (b) => (b ? odds(b.starts, b.hits) : '—');
const spins = (r) => r.starts ?? r.total;

function graphOf(raw) {
  if (!raw || !Number.isFinite(raw.zero_y) || !Array.isArray(raw.points) || raw.points.length < 2 || raw.points.length > 5000) return null;
  const points = raw.points.filter(p => Array.isArray(p) && Number.isFinite(p[0]) && Number.isFinite(p[1]));
  return points.length === raw.points.length ? {zero: raw.zero_y, points} : null;
}

const netOf = (raw, guess) => (raw && whole(raw.value) != null
  ? {value: raw.value, low: whole(raw.low) ?? raw.value, high: whole(raw.high) ?? raw.value, ...(guess ? {guess: true} : {})} : null);

/** ?file=sao の応答を {店: {日: [台…]}} に。形が違えば null（まだ対応していない古いスクリプトの応答も null）。 */
export function parseSao(raw) {
  if (!raw || typeof raw !== 'object' || raw.error || raw.format !== 'database-sao' || raw.version !== 1 || !Array.isArray(raw.records)) return null;
  const stores = {};
  for (const r of raw.records) {
    if (!r || typeof r.store !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(r.day) || natural(r.rack) == null || typeof r.machine !== 'string') continue;
    // サイトがグラフを出さない日は、PCが当り履歴から作った推定（estimate）を使う。本物があれば本物（2026-12-26）。
    const real = graphOf(r.graph), guess = !real && !r.net && r.estimate ? r.estimate : null;
    const net = guess ? netOf(guess.net, true) : netOf(r.net);
    ((stores[r.store] ??= {})[r.day] ??= []).push({
      store: r.store, day: r.day, rack: r.rack, machine: r.machine, final: r.final === true, net, graph: real ?? graphOf(guess?.graph),
      starts: natural(r.starts), total: natural(r.total_starts), normalStarts: natural(r.normal_starts), normalHits: natural(r.normal_hits), hits: natural(r.hits), first: natural(r.first_hits), chain: natural(r.chain_hits),
      hold: natural(r.max_hold), last: natural(r.last_start),
    });
  }
  for (const days of Object.values(stores)) for (const rows of Object.values(days)) rows.sort((a, b) => a.rack - b.rack);
  return stores;
}

/** SAOの記録がある日（新しい順）。台番号を渡すと、その台の記録がある日だけ。 */
export function saoDays(sao, store, rack = null) {
  return Object.keys(sao?.[store] ?? {}).filter(day => rack == null || sao[store][day].some(r => r.rack === rack)).sort().reverse();
}

const odds = (starts, hits) => (starts > 0 && hits > 0 ? `1/${(starts / hits).toFixed(1)}` : '—');
const show = (n, unit = '') => (n == null ? '—' : `${count(n)}${unit}`);
const round100 = (n) => Math.round(n / 100) * 100;
const netText = (net) => (net ? `${net.guess ? '<span class="small">推定</span> ' : ''}約${signed(round100(net.value))}` : '—');
const hasGuess = (rows) => rows.some(r => r.net?.guess);
const rangeText = (net) => (net && net.low !== net.high ? `${signed(round100(net.low))}〜${signed(round100(net.high))}` : '');
const unfinished = (r) => (r.final ? '' : '<span class="small">営業中の記録</span>');

function graphSvg(r) {
  if (!r.graph) return '<p class="caption">グラフなし</p>';
  const {zero, points} = r.graph;
  const line = points.map(([x, y]) => `${x},${y}`).join(' ');
  return `<svg class="sao-graph" viewBox="0 0 370 ${zero * 2}" role="img" aria-label="${r.rack}番台の${r.net?.guess ? '推定' : '差玉'}グラフ">
    <line x1="0" y1="${zero}" x2="370" y2="${zero}" class="sao-zero"/><polyline points="${line}" class="sao-line"/>${r.net?.guess ? '<text x="8" y="30" class="sao-guess">推定</text>' : ''}</svg>`;
}

// 店名だけ（スロットの貸玉「20スロ」は付けない）。
const shop = (store, short = false) => esc(storeLabel(store, short).replace(/（[^）]*）$/, ''));
/** SAOを記録する店（2026-12-23 利用者「名掛丁もデータ追加候補にいれて、3店舗別にまとめる」）。記録の無い店も、無いと分かるように並べる。 */
export const SAO_STORES = ['pscube:c740601:20', 'saiwaichou', 'vegasnakakecho'];

const NET_NOTE = '差玉はサイトに数字が無いため、グラフの高さと最大持ち玉から計算した「約」の値です。P-STATIONは入った直後は幅が広く、日がたまるほど狭くなります。本当の差玉との照合はまだできていません。';
const GUESS_NOTE = '「推定」は、サイトがグラフを出していない日に、当り履歴（時刻・回転数・出玉）から計算した線と差玉です。通常時は250玉で18.7回転を目安に減らし、確変中の回転では減らさず、最大持ち玉と合うように直しています。グラフがあった名掛丁の12台分と比べると、差玉のずれはおよそ400玉（最大で約800玉）でした。サイトに最大持ち玉が無い日は合わせられないため、幅を広くしています。傾向の学習の差玉には使っていません。';
const SETTING_NOTE = '推定設定は、初当り確率（通常時の回転数÷初当り）だけを設定差の表と比べ、合う順に2つ並べたものです（左が1位）。1日の初当りは10〜20回ほどで設定ごとの差が小さいため、1日分ではほとんど絞り込めません。確定ではありません。';

function sum(rows, key) {
  const values = rows.map(r => r[key]).filter(v => v != null);
  return values.length === rows.length && rows.length ? values.reduce((a, b) => a + b, 0) : null;
}

// 1店分の数字：台数・差玉の合計（分かる台だけ。足りなければ台数を添える）・初当り確率。
function storeLine(label, rows) {
  const nets = rows.filter(r => r.net);
  const total = nets.length ? nets.reduce((a, r) => a + r.net.value, 0) : null;
  return `<span class="sao-store-line"><span class="small num">${label}・初当り ${oddsOf(basisSum(rows))}</span>
    <span class="value num ${total == null ? 'zero' : tone(total)}">${netText(total == null ? null : {value: total, guess: hasGuess(nets)})}${nets.length && nets.length < rows.length ? `<span class="small">（${nets.length}/${rows.length}台）</span>` : ''}</span></span>`;
}

/** 3店舗別のまとめ：店ごとに「この日」と「これまで」。店を押すと、下の台がその店に替わる。店どうしは足し合わせない。 */
export function saoStoresHtml(sao, store, day, dayText) {
  return `<div class="sao-stores" role="group" aria-label="3店舗別のまとめ">${SAO_STORES.map(s => {
    const days = saoDays(sao, s);
    if (!days.length) return `<div class="sao-store empty"><strong>${shop(s, true)}</strong><span class="small">まだ記録がありません</span></div>`;
    const today = sao[s][day] ?? [], all = days.flatMap(d => sao[s][d]);
    return `<button type="button" class="sao-store" data-sao-store="${esc(s)}" aria-pressed="${s === store}"><strong>${shop(s, true)}</strong>
      ${today.length ? storeLine(`${esc(dayText)} ${today.length}台`, today) : `<span class="small">${esc(dayText)}の記録なし</span>`}
      ${storeLine(`これまで${days.length}日`, all)}</button>`;
  }).join('')}</div>`;
}

/**
 * トップの表示項目（2026-12-23 利用者「共有カレンダーに表示項目をつくってそこで表示させる」）：どの店を選んでいても出し、店ごとの
 * いちばん新しい日と、これまでを並べる。見た目は「最新営業日の店舗比較」と同じ部品。押すと、その店の台の一覧を開く。
 */
export function saoSection(sao, shortDate) {
  if (!SAO_STORES.some(s => saoDays(sao, s).length)) return '';
  return `
    <section class="store-compare sao-section" aria-label="SAO 3店舗">
      <div class="store-compare-head">
        <span class="store-compare-title">SAO（設定付きパチンコ）3店舗</span>
        <span class="store-compare-hint">差玉・押すと台ごとの詳細</span>
      </div>
      <div class="store-compare-grid">${SAO_STORES.map((s, i) => {
    const days = saoDays(sao, s), id = `sao-store-${i}`;
    const rows = days.length ? sao[s][days[0]] : [], all = days.flatMap(d => sao[s][d]);
    const sumOf = (list) => { const nets = list.filter(r => r.net); return nets.length ? nets.reduce((a, r) => a + r.net.value, 0) : null; };
    const total = sumOf(rows), ever = sumOf(all);
    const meta = days.length ? [`${rows.length}台`, `初当り${oddsOf(basisSum(rows))}`, `これまで${days.length}日`, ever == null ? '' : `約${compactSigned(round100(ever))}`].filter(Boolean) : ['まだ記録がありません'];
    return `
        <article class="store-compare-card heat-${total == null ? 'empty' : total > 0 ? 'plus-1' : total < 0 ? 'minus-1' : 'empty'}" data-sao-card="${esc(s)}">
          <div class="store-compare-top" id="${id}"><span class="store-compare-name">${shop(s, true)}</span><span class="store-compare-day num">${days.length ? esc(shortDate(days[0])) : '—'}</span></div>
          <div class="store-compare-main num ${total == null ? 'zero' : tone(total)}">${total == null ? '—' : `${hasGuess(rows) ? '<span class="small">推定</span> ' : ''}約${compactSigned(round100(total))}`}</div>
          <div class="store-compare-meta num">${meta.map(p => `<span>${esc(p)}</span>`).join('')}</div>
          <button type="button" class="store-compare-cta" data-sao-open="${esc(s)}" aria-describedby="${id}"${days.length ? '' : ' disabled'}>${days.length ? '詳細を見る ›' : '取り込み待ち'}</button>
        </article>`; }).join('')}
      </div>
    </section>`;
}

// ---- 傾向の学習（sao_patterns.mjs）：店ごと。確定した記録だけを渡す ----
const learned = new WeakMap();
/** その店の学習の結果（同じ記録なら計算し直さない）。計算できなければ null。 */
export function saoLearning(sao, store) {
  if (!sao?.[store]) return null;
  if (!learned.has(sao)) learned.set(sao, {});
  return learned.get(sao)[store] ??= learnSaoPatterns(Object.entries(sao[store]).map(([day, rows]) => ({day, racks: rows.filter(r => r.final).flatMap(r => {
    const basis = saoBasis(r);
    return basis ? [{rack: r.rack, starts: basis.starts, hits: basis.hits, lost: !r.net || r.net.guess ? null : r.net.high < 0 ? true : r.net.low > 0 ? false : null}] : [];
  })})));
}

const LEARN_ROWS = 14;
const WEEKDAYS = ['日', '月', '火', '水', '木', '金', '土'];
const tenThousand = (n) => `${n > 0 ? '+' : n < 0 ? '-' : ''}${(Math.abs(n) / 10000).toFixed(1)}万`;
const times = (n) => (n < .1 ? '0.1倍未満' : n < 10 ? `${n.toFixed(1)}倍` : n < 10000 ? `${count(Math.round(n))}倍` : '1万倍以上');

// 確認できた傾向だけに添える、次の日の見込み。
function patternAhead(p, last, shortDate) {
  if (p.next) {
    const top = [...p.next].sort((a, b) => b.high - a.high).slice(0, 2);
    return `${shortDate(nextDay(last))}に高そうな台：${top.map(r => `${r.rack}番（${Math.round(r.high * 100)}%）`).join('・')}`;
  }
  const high = p.classes.filter(c => c.high >= .5).map(c => (p.key === 'weekday' ? `${WEEKDAYS[c.value]}曜` : `末尾${c.value}`));
  return high.length ? `高い日：${high.join('・')}` : '';
}

// 新しい日から、台ごとの初当り確率と差玉。順番に回っていないかを目でも追えるように、台番号の順に並べる。
function rackCalendar(sao, store, shortDate) {
  const days = saoDays(sao, store).slice(0, LEARN_ROWS), racks = [...new Set(days.flatMap(d => sao[store][d].map(r => r.rack)))].sort((a, b) => a - b);
  return `<div class="sao-table sao-calendar"><table><thead><tr><th scope="col">日</th>${racks.map(n => `<th scope="col" class="num">${n}</th>`).join('')}</tr></thead>
      <tbody>${days.map(d => `<tr><th scope="row" class="num">${esc(shortDate(d))}</th>${racks.map(n => {
    const r = sao[store][d].find(x => x.rack === n);
    return r ? `<td class="num">${oddsOf(saoBasis(r))}<span class="${r.net ? tone(r.net.value) : 'zero'}">${r.net ? tenThousand(r.net.value) : '—'}</span></td>` : '<td>—</td>';
  }).join('')}</tr>`).join('')}</tbody></table></div>`;
}

/** 傾向の学習の欄：いまの結論・8つの傾向の証拠の強さ・日×台の表。スロットの日次学習とは別。 */
export function saoLearningHtml(sao, store, shortDate = d => d) {
  const found = saoLearning(sao, store);
  if (!found) return '';
  const sure = found.patterns.filter(p => p.strength >= LINE);
  const state = sure.length ? `確認できた傾向：${sure.map(p => p.name).join('・')}` : found.days ? 'まだ、確認できた傾向はありません' : 'これから数え始めます';
  return `<section class="sao-learn" aria-labelledby="sao-learn-title"><h3 id="sao-learn-title">傾向の学習</h3>
      <p class="sao-learn-state"><strong>${state}</strong><span class="small num">${found.days ? `${esc(shortDate(found.from))}〜${esc(shortDate(found.last))}の${found.days}日分` : `${esc(shortDate(COUNT_FROM))}の記録から`}</span></p>
      <ul class="sao-patterns">${found.patterns.map(p => {
    const share = p.strength == null ? 0 : Math.max(0, Math.min(1, Math.log(p.strength) / Math.log(LINE)));
    const on = p.strength >= LINE, ahead = on ? patternAhead(p, found.last, shortDate) : '';
    return `<li class="${on ? 'on' : ''}"><span class="sao-pattern-head"><strong>${p.name}</strong><span class="num">${on ? '確認・' : ''}${p.strength == null ? '計算できません' : found.days ? times(p.strength) : '—'}</span></span>
          <span class="small">${p.detail}</span><span class="sao-gauge" aria-hidden="true"><i style="width:${(share * 100).toFixed(1)}%"></i></span>${ahead ? `<span class="small num">${esc(ahead)}</span>` : ''}</li>`;
  }).join('')}</ul>
      <p class="note">数字は「傾向が無い場合に比べて、記録が何倍起こりやすいか」です。${LINE}倍を超えたら「確認」とします。傾向が無ければ、3店舗の8つを毎日見続けても、どれかが超えるのは5%以下です。</p>
      <p class="note">比べているのは設定で変わる初当り確率だけです。はっきりした傾向でも確認まで2〜3か月かかり、回転数が少ないともっとかかります。数日ごとや毎日、くじ引きのように台を替える店は、ほとんど見分けられません。</p>
      <h3>日ごと・台ごと</h3><p class="caption">上が初当り確率、下が差玉（新しい${LEARN_ROWS}日まで）</p>
      ${rackCalendar(sao, store, shortDate)}</section>`;
}

/** 日ごとの画面：3店舗別のまとめ・選んだ店のその日の全台・その店の傾向の学習。 */
export function saoDayHtml(sao, store, day, dateText, dayText = day, shortDate = d => d) {
  const rows = sao?.[store]?.[day] ?? [];
  if (!rows.length) return '<h2 id="sheet-title">SAO</h2><p class="note">この日の記録はありません。</p>';
  const nets = rows.filter(r => r.net);
  const total = nets.length ? nets.reduce((a, r) => a + r.net.value, 0) : null;
  const low = nets.reduce((a, r) => a + r.net.low, 0), high = nets.reduce((a, r) => a + r.net.high, 0);
  const all = total == null ? null : {value: total, low, high, guess: hasGuess(nets)};
  return `
      ${saoStoresHtml(sao, store, day, dayText)}
      <p class="store">${shop(store)}　${esc(dateText)}</p>
      <h2 id="sheet-title">SAO</h2>
      <p class="event-line">${esc(displayMachineName(rows[0].machine))}</p>
      <p class="total total-card total-${all ? tone(all.value) : 'zero'}"><span class="label">合計差玉（${nets.length}/${rows.length}台）</span>
        <span class="value num ${all ? tone(all.value) : 'zero'}">${netText(all)}</span>
        ${rangeText(all) ? `<span class="sub num">${rangeText(all)}</span>` : ''}</p>
      <p class="caption num">初当り ${show(sum(rows, 'first'), '回')}・確率 ${oddsOf(basisSum(rows))}（${show(sum(rows.map(r => ({n: spins(r)})), 'n'), '回転')}）</p>
      <ul class="sao-racks">${rows.map(r => {
        const fit = fitOf(r);
        return `<li><button type="button" class="row sao-rack" data-sao-rack="${r.rack}">
          <span class="sao-head"><strong class="num">${r.rack}番</strong>${unfinished(r)}<span class="value num ${r.net ? tone(r.net.value) : 'zero'}">${netText(r.net)}</span></span>
          ${graphSvg(r)}
          <span class="small num">大当り ${show(r.hits, '回')}（初当り ${show(r.first)}）／${show(spins(r), '回転')}</span>
          <span class="small num">初当り確率 ${oddsOf(saoBasis(r))}</span>
          <span class="sao-setting">推定設定 <strong>${fit ? fit.pair : '—'}</strong>${fit ? `<span class="small">${fit.caution}</span>` : ''}</span>
        </button></li>`; }).join('')}</ul>
      ${saoLearningHtml(sao, store, shortDate)}
      ${hasGuess(rows) ? `<p class="note">${GUESS_NOTE}</p>` : ''}<p class="note">${NET_NOTE}</p><p class="note">${SETTING_NOTE}</p>`;
}

function settingSection(r) {
  const basis = saoBasis(r);
  const fit = fitOf(r);
  return `<section class="sao-fit" aria-labelledby="sao-fit-title"><h3 id="sao-fit-title">推定設定</h3>
      <p class="sao-pair">設定 <strong>${fit ? fit.pair : '—'}</strong>${fit ? `<span class="small">${fit.caution}</span>` : ''}</p>
      <p class="caption num">${fit ? `この日の初当り確率 ${oddsOf(basis)}（${r.starts == null ? '通常時' : ''}${basis.rough ? '約' : ''}${show(basis.starts)}回転・${show(basis.hits)}回${basis.rough ? '。総回転数から電サポ中の分を引いた概算' : ''}）` : '通常時の回転数か初当りの回数が分からないため、推定できません。'}</p>
      <div class="sao-table"><table><thead><tr><th scope="col">設定</th><th scope="col">初当り</th><th scope="col">LT突入率</th><th scope="col">出玉率</th><th scope="col">合う割合</th></tr></thead>
      <tbody>${SAO_SPECS.map((s, i) => `<tr><th scope="row">${s.setting}</th><td class="num">1/${s.hit}</td><td class="num">${s.lt.toFixed(1)}%</td><td class="num">${s.payout.toFixed(1)}%</td>
        <td class="num">${fit ? `${(fit.fits[i].weight * 100).toFixed(1)}%` : '—'}</td></tr>`).join('')}</tbody></table></div>
      <p class="note">${SETTING_NOTE}LT突入率と出玉率は表の値を載せているだけで、推定には使っていません（LTに入った回数が記録に無いため）。</p></section>`;
}

/** 台ごとの画面：その日の数字・グラフ・推定設定と、日ごとの推移。 */
export function saoRackHtml(sao, store, rack, day, dateText, shortDate) {
  const r = (sao?.[store]?.[day] ?? []).find(x => x.rack === rack);
  if (!r) return `<h2 id="sheet-title">${rack}番台</h2><p class="note">この日の記録はありません。</p>`;
  const history = saoDays(sao, store, rack).map(d => sao[store][d].find(x => x.rack === rack));
  const stats = [[r.starts == null ? '総回転数' : '累計スタート', show(spins(r))], ['大当り', show(r.hits, '回')], ['初当り', show(r.first, '回')], ['初当り確率', oddsOf(saoBasis(r))],
    ['確変当り', show(r.chain, '回')], ['大当り確率', odds(spins(r), r.hits)], ['最大持ち玉', show(r.hold)], ['最終スタート', show(r.last)]];
  const nets = history.filter(h => h.net);
  return `
      <p class="store">${shop(store)}　${esc(dateText)}</p>
      <h2 id="sheet-title">${rack}番台</h2>
      <p class="event-line">${esc(displayMachineName(r.machine))}</p>${unfinished(r)}
      <p class="total total-card total-${r.net ? tone(r.net.value) : 'zero'}"><span class="label">差玉</span>
        <span class="value num ${r.net ? tone(r.net.value) : 'zero'}">${netText(r.net)}</span>
        ${rangeText(r.net) ? `<span class="sub num">${rangeText(r.net)}</span>` : r.net ? '' : '<span class="sub">差玉はわかりません。</span>'}</p>
      ${graphSvg(r)}
      <dl class="stats">${stats.map(([k, v]) => `<div><dt>${k}</dt><dd class="num">${v}</dd></div>`).join('')}</dl>
      ${settingSection(r)}
      <section class="rack-trend"><h3>日ごとの推移（${history.length}日）</h3>
        <p class="rack-trend-summary num">初当り確率 ${oddsOf(basisSum(history))}${nets.length ? ` ・ 差玉の合計 約${signed(round100(nets.reduce((a, h) => a + h.net.value, 0)))}（${nets.length}日）` : ''}</p>
        <ol class="rack-trend-list">${history.map(h => `<li><button type="button" class="row sao-day${h.day === day ? ' current' : ''}" data-sao-day="${h.day}">
          <span class="num">${esc(shortDate(h.day))}</span><span class="small num">初当り ${show(h.first)}・${oddsOf(saoBasis(h))}</span>
          <span class="value num ${h.net ? tone(h.net.value) : 'zero'}">${netText(h.net)}</span></button></li>`).join('')}</ol></section>
      ${hasGuess(history) ? `<p class="note">${GUESS_NOTE}</p>` : ''}<p class="note">${NET_NOTE}</p>`;
}
