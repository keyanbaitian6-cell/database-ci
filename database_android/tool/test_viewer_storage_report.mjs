// 閲覧ページの保存の診断（web/storage_report.mjs、2026-10-31）。保存した内容を読み直さず・変えず、
// 無い保存先を作らず、読み込みが途中で終わった回数を次に開いたときに数えることを確かめる。
import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import {DIAG_KEY, DRIVE_HOLD_MS, CHECK_HOLD_MS, CALENDAR_HOLD_MS, driveHold, checkHold, calendarHold, recordCheck, recordCalendar, recordSaveFailure, recordScores, scoresHold, SCORES_HOLD_MS, recordTrend, trendHold, TREND_HOLD_MS, recordNextDay, nextDayHold, NEXTDAY_HOLD_MS, recordVariety, varietyHold, VARIETY_HOLD_MS, recordAnswer, answerHold, ANSWER_HOLD_MS, phaseStarted, phaseFinished, storageReportLines} from '../web/storage_report.mjs';

function memoryStorage(initial = {}) {
  const items = new Map(Object.entries(initial));
  return {get length() { return items.size; }, key: i => [...items.keys()][i] ?? null,
    getItem: k => items.has(k) ? items.get(k) : null, setItem: (k, v) => items.set(k, String(v)), removeItem: k => items.delete(k)};
}
// 別のタブ（別プロセス）の localStorage は、書いた内容が少し遅れて届く。[lag] を呼ぶと、そのときの中身を見せ続け、
// [catchUp] で追いつく。自分で書いた項目はすぐ見え、ほかのタブにもすぐ届く（あとから書いたほうが残る）。
function laggingStorage(shared) {
  let seen = null;
  const copy = () => new Map(Array.from({length: shared.length}, (_, i) => [shared.key(i), shared.getItem(shared.key(i))]));
  const view = () => seen ?? copy();
  return {lag() { seen = copy(); }, catchUp() { seen = null; },
    get length() { return view().size; }, key: i => [...view().keys()][i] ?? null, getItem: k => view().get(k) ?? null,
    setItem(k, v) { seen?.set(k, String(v)); shared.setItem(k, v); }, removeItem(k) { seen?.delete(k); shared.removeItem(k); }};
}
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
const at = text => () => new Date(text);

test('読み込みの途中でページが終わったら、次に始めたときに1回数える', async () => {
  const storage = memoryStorage();
  await phaseStarted('open', {storage, now: at('2026-10-31T00:00:00Z')});
  phaseFinished('open', {storage, now: at('2026-10-31T00:00:02.5Z')});
  await phaseStarted('drive', {storage, now: at('2026-10-31T00:00:03Z')});
  // ここでSafariが落ちた。次に開く。
  await phaseStarted('open', {storage, now: at('2026-10-31T01:00:00Z')});
  phaseFinished('open', {storage, now: at('2026-10-31T01:00:01Z')});
  const log = JSON.parse(storage.getItem(DIAG_KEY));
  assert.deepEqual(log.phases.open, {count: 2, unfinished: 0, last_ms: 1000, max_ms: 2500,
    last_at: '2026-10-31T01:00:01.000Z', last_unfinished_at: null});
  assert.equal(log.phases.drive.unfinished, 1);
  assert.equal(log.phases.drive.count, 0);
  assert.equal(log.phases.drive.last_unfinished_at, '2026-10-31T00:00:03.000Z');
  assert.deepEqual(log.runs, {}, '終わった実行・数えた実行は残らない');
  phaseFinished('drive', {storage});  // 始めていない区切りは数えない
  assert.equal(JSON.parse(storage.getItem(DIAG_KEY)).phases.drive.count, 0);
  await phaseStarted('unknown', {storage});
  assert.deepEqual(JSON.parse(storage.getItem(DIAG_KEY)).runs, {}, '知らない区切りは記録しない');
});

test('壊れた記録・書けない保存でも止まらない', async () => {
  const storage = memoryStorage({[DIAG_KEY]: '{壊れた'});
  await phaseStarted('open', {storage});
  assert.deepEqual(Object.values(JSON.parse(storage.getItem(DIAG_KEY)).runs).map(r => r.phase), ['open']);
  const broken = {getItem() { throw new Error('denied'); }, setItem() { throw new Error('denied'); }};
  await assert.doesNotReject(async () => { await phaseStarted('open', {storage: broken}); phaseFinished('open', {storage: broken}); });
});

test('確認できない項目は「確認できません」と書き、作らない理由を示す', async () => {
  const lines = storageReportLines({estimate: null, persisted: null, databases: null, others: null, inspected: {},
    failed: [], loaded: null, log: {version: 1, running: null, phases: {}}, local_chars: null});
  assert.ok(lines.includes('保存領域の使用量：このブラウザでは確認できません'));
  assert.ok(lines.includes('本体の大きさ：このページではまだ読み込んでいません'));
  assert.ok(lines.some(l => l.startsWith('保存先の一覧：このブラウザでは確認できません（開くと空の保存先を作ってしまうため')));
  assert.ok(lines.includes('起動時の読み込み：まだ記録がありません'));
  assert.ok(lines.includes('Googleドライブの更新：まだ記録がありません'));
});

