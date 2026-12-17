// Build viewer_main.dart and stage_viewer.py before this browser test.
// 段階B1（VIEWER_DAY_STORE.md、2026-11-18）：メルヘン版の閲覧ページが、Googleドライブの更新で本体を保存し直したあと、
// カレンダーの日ごとの差枚を日別キャッシュ（Googleの部品）から1日ずつ計算し、今の計算（全記録から）と照合して、
// 結果を診断に控えることを確かめる。
// ・実ビルド（Flutterまで）：更新のあとにカレンダーの照合が1回動き「一致」になる。通信は増やさない。
// ・橋渡し（databaseViewer.checkCalendar）：日別キャッシュを1日ずつ渡す（全日を同時に渡さない）・表示前と同じ整えを掛ける・
//   読むだけ（本体・日別キャッシュを変えない）・結果（一致しない・エラー）を控える・キャッシュが無ければ何も呼ばない・
//   止めている間（途中で終わった後の24時間）とP’s CUBEの端末では動かない。B0の照合とは別に止まる。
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
const id = 'AKfycbCAL' + 'x'.repeat(40), url = `https://script.google.com/macros/s/${id}/exec`;
const hash = text => createHash('sha256').update(text).digest('hex');
const OLD_EXPORT = '2026-11-10T00:00:00+09:00', NEW_EXPORT = '2026-11-11T00:00:00+09:00';
// 差枚が計算できる記録（線を外して差枚を添えた形）。店は2つ、1日3台。
const rows = (day, generation) => Array.from({length: 3}, (_, i) => {
  const games = 1000 * generation + i;
  return {store: i % 2 ? 'saiwaichou' : 'nagamachiminami', day, machine: i % 2 ? 'ハナハナ' : 'ジャグラー', rack: 100 + i,
    games, bb: 3 + i, rb: 1,
    graph_measurement: {baseline_y: 200.5, peak_y: 100.5, end_y: 150.5, curve_remote: true, curve_index: i, preview_image: 'IMG' + day + i,
      net_estimate: {value: 100 * (i + 1), needs_check: i === 1, max_hold: null, games}}};
});
const header = exported => ({format: 'database-backup', version: 1, source: 'pc-viewer', exported_at: exported, date_events: [], machines: []});
function manifest(days, exported) {
  const parts = days.map(({day, list}) => { const text = JSON.stringify(list); return {hash: hash(text), day, count: list.length, bytes: Buffer.byteLength(text), text}; });
  const listing = parts.map(({hash, day, count, bytes}) => ({hash, day, count, bytes}));
  return {manifest: {format: 'database-viewer-parts', version: 2, site: 'meruhen', revision: hash(JSON.stringify(listing)),
    header: header(exported), parts: listing, days: days.map(d => d.day), count: listing.reduce((a, p) => a + p.count, 0)},
  texts: Object.fromEntries(parts.map(p => [p.hash, p.text]))};
}
const remote = manifest(['2026-11-09', '2026-11-10'].map(day => ({day, list: rows(day, 2)})), NEW_EXPORT);
const body = JSON.stringify({header: header(OLD_EXPORT), records: ['2026-11-08', '2026-11-09'].flatMap(d => rows(d, 1)),
  candidates: [], date_events: [], history_days: ['2026-11-08', '2026-11-09'], file: 'x', loaded_at: OLD_EXPORT});

const browser = await chromium.launch({headless: true, args: ['--no-sandbox']});
const helpers = () => {
  window.__open = (n, v, stores) => new Promise((resolve, reject) => {
    const q = v ? indexedDB.open(n, v) : indexedDB.open(n);
    q.onupgradeneeded = () => { for (const s of stores || []) if (!q.result.objectStoreNames.contains(s)) q.result.createObjectStore(s); };
    q.onsuccess = () => resolve(q.result); q.onerror = () => reject(q.error);
  });
  window.__all = async () => {
    const dump = {};
    for (const [n, stores] of [['database-viewer', ['kv']], ['database-viewer-parts-v1', ['history-heads', 'history-days']]]) {
      const db = await window.__open(n);
      for (const s of stores) {
        if (!db.objectStoreNames.contains(s)) continue;
        dump[n + '/' + s] = await new Promise((resolve, reject) => {
          const out = [], q = db.transaction(s).objectStore(s).openCursor();
          q.onsuccess = () => { const c = q.result; if (!c) return resolve(out); out.push([String(c.key), JSON.stringify(c.value)]); c.continue(); };
          q.onerror = () => reject(q.error);
        });
      }
      db.close();
    }
    return dump;
  };
  window.__diag = () => JSON.parse(localStorage.getItem('database-viewer-diag') || 'null');
};

