// 共有カレンダーが記録を読むときのメモリ（2026-12-25 利用者「メモリ処理も重くなってないか確認してね。クオリティを落とさないように
// 気をつけて」）。以前は2店の全日ぶんの本文と行を同時に持ってから画面用の記録に直していて、使い続けるのは約47MBなのに、読む間だけ
// 描画プロセスが約560MB（開くとき）〜1,000MB（更新・初回）まで増えていた（合成15.3万件）。iPhoneでは落ちて読み直しになりうる。
// 本物のブラウザと本物の端末保存（IndexedDB）で、次を確かめる。
//  ・読む間に持つ元の行は数日ぶんだけ。読み終えたあとに1件あたり持つ量も小さい。
//  ・「最新を読む」で読むのは、変わった日だけ。
//  ・表示は、端末を空にして読み直したときと同じ（変わった日・増えた日・共有から消えた🌈・ほかのタブの更新・通信が切れた後の続き）。
// Googleは偽物（route）で、外へは出ない。
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = path.resolve(process.env.SHARE_WEB_ROOT || fileURLToPath(new URL('../../share_viewer', import.meta.url)));
const ID = 'AKfycbTEST' + 'x'.repeat(40), DAYS = 50, LOTS = [['saiwaichou', 200], ['nagamachiminami', 100]], PER_DAY = 400;
const day = i => new Date(Date.UTC(2026, 10, 1 + i)).toISOString().slice(0, 10), sha = text => createHash('sha256').update(text).digest('hex');

// ---- 架空の記録と、日別の部品で返す偽のGoogle ----
const net = (rack, i, extra) => (rack * 37 + i * 113 + extra) % 5000 - 2400;
const meruhen = (store, i, rack, extra = 0) => ({store, kind_code: 'S1', day: day(i), machine: `スマスロ試験機種${rack % 40}の長い名前`, rack, games: 1500 + (rack * 91 + i * 57) % 6000, bb: 12, rb: 9, max_hold: 2400,
  captured_at: `${day(i)}T23:10:05+09:00`, record_updated_at: `${day(i)}T14:10:05.000Z`,
  graph_measurement: {baseline_x: 12.5, baseline_y: 160.5, peak_x: 80.25, peak_y: 90.5, trough_x: 40.75, trough_y: 190.25, end_x: 301.5, end_y: 150.25 + rack % 20, method: 'browser-four-point-auto', curve_remote: true,
    curve_index: rack, net_estimate: {value: net(rack, i, extra), needs_check: false, max_hold: 2400, games: 1500 + (rack * 91 + i * 57) % 6000}}});
const pscube = (i, rack, extra = 0) => ({store: 'c740601', rate: '20', kind: 'S', machine: `P機種${rack % 30}`, rack, day: day(i), bb: 10, rb: 8, games: 2000 + (rack * 77 + i * 31) % 5000, my: 900, net_medals: net(rack, i, extra),
  net_capture: {status: 'captured', at: `${day(i)}T22:50:00+09:00`}, observed_at: `${day(i)}T22:50:00+09:00`, graph: {kind: 'daily', zero_y: 150, points: Array.from({length: 12}, (_, k) => [k * 24, 100 + (rack * k) % 90])}});
