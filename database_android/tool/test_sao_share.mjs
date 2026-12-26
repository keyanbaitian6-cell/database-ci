// 設定付きパチンコSAO（share_viewer/sao.mjs、2026-12-23）：読み取り・推定設定・画面の文。
import assert from 'node:assert/strict';
import test from 'node:test';
import {SAO_SPECS, SAO_STORES, parseSao, saoDayHtml, saoDays, saoRackHtml, saoSection, saoSetting} from '../../share_viewer/sao.mjs';

const store = 'pscube:c740601:20';
const row = (change = {}) => ({store, day: '2026-12-21', rack: 308, machine: 'eｿｰﾄﾞｱｰﾄ･ｵﾝﾗｲﾝ ﾌｧﾝﾄﾑMJ6', starts: 1421, hits: 68, first_hits: 7,
  chain_hits: 61, max_hold: 47770, last_start: 46, final: true, net: {value: 34080, low: 28980, high: 39170},
  graph: {zero_y: 190, points: [[0, 190], [100, 210], [200, 60]]}, ...change});
const doc = (...records) => ({format: 'database-sao', version: 1, updated_at: 'x', records});

test('設定差の表は、利用者から受け取った値のまま', () => {
  assert.deepEqual(SAO_SPECS.map(s => [s.setting, s.hit, s.lt, s.payout]), [['1', 229, 50, 97.5], ['2', 225, 50.8, 100.1],
    ['4', 219, 52.2, 107.2], ['5', 208, 54.4, 114.9], ['6', 189, 57.5, 133.3]]);
});

test('推定設定：初当り確率が表に近い設定から並ぶ。1日分では絞り込めないと添える', () => {
  assert.equal(saoSetting(18900, 100).pair[0], '6');
  assert.equal(saoSetting(18320, 80).pair[0], '1');
  assert.equal(saoSetting(19700, 90).pair[0], '4');
  const day = saoSetting(1421, 7);                       // 12/21 の308番（1/203.0）
  assert.ok(Math.abs(day.fits.reduce((a, f) => a + f.weight, 0) - 1) < 1e-9);
  assert.ok(day.topTwo < .5);
  assert.equal(day.caution, '候補外も大きい');
  assert.equal(saoSetting(300, 2).caution, '少数回転・参考');
  // 独立した計算（二項分布の確率をそのまま掛ける）と同じ割合。
  const direct = SAO_SPECS.map(({hit}) => (1 / hit) ** 7 * (1 - 1 / hit) ** 1414), total = direct.reduce((a, b) => a + b);
  day.fits.forEach((f, i) => assert.ok(Math.abs(f.weight - direct[i] / total) < 1e-9));
  for (const bad of [[0, 0], [100, null], [null, 1], [5, 6], [88888888, 888]]) assert.equal(saoSetting(...bad), null);
});

test('読み取り：形の違う応答は使わず、おかしい行だけ捨てる', () => {
  for (const bad of [null, {error: '指定できないファイルです。'}, {...doc(), version: 2}, {format: 'x', version: 1, records: []}]) assert.equal(parseSao(bad), null);
  const sao = parseSao(doc(row({rack: 322}), row(), row({day: '2026-12-22'}), row({day: 'x'}), row({rack: 'a'}),
    row({rack: 310, day: '2026-12-22', graph: {zero_y: 1, points: 'x'}, net: {value: 'x'}})));
  assert.deepEqual(sao[store]['2026-12-21'].map(r => r.rack), [308, 322]);
  assert.deepEqual(saoDays(sao, store), ['2026-12-22', '2026-12-21']);
  assert.deepEqual(saoDays(sao, store, 322), ['2026-12-21']);
  assert.deepEqual(saoDays(sao, 'saiwaichou'), []);
  const broken = sao[store]['2026-12-22'].find(r => r.rack === 310);
  assert.deepEqual([broken.graph, broken.net], [null, null]);
});