test('実際のIndexedDBで、本体を読まず・無い保存先を作らずに件数と大きさを出す', async () => {
  const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
  const code = await fs.readFile(new URL('../web/storage_report.mjs', import.meta.url));
  const server = http.createServer((req, res) => {
    res.setHeader('content-type', req.url === '/storage_report.mjs' ? 'text/javascript' : 'text/html');
    res.end(req.url === '/storage_report.mjs' ? code : '<!doctype html><meta charset="utf-8"><title>保存の診断試験</title>');
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || undefined, args: ['--no-sandbox']});
  try {
    const page = await browser.newPage();
    await page.goto(`http://127.0.0.1:${server.address().port}`);
    const result = await page.evaluate(async () => {
      const open = (name, version, upgrade) => new Promise((resolve, reject) => {
        const q = indexedDB.open(name, version); q.onupgradeneeded = () => upgrade(q.result);
        q.onsuccess = () => resolve(q.result); q.onerror = () => reject(q.error);
      });
      const put = (db, store, entries) => new Promise((resolve, reject) => {
        const tx = db.transaction(store, 'readwrite');
        for (const [k, v] of entries) tx.objectStore(store).put(v, k);
        tx.oncomplete = resolve; tx.onerror = () => reject(tx.error);
      });
      // 閲覧ページ（web/index.html）と同じ形の保存先。本体は大きな文字列。
      const body = '{"format":"database-backup","version":1,"records":[' + '{"x":1},'.repeat(200000) + '{"x":1}]}';
      let db = await open('database-viewer', 1, d => d.createObjectStore('kv'));
      await put(db, 'kv', [['data', body], ['active_source', 'meruhen'], ['rainbow_marks', JSON.stringify([{store: 's', day: '2026-10-30', rack: 1}, {store: 's', day: '2026-10-30', rack: 2}])]]);
      db.close();
      db = await open('database-viewer-parts-v1', 2, d => { for (const n of ['snapshots', 'history-heads', 'history-days']) d.createObjectStore(n); });
      await put(db, 'history-heads', [['k', {days: ['2026-10-29', '2026-10-30']}]]);
      await put(db, 'history-days', [['k|2026-10-29', {parts: {}}], ['k|2026-10-30', {parts: {}}]]);
      db.close();
      localStorage.setItem('database-viewer-remote', 'https://script.google.com/macros/s/x/exec');
      // 読んだ本文を記録する（本体 'data' を読まないことを確かめる）。
      const reads = [];
      for (const method of ['get', 'getAll', 'openCursor']) {
        const original = IDBObjectStore.prototype[method];
        IDBObjectStore.prototype[method] = function(...args) { reads.push(`${this.name}:${method}:${args[0] ?? ''}`); return original.apply(this, args); };
      }
      const diag = await import('/storage_report.mjs');
      await diag.phaseStarted('open'); diag.phaseFinished('open');
      await diag.phaseStarted('drive');  // 終わる前にページが終わった
      await diag.phaseStarted('open'); diag.phaseFinished('open');
      const report = await diag.collectStorageReport({loaded: {chars: body.length, source: 'meruhen'}});
      const diagnosticReads = [...reads];
      const names = (await indexedDB.databases()).map(d => d.name).sort();
      // 診断のあとも、ページ本体は同じ版で保存先を開いて本体を読める。
      db = await open('database-viewer', 1, () => { throw new Error('作り直しになった'); });
      const kept = await new Promise(r => { const q = db.transaction('kv').objectStore('kv').get('data'); q.onsuccess = () => r(q.result.length); });
      db.close();
      return {lines: diag.storageReportLines(report), reads: diagnosticReads, names, kept, bodyChars: body.length, report};
    });
    assert.deepEqual(result.names, ['database-viewer', 'database-viewer-parts-v1'], '無い保存先（新しい日別保存・P’s CUBE）を作らない');
    assert.deepEqual(result.reads, ['kv:get:rainbow_marks'], '本体や日別の本文は読まない（数と小さな🌈の印だけ）');
    assert.equal(result.kept, result.bodyChars, '本体は変わらない');
    const text = result.lines.join('\n');
    assert.match(text, /^この端末の保存（診断）：保存した内容は読み直さず、変えていません。/);
    assert.match(text, /保存領域：約[\d.,]+MBを使用／上限の目安 約[\d.,]+MB/);
    assert.match(text, /本体（前に読み込んだ内容）：約1\.5MB（1,600,0\d\d文字、このページで読み込んだときの大きさ）/);
    assert.match(text, /本体の保存先：メルヘンの本体あり・🌈の印（本体と別）2件（\d+文字）/);
    assert.match(text, /日別キャッシュ（Googleの部品）：2日分（接続先1件・旧形式0件）/);
    assert.match(text, /新しい日別保存：まだ使っていません/);
    assert.doesNotMatch(text, /P’s CUBEの保存先/);
    assert.match(text, /小さな設定の保存（localStorage）：\d+文字/);
    assert.match(text, /起動時の読み込み：最後まで終わった2回・前回[\d.]+秒・最長[\d.]+秒・途中で終わった0回/);
    assert.match(text, /Googleドライブの更新：最後まで終わった0回・途中で終わった1回（最後：.+に始めた分）/);
    assert.deepEqual(result.report.failed, []);
  } finally { await browser.close(); await new Promise(r => server.close(r)); }
});

test('更新の途中で終わっていたら、そこから6時間は起動時の自動更新を止める印を出す（2026-11-18）', async () => {
  const storage = memoryStorage();
  assert.equal(driveHold({storage, now: at('2026-11-18T00:00:00Z')}), null, '記録なしは止めない');
  await phaseStarted('drive', {storage, now: at('2026-11-18T00:27:00Z')});
  // ここでSafariが落ちた。次に開く（起動時の読み込みを始める）。
  await phaseStarted('open', {storage, now: at('2026-11-18T00:30:00Z')});
  const until = '2026-11-18T06:27:00.000Z';
  assert.equal(driveHold({storage, now: at('2026-11-18T00:30:00Z')}), until);
  assert.equal(driveHold({storage, now: at('2026-11-18T06:26:59Z')}), until, '6時間たつ直前まで止める');
  assert.equal(driveHold({storage, now: at('2026-11-18T06:27:00Z')}), null, '6時間たったら止めない');
  assert.equal(DRIVE_HOLD_MS, 6 * 3600 * 1000);
  // 起動時の読み込みだけが落ちた（更新の途中ではない）のでは、止める印は出ない。
  const other = memoryStorage();
  await phaseStarted('open', {storage: other, now: at('2026-11-18T00:00:00Z')});
  await phaseStarted('open', {storage: other, now: at('2026-11-18T00:05:00Z')});
  assert.equal(driveHold({storage: other, now: at('2026-11-18T00:06:00Z')}), null);
  // 更新が最後まで終わったら印は消える。途中の回数・時間の記録は残る。
  phaseFinished('open', {storage, now: at('2026-11-18T00:30:01Z')});
  await phaseStarted('drive', {storage, now: at('2026-11-18T00:31:00Z')});
  assert.equal(driveHold({storage, now: at('2026-11-18T00:31:00Z')}), until, '更新が終わるまでは印のまま');
  phaseFinished('drive', {storage, now: at('2026-11-18T00:31:30Z')});
  assert.equal(driveHold({storage, now: at('2026-11-18T00:32:00Z')}), null);
  const log = JSON.parse(storage.getItem(DIAG_KEY));
  assert.equal(log.drive_halt, undefined);
  assert.equal(log.phases.drive.unfinished, 1);
  assert.equal(log.phases.drive.count, 1);
});

test('止める印は、壊れた記録・書けない保存・大きく戻った時計では、止め続けない', async () => {
  const broken = memoryStorage({[DIAG_KEY]: '{壊れた'});
  assert.equal(driveHold({storage: broken}), null);
  const denied = {getItem() { throw new Error('denied'); }, setItem() { throw new Error('denied'); }};
  assert.equal(driveHold({storage: denied}), null);
  const badTime = memoryStorage({[DIAG_KEY]: JSON.stringify({version: 1, running: null, phases: {}, drive_halt: {at: '不明'}})});
  assert.equal(driveHold({storage: badTime}), null);
  const future = memoryStorage({[DIAG_KEY]: JSON.stringify({version: 1, running: null, phases: {}, drive_halt: {at: '2030-01-01T00:00:00Z'}})});
  assert.equal(driveHold({storage: future, now: at('2026-11-18T00:00:00Z')}), null, '時計が6時間より大きく戻っていたら信じない');
});