/** 版 n のGoogleの中身。1：50日。2：30日目の値が変わり、51日目が増え、共有の🌈が1つ消えて別の台に付く。3：さらに10日目が変わる。 */
function google(n, days = DAYS) {
  const list = Array.from({length: days + (n > 1 ? 1 : 0)}, (_, i) => i), extra = i => (n > 1 && i === 29 ? 700 : 0) + (n > 2 && i === 9 ? 900 : 0), texts = new Map(), sites = {};
  for (const site of ['meruhen', 'pscube']) {
    const parts = list.map(i => {
      const rows = site === 'pscube' ? Array.from({length: 100}, (_, r) => pscube(i, r + 1, extra(i))) : LOTS.flatMap(([store, racks]) => Array.from({length: racks}, (_, r) => meruhen(store, i, r + 1, extra(i))));
      const text = JSON.stringify(rows), hash = sha(text); texts.set(hash, text);
      return {day: day(i), hash, count: rows.length, bytes: Buffer.byteLength(text)};
    });
    sites[site] = {format: 'database-viewer-parts', version: 2, site, count: parts.reduce((s, p) => s + p.count, 0), parts, days: list.map(day), revision: sha(JSON.stringify([n, parts])),
      header: {format: site === 'pscube' ? 'pscube-viewer' : 'database-backup', version: 1, exported_at: `2026-12-2${n}T01:00:00.000Z`, date_events: [{store: 'saiwaichou', day: day(5), name: `取材${n}`}]}};
  }
  // 4日目の差枚が多い2台（日の画面の上位に出る）に付ける。
  const mark = (rack, i) => ({store: 'saiwaichou', day: day(i), rack, on: true, updated_at: '2026-12-20T01:00:00.000Z'});
  return {n, texts, sites, marks: n > 1 ? [mark(124, 3)] : [mark(125, 3), mark(124, 3)], asked: [], left: Infinity};
}

const server = http.createServer(async (req, res) => {
  try {
    const name = new URL(req.url, 'http://x').pathname, local = path.resolve(root, '.' + (name === '/' ? '/index.html' : name));
    if (!local.startsWith(root + path.sep)) { res.writeHead(403).end(); return; }
    res.setHeader('content-type', local.endsWith('.mjs') ? 'text/javascript' : local.endsWith('.json') ? 'application/json' : 'text/html;charset=utf-8');
    res.end(await fs.readFile(local));
  } catch { res.writeHead(404).end(); }
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined, args: ['--no-sandbox', '--js-flags=--expose-gc', '--enable-precise-memory-info']});

