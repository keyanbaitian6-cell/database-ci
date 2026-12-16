// Build viewer_main.dart and stage_viewer.py before this browser test.
// 2026-12-15 追加点検（項目1・項目3・カレンダー索引解放）の実ブラウザ回帰試験：
// 1) 共有イベント保存の競合（旧形式 data_rev なし含む）：別タブが新台＋新本体IDを保存しても巻き戻さず、再読込・再適用して両立
// 2) Drive更新保存の逆順競合：Drive保存直前に別タブがイベント編集＆削除を保存しても、再統合でイベント編集＆削除を保持
// 3) 手動イベント保存（_saveMeruhenEvents）の競合：別タブの新台＋新本体IDを巻き戻さず、再適用して本体IDと差枚表を整合
// 4) 共有GETの中止期限切れ：events が期限切れで打ち切られたら残りの共有GET（rainbow・event-candidates）を省き、
//    B0〜B5 へ進み、更新中表示とボタン無効化が必ず解除される
// 5) 日別差枚（カレンダー索引）を開いた後の更新で旧索引が残り続けず、再表示で最新の件数・差枚が一致する
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {enterEventName} from './browser_event_input.mjs';

const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = process.env.VIEWER_WEB_ROOT || fileURLToPath(new URL('../build/web/', import.meta.url));
const prefix = '/database-viewer/';
const types = {
  '.js': 'text/javascript',
  '.mjs': 'text/javascript',
  '.html': 'text/html; charset=utf-8',
  '.json': 'application/json',
  '.wasm': 'application/wasm',
  '.css': 'text/css',
  '.png': 'image/png',
};