test('段階B0の照合：途中で終わったら24時間は照合だけを止め、結果を控えて画面に出す（2026-11-18）', async () => {
  const storage = memoryStorage();
  // 照合の記録が無いうちは行を出さない（P’s CUBEのページなど、照合しないページ）。
  assert.ok(!storageReportLines({log: JSON.parse(storage.getItem(DIAG_KEY) || '{"version":1,"phases":{}}'), databases: null}).some(l => l.includes('照合')));
  await phaseStarted('check', {storage, now: at('2026-11-18T07:00:00Z')});
  // ここでSafariが落ちた。次に開く。
  await phaseStarted('open', {storage, now: at('2026-11-18T07:10:00Z')});
  assert.equal(checkHold({storage, now: at('2026-11-18T07:10:00Z')}), '2026-11-19T07:00:00.000Z');
  assert.equal(checkHold({storage, now: at('2026-11-19T07:00:00Z')}), null, '24時間たったら止めない');
  assert.equal(driveHold({storage, now: at('2026-11-18T07:10:00Z')}), null, 'Googleの更新は止めない');
  assert.equal(CHECK_HOLD_MS, 24 * 3600 * 1000);
  phaseFinished('open', {storage});
  await phaseStarted('check', {storage, now: at('2026-11-19T08:00:00Z')});
  phaseFinished('check', {storage, now: at('2026-11-19T08:00:03Z')});
  assert.equal(checkHold({storage, now: at('2026-11-19T08:00:04Z')}), null, '最後まで終わったら印は消える');
  recordCheck({status: 'match', bodyDays: 108, bodyRecords: 78817, bodySkipped: 0, cacheDays: 108, cacheRecords: 78817, mismatchedDays: 0, examples: [], extra: 'x'},
    {storage, now: at('2026-11-19T08:00:04Z')});
  let log = JSON.parse(storage.getItem(DIAG_KEY));
  assert.equal(log.check.extra, undefined, '決まった項目だけを控える');
  let lines = storageReportLines({log, databases: null});
  assert.ok(lines.some(l => l.startsWith('日別キャッシュと本体：一致（108日・78,817件）')), lines.join('\n'));
  assert.ok(lines.some(l => l.startsWith('日別キャッシュと本体の照合：最後まで終わった1回・前回3秒・最長3秒・途中で終わった1回')), lines.join('\n'));
  recordCheck({status: 'error', message: '保存した履歴が破損しています。'}, {storage});
  log = JSON.parse(storage.getItem(DIAG_KEY));
  lines = storageReportLines({log, databases: null});
  assert.ok(lines.some(l => l.startsWith('日別キャッシュと本体：照合できませんでした（保存した履歴が破損しています。）')), lines.join('\n'));
});



test('段階B1のカレンダー照合：途中で終わったら24時間は止め、B0の照合とは別に数え、結果を画面に出す（2026-11-18）', async () => {
  const storage = memoryStorage();
  const none = () => storageReportLines({log: JSON.parse(storage.getItem(DIAG_KEY) || '{"version":1,"phases":{}}'), databases: null});
  assert.ok(!none().some(l => l.includes('カレンダーの日別')), '記録が無いうちは行を出さない');
  await phaseStarted('calendar', {storage, now: at('2026-11-18T07:00:00Z')});
  // ここでSafariが落ちた。次に開く。
  await phaseStarted('open', {storage, now: at('2026-11-18T07:10:00Z')});
  assert.equal(calendarHold({storage, now: at('2026-11-18T07:10:00Z')}), '2026-11-19T07:00:00.000Z');
  assert.equal(calendarHold({storage, now: at('2026-11-19T07:00:00Z')}), null, '24時間たったら止めない');
  assert.equal(checkHold({storage, now: at('2026-11-18T07:10:00Z')}), null, 'B0の照合は止めない');
  assert.equal(driveHold({storage, now: at('2026-11-18T07:10:00Z')}), null, 'Googleの更新は止めない');
  assert.equal(CALENDAR_HOLD_MS, 24 * 3600 * 1000);
  phaseFinished('open', {storage});
  await phaseStarted('calendar', {storage, now: at('2026-11-19T08:00:00Z')});
  phaseFinished('calendar', {storage, now: at('2026-11-19T08:00:02Z')});
  assert.equal(calendarHold({storage, now: at('2026-11-19T08:00:03Z')}), null, '最後まで終わったら印は消える');
  recordCalendar({status: 'match', days: 108, records: 78817, cells: 216, mismatched: 0, examples: [], extra: 'x'}, {storage, now: at('2026-11-19T08:00:03Z')});
  let log = JSON.parse(storage.getItem(DIAG_KEY));
  assert.equal(log.calendar.extra, undefined, '決まった項目だけを控える');
  assert.equal(log.check, undefined, 'B0の照合の結果とは別の項目');
  let lines = storageReportLines({log, databases: null});
  assert.ok(lines.some(l => l.startsWith('カレンダーの日別計算：一致（108日・216マス）')), lines.join('\n'));
  assert.ok(lines.some(l => l.startsWith('カレンダーの日別計算と照合：最後まで終わった1回・前回2秒・最長2秒・途中で終わった1回')), lines.join('\n'));
  assert.ok(!lines.some(l => l.startsWith('日別キャッシュと本体')), 'B0の行は、B0の記録があるときだけ');
  recordCalendar({status: 'mismatch', days: 108, cells: 216, mismatched: 2,
    examples: [{store: 'saiwaichou', day: '2026-11-03', old: '差枚120・分かる30/40台・要確認2・勝ち18/30', next: 'マス無し'}]}, {storage});
  log = JSON.parse(storage.getItem(DIAG_KEY));
  lines = storageReportLines({log, databases: null});
  assert.ok(lines.some(l => l.startsWith('カレンダーの日別計算：一致しないマス 2件（108日・216マス。例：saiwaichou 11/03 今の計算差枚120')), lines.join('\n'));
  assert.ok(lines.some(l => l.includes('日別マス無し')), lines.join('\n'));
  recordCalendar({status: 'no-cache'}, {storage});
  lines = storageReportLines({log: JSON.parse(storage.getItem(DIAG_KEY)), databases: null});
  assert.ok(lines.some(l => l.startsWith('カレンダーの日別計算：日別キャッシュが無いので照合していません')), lines.join('\n'));
  recordCalendar({status: 'error', message: '保存した履歴が破損しています。'}, {storage});
  lines = storageReportLines({log: JSON.parse(storage.getItem(DIAG_KEY)), databases: null});
  assert.ok(lines.some(l => l.startsWith('カレンダーの日別計算：照合できませんでした（保存した履歴が破損しています。）')), lines.join('\n'));
});

test('保存の失敗：回数と最後の1回の種類だけを控え、画面に出す（2026-11-18）', async () => {
  const storage = memoryStorage();
  const lines = () => storageReportLines({log: JSON.parse(storage.getItem(DIAG_KEY) || '{"version":1,"phases":{}}'), databases: null});
  assert.ok(!lines().some(l => l.startsWith('端末への保存の失敗')), '失敗が無ければ行を出さない');
  recordSaveFailure({stage: 'write', event: 'abort', name: 'Error', message: '端末に保存できませんでした。', chars: 36274573, hidden: true, text: 'x'.repeat(10)},
    {storage, now: at('2026-11-18T06:19:00+09:00')});
  recordSaveFailure({stage: 'write', event: 'error', name: 'QuotaExceededError', message: 'q'.repeat(500), chars: 100, hidden: false},
    {storage, now: at('2026-11-18T07:00:00+09:00')});
  const log = JSON.parse(storage.getItem(DIAG_KEY));
  assert.equal(log.save_fail.count, 2);
  assert.equal(log.save_fail.text, undefined, '保存しようとした内容は控えない');
  assert.equal(log.save_fail.message.length, 200, '長い説明は切る');
  assert.ok(lines().some(l => l.startsWith('端末への保存の失敗：2回（最後：') && l.includes('書き込みのエラー・QuotaExceededError') && l.includes('・100文字・画面は表）')), lines().join(' | '));
  recordSaveFailure({stage: 'open', name: 'UnknownError', hidden: false}, {storage});
  assert.ok(lines().some(l => l.startsWith('端末への保存の失敗：3回') && l.includes('保存先を開けない・UnknownError')), lines().join(' | '));
});

