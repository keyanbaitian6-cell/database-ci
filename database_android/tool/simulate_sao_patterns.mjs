// SAOの傾向の学習（share_viewer/sao_patterns.mjs）が、傾向の無い店で誤って「確認」と言わないか、傾向のある店で何日かかるかを
// 模擬データで数える。実データは読まない。SAO_PATTERN_PLAN_20261223.md の表はこの出力。
// 使い方：node simulate_sao_patterns.mjs [傾向なしの回数=600] [日数=180] [1台の回転数=2700] [傾向ありの回数=200]
import {LINE, SAO_PATTERNS, learnSaoPatterns} from '../../share_viewer/sao_patterns.mjs';

const RUNS = Number(process.argv[2] ?? 600), DAYS = Number(process.argv[3] ?? 180), SPINS = Number(process.argv[4] ?? 2700), FOUND_RUNS = Number(process.argv[5] ?? 200);
const ODDS = {1: 229, 2: 225, 4: 219, 5: 208, 6: 189}, PAYOUT = {1: .975, 2: 1.001, 4: 1.072, 5: 1.149, 6: 1.333};
let seed = 20261223;
const rnd = () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const normal = () => Math.sqrt(-2 * Math.log(1 - rnd())) * Math.cos(2 * Math.PI * rnd());
const poisson = (mean) => { let n = 0, p = Math.exp(-mean); let u = rnd(), sum = p; while (u > sum && n < 500) { n++; p *= mean / n; sum += p; } return n; };
const pick = (weights) => { let u = rnd() * Object.values(weights).reduce((a, b) => a + b, 0); for (const [k, w] of Object.entries(weights)) if ((u -= w) < 0) return Number(k); return 1; };
const chance = (p) => rnd() < p;
const day0 = Date.UTC(2026, 11, 23);
const MIX = {1: .6, 2: .15, 4: .1, 5: .1, 6: .05};
const other = (k, not) => { let i; do i = Math.floor(rnd() * k); while (i === not); return i; };

// 1日ごとの設定の決め方。(t, 台数, 前の日の設定, 前の日に負けたか, 覚え, 曜日, 日) → 設定の並び
const none = {
  '全部いつも設定1': (t, k) => Array(k).fill(1),
  '台ごとに毎日ばらばら': (t, k) => Array.from({length: k}, () => pick(MIX)),
  '毎日1台だけ設定6（くじ引き）': (t, k) => { const i = Math.floor(rnd() * k); return Array.from({length: k}, (_, j) => (j === i ? 6 : 1)); },
  '毎日半分が設定6（くじ引き）': (t, k) => { const a = Array.from({length: k}, (_, j) => [rnd(), j]).sort((x, y) => x[0] - y[0]); const s = Array(k).fill(1); a.slice(0, k >> 1).forEach(([, j]) => { s[j] = 6; }); return s; },
  '日ごとに全台がそろって上下': (t, k) => Array(k).fill(chance(.3) ? 6 : 1),
  '2週間ごとに店全体が上下': (t, k, prev, lost, memo) => { if (t % 14 === 0) memo.s = chance(.5) ? 5 : 1; return Array(k).fill(memo.s); },
};
const some = {
  'いつも1台が設定6': ['fixed', (t, k) => Array.from({length: k}, (_, j) => (j === 1 ? 6 : 1))],
  '設定6が平均5日同じ台': ['keep', (t, k, prev, lost, memo) => { if (!t || chance(.2)) memo.i = other(k, memo.i ?? -1); return Array.from({length: k}, (_, j) => (j === memo.i ? 6 : 1)); }],
  '毎日ちがう台へ設定6': ['swap', (t, k, prev, lost, memo) => { memo.i = other(k, memo.i ?? -1); return Array.from({length: k}, (_, j) => (j === memo.i ? 6 : 1)); }],
  '設定6が毎日となりへ': ['next', (t, k) => Array.from({length: k}, (_, j) => (j === t % k ? 6 : 1))],
  '設定6が毎日となりへ（1割は休み）': ['next', (t, k) => Array.from({length: k}, (_, j) => (j === t % k && !chance(.1) ? 6 : 1))],
  '前日に負けた台の半分を設定6': ['lost', (t, k, prev, lost) => Array.from({length: k}, (_, j) => (lost?.[j] && chance(.5) ? 6 : 1))],
  '土日は全台設定5': ['weekday', (t, k, prev, lost, memo, date) => Array(k).fill([0, 6].includes(date.getUTCDay()) ? 5 : 1)],
  '7のつく日は全台設定6': ['digit', (t, k, prev, lost, memo, date) => Array(k).fill(date.getUTCDate() % 10 === 7 ? 6 : 1)],
};

