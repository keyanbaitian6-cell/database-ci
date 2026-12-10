// ベガスベガス名掛丁店（vegasnakakecho）対応のJS回帰試験（Google同期・共有カレンダー・診断・取り込みカード・実ブラウザ画面）。
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import fs from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import test from 'node:test';
import {fileURLToPath} from 'node:url';
import vm from 'node:vm';
import {
  MERUHEN_STORES, hasSuffixSummary, indexRecords, latestStoreComparison, meruhenRecords, storeLabel, suffixReport,
} from '../../share_viewer/data.mjs';
import {dailyPanel, dailyRackUrl, openDailyLearning} from '../../share_viewer/daily_learning.mjs';
import {updateStatusLines} from '../web/capture_health.mjs';
import {storageReportLines} from '../web/storage_report.mjs';

const SYNC_SCRIPT = readFileSync(new URL('./meruhen_cloud_sync.gs', import.meta.url), 'utf8');

function fakeDrive(initial = {}) {
  let seq = 1;
  const files = new Map();
  const iter = list => { let i = 0; return {hasNext: () => i < list.length, next: () => list[i++]}; };
  const subFolders = new Map();
  const makeFolder = (folderId) => {
    const subFiles = new Map();
    const self = {};
    const mk = (name, text) => {
      let body = text, updated = new Date('2026-12-10T01:00:00+09:00');
      const id = 'f' + seq++;
      const file = {
        getId: () => id,
        getName: () => name,
        getSize: () => Buffer.byteLength(body, 'utf8'),
        getLastUpdated: () => updated,
        isTrashed: () => false,
        getParents: () => iter([self]),
        getBlob: () => ({getDataAsString: () => body}),
        setContent: next => { body = String(next); updated = new Date(updated.getTime() + 1000); },
        setTrashed: () => {},
        _text: () => body,
      };
      subFiles.set(id, file);
      files.set(id, file);
      return file;
    };
    Object.assign(self, {
      getId: () => folderId,
      isTrashed: () => false,
      getFiles: () => iter([...subFiles.values()]),
      getFilesByName: name => iter([...subFiles.values()].filter(f => f.getName() === name)),
      searchFiles: () => iter([]),
      getFoldersByName: name => iter(subFolders.has(name) ? [subFolders.get(name)] : []),
      createFolder: name => { const f = makeFolder('dir-' + name); subFolders.set(name, f); return f; },
      createFile: (a, b) => (typeof a === 'object' && a !== null && typeof a.getDataAsString === 'function')
        ? mk(a.getName(), a.getDataAsString())
        : mk(String(a), String(b)),
    });
    return self;
  };
  const folder = makeFolder('shared-folder');
  for (const [name, text] of Object.entries(initial)) folder.createFile(name, text);
  const props = new Map([['meruhenCloudFolder', 'shared-folder']]);
  const ctx = {
    console: {log: () => {}, warn: () => {}, error: () => {}},
    DriveApp: {
      getFolderById: () => folder,
      getFileById: id => files.get(id),
      getRootFolder: () => ({
        getId: () => 'root',
        isTrashed: () => false,
        getFiles: () => iter([]),
        getFilesByName: () => iter([]),
        searchFiles: () => iter([]),
        getFoldersByName: () => iter([]),
      }),
      getFilesByName: name => folder.getFilesByName(name),
    },
    PropertiesService: {
      getScriptProperties: () => ({
        getProperty: k => props.get(k) ?? null,
        setProperty: (k, v) => props.set(k, String(v)),
        deleteProperty: k => props.delete(k),
      }),
    },
    Utilities: {
      DigestAlgorithm: {SHA_256: 'sha256'},
      Charset: {UTF_8: 'utf8'},
      computeDigest: (_alg, value) => [...createHash('sha256').update(String(value), 'utf8').digest()].map(b => (b > 127 ? b - 256 : b)),
      newBlob: (text, _type, name) => ({
        getName: () => name,
        getBytes: () => [...Buffer.from(String(text), 'utf8')],
        getDataAsString: () => String(text),
      }),
      sleep: () => {},
    },
    ScriptApp: {getOAuthToken: () => 'test-token'},
    UrlFetchApp: {
      fetch: (url, opts) => {
        const m = /\/files\/([^?]+)/.exec(url);
        const target = m ? files.get(decodeURIComponent(m[1])) : null;
        if (target && opts?.payload) target.setContent(opts.payload.getDataAsString());
        return {getResponseCode: () => (target ? 200 : 404)};
      },
    },
    LockService: {
      getScriptLock: () => ({tryLock: () => true, releaseLock: () => {}}),
    },
  };
  vm.createContext(ctx);
  vm.runInContext(SYNC_SCRIPT, ctx);
  return {ctx, folder, files};
}