test('画面：差玉は約と幅を出し、文字はHTMLとして解釈しない', () => {
  const sao = parseSao(doc(row({machine: '<b>SAO'}), row({rack: 310, net: null, first_hits: undefined, graph: null})));
  const day = saoDayHtml(sao, store, '2026-12-21', '12月21日');
  assert.match(day, /約\+34,100/);
  assert.match(day, /\+29,000〜\+39,200/);
  assert.match(day, /合計差玉（1\/2台）/);
  assert.match(day, /グラフなし/);
  assert.match(day, /推定設定 <strong>—/);
  assert.ok(!day.includes('<b>'));
  const rack = saoRackHtml(sao, store, 308, '2026-12-21', '12月21日', d => d);
  assert.match(rack, /1\/203\.0/);
  assert.match(rack, /候補外も大きい/);
  assert.match(rack, /LT突入率と出玉率は表の値を載せているだけ/);
  assert.equal((rack.match(/<tr><th scope="row">/g) ?? []).length, 5);
});

test('推定グラフ：サイトのグラフが無い日だけ使い、「推定」と書く。学習の差玉には使わない（2026-12-26）', () => {
  const estimate = {graph: {zero_y: 200.5, points: [[0, 200.5], [180, 260], [370, 120]]}, net: {value: -5980, low: -9000, high: -4900, method: 'sao-history-v2'}, hold: 13400};
  const shop = 'vegasnakakecho', base = {store: shop, starts: undefined, total_starts: 3045, normal_starts: 2800, normal_hits: 13, first_hits: 13, hits: 26, net: undefined, graph: undefined};
  const sao = parseSao(doc(row({...base, rack: 274, estimate}), row({...base, rack: 275, estimate, net: {value: 1000, low: 1000, high: 1000}, graph: {zero_y: 190, points: [[0, 190], [370, 100]]}}),
    row({...base, rack: 276}), row({...base, rack: 277, estimate: {net: {value: 'x'}, graph: 'x'}})));
  const [guess, real, none, broken] = sao[shop]['2026-12-21'];
  assert.deepEqual([guess.net.guess, guess.net.value, guess.graph.points.length], [true, -5980, 3]);
  assert.deepEqual([real.net.guess, real.net.value, real.graph.points.length], [undefined, 1000, 2]);
  assert.deepEqual([none.net, none.graph, broken.net, broken.graph], [null, null, null, null]);
  const day = saoDayHtml(sao, shop, '2026-12-21', '12月21日');
  assert.equal((day.match(/class="sao-guess"/g) ?? []).length, 1);
  assert.match(day, /推定<\/span> 約-6,000/);
  assert.match(day, /274番台の推定グラフ/);
  assert.match(day, /275番台の差玉グラフ/);
  assert.match(day, /当り履歴（時刻・回転数・出玉）から計算/);
  const rack = saoRackHtml(sao, shop, 275, '2026-12-21', '12月21日', d => d);
  assert.ok(!rack.includes('推定</span>') && !rack.includes('当り履歴（時刻'));
  assert.match(saoRackHtml(sao, shop, 274, '2026-12-21', '12月21日', d => d), /-9,000〜-4,900/);
  assert.match(saoSection(sao, d => d), /推定<\/span> 約-/);
  // サイトが最大持ち玉を出さなくなっても（2027-02 の見込み）、推定の線と差玉は出る。
  const alone = parseSao(doc(row({...base, rack: 274, estimate, max_hold: undefined})));
  assert.equal(alone[shop]['2026-12-21'][0].hold, null);
  assert.match(saoRackHtml(alone, shop, 274, '2026-12-21', '12月21日', d => d), /274番台の推定グラフ/);
});