test('段階B2の採点照合：B1とは別に止め・控え、画面に出す（2026-11-18）', async () => {
  const storage = memoryStorage();
  const lines = () => storageReportLines({log: JSON.parse(storage.getItem(DIAG_KEY) || '{"version":1,"phases":{}}'), databases: null});
  assert.ok(!lines().some(l => l.includes('日・機種一覧')), '記録が無いうちは行を出さない');
  await phaseStarted('scores', {storage, now: at('2026-11-18T07:00:00Z')});
  await phaseStarted('open', {storage, now: at('2026-11-18T07:10:00Z')});
  assert.equal(scoresHold({storage, now: at('2026-11-18T07:10:00Z')}), '2026-11-19T07:00:00.000Z');
  assert.equal(calendarHold({storage, now: at('2026-11-18T07:10:00Z')}), null, 'B1は止めない');
  assert.equal(SCORES_HOLD_MS, 24 * 3600 * 1000);
  phaseFinished('open', {storage});
  await phaseStarted('scores', {storage, now: at('2026-11-19T08:00:00Z')});
  phaseFinished('scores', {storage, now: at('2026-11-19T08:00:05Z')});
  assert.equal(scoresHold({storage, now: at('2026-11-19T08:00:06Z')}), null);
  recordScores({status: 'match', days: 108, records: 78817, racks: 78817, mismatched: 0, examples: [], extra: 1}, {storage, now: at('2026-11-19T08:00:06Z')});
  assert.equal(JSON.parse(storage.getItem(DIAG_KEY)).scores.extra, undefined);
  assert.ok(lines().some(l => l.startsWith('日・機種一覧の日別採点：一致（108日・78,817台）')), lines().join(' | '));
  assert.ok(lines().some(l => l.startsWith('日・機種一覧の日別採点と照合：最後まで終わった1回・前回5秒・最長5秒・途中で終わった1回')), lines().join(' | '));
  recordScores({status: 'match', days: 31, store: 'saiwaichou', targets: ['2026-11-17', '2026-10-02'], racks: 912, mismatched: 0, examples: []}, {storage});
  assert.ok(lines().some(l => l.startsWith('日・機種一覧の日別採点：一致（幸町・11/17・10/02の2日・912台）')), lines().join(' | '));
  recordScores({status: 'mismatch', days: 108, racks: 78817, mismatched: 4, examples: [{store: 'saiwaichou', day: '2026-11-03', machine: 'ハナハナ', rack: '12', old: '合計50', next: '台無し'}]}, {storage});
  assert.ok(lines().some(l => l.startsWith('日・機種一覧の日別採点：一致しない台 4件（108日・78,817台。例：saiwaichou 11/03 ハナハナ 12番 今の計算［合計50］・日別［台無し］）')), lines().join(' | '));
});

test('段階B3の推移照合とB1の切り替えの表示：別に止め・控え、画面に出す（2026-11-25）', async () => {
  const storage = memoryStorage();
  const lines = () => storageReportLines({log: JSON.parse(storage.getItem(DIAG_KEY) || '{"version":1,"phases":{}}'), databases: null});
  assert.ok(!lines().some(l => l.includes('台の推移')), '記録が無いうちは行を出さない');
  await phaseStarted('trend', {storage, now: at('2026-11-25T07:00:00Z')});
  await phaseStarted('open', {storage, now: at('2026-11-25T07:10:00Z')});
  assert.equal(trendHold({storage, now: at('2026-11-25T07:10:00Z')}), '2026-11-26T07:00:00.000Z');
  assert.equal(scoresHold({storage, now: at('2026-11-25T07:10:00Z')}), null, 'B2は止めない');
  assert.equal(calendarHold({storage, now: at('2026-11-25T07:10:00Z')}), null, 'B1は止めない');
  assert.equal(TREND_HOLD_MS, 24 * 3600 * 1000);
  phaseFinished('open', {storage});
  await phaseStarted('trend', {storage, now: at('2026-11-26T08:00:00Z')});
  phaseFinished('trend', {storage, now: at('2026-11-26T08:00:02Z')});
  assert.equal(trendHold({storage, now: at('2026-11-26T08:00:03Z')}), null);
  recordTrend({status: 'match', days: 116, records: 85068, store: 'saiwaichou', day: '2026-11-24', racks: 30, entries: 205, mismatched: 0, examples: [], extra: 1}, {storage});
  assert.equal(JSON.parse(storage.getItem(DIAG_KEY)).trend.extra, undefined);
  assert.ok(lines().some(l => l.startsWith('台の推移の日別計算：一致（幸町・11/24・30台・205行）')), lines().join(' | '));
  assert.ok(lines().some(l => l.startsWith('台の推移の日別計算と照合：最後まで終わった1回・前回2秒・最長2秒・途中で終わった1回')), lines().join(' | '));
  recordTrend({status: 'mismatch', store: 'nagamachiminami', day: '2026-11-24', racks: 30, entries: 200, mismatched: 1,
    examples: [{store: 'nagamachiminami', day: '2026-11-24', machine: 'ジャグラー', rack: '7', old: '7件', next: '6件'}]}, {storage});
  assert.ok(lines().some(l => l.startsWith('台の推移の日別計算：一致しない台 1件（長町南・11/24・30台。例：nagamachiminami 11/24 ジャグラー 7番 今の計算［7件］・日別［6件］）')), lines().join(' | '));
  recordTrend({status: 'no-cache'}, {storage});
  assert.ok(lines().some(l => l.startsWith('台の推移の日別計算：日別キャッシュが無いので照合していません')), lines().join(' | '));
  // B1の切り替え：一致して差枚表で表示しているときは、そのことを行に添える。
  recordCalendar({status: 'match', days: 116, cells: 194, mismatched: 0, examples: [], switched: true}, {storage});
  assert.equal(JSON.parse(storage.getItem(DIAG_KEY)).calendar.switched, true);
  assert.ok(lines().some(l => l.startsWith('カレンダーの日別計算：一致（116日・194マス）・カレンダーはこの表で表示')), lines().join(' | '));
  recordCalendar({status: 'match', days: 116, cells: 194, mismatched: 0, examples: [], switched: 'yes'}, {storage});
  assert.equal(JSON.parse(storage.getItem(DIAG_KEY)).calendar.switched, undefined, 'true のときだけ控える');
  assert.ok(lines().some(l => l.startsWith('カレンダーの日別計算：一致（116日・194マス）（')), lines().join(' | '));
});

