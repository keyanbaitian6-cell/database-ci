// SAO（設定付きパチンコ）の傾向の学習（2026-12-23 利用者「ローテーションなどの傾向がないかスロットとは別に学習していってください」）。
// スロットの日次学習・採点・候補とは、データも計算も共有しない。決めごとは SAO_PATTERN_PLAN_20261223.md（途中で変えない）。
//
// 使うのは通常時の回転数と初当りだけ（設定で変わり、釘では変わらない）。記録が増えるたびに最初から計算し直すので、別の保存は無い。
// - 台の傾向：その日の店全体の初当りの合計は固定して、どの台に多く出たかだけを見る（店ごと強い日の影響を受けない）。
// - 日の傾向：店全体の初当り ÷ 回転数を日ごとに比べる。
// - 証拠の強さ＝その傾向での起こりやすさ ÷「傾向なし」のうちいちばん合うものの起こりやすさ。傾向が無ければ、毎日見続けても
//   L倍を超える確率は 1/L 以下（検定マルチンゲール）。店と傾向の数で分け、LINE 倍で「確認」とする。
export const PATTERN_VERSION = 'sao-patterns-20261223-v1';
export const COUNT_FROM = '2026-12-23';   // 規則を固定した日。これより前の日は、台の状態の出だしに使うだけで証拠に数えない
const STORES = 3, ERROR_RATE = .05;
const MAX_RACKS = 8;                      // 台の組み合わせ（2の台数乗）を全部たどるので、これより多い店では台の傾向を計算しない
const GONE_DAYS = 3;                      // 新しい3日の記録に出てこない台は、撤去・移動とみなす

// 高い台の割合・高い台と低い台の初当りの比（設定5÷1＝1.10、6÷1＝1.21）・傾向の強さ。どれも分からないので、並べて平均する。
const SHARES = [.2, .35, .5], RATIOS = [1.10, 1.21], STRENGTHS = [.6, .9];
// 日の傾向：店全体のふだんの初当り（分母）と、強い日の比。
const BASES = [230, 222, 214, 206], DAY_SHARES = [.2, .4], DAY_RATIOS = [1.08, 1.18];

export const SAO_PATTERNS = [
  {key: 'fixed', kind: 'rack', name: 'いつも強い台がある', detail: '同じ台がずっと高い'},
  {key: 'keep', kind: 'rack', name: '据え置き', detail: '高い台が何日か続く'},
  {key: 'swap', kind: 'rack', name: '入れ替え', detail: '高い台は次の日に下げ、別の台を上げる'},
  {key: 'next', kind: 'rack', name: '順送り（後ろへ）', detail: '高い台が、台番号の順に1台ずつ後ろへ移る'},
  {key: 'back', kind: 'rack', name: '順送り（前へ）', detail: '高い台が、台番号の順に1台ずつ前へ移る'},
  {key: 'lost', kind: 'rack', name: 'へこみ台上げ', detail: '前の日に差玉がマイナスだった台を上げる'},
  {key: 'weekday', kind: 'day', name: '曜日', detail: '決まった曜日に店全体が高い'},
  {key: 'digit', kind: 'day', name: '日付の末尾', detail: '日付の末尾が決まった数字の日に店全体が高い'},
];
export const LINE = STORES * SAO_PATTERNS.length / ERROR_RATE;   // 480倍

const DAY_MS = 86400000;
const dayNumber = (day) => Math.round(Date.parse(`${day}T00:00:00Z`) / DAY_MS);
export const nextDay = (day) => new Date((dayNumber(day) + 1) * DAY_MS).toISOString().slice(0, 10);
const classOf = {
  weekday: {size: 7, of: (day) => new Date(`${day}T00:00:00Z`).getUTCDay()},
  digit: {size: 10, of: (day) => Number(day.slice(9)) % 10},
};

function logMean(logs) {
  const peak = Math.max(...logs);
  return peak + Math.log(logs.reduce((a, v) => a + Math.exp(v - peak), 0) / logs.length);
}

function grid(...lists) {
  return lists.reduce((all, list) => all.flatMap(head => list.map(v => [...head, v])), [[]]);
}

/** 記録のある日（古い順）の [{day, racks: [{rack, starts, hits, lost}]}] から、今の台の並びになってからの日だけ。 */
function currentRacks(days) {
  const recent = new Set(days.slice(-GONE_DAYS).flatMap(d => d.racks.map(r => r.rack)));
  const seen = new Set();
  let from = 0;
  days.forEach((d, i) => {
    for (const r of d.racks) if (!seen.has(r.rack)) { seen.add(r.rack); from = i; }          // 新しい台番号が出た日から
    if (d.racks.some(r => !recent.has(r.rack))) from = Math.max(from, i + 1);                 // 無くなった台が最後にあった次の日から
  });
  const kept = days.slice(from);
  return {days: kept, racks: [...new Set(kept.flatMap(d => d.racks.map(r => r.rack)))].sort((a, b) => a - b)};
}

