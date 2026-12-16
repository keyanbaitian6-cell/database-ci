// Build viewer_main.dart and stage_viewer.py before this browser test.
// 閲覧ページ（iPhone）で🌈を付け外しする（2026-10-11、RAINBOW.md「iPhoneから付ける」）。台の画面の
// 「🌈 付ける」で端末に保存して表示に入り、Apps Script へ {file: 'rainbow', marks} を送る。開き直しても残り、
// ほかの端末の🌈（?file=rainbow）も表示に入る。Googleのスクリプトは偽物（page.route）で、外へは出ない。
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
const script = 'https://script.google.com/macros/s/TEST_RAINBOW/exec';

const records = [];
for (const day of ['2026-10-09', '2026-10-10']) {
  for (let rack = 1085; rack < 1089; rack++) {
    records.push({store: 'nagamachiminami', day, machine: '化物語', rack, games: 3000, bb: 10, rb: 5, max_hold: 1000,
      graph_measurement: {baseline_y: 100, peak_y: 20, trough_y: 100, end_y: 40, curve: [[0, 100], [10, 20], [20, 40]]}});
  }
}
const meruhen = {header: {format: 'database-backup', version: 1, source: 'pc', exported_at: '2026-10-10T23:00:00+09:00'}, records};
// ほかの端末で 1086番台（10/10）に付けた🌈。
const shared = {rainbow: {format: 'database-rainbow', version: 1, marks: [
  {store: 'nagamachiminami', day: '2026-10-10', rack: 1086, on: true, updated_at: '2026-10-10T13:00:00.000Z'}]},
events: {format: 'database-events', version: 1, kind: 'meruhen', events: []}};
const posts = [];
let batchSupported=false;
let failPosts=false;

