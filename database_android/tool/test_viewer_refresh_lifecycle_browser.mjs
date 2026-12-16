// Build viewer_main.dart and stage_viewer.py before this browser test.
// メルヘン閲覧ページの起動（_start）とGoogleドライブ更新（_refreshFromDrive）のライフサイクル回帰試験（2026-12-15）。
// ・自動更新（要約経路・共有イベントと🌈反映・本体ID維持・B0〜B5全照合と実行順序）
// ・手動更新（更新なし通知＋共有反映＋B0〜B5非実行 → 更新ありで保存＋B0〜B5全照合）
// ・保存失敗時の旧表示維持・エラー表示・本体不変・B0〜B5非実行・再操作可能
// ・端末だけの過去日がある場合（要約フォールバック経路で過去日と kept_older を保持）
// SNAPSHOT_OUT を指定すると、修正前後の同一入力比較用スナップショット JSON を書き出す。
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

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
const SCRIPT = 'https://script.google.com/macros/s/AKfycbLIFECYCLETEST/exec';
const hash = text => createHash('sha256').update(text).digest('hex');

const OLD_EXPORT = '2026-11-10T23:50:00+09:00';
const NEW_EXPORT = '2026-11-11T00:20:00+09:00';

const makeRow = (store, day, machine, rack, games, bb, rb, endY = 60) => ({
  store,
  day,
  machine,
  rack,
  games,
  bb,
  rb,
  at_art: 0,
  max_hold: 1500,
  my: 800,
  net_medals: 600,
  detail_url: `https://example.invalid/graph?store=${store}&day=${day}&rack=${rack}`,
  graph_measurement: {
    baseline_y: 100,
    peak_y: 40,
    trough_y: 110,
    end_y: endY,
    curve_index: rack,
    x_min: 0,
    x_max: games,
    confidence: 'measured',
    calibration: [0, 100, 200],
    note: '',
  },
});

const day10Rows = [
  makeRow('nagamachiminami', '2026-11-10', 'マイジャグラーV', 101, 5200, 24, 18, 45),
  makeRow('nagamachiminami', '2026-11-10', 'マイジャグラーV', 102, 4800, 18, 12, 70),
  makeRow('nagamachiminami', '2026-11-10', 'マイジャグラーV', 103, 4600, 17, 11, 72),
  makeRow('nagamachiminami', '2026-11-10', 'マイジャグラーV', 104, 4400, 15, 10, 78),
  makeRow('saiwaichou', '2026-11-10', 'アイムジャグラーEX', 201, 5000, 22, 16, 50),
  makeRow('saiwaichou', '2026-11-10', 'アイムジャグラーEX', 202, 4200, 14, 10, 80),
];
const day11OldRows = [
  makeRow('nagamachiminami', '2026-11-11', 'マイジャグラーV', 101, 5400, 25, 19, 42),
  makeRow('nagamachiminami', '2026-11-11', 'マイジャグラーV', 102, 4600, 16, 11, 75),
  makeRow('nagamachiminami', '2026-11-11', 'マイジャグラーV', 103, 4700, 18, 13, 68),
  makeRow('nagamachiminami', '2026-11-11', 'マイジャグラーV', 104, 4300, 14, 9, 82),
  makeRow('saiwaichou', '2026-11-11', 'アイムジャグラーEX', 201, 5100, 21, 17, 48),
  makeRow('saiwaichou', '2026-11-11', 'アイムジャグラーEX', 202, 4100, 13, 9, 85),
];
const day11NewRows = [
  ...day11OldRows.slice(0, 1),
  makeRow('nagamachiminami', '2026-11-11', 'マイジャグラーV', 102, 5600, 28, 22, 35),
  ...day11OldRows.slice(2),
  makeRow('nagamachiminami', '2026-11-11', 'マイジャグラーV', 105, 6000, 30, 24, 30),
];
const dayOlderRows = [
  makeRow('nagamachiminami', '2026-10-01', 'マイジャグラーV', 101, 4500, 19, 14, 55),
  makeRow('saiwaichou', '2026-10-01', 'アイムジャグラーEX', 201, 4300, 17, 13, 60),
];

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