test('段階B4の翌日候補・★の照合：別に止め・控え、画面に出す（2026-12-01）', async () => {
  const storage = memoryStorage();
  const lines = () => storageReportLines({log: JSON.parse(storage.getItem(DIAG_KEY) || '{"version":1,"phases":{}}'), databases: null});
  assert.ok(!lines().some(l => l.includes('翌日候補')), '記録が無いうちは行を出さない');
  await phaseStarted('nextday', {storage, now: at('2026-12-01T07:00:00Z')});
  await phaseStarted('open', {storage, now: at('2026-12-01T07:10:00Z')});
  assert.equal(nextDayHold({storage, now: at('2026-12-01T07:10:00Z')}), '2026-12-02T07:00:00.000Z');
  assert.equal(trendHold({storage, now: at('2026-12-01T07:10:00Z')}), null, 'B3は止めない');
  assert.equal(scoresHold({storage, now: at('2026-12-01T07:10:00Z')}), null, 'B2は止めない');
  assert.equal(NEXTDAY_HOLD_MS, 24 * 3600 * 1000);
  phaseFinished('open', {storage});
  await phaseStarted('nextday', {storage, now: at('2026-12-02T08:00:00Z')});
  phaseFinished('nextday', {storage, now: at('2026-12-02T08:00:03Z')});
  assert.equal(nextDayHold({storage, now: at('2026-12-02T08:00:04Z')}), null);
  recordNextDay({status: 'match', days: 121, records: 90358, store: 'saiwaichou', targets: ['2026-11-16', '2026-11-30'], candidates: 120, focus: 4, mismatched: 0, examples: [], extra: 1}, {storage});
  assert.equal(JSON.parse(storage.getItem(DIAG_KEY)).nextday.extra, undefined);
  assert.ok(lines().some(l => l.startsWith('翌日候補・★の日別計算（窓内の比較）：一致（幸町・11/16・11/30の2日・候補120台・★4台）')), lines().join(' | '));
  assert.ok(lines().some(l => l.startsWith('翌日候補の日別計算と照合：最後まで終わった1回・前回3秒・最長3秒・途中で終わった1回')), lines().join(' | '));
  recordNextDay({status: 'mismatch', store: 'nagamachiminami', targets: ['2026-11-30'], candidates: 80, focus: 2, mismatched: 1,
    examples: [{store: 'nagamachiminami', day: '2026-11-30', what: '日の画面の候補 3番目', old: 'ジャグラー 7番・★', next: 'ジャグラー 7番'}]}, {storage});
  assert.ok(lines().some(l => l.startsWith('翌日候補・★の日別計算（窓内の比較）：一致しない 1件（長町南・11/30の1日。例：nagamachiminami 11/30 日の画面の候補 3番目 今の計算［ジャグラー 7番・★］・日別［ジャグラー 7番］）')), lines().join(' | '));
  recordNextDay({status: 'no-cache'}, {storage});
  assert.ok(lines().some(l => l.startsWith('翌日候補・★の日別計算（窓内の比較）：日別キャッシュが無いので照合していません')), lines().join(' | '));
});

test('段階B5のバラエティ・イベントの画面の照合：別に止め・控え、画面に出す（2026-12-05）', async () => {
  const storage = memoryStorage();
  const lines = () => storageReportLines({log: JSON.parse(storage.getItem(DIAG_KEY) || '{"version":1,"phases":{}}'), databases: null});
  assert.ok(!lines().some(l => l.includes('バラエティ・イベント')), '記録が無いうちは行を出さない');
  await phaseStarted('variety', {storage, now: at('2026-12-05T07:00:00Z')});
  await phaseStarted('open', {storage, now: at('2026-12-05T07:10:00Z')});
  assert.equal(varietyHold({storage, now: at('2026-12-05T07:10:00Z')}), '2026-12-06T07:00:00.000Z');
  assert.equal(nextDayHold({storage, now: at('2026-12-05T07:10:00Z')}), null, 'B4は止めない');
  assert.equal(trendHold({storage, now: at('2026-12-05T07:10:00Z')}), null, 'B3は止めない');
  assert.equal(VARIETY_HOLD_MS, 24 * 3600 * 1000);
  phaseFinished('open', {storage});
  await phaseStarted('variety', {storage, now: at('2026-12-06T08:00:00Z')});
  phaseFinished('variety', {storage, now: at('2026-12-06T08:00:02Z')});
  assert.equal(varietyHold({storage, now: at('2026-12-06T08:00:03Z')}), null);
  recordVariety({status: 'match', days: 125, records: 93000, store: 'saiwaichou', targets: ['2026-11-20', '2026-12-04'], summary_days: 125, idle: 6, week: 31, rainbow: 62, recommend: 0, mismatched: 0, examples: [], extra: 1}, {storage});
  assert.equal(JSON.parse(storage.getItem(DIAG_KEY)).variety.extra, undefined);
  assert.ok(lines().some(l => l.startsWith('バラエティ・イベントの画面の日別計算：一致（幸町・11/20・12/04の2日・全125日の集計・入替・低稼働6台・🌈の週表31台・本日の🌈62台）')), lines().join(' | '));
  assert.ok(lines().some(l => l.startsWith('バラエティ・イベントの画面の日別計算と照合：最後まで終わった1回・前回2秒・最長2秒・途中で終わった1回')), lines().join(' | '));
  recordVariety({status: 'match', store: 'nagamachiminami', targets: ['2026-12-04'], summary_days: 125, idle: 3, recommend: 12, mismatched: 0, examples: []}, {storage});
  assert.ok(lines().some(l => l.startsWith('バラエティ・イベントの画面の日別計算：一致（長町南・12/04の1日・全125日の集計・入替・低稼働3台・4大おすすめ12機種）')), lines().join(' | '));
  recordVariety({status: 'mismatch', store: 'saiwaichou', targets: ['2026-12-04'], summary_days: 125, idle: 6, week: 31, rainbow: 62, mismatched: 1,
    examples: [{store: 'saiwaichou', day: '2026-12-04', what: '🌈の週表 3番目', old: '…・🌈', next: '…'}]}, {storage});
  assert.ok(lines().some(l => l.startsWith('バラエティ・イベントの画面の日別計算：一致しない 1件（幸町・12/04の1日。例：saiwaichou 12/04 🌈の週表 3番目 今の計算［…・🌈］・日別［…］）')), lines().join(' | '));
  recordVariety({status: 'no-cache'}, {storage});
  assert.ok(lines().some(l => l.startsWith('バラエティ・イベントの画面の日別計算：日別キャッシュが無いので照合していません')), lines().join(' | '));
});

