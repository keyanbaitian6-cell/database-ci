// メルヘンPC：台の数値は出ているのにグラフの欄（svg.today）だけが無いページを見分ける（2026-12-26、ベガス名掛丁で
// グラフが消え、取り込み窓が最初の台で待ち続けた）。20秒待っても出なければ graph_missing を返す。読み込み途中や
// 別の画面、あとからグラフが出たページは、グラフなしとしない。切り替えの判断は database/tests/test_meruhen_graphless.py。
// 対象サイトへは接続しない（すべて page.route で返す）。
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const overlay = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-c',
  'import json,browser_import as b; print(json.dumps(b.OVERLAY_JS))'],
  {cwd: new URL('../../database/', import.meta.url), encoding: 'utf8'}));

const url = rack => `https://meruhenworld.pt.teramoba2.com/saiwaichou/standgraph?dai_hall_id=821&rack_no=${rack}&target_date=2026-12-25`;
const numbers = rack => `<p>${rack}番台</p><select><option selected>2026/12/25</option></select><p>BB 1</p><p>総回転数 522</p><p>最大持玉 859</p>`;
const svg = '<svg class="today" viewBox="0 0 300 150" width="300" height="150"><g class="path-slump"><path d="M0 75 L300 35"/></g>' +
  '<g class="back-line-middle"><line y1="75"/></g><text class="info_soukaiten">522</text></svg>';

const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined});
try {
  const page = await browser.newPage({viewport: {width: 900, height: 850}});
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  let content = '';
  await page.route('**/*', route => route.fulfill({status: 200, contentType: 'text/html; charset=utf-8',
    body: `<html><head><meta charset="utf-8"></head><body>${content}</body></html>`}));
  const open = async (rack, body, tables_only = false) => {
    content = body;
    await page.goto(url(rack));
    await page.evaluate(tables_only => {
      window.pywebview = {api: {
        retry_page: async () => {}, progress: async () => JSON.stringify({text: ''}),
        machine_status: async () => JSON.stringify({status: []}), save_overlay_layout: async () => true,
        get_auto_capture: async () => ({enabled: true, seconds: 3.5, revision: 1, message: 'ON', tables_only,
          days: [], target_day: '2026-12-25', direction: 'top', manual_continuation: false}),
      }};
    }, tables_only);
    await page.evaluate(overlay);
    await page.waitForFunction(() => document.getElementById('database-auto-toggle')?.textContent.includes('ON'));
  };
  const probe = () => page.evaluate(() => window.__databaseAutoProbe());
  const later = () => page.evaluate(() => { const now = Date.now; Date.now = () => now() + 20001; });

  await open(448, numbers(448));
  assert.match((await probe()).error, /グラフがありません/, 'すぐには決めない');
  await later();
  const missing = await probe();
  assert.deepEqual([missing.kind, missing.store, missing.day, missing.rack, missing.displayed_day],
    ['graph_missing', 'saiwaichou', '2026-12-25', 448, '2026-12-25'], JSON.stringify(missing));

  // 待っているあいだにグラフが出たら、ふつうに取り込む。
  await open(449, numbers(449));
  await probe();
  await page.evaluate(html => document.body.insertAdjacentHTML('beforeend', html), svg);
  await later();
  assert.equal((await probe()).kind, 'graph');

  // 台の番号・数値が出ていない画面（読み込み途中・エラー・別の台）は、いくら待ってもグラフなしとしない。
  for (const body of ['', '<p>ただいま混み合っています</p>', '<p>450番台</p>', numbers(451)]) {
    await open(450, body);
    await probe();
    await later();
    const result = await probe();
    assert.equal(result.kind, undefined, body);
    assert.match(result.error, /グラフを検出できません/);
  }

  // 表だけのときは今までどおり、待たずに一覧へ戻る。
  await open(448, numbers(448), true);
  assert.equal((await probe()).kind, 'table_only_return');
  assert.deepEqual(errors, []);
  console.log('PASS: Meruhen PC tells a rack page without a graph from an unfinished page, after waiting 20s');
} finally {
  await browser.close();
}