test('Google同期（meruhen_cloud_sync.gs）はdatabase-viewer-vegasnakakecho.jsonを取り込み日別パーツへ反映する', () => {
  const exportedAt = '2026-12-10T01:00:00+09:00';
  const header = {
    format: 'database-backup', version: 1, source: 'pc-viewer', exported_at: exportedAt,
    split_stores: ['nagamachiminami', 'saiwaichou', 'vegasnakakecho'],
    records: [], date_events: [{store: 'vegasnakakecho', day: '2026-12-09', name: '特定日', updated_at: exportedAt}],
  };
  const vegasDoc = {
    format: 'database-backup', version: 1, source: 'pc-viewer', exported_at: exportedAt,
    stores: ['vegasnakakecho'],
    records: [{
      store: 'vegasnakakecho', kind_code: 21, day: '2026-12-09', machine: 'マイジャグラーV', rack: 348,
      games: 6000, bb: 25, rb: 22, max_hold: 2000,
      graph_measurement: {baseline_y: 200.5, peak_y: 110.5, trough_y: 200.5, end_y: 110.5, curve: [[0, 200.5], [100, 110.5]]},
      captured_at: exportedAt,
    }],
    record_deletions: [],
  };
  const {ctx, files} = fakeDrive({
    'database-viewer.json': JSON.stringify(header),
    'database-viewer-vegasnakakecho.json': JSON.stringify(vegasDoc),
  });
  const result = ctx.syncMeruhenCloud();
  assert.equal(result.newFailures?.length ?? 0, 0);
  const manifestFile = [...files.values()].find(f => f.getName() === 'database-viewer-parts-meruhen.json');
  assert.ok(manifestFile, '日別パーツ一覧が生成される');
  const manifest = JSON.parse(manifestFile._text());
  assert.ok(manifest.days.includes('2026-12-09'), 'ベガス名掛丁の日別パーツが含まれる');
  const viewerFile = [...files.values()].find(f => f.getName() === 'database-viewer.json');
  const got = JSON.parse(JSON.stringify(ctx.vpGet(viewerFile, 'meruhen', {})));
  assert.equal(got.records.length, 1);
  assert.equal(got.records[0].store, 'vegasnakakecho');
  assert.equal(got.records[0].rack, 348);
  assert.equal(got.date_events[0].store, 'vegasnakakecho');
  const lines = updateStatusLines(manifest.header.sync_status, {exportedAt});
  assert.ok(lines.some(l => l.includes('ベガス名掛丁 2026-12-09・1台')), lines.join('\n'));
});

