// 共有カレンダーの台の記録を1日ずつ小さくしても、画面に出すものが変わらないこと（2026-12-25 利用者「メモリ処理も重くなって
// ないか確認してね。クオリティを落とさないように気をつけて」）。全日をまとめて作る今までの作り方（indexRecords）と、1日ずつ作って
// つなぐ新しい作り方（dayRacks・joinDayRacks）を同じ行に掛け、並び・重複・競合・値・画面の計算の結果を比べる。
import assert from 'node:assert/strict';
import test from 'node:test';
import * as d from '../../share_viewer/data.mjs';

let seed = 20261225;
const random = n => { seed = Math.imul(seed ^ seed >>> 15, 2246822519) + 1 >>> 0; return seed % n; };
const pick = list => list[random(list.length)];
const DAYS = Array.from({length: 45}, (_, i) => new Date(Date.UTC(2026, 9, 20 + i)).toISOString().slice(0, 10));
const LAST = DAYS.at(-1);

/** メルヘン1台分の生の行。差枚の出方・グラフの有無・異常値・形の違う値をまぜる。 */
function meruhen(store, day, rack) {
  const games = pick([0, 120, 480, 900, 3000, 5200, 7400]), hold = pick([null, 0, 800, 2376, 5400]);
  const raw = {store, day, rack, machine: machineOf(store, rack), games, bb: random(30), rb: random(25), max_hold: hold};
  if (random(4)) {
    const curve = Array.from({length: 12}, (_, i) => [i * 30, 185 - (i ? random(160) - 60 : 0) + random(10) / 10]);
    const ys = curve.map(p => p[1]), at = y => curve[ys.indexOf(y)][0];
    const graph = {baseline_x: 0, baseline_y: 185, peak_x: at(Math.min(...ys)), peak_y: Math.min(...ys), trough_x: at(Math.max(...ys)), trough_y: Math.max(...ys),
      end_x: 330, end_y: ys.at(-1), method: 'auto', width: 370};
    // 線を外した記録（Googleで計算した推定差枚つき）と、線のある記録の両方。
    raw.graph_measurement = random(3) ? {...graph, curve_remote: true, curve_index: rack, net_estimate: {value: random(6000) - 3000, needs_check: !random(5), max_hold: random(9) ? hold : 1, games}} : {...graph, curve};
  }
  if (!random(9)) raw.jo_net = random(5000) - 2500;
  if (!random(12)) Object.assign(raw, {rainbow: true, rainbow_at: `${day}T21:${String(10 + random(40))}:05.${String(random(1e6)).padStart(6, '0')}+09:00`});
  if (!random(60)) raw.games = 88888888;
  if (!random(70)) raw.graph_measurement = pick([null, 'x', [], {end_y: '120', baseline_y: '185'}, {baseline_y: 185}]);
  return raw;
}
const machineOf = (store, rack) => store === 'vegasnakakecho' && rack === 9 ? 'ﾊﾟﾁｽﾛ 特別' : rack < 6 ? `1台機種${rack}` : ['北斗の拳', 'マイジャグラーV', 'ﾓﾝｷｰﾀｰﾝⅤ'][rack % 3];
/** P-STATION 1台分の生の行。取得元ごとの推定差枚・取得の控え・貸玉の違いをまぜる。 */
function pscube(rate, day, rack) {
  const site = pick([undefined, 'site777', 'daidata', 'anaslo']);
  const raw = {store: 'c740601', rate, day, rack, machine: machineOf('p', rack), games: pick([0, 300, 2800, 6100]), bb: random(30), rb: random(25), my: pick([null, 0, 3100]),
    source_site: site, net_capture: {version: 1, rack, day, checked_at: `${day}T23:00:00+09:00`, reason: pick(['no_graph', null])}};
  if (!site) raw.net_medals = random(3) ? random(7000) - 3500 : null;
  else if (random(4)) raw.net_estimate = {value: (random(120) - 60) * 50, sure: !!random(4), method: {site777: pick(['site777-axis-pixels-v2', 'site777-axis-pixels-v1', '知らない方式']), daidata: 'daidata-graph-v1', anaslo: 'anaslo-graph-v1'}[site]};
  if (site === 'site777') raw.source_url = `https://m.site777.jp/f/D3300.do?mdc=${1000 + rack}&x=1`;
  return raw;
}
function documents() {
  const m = [], p = [];
  for (const day of DAYS) {
    const rows = [], stations = [];
    for (const [store, racks] of [['nagamachiminami', 24], ['saiwaichou', 20], ['vegasnakakecho', 12]]) if (random(12)) for (let i = 1; i <= racks; i++) if (random(25)) rows.push(meruhen(store, day, i));
    // 店の無い古い行（長町南）・出さない機種・知らない店・形の違う行。
    rows.push({day, rack: 90, machine: '古い行', games: 2000, bb: 5, rb: 5}, {store: 'saiwaichou', day, rack: 1279, machine: '聖闘士星矢 海皇覚醒', games: 0},
      {store: 'other', day, rack: 1, machine: 'X', games: 1}, {store: 'saiwaichou', day, rack: '3', machine: '番号が文字', games: 1}, {store: 'saiwaichou', day, rack: 5});
    for (const rate of ['20', '5', '2.5']) if (random(9)) for (let i = 1; i <= 14; i++) stations.push(pscube(rate, day, i));
    stations.push({...pscube('20', day, 77), machine: '沖ドキ！GOLD'}, {...pscube('20', day, 78), store: 'x'});
    // 同じ内容の重複・グラフの番号だけが違う競合・差枚の取得の控えだけが違う競合・同じ台番の機種違い。
    for (const list of [rows, stations]) for (let n = random(4); n > 0; n--) list.push(structuredClone(pick(list)));
    const g = rows.find(r => r.graph_measurement?.curve_index); if (g && !random(3)) rows.push({...g, graph_measurement: {...g.graph_measurement, curve_index: 999}});
    if (stations.length > 3 && !random(3)) stations.push({...stations[0], net_capture: {...stations[0].net_capture, reason: '別の理由'}});
    if (stations.length > 3 && !random(4)) stations.push({...stations[1], machine: '入れ替え後'});
    if (rows.length && !random(4)) rows.push({...rows[0], machine: '入れ替え後'});
    m.push([day, rows]); p.push([day, stations]);
  }
  return {m, p};
}
const {m, p} = documents(), flat = list => list.flatMap(([, rows]) => rows);
const before = () => d.indexRecords([...d.meruhenRecords({records: flat(m)}), ...d.pscubeRecords({format: 'pscube-viewer', records: flat(p)})]);
const after = (strings = new Map()) => d.joinDayRacks([...m.map(([, rows]) => d.dayRacks('meruhen', rows, strings)), ...p.map(([, rows]) => d.dayRacks('pscube', rows, strings))]);
/** 比べる形：画面で使わない項目（net_capture と、グラフの3つの高さ以外）を両方から外す。Map・Set は並びごと比べる。 */
const shape = value => JSON.parse(JSON.stringify(value, (key, v) => key === 'net_capture' ? undefined
  : key === 'graph' && v && typeof v === 'object' ? {baseline_y: v.baseline_y, peak_y: v.peak_y, end_y: v.end_y}
    : v instanceof Map ? {map: [...v]} : v instanceof Set ? {set: [...v]} : typeof v === 'number' && !Number.isFinite(v) ? String(v) : v) ?? 'null');