test('段階B6の答え合わせ・新規予測の照合：別に止め・控え、画面に出す（2026-12-17）', async () => {
  const storage = memoryStorage();
  const lines = () => storageReportLines({log: JSON.parse(storage.getItem(DIAG_KEY) || '{"version":1,"phases":{}}'), databases: null});
  assert.ok(!lines().some(l => l.includes('答え合わせ')), '記録が無いうちは行を出さない');
  await phaseStarted('answer', {storage, now: at('2026-12-17T07:00:00Z')});
  await phaseStarted('open', {storage, now: at('2026-12-17T07:10:00Z')});
  assert.equal(answerHold({storage, now: at('2026-12-17T07:10:00Z')}), '2026-12-18T07:00:00.000Z');
  assert.equal(varietyHold({storage, now: at('2026-12-17T07:10:00Z')}), null, 'B5は止めない');
  assert.equal(nextDayHold({storage, now: at('2026-12-17T07:10:00Z')}), null, 'B4は止めない');
  assert.equal(ANSWER_HOLD_MS, 24 * 3600 * 1000);
  phaseFinished('open', {storage});
  await phaseStarted('answer', {storage, now: at('2026-12-18T08:00:00Z')});
  phaseFinished('answer', {storage, now: at('2026-12-18T08:00:04Z')});
  assert.equal(answerHold({storage, now: at('2026-12-18T08:00:05Z')}), null);
  recordAnswer({status: 'match', days: 138, records: 107000, store: 'saiwaichou', targets: ['2026-12-01', '2026-12-17'], answer_days: 2, candidates: 24, exploratory: 30, mismatched: 0, examples: [], extra: 1}, {storage});
  assert.equal(JSON.parse(storage.getItem(DIAG_KEY)).answer.extra, undefined);
  assert.ok(lines().some(l => l.startsWith('答え合わせ・新規予測の日別計算（窓内の比較）：一致（幸町・12/01・12/17の2日・答え合わせ2日・候補24台・新規予測30台）')), lines().join(' | '));
  assert.ok(lines().some(l => l.startsWith('答え合わせ・新規予測の日別計算と照合：最後まで終わった1回・前回4秒・最長4秒・途中で終わった1回')), lines().join(' | '));
  recordAnswer({status: 'mismatch', store: 'nagamachiminami', targets: ['2026-12-17'], answer_days: 1, candidates: 10, mismatched: 1,
    examples: [{store: 'nagamachiminami', day: '2026-12-17', what: '答え合わせ 3行目', old: '表 ジャグラー 7番・72.000000', next: '表 ジャグラー 7番・65.000000'}]}, {storage});
  assert.ok(lines().some(l => l.startsWith('答え合わせ・新規予測の日別計算（窓内の比較）：一致しない 1件（長町南・12/17の1日。例：nagamachiminami 12/17 答え合わせ 3行目 今の計算［表 ジャグラー 7番・72.000000］・日別［表 ジャグラー 7番・65.000000］）')), lines().join(' | '));
  recordAnswer({status: 'no-cache'}, {storage});
  assert.ok(lines().some(l => l.startsWith('答え合わせ・新規予測の日別計算（窓内の比較）：日別キャッシュが無いので照合していません')), lines().join(' | '));
});

// 2026-12-15：別のタブ（同じ版の2つ目・メルヘン版とP’s CUBE版）を開くだけで、進行中の更新を「途中で終わった」に数え、
// 正常に終わったあとも自動更新を6時間止めていた。実行ごとに記録し、Web Locks で生きているタブの実行を見分ける。
// [fakeLocks] は同じ配信元の Web Locks の代わり（ページが落ちたら、そのページのロックだけ消える）。
function fakeLocks() {
  const held = new Map();   // 名前 → 持っているページ
  let owner = null;
  const manager = {
    request(name, options, callback) {
      if (held.has(name)) return Promise.resolve(callback(null));
      held.set(name, owner);
      return Promise.resolve(callback({name})).finally(() => held.delete(name));
    },
    async query() { return {held: [...held.keys()].map(name => ({name}))}; },
  };
  return {
    as(page) { owner = page; return manager; },
    crash(page) { for (const [name, by] of held) if (by === page) held.delete(name); },
    count: () => held.size,
  };
}

test('同じ版の2つのタブ：別のタブを開いても進行中の更新を途中に数えず、終われば自動更新も止めない（2026-12-15）', async () => {
  const storage = memoryStorage(), locks = fakeLocks();
  const A = {storage, page: 'tab-A', view: 'meruhen'}, B = {storage, page: 'tab-B', view: 'meruhen'};
  await phaseStarted('open', {...A, locks: locks.as('tab-A'), now: at('2026-12-15T00:00:00Z')});
  phaseFinished('open', {...A, now: at('2026-12-15T00:00:01Z')});
  await phaseStarted('drive', {...A, locks: locks.as('tab-A'), now: at('2026-12-15T00:00:02Z')});
  // Aの更新の途中で、同じ版のBを開く（起動時の読み込み）。
  await phaseStarted('open', {...B, locks: locks.as('tab-B'), now: at('2026-12-15T00:00:10Z')});
  let log = JSON.parse(storage.getItem(DIAG_KEY));
  assert.equal(log.phases.drive?.unfinished ?? 0, 0, '進行中の更新を途中に数えない');
  assert.equal(driveHold({storage, now: at('2026-12-15T00:00:10Z')}), null, '自動更新を止めない');
  assert.deepEqual(Object.values(log.runs).map(r => `${r.page}:${r.phase}`).sort(), ['tab-A:drive', 'tab-B:open']);
  const lines = storageReportLines({log, databases: null});
  assert.equal(lines.filter(l => l.startsWith('いま')).length, 2, lines.join(' | '));
  assert.ok(lines.includes(`いまGoogleドライブの更新の途中です（${new Date('2026-12-15T00:00:02Z').toLocaleString('ja-JP')}から・メルヘン版）`), lines.join(' | '));
  phaseFinished('open', {...B, now: at('2026-12-15T00:00:12Z')});
  // Bの終わりはBの実行だけを終える（Aの更新は進行中のまま）。
  log = JSON.parse(storage.getItem(DIAG_KEY));
  assert.deepEqual(Object.values(log.runs).map(r => `${r.page}:${r.phase}`), ['tab-A:drive']);
  assert.equal(log.running.phase, 'drive');
  phaseFinished('drive', {...A, now: at('2026-12-15T00:01:02Z')});
  log = JSON.parse(storage.getItem(DIAG_KEY));
  assert.equal(log.phases.drive.count, 1, 'Aの更新は最後まで終わったと数える');
  assert.equal(log.phases.drive.unfinished, 0);
  assert.equal(log.phases.drive.last_ms, 60000);
  assert.equal(log.phases.open.count, 2);
  assert.equal(log.drive_halt, undefined);
  assert.deepEqual(log.runs, {});
  assert.equal(log.running, null);
  assert.ok(locks.count() > 0, '終わった直後は、記録を消したことがほかのタブに届くまでロックを持ち続ける');
  await pause(1300);
  assert.equal(locks.count(), 0, '終わった実行のロックは手放す');
});