const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined, args: ['--no-sandbox']});
try {
  const context = await browser.newContext({viewport: {width: 393, height: 852}});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await context.route('https://script.google.com/**', route => {
    const request = route.request(), url = new URL(request.url());
    const headers = {'access-control-allow-origin': '*'};
    if (request.method() === 'POST') {
      posts.push(JSON.parse(request.postData()));
      const response = failPosts ? {ok: false, error: '合成の送信失敗'} : {ok: true, marks: 1, changed: 1};
      return route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(response)});
    }
    const file = url.searchParams.get('file');
    if(file==='diagnostic') return route.fulfill({status:200,contentType:'application/json',headers,body:JSON.stringify({format:'database-release',capabilities:batchSupported?['rainbow-storage-v2']:[]})});
    if (file && shared[file]) return route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(shared[file])});
    return route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify({error: 'この試験では閲覧用ファイルを返しません。'})});
  });
  await page.goto(origin + '/setup');
  await page.evaluate(async ({data, script}) => {
    localStorage.setItem('database-viewer-remote', script);
    const db = await new Promise((resolve, reject) => { const q = indexedDB.open('database-viewer', 1); q.onupgradeneeded = () => q.result.createObjectStore('kv'); q.onsuccess = () => resolve(q.result); q.onerror = () => reject(q.error); });
    await new Promise((resolve, reject) => { const tx = db.transaction('kv', 'readwrite'); tx.objectStore('kv').put(JSON.stringify(data), 'data'); tx.oncomplete = resolve; tx.onerror = () => reject(tx.error); }); db.close();
  }, {data: meruhen, script});
  const stored = () => page.evaluate(async () => {
    const db = await new Promise((resolve, reject) => { const q = indexedDB.open('database-viewer', 1); q.onsuccess = () => resolve(q.result); q.onerror = () => reject(q.error); });
    const get = key => new Promise((resolve, reject) => { const r = db.transaction('kv').objectStore('kv').get(key); r.onsuccess = () => resolve(r.result); r.onerror = () => reject(r.error); });
    const data = await get('data'), marks = await get('rainbow_marks');
    db.close();
    // 🌈の印は本体と別の 'rainbow_marks' に置く（2026-10-29）。本体の文字そのものも返す（書き直していないか）。
    return {...JSON.parse(data), rainbow_marks: JSON.parse(marks || '[]'), text: data};
  });
  async function home() {
    await page.goto(origin + prefix);
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    const p = page.locator('flt-semantics-placeholder'); if (await p.count()) await p.evaluate(e => e.click());
    await page.getByText('database 閲覧', {exact: true}).waitFor({timeout: 60000});
  }
  async function rack(number) {
    // 機種一覧のボタン（「化物語 4台・最高…」）だけを押す。上のまとめカードの「化物語 1088番台」の行ではない。
    // 一覧は見えているところしか作られないので、固定量ではなく、ボタンが出るまで少しずつ送る
    // （一覧の上にボタンが増えるたびに位置がずれて、試験が壊れていた。2026-11-17）。
    const button = page.getByRole('button', {name: /^化物語\s*\d+台・最高/}).last();
    await page.mouse.move(200, 700);
    for (let i = 0; i < 30 && !(await button.count()); i++) { await page.mouse.wheel(0, 500); await page.waitForTimeout(250); }
    await button.scrollIntoViewIfNeeded(); await button.click();
    await page.getByText('データ表示', {exact: true}).waitFor();
    // 🌈の付いた台は「1085🌈」と出るので、台番号で始まる文字で探す。
    await page.getByText(new RegExp(`^${number}`)).first().click();
  }
  await home();
  // 狙い台一覧（台番号順）のボタンが閲覧ページに出て、開ける（2026-11-17）。この試験の記録は判定できる機種がないので、
  // 「不調を意味しません」の説明が出る。開いたあとは読み込み直して元の画面から続ける。
  // 起動時のGoogleの更新と共有の取り込みが終わってから押す。このボタンは画面の外（下）にあり、画面の外のままでは
  // Flutterの画面を押せず、30秒で時間切れになることがあった（2026-11-18、同じビルドで9回中4回）。
  // 更新が終わるのを待ち、ボタンが画面の中に入るまでホイールで送ってから押す。
  await page.waitForFunction(() => { try { const l = JSON.parse(localStorage.getItem('database-viewer-diag')); return l?.phases?.drive?.count >= 1 && !l.running; } catch { return false; } }, null, {timeout: 60000});
  // 更新が終わったあとに、共有の🌈（1086番台）を取り込んで画面を組み直す。組み直しの最中にボタンの位置を
  // 測ると、ボタンが消えて30秒で時間切れになった（2026-11-18、CIの遅い機械）。🌈が端末に入るまで待ってから測る。
  for (let i = 0; i < 60 && !((await stored()).rainbow_marks || []).length; i++) await page.waitForTimeout(250);
  await page.waitForTimeout(500);
  const targets = page.getByRole('button', {name: '狙い台一覧（台番号順）'});
  await page.mouse.move(200, 600);
  for (let i = 0; i < 40; i++) {
    // 送っている間にボタンが画面の外へ出て消えることがあるので、測るのは短く待つだけにする（消えたら次の送りへ）。
    const box = await targets.count() ? await targets.first().boundingBox({timeout: 1000}).catch(() => null) : null;
    if (box && box.y > 120 && box.y + box.height < 800) break;
    await page.mouse.wheel(0, box && box.y <= 120 ? -200 : 200);
    await page.waitForTimeout(250);
  }
  await page.waitForTimeout(300);
  await targets.first().click();
  await page.getByText('不調を意味しません', {exact: false}).waitFor();
  await home();
  // ほかの端末の🌈（共有ファイル）が端末の内容に入る。
  for (let i = 0; i < 60 && !((await stored()).rainbow_marks || []).length; i++) await page.waitForTimeout(250);
  assert.deepEqual((await stored()).rainbow_marks.map(m => [m.rack, m.on]), [[1086, true]]);
  // 共有の🌈を取り込んでも、付け外ししても、本体（数十MBになる）は書き直さない（2026-10-29、iPhoneで落ちた）。
  const original = JSON.stringify(meruhen);
  assert.equal((await stored()).text, original, '共有の🌈の取り込みで本体を書き直さない');
  await rack(1085);
  const toggle = page.getByRole('button', {name: '🌈 付ける', exact: true});
  await toggle.waitFor();
  await toggle.click();
  await page.getByRole('button', {name: '🌈 外す', exact: true}).waitFor();
  await page.getByText('1085番台 🌈', {exact: true}).waitFor();
  for (let i = 0; i < 40 && !posts.length; i++) await page.waitForTimeout(250);
  assert.equal((await stored()).text, original, '🌈の付け外しで本体を書き直さない');
  assert.ok((await stored()).rainbow_marks.some(m => m.rack === 1085 && m.day === '2026-10-10' && m.on === true), '端末の印に入る');
  const sent = posts.at(-1);
  assert.equal(sent.file, 'rainbow');
  assert.ok(sent.marks.some(m => m.rack === 1085 && m.day === '2026-10-10' && m.on === true && /T/.test(m.updated_at)), JSON.stringify(sent));
  assert.ok(sent.marks.some(m => m.rack === 1086), '前の印もまとめて送る（送れなかった分も届く）');
  // 開き直しても残る。外すと false を送る。
  await home(); await rack(1085);
  await page.getByText('1085番台 🌈', {exact: true}).waitFor();
  const before = posts.length;
  await page.getByRole('button', {name: '🌈 外す', exact: true}).click();
  await page.getByRole('button', {name: '🌈 付ける', exact: true}).waitFor();
  for (let i = 0; i < 40 && posts.length === before; i++) await page.waitForTimeout(250);
  assert.ok(posts.slice(before).some(p => p.marks.some(m => m.rack === 1085 && m.on === false)));
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, 'no page overflow');
  // 独立保存が5,000件を超えても、実際の画面から分割して全件を送る。
  await page.evaluate(async () => {
    const db=await new Promise((resolve,reject)=>{const q=indexedDB.open('database-viewer',1);q.onsuccess=()=>resolve(q.result);q.onerror=()=>reject(q.error);});
    const tx=db.transaction('kv','readwrite'), store=tx.objectStore('kv'), get=store.get('rainbow_marks');
    get.onsuccess=()=>store.put(JSON.stringify([...JSON.parse(get.result),...Array.from({length:5001},(_,i)=>({store:'nagamachiminami',day:'2026-01-01',rack:60000+i,on:false,updated_at:'2026-10-01T00:00:00Z'}))]),'rainbow_marks');
    await new Promise((resolve,reject)=>{tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});db.close();
  });
  const largeStart=posts.length;
  await page.getByRole('button',{name:'🌈 付ける',exact:true}).click();
  await page.getByText(/5,000件を超える🌈の共有にはGoogleスクリプトの更新/).last().waitFor();
  assert.equal(posts.length,largeStart,'旧Googleへ大量の分割送信をしない');
  assert.equal((await stored()).rainbow_marks.length,5003,'端末には全件残る');
  batchSupported=true;
  await page.getByRole('button',{name:'🌈 外す',exact:true}).click();
  for(let i=0;i<80 && posts.length<largeStart+2;i++) await page.waitForTimeout(100);
  const batches=posts.slice(largeStart);
  assert.deepEqual(batches.map(p=>p.marks.length),[5000,3]);
  assert.equal(new Set(batches.flatMap(p=>p.marks).map(m=>`${m.store}|${m.day}|${m.rack}`)).size,5003);
  assert.equal((await stored()).text,original,'分割送信でも本体を変更しない');

  // 05：タブAが印を読み終えたあと、保存する直前にタブBが別の台の印と同じ台の解除を保存する。
  const peer = await context.newPage();
  await peer.goto(origin + '/setup');
  const peerAt = new Date(Date.now() + 60000).toISOString();
  await page.exposeFunction('writePeerRainbow', () => peer.evaluate(async updatedAt => {
    const db = await new Promise((resolve, reject) => {
      const request = indexedDB.open('database-viewer', 1);
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    try {
      const tx = db.transaction('kv', 'readwrite'), store = tx.objectStore('kv');
      const get = store.get('rainbow_marks');
      get.onsuccess = () => {
        const marks = JSON.parse(get.result).filter(m => !(m.day === '2026-10-10' && m.rack === 1085));
        marks.push(
          {store:'nagamachiminami',day:'2026-10-10',rack:1085,on:false,updated_at:updatedAt},
          {store:'nagamachiminami',day:'2026-10-10',rack:1087,on:true,updated_at:updatedAt},
        );
        store.put(JSON.stringify(marks), 'rainbow_marks');
      };
      await new Promise((resolve, reject) => {
        tx.oncomplete = resolve;
        tx.onerror = tx.onabort = () => reject(tx.error);
      });
    } finally { db.close(); }
  }, peerAt));
  await page.evaluate(() => {
    const name = typeof window.databaseViewer.saveMarksIf === 'function' ? 'saveMarksIf' : 'saveMarks';
    const save = window.databaseViewer[name].bind(window.databaseViewer);
    let injected = false;
    window.databaseViewer[name] = async (...args) => {
      if (!injected) { injected = true; await window.writePeerRainbow(); }
      return save(...args);
    };
  });
  failPosts = true;
  await page.getByRole('button', {name:'🌈 付ける', exact:true}).click();
  await page.getByText(/PCへは送れませんでした.*合成の送信失敗/).last().waitFor();
  for (const reload of [false, true]) {
    if (reload) await home();
    const snapshot = await stored();
    const marks = snapshot.rainbow_marks.filter(m => m.day === '2026-10-10');
    assert.ok(marks.some(m => m.rack === 1087 && m.on), '05：未送信の別タブの印を維持');
    const edited = marks.find(m => m.rack === 1085);
    assert.equal(edited?.on, true, `05：同じ台を付け直す（再読み込み=${reload}）`);
    assert.ok(Date.parse(edited.updated_at) > Date.parse(peerAt),
      `05：直前の解除より新しく保存（解除=${peerAt}、付け直し=${edited.updated_at}）`);
    assert.equal(snapshot.text, original, '05：競合時も本体を再保存しない');
  }
  await peer.close();
  assert.deepEqual(errors, []);
  console.log('PASS: viewer rack page 🌈 toggle saves on the device, posts {file: rainbow}, survives reload, pulls other devices\' marks');
  await context.close();
} finally {
  await browser.close();
  await new Promise(resolve => server.close(resolve));
}