test('1日ずつ作ってつないだ記録は、全日をまとめて作った記録と、並び・重複・競合・値が同じ', () => {
  const x = before(), y = after();
  assert.ok(x.size > 200 && x.issues.some(i => i.kind === 'conflict') && x.issues.some(i => i.kind === 'duplicate'), '重複・競合のある試験データ');
  assert.deepEqual([...y.keys()], [...x.keys()], '店・日の並び');
  assert.deepEqual(y.issues, x.issues, '重複・競合（並びも）');
  for (const [key, list] of x) assert.deepEqual(shape(y.get(key)), shape(list), key);
  // 古いスクリプトの全文（日が混ざっていることがある）は、1つにまとめて渡しても同じ。
  const mixed = [...flat(m)].reverse();
  const whole = d.joinDayRacks([d.dayRacks('meruhen', mixed)]), old = d.indexRecords(d.meruhenRecords({records: mixed}));
  assert.deepEqual([...whole.keys()], [...old.keys()]); assert.deepEqual(whole.issues, old.issues);
  for (const [key, list] of old) assert.deepEqual(shape(whole.get(key)), shape(list), key);
});

test('meruhenRecords・pscubeRecords に項目を足したら、小さな記録にも入れ忘れない', () => {
  const dropped = {meruhen: [], pscube: ['net_capture']};
  for (const [site, full] of [['meruhen', d.meruhenRecords({records: flat(m)})], ['pscube', d.pscubeRecords({format: 'pscube-viewer', records: flat(p)})]]) {
    const slim = [...d.dayRacks(site, site === 'pscube' ? flat(p) : flat(m)).racks.values()].flat();
    const keys = new Set(full.flatMap(r => Object.keys(r)));
    assert.deepEqual([...new Set(slim.flatMap(r => Object.keys(r)))].sort(), [...keys].filter(k => !dropped[site].includes(k)).sort(),
      `${site}：持たないと決めた項目（${dropped[site].join('・') || 'なし'}）以外は全部入れる`);
  }
});

