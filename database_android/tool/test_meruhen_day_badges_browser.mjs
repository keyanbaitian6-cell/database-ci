import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const overlay = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-c',
  'import json, browser_import; print(json.dumps(browser_import.OVERLAY_JS))'],
{cwd: new URL('../../database/', import.meta.url), encoding: 'utf8'}));
const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined});
try {
  const page = await browser.newPage();
  await page.route('**/*', route => route.fulfill({contentType: 'text/html', body:
    '<!doctype html><body><a href="/saiwaichou/standlist_slot/?kind_code=21&machine_name=甲">甲</a></body>'}));
  await page.goto('http://127.0.0.1/saiwaichou/rack_info_kt/?kind_code=21');
  await page.evaluate(() => {
    let state = {enabled: false, seconds: 3.5, direction: 'top', target_day: '2026-12-01',
      days: ['2026-12-01', '2026-11-30'], revision: 0};
    window.staleBadges = [];
    window.pywebview = {api: {
      get_auto_capture: async () => state,
      progress: async () => JSON.stringify({text: state.target_day + ' 進捗'}),
      machine_status: async () => {
        const result = JSON.stringify({day: state.target_day, status: [{done: 1, total: 1}]});
        if (state.target_day === '2026-12-01') return await new Promise(resolve => window.staleBadges.push(() => resolve(result)));
        return result;
      },
      set_target_day: async day => (state = {...state, target_day: day, revision: state.revision + 1}),
    }};
  });
  await page.evaluate(overlay);
  await page.waitForFunction(() => document.querySelector('#database-auto-day')?.value === '2026-12-01');
  await page.locator('#database-auto-day').selectOption('2026-11-30');
  await page.waitForFunction(() => document.querySelector('.database-badge')?.textContent.includes('11/30 済 1/1'));
  assert.ok(await page.getByText('2026-11-30 進捗', {exact: true}).isVisible());
  await page.evaluate(() => window.staleBadges.forEach(resolve => resolve()));
  assert.match(await page.locator('.database-badge').textContent(), /11\/30 済 1\/1/);
  console.log('過去日へ切り替えると進捗とバッジが更新され、遅れて届いた旧日の結果では戻らないことを確認しました。');
} finally {
  await browser.close();
}
