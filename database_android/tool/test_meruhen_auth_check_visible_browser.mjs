// 規約の画面では、サイトが窓の右下に認証のチェック（Cloudflare、300×65、端から10px）を出す。PCの取り込みカード
// （browser_import.OVERLAY_JS）がその上に重なり、利用者がチェックを見つけられなかった（2026-12-22・12-24、長町南・幸町）。
// 偽のページで、チェックが隠れないこと・ほかの画面のカードは今までどおりなことを確かめる。サイトには触れない。
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const overlay = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-c',
  'import json, browser_import; print(json.dumps(browser_import.OVERLAY_JS))'],
{cwd: new URL('../../database/', import.meta.url), encoding: 'utf8'}));

const TERMS = '<!doctype html><body style="margin:0"><h1>利用規約</h1><button id="agree">同意する</button><script>'
  + "document.getElementById('agree').onclick = event => { event.target.textContent = '認証中…'; setTimeout(() => {"
  + "const box = document.createElement('div'); box.id = 'check';"
  + "box.style.cssText = 'position:fixed;right:10px;bottom:10px;width:300px;height:65px;background:#fff;z-index:2147483647';"
  + 'document.body.append(box); }, 200); };</script></body>';
const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined});
const errors = [];

async function open(path, viewport, layout) {
  const page = await browser.newPage({viewport});
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/*', route => route.fulfill({contentType: 'text/html; charset=utf-8', body: TERMS}));
  await page.goto('https://meruhenworld.pt.teramoba2.com' + path);
  await page.evaluate(layout => {
    window.saved = [];
    window.__databaseLayout = layout;
    window.pywebview = {api: {
      get_auto_capture: async () => ({enabled: true, seconds: 3.5, direction: 'top', target_day: '2026-12-23',
        days: ['2026-12-23'], revision: 1, message: 'ON・待機'}),
      progress: async () => JSON.stringify({text: '2026-12-23　長町南 344/356台・幸町 532/532台・ベガス名掛丁 256/256台'}),
      machine_status: async () => JSON.stringify({status: []}),
      save_overlay_layout: async raw => { window.saved.push(raw); return true; },
    }};
  }, layout);
  await page.evaluate(overlay);
  await page.waitForFunction(() => document.getElementById('database-overlay').textContent.includes('344/356台'));
  await page.waitForTimeout(150);
  return page;
}
const card = page => page.locator('#database-overlay').boundingBox();

try {
  // 利用者の窓（倍率1.75で上から下まで届く）・一括の小さい窓・下のほうへ動かしてあるカード
  for (const [name, path, viewport, layout] of [
    ['利用者の窓', '/nagamachiminami/protection_redirect', {width: 1310, height: 950}, {left: 926, top: 4, scale: 1.75}],
    ['小さい窓', '/saiwaichou/protection_redirect', {width: 620, height: 480}, {left: 400, top: 4, scale: 1}],
    ['下へ動かしたカード', '/nagamachiminami/protection_redirect', {width: 1310, height: 950}, {left: 1000, top: 700, scale: 1}],
  ]) {
    const page = await open(path, viewport, layout);
    // 自動取り込みの待ちの文は、この画面で何をすればよいかを書く（2026-12-24）。
    assert.match(await page.evaluate(() => window.__databaseAutoWaitReason().error), /確認画面で待機中。「同意する」を押し/);
    await page.locator('#agree').click();
    await page.waitForSelector('#check');
    // チェックは端から中央まで、どこも隠れていない（カードと同じ重なり順でも、位置が重ならないことを見る）。
    const check = await page.locator('#check').boundingBox(), box = await card(page);
    assert.ok(box.y + box.height <= check.y || box.x + box.width <= check.x,
      `${name}：カード（下端 ${Math.round(box.y + box.height)}）が認証のチェック（上端 ${check.y}）を隠している`);
    // カードは窓の中にあり、停止ボタンも見えたまま。中身は隠さず、入りきらない分はスクロールで届く。
    assert.ok(box.x >= 0 && box.y >= 0 && box.x + box.width <= viewport.width, `${name}：窓の外に出ている`);
    const stop = await page.locator('#database-auto-toggle').boundingBox();
    assert.ok(stop.y >= box.y && stop.y + stop.height <= box.y + box.height, `${name}：停止ボタンが見えない`);
    await page.locator('#database-browser-retry').scrollIntoViewIfNeeded();
    assert.ok(await page.locator('#database-browser-retry').isVisible());
    // よけた位置は覚えない（次の画面では元の位置と大きさに戻る）。
    assert.deepEqual(await page.evaluate(() => window.saved), [], `${name}：よけた位置を保存した`);
    // 大きくしても隠れない。
    for (let i = 0; i < 3; i++) await page.locator('#database-overlay button[title="大きくする"]').click();
    await page.waitForTimeout(150);
    const large = await card(page);
    assert.ok(large.y + large.height <= check.y, `${name}：大きくしたカードが認証のチェックを隠している`);
    // 手で右下へ動かしても、チェックの上には重ならない。
    const grip = await page.locator('#database-overlay span', {hasText: 'ドラッグで移動'}).boundingBox();
    await page.mouse.move(grip.x + 5, grip.y + 5);
    await page.mouse.down();
    await page.mouse.move(viewport.width - 5, viewport.height - 5, {steps: 4});
    await page.mouse.up();
    const moved = await card(page);
    assert.ok(moved.y + moved.height <= check.y, `${name}：動かしたカードが認証のチェックを隠している`);
    await page.close();
  }

  // ふつうの画面は今までどおり：窓の下まで使い、置いた位置から動かさない。
  const wide = await open('/nagamachiminami/rack_info', {width: 1310, height: 950}, {left: 926, top: 4, scale: 1.75});
  const full = await card(wide);
  assert.ok(full.y + full.height > 860, `ふつうの画面のカードが短くなった（下端 ${full.y + full.height}）`);
  assert.doesNotMatch(await wide.evaluate(() => (window.__databaseAutoWaitReason() || {error: ''}).error), /「同意する」を押し/);
  await wide.locator('#database-overlay button[title="大きくする"]').click();
  await wide.waitForTimeout(150);
  const grown = await card(wide);
  assert.ok(grown.y + grown.height <= 950, `大きくしたカードが窓の下にはみ出した（下端 ${grown.y + grown.height}）`);
  await wide.close();
  const low = await open('/nagamachiminami/rack_info', {width: 1310, height: 950}, {left: 300, top: 120, scale: 1});
  assert.ok(Math.abs((await card(low)).y - 120) < 2, 'ふつうの画面のカードの位置が変わった');
  await low.close();
  assert.deepEqual(errors, []);
  console.log('規約の画面で認証のチェックが隠れず、ふつうの画面のカードは変わらないことを確認しました。');
} finally {
  await browser.close();
}