// 台の高低の組（mask の i 番目のビットが1なら i 番目の台が高い）ごとの、その日の初当りの配分の起こりやすさ（全台同じときを1とする）。
function allotment(day, index, ratio) {
  const size = 1 << index.size, spins = new Array(index.size).fill(0), hits = new Array(index.size).fill(0);
  for (const r of day.racks) { spins[index.get(r.rack)] = r.starts; hits[index.get(r.rack)] = r.hits; }
  const allSpins = spins.reduce((a, b) => a + b, 0), allHits = hits.reduce((a, b) => a + b, 0);
  const out = new Float64Array(size);
  for (let mask = 0; mask < size; mask++) {
    let s = 0, h = 0;
    for (let i = 0; i < index.size; i++) if (mask >> i & 1) { s += spins[i]; h += hits[i]; }
    out[mask] = allSpins ? Math.exp(h * Math.log(ratio) - allHits * Math.log(1 + (ratio - 1) * s / allSpins)) : 1;
  }
  return out;
}

/** 台ごとの「高い」確率から、組ごとの確率。 */
function independent(high) {
  let out = Float64Array.of(1);
  high.forEach((p) => {
    const next = new Float64Array(out.length * 2);
    for (let m = 0; m < out.length; m++) { next[m] = out[m] * (1 - p); next[m + out.length] = out[m] * p; }
    out = next;
  });
  return out;
}

/** 1日進める：高い台が高いまま（stay）・低い台が高くなる（rise）確率で移し、台の並びを shift だけずらす。 */
function advance(state, count, stay, rise, shift) {
  const out = Float64Array.from(state);
  for (let i = 0; i < count; i++) {
    const bit = 1 << i;
    for (let m = 0; m < out.length; m++) if (!(m & bit)) {
      const low = out[m], high = out[m | bit];
      out[m | bit] = high * stay + low * rise;
      out[m] = high * (1 - stay) + low * (1 - rise);
    }
  }
  if (!shift) return out;
  const moved = new Float64Array(out.length), all = out.length - 1;
  for (let m = 0; m < out.length; m++) moved[shift > 0 ? (m << 1 | m >> (count - 1)) & all : m >> 1 | (m & 1) << (count - 1)] = out[m];
  return moved;
}

const shiftedOdds = (p, times) => p * times / (1 - p + p * times);

// 傾向ごとの、次の日の台の状態。before は前の記録の日（無ければ null）、gap はそこからの日数。
function stepper(key, share, strength) {
  if (key === 'fixed') return (state) => state;
  if (key === 'lost') {
    const times = 1 + 4 * strength;
    return (state, count, index, before, gap) => {
      const high = new Array(count).fill(share);
      if (before && gap === 1) for (const r of before.racks) if (r.lost != null) high[index.get(r.rack)] = shiftedOdds(share, r.lost ? times : 1 / times);
      return independent(high);
    };
  }
  const swap = key === 'swap', shift = key === 'next' ? 1 : key === 'back' ? -1 : 0;
  // どちらも、高い台の割合が長く見て share のままになる確率の組。
  const stay = swap ? share * (1 - strength) : strength + (1 - strength) * share;
  const rise = share * (1 - stay) / (1 - share);
  return (state, count, index, before, gap) => {
    let out = state;
    for (let i = 0; i < Math.min(gap, 14); i++) out = advance(out, count, stay, rise, shift);
    return out;
  };
}

/** 台の傾向の証拠。{key: {logs（数えた日ごと）, next（次の日に高い確率、台の順）}} */
function rackPatterns(days, racks, counted) {
  const index = new Map(racks.map((rack, i) => [rack, i])), count = racks.length;
  const fits = days.map(d => RATIOS.map(ratio => allotment(d, index, ratio)));
  const nulls = [[0], ...grid(SHARES, RATIOS.map((_, i) => i)).map(([share, ratio]) => {
    const prior = independent(new Array(count).fill(share));
    let sum = 0;
    return days.map((d, t) => { if (counted(d)) sum += Math.log(fits[t][ratio].reduce((a, v, m) => a + v * prior[m], 0)); return sum; });
  })];
  const none = days.map((_, t) => Math.max(...nulls.map(n => n[t] ?? 0)));
  const result = {};
  for (const {key} of SAO_PATTERNS.filter(p => p.kind === 'rack')) {
    const runs = grid(SHARES, RATIOS.map((_, i) => i), key === 'fixed' ? [1] : STRENGTHS).map(([share, ratio, strength]) => {
      const step = stepper(key, share, strength);
      let state = independent(new Array(count).fill(share)), sum = 0;
      const logs = days.map((d, t) => {
        if (t) state = step(state, count, index, days[t - 1], dayNumber(d.day) - dayNumber(days[t - 1].day));
        const joint = state.map((p, m) => p * fits[t][ratio][m]), total = joint.reduce((a, b) => a + b, 0);
        state = joint.map(p => p / total);
        if (counted(d)) sum += Math.log(total);
        return sum;
      });
      const ahead = step(state, count, index, days.at(-1), 1);
      return {logs, high: racks.map((_, i) => ahead.reduce((a, p, m) => (m >> i & 1 ? a + p : a), 0))};
    });
    const last = runs.map(r => r.logs.at(-1)), peak = Math.max(...last), weights = last.map(v => Math.exp(v - peak));
    const all = weights.reduce((a, b) => a + b, 0);
    result[key] = {logs: days.map((_, t) => logMean(runs.map(r => r.logs[t])) - none[t]),
      next: racks.map((rack, i) => ({rack, high: runs.reduce((a, r, g) => a + weights[g] * r.high[i], 0) / all}))};
  }
  return result;
}

