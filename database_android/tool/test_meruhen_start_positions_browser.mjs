import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const overlay = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-c',
  'import json, browser_import; print(json.dumps(browser_import.OVERLAY_JS))'],
{cwd: new URL('../../database/', import.meta.url), encoding: 'utf8'}));

const viewport = {width: 800, height: 560};
const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined});
try {
  const page = await browser.newPage({viewport});
  await page.route('**/*', route => route.fulfill({contentType: 'text/html', body: '<!doctype html><body></body>'}));
  await page.goto('http://127.0.0.1/saiwaichou/rack_info_kt/?kind_code=21');
  const day = '2026-11-27';
  await page.evaluate(day => {
    let state = {enabled: false, seconds: 3.5, direction: 'top', target_day: day, days: [day], revision: 0};
    window.starts = [];
    window.pywebview = {api: {
      get_auto_capture: async () => state,
      progress: async () => JSON.stringify({text: ''}),
      machine_status: async () => JSON.stringify({status: []}),
      set_auto_capture: async (enabled, seconds, selectedDay, direction) => {
        if (enabled) window.starts.push([direction, selectedDay]);
        state = {...state, enabled, seconds, direction: direction ?? state.direction,
          target_day: selectedDay, revision: state.revision + 1};
        return state;
      },
    }};
  }, day);
  await page.evaluate(overlay);

  for (const [label, direction] of [['17機種目から取り込む', 'seventeenth'], ['28機種目から取り込む', 'twenty-eighth']]) {
    const button = page.getByRole('button', {name: label, exact: true});
    const bounds = await button.boundingBox();
    assert.ok(bounds && bounds.y >= 0 && bounds.y + bounds.height <= viewport.height, label);
    await button.click();
    await page.waitForFunction(label => Array.from(document.querySelectorAll('button')).some(button =>
      button.textContent === label && button.disabled && button.getAttribute('aria-pressed') === 'true'), label);
    assert.deepEqual(await page.evaluate(() => window.starts.at(-1)), [direction, day]);
    assert.equal(await page.getByRole('button', {name: '上から取り込む', exact: true}).isDisabled(), true);
    await page.locator('#database-auto-toggle').click();
    await page.waitForFunction(label => Array.from(document.querySelectorAll('button')).some(button =>
      button.textContent === label && !button.disabled && button.getAttribute('aria-pressed') === 'true'), label);
  }
  assert.equal(await page.evaluate(() => window.starts.length), 2);

  // 「名掛丁のSAOを開く」（2026-12-27）：押した店の名前を渡す。
  await page.evaluate(() => { window.pywebview.api.open_sao = async store => { throw new Error('押した店:' + store); }; });
  await page.getByRole('button', {name: '名掛丁のSAOを開く', exact: true}).click();
  await page.waitForFunction(() => document.getElementById('database-capture-status').textContent.includes('押した店:vegasnakakecho'));

  // 「幸町のSAOを開く」：断られたら理由を出してとどまり、通ればそのページへ移る。
  const sao = page.getByRole('button', {name: '幸町のSAOを開く', exact: true});
  await page.evaluate(() => { window.pywebview.api.open_sao = async () => { throw new Error('自動取り込みをOFFにしてください'); }; });
  await sao.click();
  await page.waitForFunction(() => document.getElementById('database-capture-status').textContent.includes('OFFにしてください'));
  await page.evaluate(() => { window.pywebview.api.open_sao = async store => location.origin + '/' + store + '/standlist_pachi?target_date=2026-12-21'; });
  await sao.click();
  await page.waitForURL('**/standlist_pachi?target_date=2026-12-21');
  console.log('17・28機種目の開始、営業日の引き継ぎ、選択表示と運転中の操作制限を確認しました。');
} finally {
  await browser.close();
}