test('ロックの一覧を取ったあとに別のタブが始めた更新は、途中に数えない（2026-12-17）', async () => {
  const storage = memoryStorage(), locks = fakeLocks();
  const A = {storage, page: 'tab-A', view: 'meruhen'}, B = {storage, page: 'tab-B', view: 'meruhen'};
  // Bがロックの一覧を取った直後（記録を読む前）に、Aが更新を始める（ロックを取ってから記録を書く）。
  const lagging = {
    request: (...args) => locks.as('tab-B').request(...args),
    async query() {
      const snapshot = await locks.as('tab-B').query();
      await phaseStarted('drive', {...A, locks: locks.as('tab-A'), now: at('2026-12-15T00:00:11Z')});
      return snapshot;
    },
  };
  await phaseStarted('open', {...B, locks: lagging, now: at('2026-12-15T00:00:10Z')});
  const log = JSON.parse(storage.getItem(DIAG_KEY));
  assert.equal(log.phases.drive?.unfinished ?? 0, 0, '始まったばかりの別タブの更新を途中に数えない');
  assert.equal(log.drive_halt, undefined, '自動更新を止めない');
  assert.deepEqual(Object.values(log.runs).map(r => `${r.page}:${r.phase}`).sort(), ['tab-A:drive', 'tab-B:open']);
});

test('別のタブに、終わる前の古い記録がまだ見えていても、終わった更新を途中に数えない（2026-12-23、CI 51203087686）', async () => {
  const shared = memoryStorage(), locks = fakeLocks(), late = laggingStorage(shared);
  const A = {storage: shared, page: 'tab-A', view: 'meruhen'}, B = {storage: late, page: 'tab-B', view: 'meruhen'};
  await phaseStarted('drive', {...A, locks: locks.as('tab-A'), now: at('2026-12-15T00:00:00Z')});
  late.lag();
  phaseFinished('drive', {...A, now: at('2026-12-15T00:00:30Z'), settle: 40});
  await pause(0);
  await phaseStarted('drive', {...B, locks: locks.as('tab-B'), now: at('2026-12-15T00:00:30Z')});   // 古い記録を読み、古い一覧を書き戻す
  late.catchUp();
  phaseFinished('drive', {...B, now: at('2026-12-15T00:00:40Z'), settle: 40});
  await pause(150);
  // 両方が次の区切りを始めても、復活した記録を数えない。
  await phaseStarted('check', {...A, locks: locks.as('tab-A'), now: at('2026-12-15T00:01:00Z')});
  await phaseStarted('open', {...B, locks: locks.as('tab-B'), now: at('2026-12-15T00:01:01Z')});
  const log = JSON.parse(shared.getItem(DIAG_KEY));
  assert.equal(log.phases.drive.unfinished, 0, '終わった更新を途中に数えない');
  assert.equal(log.drive_halt, undefined, '自動更新を止めない');
  assert.equal(log.phases.drive.count, 2, '書き戻しで消えた「最後まで終わった」も、1回だけ数え直す');
  assert.deepEqual(Object.values(log.runs).map(r => `${r.page}:${r.phase}`).sort(), ['tab-A:check', 'tab-B:open']);
});

test('別のタブの書き戻しで消えても、本当に途中で終わった印は残る（保険を弱めない、2026-12-23）', async () => {
  const shared = memoryStorage(), locks = fakeLocks(), late = laggingStorage(shared);
  await phaseStarted('drive', {storage: shared, page: 'tab-X', view: 'meruhen', locks: locks.as('tab-X'), now: at('2026-12-15T02:00:00Z')});
  await phaseStarted('open', {storage: late, page: 'tab-C', view: 'meruhen', locks: locks.as('tab-C'), now: at('2026-12-15T02:00:01Z')});
  locks.crash('tab-X');
  late.lag();
  await phaseStarted('open', {storage: shared, page: 'tab-B', view: 'meruhen', locks: locks.as('tab-B'), now: at('2026-12-15T02:05:00Z'), settle: 20});
  assert.equal(JSON.parse(shared.getItem(DIAG_KEY)).phases.drive.unfinished, 1);
  phaseFinished('open', {storage: late, page: 'tab-C', now: at('2026-12-15T02:05:00Z'), settle: 20});               // 印の無い古い記録を書き戻す
  late.catchUp();
  await pause(120);
  const log = JSON.parse(shared.getItem(DIAG_KEY));
  assert.equal(log.phases.drive.unfinished, 1, '途中で終わった回数は1回');
  assert.equal(driveHold({storage: shared, now: at('2026-12-15T02:05:00Z')}), '2026-12-15T08:00:00.000Z');
  assert.equal(log.phases.open.count, 1);
});

test('メルヘン版とP’s CUBE版を両方開く：互いの進行中の更新を途中に数えない（2026-12-15）', async () => {
  const storage = memoryStorage(), locks = fakeLocks();
  const M = {storage, page: 'tab-M', view: 'meruhen'}, P = {storage, page: 'tab-P', view: 'pscube'};
  await phaseStarted('drive', {...M, locks: locks.as('tab-M'), now: at('2026-12-15T01:00:00Z')});
  await phaseStarted('open', {...P, locks: locks.as('tab-P'), now: at('2026-12-15T01:00:05Z')});
  phaseFinished('open', {...P, now: at('2026-12-15T01:00:06Z')});
  await phaseStarted('drive', {...P, locks: locks.as('tab-P'), now: at('2026-12-15T01:00:07Z')});
  // 照合（B0）はメルヘン版の更新のあとに始まる。P’s CUBE版の更新は進行中のまま。
  phaseFinished('drive', {...M, now: at('2026-12-15T01:00:30Z')});
  await phaseStarted('check', {...M, locks: locks.as('tab-M'), now: at('2026-12-15T01:00:31Z')});
  phaseFinished('drive', {...P, now: at('2026-12-15T01:00:40Z')});
  phaseFinished('check', {...M, now: at('2026-12-15T01:00:41Z')});
  const log = JSON.parse(storage.getItem(DIAG_KEY));
  assert.equal(log.phases.drive.count, 2);
  assert.equal(log.phases.drive.unfinished, 0);
  assert.equal(log.phases.check.count, 1);
  assert.equal(log.phases.check.unfinished, 0);
  for (const halt of ['drive_halt', 'check_halt']) assert.equal(log[halt], undefined, halt);
  assert.deepEqual(log.runs, {});
});

