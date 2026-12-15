// Build viewer_main.dart and stage_viewer.py before this browser test.
// #1 回帰確認（2026-12-11）：ビルドした閲覧ページ（build/web）の実際の「日次学習・採用中の候補」ボタンから、
// v2（?file=daily-learning-v2）を先に読んでベガス名掛丁の候補台番号を出し、v2がエラーなら今までの読み方
// （?file=daily-learning）へ戻って既存店の候補を出すこと、またAndroid用の歯車ボタンを出さないことを確かめる。
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import {readFileSync} from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import {fileURLToPath} from 'node:url';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = process.env.VIEWER_WEB_ROOT || fileURLToPath(new URL('../build/web/', import.meta.url));
const prefix = '/database-viewer/';

// 閲覧用スクリプトと同じ射影関数で応答を作る（古い読み方は名掛丁を外し、v2は残す）。
const projSrc = readFileSync(new URL('./daily_learning_projection.js', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const projCtx = vm.createContext({});
vm.runInContext(projSrc, projCtx);

const rawDaily = {
  format: 'daily-learning',
  version: 1,
  updated_at: '2026-12-11T01:38:00+09:00',
  status: '長町南：12/11の事前予測は保存済みです／ベガス名掛丁：12/11の事前予測を固定保存しました',
  days: [{
    target: '2026-12-11',
    input_day: '2026-12-10',
    saved_at: '2026-12-11T01:38:00+09:00',
    version: 'v5',
    groups: [
      {
        store: 'nagamachiminami', name: 'L北斗の拳', active: 'current', status: '学習済み・将来成績を比較中',
        selected: [['nagamachiminami', '', 'L北斗の拳', 101]],
        current: [['nagamachiminami', '', 'L北斗の拳', 101]],
        learned: [['nagamachiminami', '', 'L北斗の拳', 101]],
      },
      {
        store: 'vegasnakakecho', name: 'ﾏｲｼﾞｬｸﾞﾗｰV', active: 'current', status: '学習データ不足・従来方式',
        selected: [['vegasnakakecho', '', 'ﾏｲｼﾞｬｸﾞﾗｰV', 525]],
        current: [['vegasnakakecho', '', 'ﾏｲｼﾞｬｸﾞﾗｰV', 525]],
        learned: [['vegasnakakecho', '', 'ﾏｲｼﾞｬｸﾞﾗｰV', 525]],
      },
    ],
  }],
};
const v2Daily = projCtx.projectDailyLearning(rawDaily, true);
const legacyDaily = projCtx.projectDailyLearning(rawDaily, false);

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
const script = 'https://script.google.com/macros/s/TEST_VIEWER_DAILY/exec';

function makeBackup(store, rack) {
  return {
    header: {format: 'database-backup', version: 1, source: 'pc', exported_at: '2026-12-11T00:10:00+09:00'},
    records: [{
      store, day: '2026-12-10', machine: 'マイジャグラーV', rack, games: 4000, bb: 18, rb: 12, max_hold: 1200,
      graph_measurement: {baseline_y: 200.5, peak_y: 110.5, trough_y: 200.5, end_y: 130.5, curve: [[0, 200.5], [100, 130.5]]},
    }],
    date_events: [],
  };
}

async function labels(page) {
  return page.evaluate(() => [...document.querySelectorAll('flt-semantics')]
    .map(e => e.getAttribute('aria-label') || e.textContent || ''));
}

async function waitSeen(page, pattern, what) {
  for (let i = 0; i < 80; i++) {
    if ((await labels(page)).some(l => pattern.test(l))) return;
    await page.waitForTimeout(250);
  }
  console.error('閲覧ページ日次学習試験の診断', JSON.stringify({what, labels: await labels(page)}));
  assert.fail(`表示されませんでした: ${what}`);
}

const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined, args: ['--no-sandbox']});
try {
  async function runScenario({store, rack, legacyScriptOnly, expectCalls, expectRackText, expectStatusText}) {
    const context = await browser.newContext({viewport: {width: 393, height: 1000}});
    const page = await context.newPage();
    // 2026-12-11 09:00 JST に固定し、対象日 2026-12-11 が初期選択されるようにする。
    await page.clock.setFixedTime(new Date('2026-12-11T00:00:00Z'));
    const errors = [];
    const dailyCalls = [];
    page.on('pageerror', e => errors.push(e.message));
    const backup = makeBackup(store, rack);

    await context.route('https://script.google.com/**', route => {
      const url = new URL(route.request().url());
      const file = url.searchParams.get('file');
      const headers = {'access-control-allow-origin': '*'};
      const send = obj => route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(obj)});
      if (file === 'daily-learning-v2') {
        dailyCalls.push(file);
        return send(legacyScriptOnly ? {error: '指定できないファイルです。'} : v2Daily);
      }
      if (file === 'daily-learning') {
        dailyCalls.push(file);
        return send(legacyDaily);
      }
      if (file === 'events') return send({format: 'database-events', version: 1, kind: 'meruhen', events: []});
      if (file === 'rainbow') return send({format: 'database-rainbow', version: 1, marks: []});
      if (file === 'event-candidates') return send({error: 'まだありません'});
      if (url.searchParams.get('check') === '1') return send({format: 'drive-check', version: 'v1', name: 'database-viewer.json'});
      return send(backup);
    });

    await page.goto(origin + '/setup');
    await page.evaluate(async ({data, script}) => {
      localStorage.setItem('database-viewer-remote', script);
      const db = await new Promise((resolve, reject) => {
        const q = indexedDB.open('database-viewer', 1);
        q.onupgradeneeded = () => q.result.createObjectStore('kv');
        q.onsuccess = () => resolve(q.result);
        q.onerror = () => reject(q.error);
      });
      await new Promise((resolve, reject) => {
        const tx = db.transaction('kv', 'readwrite');
        tx.objectStore('kv').put(JSON.stringify(data), 'data');
        tx.objectStore('kv').put('meruhen', 'active_source');
        tx.oncomplete = resolve;
        tx.onerror = () => reject(tx.error);
      });
      db.close();
    }, {data: backup, script});

    await page.goto(origin + prefix + '?semantics');
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    const placeholder = page.locator('flt-semantics-placeholder');
    if (await placeholder.count()) await placeholder.evaluate(e => e.click());
    await page.getByText('database 閲覧', {exact: true}).waitFor({timeout: 60000});
    // 起動時の Drive 確認が終わってから押す（画面の組み直しと重なって取りこぼさないため）。
    await page.waitForFunction(() => {
      try {
        const l = JSON.parse(localStorage.getItem('database-viewer-diag'));
        return l?.phases?.drive?.count >= 1 && !l.running;
      } catch { return false; }
    }, null, {timeout: 60000});
    await page.waitForTimeout(300);

    const button = page.getByRole('button', {name: '日次学習・採用中の候補'}).first();
    await button.waitFor({timeout: 30000});
    await button.click();

    // ホーム画面の翌日候補にも同じ台番号が出るので、台番号だけでは日次学習の画面を開いたかが分からない（2026-12-15、
    // 全体ゲートの負荷で読み込みより先に下の照合へ進み、読み込みの記録が空で落ちた）。読み込みがそろうまで待ち、
    // 日次学習の画面にしか出ない見出し（店・対象日の保存済み候補）を確かめてから台番号を見る。
    for (let i = 0; i < 80 && dailyCalls.length < expectCalls.length; i++) await page.waitForTimeout(250);
    await waitSeen(page, expectStatusText, `日次学習の見出し ${expectStatusText}`);
    await waitSeen(page, expectRackText, `候補台番号 ${expectRackText}`);
    const seen = await labels(page);
    assert.deepEqual(dailyCalls, expectCalls);
    assert.ok(!seen.some(l => l.includes('読み込み先の設定')), '閲覧ページにAndroid用の設定歯車を出さない');
    if (!legacyScriptOnly) {
      assert.ok(seen.some(l => l.includes('マイジャグラーV')), '半角カナの機種名が全角で表示される');
      assert.ok(!seen.some(l => l.includes('ﾏｲｼﾞｬｸﾞﾗｰ')), '半角カナがそのまま残らない');
    }
    assert.deepEqual(errors, []);
    await context.close();
  }

  // 1. 更新済みスクリプト：v2 を1回だけ読み、名掛丁の候補（525番）を表示する。
  await runScenario({
    store: 'vegasnakakecho',
    rack: 525,
    legacyScriptOnly: false,
    expectCalls: ['daily-learning-v2'],
    expectRackText: /525番/,
    expectStatusText: /ベガス名掛丁・12月11日（金）・1機種の保存済み候補/,
  });

  // 2. 古いスクリプト：v2 がエラーなら今までの読み方へ戻り、既存店（長町南 101番）を表示する。
  await runScenario({
    store: 'nagamachiminami',
    rack: 101,
    legacyScriptOnly: true,
    expectCalls: ['daily-learning-v2', 'daily-learning'],
    expectRackText: /101番/,
    expectStatusText: /長町南・12月11日（金）・1機種の保存済み候補/,
  });

  console.log('成功：ビルド済み閲覧ページの実ボタンからv2優先（名掛丁525番）と旧スクリプト戻り（長町南101番）・歯車非表示を確認');
} finally {
  await browser.close();
  await new Promise(resolve => server.close(resolve));
}
