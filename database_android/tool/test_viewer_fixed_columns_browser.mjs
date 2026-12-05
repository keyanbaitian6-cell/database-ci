// 合成データで閲覧ページを開き、右端まで送っても台番号と機種が同じ場所にあることを確かめる。
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';

const playwright = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const engine = process.env.VIEWER_TEST_ENGINE || 'chromium';
const root = path.resolve(process.env.VIEWER_WEB_ROOT || 'build/web');
const prefix = '/database-viewer/';
const mime = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.json': 'application/json', '.wasm': 'application/wasm'};
const server = http.createServer(async (request, response) => {
  const pathname = new URL(request.url, 'http://localhost').pathname;
  if (pathname === '/setup') {
    response.writeHead(200, {'content-type': mime['.html']}).end('<!doctype html>');
    return;
  }
  if (!pathname.startsWith(prefix)) {
    response.writeHead(404).end();
    return;
  }
  const file = path.resolve(root, pathname.slice(prefix.length) || 'index.html');
  if (!file.startsWith(root + path.sep)) {
    response.writeHead(404).end();
    return;
  }
  try {
    const data = await fs.readFile(file);
    response.writeHead(200, {'content-type': mime[path.extname(file)] || 'application/octet-stream'}).end(data);
  } catch {
    response.writeHead(404).end();
  }
});
const records = [
  [601, '試験の少数機種'], [602, '別の少数機種'],
  [701, '試験の主力機種'], [702, '試験の主力機種'], [703, '試験の主力機種'], [704, '試験の主力機種'],
].map(([rack, machine]) => ({rack, machine, day: '2026-10-19', store: 'nagamachiminami', games: 3400, bb: 15, rb: 10}));
const backup = {header: {format: 'database-backup', version: 1, source: 'pc'}, records};

let browser;
try {
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  const origin = 'http://127.0.0.1:' + server.address().port;
  browser = await playwright[engine].launch(engine === 'chromium'
    ? {executablePath: process.env.CHROMIUM_PATH || undefined, args: ['--no-sandbox']}
    : {});
  const page = await browser.newPage({viewport: {width: 393, height: 852}});
  page.setDefaultTimeout(12000);
  await page.route('https://script.google.com/**', route => route.abort());
  await page.goto(origin + '/setup');
  await page.evaluate(async data => {
    const db = await new Promise((resolve, reject) => {
      const request = indexedDB.open('database-viewer', 1);
      request.onupgradeneeded = () => request.result.createObjectStore('kv');
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    await new Promise((resolve, reject) => {
      const tx = db.transaction('kv', 'readwrite');
      tx.objectStore('kv').put(JSON.stringify(data), 'data');
      tx.objectStore('kv').put('meruhen', 'active_source');
      tx.oncomplete = resolve;
      tx.onerror = () => reject(tx.error);
    });
    db.close();
  }, backup);

  // Flutter の ListView は画面外の要素をアクセシビリティツリーから外す。
  // 次のホイール操作は、そのツリーにスクロールが反映されてから送る。
  function semanticsLayout(previous) {
    const current = Array.from(document.querySelectorAll('flt-semantics[id]'), element => {
      const {top, bottom} = element.getBoundingClientRect();
      return `${element.id}:${Math.round(top)}:${Math.round(bottom)}`;
    }).join('|');
    return previous === undefined ? current : current !== previous;
  }

  async function open(name, width) {
    await page.setViewportSize({width, height: 852});
    await page.goto(origin + prefix);
    const placeholder = page.locator('flt-semantics-placeholder');
    const home = page.getByText('database 閲覧', {exact: true});
    await placeholder.or(home).first().waitFor({state: 'attached', timeout: 60000});
    await placeholder.evaluateAll(elements => elements[0]?.click());
    await home.waitFor({timeout: 60000});
    const entry = page.getByRole('button', {name, exact: true}).last();
    // 一覧の左余白を指し、カードの内側でホイール操作を奪われないようにする。
    await page.mouse.move(8, 690);
    for (let n = 0; n < 25; n++) {
      const bounds = await entry.evaluateAll(([element]) => element?.getBoundingClientRect().toJSON());
      if (bounds && bounds.height > 0 && bounds.top >= 100 && bounds.bottom < 850) {
        await entry.click();
        await page.getByText('データ表示', {exact: true}).waitFor();
        return;
      }
      const before = await page.evaluate(semanticsLayout);
      await page.mouse.wheel(0, bounds && bounds.top < 100 ? -280 : 280);
      try {
        await page.waitForFunction(semanticsLayout, before);
      } catch (error) {
        throw new Error(`${width}px の「${name}」を探す途中で、一覧のスクロールが止まりました`, {cause: error});
      }
    }
    assert.fail(`${width}px の一覧で「${name}」ボタンが表示されませんでした`);
  }

  async function checkColumns({width, rack, machine, title}) {
    const rackRow = page.getByText(new RegExp('^' + rack + '\\b'));
    const games = page.getByText('G数', {exact: true});
    const bounds = await games.boundingBox();
    assert.ok(bounds && bounds.x < width, '左端ではG数列が見える');
    const fixed = [rackRow];
    if (title) fixed.push(page.getByText(title, {exact: true}).first());
    const before = [];
    for (const column of fixed) before.push(await column.boundingBox());
    assert.ok(before.every(box => box && box.width > 0), '固定列の見出しと台の行が表示される');
    const y = bounds.y + bounds.height / 2;
    await page.mouse.move(width - 30, y);
    await page.mouse.wheel(1600, 0);
    await page.waitForFunction(right => [...document.querySelectorAll('flt-semantics')].some(element => {
      if (element.textContent !== '点数') return false;
      const bounds = element.getBoundingClientRect();
      return bounds.left > 0 && bounds.right <= right;
    }), width - 16);
    for (const [i, column] of fixed.entries()) {
      assert.deepEqual(await column.boundingBox({timeout: 2000}), before[i], '右端でも固定列の位置と幅が同じ');
    }
    if (machine) assert.match(await rackRow.textContent(), new RegExp(machine));
    await rackRow.click();
    await page.getByText(rack + '番台', {exact: true}).waitFor();
  }

  for (const width of [320, 393]) {
    await open(/^バラエティ（2機種）/, width);
    await checkColumns({width, rack: 601, machine: '試験の少数機種'});
    await open('全機種の台一覧', width);
    await checkColumns({width, rack: 701, machine: '試験の主力機種'});
  }
  await open(/^試験の主力機種\s*4台/, 393);
  await checkColumns({width: 393, rack: 701, title: '試験の主力機種'});
  console.log(`${engine}: バラエティ・全機種の台一覧・機種別の横スクロールと台詳細を確認`);
} finally {
  await browser?.close();
  await new Promise(resolve => server.close(resolve));
}
