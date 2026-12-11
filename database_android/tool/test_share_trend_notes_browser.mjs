// 共有カレンダー専用のイベント・特定日参考メモ（2026-12-03）を隔離ブラウザで確かめる。
// 3店舗それぞれの今日・明日参考メモ、折りたたみ一覧、日詳細シート・イベント比較シート内の表示と、320/393/1280px で横はみ出ししないこと。
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');

const root = process.env.SHARE_WEB_ROOT || fileURLToPath(new URL('../../share_viewer/', import.meta.url));
const server = http.createServer(async (req, res) => {
  const name = new URL(req.url, 'http://x').pathname.replace(/^\/share\//, '') || 'index.html';
  const local = path.resolve(root, name);
  if (!local.startsWith(path.resolve(root))) { res.writeHead(403).end(); return; }
  try {
    const body = await fs.readFile(local);
    res.setHeader('content-type', local.endsWith('.mjs') ? 'text/javascript' : local.endsWith('.json') ? 'application/json' : 'text/html; charset=utf-8');
    res.end(body);
  } catch { res.writeHead(404).end(); }
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const origin = `http://127.0.0.1:${server.address().port}`;
const pageUrl = `${origin}/share/index.html`;

// 今日＝2026-12-04（金）、明日＝2026-12-05（土・5のつく日）に固定する。
const FIXED_NOW = Date.parse('2026-12-04T12:00:00+09:00');

const meruhen = {
  format: 'database-backup', version: 1, exported_at: '2026-12-04T07:00:00+09:00',
  records: [
    {store: 'nagamachiminami', day: '2026-12-04', machine: 'Lテスト機種', rack: 101, games: 4000, bb: 15, rb: 10, jo_net: 1200},
    {store: 'saiwaichou', day: '2026-12-04', machine: 'SマイジャグラーVKD', rack: 201, games: 5000, bb: 20, rb: 15, jo_net: 800},
    {store: 'saiwaichou', day: '2026-12-30', machine: 'SキングハナハナSP-30', rack: 301, games: 8000, bb: 35, rb: 25, jo_net: 2400},
  ],
  date_events: [
    {store: 'nagamachiminami', day: '2026-12-04', name: 'バラエティ', updated_at: '2026-12-03T12:00:00+09:00'},
    {store: 'saiwaichou', day: '2026-12-30', name: '華の日', updated_at: '2026-12-29T12:00:00+09:00'},
  ],
  day_summaries: [],
};
const pscube = {
  format: 'pscube-viewer', version: 1, exported_at: '2026-12-04T07:00:00+09:00', machines: [],
  records: [
    {store: 'c740601', rate: '20', day: '2026-12-04', machine: 'マイジャグラーV', rack: 1323, games: 6000, bb: 25, rb: 20, net_medals: 1500},
  ],
};
const pscubeEvents = {
  format: 'database-events', version: 1, kind: 'pscube',
  events: [
    {store: 'c740601', rate: '20', day: '2026-12-04', name: 'スロセレ', updated_at: '2026-12-03T12:00:00+09:00'},
    {store: 'c740601', rate: '20', day: '2026-12-06', name: '整列ドリラー取材', updated_at: '2026-12-05T12:00:00+09:00'},
    {store: 'c740601', rate: '20', day: '2026-12-07', name: '整列ドリラー取材', updated_at: '2026-12-06T12:00:00+09:00'},
    {store: 'c740601', rate: '20', day: '2026-12-08', name: '大和の神（月読命）', updated_at: '2026-12-07T12:00:00+09:00'},
  ],
};
const birthdays = {entries: [{month: 12, day: 7, name: 'テストキャラ', work: 'テスト作品'}]};
const responses = {
  '': meruhen,
  pscube,
  events: {format: 'database-events', version: 1, kind: 'meruhen', events: []},
  'pscube-events': pscubeEvents,
  rainbow: {marks: []},
  'event-history': {format: 'database-event-history', version: 1, base: {version: 2, store: 'nagamachiminami', symbols: ['😀'], weeks: []}},
};
const id = 'AKfycbTREND' + 'x'.repeat(39);

const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined, args: ['--no-sandbox']});
try {
  for (const width of [320, 393, 1280]) {
    const context = await browser.newContext({viewport: {width, height: 860}});
    await context.clock.setFixedTime(FIXED_NOW);
    await context.route('**/character_birthdays.json*', route =>
      route.fulfill({contentType: 'application/json', body: JSON.stringify(birthdays)}));
    await context.route('https://script.google.com/**', route => {
      const file = new URL(route.request().url()).searchParams.get('file') || '';
      return route.fulfill({contentType: 'application/json', body: JSON.stringify(responses[file] ?? {})});
    });
    const page = await context.newPage();
    await page.goto(`${pageUrl}#s=${id}`);

    // 1. 長町南（初期表示）：今日の「バラエティ」が今日・明日参考メモに表示され、折りたたみガイドもある
    const upcoming = page.locator('[data-upcoming-trend-notes]');
    await upcoming.waitFor();
    assert.match(await upcoming.innerText(), /今日 12\/4（金）/);
    assert.match(await upcoming.innerText(), /バラエティ週/);
    assert.match(await upcoming.innerText(), /採点・翌日候補には入っていません/);

    const guide = page.locator('[data-store-trend-guide]');
    await guide.locator('summary').click();
    assert.match(await guide.innerText(), /新しい施策の導入日/);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth), `長町南トップで横はみ出し（${width}px）`);

    // 2. 幸町へ切替：明日 12/5（土）の「5のつく日」「土日（ハナハナ注意）」が自動表示され、12/30 シートで華の日メモが出る
    await page.getByRole('button', {name: '幸町'}).click();
    assert.match(await upcoming.innerText(), /明日 12\/5（土）/);
    assert.match(await upcoming.innerText(), /5のつく日（前向き検証中）/);
    assert.match(await upcoming.innerText(), /土日（ハナハナ注意）/);
    await page.locator('[data-open="2026-12-30"]').click();
    const sheetNote = page.locator('.sheet [data-event-trend-note]');
    await sheetNote.waitFor();
    assert.match(await sheetNote.innerText(), /毎月30日／華の日/);
    assert.match(await sheetNote.innerText(), /59\.7%/);
    assert.ok(await page.locator('.sheet').evaluate(e => e.scrollWidth <= e.clientWidth), `幸町シートで横はみ出し（${width}px）`);
    await page.getByRole('button', {name: '閉じる'}).click();
    await page.waitForSelector('.sheet', {state: 'detached'});

    // 3. P-STATIONへ切替：今日スロセレ＋明日5のつく日、さらに記録のない未来イベント日（12/6 整列、12/8 大和の神）と誕生日重複日（12/7）で参考メモが出る
    await page.getByRole('button', {name: 'P-STATION', exact: true}).click();
    assert.match(await upcoming.innerText(), /スロセレ（前向き検証中）/);
    assert.match(await upcoming.innerText(), /5のつく日／進撃/);
    await page.locator('[data-event-open="2026-12-06"]').click();
    await sheetNote.waitFor();
    assert.match(await sheetNote.innerText(), /整列ドリラー取材（前向き検証中）/);
    assert.match(await sheetNote.innerText(), /設置ちょうど3台機種の全台系が4\/27/);
    assert.ok(await page.locator('.sheet').evaluate(e => e.scrollWidth <= e.clientWidth), `P-STATIONイベント比較シートで横はみ出し（${width}px）`);
    await page.getByRole('button', {name: '閉じる'}).click();
    await page.waitForSelector('.sheet', {state: 'detached'});

    await page.locator('[data-event-open="2026-12-08"]').click();
    await sheetNote.waitFor();
    assert.match(await sheetNote.innerText(), /大和の神（DMM・公開レポ参考）/);
    assert.ok(await page.locator('.sheet').evaluate(e => e.scrollWidth <= e.clientWidth), `大和の神シートで横はみ出し（${width}px）`);
    await page.getByRole('button', {name: '閉じる'}).click();
    await page.waitForSelector('.sheet', {state: 'detached'});

    await page.locator('[data-birthday-open="2026-12-07"]').click();
    await sheetNote.waitFor();
    assert.match(await sheetNote.innerText(), /整列ドリラー取材（前向き検証中）/);
    assert.ok(await page.locator('.sheet').evaluate(e => e.scrollWidth <= e.clientWidth), `誕生日重複シートで横はみ出し（${width}px）`);
    await page.getByRole('button', {name: '閉じる'}).click();
    await context.close();
  }
} finally {
  await browser.close();
  server.close();
}
console.log('OK: share trend notes browser test passed (320/393/1280px)');