/** 日の傾向の証拠。 */
function dayPatterns(days, counted) {
  const totals = days.map(d => d.racks.reduce((a, r) => ({starts: a.starts + r.starts, hits: a.hits + r.hits}), {starts: 0, hits: 0}));
  // 店全体の初当りの回数が、回転数 ÷ 分母 × 比 のポアソン分布に従うときの起こりやすさ（どの場合も同じ項は省く）。
  const fit = (t, base, ratio) => totals[t].hits * Math.log(ratio / base) - totals[t].starts * ratio / base;
  const both = (low, high, share) => { const peak = Math.max(low, high); return peak + Math.log((1 - share) * Math.exp(low - peak) + share * Math.exp(high - peak)); };
  const nulls = [...BASES.map(b => [b, 0, 1]), ...grid(BASES, DAY_SHARES, DAY_RATIOS)].map(([base, share, ratio]) => {
    let sum = 0;
    return days.map((d, t) => { if (counted(d)) sum += both(fit(t, base, 1), fit(t, base, ratio), share); return sum; });
  });
  const none = days.map((_, t) => Math.max(...nulls.map(n => n[t])));
  const result = {};
  for (const {key} of SAO_PATTERNS.filter(p => p.kind === 'day')) {
    const {size, of} = classOf[key];
    const runs = grid(BASES, DAY_SHARES, DAY_RATIOS).map(([base, share, ratio]) => {
      const high = new Array(size).fill(share);
      let sum = 0;
      const logs = days.map((d, t) => {
        const c = of(d.day), low = fit(t, base, 1), up = fit(t, base, ratio), total = both(low, up, high[c]);
        high[c] *= Math.exp(up - total);
        if (counted(d)) sum += total;
        return sum;
      });
      return {logs, high};
    });
    const last = runs.map(r => r.logs.at(-1)), peak = Math.max(...last), weights = last.map(v => Math.exp(v - peak));
    const all = weights.reduce((a, b) => a + b, 0);
    result[key] = {logs: days.map((_, t) => logMean(runs.map(r => r.logs[t])) - none[t]),
      classes: Array.from({length: size}, (_, c) => ({value: c, high: runs.reduce((a, r, g) => a + weights[g] * r.high[c], 0) / all}))};
  }
  return result;
}

/**
 * 1店分の学習。days は [{day, racks: [{rack, starts, hits, lost}]}]（確定した記録だけ。lost は差玉がマイナスか、分からなければ null）。
 * 返すのは {days（証拠に数えた日数）, from, last, racks, patterns: [{...SAO_PATTERNS の項目, strength（倍）, confirmed（線を超えた日か null）, next, classes}]}。
 */
export function learnSaoPatterns(days, countFrom = COUNT_FROM) {
  const usable = days.map(d => ({day: d.day, racks: d.racks.filter(r => r.starts > 0 && r.hits >= 0)})).filter(d => d.racks.length)
    .sort((a, b) => (a.day < b.day ? -1 : 1));
  if (!usable.length) return null;
  const now = currentRacks(usable);
  const counted = (d) => d.day >= countFrom;
  const rack = now.racks.length > 1 && now.racks.length <= MAX_RACKS ? rackPatterns(now.days, now.racks, counted) : {};
  const day = dayPatterns(now.days, counted);
  const days2 = now.days.filter(counted);
  return {
    days: days2.length, from: days2[0]?.day ?? null, last: now.days.at(-1).day, racks: now.racks,
    patterns: SAO_PATTERNS.map(p => {
      const found = (p.kind === 'rack' ? rack : day)[p.key];
      if (!found) return {...p, strength: null, confirmed: null};
      const at = found.logs.findIndex(v => v >= Math.log(LINE));
      return {...p, strength: Math.exp(found.logs.at(-1)), confirmed: at < 0 ? null : now.days[at].day, next: found.next, classes: found.classes};
    }),
  };
}
