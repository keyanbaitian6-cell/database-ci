// Build viewer_main.dart and stage_viewer.py before this browser test.
// 前回の「Googleドライブの更新」が途中で終わっていたら、そこから6時間は起動時の自動更新をしない
// （2026-11-18：更新のたびにiPhoneのSafariが落ち、ページが開けなくなった。落ちの連鎖を止める保険）。
// 手動の更新ボタンはいつでも使え、最後まで終われば止める印は消える。Googleのスクリプトは偽物（page.route）。
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = process.env.VIEWER_WEB_ROOT || fileURLToPath(new URL('../build/web/', import.meta.url));
const prefix = '/database-viewer/';
const server = http.createServer(async (req, res) => {
  let url = new URL(req.url, 'http://localhost').pathname;
  if (url === '/setup') { res.setHeader('content-type', 'text/html'); res.end('<!doctype html><body>setup</body>'); return; }
  if (!url.startsWith(prefix)) { res.writeHead(404).end(); return; }
  url = url.slice(prefix.length);
  const local = path.resolve(root, (!url || url.endsWith('/')) ? url + 'index.html' : url);
  if (!local.startsWith(path.resolve(root) + path.sep)) { res.writeHead(403).end(); return; }
  try {
    const body = await fs.readFile(local), ext = path.extname(local);
    res.setHeader('content-type', ({'.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json',
      '.wasm': 'application/wasm', '.html': 'text/html', '.css': 'text/css', '.png': 'image/png'})[ext] || 'application/octet-stream');
    res.end(body);
  } catch { res.writeHead(404).end(); }
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const origin = 'http://127.0.0.1:' + server.address().port;
const script = 'https://script.google.com/macros/s/TEST_DRIVE_HOLD/exec';
const HOUR = 3600 * 1000;
const NOTICE = '前回の更新が途中で止まったため、自動更新を止めています';
// 更新のあとに続く照合のうち、最後のもの。照合を足したらここも直す（2026-12-23、B6〔answer〕を足したのに B5〔variety〕で
// 待っていて、すき間で抜けて落ちた。CI run 51256280775）。
const LAST_CHECK = 'answer';
const checks = (await fs.readFile(path.join(root, 'storage_report.mjs'), 'utf8')).match(/const OPTIONAL = new Set\(\[([^\]]+)\]/)?.[1].match(/\w+/g);
assert.equal(checks?.at(-1), LAST_CHECK, '最後の照合が変わったら、この試験の待ち方（LAST_CHECK）も直す');

const records = [{store: 'nagamachiminami', day: '2026-10-10', machine: '化物語', rack: 1085, games: 3000, bb: 10, rb: 5, max_hold: 1000}];
const stored = {header: {format: 'database-backup', version: 1, source: 'pc', exported_at: '2026-10-10T23:00:00+09:00'}, records};
// Googleに新しい書き出し（1時間あと）がある。古いスクリプトの形（全文をそのまま返す）。
const fresh = {format: 'database-backup', version: 1, source: 'pc', exported_at: '2026-10-11T00:00:00+09:00', date_events: [],
  records: [...records, {...records[0], day: '2026-10-11', rack: 1086}]};

const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined, args: ['--no-sandbox']});
try {
  // [running]：前に開いたページが、更新の途中で終わったことにする記録（始めた時刻）。null なら記録なし。
  async function scenario(name, running, work) {
    const context = await browser.newContext({viewport: {width: 393, height: 852}});
    const page = await context.newPage();
    const errors = [], requests = [];
    page.on('pageerror', e => errors.push(e.message));
    await context.route('https://script.google.com/**', route => {
      const url = route.request().url();
      requests.push(url);
      const headers = {'access-control-allow-origin': '*'};
      if (url.includes('check=1')) return route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify({format: 'drive-check', version: 'v1', name: 'database-viewer.json'})});
      if (url.includes('file=')) return route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify({error: 'この試験では共有ファイルを返しません。'})});
      return route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(fresh)});
    });
    await page.goto(origin + '/setup');
    await page.evaluate(async ({data, script, running}) => {
      localStorage.setItem('database-viewer-remote', script);
      if (running) localStorage.setItem('database-viewer-diag', JSON.stringify({version: 1, running: {phase: 'drive', at: running}, phases: {}}));
      const db = await new Promise((resolve, reject) => { const q = indexedDB.open('database-viewer', 1); q.onupgradeneeded = () => q.result.createObjectStore('kv'); q.onsuccess = () => resolve(q.result); q.onerror = () => reject(q.error); });
      await new Promise((resolve, reject) => { const tx = db.transaction('kv', 'readwrite'); tx.objectStore('kv').put(JSON.stringify(data), 'data'); tx.oncomplete = resolve; tx.onerror = () => reject(tx.error); }); db.close();
    }, {data: stored, script, running});
    const diag = () => page.evaluate(() => JSON.parse(localStorage.getItem('database-viewer-diag') || 'null'));
    const home = async () => {
      await page.goto(origin + prefix);
      await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
      const p = page.locator('flt-semantics-placeholder'); if (await p.count()) await p.evaluate(e => e.click());
      await page.getByText('database 閲覧', {exact: true}).waitFor({timeout: 60000});
    };
    try { await work({page, requests, diag, home, errors}); }
    catch (error) { error.message = `[${name}] ${error.message}`; throw error; }
    assert.deepEqual(errors, [], `[${name}] pageerror`);
    await context.close();
  }
  const updated = (page) => page.getByText('Googleドライブの最新（2台）を読み込みました。', {exact: false}).first();
  const settle = async (page, requests, ms = 4000) => { await page.waitForTimeout(ms); return requests.length; };

  // 1時間前に更新の途中で終わっていた：自動更新は呼ばない。画面に理由を出す。手動なら読める。成功したら印は消える。
  await scenario('途中の印あり', new Date(Date.now() - HOUR).toISOString(), async ({page, requests, diag, home}) => {
    await home();
    await page.getByText(NOTICE, {exact: false}).waitFor({timeout: 30000});
    assert.equal(await settle(page, requests), 0, '起動時の自動更新を呼ばない（Googleへ通信しない）');
    const held = await diag();
    assert.ok(held.drive_halt?.at, '止める印が残っている');
    assert.equal(held.phases.drive.unfinished, 1, '途中で終わった回数は今までどおり数える');
    // 開き直しても、6時間たつまでは止めたまま。
    await home();
    await page.getByText(NOTICE, {exact: false}).waitFor({timeout: 30000});
    assert.equal(await settle(page, requests), 0, '開き直しても自動更新を呼ばない');
    // 手動の更新はいつでも使える。
    const lastBefore = (await diag()).phases[LAST_CHECK]?.count ?? 0;
    await page.getByRole('button', {name: 'Googleドライブの最新を読み込む'}).click();
    await updated(page).waitFor({timeout: 60000});
    assert.ok(requests.some(url => url.includes('check=1')), '手動の更新は通信する');
    // 知らせのあとも、共有の取り込みと日別キャッシュの照合（B0〜B2、`running` が calendar・scores など）が続く。
    // それが終わってから確かめる（2026-11-18、知らせの直後に calendar の途中で落ちた）。
    // 照合は B0→B1→B2 の順に1つずつ動き、区切りと区切りの間は running が null になる（2026-11-22、CI run 45030818108 で
    // B0 と B1 の間の null を「終わった」と読み、直後に B1 の calendar が始まって落ちた）。最後の B2（scores）の回数が
    // 増え、かつ何も動いていないところまで待つ（B2 は日別キャッシュが無くても区切りを数える。index.html の dayCheck）。
    // 2026-12-17：B2 のあとに B3（trend）・B4（nextday）・B5（variety）が続くので、B2 で待つと B2 と B3 の間の null で抜け、
    // 直後に始まった B4 を見て落ちた（CI run 49489563426。phaseStarted がロックを取るため区切りの間が少し伸びた）。
    // 最後の照合（LAST_CHECK）の回数が増え、かつ何も動いていないところまで待つ。
    const settled = d => d.running === null && (d.phases[LAST_CHECK]?.count ?? 0) > lastBefore;
    for (let i = 0; i < 160 && !settled(await diag()); i++) await page.waitForTimeout(250);
    const done = await diag();
    assert.equal(done.drive_halt, undefined, '手動の更新が最後まで終わったら印を消す');
    assert.equal(done.running, null);
    // 次に開いたときは、また自動で更新する。
    requests.length = 0;
    await home();
    // 前のページの共有の取り込み（?file=events・?file=rainbow）が、ここで数え直したあとに届くことがある。
    // 「何か通信したか」ではなく、更新の確認（check=1）が来るまで待つ（2026-11-18、CIの遅い機械で落ちた）。
    for (let i = 0; i < 40 && !requests.some(url => url.includes('check=1')); i++) await page.waitForTimeout(250);
    assert.ok(requests.some(url => url.includes('check=1')), '印が消えたあとは自動更新を呼ぶ');
  });

  // 7時間前に終わっていた：6時間たっているので、自動更新を呼ぶ。最後まで終われば印は消える。
  await scenario('6時間たった', new Date(Date.now() - 7 * HOUR).toISOString(), async ({page, requests, diag, home}) => {
    await home();
    await updated(page).waitFor({timeout: 60000});
    assert.ok(requests.some(url => url.includes('check=1')), '6時間たてば自動更新を呼ぶ');
    assert.equal(await page.getByText(NOTICE, {exact: false}).count(), 0, '止めている知らせは出さない');
    const done = await diag();
    assert.equal(done.drive_halt, undefined, '自動の更新が最後まで終わったら印を消す');
    assert.equal(done.phases.drive.unfinished, 1);
  });

  // 記録なし（ふつうの端末）：今までどおり自動で更新する。
  await scenario('記録なし', null, async ({page, requests, home}) => {
    await home();
    await updated(page).waitFor({timeout: 60000});
    assert.ok(requests.some(url => url.includes('check=1')));
    assert.equal(await page.getByText(NOTICE, {exact: false}).count(), 0);
  });

  // 2026-12-15（項目4）：2タブで、片方の更新中にもう片方を開く。進行中の更新を「途中で終わった」と誤認せず、
  // 6時間保留の案内も出さない。両方終われば running=null・unfinished=0・drive_halt なし。
  {
    const context = await browser.newContext({viewport: {width: 393, height: 852}});
    const pageA = await context.newPage();
    const errors = [];
    pageA.on('pageerror', e => errors.push(e.message));
    let releaseFirstCheck;
    const firstCheckHeld = new Promise(resolve => { releaseFirstCheck = resolve; });
    let firstCheckSeen = false;
    let firstCheckArrived;
    const onFirstCheck = new Promise(resolve => { firstCheckArrived = resolve; });

    await context.route('https://script.google.com/**', async route => {
      const url = route.request().url();
      const headers = {'access-control-allow-origin': '*'};
      if (url.includes('check=1')) {
        if (!firstCheckSeen) {
          firstCheckSeen = true;
          firstCheckArrived();
          await firstCheckHeld;
        }
        return route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify({format: 'drive-check', version: 'v1', name: 'database-viewer.json'})});
      }
      if (url.includes('file=')) return route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify({error: 'この試験では共有ファイルを返しません。'})});
      return route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(fresh)});
    });
    await pageA.goto(origin + '/setup');
    await pageA.evaluate(async ({data, script}) => {
      localStorage.setItem('database-viewer-remote', script);
      const db = await new Promise((resolve, reject) => { const q = indexedDB.open('database-viewer', 1); q.onupgradeneeded = () => q.result.createObjectStore('kv'); q.onsuccess = () => resolve(q.result); q.onerror = () => reject(q.error); });
      await new Promise((resolve, reject) => { const tx = db.transaction('kv', 'readwrite'); tx.objectStore('kv').put(JSON.stringify(data), 'data'); tx.oncomplete = resolve; tx.onerror = () => reject(tx.error); }); db.close();
    }, {data: stored, script});

    const diagOf = p => p.evaluate(() => JSON.parse(localStorage.getItem('database-viewer-diag') || 'null'));
    const navA = pageA.goto(origin + prefix + '?semantics');
    await onFirstCheck;
    await navA;
    // タブAが drive 区切りを保持している状態を確認。
    for (let i = 0; i < 40; i++) {
      const d = await diagOf(pageA);
      if (d?.running?.phase === 'drive') break;
      await pageA.waitForTimeout(100);
    }
    const mid = await diagOf(pageA);
    assert.equal(mid?.running?.phase, 'drive', 'タブAがdrive進行中');

    // タブAの更新中に同じブラウザーコンテキストでタブBを開く。
    const pageB = await context.newPage();
    pageB.on('pageerror', e => errors.push(e.message));
    await pageB.goto(origin + prefix + '?semantics');
    await pageB.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    await pageB.getByText('database 閲覧', {exact: true}).waitFor({timeout: 60000});
    await updated(pageB).waitFor({timeout: 60000});
    assert.equal(await pageB.getByText(NOTICE, {exact: false}).count(), 0, '別タブ進行中に中断案内を出さない');
    const during = await diagOf(pageB);
    assert.equal(during?.drive_halt, undefined, '別タブ進行中にdrive_haltを立てない');
    assert.equal(during?.phases?.drive?.unfinished ?? 0, 0, '別タブ進行中を途中終了に数えない');

    // タブAの応答を返して両方完了させる。
    releaseFirstCheck();
    await updated(pageA).waitFor({timeout: 60000});
    // drive のあとも照合が続くので、両タブの最後の照合（LAST_CHECK）が数えられるまで待つ（2026-12-17、上の場面と同じすき間）。
    for (let i = 0; i < 160; i++) {
      const d = await diagOf(pageA);
      if (d && d.running === null && (d.phases?.drive?.count ?? 0) >= 2 && (d.phases?.[LAST_CHECK]?.count ?? 0) >= 2
        && Object.keys(d.runs || {}).length === 0) break;
      await pageA.waitForTimeout(200);
    }
    const done = await diagOf(pageA);
    assert.equal(done.drive_halt, undefined, '両タブ完了後もdrive_haltなし');
    assert.equal(done.phases.drive.unfinished, 0, '両タブとも正常終了でunfinished=0');
    assert.ok(done.phases.drive.count >= 2, `両タブ分のdrive完了が数えられる（${done.phases.drive.count}）`);
    assert.equal(done.running, null);
    assert.deepEqual(Object.keys(done.runs || {}), []);
    assert.deepEqual(errors, [], '[2タブ同時進行] pageerror');
    await context.close();
  }
  console.log('PASS: 更新の途中で終わった記録があれば6時間は自動更新しない／手動は使える／終われば印が消える／2タブ同時進行で誤認しない（実ブラウザ・実ビルド）');
} finally {
  await browser.close();
  await new Promise(resolve => server.close(resolve));
}
