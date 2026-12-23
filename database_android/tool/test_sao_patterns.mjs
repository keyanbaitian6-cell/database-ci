// SAOの傾向の学習（share_viewer/sao_patterns.mjs、2026-12-23。決めごとは SAO_PATTERN_PLAN_20261223.md）。
import assert from 'node:assert/strict';
import test from 'node:test';
import {COUNT_FROM, LINE, PATTERN_VERSION, SAO_PATTERNS, learnSaoPatterns, nextDay} from '../../share_viewer/sao_patterns.mjs';
import {parseSao, saoLearning, saoLearningHtml} from '../../share_viewer/sao.mjs';

const dayAt = (n) => new Date(Date.UTC(2026, 11, 23) + n * 86400000).toISOString().slice(0, 10);
const of = (result, key) => result.patterns.find(p => p.key === key);
const near = (a, b) => assert.ok(Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b)), `${a} ≠ ${b}`);
// 高い台だけ初当りが多い記録（ばらつきなし）。high(日, 台の順) が真なら設定6くらい。
const made = (days, count, high, change = {}) => Array.from({length: days}, (_, t) => ({day: dayAt(t), racks: Array.from({length: count}, (_, i) => (
  {rack: 300 + i, starts: 3000, hits: high(t, i) ? 17 : 13, lost: null, ...change}))}));

test('決めごと：傾向は8つ、線は3店×8つを5%で割った480倍、数え始めは12/23。変えるなら版と計画書も変える', () => {
  assert.equal(PATTERN_VERSION, 'sao-patterns-20261223-v1');
  assert.deepEqual([COUNT_FROM, LINE], ['2026-12-23', 480]);
  assert.deepEqual(SAO_PATTERNS.map(p => p.key), ['fixed', 'keep', 'swap', 'next', 'back', 'lost', 'weekday', 'digit']);
});

test('台の傾向の証拠は、高低の道すじを全部足した別の計算と一致する', () => {
  const data = [[[1400, 9], [2600, 8], [2100, 15]], [[3000, 12], [2000, 13], [1000, 2]], [[2500, 16], [2200, 6], [2700, 11]]];
  const lost = [[true, false, null], [false, true, true], [true, true, true]];
  const days = data.map((racks, t) => ({day: dayAt(t), racks: racks.map(([starts, hits], i) => ({rack: 306 + i, starts, hits, lost: lost[t][i]}))}));
  const K = 3, masks = Array.from({length: 8}, (_, m) => [0, 1, 2].map(i => m >> i & 1));
  const fit = (t, z, r) => { const all = data[t].reduce((a, [s], i) => a + s * (z[i] ? r : 1), 0), flat = data[t].reduce((a, [s]) => a + s, 0);
    return data[t].reduce((a, [s, h], i) => a * ((s * (z[i] ? r : 1) / all) / (s / flat)) ** h, 1); };
  const prior = (z, q) => z.reduce((a, v) => a * (v ? q : 1 - q), 1);
  const paths = masks.flatMap(a => masks.flatMap(b => masks.map(c => [a, b, c])));
  const grid = [.2, .35, .5].flatMap(q => [1.1, 1.21].map(r => [q, r]));
  const none = Math.max(1, ...grid.map(([q, r]) => data.reduce((a, _, t) => a * masks.reduce((s, z) => s + prior(z, q) * fit(t, z, r), 0), 1)));
  const move = {
    keep: (q, s) => (a, b, i) => { const stay = s + (1 - s) * q, rise = q * (1 - stay) / (1 - q), p = a[i] ? stay : rise; return b[i] ? p : 1 - p; },
    swap: (q, s) => (a, b, i) => { const stay = q * (1 - s), rise = q * (1 - stay) / (1 - q), p = a[i] ? stay : rise; return b[i] ? p : 1 - p; },
    next: (q, s) => (a, b, i) => { const stay = s + (1 - s) * q, rise = q * (1 - stay) / (1 - q), p = a[(i + K - 1) % K] ? stay : rise; return b[i] ? p : 1 - p; },
    back: (q, s) => (a, b, i) => { const stay = s + (1 - s) * q, rise = q * (1 - stay) / (1 - q), p = a[(i + 1) % K] ? stay : rise; return b[i] ? p : 1 - p; },
    lost: (q, s) => (a, b, i, t) => { const v = lost[t - 1][i], n = v == null ? 1 : v ? 1 + 4 * s : 1 / (1 + 4 * s), p = q * n / (1 - q + q * n); return b[i] ? p : 1 - p; },
  };
  const result = learnSaoPatterns(days);
  for (const [key, step] of Object.entries(move)) {
    const values = grid.flatMap(([q, r]) => [.6, .9].map(s => { const go = step(q, s);
      return paths.reduce((sum, z) => sum + prior(z[0], q) * [1, 2].reduce((a, t) => a * [0, 1, 2].reduce((b, i) => b * go(z[t - 1], z[t], i, t), 1), 1) * z.reduce((a, m, t) => a * fit(t, m, r), 1), 0); }));
    near(of(result, key).strength, values.reduce((a, b) => a + b, 0) / values.length / none);
  }
  const fixed = grid.map(([q, r]) => masks.reduce((s, z) => s + prior(z, q) * [0, 1, 2].reduce((a, t) => a * fit(t, z, r), 1), 0));
  near(of(result, 'fixed').strength, fixed.reduce((a, b) => a + b, 0) / fixed.length / none);
});