const oldEvent = {
  store: 'nagamachiminami',
  day: '2026-11-10',
  name: '端末の旧イベント',
  updated_at: '2026-11-10T20:00:00+09:00',
};
const oldMark = {
  store: 'nagamachiminami',
  day: '2026-11-10',
  rack: 101,
  on: true,
  updated_at: '2026-11-10T21:00:00+09:00',
};

async function readStorage(page) {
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
    const rawBody = await get('data');
    const bodyId = await get('data_id');
    const marks = await get('rainbow_marks');
    db.close();
    const diag = JSON.parse(localStorage.getItem('database-viewer-diag') || 'null');
    const dayNet = localStorage.getItem('database-viewer-day-net');
    let normalizedBody = null;
    if (rawBody) {
      const parsed = JSON.parse(rawBody);
      if ('loaded_at' in parsed) parsed.loaded_at = '<FIXED>';
      normalizedBody = JSON.stringify(parsed);
    }
    return {rawBody, normalizedBody, bodyId, marks, diag, hasDayNetTable: Boolean(dayNet)};
  });
}

async function readSemanticsTexts(page) {
  return page.evaluate(() => {
    const out = [];
    const walk = root => {
      if (!root) return;
      for (const el of root.querySelectorAll('[aria-label], flt-semantics')) {
        const label = el.getAttribute?.('aria-label');
        if (label) out.push(label);
        const text = (el.textContent || '').trim();
        if (text && el.children.length === 0) out.push(text);
      }
      for (const el of root.querySelectorAll('*')) {
        if (el.shadowRoot) walk(el.shadowRoot);
      }
    };
    walk(document);
    return [...new Set(out)];
  });
}

function stripTimestampsFromDiag(diag) {
  if (!diag) return null;
  const pick = obj => {
    if (!obj) return null;
    const copy = {...obj};
    delete copy.at;
    return copy;
  };
  return {
    b0: pick(diag.check),
    b1: pick(diag.calendar),
    b2: pick(diag.scores),
    b3: pick(diag.trend),
    b4: pick(diag.nextday),
    b5: pick(diag.variety),
    running: diag.running ?? null,
    phaseCounts: Object.fromEntries(
      Object.entries(diag.phases || {}).map(([k, v]) => [k, {count: v.count, unfinished: v.unfinished}]),
    ),
  };
}

function assertB0ToB5OrderAndMatch(diag, label) {
  assert.ok(diag, `[${label}] 診断ログが存在する`);
  assert.equal(diag.running, null, `[${label}] 完了後に running が null`);
  for (const [stage, key] of [
    ['B0', 'check'],
    ['B1', 'calendar'],
    ['B2', 'scores'],
    ['B3', 'trend'],
    ['B4', 'nextday'],
    ['B5', 'variety'],
  ]) {
    assert.equal(diag[key]?.status, 'match', `[${label}] ${stage}(${key}) は match: ${JSON.stringify(diag[key])}`);
    assert.equal(diag.phases?.[key]?.unfinished, 0, `[${label}] ${stage} unfinished==0`);
  }
  assert.equal(diag.calendar?.switched, true, `[${label}] B1 switched==true（本体ID維持）`);
  const order = ['drive', 'check', 'calendar', 'scores', 'trend', 'nextday', 'variety'];
  const times = order.map(k => Date.parse(diag.phases[k].last_at));
  for (let i = 1; i < times.length; i++) {
    assert.ok(
      times[i] >= times[i - 1],
      `[${label}] 実行順序 ${order[i - 1]}(${diag.phases[order[i - 1]].last_at}) <= ${order[i]}(${diag.phases[order[i]].last_at})`,
    );
  }
}

async function seedBrowser(page, {storedDoc, cachedParts, remoteVersion, oldExport}) {
  await page.goto(`${origin}/setup`);
  await page.evaluate(async ({url, body, parts, oldExport, remoteVersion}) => {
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
    tx.objectStore('kv').put('initial-body-id-001', 'data_id');
    await done(tx);
    kv.close();
    if (parts) {
      const key = url + '|meruhen';
      const cache = await open('database-viewer-parts-v1', 2, ['snapshots', 'history-heads', 'history-days']);
      tx = cache.transaction(['history-heads', 'history-days'], 'readwrite');
      for (const p of parts.manifest.parts) {
        tx.objectStore('history-days').put({parts: {[p.hash]: parts.texts[p.hash]}}, key + '|' + p.day);
      }
      tx.objectStore('history-heads').put(
        {header: {...parts.manifest.header, parts_at: oldExport}, days: parts.manifest.days, revision: 1},
        key,
      );
      await done(tx);
      cache.close();
    }
  }, {url: SCRIPT, body: storedDoc, parts: cachedParts, oldExport, remoteVersion});
}

