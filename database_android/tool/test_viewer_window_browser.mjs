// Build viewer_main.dart and stage_viewer.py before this browser test.
// 段階B7（VIEWER_DAY_STORE.md、2026-12-17 利用者「日付ごとに分けて段階的に読み込む」「はい」）：メルヘン版の閲覧ページが、
// 本体と日別キャッシュが一致したら日別読み込みに入り、次に開いたときから直近の日だけを読んで開くことを実ビルドで確かめる。
// ・初めての更新：本体を書き、B0が一致し、外枠（window_meta）を控える。
// ・次に開く：直近62日 → 92日 → 窓より前の索引（と差枚表）の順に日別キャッシュを読む。本体は読まない・書かない。
// ・その次の更新：新しい日だけを取りに行き、外枠だけを書く（本体は変えない）。B0〜B6の照合は動かさない。
// ・本体を書くと日別読み込みをやめる（外枠を消す）。外枠の保存は版が合うときだけ。
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = process.env.VIEWER_WEB_ROOT || fileURLToPath(new URL('../build/web/', import.meta.url));
const types = {'.js': 'text/javascript', '.mjs': 'text/javascript', '.html': 'text/html; charset=utf-8', '.json': 'application/json', '.wasm': 'application/wasm', '.css': 'text/css', '.png': 'image/png'};
const server = http.createServer(async (req, res) => {
  const pathname = new URL(req.url, 'http://x').pathname;
  if (pathname === '/setup') { res.setHeader('content-type', 'text/html'); res.end('<!doctype html><body>s</body>'); return; }
  const name = decodeURIComponent(pathname).replace(/^\/database-viewer\//, '');
  const file = path.resolve(root, name || 'index.html');
  if (!file.startsWith(path.resolve(root))) { res.writeHead(403).end(); return; }
  try { res.setHeader('content-type', types[path.extname(file)] || 'application/octet-stream'); res.end(await fs.readFile(file)); }
  catch { res.writeHead(404).end(); }
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const origin = `http://127.0.0.1:${server.address().port}`;
const id = 'AKfycbWINDOW' + 'x'.repeat(40), url = `https://script.google.com/macros/s/${id}/exec`;
const hash = text => createHash('sha256').update(text).digest('hex');
const shift = (day, n) => { const d = new Date(day + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
const DAYS = 120, FIRST = '2026-08-19', LATEST = shift(FIRST, DAYS - 1);
const E1 = '2026-12-16T23:50:00+09:00', E2 = '2026-12-17T23:50:00+09:00';
const rows = day => Array.from({length: 4}, (_, i) => ({
  store: i % 2 ? 'saiwaichou' : 'nagamachiminami', day, machine: i < 2 ? 'ジャグラー' : 'ハナハナ', rack: 100 + i,
  games: 2000 + (day.charCodeAt(9) * 37 + i * 101) % 3000, bb: 3 + i, rb: 1 + (i % 2), jo_net: (day.charCodeAt(8) * 53 + i * 211) % 2000 - 1000,
}));
const header = exported => ({format: 'database-backup', version: 1, source: 'pc-viewer', exported_at: exported, date_events: [], machines: []});
function manifest(days, exported) {
  const parts = days.map(day => { const text = JSON.stringify(rows(day)); return {hash: hash(text), day, count: 4, bytes: Buffer.byteLength(text), text}; });
  const listing = parts.map(({hash, day, count, bytes}) => ({hash, day, count, bytes}));
  return {manifest: {format: 'database-viewer-parts', version: 2, site: 'meruhen', revision: hash(JSON.stringify(listing) + exported),
    header: header(exported), parts: listing, days, count: listing.reduce((a, p) => a + p.count, 0)},
  texts: Object.fromEntries(parts.map(p => [p.hash, p.text]))};
}
const allDays = Array.from({length: DAYS}, (_, i) => shift(FIRST, i));
let remote = manifest(allDays, E1);

const browser = await chromium.launch({headless: true, args: ['--no-sandbox']});
const context = await browser.newContext({viewport: {width: 393, height: 852}});
const requested = [];
await context.route('https://script.google.com/**', route => {
  const u = new URL(route.request().url()), headers = {'access-control-allow-origin': '*'};
  const json = value => route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(value)});
  if (u.searchParams.has('check')) return json({format: 'drive-check', version: 'parts:' + remote.manifest.revision, parts: remote.manifest});
  if (u.searchParams.has('parts')) {
    const hashes = u.searchParams.get('parts').split(',');
    requested.push(...hashes);
    return json({format: 'database-viewer-parts', revision: remote.manifest.revision, parts: hashes.map(h => ({hash: h, text: remote.texts[h]}))});
  }
  if (u.searchParams.has('file')) return json({error: '共有ファイルはありません'});
  throw new Error('想定外の通信：' + u);
});
// 橋渡しの readDays・load を数える（Flutter が呼ぶ前に差し込む）。
await context.addInitScript(() => {
  window.__reads = []; window.__loads = 0;
  Object.defineProperty(window, 'databaseViewer', {configurable: true, get() { return undefined; }, set(v) {
    const readDays = v.readDays, load = v.load;
    v.readDays = (from, to, onDay) => { window.__reads.push([from ?? null, to ?? null]); return readDays.call(v, from, to, onDay); };
    v.load = (...args) => { window.__loads++; return load.apply(v, args); };
    Object.defineProperty(window, 'databaseViewer', {configurable: true, writable: true, value: v});
  }});
});
const page = await context.newPage(), errors = [];
page.on('pageerror', e => errors.push(e.message));
const kv = () => page.evaluate(async () => {
  const db = await new Promise((res, rej) => { const q = indexedDB.open('database-viewer', 1); q.onupgradeneeded = () => q.result.createObjectStore('kv'); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
  const out = {};
  await new Promise((res, rej) => {
    const tx = db.transaction('kv'), store = tx.objectStore('kv');
    for (const k of ['data', 'data_rev', 'window_meta', 'window_meta_rev']) { const q = store.get(k); q.onsuccess = () => { out[k] = q.result ?? null; }; }
    tx.oncomplete = res; tx.onerror = () => rej(tx.error);
  });
  db.close();
  return out;
});
const diag = () => page.evaluate(() => { try { return JSON.parse(localStorage.getItem('database-viewer-diag')); } catch { return null; } });
const waitFor = async (what, test, tries = 240) => {
  for (let i = 0; i < tries; i++) { const v = await test(); if (v) return v; await page.waitForTimeout(250); }
  throw new Error('待っても終わらない：' + what);
};
const openViewer = async () => {
  await page.goto(origin + '/database-viewer/');
  await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
};

// 1. 初めての更新：本体を書き、B0が一致したら外枠を控える。
await page.goto(origin + '/setup');
await page.evaluate(url => localStorage.setItem('database-viewer-remote', url), url);
await openViewer();
await waitFor('照合と日別読み込みへの切り替え', async () => {
  const log = await diag();
  return log?.check?.status === 'match' && !log.running && (await kv()).window_meta;
});
const first = await kv();
assert.ok(first.data && first.data_rev, '本体を書いた');
const meta1 = JSON.parse(first.window_meta);
assert.deepEqual(meta1.records, [], '外枠は記録を持たない');
assert.equal(meta1.header.exported_at, E1);
assert.equal(meta1.file, 'Googleドライブ（自動）');
assert.equal(JSON.parse(first.data).records.length, DAYS * 4);
const checks1 = (await diag()).phases.check.count;
assert.deepEqual(errors, []);

// 2. 次に開く：日別キャッシュの直近62日 → 92日 → 窓より前の索引。本体は読まない。
await openViewer();
await waitFor('索引の読み込み', () => page.evaluate(() => window.__reads.length >= 3));
await page.waitForTimeout(1500);
const reads = await page.evaluate(() => window.__reads);
const from62 = shift(LATEST, -61), from92 = shift(LATEST, -91);
assert.deepEqual(reads[0], [from62, null], JSON.stringify(reads));
assert.deepEqual(reads[1], [from92, shift(from62, -1)], '読み足しは足りない古い日だけ：' + JSON.stringify(reads));
assert.equal(reads[2][0], null);
assert.ok(reads[2][1] === null || reads[2][1] === shift(from92, -1), JSON.stringify(reads));
assert.equal(reads.length, 3, '全期間の画面を開くまで、ほかに読まない：' + JSON.stringify(reads));
assert.equal(await page.evaluate(() => window.__loads), 0, '本体を読まない');
assert.deepEqual(await kv(), first, '開いただけでは何も書かない');
assert.deepEqual(errors, []);

// 3. その次の更新：新しい日（12/17）だけを取りに行き、外枠だけを書く。本体は変えない。照合（B0）も動かさない。
// 外枠のイベント：記録より前の日の時刻の無いイベントは残し、期間内の時刻の無いイベント（Driveに無い）は消える（本体と同じ規則）。
await page.evaluate(async ({before, inside}) => {
  const db = await new Promise((res, rej) => { const q = indexedDB.open('database-viewer', 1); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
  await new Promise((res, rej) => {
    const tx = db.transaction('kv', 'readwrite'), store = tx.objectStore('kv'), q = store.get('window_meta');
    q.onsuccess = () => { const meta = JSON.parse(q.result); meta.date_events = [{store: 'saiwaichou', day: before, name: '前の日'}, {store: 'saiwaichou', day: inside, name: '期間内'}]; store.put(JSON.stringify(meta), 'window_meta'); };
    tx.oncomplete = res; tx.onerror = () => rej(tx.error);
  });
  db.close();
}, {before: shift(FIRST, -3), inside: allDays[10]});
const NEW_DAY = shift(LATEST, 1);
remote = manifest([...allDays, NEW_DAY], E2);
requested.length = 0;
await openViewer();
const after = await waitFor('外枠の更新', async () => {
  const now = await kv();
  return now.window_meta && JSON.parse(now.window_meta).header?.exported_at === E2 ? now : null;
});
await waitFor('更新の終わり', async () => !(await diag())?.running);
assert.equal(after.data, first.data, '本体は書かない');
assert.equal(after.data_rev, first.data_rev);
assert.notEqual(after.window_meta_rev, first.window_meta_rev);
const meta2 = JSON.parse(after.window_meta);
assert.deepEqual(meta2.records, []);
assert.equal(meta2.history_days.length, DAYS + 1);
assert.equal(meta2.history_days.at(-1), NEW_DAY);
assert.deepEqual(requested, [remote.manifest.parts.at(-1).hash], '新しい日の部品だけを取りに行く');
assert.deepEqual(meta2.date_events.map(e => e.name), ['前の日'], JSON.stringify(meta2.date_events));
assert.equal((await diag()).phases.check.count, checks1, '日別読み込みの間はB0の照合をしない');
assert.equal(await page.evaluate(() => window.__loads), 0, '更新でも本体を読まない');
const days = JSON.parse(await page.evaluate(() => window.databaseViewer.windowDays()));
assert.equal(days.length, DAYS + 1);
const report = JSON.parse(await page.evaluate(() => window.databaseViewer.storageReport()));
assert.ok(report.some(l => l.startsWith('本体の保存先：メルヘンの本体あり・日別読み込み（')), report.join('\n'));
assert.deepEqual(errors, []);

// 4. 外枠の保存は版が合うときだけ。本体を書くと日別読み込みをやめる。
assert.deepEqual(JSON.parse(await page.evaluate(() => window.databaseViewer.saveWindowMetaIf('{"records":[]}', 'old-rev'))), {conflict: true});
assert.equal((await kv()).window_meta, after.window_meta);
await page.evaluate(text => window.databaseViewer.save(text, true), first.data);
const left = await kv();
assert.equal(left.window_meta, null, '本体を書いたら外枠を消す');
assert.equal(left.window_meta_rev, null);
assert.equal(await page.evaluate(() => window.databaseViewer.windowMeta()), null);
assert.ok(!JSON.parse(await page.evaluate(() => window.databaseViewer.storageReport())).some(l => l.includes('日別読み込み（')));
// 本体の版が違えば日別読み込みに入らない。
assert.equal(await page.evaluate(() => window.databaseViewer.enterWindow('not-the-rev')), null);
assert.equal((await kv()).window_meta, null);
const rev = (await kv()).data_rev;
assert.equal(typeof await page.evaluate(r => window.databaseViewer.enterWindow(r), rev), 'string');
assert.deepEqual(JSON.parse((await kv()).window_meta).records, []);
assert.deepEqual(errors, []);

await browser.close(); server.close();
console.log('PASS: 段階B7の日別読み込み（一致したら入る・直近62→92日で開く・本体を読まない・更新は新しい日だけで外枠を書く・本体を書くとやめる）');