const server = http.createServer(async (req, res) => {
  const pathname = new URL(req.url, 'http://127.0.0.1').pathname;
  if (pathname === '/setup') {
    res.setHeader('content-type', 'text/html; charset=utf-8');
    res.end('<!doctype html><body>setup</body>');
    return;
  }
  if (!pathname.startsWith(prefix)) {
    res.writeHead(404).end();
    return;
  }
  const rel = decodeURIComponent(pathname.slice(prefix.length));
  const file = path.resolve(root, (!rel || rel.endsWith('/')) ? rel + 'index.html' : rel);
  if (!file.startsWith(path.resolve(root) + path.sep) && file !== path.resolve(root)) {
    res.writeHead(403).end();
    return;
  }
  try {
    res.setHeader('content-type', types[path.extname(file)] || 'application/octet-stream');
    res.end(await fs.readFile(file));
  } catch {
    res.writeHead(404).end();
  }
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const origin = `http://127.0.0.1:${server.address().port}`;
const SCRIPT = 'https://script.google.com/macros/s/AKfycbCONFLICTTIMEOUT/exec';
const hash = text => createHash('sha256').update(text).digest('hex');

const OLD_EXPORT = '2026-11-10T23:50:00+09:00';
const NEW_EXPORT = '2026-11-11T00:20:00+09:00';

const makeRow = (store, day, machine, rack, games, bb, rb, netMedals = 500) => ({
  store,
  day,
  machine,
  rack,
  games,
  bb,
  rb,
  at_art: 0,
  max_hold: 1500,
  my: netMedals,
  net_medals: netMedals,
  detail_url: `https://example.invalid/graph?store=${store}&day=${day}&rack=${rack}`,
  graph_measurement: {
    baseline_y: 100,
    peak_y: 40,
    trough_y: 110,
    end_y: 60,
    curve_index: rack,
    x_min: 0,
    x_max: games,
    confidence: 'measured',
    calibration: [0, 100, 200],
    note: '',
  },
});

const makeHeader = (exportedAt, events = []) => ({
  format: 'database-backup',
  version: 1,
  source: 'pc-viewer',
  exported_at: exportedAt,
  date_events: events,
  machines: [],
});

function buildPartsManifest(dayEntries, exportedAt, events = []) {
  const parts = [];
  const texts = {};
  for (const {day, rows} of dayEntries) {
    const text = JSON.stringify(rows);
    const h = hash(text);
    texts[h] = text;
    parts.push({hash: h, day, count: rows.length, bytes: Buffer.byteLength(text)});
  }
  const revision = hash(JSON.stringify(parts));
  const days = dayEntries.map(e => e.day);
  return {
    manifest: {
      format: 'database-viewer-parts',
      version: 2,
      site: 'meruhen',
      revision,
      header: makeHeader(exportedAt, events),
      parts,
      days,
      count: parts.reduce((a, p) => a + p.count, 0),
    },
    texts,
  };
}

async function seedKv(page, {body, bodyId, rev, remoteVersion, oldExport, cachedParts}) {
  await page.goto(`${origin}/setup`);
  await page.evaluate(async ({url, body, bodyId, rev, remoteVersion, oldExport, cachedParts}) => {
    localStorage.setItem('database-viewer-remote', url);
    if (remoteVersion) {
      localStorage.setItem(
        'database-viewer-drive-version-meruhen',
        JSON.stringify({version: remoteVersion, exported_at: oldExport}),
      );
    }
    const open = (n, v, stores) => new Promise((res, rej) => {
      const q = indexedDB.open(n, v);
      q.onupgradeneeded = () => {
        for (const s of stores) if (!q.result.objectStoreNames.contains(s)) q.result.createObjectStore(s);
      };
      q.onsuccess = () => res(q.result);
      q.onerror = () => rej(q.error);
    });
    const done = tx => new Promise((res, rej) => {
      tx.oncomplete = res;
      tx.onerror = tx.onabort = () => rej(tx.error);
    });
    const kv = await open('database-viewer', 1, ['kv']);
    let tx = kv.transaction('kv', 'readwrite');
    tx.objectStore('kv').put(JSON.stringify(body), 'data');
    if (bodyId != null) tx.objectStore('kv').put(bodyId, 'data_id');
    if (rev != null) tx.objectStore('kv').put(rev, 'data_rev');
    await done(tx);
    kv.close();
    if (cachedParts) {
      const key = url + '|meruhen';
      const cache = await open('database-viewer-parts-v1', 2, ['snapshots', 'history-heads', 'history-days']);
      tx = cache.transaction(['history-heads', 'history-days'], 'readwrite');
      for (const p of cachedParts.manifest.parts) {
        tx.objectStore('history-days').put({parts: {[p.hash]: cachedParts.texts[p.hash]}}, key + '|' + p.day);
      }
      tx.objectStore('history-heads').put(
        {header: {...cachedParts.manifest.header, parts_at: oldExport}, days: cachedParts.manifest.days, revision: 1},
        key,
      );
      await done(tx);
      cache.close();
    }
  }, {url: SCRIPT, body, bodyId, rev, remoteVersion, oldExport, cachedParts});
}

async function readKv(page) {
  return page.evaluate(async () => {
    const db = await new Promise((res, rej) => {
      const q = indexedDB.open('database-viewer', 1);
      q.onsuccess = () => res(q.result);
      q.onerror = () => rej(q.error);
    });
    const get = k => new Promise((res, rej) => {
      const r = db.transaction('kv').objectStore('kv').get(k);
      r.onsuccess = () => res(r.result ?? null);
      r.onerror = () => rej(r.error);
    });
    const data = await get('data');
    const id = await get('data_id');
    const rev = await get('data_rev');
    db.close();
    const diag = JSON.parse(localStorage.getItem('database-viewer-diag') || 'null');
    return {doc: data ? JSON.parse(data) : null, id, rev, diag};
  });
}

async function waitForDiag(page, predicate, timeoutMs = 60000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const diag = await page.evaluate(() => {
      try { return JSON.parse(localStorage.getItem('database-viewer-diag') || 'null'); }
      catch { return null; }
    }).catch(() => null);
    if (predicate(diag)) return diag;
    await page.waitForTimeout(150);
  }
  throw new Error('診断ログ待ちでタイムアウトしました');
}

const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.CHROMIUM_PATH || undefined,
  args: ['--no-sandbox'],
});