test('日の傾向の証拠も、全部の場合を足した別の計算と一致する', () => {
  const totals = [[9000, 50], [8000, 30], [9500, 41], [7000, 33], [9000, 38], [8800, 44], [9100, 36], [9000, 52], [8700, 35], [9200, 47], [8600, 40], [9050, 39]];
  const days = totals.map(([starts, hits], t) => ({day: dayAt(t), racks: [{rack: 1, starts, hits, lost: null}]}));
  const p = ([n, h], b, r) => { const m = n * r / b; let v = Math.exp(-m); for (let i = 1; i <= h; i++) v *= m / i; return v; };
  const bases = [230, 222, 214, 206], grid = bases.flatMap(b => [.2, .4].flatMap(q => [1.08, 1.18].map(r => [b, q, r])));
  const none = Math.max(...bases.map(b => totals.reduce((a, d) => a * p(d, b, 1), 1)), ...grid.map(([b, q, r]) => totals.reduce((a, d) => a * ((1 - q) * p(d, b, 1) + q * p(d, b, r)), 1)));
  // 12/23（水）〜1/3（日）
  for (const [key, groups] of [['weekday', [3, 4, 5, 6, 0, 1, 2, 3, 4, 5, 6, 0]], ['digit', [3, 4, 5, 6, 7, 8, 9, 0, 1, 1, 2, 3]]]) {
    const values = grid.map(([b, q, r]) => { const sets = {}; totals.forEach((d, t) => { (sets[groups[t]] ??= []).push(d); });
      return Object.values(sets).reduce((a, set) => a * ((1 - q) * set.reduce((x, d) => x * p(d, b, 1), 1) + q * set.reduce((x, d) => x * p(d, b, r), 1)), 1); });
    near(of(learnSaoPatterns(days), key).strength, values.reduce((a, b) => a + b, 0) / values.length / none);
  }
});

test('はっきりした傾向は確認になり、次の日に高い台も合う（順送りの向きを取り違えない）', () => {
  const top = (p) => [...p.next].sort((a, b) => b.high - a.high)[0].rack;
  const best = (r) => [...r.patterns].sort((a, b) => b.strength - a.strength)[0].key;
  const fixed = learnSaoPatterns(made(120, 4, (t, i) => i === 2));
  assert.equal(best(fixed), 'fixed'); assert.ok(of(fixed, 'fixed').strength >= LINE); assert.equal(top(of(fixed, 'fixed')), 302);
  const next = learnSaoPatterns(made(150, 4, (t, i) => i === t % 4));                     // 最後（t=149）は2番目 → 次は3番目
  assert.equal(best(next), 'next'); assert.ok(of(next, 'next').confirmed); assert.equal(top(of(next, 'next')), 302);
  const back = learnSaoPatterns(made(150, 4, (t, i) => i === (400 - t) % 4));              // 最後（t=149）は4番目 → 次は3番目
  assert.equal(best(back), 'back'); assert.equal(top(of(back, 'back')), 302);
  const sunday = learnSaoPatterns(made(200, 4, t => new Date(`${dayAt(t)}T00:00:00Z`).getUTCDay() === 0));
  assert.equal(best(sunday), 'weekday');
  assert.deepEqual(of(sunday, 'weekday').classes.filter(c => c.high >= .5).map(c => c.value), [0]);
  assert.equal(nextDay('2026-12-31'), '2027-01-01');
});