/** 1台の端末。g は返すGoogleの中身（途中で差し替えられる）。 */
async function phone(g) {
  const context = await browser.newContext({viewport: {width: 393, height: 852}, serviceWorkers: 'block', timezoneId: 'Asia/Tokyo'}), device = {g, context, errors: []};
  await context.route('https://script.google.com/**', route => {
    const q = new URL(route.request().url()).searchParams, file = q.get('file'), m = device.g.sites[file ?? 'meruhen'];
    const json = body => route.fulfill({json: body, headers: {'access-control-allow-origin': '*'}});
    if (file === 'rainbow') return json({format: 'database-rainbow', version: 1, marks: device.g.marks});
    if (!m) return json({error: 'この試験では返しません。'});
    if (q.has('check')) return json({format: 'drive-check', version: m.revision, parts: m});
    if (!q.has('parts')) return json({error: '全文は返しません。'});
    if (device.g.left-- <= 0) return route.abort(); // 決めた回数のあとは、つながらないまま
    device.g.asked.push(...q.get('parts').split(','));
    return json({format: 'database-viewer-parts', revision: m.revision, parts: q.get('parts').split(',').map(hash => ({hash, text: device.g.texts.get(hash)}))});
  });
  await context.route('**/character_birthdays.json*', r => r.fulfill({json: {entries: []}}));
  // 解析した日ごとの行に弱い印を付け、照合のたびに掃除して、まだ持たれている日数と、掃除しても残る量の最大を控える。
  await context.addInitScript(() => {
    const look = window.__look = {rows: [], most: 0, peak: 0, parsed: [], read: [], checks: 0};
    window.__reset = () => { gc(); Object.assign(look, {rows: [], most: 0, peak: 0, parsed: [], read: [], checks: 0}); };
    const parse = JSON.parse, digest = SubtleCrypto.prototype.digest, get = IDBObjectStore.prototype.get;
    JSON.parse = function (...args) {
      const v = parse.apply(this, args);
      if (Array.isArray(v) && v[0]?.day && v[0].rack) { look.rows.push(new WeakRef(v[0])); look.parsed.push(v[0].day); }
      return v;
    };
    SubtleCrypto.prototype.digest = function (...args) {
      if (++look.checks % 3 === 0) { gc(); look.most = Math.max(look.most, look.rows.filter(w => w.deref()).length); look.peak = Math.max(look.peak, performance.memory.usedJSHeapSize); }
      return digest.apply(this, args);
    };
    IDBObjectStore.prototype.get = function (key) {
      const request = get.call(this, key);
      if (this.name === 'history-days') request.addEventListener('success', () => { if (request.result) look.read.push(String(key).replace(/^.*\|(meruhen|pscube)\|/, '$1 ')); });
      return request;
    };
  });
  const ready = async page => { await page.waitForFunction(() => document.querySelector('.grid') && !document.querySelector('#reload')?.disabled, null, {timeout: 60000}); return page; };
  device.open = async (wait = true) => { const page = await context.newPage(); page.on('pageerror', e => device.errors.push(e.message)); await page.goto(`http://127.0.0.1:${server.address().port}/#s=${ID}`); return wait ? ready(page) : page; };
  device.update = async page => { await page.evaluate(() => { document.querySelector('#reload').click(); }); await ready(page); };
  return device;
}
/** 読む間のようす：同時に持っていた日数・残る量の最大・読み終えて残る量（バイト）・行に直した日・端末から読んだ日・照合の回数。 */
const watch = page => page.evaluate(() => { gc(); gc(); const l = window.__look; return {most: l.most, peak: l.peak, rest: performance.memory.usedJSHeapSize, parsed: l.parsed.sort(), read: l.read.sort(), checks: l.checks}; });
/** 画面に出ているものの全部：店ごとの見出し・カレンダー（2か月分）と、日の画面（4日目・10日目・30日目・最後の日）。 */
async function look(page) {
  const out = {};
  for (const store of await page.$$eval('[data-store]', list => list.map(b => b.dataset.store))) {
    await page.evaluate(s => document.querySelector(`[data-store="${s}"]`).click(), store);
    for (const move of ['0', '-1']) {
      await page.evaluate(m => { const b = document.querySelector(`[data-month="${m}"]`); if (!b.disabled) b.click(); }, move);
      out[`${store} ${await page.textContent('.headline')}`] = await page.$eval('#app', e => [...e.querySelectorAll('.hero, .grid')].map(x => x.innerHTML).join('\n').replace(/(読み込み|確認)[^<]*\d+:\d+[^<]*/g, ''));
      for (const d of [day(3), day(9), day(29), day(49), day(50)]) if (await page.$(`[data-open="${d}"]`)) {
        await page.evaluate(x => document.querySelector(`[data-open="${x}"]`).click(), d);
        out[`${store} ${d}`] = await page.$eval('.sheet-backdrop', e => e.innerHTML);
        await page.evaluate(() => document.querySelector('.sheet-backdrop [data-close]').click());
        await page.waitForFunction(() => !document.querySelector('.sheet-backdrop'));
      }
    }
  }
  return out;
}
/** 画面の中身を比べる。違ったら、はじめに違う所の前後だけを出す。 */
const same = (a, b, label) => {
  assert.deepEqual(Object.keys(a), Object.keys(b), label);
  for (const key of Object.keys(b)) if (a[key] !== b[key]) {
    let i = 0; while (a[key][i] === b[key][i]) i++;
    assert.fail(`${label}：${key} が違う\n  いま：…${a[key].slice(Math.max(0, i - 60), i + 120)}…\n  正解：…${b[key].slice(Math.max(0, i - 60), i + 120)}…`);
  }
};