test('画面の計算は、どれも同じ結果になる', () => {
  const x = before(), y = after(), stores = ['nagamachiminami', 'saiwaichou', 'vegasnakakecho', 'pscube:c740601:20', 'pscube:c740601:5', 'pscube:c740601:2.5'];
  const summaries = new Map([[`saiwaichou|${DAYS[0]}`, {racks: 20, judged: 18, won: 7}]]);
  const events = d.mergeEvents(DAYS.filter((_, i) => i % 6 === 0).flatMap(day => [{store: 'saiwaichou', day, name: '周年'}, {store: 'c740601', rate: 20, day, name: '新台入替'}]));
  const same = (label, work) => assert.deepEqual(shape(work(y)), shape(work(x)), label);
  for (const store of stores) {
    const racks = [...new Set(d.storeDays(x, store).flatMap(day => x.get(`${store}|${day}`).map(r => r.rack)))].slice(0, 12);
    const machines = [...new Set(d.storeDays(x, store).flatMap(day => x.get(`${store}|${day}`).map(r => r.machine)))];
    same(`${store} 日の並び`, b => [d.storeDays(b, store), d.lineupDay(b, store), d.storeHasRainbow(b, store), d.winRateYears(b, summaries, store)]);
    same(`${store} 月・年`, b => [d.yearWinRates(b, summaries, store, 2026), d.periodWinRate(b, summaries, store, DAYS)]);
    for (const day of DAYS) {
      const key = `${store}|${day}`;
      same(`${key} 1日`, b => { const rows = b.get(key) ?? []; return [d.dayNet(rows), d.calendarDay(rows, summaries.get(key)), d.netBreakdown(rows), d.netEstimateNote(rows), d.lowGamesNote(rows), d.dayOutcomesKnown(rows), rows.map(d.rackWon), rows.map(d.dayWon(rows)),
        rows.length ? [d.daySummary(rows), d.machinePickups(rows), d.gamesTop(rows), d.dayShareText({store, day, racks: rows}), d.nonVarietyRacks(rows, store), Object.keys(d.ALL_RACKS_SORTS).map(sort => d.allRacksOrder(rows, sort))] : null]; });
      same(`${key} まとめ`, b => [d.storeDayComment(b, store, day, events.get(key)?.name ?? null), d.idleVarietyRacks(b, store, day), d.varietyRainbowRows(b, store, day), d.varietyWeek(b, store, day), d.varietyRecordRows(b, [], store, day, LAST)]);
      if (d.hasSuffixSummary(store)) same(`${key} 末尾`, b => [1, 7, 30].map(n => d.suffixReport(b, store, day, n)));
    }
    for (const rack of racks) same(`${store} ${rack}番`, b => [d.rackRecentHistory(b, events, store, rack, LAST), d.rackDayHistory(b, events, store, rack, d.storeDays(b, store)), d.lastRainbowDay(b, store, rack, LAST), d.rackDays(b, store, rack, d.windowDays(LAST))]);
    for (const machine of machines) same(`${store} ${machine}`, b => d.machineDayHistory(b, events, store, machine, d.storeDays(b, store)));
    for (const query of ['', '北斗', '7', 'ﾓﾝｷｰ']) same(`${store} 検索「${query}」`, b => d.searchStoreEntities(b, store, d.storeDays(b, store), query));
    same(`${store} イベント比較`, b => d.eventComparison(events, b, store, DAYS[30]));
  }
  same('店の比較', b => d.latestStoreComparison(b, summaries, events, stores));
  // メルヘンの採点（70点の印）は、比較相手の全日を使う。
  const scores = b => { const rows = [...b].filter(([key]) => key.startsWith('saiwaichou|')).flatMap(([, list]) => list); return rows.map(r => d.meruhenScore(r, rows)); };
  same('採点', scores);
  assert.ok(scores(x).some(s => s.total != null && !s.provisional), '採点の出る台がある');
});

test('同じ日を使い回して🌈を付け直すとき、共有から消えた印は読んだときの値に戻る', () => {
  const store = 'saiwaichou', day = DAYS[3], rows = [1, 2, 3].map(rack => ({store, day, rack, machine: 'M', games: 1000, bb: 1, rb: 1,
    ...(rack === 3 ? {rainbow: true, rainbow_at: '2026-10-23T10:00:00.000001+09:00'} : {})}));
  const part = d.dayRacks('meruhen', rows), kept = new Map(), look = b => b.get(`${store}|${day}`).map(r => [r.rack, r.rainbow, r.rainbowAt]);
  const mark = (rack, on, at) => ({store, day, rack, on, updated_at: `2026-10-23T${at}:00.000000+09:00`});
  const first = d.joinDayRacks([part]), original = look(first);
  assert.equal(d.applyRainbowMarks(first, [mark(1, true, '11:00'), mark(3, false, '12:00')], kept), 2);
  assert.deepEqual(look(first).map(r => r[1]), [true, false, false]);
  // 次の更新：日は変わっていないので同じ記録を使う。印は1番の分が消え、2番に付いた。
  d.restoreRainbows(kept);
  const second = d.joinDayRacks([part]);
  assert.deepEqual(look(second), original, '戻すと読んだときの値');
  d.applyRainbowMarks(second, [mark(2, true, '13:00')], kept);
  const fresh = d.joinDayRacks([d.dayRacks('meruhen', rows)]); d.applyRainbowMarks(fresh, [mark(2, true, '13:00')]);
  assert.deepEqual(look(second), look(fresh), '読み直して付けたときと同じ');
  // 画面で2回付け外ししても、控えるのは最初の値だけ。
  const r = second.get(`${store}|${day}`)[0];
  d.keepRainbow(kept, r); r.rainbow = true; r.rainbowAt = 'a'; d.keepRainbow(kept, r); r.rainbow = false; r.rainbowAt = 'b';
  d.restoreRainbows(kept);
  assert.deepEqual([look(second), kept.size], [original, 0]);
});