try {
  // 1. 項目1：共有イベント保存の競合（旧形式 data_rev なし＋別タブが新台＆新本体IDを先書き）
  for (const forcedConflicts of [1, 3]) {
    const context = await browser.newContext({viewport: {width: 393, height: 852}});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));

    const r1 = makeRow('nagamachiminami', '2026-11-10', 'マイジャグラーV', 101, 5000, 22, 16, 600);
    const r2 = makeRow('nagamachiminami', '2026-11-11', 'マイジャグラーV', 102, 5500, 26, 20, 900);
    const oldParts = buildPartsManifest([{day: '2026-11-10', rows: [r1]}], OLD_EXPORT);
    const tabBBody = {
      header: makeHeader(NEW_EXPORT),
      records: [r1, r2],
      candidates: [],
      date_events: [],
      history_days: ['2026-11-10', '2026-11-11'],
      file: 'Googleドライブ（自動）',
      loaded_at: NEW_EXPORT,
    };

    const requested = new Set();
    await context.route('https://script.google.com/**', route => {
      const u = new URL(route.request().url());
      requested.add(u.searchParams.get('file'));
      const headers = {'access-control-allow-origin': '*'};
      const json = body => route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(body)});
      if (u.searchParams.has('check')) {
        return json({format: 'drive-check', version: 'parts:' + oldParts.manifest.revision, parts: oldParts.manifest});
      }
      if (u.searchParams.get('file') === 'events') {
        return json({
          format: 'database-events',
          version: 1,
          events: [{
            store: 'nagamachiminami',
            day: '2026-11-10',
            name: '共有競合イベント',
            updated_at: '2026-11-11T09:00:00+09:00',
          }],
        });
      }
      return json({error: 'not provided'});
    });

    // data_rev 無し（旧形式）で開始する。
    await seedKv(page, {
      body: {
        header: makeHeader(OLD_EXPORT),
        records: [r1],
        candidates: [],
        date_events: [],
        history_days: ['2026-11-10'],
        file: 'Googleドライブ（自動）',
        loaded_at: OLD_EXPORT,
      },
      bodyId: 'old-body-id',
      rev: null,
      remoteVersion: 'parts:' + oldParts.manifest.revision,
      oldExport: OLD_EXPORT,
      cachedParts: oldParts,
    });

    // saveIf 直前に「別タブ」が新版を保存する。1回で収まる場合と、3回とも重なる場合を試す。
    await page.addInitScript(({tabBText, forcedConflicts}) => {
      window.__conflictTrace = [];
      const hook = () => {
        if (!window.databaseViewer || typeof window.databaseViewer.saveIf !== 'function' || window.databaseViewer.__hooked) return;
        window.databaseViewer.__hooked = true;
        const origSaveIf = window.databaseViewer.saveIf.bind(window.databaseViewer);
        window.databaseViewer.saveIf = async (text, keepId, expectRev) => {
          if (window.__conflictTrace.length < forcedConflicts) {
            window.__tabBId = await window.databaseViewer.save(tabBText, true);
          }
          const res = await origSaveIf(text, keepId, expectRev);
          window.__conflictTrace.push({keepId, expectRev, result: JSON.parse(res)});
          return res;
        };
      };
      const timer = setInterval(() => {
        hook();
        if (window.databaseViewer?.__hooked) clearInterval(timer);
      }, 10);
    }, {tabBText: JSON.stringify(tabBBody), forcedConflicts});

    await page.goto(`${origin}${prefix}?semantics`);
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    if (forcedConflicts === 3) {
      await page.waitForFunction(() => window.__conflictTrace?.length === 3, null, {timeout: 30000});
      await page.getByRole('button', {name: 'Googleドライブの最新を読み込む', disabled: false}).waitFor();
      await page.getByRole('button', {name: '更新・差枚の取得状況'}).first().click();
      await page.getByText(/共有イベント.*3回.*反映できませんでした/).waitFor({timeout: 10000});
      const trace = await page.evaluate(() => ({writes: window.__conflictTrace, id: window.__tabBId}));
      const kv = await readKv(page);
      assert.ok(trace.writes.every(write => write.result.conflict === true));
      assert.equal(kv.id, trace.id);
      assert.equal(kv.doc.records.length, 2);
      assert.deepEqual(kv.doc.date_events, []);
      assert.equal(kv.diag?.save_fail ?? null, null);
      assert.ok(requested.has('rainbow') && requested.has('event-candidates'), '22：競合しても残りの共有読み込みを続ける');
      assert.deepEqual(errors, []);
      await context.close();
      console.log('  OK 22. 共有イベントの3回競合を診断に表示');
      continue;
    }
    await page.getByText('共有競合イベント', {exact: false}).first().waitFor({timeout: 30000});
    await waitForDiag(page, d => (d?.phases?.drive?.count ?? 0) >= 1 && !d.running);

    const trace = await page.evaluate(() => ({trace: window.__conflictTrace, tabBId: window.__tabBId}));
    const kv = await readKv(page);
    assert.equal(trace.trace.length, 2, '1回目conflict・2回目成功');
    assert.equal(trace.trace[0].expectRev, null, '旧形式(data_revなし)はnullで照合');
    assert.equal(trace.trace[0].result.conflict, true, '1回目は競合として書かずに返す');
    assert.equal(trace.trace[1].result.conflict, undefined, '2回目は最新本文へ再適用して保存成功');
    assert.equal(kv.doc.records.length, 2, '別タブが追加した2台目を巻き戻さない');
    assert.equal(kv.doc.header.exported_at, NEW_EXPORT, '別タブの新しい書き出し時刻を維持');
    assert.equal(kv.id, trace.tabBId, '別タブの新しい本体ID(data_id)を保持');
    assert.ok(kv.rev && typeof kv.rev === 'string', '新しいdata_revが付与される');
    assert.ok(kv.doc.date_events.some(e => e.name === '共有競合イベント'), '共有イベントも反映');
    assert.equal(kv.diag?.save_fail ?? null, null, '競合は保存の失敗として数えない');
    assert.deepEqual(errors, [], '[共有イベント保存競合] pageerror');
    await context.close();
    console.log('  OK 1. 共有イベント保存の競合（旧形式data_revなし＋別タブ新台＆本体ID保持）');
  }

  // 2. 項目1：逆順競合（Drive更新保存の直前に、別タブがイベント追加＆削除を保存）
  {
    const context = await browser.newContext({viewport: {width: 393, height: 852}});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));

    const r1 = makeRow('nagamachiminami', '2026-11-10', 'マイジャグラーV', 101, 5000, 22, 16, 600);
    const r2 = makeRow('nagamachiminami', '2026-11-11', 'マイジャグラーV', 102, 5500, 26, 20, 900);
    const oldParts = buildPartsManifest([{day: '2026-11-10', rows: [r1]}], OLD_EXPORT);
    const newParts = buildPartsManifest([
      {day: '2026-11-10', rows: [r1]},
      {day: '2026-11-11', rows: [r2]},
    ], NEW_EXPORT);

    const initialEvent = {
      store: 'nagamachiminami',
      day: '2026-11-10',
      name: '消される旧イベント',
      updated_at: '2026-11-10T18:00:00+09:00',
    };
    const tabBBodyWithEdits = {
      header: makeHeader(OLD_EXPORT),
      records: [r1],
      candidates: [],
      date_events: [
        {
          store: 'nagamachiminami',
          day: '2026-11-10',
          name: null,
          updated_at: '2026-11-11T12:05:00+09:00',
        },
        {
          store: 'nagamachiminami',
          day: '2026-11-11',
          name: '別タブの編集イベント',
          updated_at: '2026-11-11T12:00:00+09:00',
        },
      ],
      history_days: ['2026-11-10'],
      file: 'Googleドライブ（自動）',
      loaded_at: OLD_EXPORT,
    };

    await context.route('https://script.google.com/**', route => {
      const u = new URL(route.request().url());
      const headers = {'access-control-allow-origin': '*'};
      const json = body => route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(body)});
      if (u.searchParams.has('check')) {
        return json({format: 'drive-check', version: 'parts:' + newParts.manifest.revision, parts: newParts.manifest});
      }
      if (u.searchParams.has('parts')) {
        const hashes = u.searchParams.get('parts').split(',');
        return json({
          format: 'database-viewer-parts',
          revision: newParts.manifest.revision,
          parts: hashes.map(h => ({hash: h, text: newParts.texts[h]})),
        });
      }
      return json({error: 'not provided'});
    });

    await seedKv(page, {
      body: {
        header: makeHeader(OLD_EXPORT),
        records: [r1],
        candidates: [],
        date_events: [initialEvent],
        history_days: ['2026-11-10'],
        file: 'Googleドライブ（自動）',
        loaded_at: OLD_EXPORT,
      },
      bodyId: 'body-id-v1',
      rev: 'rev-v1',
      remoteVersion: 'parts:' + oldParts.manifest.revision,
      oldExport: OLD_EXPORT,
      cachedParts: oldParts,
    });

    await page.addInitScript(({tabBText}) => {
      window.__driveConflictTrace = [];
      let injected = false;
      const hook = () => {
        if (!window.databaseViewer || typeof window.databaseViewer.saveIf !== 'function' || window.databaseViewer.__hooked) return;
        window.databaseViewer.__hooked = true;
        const origSaveIf = window.databaseViewer.saveIf.bind(window.databaseViewer);
        window.databaseViewer.saveIf = async (text, keepId, expectRev) => {
          if (!injected) {
            injected = true;
            await window.databaseViewer.save(tabBText, true, 'body-id-v1');
          }
          const res = await origSaveIf(text, keepId, expectRev);
          window.__driveConflictTrace.push({expectRev, result: JSON.parse(res)});
          return res;
        };
      };
      const timer = setInterval(() => {
        hook();
        if (window.databaseViewer?.__hooked) clearInterval(timer);
      }, 10);
    }, {tabBText: JSON.stringify(tabBBodyWithEdits)});

    await page.goto(`${origin}${prefix}?semantics`);
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    const diag = await waitForDiag(page, d => Boolean(d?.variety?.status && !d.running));

    const trace = await page.evaluate(() => window.__driveConflictTrace);
    const kv = await readKv(page);
    assert.equal(trace.length, 2, 'Drive更新saveIfも1回目conflict・2回目再統合成功');
    assert.equal(trace[0].expectRev, 'rev-v1');
    assert.equal(trace[0].result.conflict, true);
    assert.equal(kv.doc.records.length, 2, 'Driveの新台が保存される');
    const ev10 = kv.doc.date_events.find(e => e.day === '2026-11-10');
    const ev11 = kv.doc.date_events.find(e => e.day === '2026-11-11');
    assert.ok(ev10 && ev10.name === null && ev10.updated_at === '2026-11-11T12:05:00+09:00', `別タブの削除が巻き戻らない: ${JSON.stringify(ev10)}`);
    assert.equal(ev11?.name, '別タブの編集イベント', '別タブの追加イベントが失われない');
    assert.equal(diag.check?.status, 'match', '再統合後もB0一致');
    assert.equal(diag.calendar?.switched, true, '再統合後もB1本体ID整合・切替有効');
    assert.equal(diag.variety?.status, 'match', '再統合後もB5一致');
    assert.equal(kv.diag?.save_fail ?? null, null, '競合は保存の失敗として数えない');
    assert.deepEqual(errors, [], '[Drive更新逆順競合] pageerror');
    await context.close();
    console.log('  OK 2. Drive更新保存の逆順競合（別タブのイベント編集・削除を保持＋B0〜B5全一致）');
  }

  // 3. 項目3：共有GETが中止期限切れ → 残りの共有GETを省き、B0〜B5へ進み、更新中表示とボタン無効化が解除される
  {
    const context = await browser.newContext({viewport: {width: 393, height: 852}});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const sharedFilesRequested = [];

    const r1 = makeRow('nagamachiminami', '2026-11-10', 'マイジャグラーV', 101, 5000, 22, 16, 600);
    const r2 = makeRow('nagamachiminami', '2026-11-11', 'マイジャグラーV', 102, 5500, 26, 20, 900);
    const oldParts = buildPartsManifest([{day: '2026-11-10', rows: [r1]}], OLD_EXPORT);
    const newParts = buildPartsManifest([
      {day: '2026-11-10', rows: [r1]},
      {day: '2026-11-11', rows: [r2]},
    ], NEW_EXPORT);

    await context.route('https://script.google.com/**', async route => {
      const u = new URL(route.request().url());
      const headers = {'access-control-allow-origin': '*'};
      const json = body => route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(body)});
      if (u.searchParams.has('check')) {
        return json({format: 'drive-check', version: 'parts:' + newParts.manifest.revision, parts: newParts.manifest});
      }
      if (u.searchParams.has('parts')) {
        const hashes = u.searchParams.get('parts').split(',');
        return json({
          format: 'database-viewer-parts',
          revision: newParts.manifest.revision,
          parts: hashes.map(h => ({hash: h, text: newParts.texts[h]})),
        });
      }
      const f = u.searchParams.get('file');
      if (f) {
        sharedFilesRequested.push(f);
        // 応答を返さずに保留する（実 shared_events.mjs のタイムアウトで打ち切られる）。
        return new Promise(() => {});
      }
      return json({error: 'unexpected'});
    });

    await seedKv(page, {
      body: {
        header: makeHeader(OLD_EXPORT),
        records: [r1],
        candidates: [],
        date_events: [],
        history_days: ['2026-11-10'],
        file: 'Googleドライブ（自動）',
        loaded_at: OLD_EXPORT,
      },
      bodyId: 'body-timeout-v1',
      rev: 'rev-timeout-v1',
      remoteVersion: 'parts:' + oldParts.manifest.revision,
      oldExport: OLD_EXPORT,
      cachedParts: oldParts,
    });

    // shared_events.mjs の SHARED_TIMEOUT_MS (45000ms) だけを 300ms に短縮して実経路を通す。
    await page.addInitScript(() => {
      const origSetTimeout = window.setTimeout;
      window.setTimeout = function(fn, ms, ...args) {
        return origSetTimeout.call(this, fn, ms === 45000 ? 300 : ms, ...args);
      };
    });

    await page.goto(`${origin}${prefix}?semantics`);
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    const diag = await waitForDiag(page, d => Boolean(d?.variety?.status && !d.running));
    // 更新中の表示が消え、更新ボタンが有効に戻ることを確認（最外側 finally 保証）。
    await page.waitForFunction(() => {
      const btn = [...document.querySelectorAll('flt-semantics[role="button"], button')].find(
        e => (e.getAttribute('aria-label') || e.textContent || '').includes('Googleドライブの最新を読み込む'),
      );
      return btn && btn.getAttribute('aria-disabled') !== 'true';
    }, {timeout: 15000});
    assert.equal(await page.getByText('Googleドライブの最新を確認しています…', {exact: false}).count(), 0, '更新中表示が解除される');
    assert.deepEqual(sharedFilesRequested, ['events'], `events の期限切れ後は rainbow・event-candidates を省く: ${JSON.stringify(sharedFilesRequested)}`);
    for (const key of ['check', 'calendar', 'scores', 'trend', 'nextday', 'variety']) {
      assert.equal(diag[key]?.status, 'match', `共有タイムアウト後も ${key} まで完走する`);
    }
    assert.deepEqual(errors, [], '[共有GETタイムアウト] pageerror');
    await context.close();
    console.log('  OK 3. 共有GET中止期限切れで残りを省き、B0〜B5完走＆更新中表示・ボタン復帰');
  }

  // 4. 追加点検④：カレンダー差枚表示後の更新で旧索引を残さず、再表示しても最新の差枚・台一覧が一致
  {
    const context = await browser.newContext({viewport: {width: 393, height: 1400}});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));

    const r1 = makeRow('nagamachiminami', '2026-11-10', 'マイジャグラーV', 101, 5000, 22, 16, 1000);
    const r2 = makeRow('nagamachiminami', '2026-11-10', 'マイジャグラーV', 102, 5200, 24, 18, 1000);
    const oldParts = buildPartsManifest([{day: '2026-11-10', rows: [r1]}], OLD_EXPORT);
    const newParts = buildPartsManifest([{day: '2026-11-10', rows: [r1, r2]}], NEW_EXPORT);
    let serveNew = false;

    await context.route('https://script.google.com/**', route => {
      const u = new URL(route.request().url());
      const headers = {'access-control-allow-origin': '*'};
      const json = body => route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(body)});
      const active = serveNew ? newParts : oldParts;
      if (u.searchParams.has('check')) {
        return json({format: 'drive-check', version: 'parts:' + active.manifest.revision, parts: active.manifest});
      }
      if (u.searchParams.has('parts')) {
        const hashes = u.searchParams.get('parts').split(',');
        return json({
          format: 'database-viewer-parts',
          revision: active.manifest.revision,
          parts: hashes.map(h => ({hash: h, text: active.texts[h]})),
        });
      }
      return json({error: 'not provided'});
    });

    await seedKv(page, {
      body: {
        header: makeHeader(OLD_EXPORT),
        records: [r1],
        candidates: [],
        date_events: [],
        history_days: ['2026-11-10'],
        file: 'Googleドライブ（自動）',
        loaded_at: OLD_EXPORT,
      },
      bodyId: 'body-cal-v1',
      rev: 'rev-cal-v1',
      remoteVersion: 'parts:' + oldParts.manifest.revision,
      oldExport: OLD_EXPORT,
      cachedParts: oldParts,
    });

    await page.goto(`${origin}${prefix}?semantics`);
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    await waitForDiag(page, d => (d?.phases?.drive?.count ?? 0) >= 1 && !d.running);

    // 日別の差枚（推定）を開いて _indexCalendar を通過させて戻る。
    await page.getByRole('button', {name: '日別の差枚（推定）'}).click();
    await page.getByText('日別の差枚', {exact: false}).first().waitFor({timeout: 15000});
    await page.getByRole('button', {name: 'Back'}).or(page.getByRole('button', {name: '戻る'})).first().click();
    await page.getByText('database 閲覧', {exact: true}).waitFor({timeout: 15000});

    // 更新で 1台→2台 へ増やす。
    serveNew = true;
    await page.getByRole('button', {name: 'Googleドライブの最新を読み込む'}).click();
    await page.getByText('Googleドライブの最新（2台）を読み込みました。', {exact: false}).first().waitFor({timeout: 30000});
    const diag = await waitForDiag(page, d => Boolean(d?.variety?.status && !d.running));
    assert.equal(diag.calendar?.status, 'match');
    assert.equal(diag.calendar?.switched, true);

    // 再び日別の差枚を開き、2台分（最新）になっていることを確認。
    await page.getByRole('button', {name: '日別の差枚（推定）'}).click();
    await page.getByText('2台', {exact: false}).first().waitFor({timeout: 15000});
    assert.deepEqual(errors, [], '[カレンダー索引更新] pageerror');
    await context.close();
    console.log('  OK 4. カレンダー索引解放後の更新・再表示で最新データと一致');
  }

  // 5. 項目1：手動イベント保存（_saveMeruhenEvents）の競合再適用と本体ID維持
  {
    const context = await browser.newContext({viewport: {width: 393, height: 1400}});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));

    const r1 = makeRow('nagamachiminami', '2026-11-10', 'マイジャグラーV', 101, 5000, 22, 16, 600);
    const r2 = makeRow('nagamachiminami', '2026-11-11', 'マイジャグラーV', 102, 5500, 26, 20, 900);
    const oldParts = buildPartsManifest([{day: '2026-11-10', rows: [r1]}], OLD_EXPORT);
    const tabBBody = {
      header: makeHeader(NEW_EXPORT),
      records: [r1, r2],
      candidates: [],
      date_events: [],
      history_days: ['2026-11-10', '2026-11-11'],
      file: 'Googleドライブ（自動）',
      loaded_at: NEW_EXPORT,
    };

    await context.route('https://script.google.com/**', route => {
      const u = new URL(route.request().url());
      const headers = {'access-control-allow-origin': '*'};
      const json = body => route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(body)});
      if (u.searchParams.has('check')) {
        return json({format: 'drive-check', version: 'parts:' + oldParts.manifest.revision, parts: oldParts.manifest});
      }
      if (route.request().method() === 'POST') {
        return json({ok: true, message: 'イベントを共有カレンダーに送りました。'});
      }
      return json({error: 'not provided'});
    });

    await seedKv(page, {
      body: {
        header: makeHeader(OLD_EXPORT),
        records: [r1],
        candidates: [],
        date_events: [],
        history_days: ['2026-11-10'],
        file: 'Googleドライブ（自動）',
        loaded_at: OLD_EXPORT,
      },
      bodyId: 'manual-old-id',
      rev: 'manual-old-rev',
      remoteVersion: 'parts:' + oldParts.manifest.revision,
      oldExport: OLD_EXPORT,
      cachedParts: oldParts,
    });

    await page.addInitScript(({tabBText}) => {
      window.__manualTrace = [];
      let injected = false;
      const hook = () => {
        if (!window.databaseViewer || typeof window.databaseViewer.saveIf !== 'function' || window.databaseViewer.__hookedManual) return;
        window.databaseViewer.__hookedManual = true;
        const origSaveIf = window.databaseViewer.saveIf.bind(window.databaseViewer);
        window.databaseViewer.saveIf = async (text, keepId, expectRev) => {
          if (!injected) {
            injected = true;
            window.__tabBManualId = await window.databaseViewer.save(tabBText, true);
          }
          const res = await origSaveIf(text, keepId, expectRev);
          window.__manualTrace.push({keepId, expectRev, result: JSON.parse(res)});
          return res;
        };
      };
      const timer = setInterval(() => {
        hook();
        if (window.databaseViewer?.__hookedManual) clearInterval(timer);
      }, 10);
    }, {tabBText: JSON.stringify(tabBBody)});

    await page.goto(`${origin}${prefix}?semantics`);
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    await waitForDiag(page, d => (d?.phases?.drive?.count ?? 0) >= 1 && !d.running);

    await page.getByRole('button', {name: 'イベントカレンダー', exact: true}).click();
    await page.getByRole('button', {name: '前の月', exact: true}).waitFor({timeout: 15000});
    const hasMonth = () => page.evaluate(() => [...document.querySelectorAll('flt-semantics')]
      .some(e => (e.getAttribute('aria-label') || e.textContent || '').includes('2026年11月')));
    for (let step = 0; step < 24 && !(await hasMonth()); step++) {
      await page.getByRole('button', {name: '前の月', exact: true}).click();
      await page.waitForTimeout(200);
    }
    assert.equal(await hasMonth(), true, '2026年11月を表示できた');
    await page.getByRole('button', {name: /^10(?:\s|$)/}).first().click();
    await page.getByRole('button', {name: 'イベントを編集', exact: true}).click();
    await enterEventName(page, '手動競合テスト');
    await page.waitForFunction(() => (window.__manualTrace?.length ?? 0) >= 2, {timeout: 15000});

    const trace = await page.evaluate(() => ({trace: window.__manualTrace, tabBId: window.__tabBManualId}));
    const kv = await readKv(page);
    assert.equal(trace.trace.length, 2, '手動イベント保存も1回目conflict・2回目成功');
    assert.equal(trace.trace[0].result.conflict, true);
    assert.equal(kv.doc.records.length, 2, '別タブが保存した2台目を巻き戻さない');
    assert.equal(kv.id, trace.tabBId, '別タブの本体ID(data_id)を保つ');
    assert.ok(kv.doc.date_events.some(e => e.day === '2026-11-10' && e.name === '手動競合テスト'), '手動入力イベントも保存される');
    assert.deepEqual(errors, [], '[手動イベント保存競合] pageerror');
    await context.close();
    console.log('  OK 5. 手動イベント保存（_saveMeruhenEvents）の競合再適用と本体ID維持');
  }

  console.log('PASS: 保存競合・共有タイムアウト・カレンダー索引解放の回帰試験（6シナリオ）');
} finally {
  await browser.close();
  await new Promise(resolve => server.close(resolve));
}
