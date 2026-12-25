// 閲覧専用の共有ページを隔離ブラウザで開き、2026-12-24 に直した・足したことを確かめる。
// ・スマホの「戻る」（履歴の戻る）で、カレンダーごと閉じずに開いた画面を1つずつ戻す。画面のボタンで閉じたときに履歴を余らせない。
// ・差枚もグラフも無い日は「勝率0%」「記録なし」ではなく平均回転数を出す。
// ・狭い画面で数字・日付が途中で切れない、カレンダーの見出しに店名が出る。
// ・「この日のまとめをコピー」で貼れる文になる。
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = process.env.SHARE_WEB_ROOT || fileURLToPath(new URL('../../share_viewer/', import.meta.url));
let pageLoads = 0;
const server = http.createServer(async (req, res) => {
  const pathname = new URL(req.url, 'http://x').pathname;
  if (pathname === '/before') { res.setHeader('content-type', 'text/html'); res.end('<p>before</p>'); return; }
  const local = path.resolve(root, pathname.replace(/^\/share\//, '') || 'index.html');
  if (!local.startsWith(path.resolve(root))) { res.writeHead(403).end(); return; }
  try {
    const body = await fs.readFile(local);
    if (local.endsWith('index.html')) pageLoads++;
    res.setHeader('content-type', local.endsWith('.mjs') ? 'text/javascript' : 'text/html; charset=utf-8');
    res.end(body);
  } catch { res.writeHead(404).end(); }
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const origin = `http://127.0.0.1:${server.address().port}`;

// 幸町：10/8・10/9 は差枚あり、10/10 は差枚・グラフ・最大持玉が1台も無い日（1台は大当たり0回＝マイナスと分かる台）。
const records = [];
for (let rack = 1000; rack < 1030; rack++) {
  const tail = rack % 10, base = {store: 'saiwaichou', machine: `機種${tail}`, rack, games: 4000 + rack, bb: 10, rb: 5};
  records.push({...base, day: '2026-10-08', jo_net: tail === 7 ? 800 : -200});
  records.push({...base, day: '2026-10-09', jo_net: tail === 0 ? 1000 : -100});
  records.push({...base, day: '2026-10-10', ...(rack === 1000 ? {games: 100, bb: 0, rb: 0} : {})});
}
records.push({store: 'nagamachiminami', day: '2026-10-09', machine: '長町', rack: 10, games: 1000, bb: 1, rb: 1, jo_net: 0});
const responses = {
  '': {format: 'database-backup', version: 1, exported_at: '2026-10-10T23:00:00+09:00', records},
  events: {format: 'database-events', version: 1, kind: 'meruhen', events: [
    {store: 'saiwaichou', day: '2026-10-09', name: '9のつく日', updated_at: '2026-10-01T10:00:00+09:00'}]},
  'pscube-events': {format: 'database-events', version: 1, kind: 'pscube', events: []},
};
const id = 'AKfycbTEST' + 'x'.repeat(40);

const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined, args: ['--no-sandbox']});
try {
  for (const width of [320, 393]) {
    const context = await browser.newContext({viewport: {width, height: 860}, isMobile: true, hasTouch: true, locale: 'ja-JP', timezoneId: 'Asia/Tokyo'});
    await context.clock.setFixedTime(new Date('2026-10-11T12:00:00+09:00'));
    await context.grantPermissions(['clipboard-read', 'clipboard-write'], {origin});
    await context.route('https://script.google.com/**', route => {
      const file = new URL(route.request().url()).searchParams.get('file') ?? '';
      route.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'},
        body: JSON.stringify(responses[file] ?? {error: 'no'})});
    });
    const page = await context.newPage();
    page.setDefaultTimeout(10000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(`${origin}/before`);
    await page.goto(`${origin}/share/index.html#s=${id}`);
    await page.waitForSelector('.grid', {timeout: 30000});
    await page.locator('.anchors [data-store="saiwaichou"]').click();
    const title = () => page.locator('.head-title').innerText();
    const closed = () => page.waitForSelector('.sheet', {state: 'detached'});
    const atBase = () => page.waitForFunction(() => !history.state?.shareLayer);
    const loads = pageLoads;

    // 見出し：カレンダーの上にも店名。最新営業日は「10/10（土）」で、途中で折れない。
    assert.equal(await page.locator('.cal-bar .cal-store').innerText(), '幸町');
    assert.match(await page.locator('[data-source-status]').innerText(), /最新営業日：10\/10（土）/);
    const lines = (selector) => page.locator(selector).evaluateAll(list => list.map(e => e.getClientRects().length + ':' + Math.round(e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight))));
    for (const v of await lines('.data-status .keep, .stat-detail .keep')) assert.equal(v, '1:1', '日付・台数を途中で折り返さない');

    // 差枚もグラフも無い日：マス・店舗比較・日の画面とも平均回転数。勝率0%・記録なしとは出さない。
    const cell = page.locator('[data-open="2026-10-10"]');
    const average = `${Math.round(records.filter(r => r.day === '2026-10-10').reduce((s, r) => s + r.games, 0) / 30).toLocaleString('en-US')}G`;
    assert.match(await cell.getAttribute('class'), /\bheat-games\b/);
    assert.equal(await cell.locator('.net').innerText(), average);
    assert.match(await cell.getAttribute('aria-label'), new RegExp(`平均${average}、差枚の記録なし`));
    assert.match(await page.locator('.cal-key').innerText(), /平均回転数（差枚なし）/);
    const card = await page.locator('[data-compare-card="saiwaichou"]').innerText();
    assert.match(card, new RegExp(`${average}\\s*平均回転数\\s*差枚なし`));
    assert.doesNotMatch(card, /記録なし|勝率/);
    assert.match(await page.locator('[data-month-rate]').innerText(), /2日分・6 \/ 60台プラス/, '月間勝率にも数えない');
    await cell.click();
    const only = await page.locator('.sheet').innerText();
    assert.match(only, new RegExp(`平均回転数\\s*${average}`));
    assert.match(only, /回転数TOP50[\s\S]*1029番[\s\S]*5,029G/);
    assert.doesNotMatch(only, /勝率|差枚がわかる/);
    await page.locator('[data-copy-day]').click();
    await page.waitForSelector('.toast');
    // Windows のクリップボードは改行を CRLF にして返すので、改行だけそろえて比べる。
    const gamesText = (await page.evaluate(() => navigator.clipboard.readText())).replaceAll('\r\n', '\n');
    assert.match(gamesText, /^幸町 2026\/10\/10（土）\n差枚：記録なし\n平均回転数：/);
    assert.doesNotMatch(gamesText, /プラス|勝率/);
    await page.locator('[data-close]').click();
    await closed();

    // 差枚のある日のコピー。クリップボードの許可が無い端末では古い方法で写す。
    await page.locator('[data-open="2026-10-09"]').click();
    await page.evaluate(() => {
      window.copiedByFallback = null;
      Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: () => Promise.reject(new Error('no'))}});
      document.execCommand = (name) => { window.copiedByFallback = name === 'copy' ? document.activeElement.value : null; return true; };
    });
    await page.locator('[data-copy-day]').click();
    await page.waitForFunction(() => window.copiedByFallback);
    assert.equal(await page.evaluate(() => window.copiedByFallback), ['幸町 2026/10/9（金）', 'イベント：9のつく日',
      '総差枚：+300枚（30台中30台分）', 'プラス：30台中3台（勝率10%）', '平均回転数：5,015G（30台）', '',
      '機種（合計差枚の多い順）', '1. 機種0 +3,000枚（3台）', '2. 機種1 -300枚（3台）', '3. 機種2 -300枚（3台）', '',
      '台（差枚の多い順）', '1. 1020番 機種0 +1,000枚', '2. 1010番 機種0 +1,000枚', '3. 1000番 機種0 +1,000枚',
      '4. 1029番 機種9 -100枚', '5. 1028番 機種8 -100枚'].join('\n'));
    assert.equal(await page.locator('.sheet textarea, body > textarea').count(), 0, '写すための欄を残さない');

    // 「戻る」：台のデータ → 機種の台一覧 → 日の画面 → カレンダー。ページは読み込み直さない。
    await page.locator('.sheet [data-machine-of]').first().click();
    await page.locator('.sheet [data-rack]').first().click();
    assert.match(await title(), /番台|台のデータ/);
    await page.goBack();
    assert.equal(await page.locator('.sheet #sheet-title').innerText(), '機種0');
    await page.goBack();
    assert.equal(await title(), 'その日のまとめ');
    await page.goBack();
    await closed();
    assert.equal(await page.locator('.grid').count(), 1, 'カレンダーは残る');
    assert.equal(await page.evaluate(() => document.body.style.overflow), '', 'カレンダーをまた動かせる');

    // 画面の「戻る」「閉じる」で閉じた分は履歴に残さない：開いて閉じるを繰り返しても、次の「戻る」1回で前のページへ。
    for (let i = 0; i < 3; i++) {
      await page.locator('[data-open="2026-10-09"]').click();
      await page.locator('.sheet [data-machine-of]').first().click();
      await page.locator('[data-back]').click();
      await page.locator('[data-close]').click();
      await closed();
    }
    await atBase();
    // 重ねた画面の外を押すと全部閉じる。その分の履歴も全部外す。
    await page.locator('[data-open="2026-10-09"]').click();
    await page.locator('.sheet [data-machine-of]').first().click();
    await page.locator('.sheet-backdrop').click({position: {x: 5, y: 5}});
    await closed();
    await atBase();
    // 「進む」では、閉じた画面は出さず、カレンダーのまま。
    await page.goForward().catch(() => {});
    await atBase();
    assert.equal(await page.locator('.sheet').count(), 0);

    // 月を押してカレンダーへ移ったときも、その月のまま。
    await page.locator('[data-year-open]').click();
    await page.locator('[data-month-jump="10"]').click();
    await closed();
    await atBase();
    assert.equal(await page.locator('.cal-ym').innerText(), '2026年10月');
    // 「月別・年間」のボタンはカレンダーより下にある（2026-12-25）。戻った位置で、変わった月のカレンダーが見える。
    await page.waitForTimeout(200);
    assert.ok(await page.locator('.cal-title').evaluate(e => { const r = e.getBoundingClientRect(); return r.top >= document.querySelector('.local-nav').getBoundingClientRect().bottom && r.bottom <= innerHeight; }), '月を押したらカレンダーの見出しが見える');

    // 日次学習の画面も「戻る」で閉じる。画面の「閉じる」なら履歴を余らせない。
    await page.locator('[data-daily-learning]').click();
    await page.waitForSelector('dialog.daily-sheet[open]');
    await page.goBack();
    await page.waitForSelector('dialog.daily-sheet', {state: 'detached'});
    await page.locator('[data-daily-learning]').click();
    await page.locator('[data-daily-close]').click();
    await page.waitForSelector('dialog.daily-sheet', {state: 'detached'});
    await atBase();

    // 末尾別：狭い画面でも平均回転数が切れない。
    await page.locator('[data-suffix-open]').click();
    await page.locator('select[data-sheet-day]').selectOption('2026-10-09');
    assert.match(await page.locator('.sheet .row[data-suffix="0"]').first().innerText(), /末尾0・3台・3件\s*平均 5,010G/);
    assert.deepEqual(await page.locator('.sheet .row[data-suffix] .machine').evaluateAll(list => list.filter(e => e.checkVisibility() && e.scrollWidth > e.clientWidth).map(e => e.innerText)), []);
    assert.equal(pageLoads, loads, 'ここまで、ページを読み込み直していない');

    // 画面を開いたまま再読み込みしても、残った履歴を片付けてカレンダーから始める（ページをもう1回読み込ませない）。
    await page.reload();
    await page.waitForSelector('.grid', {timeout: 30000});
    await atBase();
    assert.equal(pageLoads, loads + 1);
    await page.goBack();
    assert.equal(new URL(page.url()).pathname, '/before', '何も開いていないときの「戻る」は今までどおり前のページへ');
    assert.deepEqual(errors, []);
    await context.close();
  }
  console.log('PASS 共有ページの「戻る」・差枚の無い日・コピー');
} finally {
  await browser.close();
  server.close();
}