test('共有カレンダーのデータ層はベガス名掛丁の読込・末尾まとめ・4店舗比較・台リンクに対応する', () => {
  assert.equal(MERUHEN_STORES.vegasnakakecho.name, 'ベガスベガス名掛丁店');
  assert.equal(MERUHEN_STORES.vegasnakakecho.short, 'ベガス名掛丁');
  assert.equal(storeLabel('vegasnakakecho'), 'ベガスベガス名掛丁店');
  assert.equal(storeLabel('vegasnakakecho', true), 'ベガス名掛丁');
  assert.equal(hasSuffixSummary('vegasnakakecho'), true);
  assert.equal(
    dailyRackUrl('vegasnakakecho', 348, '2026-12-09'),
    'https://vegasmobile.pt.teramoba2.com/hl-117/standgraph/?rack_no=348&target_date=2026-12-09',
  );

  const records = meruhenRecords({
    records: [
      {
        store: 'nagamachiminami', day: '2026-12-09', machine: 'L北斗の拳', rack: 501,
        games: 5000, bb: 20, rb: 10, max_hold: 1500,
        graph_measurement: {baseline_y: 200.5, peak_y: 110.5, trough_y: 200.5, end_y: 110.5, curve: [[0, 200.5], [100, 110.5]]},
      },
      {
        store: 'saiwaichou', day: '2026-12-09', machine: 'マイジャグラーV', rack: 601,
        games: 5000, bb: 20, rb: 15, max_hold: 1500,
        graph_measurement: {baseline_y: 200.5, peak_y: 110.5, trough_y: 200.5, end_y: 110.5, curve: [[0, 200.5], [100, 110.5]]},
      },
      {
        store: 'vegasnakakecho', day: '2026-12-09', machine: 'マイジャグラーV', rack: 344,
        games: 6000, bb: 25, rb: 22, max_hold: 2000,
        graph_measurement: {baseline_y: 200.5, peak_y: 110.5, trough_y: 200.5, end_y: 110.5, curve: [[0, 200.5], [100, 110.5]]},
      },
    ],
  });
  assert.equal(records.length, 3);
  const byDay = indexRecords(records);
  const suffix = suffixReport(byDay, 'vegasnakakecho', '2026-12-09', 1);
  assert.equal(suffix.records, 1);
  assert.equal(suffix.summaries.find(s => s.suffix === 4).records, 1);
  assert.equal(suffix.summaries.find(s => s.label === 'ゾロ目').records, 1);

  const cmp = latestStoreComparison(byDay, new Map(), new Map(), ['nagamachiminami', 'saiwaichou', 'vegasnakakecho', 'pscube:c740601:20']);
  assert.equal(cmp.length, 4);
  assert.equal(cmp[2].store, 'vegasnakakecho');
  assert.equal(cmp[2].day, '2026-12-09');
  assert.ok(cmp[2].total > 0);
});

test('診断表示（storage_report.mjs）はvegasnakakechoを「ベガス名掛丁」で表示する', () => {
  const lines = storageReportLines({
    estimate: null, persisted: null, loaded: null, databases: null,
    inspected: {}, failed: [], others: [], local_chars: null,
    log: {
      phases: {},
      scores: {status: 'match', at: '2026-12-10T01:00:00+09:00', store: 'vegasnakakecho', days: ['2026-12-09'], racks: 294},
    },
  });
  assert.ok(lines.some(l => l.includes('ベガス名掛丁・')), lines.join('\n'));
});

// 2026-12-11 利用者「今日からはじめていって」で名掛丁も日次学習の対象にした。前は名掛丁を選択肢に出さない試験だった。
test('共有カレンダーの日次学習パネルで名掛丁も選べる（長町南の候補はそのまま）', async () => {
  const doc = {
    format: 'daily-learning', version: 1, updated_at: '2026-12-10T01:00:00+09:00', status: '長町南：完了',
    days: [{
      target: '2026-12-10', saved_at: '2026-12-10T00:30:00+09:00',
      groups: [{store: 'nagamachiminami', name: 'L北斗の拳', active: 'current', status: '従来方式', selected: [['nagamachiminami', '2026-12-09', 'L北斗の拳', 501]]}],
    }],
  };
  const html = dailyPanel(doc, 'nagamachiminami', '2026-12-10', Date.parse('2026-12-10T10:00:00+09:00'), ['nagamachiminami', 'vegasnakakecho']);
  assert.ok(html.includes('長町南'));
  assert.ok(html.includes('501番'));
  assert.ok(html.includes('<option value="vegasnakakecho">ベガス名掛丁</option>'));
  assert.equal(typeof openDailyLearning, 'function');
});