test('3店舗別のまとめ：店ごとに「この日」と「これまで」。足し合わせず、記録の無い店・日もそう書く', () => {
  const sao = parseSao(doc(row(), row({rack: 310, net: null}), row({day: '2026-12-22', net: {value: -4000, low: -4000, high: -4000}}),
    row({store: 'saiwaichou', day: '2026-12-22', net: {value: 7000, low: 7000, high: 7000}})));
  const html = saoDayHtml(sao, store, '2026-12-21', '12月21日', '12/21');
  const [p, s, n] = SAO_STORES.map(key => { const at = html.indexOf(`data-sao-store="${key}"`); return at < 0 ? null : html.slice(at, html.indexOf('</button>', at)).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' '); });
  assert.match(p, /aria-pressed="true".*P-STATION 12\/21 2台・初当り 1\/203\.0 約\+34,100 （1\/2台）.*これまで2日・初当り 1\/203\.0 約\+30,100/);
  assert.match(s, /aria-pressed="false".*幸町 12\/21の記録なし これまで1日・初当り 1\/203\.0 約\+7,000/);
  assert.equal(n, null);
  assert.match(html, /ベガス名掛丁<\/strong><span class="small">まだ記録がありません/);
});

test('トップのSAOの欄：3店舗のいちばん新しい日とこれまで。記録が1つも無ければ欄ごと出さない', () => {
  assert.equal(saoSection(parseSao(doc()), d => d), '');
  assert.equal(saoSection(null, d => d), '');
  const sao = parseSao(doc(row(), row({day: '2026-12-22', net: {value: 60280, low: 55420, high: 65140}}), row({day: '2026-12-22', rack: 310, net: {value: 60280, low: 1, high: 2}}),
    row({store: 'saiwaichou', net: {value: -27780, low: -27780, high: -27780}})));
  const cards = saoSection(sao, d => d.slice(5)).split('<article').slice(1).map(h => ['<article' + h, h.replace(/^[^>]*>/, '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()]);
  assert.deepEqual(cards.map(c => c[1]), [
    'P-STATION 12-22 約+12.1万 2台 初当り1/203.0 これまで2日 約+15.5万 詳細を見る ›',
    '幸町 12-21 約-27,800 1台 初当り1/203.0 これまで1日 約-27,800 詳細を見る ›',
    'ベガス名掛丁 — — まだ記録がありません 取り込み待ち']);
  assert.deepEqual(cards.map(c => / disabled>/.test(c[0])), [false, false, true]);
});

test('幸町：推定設定は通常時の回転と、その日の全部の初当りで計算する', () => {
  const meruhen = (change) => row({store: 'saiwaichou', machine: 'eSAO ファントム・バレットMJ6', starts: undefined, total_starts: 5200,
    first_hits: 14, chain_hits: 50, normal_starts: 2100, normal_hits: 10, ...change});
  const sao = parseSao(doc(meruhen(), meruhen({rack: 309, chain_hits: undefined}), meruhen({rack: 310, first_hits: 10})));
  const rack = saoRackHtml(sao, 'saiwaichou', 308, '2026-12-21', '12月21日', d => d);
  assert.match(rack, /<dt>総回転数<\/dt><dd class="num">5,200/);
  // 初当り14回は履歴（10回分）より多い → 総回転 5,200 − 連チャン50回 × 1.2 の概算で、14回とも使う。
  assert.match(rack, /1\/367\.1（通常時約5,140回転・14回。総回転数から電サポ中の分を引いた概算）/);
  assert.ok(rack.includes(`設定 <strong>${saoSetting(5140, 14).pair}`));
  // 履歴に全部そろっていれば、履歴の回転数の合計をそのまま使う。
  assert.match(saoRackHtml(sao, 'saiwaichou', 310, '2026-12-21', '12月21日', d => d), /1\/210\.0（通常時2,100回転・10回）/);
  assert.match(saoRackHtml(sao, 'saiwaichou', 309, '2026-12-21', '12月21日', d => d), /推定できません/);
  assert.match(saoDayHtml(sao, 'saiwaichou', '2026-12-21', '12月21日'), /初当り 38回・確率 —（15,600回転）/);
});