// 1. 実ビルド：更新のあとにカレンダーの照合が動き、一致になる。
{
  const context = await browser.newContext({viewport: {width: 393, height: 852}});
  const requests = [];
  await context.route('https://script.google.com/**', route => {
    const u = new URL(route.request().url()), headers = {'access-control-allow-origin': '*'};
    const json = value => route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(value)});
    requests.push(u.search);
    if (u.searchParams.has('check')) return json({format: 'drive-check', version: 'parts:' + remote.manifest.revision, parts: remote.manifest});
    if (u.searchParams.has('parts')) return json({format: 'database-viewer-parts', revision: remote.manifest.revision,
      parts: u.searchParams.get('parts').split(',').map(h => ({hash: h, text: remote.texts[h]}))});
    if (u.searchParams.has('file')) return json({error: '共有ファイルはありません'});
    throw new Error('想定外の通信：' + u);
  });
  const page = await context.newPage(), errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(origin + '/setup');
  await page.evaluate(async ({url, body}) => {
    localStorage.setItem('database-viewer-remote', url);
    const db = await new Promise((res, rej) => { const q = indexedDB.open('database-viewer', 1); q.onupgradeneeded = () => q.result.createObjectStore('kv'); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
    await new Promise((res, rej) => { const tx = db.transaction('kv', 'readwrite'); tx.objectStore('kv').put(body, 'data'); tx.oncomplete = res; tx.onerror = () => rej(tx.error); }); db.close();
  }, {url, body});
  await page.goto(origin + '/database-viewer/');
  await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
  let log = null;
  // B0→B1→B2 は1つずつ動き、区切りの間は running が null になる。B1（calendar）だけで止めると、B2 の結果を
  // 確かめる前に読んでしまう（2026-11-22、Geminiの点検 H-12⑤）。最後の B2（scores）まで待つ。
  // 段階B3（2026-11-25）の台の推移の照合は、B2のあとに動く。
  for (let i = 0; i < 160 && !(log?.calendar && log?.scores && log?.trend && !log.running); i++) {
    await page.waitForTimeout(250);
    log = await page.evaluate(() => { try { return JSON.parse(localStorage.getItem('database-viewer-diag')); } catch { return null; } });
  }
  assert.ok(log?.calendar, '更新のあとにカレンダーの照合の結果が控えられる');
  assert.equal(log.calendar.status, 'match', JSON.stringify(log.calendar));
  // 日別キャッシュは3日（11/08は端末だけの日で、Driveの更新で日別キャッシュへ移る）・9件。マスは3日×2店。
  assert.equal(log.calendar.days, 3); assert.equal(log.calendar.records, 9);
  assert.equal(log.calendar.cells, 6); assert.equal(log.calendar.mismatched, 0);
  assert.equal(log.phases.calendar.count, 1); assert.equal(log.phases.calendar.unfinished, 0);
  assert.equal(log.phases.drive.count, 1);
  assert.equal(log.check?.status, 'match', 'B0の本体と日別キャッシュの照合も、これまでどおり動く');
  // 段階B2：日・機種一覧の台の点数も、日別キャッシュの「その日と前30日」だけから計算して一致する
  // （1回1店。初回は長町南の、最新の日11/10と順に回す1日＝11/09の4台。窓のために11/08も読むので days は3）。
  assert.equal(log.scores?.status, 'match', JSON.stringify(log.scores));
  assert.equal(log.scores.store, 'nagamachiminami');
  assert.equal(log.scores.days, 3); assert.equal(log.scores.racks, 4); assert.equal(log.scores.mismatched, 0);
  assert.equal(log.phases.scores.count, 1); assert.equal(log.phases.scores.unfinished, 0);
  assert.equal(log.running, null);
  assert.deepEqual(errors, []);
  // 照合のための通信はしない（一覧と部品だけ）。
  assert.ok(requests.every(q => /check=1|parts=|file=/.test(q)), requests.join(' '));
  const lines = await page.evaluate(async () => JSON.parse(await window.databaseViewer.storageReport()));
  assert.ok(lines.some(l => /^カレンダーの日別計算：一致（3日・6マス）/.test(l)), lines.join('\n'));
  assert.ok(lines.some(l => /^カレンダーの日別計算と照合：最後まで終わった1回/.test(l)), lines.join('\n'));
  assert.deepEqual(log.scores.targets, ['2026-11-09', '2026-11-10']);
  assert.ok(lines.some(l => l.startsWith('日・機種一覧の日別採点：一致（長町南・11/09・11/10の2日・4台）')), lines.join('\n'));
  // 次の更新では幸町。順に回す日は店ごとに「最後に比べた日」で覚える（2026-11-22。長町南は11/09まで済み、幸町はまだ）。
  assert.equal(await page.evaluate(() => localStorage.getItem('database-viewer-b2-store')), '1');
  assert.equal(await page.evaluate(() => localStorage.getItem('database-viewer-b2-day:nagamachiminami')), '2026-11-09');
  assert.equal(await page.evaluate(() => localStorage.getItem('database-viewer-b2-day:saiwaichou')), null);
  assert.equal(await page.evaluate(() => localStorage.getItem('database-viewer-b2-cursor')), null, '古い位置の覚え方は使わない');
  assert.ok(lines.some(l => /^日・機種一覧の日別採点と照合：最後まで終わった1回/.test(l)), lines.join('\n'));
  // 段階B1の切り替え（2026-11-25）：一致したので、差枚表を本体の目印（端末の本体の目印｜書き出しの時刻｜記録の件数。
  // 本体の目印は 2026-11-26 点検④で追加）と一緒に控え、カレンダーはその表で表示する。診断にもそう出す。
  assert.equal(log.calendar.switched, true);
  assert.ok(lines.some(l => l.startsWith('カレンダーの日別計算：一致（3日・6マス）・カレンダーはこの表で表示')), lines.join('\n'));
  const stored = await page.evaluate(() => JSON.parse(localStorage.getItem('database-viewer-day-net')));
  assert.equal(stored.version, 1);
  const bodyId = await page.evaluate(async () => {
    const db = await new Promise((res, rej) => { const q = indexedDB.open('database-viewer'); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
    try { return await new Promise((res, rej) => { const q = db.transaction('kv').objectStore('kv').get('data_id'); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); }); }
    finally { db.close(); }
  });
  assert.equal(typeof bodyId, 'string', '本体を保存したら、同じ書き込みで本体の目印も書く');
  assert.ok(bodyId.length > 0);
  assert.equal(stored.stamp, bodyId + '|' + NEW_EXPORT + '|9');
  assert.deepEqual(Object.keys(stored.cells).sort(), ['2026-11-08', '2026-11-09', '2026-11-10'].flatMap(d => ['nagamachiminami|' + d, 'saiwaichou|' + d]).sort());
  // 長町南の11/10：100番（差枚100）と102番（差枚300）。[合計, 分かる台, 台数, 要確認, …]
  assert.deepEqual(stored.cells['nagamachiminami|2026-11-10'].slice(0, 4), [400, 2, 2, 0]);
  // 段階B3：台の推移（直近7記録と各日の点数）も、日別キャッシュ（全日）から作って一致する。初回は長町南の最新の日
  // 11/10の全台（100番・102番。30台以下なので全部）で、それぞれ11/08〜11/10の3行。
  assert.equal(log.trend?.status, 'match', JSON.stringify(log.trend));
  assert.equal(log.trend.store, 'nagamachiminami'); assert.equal(log.trend.day, '2026-11-10');
  assert.equal(log.trend.days, 3); assert.equal(log.trend.racks, 2); assert.equal(log.trend.entries, 6);
  assert.equal(log.trend.mismatched, 0);
  assert.equal(log.phases.trend.count, 1); assert.equal(log.phases.trend.unfinished, 0);
  assert.ok(lines.some(l => l.startsWith('台の推移の日別計算：一致（長町南・11/10・2台・6行）')), lines.join('\n'));
  assert.ok(lines.some(l => /^台の推移の日別計算と照合：最後まで終わった1回/.test(l)), lines.join('\n'));
  assert.equal(await page.evaluate(() => localStorage.getItem('database-viewer-b3-store')), '1', '次の更新では幸町');
  // 段階B4（2026-12-01）：翌日候補・★も、日別キャッシュの窓から出して一致する。初回は長町南の最新の日11/10と、
  // 順に回す1日（11/09）。台が少ないので候補は0台でも、照合は最後まで動いて控えられる。
  for (let i = 0; i < 160 && !(log?.nextday && !log.running); i++) {
    await page.waitForTimeout(250);
    log = await page.evaluate(() => { try { return JSON.parse(localStorage.getItem('database-viewer-diag')); } catch { return null; } });
  }
  assert.equal(log.nextday?.status, 'match', JSON.stringify(log.nextday));
  assert.equal(log.nextday.store, 'nagamachiminami');
  assert.deepEqual(log.nextday.targets, ['2026-11-09', '2026-11-10']);
  assert.equal(log.nextday.mismatched, 0);
  assert.equal(log.phases.nextday.count, 1); assert.equal(log.phases.nextday.unfinished, 0);
  const lines4 = await page.evaluate(async () => JSON.parse(await window.databaseViewer.storageReport()));
  assert.ok(lines4.some(l => l.startsWith('翌日候補・★の日別計算（窓内の比較）：一致（長町南・11/09・11/10の2日・候補0台・★0台）')), lines4.join('\n'));
  assert.ok(lines4.some(l => /^翌日候補の日別計算と照合：最後まで終わった1回/.test(l)), lines4.join('\n'));
  assert.equal(await page.evaluate(() => localStorage.getItem('database-viewer-b4-store')), '1', '次の更新では幸町');
  assert.equal(await page.evaluate(() => localStorage.getItem('database-viewer-b4-day:nagamachiminami')), '2026-11-09');
  // 段階B5（2026-12-05）：入替・低稼働／🌈の週表／本日の🌈／イベント週表の集計／4大おすすめも、日別キャッシュ（全日）から作って
  // 一致する。初回は長町南の最新の日11/10と、順に回す1日（11/09）。イベント週表の集計は全3日を比べる。
  for (let i = 0; i < 160 && !(log?.variety && !log.running); i++) {
    await page.waitForTimeout(250);
    log = await page.evaluate(() => { try { return JSON.parse(localStorage.getItem('database-viewer-diag')); } catch { return null; } });
  }
  assert.equal(log.variety?.status, 'match', JSON.stringify(log.variety));
  assert.equal(log.variety.store, 'nagamachiminami');
  assert.deepEqual(log.variety.targets, ['2026-11-09', '2026-11-10']);
  assert.equal(log.variety.summary_days, 3);
  assert.equal(log.variety.mismatched, 0);
  assert.equal(log.phases.variety.count, 1); assert.equal(log.phases.variety.unfinished, 0);
  const lines5 = await page.evaluate(async () => JSON.parse(await window.databaseViewer.storageReport()));
  assert.ok(lines5.some(l => l.startsWith('バラエティ・イベントの画面の日別計算：一致（長町南・11/09・11/10の2日・全3日の集計・入替・低稼働')), lines5.join('\n'));
  assert.ok(lines5.some(l => /^バラエティ・イベントの画面の日別計算と照合：最後まで終わった1回/.test(l)), lines5.join('\n'));
  assert.equal(await page.evaluate(() => localStorage.getItem('database-viewer-b5-store')), '1', '次の更新では幸町');
  assert.equal(await page.evaluate(() => localStorage.getItem('database-viewer-b5-day:nagamachiminami')), '2026-11-09');
  // 段階B6（2026-12-17 決め直し）：答え合わせと新規予測も、日別キャッシュの窓（その日と前61暦日）から出して一致する。
  // 初回は長町南の最新の日11/10と、順に回す1日（11/09）。どちらも前の日の記録があるので、答え合わせは2日。
  for (let i = 0; i < 160 && !(log?.answer && !log.running); i++) {
    await page.waitForTimeout(250);
    log = await page.evaluate(() => { try { return JSON.parse(localStorage.getItem('database-viewer-diag')); } catch { return null; } });
  }
  assert.equal(log.answer?.status, 'match', JSON.stringify(log.answer));
  assert.equal(log.answer.store, 'nagamachiminami');
  assert.deepEqual(log.answer.targets, ['2026-11-09', '2026-11-10']);
  assert.equal(log.answer.answer_days, 2);
  assert.equal(log.answer.mismatched, 0);
  assert.equal(log.phases.answer.count, 1); assert.equal(log.phases.answer.unfinished, 0);
  const lines6 = await page.evaluate(async () => JSON.parse(await window.databaseViewer.storageReport()));
  assert.ok(lines6.some(l => l.startsWith('答え合わせ・新規予測の日別計算（窓内の比較）：一致（長町南・11/09・11/10の2日・答え合わせ2日・候補')), lines6.join('\n'));
  assert.ok(lines6.some(l => /^答え合わせ・新規予測の日別計算と照合：最後まで終わった1回/.test(l)), lines6.join('\n'));
  assert.equal(await page.evaluate(() => localStorage.getItem('database-viewer-b6-store')), '1', '次の更新では幸町');
  assert.equal(await page.evaluate(() => localStorage.getItem('database-viewer-b6-day:nagamachiminami')), '2026-11-09');
  await context.close();
}

// 1b. 段階B1の切り替え（2026-11-25）：カレンダー（日別の差枚の月表）は、本体の目印が合う控えの差枚表から出し、
// 目印が違う・控えが無いときは今の計算（全記録から）に戻る。控えの値をわざと変えて、どちらから出したかを見分ける。
// 2026-11-26 点検④：書き出しの時刻と件数が同じでも、端末の本体の目印（'data_id'）が違う・無いなら使わない。
{
  const records = ['2026-11-08', '2026-11-09'].flatMap(d => rows(d, 1));
  const stamp = 'body-A|' + OLD_EXPORT + '|' + records.length;
  // 本当の値：長町南の11/08・11/09は100番（+100）と102番（+300）で +400。控えの側だけ +777・+555 にする。
  const table = s => JSON.stringify({version: 1, stamp: s, cells: {
    'nagamachiminami|2026-11-09': [777, 2, 2, 0, 0, 0], 'nagamachiminami|2026-11-08': [555, 2, 2, 0, 0, 0],
    'saiwaichou|2026-11-09': [200, 1, 1, 1, 0, 0], 'saiwaichou|2026-11-08': [200, 1, 1, 1, 0, 0]}});
  for (const [label, saved, shown, hidden, dataId = 'body-A'] of [
    ['目印が合う控え', table(stamp), '+777', '+400'],
    ['目印が違う控え（本体が新しくなった）', table('body-A|' + NEW_EXPORT + '|' + records.length), '+400', '+777'],
    ['時刻・件数が同じ別の本体（本体の目印が違う）', table(stamp), '+400', '+777', 'body-B'],
    ['本体の目印の無い古い本体', table(stamp), '+400', '+777', null],
    ['以前の形（時刻|件数）の控え', table(OLD_EXPORT + '|' + records.length), '+400', '+777'],
    ['控えなし', null, '+400', '+777'],
  ]) {
    const context = await browser.newContext({viewport: {width: 393, height: 852}});
    await context.route('https://script.google.com/**', route => route.abort());
    const page = await context.newPage(), errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(origin + '/setup');
    await page.evaluate(async ({body, saved, dataId}) => {
      if (saved) localStorage.setItem('database-viewer-day-net', saved);
      const db = await new Promise((res, rej) => { const q = indexedDB.open('database-viewer', 1); q.onupgradeneeded = () => q.result.createObjectStore('kv'); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
      await new Promise((res, rej) => { const tx = db.transaction('kv', 'readwrite'); tx.objectStore('kv').put(body, 'data'); if (dataId) tx.objectStore('kv').put(dataId, 'data_id'); tx.objectStore('kv').put('meruhen', 'active_source'); tx.oncomplete = res; tx.onerror = () => rej(tx.error); }); db.close();
    }, {body, saved, dataId});
    await page.goto(origin + '/database-viewer/');
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    const placeholder = page.locator('flt-semantics-placeholder');
    if (await placeholder.count()) await placeholder.evaluate(e => e.click());
    await page.getByRole('button', {name: '日別の差枚（推定）', exact: true}).click({timeout: 60000});
    await page.getByText(/2026年11月のデータ/).first().waitFor();
    await page.getByText(shown, {exact: true}).first().waitFor({timeout: 30000});
    assert.equal(await page.getByText(hidden, {exact: true}).count(), 0, label);
    assert.deepEqual(errors, [], label);
    await context.close();
  }
}

// 2. 橋渡しだけ（画面なし）：1日ずつ渡す・読むだけ・結果の控え・キャッシュ無し・止めている間・P’s CUBE。
{
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.route('**/flutter_bootstrap.js', route => route.fulfill({contentType: 'text/javascript', body: ''}));
  await page.goto(`${origin}/database-viewer/index.html`);
  await page.waitForFunction(() => window.databaseViewer && typeof window.databaseViewer.checkCalendar === 'function');
  await page.evaluate(helpers);
  // Dart の代わりの受け取り：1日ずつ呼ばれた順と中身、finish を呼んだ時点で全日が渡し終わっているかを控える。
  await page.evaluate(() => {
    window.__run = async (finishValue) => {
      const days = [], rowsByDay = {}, state = {finishCalls: 0, daysAtFinish: null};
      const status = await window.databaseViewer.checkCalendar(
        (day, json) => { days.push(day); rowsByDay[day] = JSON.parse(json); },
        () => {
          state.finishCalls++; state.daysAtFinish = days.length;
          if (finishValue instanceof Error) throw finishValue;
          return JSON.stringify(finishValue);
        });
      return {status, days, rowsByDay, ...state};
    };
  });
  const run = (value = {status: 'match', cells: 4, mismatched: 0, examples: []}) => page.evaluate(v => window.__run(v), value);
  // キャッシュが無ければ、何も渡さず・finishも呼ばない。
  await page.evaluate(async ({url, body}) => {
    localStorage.setItem('database-viewer-remote', url);
    const kv = await window.__open('database-viewer', 1, ['kv']);
    await new Promise((res, rej) => { const tx = kv.transaction('kv', 'readwrite'); tx.objectStore('kv').put(body, 'data'); tx.oncomplete = res; tx.onerror = () => rej(tx.error); }); kv.close();
  }, {url, body});
  let r = await run();
  assert.equal(r.status, 'no-cache'); assert.deepEqual(r.days, []); assert.equal(r.finishCalls, 0);
  assert.equal((await page.evaluate(() => window.__diag())).calendar.status, 'no-cache');
  // 端末の日別キャッシュ：3日（11/07は記録の無い日）。
  const seed = days => page.evaluate(async ({url, days}) => {
    const key = url + '|meruhen', db = await window.__open('database-viewer-parts-v1', 2, ['snapshots', 'history-heads', 'history-days']);
    await new Promise((res, rej) => {
      const tx = db.transaction(['history-heads', 'history-days'], 'readwrite');
      for (const [day, text] of Object.entries(days)) tx.objectStore('history-days').put({parts: text ? {['h' + day]: text} : {}}, key + '|' + day);
      tx.objectStore('history-heads').put({header: {format: 'database-backup', version: 1}, days: Object.keys(days).sort(), revision: 1}, key);
      tx.oncomplete = res; tx.onerror = () => rej(tx.error);
    });
    db.close();
  }, {url, days});
  await seed({'2026-11-07': '', '2026-11-08': JSON.stringify(rows('2026-11-08', 1)), '2026-11-09': JSON.stringify(rows('2026-11-09', 2))});
  const before = await page.evaluate(() => window.__all());
  r = await run();
  assert.equal(r.status, 'match');
  assert.deepEqual(r.days, ['2026-11-07', '2026-11-08', '2026-11-09'], '日別キャッシュを日の順に1日ずつ渡す');
  assert.equal(r.finishCalls, 1); assert.equal(r.daysAtFinish, 3, '全日を渡し終えてから finish を呼ぶ');
  assert.deepEqual(r.rowsByDay['2026-11-07'], [], '記録の無い日は空の一覧');
  assert.equal(r.rowsByDay['2026-11-08'].length, 3);
  assert.ok(r.rowsByDay['2026-11-08'].every(x => x.graph_measurement && !('preview_image' in x.graph_measurement)), '表示前と同じ整え（画像の項目を外す）を掛ける');
  assert.equal(r.rowsByDay['2026-11-09'][0].games, 2000, 'キャッシュの中身をそのまま渡す');
  assert.deepEqual(await page.evaluate(() => window.__all()), before, '照合は本体・日別キャッシュを変えない');
  let calendar = (await page.evaluate(() => window.__diag())).calendar;
  assert.deepEqual({status: calendar.status, days: calendar.days, records: calendar.records, cells: calendar.cells, mismatched: calendar.mismatched},
    {status: 'match', days: 3, records: 6, cells: 4, mismatched: 0});
  // 一致しない結果（Dart が出した例）をそのまま控え、画面の行に出す。
  const example = {store: 'saiwaichou', day: '2026-11-09', old: '差枚200・分かる1/1台・要確認1・勝ち1/1', next: 'マス無し'};
  r = await run({status: 'mismatch', cells: 4, mismatched: 1, examples: [example]});
  assert.equal(r.status, 'mismatch');
  calendar = (await page.evaluate(() => window.__diag())).calendar;
  assert.deepEqual(calendar.examples, [example]);
  const lines = await page.evaluate(async () => JSON.parse(await window.databaseViewer.storageReport()));
  assert.ok(lines.some(l => l.startsWith('カレンダーの日別計算：一致しないマス 1件（3日・4マス。例：saiwaichou 11/09 今の計算差枚200・分かる1/1台・要確認1・勝ち1/1・日別マス無し）')), lines.join('\n'));
  // 受け取り側が失敗しても、結果は「照合できませんでした」として控え、区切りは終える。
  r = await run(new Error('日別の計算に失敗'));
  assert.equal(r.status, 'error');
  let diag = await page.evaluate(() => window.__diag());
  assert.equal(diag.calendar.status, 'error'); assert.match(diag.calendar.message, /日別の計算に失敗/);
  assert.equal(diag.running, null, '失敗しても区切りは終わる');
  // 途中でページが終わっていたら（次に開いたとき calendar_halt）、24時間はこの照合だけをしない。結果も変えない。B0の照合は止めない。
  await page.evaluate(() => {
    const log = window.__diag(); log.calendar_halt = {at: new Date().toISOString()};
    localStorage.setItem('database-viewer-diag', JSON.stringify(log));
  });
  r = await run();
  assert.equal(r.status, null); assert.deepEqual(r.days, []); assert.equal(r.finishCalls, 0);
  assert.equal((await page.evaluate(() => window.__diag())).calendar.status, 'error');
  assert.notEqual(await page.evaluate(() => window.databaseViewer.checkDayCache()), null, 'B0の照合は止まらない');
  // P’s CUBEを表示している端末では動かない。
  await page.evaluate(async () => {
    const log = window.__diag(); delete log.calendar_halt; localStorage.setItem('database-viewer-diag', JSON.stringify(log));
    const kv = await window.__open('database-viewer', 1, ['kv']);
    await new Promise((res, rej) => { const tx = kv.transaction('kv', 'readwrite'); tx.objectStore('kv').put('pscube', 'active_source'); tx.oncomplete = res; tx.onerror = () => rej(tx.error); }); kv.close();
  });
  r = await run();
  assert.equal(r.status, null); assert.deepEqual(r.days, []); assert.equal(r.finishCalls, 0);
  assert.equal(await page.evaluate(() => window.databaseViewer.checkScores(() => {}, () => '{}')), null, 'B2の照合もP’s CUBEでは動かない');
  // B2の照合：同じ形で1日ずつ渡し、結果を別の項目に控える。止めている間（scores_halt）はB2だけ止まる。
  await page.evaluate(async () => {
    const kv = await window.__open('database-viewer', 1, ['kv']);
    await new Promise((res, rej) => { const tx = kv.transaction('kv', 'readwrite'); tx.objectStore('kv').put('meruhen', 'active_source'); tx.oncomplete = res; tx.onerror = () => rej(tx.error); }); kv.close();
  });
  const scores = await page.evaluate(async () => {
    const days = [];
    const status = await window.databaseViewer.checkScores((day, json) => days.push(day), () => JSON.stringify({status: 'match', racks: 6, mismatched: 0, examples: []}));
    return {status, days, diag: window.__diag().scores};
  });
  assert.equal(scores.status, 'match');
  assert.deepEqual(scores.days, ['2026-11-07', '2026-11-08', '2026-11-09']);
  assert.deepEqual({status: scores.diag.status, days: scores.diag.days, racks: scores.diag.racks}, {status: 'match', days: 3, racks: 6});
  await page.evaluate(() => { const log = window.__diag(); log.scores_halt = {at: new Date().toISOString()}; localStorage.setItem('database-viewer-diag', JSON.stringify(log)); });
  assert.equal(await page.evaluate(() => window.databaseViewer.checkScores(() => {}, () => '{}')), null, 'B2を止めている間はB2だけ動かない');
  assert.notEqual(await page.evaluate(() => window.databaseViewer.checkCalendar(() => {}, () => JSON.stringify({status: 'match', cells: 0, mismatched: 0, examples: []}))), null, 'B1は止まらない');
  // 段階B3：同じ形で全日を1日ずつ渡し、結果を別の項目に控える。止めている間（trend_halt）はB3だけ止まる。P’s CUBEでは動かない。
  const trend = await page.evaluate(async () => {
    const days = [];
    const status = await window.databaseViewer.checkTrend((day, json) => days.push(day), () => JSON.stringify({status: 'match', store: 'saiwaichou', day: '2026-11-09', racks: 1, entries: 2, mismatched: 0, examples: []}));
    return {status, days, diag: window.__diag().trend};
  });
  assert.equal(trend.status, 'match');
  assert.deepEqual(trend.days, ['2026-11-07', '2026-11-08', '2026-11-09'], '推移は期間を区切らないので全日を読む');
  assert.deepEqual({status: trend.diag.status, days: trend.diag.days, racks: trend.diag.racks, entries: trend.diag.entries}, {status: 'match', days: 3, racks: 1, entries: 2});
  await page.evaluate(() => { const log = window.__diag(); log.trend_halt = {at: new Date().toISOString()}; localStorage.setItem('database-viewer-diag', JSON.stringify(log)); });
  assert.equal(await page.evaluate(() => window.databaseViewer.checkTrend(() => {}, () => '{}')), null, 'B3を止めている間はB3だけ動かない');
  await page.evaluate(() => { const log = window.__diag(); delete log.scores_halt; localStorage.setItem('database-viewer-diag', JSON.stringify(log)); });
  assert.notEqual(await page.evaluate(() => window.databaseViewer.checkScores(() => {}, () => JSON.stringify({status: 'match', racks: 0, mismatched: 0, examples: []}))), null, 'B2は止まらない');
  await page.evaluate(async () => {
    const log = window.__diag(); delete log.trend_halt; localStorage.setItem('database-viewer-diag', JSON.stringify(log));
    const kv = await window.__open('database-viewer', 1, ['kv']);
    await new Promise((res, rej) => { const tx = kv.transaction('kv', 'readwrite'); tx.objectStore('kv').put('pscube', 'active_source'); tx.oncomplete = res; tx.onerror = () => rej(tx.error); }); kv.close();
  });
  assert.equal(await page.evaluate(() => window.databaseViewer.checkTrend(() => {}, () => '{}')), null, 'B3もP’s CUBEでは動かない');
  assert.equal(await page.evaluate(() => window.databaseViewer.checkNextDay(() => {}, () => '{}')), null, 'B4もP’s CUBEでは動かない');
  assert.equal(await page.evaluate(() => window.databaseViewer.checkVariety(() => {}, () => '{}')), null, 'B5もP’s CUBEでは動かない');
  assert.equal(await page.evaluate(() => window.databaseViewer.checkAnswer(() => {}, () => '{}')), null, 'B6もP’s CUBEでは動かない');
  // 段階B4：メルヘンに戻し、from より前の日は読まない・止めている間（nextday_halt）はB4だけ止まる。
  await page.evaluate(async () => {
    const kv = await window.__open('database-viewer', 1, ['kv']);
    await new Promise((res, rej) => { const tx = kv.transaction('kv', 'readwrite'); tx.objectStore('kv').put('meruhen', 'active_source'); tx.oncomplete = res; tx.onerror = () => rej(tx.error); }); kv.close();
  });
  const next = await page.evaluate(async () => {
    const days = [];
    const status = await window.databaseViewer.checkNextDay((day, json) => days.push(day), () => JSON.stringify({status: 'match', store: 'saiwaichou', targets: ['2026-11-09'], candidates: 3, focus: 1, mismatched: 0, examples: []}), '2026-11-08');
    return {status, days, diag: window.__diag().nextday};
  });
  assert.equal(next.status, 'match');
  assert.deepEqual(next.days, ['2026-11-08', '2026-11-09'], 'from より前の日は読まない');
  assert.deepEqual({candidates: next.diag.candidates, focus: next.diag.focus}, {candidates: 3, focus: 1});
  // 2026-12-17 Codex の点検 13：from より前の日は本文を読まない。今までは全日の本文を読んでから捨てていたので、
  // 対象外の古い日（11/07）が欠けているだけで、対象の日の照合まで止まっていた。欠けた日を戻して後の場面へ続ける。
  const dropOld = put => page.evaluate(async ({url, put}) => {
    const db = await window.__open('database-viewer-parts-v1', 2, ['snapshots', 'history-heads', 'history-days']);
    const id = url + '|meruhen|2026-11-07';
    const saved = await new Promise((res, rej) => { const tx = db.transaction('history-days', 'readwrite'), s = tx.objectStore('history-days');
      const q = s.get(id); q.onsuccess = () => { if (put) s.put(put, id); else s.delete(id); }; tx.oncomplete = () => res(q.result); tx.onerror = () => rej(tx.error); });
    db.close();
    return saved;
  }, {url, put});
  const old = await dropOld(null);
  assert.ok(old, '11/07 の日別キャッシュがある前提');
  const skipped = await page.evaluate(async () => {
    const days = [];
    const status = await window.databaseViewer.checkNextDay((day, json) => days.push(day), () => JSON.stringify({status: 'match', store: 'saiwaichou', targets: ['2026-11-09'], candidates: 3, focus: 1, mismatched: 0, examples: []}), '2026-11-08');
    return {status, days};
  });
  assert.deepEqual(skipped, {status: 'match', days: ['2026-11-08', '2026-11-09']}, 'from より前の欠けた日で照合を止めない');
  await dropOld(old);
  await page.evaluate(() => { const log = window.__diag(); log.nextday_halt = {at: new Date().toISOString()}; localStorage.setItem('database-viewer-diag', JSON.stringify(log)); });
  assert.equal(await page.evaluate(() => window.databaseViewer.checkNextDay(() => {}, () => '{}')), null, 'B4を止めている間はB4だけ動かない');
  assert.notEqual(await page.evaluate(() => window.databaseViewer.checkTrend(() => {}, () => JSON.stringify({status: 'match', racks: 0, entries: 0, mismatched: 0, examples: []}))), null, 'B3は止まらない');
  // 段階B5：B4を止めている間も動き、全日を読む。止めている間（variety_halt）はB5だけ止まる。
  const variety = await page.evaluate(async () => {
    const days = [];
    const status = await window.databaseViewer.checkVariety((day, json) => days.push(day), () => JSON.stringify({status: 'match', store: 'saiwaichou', targets: ['2026-11-09'], summary_days: 3, idle: 1, week: 2, rainbow: 2, recommend: 0, mismatched: 0, examples: []}));
    return {status, days, diag: window.__diag().variety};
  });
  assert.equal(variety.status, 'match', 'B4を止めていてもB5は動く');
  assert.deepEqual(variety.days, ['2026-11-07', '2026-11-08', '2026-11-09'], '入替・低稼働とイベント週表の集計は期間を区切らないので全日を読む');
  assert.deepEqual({summary_days: variety.diag.summary_days, idle: variety.diag.idle, week: variety.diag.week, rainbow: variety.diag.rainbow}, {summary_days: 3, idle: 1, week: 2, rainbow: 2});
  await page.evaluate(() => { const log = window.__diag(); log.variety_halt = {at: new Date().toISOString()}; localStorage.setItem('database-viewer-diag', JSON.stringify(log)); });
  assert.equal(await page.evaluate(() => window.databaseViewer.checkVariety(() => {}, () => '{}')), null, 'B5を止めている間はB5だけ動かない');
  assert.notEqual(await page.evaluate(() => window.databaseViewer.checkTrend(() => {}, () => JSON.stringify({status: 'match', racks: 0, entries: 0, mismatched: 0, examples: []}))), null, 'B3は止まらない');
  // 段階B6：B5を止めている間も動き、from より前の日は読まない。止めている間（answer_halt）はB6だけ止まる。
  const answer = await page.evaluate(async () => {
    const days = [];
    const status = await window.databaseViewer.checkAnswer((day, json) => days.push(day), () => JSON.stringify({status: 'match', store: 'saiwaichou', targets: ['2026-11-09'], answer_days: 1, candidates: 2, mismatched: 0, examples: []}), '2026-11-08');
    return {status, days, diag: window.__diag().answer};
  });
  assert.equal(answer.status, 'match', 'B5を止めていてもB6は動く');
  assert.deepEqual(answer.days, ['2026-11-08', '2026-11-09'], 'from より前の日は読まない');
  assert.deepEqual({answer_days: answer.diag.answer_days, candidates: answer.diag.candidates}, {answer_days: 1, candidates: 2});
  await page.evaluate(() => { const log = window.__diag(); log.answer_halt = {at: new Date().toISOString()}; localStorage.setItem('database-viewer-diag', JSON.stringify(log)); });
  assert.equal(await page.evaluate(() => window.databaseViewer.checkAnswer(() => {}, () => '{}')), null, 'B6を止めている間はB6だけ動かない');
  assert.notEqual(await page.evaluate(() => window.databaseViewer.checkTrend(() => {}, () => JSON.stringify({status: 'match', racks: 0, entries: 0, mismatched: 0, examples: []}))), null, 'B3は止まらない');
  await context.close();
}
await browser.close(); server.close();
console.log('PASS: 段階B1のカレンダー照合と切り替え・B2・B3の推移照合・B4・B5・B6の答え合わせ・新規予測（更新のあとに一致・控えの差枚表で表示・目印違いは今の計算・1日ずつ渡す・読むだけ・違いを出す・エラー・キャッシュ無し・止めている間・P’s CUBE）');