test('取り込みカードJSと共有カレンダー実ブラウザでベガス名掛丁の表示・切替・末尾まとめを確認する', async () => {
  const py = process.env.PYTHON || 'python3';
  const overlay = JSON.parse(execFileSync(py, ['-c',
    'import json, browser_import as b; print(json.dumps(b.OVERLAY_JS))'],
  {cwd: new URL('../../database/', import.meta.url), encoding: 'utf8'}));
  assert.ok(overlay.includes('vegasmobile.pt.teramoba2.com'), 'ベガス名掛丁ホストが埋め込まれている');
  assert.ok(overlay.includes('hl-117'), 'hl-117パスが埋め込まれている');
  assert.ok(overlay.includes('vegasnakakecho'), '店舗キーが埋め込まれている');

  const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
  const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined});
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
  try {
    // 1. 取り込みカードJS（ベガス名掛丁の機種一覧ページと長町南ページでの切替ボタン）
    const page = await browser.newPage({viewport: {width: 900, height: 850}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const rows = ['沖ドキ！GOLD', 'マイジャグラーV']
      .map(name => `<tr class="teram2-link-block"><td class="wrap-machine-name">${name}</td><td>2台</td></tr>`).join('');
    await page.route('**/*', route => route.fulfill({
      status: 200, contentType: 'text/html; charset=utf-8',
      body: `<html><head><meta charset="utf-8"></head><body><table>${rows}</table></body></html>`,
    }));
    const mockBridge = () => {
      window.__asked = null;
      window.pywebview = {
        api: {
          retry_page: async () => {},
          progress: async () => JSON.stringify({text: ''}),
          machine_status: async () => JSON.stringify({status: []}),
          get_auto_capture: async () => ({enabled: true, seconds: 3.5, revision: 1, message: 'ON', days: [], target_day: null, direction: 'top'}),
          save_overlay_layout: async () => true,
          commit_auto_move: async () => { if (window.__databaseFinishMachine) window.__databaseFinishMachine(); return true; },
          next_unimported_machine: async raw => { window.__asked = JSON.parse(raw); return JSON.stringify({url: null, message: 'ok'}); },
        },
      };
    };
    await page.goto('https://meruhenworld.pt.teramoba2.com/nagamachiminami/rack_info');
    await page.evaluate(mockBridge);
    await page.evaluate(overlay);
    const meruhenButtons = await page.locator('#database-overlay button').allTextContents();
    assert.ok(meruhenButtons.includes('幸町を開く'), meruhenButtons.join(','));
    assert.ok(meruhenButtons.includes('ベガス名掛丁を開く'), meruhenButtons.join(','));
    assert.ok(!meruhenButtons.includes('長町南を開く'), meruhenButtons.join(','));

    await page.goto('https://vegasmobile.pt.teramoba2.com/hl-117/rack_info_kt/?kind_code=21');
    await page.evaluate(mockBridge);
    await page.evaluate(overlay);
    const buttons = await page.locator('#database-overlay button').allTextContents();
    assert.ok(buttons.includes('長町南を開く'), buttons.join(','));
    assert.ok(buttons.includes('幸町を開く'), buttons.join(','));
    assert.ok(!buttons.includes('ベガス名掛丁を開く'), buttons.join(','));
    await page.evaluate(() => window.__databaseAutoMoveMachine(1));
    await page.waitForFunction(() => window.__asked);
    const asked = await page.evaluate(() => window.__asked);
    assert.equal(asked.store, 'vegasnakakecho');
    assert.equal(asked.machines.length, 2);
    assert.ok(asked.machines[0].url.startsWith('https://vegasmobile.pt.teramoba2.com/hl-117/standlist_slot/?kind_code=21&machine_name='), asked.machines[0].url);
    assert.deepEqual(errors, []);
    await page.close();

    // 2. 共有カレンダー（4店舗表示：ベガス名掛丁切替・2列比較カード・末尾別データまとめ・換算非表示）
    const ctx = await browser.newContext({viewport: {width: 390, height: 844}});
    await ctx.clock.setFixedTime(Date.parse('2026-12-10T12:00:00+09:00'));
    const sp = await ctx.newPage();
    const shareErrors = [];
    sp.on('pageerror', e => shareErrors.push(e.message));
    const curve = {baseline_y: 200.5, peak_y: 110.5, trough_y: 200.5, end_y: 110.5, curve: [[0, 200.5], [100, 110.5]]};
    const meruhenDoc = {
      format: 'database-backup', version: 1, exported_at: '2026-12-10T01:00:00+09:00',
      records: [
        {store: 'nagamachiminami', day: '2026-12-09', machine: 'L北斗の拳', rack: 501, games: 5000, bb: 20, rb: 10, max_hold: 1500, graph_measurement: curve},
        {store: 'saiwaichou', day: '2026-12-09', machine: 'マイジャグラーV', rack: 601, games: 5000, bb: 20, rb: 15, max_hold: 1500, graph_measurement: curve},
        {store: 'vegasnakakecho', day: '2026-12-09', machine: 'マイジャグラーV', rack: 344, games: 6000, bb: 25, rb: 22, max_hold: 2000, graph_measurement: curve},
      ],
      date_events: [{store: 'vegasnakakecho', day: '2026-12-09', name: '特定日', updated_at: '2026-12-09T10:00:00+09:00'}],
    };
    const pscubeDoc = {
      format: 'pscube-viewer', version: 1, exported_at: '2026-12-10T01:00:00+09:00',
      records: [{store: 'c740601', rate: 20, day: '2026-12-09', machine: 'マイジャグラーV', rack: 1323, games: 6000, bb: 25, rb: 22, at_art: 0, my: 2000, net_medals: 1200}],
      date_events: [],
    };
    await sp.route('https://script.google.com/**', route => {
      const file = new URL(route.request().url()).searchParams.get('file');
      const map = {
        '': meruhenDoc,
        pscube: pscubeDoc,
        events: {events: []},
        'pscube-events': {events: []},
        rainbow: {marks: []},
        history: null,
        'event-candidates': null,
        'pscube-absent': {days: {}},
      };
      route.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify(map[file ?? ''] ?? {})});
    });
    await sp.goto(`${origin}/share/index.html#s=AKfycbVEGASTESTID00000000000000000000`);
    await sp.waitForSelector('.store-compare-grid.cols-2');
    assert.equal(await sp.locator('.store-compare-card').count(), 4, '4店舗の比較カードが出る');
    await sp.locator('button[data-store="vegasnakakecho"]').click();
    assert.equal(await sp.locator('.kicker').textContent(), 'ベガスベガス名掛丁店');
    assert.equal(await sp.locator('[data-suffix-open]').count(), 1, 'ベガス名掛丁にも末尾別データまとめボタンが出る');
    // 46貸50換の換算は出さず、名掛丁は46枚貸・52枚交換で換算する（2026-12-10 利用者指定）。
    assert.equal(await sp.locator('[data-month-exchange]').count(), 1, 'ベガス名掛丁にも交換額換算を出す');
    assert.match(await sp.locator('[data-month-exchange]').innerText(), /46枚貸し・52枚交換/);
    assert.match(await sp.locator('[data-month-exchange]').innerText(), /1枚約19\.23円で換算/);
    assert.doesNotMatch(await sp.locator('[data-month-exchange]').innerText(), /50枚交換/);
    assert.equal(await sp.locator('[data-event-history-open]').count(), 0, 'ベガス名掛丁にはメルヘン専用イベント履歴ボタンを出さない');
    assert.equal(await sp.locator('[data-variety-open]').count(), 1, 'バラエティ🌈ボタンが出る');
    await sp.locator('[data-suffix-open]').click();
    await sp.waitForSelector('.sheet');
    assert.equal(await sp.locator('.head-title').innerText(), '末尾別データまとめ');
    const sheetText = await sp.locator('.sheet').innerText();
    assert.match(sheetText, /ベガスベガス名掛丁店/);
    assert.match(sheetText, /末尾4/);
    assert.match(sheetText, /ゾロ目/);
    assert.deepEqual(shareErrors, []);
    await ctx.close();
  } finally {
    await browser.close();
    server.close();
  }
});