function run(k, choose) {
  const days = [], memo = {};
  let prev = null, lost = null;
  for (let t = 0; t < DAYS; t++) {
    const date = new Date(day0 + t * 86400000), settings = choose(t, k, prev, lost, memo, date);
    const racks = settings.map((s, i) => {
      const starts = Math.max(300, Math.round(SPINS * (1 + .3 * normal()))), hits = poisson(starts / ODDS[s]);
      const put = starts * 15, first = put * PAYOUT[s] / (starts / ODDS[s]);         // 1回転15玉、初当り1回の玉は平均にばらつきを付ける
      let out = 0;
      for (let n = 0; n < hits; n++) out += first * -Math.log(1 - rnd());
      return {rack: 300 + i, starts, hits, lost: out < put};
    });
    days.push({day: date.toISOString().slice(0, 10), racks});
    prev = settings; lost = racks.map(r => r.lost);
  }
  return learnSaoPatterns(days, '2026-12-23');
}

const stores = [4, 3, 6];      // P-STATION・幸町・名掛丁の台数
console.log(`線 ${LINE}倍、傾向なし${RUNS}回・傾向あり${FOUND_RUNS}回、${DAYS}日、1台${SPINS}回転`);
console.log('■ 傾向が無いのに「確認」になった割合（3店・8つ合わせて。上限の目標 5%）');
for (const [name, choose] of Object.entries(none)) {
  let wrong = 0; const which = {};
  for (let i = 0; i < RUNS; i++) {
    const found = stores.flatMap(k => run(k, choose).patterns.filter(p => p.confirmed));
    if (found.length) wrong++;
    found.forEach(p => { which[p.key] = (which[p.key] ?? 0) + 1; });
  }
  console.log(`${name}｜${(wrong / RUNS * 100).toFixed(1)}%｜${JSON.stringify(which)}`);
}
console.log('■ 傾向があるとき：確認できた割合と、かかった日数の中央値（4台・3台・6台）。ほかの傾向のほうが強く出た割合');
for (const [name, [key, choose]] of Object.entries(some)) {
  const cells = stores.map(k => {
    const at = []; let mistaken = 0;
    for (let i = 0; i < FOUND_RUNS; i++) {
      const {patterns} = run(k, choose), hit = patterns.find(p => p.key === key);
      if (hit.confirmed) at.push((Date.parse(hit.confirmed) - day0) / 86400000 + 1);
      const top = [...patterns].sort((a, b) => b.strength - a.strength)[0];
      if (top.key !== key && top.confirmed) mistaken++;
    }
    at.sort((a, b) => a - b);
    const half = Math.ceil(FOUND_RUNS / 2) - 1;
    return `${k}台 ${(at.length / FOUND_RUNS * 100).toFixed(0)}%・${at[half] != null ? `半数が${at[half]}日` : `半数に届かず`}・別 ${(mistaken / FOUND_RUNS * 100).toFixed(0)}%`;
  });
  console.log(`${name}（${SAO_PATTERNS.find(p => p.key === key).name}）｜${cells.join('｜')}`);
}