test('本当に途中で閉じた：別のタブ・別の版が次に始めたときに数え、自動更新を6時間止める（2026-12-15）', async () => {
  const storage = memoryStorage(), locks = fakeLocks();
  await phaseStarted('drive', {storage, page: 'tab-A', view: 'meruhen', locks: locks.as('tab-A'), now: at('2026-12-15T02:00:00Z')});
  locks.crash('tab-A');  // Safariが落ちた・タブを閉じた（ブラウザーがロックを手放す）
  // 開いたままの別の版（P’s CUBE版）が次に読み込みを始める。
  await phaseStarted('open', {storage, page: 'tab-P', view: 'pscube', locks: locks.as('tab-P'), now: at('2026-12-15T02:05:00Z')});
  const log = JSON.parse(storage.getItem(DIAG_KEY));
  assert.equal(log.phases.drive.unfinished, 1);
  assert.equal(log.phases.drive.last_unfinished_view, 'meruhen');
  assert.equal(driveHold({storage, now: at('2026-12-15T02:05:00Z')}), '2026-12-15T08:00:00.000Z');
  const lines = storageReportLines({log, databases: null});
  assert.ok(lines.some(l => l.startsWith('Googleドライブの更新：最後まで終わった0回・途中で終わった1回（最後：') && l.includes('にメルヘン版で始めた分）')), lines.join(' | '));
  // 閉じたタブが残した終わりの呼び出しは来ない。数え直さない。
  phaseFinished('drive', {storage, page: 'tab-A'});
  assert.equal(JSON.parse(storage.getItem(DIAG_KEY)).phases.drive.count, 0);
  // 手動の更新（同じ区切り）が最後まで終われば、止める印は消える（手動の更新はいつでも使える：画面の試験 test_viewer_drive_hold_browser.mjs）。
  await phaseStarted('drive', {storage, page: 'tab-P', view: 'pscube', locks: locks.as('tab-P'), now: at('2026-12-15T02:06:00Z')});
  phaseFinished('drive', {storage, page: 'tab-P', now: at('2026-12-15T02:06:30Z')});
  assert.equal(driveHold({storage, now: at('2026-12-15T02:07:00Z')}), null);
});

test('Web Locks の無いブラウザー・前の版の記録：別のページの実行は今までどおり途中に数える（保険を弱めない、2026-12-15）', async () => {
  const storage = memoryStorage();
  await phaseStarted('drive', {storage, page: 'tab-A', locks: null, now: at('2026-12-15T03:00:00Z')});
  await phaseStarted('open', {storage, page: 'tab-B', locks: null, now: at('2026-12-15T03:01:00Z')});
  assert.equal(JSON.parse(storage.getItem(DIAG_KEY)).phases.drive.unfinished, 1);
  assert.ok(driveHold({storage, now: at('2026-12-15T03:01:00Z')}));
  // 前の版の閲覧ページが書いた記録（running が1つだけ）。
  const old = memoryStorage({[DIAG_KEY]: JSON.stringify({version: 1, running: {phase: 'drive', at: '2026-12-15T03:00:00Z'}, phases: {}})});
  await phaseStarted('open', {storage: old, page: 'tab-C', locks: fakeLocks().as('tab-C'), now: at('2026-12-15T03:02:00Z')});
  const log = JSON.parse(old.getItem(DIAG_KEY));
  assert.equal(log.phases.drive.unfinished, 1);
  assert.deepEqual(log.drive_halt, {at: '2026-12-15T03:00:00Z'});
  assert.equal(log.running.phase, 'open');
});

test('実際の2つのタブ（Web Locks）：開くだけでは数えず、閉じたタブの実行は数える（2026-12-15）', async () => {
  const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
  const code = await fs.readFile(new URL('../web/storage_report.mjs', import.meta.url));
  const server = http.createServer((req, res) => {
    res.setHeader('content-type', req.url === '/storage_report.mjs' ? 'text/javascript' : 'text/html');
    res.end(req.url === '/storage_report.mjs' ? code : '<!doctype html><meta charset="utf-8"><title>タブ試験</title>');
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || undefined, args: ['--no-sandbox']});
  try {
    const context = await browser.newContext();
    const origin = `http://127.0.0.1:${server.address().port}`;
    const open = async () => { const p = await context.newPage(); await p.goto(origin); return p; };
    const call = (p, phase, done, view) => p.evaluate(async ([phase, done, view]) => {
      const diag = await import('/storage_report.mjs');
      if (done) diag.phaseFinished(phase); else await diag.phaseStarted(phase, {view});
    }, [phase, done, view]);
    const log = p => p.evaluate(() => JSON.parse(localStorage.getItem('database-viewer-diag')));
    const a = await open(), b = await open();
    await call(a, 'drive', false, 'meruhen');
    await call(b, 'open', false, 'pscube');
    await call(b, 'open', true);
    await call(a, 'drive', true);
    let l = await log(a);
    assert.equal(l.phases.drive.count, 1);
    assert.equal(l.phases.drive.unfinished, 0, '別のタブを開いても途中に数えない');
    assert.equal(l.drive_halt, undefined);
    assert.equal(l.running, null);
    // 更新の途中でタブを閉じる → 残ったタブが次に始めたときに数える。
    await call(a, 'drive', false, 'meruhen');
    await a.close();
    const c = await open();
    await call(c, 'open', false, 'meruhen');
    l = await log(c);
    assert.equal(l.phases.drive.unfinished, 1, '閉じたタブの更新は途中で終わったと数える');
    assert.ok(l.drive_halt?.at, '自動更新を止める印を残す');
    await call(c, 'open', true);
    await context.close();
  } finally { await browser.close(); await new Promise(r => server.close(r)); }
});

test('実際の2つのタブで区切りを重ね続けても、途中と数え違えず、最後まで終わった回数も失わない（2026-12-23、CI 51203087686）', async () => {
  const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
  const code = await fs.readFile(process.env.STORAGE_REPORT || new URL('../web/storage_report.mjs', import.meta.url));
  const server = http.createServer((req, res) => {
    res.setHeader('content-type', req.url === '/storage_report.mjs' ? 'text/javascript' : 'text/html');
    res.end(req.url === '/storage_report.mjs' ? code : '<!doctype html><meta charset="utf-8"><title>タブ試験</title>');
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  // タブごとに別プロセスにする（localStorage の変更が遅れて届く、実際の形）。
  const browser = await chromium.launch({executablePath: process.env.CHROMIUM_PATH || undefined, args: ['--no-sandbox', '--site-per-process']});
  try {
    const context = await browser.newContext(), pages = [await context.newPage(), await context.newPage()];
    for (const p of pages) await p.goto(`http://127.0.0.1:${server.address().port}`);
    await Promise.all(pages.map(p => p.evaluate(async () => {
      const diag = await import('/storage_report.mjs'), wait = ms => new Promise(r => setTimeout(r, ms));
      for (let n = 0; n < 150; n++) {
        const phase = ['open', 'drive', 'check'][n % 3];
        await diag.phaseStarted(phase);
        await wait(Math.random() * 6);
        diag.phaseFinished(phase);
      }
    })));
    await pause(3500);   // 書いた内容の確かめ直し（1秒ごと、3回まで）が終わるまで
    const log = await pages[0].evaluate(() => JSON.parse(localStorage.getItem('database-viewer-diag')));
    const phases = Object.values(log.phases);
    assert.equal(phases.reduce((a, p) => a + p.unfinished, 0), 0, '終わった区切りを途中に数えない');
    assert.equal(phases.reduce((a, p) => a + p.count, 0), 300, '最後まで終わった回数');
    assert.equal(log.drive_halt, undefined);
    assert.equal(log.running, null);
    assert.deepEqual(log.runs, {});
    assert.deepEqual(await pages[0].evaluate(() => Object.keys(localStorage).filter(k => k.startsWith('database-viewer-run:'))), [], '実行中の印は残らない');
    await context.close();
  } finally { await browser.close(); await new Promise(r => server.close(r)); }
});