test('全台が同じなら、何日たっても確認にならない', () => {
  const flat = learnSaoPatterns(made(200, 6, () => false));
  assert.deepEqual(flat.patterns.filter(p => p.confirmed || p.strength >= 1), []);
});

test('規則を決めた日より前は証拠に数えない。台が入れ替わったら、その日から数え直す。読めない台・日があっても止まらない', () => {
  const early = made(60, 4, (t, i) => i === 1).map((d, t) => ({...d, day: dayAt(t - 60)}));
  const before = learnSaoPatterns(early);
  assert.deepEqual([before.days, before.from], [0, null]);
  before.patterns.forEach(p => near(p.strength, 1));
  const days = made(40, 4, (t, i) => i === 1);
  days[20].racks = days[20].racks.slice(0, 2);                                             // 2台だけ読めた日
  days.splice(10, 1);                                                                      // 記録の無い日
  assert.deepEqual([learnSaoPatterns(days).days, learnSaoPatterns(days).racks], [39, [300, 301, 302, 303]]);
  const moved = days.map((d, t) => (t < 30 ? d : {...d, racks: d.racks.map(r => (r.rack === 303 ? {...r, rack: 310} : r))}));
  const now = learnSaoPatterns(moved);
  assert.deepEqual([now.racks, now.days, now.from], [[300, 301, 302, 310], 9, moved[30].day]);
  assert.equal(learnSaoPatterns([]), null);
  assert.equal(of(learnSaoPatterns(made(5, 9, () => false)), 'keep').strength, null);      // 9台以上は台の傾向を計算しない
  assert.ok(of(learnSaoPatterns(made(5, 9, () => false)), 'weekday').strength > 0);
});

const record = (day, rack, change = {}) => ({store: 'saiwaichou', day, rack, machine: 'SAO', starts: 3000, first_hits: 13, chain_hits: 9, final: true, net: {value: -5000, low: -6000, high: -4000}, ...change});
const doc = (records) => parseSao({format: 'database-sao', version: 1, records});

test('画面：確認前は候補の台を出さず、確認したら次の日の台を出す。営業中の記録は使わない', () => {
  const quiet = doc([record('2026-12-22', 306), record('2026-12-22', 307), record('2026-12-23', 306), record('2026-12-23', 307, {final: false})]);
  assert.equal(saoLearning(quiet, 'saiwaichou').days, 1);
  assert.equal(saoLearning(quiet, 'saiwaichou'), saoLearning(quiet, 'saiwaichou'));
  const html = saoLearningHtml(quiet, 'saiwaichou', d => d.slice(5));
  assert.match(html, /まだ、確認できた傾向はありません[\s\S]*12-23〜12-23の1日分/);
  assert.doesNotMatch(html, /高そうな台|高い日/);
  assert.match(html, /<th scope="row" class="num">12-22<\/th><td class="num">1\/230\.8<span class="minus">-0\.5万<\/span>/);
  const strong = doc(made(120, 3, (t, i) => i === 1).flatMap(d => d.racks.map(r => record(d.day, r.rack, {first_hits: r.hits}))));
  const sure = saoLearningHtml(strong, 'saiwaichou', d => d.slice(5));
  assert.match(sure, /確認できた傾向：いつも強い台がある/);
  assert.match(sure, /確認・1万倍以上/);
  assert.match(sure, /<li class="on"><span class="sao-pattern-head"><strong>いつも強い台がある[\s\S]*?04-22に高そうな台：301番（\d+%）/);
  assert.equal(saoLearningHtml(doc([]), 'saiwaichou'), '');
  assert.match(saoLearningHtml(doc([record('2026-12-22', 306), record('2026-12-22', 307)]), 'saiwaichou'), /これから数え始めます[\s\S]*2026-12-23の記録から/);
});