async function waitForDiag(page, predicate, timeoutMs = 60000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const diag = await page.evaluate(() => {
      try { return JSON.parse(localStorage.getItem('database-viewer-diag') || 'null'); }
      catch { return null; }
    }).catch(() => null);
    if (predicate(diag)) return diag;
    await page.waitForTimeout(200);
  }
  throw new Error('診断ログが条件を満たす前にタイムアウトしました');
}

const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.CHROMIUM_PATH || undefined,
  args: ['--no-sandbox'],
});

const snapshots = {};
try {
  const oldParts = buildPartsManifest([
    {day: '2026-11-10', rows: day10Rows},
    {day: '2026-11-11', rows: day11OldRows},
  ], OLD_EXPORT);
  const newParts = buildPartsManifest([
    {day: '2026-11-10', rows: day10Rows},
    {day: '2026-11-11', rows: day11NewRows},
  ], NEW_EXPORT);

  const baseStoredDoc = {
    header: makeHeader(OLD_EXPORT),
    records: [...day10Rows, ...day11OldRows],
    candidates: [],
    date_events: [oldEvent],
    rainbow_marks: [oldMark],
    history_days: ['2026-11-10', '2026-11-11'],
    file: 'Googleドライブ（自動）',
    loaded_at: OLD_EXPORT,
  };

  // 1. 自動更新（要約経路・共有イベント＆🌈反映・本体ID維持・B0〜B5全照合＆順序）
  {
    const context = await browser.newContext({viewport: {width: 393, height: 2400}});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    const sharedEvent = {
      store: 'nagamachiminami',
      day: '2026-11-11',
      name: '共有イベント自動反映',
      updated_at: '2026-11-11T09:00:00+09:00',
    };
    const sharedRainbow = {
      store: 'nagamachiminami',
      day: '2026-11-11',
      rack: 101,
      on: true,
      updated_at: '2026-11-11T09:05:00+09:00',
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
      if (u.searchParams.get('file') === 'events') {
        return json({format: 'database-events', version: 1, events: [sharedEvent]});
      }
      if (u.searchParams.get('file') === 'rainbow') {
        return json({format: 'database-rainbow', version: 1, marks: [sharedRainbow]});
      }
      return json({error: 'not provided'});
    });

    await seedBrowser(page, {
      storedDoc: baseStoredDoc,
      cachedParts: oldParts,
      remoteVersion: 'parts:' + oldParts.manifest.revision,
      oldExport: OLD_EXPORT,
    });
    await page.goto(`${origin}${prefix}?semantics`);
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    const diag = await waitForDiag(page, d => Boolean(d?.variety?.status && !d.running));
    await page.waitForTimeout(300);

    const st = await readStorage(page);
    assertB0ToB5OrderAndMatch(diag, 'auto_update_summary');
    assert.ok(st.bodyId && st.bodyId !== 'initial-body-id-001', '新しい本体IDが保存される');
    assert.equal(st.hasDayNetTable, true, 'B1の差枚表が保存される');
    const savedDoc = JSON.parse(st.normalizedBody);
    assert.equal(savedDoc.records.length, 13);
    assert.ok(savedDoc.date_events.some(e => e.name === '共有イベント自動反映'), '共有イベントが本体へ保存される');
    assert.ok(savedDoc.date_events.some(e => e.name === '端末の旧イベント'), '旧イベントも保持される');
    const savedMarks = JSON.parse(st.marks);
    assert.ok(savedMarks.some(m => m.day === '2026-11-11' && m.rack === 101 && m.on === true), '共有🌈が端末印へ反映される');

    await page.getByText('13台', {exact: false}).first().waitFor({timeout: 15000});
    await page.getByText('共有イベント自動反映', {exact: false}).first().waitFor({timeout: 15000});
    await page.getByText('マイジャグラーV', {exact: false}).first().waitFor({timeout: 15000});
    const semTexts = await readSemanticsTexts(page);
    // 採点・機種一覧の行が画面に出ていることを確認
    const scoreLines = semTexts.filter(t => t.includes('マイジャグラーV') || t.includes('共有イベント自動反映') || t.includes('点'));
    assert.ok(scoreLines.length > 0, '採点・表示テキストが描画されている');
    assert.deepEqual(errors, [], '[auto_update_summary] pageerror');

    snapshots.auto_update_summary = {
      normalizedBody: st.normalizedBody,
      marks: st.marks,
      hasDayNetTable: st.hasDayNetTable,
      diag: stripTimestampsFromDiag(st.diag),
      scoreLines: scoreLines.sort(),
    };
    await context.close();
    console.log('  OK 1. 自動更新（要約経路・共有イベント/🌈・本体ID・B0〜B5全照合＆順序）');
  }

  // 2. 手動更新：更新なし通知（共有は反映・B0〜B5は非実行）→ 更新ありで保存・B0〜B5全照合
  {
    const context = await browser.newContext({viewport: {width: 393, height: 852}});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    let serveNew = false;
    let sharedEventsPayload = [];
    let sharedRainbowPayload = [];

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
      if (u.searchParams.get('file') === 'events') {
        return json({format: 'database-events', version: 1, events: sharedEventsPayload});
      }
      if (u.searchParams.get('file') === 'rainbow') {
        return json({format: 'database-rainbow', version: 1, marks: sharedRainbowPayload});
      }
      return json({error: 'not provided'});
    });

    await seedBrowser(page, {
      storedDoc: baseStoredDoc,
      cachedParts: oldParts,
      remoteVersion: 'parts:' + oldParts.manifest.revision,
      oldExport: OLD_EXPORT,
    });
    await page.goto(`${origin}${prefix}?semantics`);
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    // 起動時の自動更新（更新なし）が終わるまで待つ
    await waitForDiag(page, d => (d?.phases?.drive?.count ?? 0) >= 1 && !d.running);
    await page.getByRole('button', {name: 'Googleドライブの最新を読み込む'}).waitFor({timeout: 30000});
    // ボタンが有効になるまで待つ（_syncing == false）
    await page.waitForFunction(() => {
      const btn = [...document.querySelectorAll('flt-semantics[role="button"], button')].find(
        e => (e.getAttribute('aria-label') || e.textContent || '').includes('Googleドライブの最新を読み込む'),
      );
      return btn && btn.getAttribute('aria-disabled') !== 'true';
    }, {timeout: 30000});

    // 2a: 手動更新（更新なし）＋ 共有イベント＆🌈あり
    sharedEventsPayload = [{
      store: 'nagamachiminami',
      day: '2026-11-11',
      name: '更新なし時の共有イベント',
      updated_at: '2026-11-11T10:00:00+09:00',
    }];
    sharedRainbowPayload = [{
      store: 'nagamachiminami',
      day: '2026-11-11',
      rack: 102,
      on: true,
      updated_at: '2026-11-11T10:05:00+09:00',
    }];
    await page.getByRole('button', {name: 'Googleドライブの最新を読み込む'}).click();
    await page.getByText('Googleドライブの内容は変わっていません', {exact: false}).first().waitFor({timeout: 30000});
    await waitForDiag(page, d => (d?.phases?.drive?.count ?? 0) >= 2 && !d.running);
    await page.getByText('更新なし時の共有イベント', {exact: false}).first().waitFor({timeout: 15000});
    // 共有の取り込みはイベント→🌈の順で、イベントが画面に出た時点では🌈の保存がまだのことがある（2026-12-17、全体ゲートで
    // 🌈の保存が null のまま読んで落ちた）。🌈の保存がそろうまで待ってから読む。
    const sharedRack102 = st => { try { return JSON.parse(st.marks).some(m => m.rack === 102 && m.on === true); } catch { return false; } };
    let stUnchanged = await readStorage(page);
    for (let i = 0; i < 75 && !sharedRack102(stUnchanged); i++) { await page.waitForTimeout(200); stUnchanged = await readStorage(page); }
    assert.equal(stUnchanged.diag.check ?? null, null, '更新なしではB0〜B5を実行しない');
    assert.equal(stUnchanged.diag.variety ?? null, null, '更新なしではB5を実行しない');
    assert.equal(stUnchanged.bodyId, 'initial-body-id-001', '更新なしの共有イベント反映で本体IDを保つ');
    assert.equal(JSON.parse(stUnchanged.normalizedBody).records.length, 12);
    assert.ok(JSON.parse(stUnchanged.marks).some(m => m.rack === 102 && m.on === true), '更新なしでも共有🌈を反映');

    // 2b: 手動更新（更新あり）
    serveNew = true;
    await page.waitForFunction(() => {
      const btn = [...document.querySelectorAll('flt-semantics[role="button"], button')].find(
        e => (e.getAttribute('aria-label') || e.textContent || '').includes('Googleドライブの最新を読み込む'),
      );
      return btn && btn.getAttribute('aria-disabled') !== 'true';
    }, {timeout: 30000});
    await page.getByRole('button', {name: 'Googleドライブの最新を読み込む'}).click();
    await page.getByText('Googleドライブの最新（13台）を読み込みました。', {exact: false}).first().waitFor({timeout: 30000});
    const diagManual = await waitForDiag(page, d => Boolean(d?.variety?.status && !d.running));
    await page.waitForTimeout(300);
    const stManual = await readStorage(page);
    assertB0ToB5OrderAndMatch(diagManual, 'manual_updated');
    assert.equal(JSON.parse(stManual.normalizedBody).records.length, 13);
    assert.ok(JSON.parse(stManual.normalizedBody).date_events.some(e => e.name === '更新なし時の共有イベント'));
    assert.deepEqual(errors, [], '[manual_unchanged_and_updated] pageerror');

    snapshots.manual_unchanged = {
      normalizedBody: stUnchanged.normalizedBody,
      marks: stUnchanged.marks,
      diag: stripTimestampsFromDiag(stUnchanged.diag),
    };
    snapshots.manual_updated = {
      normalizedBody: stManual.normalizedBody,
      marks: stManual.marks,
      hasDayNetTable: stManual.hasDayNetTable,
      diag: stripTimestampsFromDiag(stManual.diag),
    };
    await context.close();
    console.log('  OK 2. 手動更新（更新なし通知＋共有反映＋B0〜B5非実行 → 更新ありでB0〜B5全照合）');
  }

  // 3. 保存失敗時の旧表示維持・エラー表示・本体不変・B0〜B5非実行
  {
    const context = await browser.newContext({viewport: {width: 393, height: 852}});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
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

    await seedBrowser(page, {
      storedDoc: baseStoredDoc,
      cachedParts: oldParts,
      remoteVersion: 'parts:' + oldParts.manifest.revision,
      oldExport: OLD_EXPORT,
    });
    // 本体の保存（kv の 'data' への put）だけを QuotaExceededError で失敗させる
    await page.addInitScript(() => {
      const origPut = IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put = function(value, key) {
        if (this.name === 'kv' && key === 'data') {
          throw new DOMException('synthetic quota', 'QuotaExceededError');
        }
        return origPut.apply(this, arguments);
      };
    });
    await page.goto(`${origin}${prefix}?semantics`);
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    const diagFail = await waitForDiag(page, d => (d?.phases?.drive?.count ?? 0) >= 1 && !d.running);
    await page.getByText('Googleドライブから読めませんでした（前に読み込んだ内容を表示しています）。', {exact: false}).first().waitFor({timeout: 30000});
    await page.getByText('12台', {exact: false}).first().waitFor({timeout: 15000});
    assert.equal(await page.getByText('13台', {exact: false}).count(), 0, '保存失敗時に新表示の13台へ切り替わらない');

    const stFail = await readStorage(page);
    assert.equal(JSON.parse(stFail.normalizedBody).records.length, 12, '保存済みの旧本体12台が不変');
    assert.equal(stFail.bodyId, 'initial-body-id-001', '失敗時に本体IDが変わらない');
    assert.equal(diagFail.check ?? null, null, '保存失敗時はB0を実行しない');
    assert.equal(diagFail.variety ?? null, null, '保存失敗時はB5を実行しない');
    assert.equal(diagFail.save_fail?.name, 'QuotaExceededError');
    assert.deepEqual(errors, [], '[save_failure_keeps_old] pageerror');

    snapshots.save_failure_keeps_old = {
      normalizedBody: stFail.normalizedBody,
      bodyId: stFail.bodyId,
      diag: stripTimestampsFromDiag(stFail.diag),
      saveFailName: stFail.diag.save_fail?.name ?? null,
    };
    await context.close();
    console.log('  OK 3. 保存失敗時の旧表示維持・本体不変・B0〜B5非実行');
  }

  // 4. 端末だけの過去日がある場合（要約フォールバック経路で過去日保持・kept_older）
  {
    const context = await browser.newContext({viewport: {width: 393, height: 852}});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    // Drive はクラシック形式（2026-11-10・2026-11-11 のみ）を返す。端末の本体には 2026-10-01 があるため
    // prepareMergeFromSummary が null を返し、loadViewerData() + prepareMerge の経路へ落ちる。
    const classicFresh = {
      format: 'database-backup',
      version: 1,
      source: 'pc-viewer',
      exported_at: NEW_EXPORT,
      date_events: [{
        store: 'nagamachiminami',
        day: '2026-11-11',
        name: 'Drive新イベント',
        updated_at: '2026-11-11T08:00:00+09:00',
      }],
      records: [...day10Rows, ...day11NewRows],
    };
    await context.route('https://script.google.com/**', route => {
      const u = new URL(route.request().url());
      const headers = {'access-control-allow-origin': '*'};
      const json = body => route.fulfill({status: 200, contentType: 'application/json', headers, body: JSON.stringify(body)});
      if (u.searchParams.has('check')) {
        return json({format: 'drive-check', version: 'classic-v2', name: 'database-viewer.json'});
      }
      if (u.searchParams.has('file')) {
        return json({error: 'not provided'});
      }
      return json(classicFresh);
    });

    const storedWithOlder = {
      header: makeHeader(OLD_EXPORT),
      records: [...dayOlderRows, ...day10Rows],
      candidates: [],
      date_events: [oldEvent],
      rainbow_marks: [oldMark],
      file: 'Googleドライブ（自動）',
      loaded_at: OLD_EXPORT,
    };
    await seedBrowser(page, {
      storedDoc: storedWithOlder,
      cachedParts: null,
      remoteVersion: 'classic-v1',
      oldExport: OLD_EXPORT,
    });
    await page.goto(`${origin}${prefix}?semantics`);
    await page.waitForSelector('flt-glass-pane', {state: 'attached', timeout: 60000});
    await waitForDiag(page, d => (d?.phases?.drive?.count ?? 0) >= 1 && (d?.phases?.variety?.count ?? 0) >= 1 && !d.running);
    await page.waitForTimeout(300);

    const stOlder = await readStorage(page);
    const docOlder = JSON.parse(stOlder.normalizedBody);
    const days = [...new Set(docOlder.records.map(r => r.day))].sort();
    assert.deepEqual(days, ['2026-10-01', '2026-11-10', '2026-11-11'], '端末だけの過去日2026-10-01が保持される');
    assert.equal(docOlder.kept_older, 2, 'kept_older=2が記録される');
    assert.equal(docOlder.records.length, 15);
    assert.ok(docOlder.date_events.some(e => e.name === '端末の旧イベント'));
    assert.ok(docOlder.date_events.some(e => e.name === 'Drive新イベント'));
    await page.getByText('うち2台は前に読み込んだ古い日の記録', {exact: false}).first().waitFor({timeout: 15000});
    assert.deepEqual(errors, [], '[device_only_older_day] pageerror');

    snapshots.device_only_older_day = {
      normalizedBody: stOlder.normalizedBody,
      marks: stOlder.marks,
      diag: stripTimestampsFromDiag(stOlder.diag),
    };
    await context.close();
    console.log('  OK 4. 端末だけの過去日がある場合（要約フォールバックで過去日・kept_older保持）');
  }

  if (process.env.SNAPSHOT_OUT) {
    await fs.writeFile(process.env.SNAPSHOT_OUT, JSON.stringify(snapshots, null, 2) + '\n', 'utf8');
  }
  console.log('PASS: 閲覧ページの起動・Drive更新ライフサイクル回帰試験（4シナリオ）');
} finally {
  await browser.close();
  await new Promise(resolve => server.close(resolve));
}