try {
  const failures = [], check = (ok, text) => { console.log(`${ok ? '○' : '×'} ${text}`); if (!ok) failures.push(text); }, mb = x => (x / 1048576).toFixed(1) + 'MB';
  // 比べる相手：記録が2日だけの端末（ページそのものの大きさ）と、端末を空にして読んだ版2・版3の画面。
  const small = await phone(google(1, 2)), base = (await watch(await small.open())).rest; await small.context.close();
  const fresh = {}; for (const n of [2, 3]) { const d = await phone(google(n)); fresh[n] = await look(await d.open()); assert.deepEqual(d.errors, []); await d.context.close(); }
  const a = await phone(google(1)), records = DAYS * PER_DAY, all = ['meruhen', 'pscube'].flatMap(site => Array.from({length: DAYS}, (_, i) => `${site} ${day(i)}`));

  // 1回目（端末は空）と、開き直し（端末の全日を読む）。
  let page = await a.open();
  for (const label of ['初めて読むとき', '開き直すとき']) {
    if (label === '開き直すとき') { await page.close(); page = await a.open(); }
    const w = await watch(page), one = (w.rest - base) / (records - 2 * PER_DAY);
    check(w.most <= 12, `${label}：同時に持つ元の行は${w.most}日ぶん（全部で${DAYS * 2}日）`);
    check(w.peak - w.rest < 12 * 1048576, `${label}：読む間に増える分 ${mb(w.peak - w.rest)}（残りは${mb(w.rest)}）`);
    check(one < 170, `${label}：読み終えて持つ量は1件あたり${Math.round(one)}バイト`);
    if (label === '開き直すとき') check(JSON.stringify(w.read) === JSON.stringify(all), `${label}：端末の本文は各日を1回だけ読む（${w.read.length}回）`);
  }
  // 「最新を読む」：1日が変わり、1日増え、共有の🌈が1つ消えた。
  const before = await look(page); a.g = google(2); await page.evaluate(() => window.__reset()); await a.update(page);
  let w = await watch(page);
  check(w.parsed.length <= 4 && w.read.length <= 2, `最新を読む：行に直すのは${w.parsed.length}日ぶん、端末から読むのは${w.read.length}日ぶん（変わったのは2店で4日ぶん）`);
  assert.equal(a.g.asked.length, 4, 'Googleから取るのも変わった分だけ');
  const after = await look(page); same(after, fresh[2], '最新を読んだあとの画面は、端末を空にして読んだときと同じ');
  assert.notEqual(after[`saiwaichou ${day(29)}`], before[`saiwaichou ${day(29)}`], '変わった日の画面が変わっている');
  const marked = x => (x[`saiwaichou ${day(3)}`].match(/🌈/g) ?? []).length;
  assert.ok(marked(after) < marked(before) && marked(after) > 0, `共有から消えた🌈は消え、残る🌈は残る（${marked(before)}→${marked(after)}）`);

  // ほかのタブが先に版3で保存したあとで、このタブも更新する。
  a.g = google(3); const other = await a.open(); await a.update(other); same(await look(other), fresh[3], 'ほかのタブの画面'); a.g.asked.length = 0;
  await a.update(page); same(await look(page), fresh[3], 'ほかのタブが先に保存したあとの更新');
  assert.equal(a.g.asked.length, 0, 'ほかのタブが保存した分は、Googleから取り直さない');
  assert.ok(!(await page.textContent('#app')).includes('更新に失敗'), '失敗の知らせは出ない');
  assert.deepEqual(a.errors, []); await a.context.close();

  // 初めて読む途中で通信が切れた端末。途中までの分は出さず、次は続きから読み、画面は同じになる。
  const b = await phone(google(3)); b.g.left = 6;
  // 通信のやり直しの待ち（1.5秒と4秒）だけを縮める。やり直す回数は本番と同じ。
  await b.context.addInitScript(() => { const wait = window.setTimeout; window.setTimeout = (f, ms, ...rest) => wait(f, ms === 1500 || ms === 4000 ? 50 : ms, ...rest); });
  const cut = await b.open(false); await cut.waitForFunction(() => document.body.textContent.includes('読み込めませんでした'), null, {timeout: 60000});
  const got = b.g.asked.length; assert.equal(await cut.$('.grid'), null, '途中までの分は出さない'); await cut.close();
  b.g.left = Infinity; const next = await b.open();
  assert.deepEqual([got, b.g.asked.length, new Set(b.g.asked).size], [48, 102, 102], '読み終えた48部品は取り直さない（全部で102部品）');
  same(await look(next), fresh[3], '続きから読んだ画面'); assert.deepEqual(b.errors, []); await b.context.close();
  assert.deepEqual(failures, []);
  console.log('PASS: 共有カレンダーは1日ずつ読み、画面は変わらない');
} finally { await browser.close(); await new Promise(r => server.close(r)); }
