// v1のsnapshotsを保持したまま、日別の履歴へ移行する。取得・検査が完了してから確定する。
function vpCache() {
  // Reopening a long history must not retain every JSON string alongside the
  // decoded records. Read one day per transaction; never hold a transaction
  // open while awaiting crypto or rendering work.
  // from（'YYYY-MM-DD'）を渡すと、それより前の日は本文を読まない（2026-12-17 Codex の点検 13。今までは全日の本文を
  // 読んでから readViewerDays が捨てていたので、B2・B4 で対象外の古い日まで読み、古い日の欠けで対象の照合も止まっていた）。
  // 見出しの全日の一覧と、最後の見出しの照合（別のタブの書き換えの検出）は今までどおり。from を省くと全日を読む。
  // to（'YYYY-MM-DD'）を渡すと、それより後の日も本文を読まない（段階B7、2026-12-17。窓より前の日だけを読む）。
  async function* stream(key, from = null, to = null) {
    if (!globalThis.indexedDB) return;
    const db = await new Promise((resolve, reject) => {
      const request = indexedDB.open('database-viewer-parts-v1', 2);
      request.onupgradeneeded = () => {
        for (const name of ['snapshots', 'history-heads', 'history-days']) {
          if (!request.result.objectStoreNames.contains(name)) request.result.createObjectStore(name);
        }
      };
      request.onerror = () => reject(request.error);
      request.onblocked = () => reject(new Error('cache blocked'));
      request.onsuccess = () => resolve(request.result);
    });
    const read = (store, id) => new Promise((resolve, reject) => {
      const tx = db.transaction(store, 'readonly'), request = tx.objectStore(store).get(id);
      tx.oncomplete = () => resolve(request.result);
      tx.onabort = tx.onerror = () => reject(tx.error);
    });
    try {
      const head = await read('history-heads', key);
      if (!head) return;
      yield {header: head.header, days: head.days};
      for (const day of head.days) {
        if (from && day < from) continue;
        if (to && day > to) continue;
        // Verify the head did not change during a concurrent tab's commit.
        // The final check also detects a writer that replaced an earlier day.
        const value = await read('history-days', key + '|' + day);
        if (!value) throw new Error('保存した履歴の一部がありません。オンラインで最新を読み込んでください。');
        if (!value.parts || typeof value.parts !== 'object' || Array.isArray(value.parts)) throw new Error('保存した履歴が破損しています。');
        yield {day, parts: value.parts};
      }
      const latest = await read('history-heads', key);
      if (vpCanonical(latest) !== vpCanonical(head)) throw new Error('履歴が更新されました。もう一度読み込んでください。');
    } finally { db.close(); }
  }
  async function run(key, value, writing) {
    if (!globalThis.indexedDB) {
      if (writing) throw new Error('端末の保存領域を利用できません。');
      return null;
    }
    return new Promise((resolve, reject) => {
      const request = indexedDB.open('database-viewer-parts-v1', 2);
      request.onupgradeneeded = () => {
        for (const name of ['snapshots', 'history-heads', 'history-days']) {
          if (!request.result.objectStoreNames.contains(name)) request.result.createObjectStore(name);
        }
      };
      request.onerror = () => reject(request.error);
      request.onblocked = () => reject(new Error('cache blocked'));
      request.onsuccess = () => {
        const db = request.result, tx = db.transaction(['snapshots', 'history-heads', 'history-days'], writing ? 'readwrite' : 'readonly');
        const heads = tx.objectStore('history-heads'), days = tx.objectStore('history-days');
        const head = heads.get(key);
        const result = {parts: {}, header: null, days: [], missingDays: [], partDays: {}};
        let stale = false;
        head.onsuccess = () => {
          if (writing) {
            const current = head.result || {days: []};
            // 古い通信が後から完了しても、新しく確定した日のデータを巻き戻さない。比べるのはGoogleの日別一覧どうしの時刻
            // （parts_at）だけ。閲覧用ファイル全体を読んだときの時刻（PCの書き出し）は一覧と別の時計なので比べない
            // （2026-10-18：全体を読んだ後、一覧の時刻が古いまま進まず、P-STATIONの保存を毎回断っていた）。
            if (value.header?.parts_at && Date.parse(current.header?.parts_at) > Date.parse(value.header.parts_at)) { stale = true; return; }
            for (const [day, parts] of Object.entries(value.updates)) days.put({parts}, key + '|' + day);
            heads.put({header: value.header, days: [...new Set([...current.days, ...Object.keys(value.updates)])].sort(), revision: (current.revision || 0) + 1}, key);
          } else if (head.result) {
            result.header = head.result.header; result.days = head.result.days;
            for (const day of head.result.days) {
              const part = days.get(key + '|' + day);
              part.onsuccess = () => {
                if (!part.result) { result.missingDays.push(day); return; }
                Object.assign(result.parts, part.result.parts || {});
                for (const hash of Object.keys(part.result.parts || {})) result.partDays[hash] = day;
              };
            }
          } else {
            const legacy = tx.objectStore('snapshots').get(key);
            legacy.onsuccess = () => Object.assign(result.parts, legacy.result?.parts || {});
          }
        };
        tx.oncomplete = () => { db.close(); resolve(writing ? {stale} : result); };
        tx.onabort = tx.onerror = () => { db.close(); reject(tx.error); };
      };
    });
  }
  return {get: key => run(key), commit: (key, value) => run(key, value, true), stream, pending: vpPendingStore()};
}
// 読みかけの部品（2026-11-17 利用者「続きから読めるように」。初めて開く端末はP-STATIONだけで約35MBを8部品ずつ読み、
// 途中で1回でも通信に失敗すると、それまでに読んだ分を捨てて最初から読み直していた）。
// ・表示用の履歴（database-viewer-parts-v1）とは別の保存先に置く。既存の保存先の版を上げると、同じ配信元の古い版の
//   ページ（閲覧ページ・共有カレンダー）が開けなくなるため。全部そろうまで表示用の履歴には入れない。
// ・部品は中身のハッシュで呼ぶので、使う前に一覧のハッシュ・バイト数と照合する（古い中身・壊れた中身は使わない）。
// ・全部そろって履歴に保存したら消す。一覧から外れた部品も、次に読むときに消す。
// ・この保存先が使えなくても読み込みは止めない（今までどおり最初から読む）。
function vpPendingStore() {
  const NAME = 'database-viewer-parts-pending-v1', STORE = 'parts';
  async function run(mode, work) {
    if (!globalThis.indexedDB || !globalThis.IDBKeyRange) return null;
    const db = await new Promise((resolve, reject) => {
      const request = indexedDB.open(NAME, 1);
      request.onupgradeneeded = () => { if (!request.result.objectStoreNames.contains(STORE)) request.result.createObjectStore(STORE); };
      request.onerror = () => reject(request.error);
      request.onblocked = () => reject(new Error('cache blocked'));
      request.onsuccess = () => resolve(request.result);
    });
    try {
      return await new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, mode), result = work(tx.objectStore(STORE));
        tx.oncomplete = () => resolve(result);
        tx.onabort = tx.onerror = () => reject(tx.error);
      });
    } finally { db.close(); }
  }
  const range = key => IDBKeyRange.bound(key + '|', key + '|￿');
  return {
    // 一覧（keep）にある読みかけを返し、一覧に無いものは消す。
    async take(key, keep) {
      return run('readwrite', store => {
        const found = new Map(), request = store.openCursor(range(key));
        request.onsuccess = () => {
          const cursor = request.result;
          if (!cursor) return;
          const hash = String(cursor.key).slice(key.length + 1);
          if (keep.has(hash) && typeof cursor.value === 'string') found.set(hash, cursor.value); else cursor.delete();
          cursor.continue();
        };
        return found;
      });
    },
    async put(key, entries) { return run('readwrite', store => { for (const [hash, text] of entries) store.put(text, key + '|' + hash); }); },
    async clear(key) { return run('readwrite', store => { store.delete(range(key)); }); },
  };
}
function vpEndpointKey(url, site) { const endpoint = new URL(url); endpoint.search = ''; endpoint.hash = ''; return endpoint.href + '|' + site; }
function vpCachedDays(cached) {
  const days = new Map();
  for (const [hash, text] of Object.entries(cached?.parts || {})) {
    const indexedDay = cached?.partDays?.[hash];
    if (typeof indexedDay === 'string') {
      if (!days.has(indexedDay)) days.set(indexedDay, {});
      days.get(indexedDay)[hash] = text; continue;
    }
    let rows;
    try { rows = JSON.parse(text); } catch { continue; }
    const day = rows?.[0]?.day;
    if (!Array.isArray(rows) || typeof day !== 'string' || rows.some(r => r?.day !== day)) continue;
    if (!days.has(day)) days.set(day, {}); days.get(day)[hash] = text;
  }
  return days;
}
async function vpStoreHistory(cache, key, cached, updates, header) {
  if (cache.commit) {
    // v1キャッシュの全日を最初のトランザクションに含め、移行漏れを防ぐ。
    const migration = cached?.header ? {} : Object.fromEntries(vpCachedDays(cached));
    const result = await cache.commit(key, {updates: {...migration, ...updates}, header});
    if (result?.stale) throw new Error('ほかの更新で新しい履歴が保存されています。もう一度読み込んでください。');
  } else {
    const days = vpCachedDays(cached);
    for (const [day, parts] of Object.entries(updates)) days.set(day, parts);
    await cache.set(key, {header, parts: Object.assign({}, ...days.values())});
  }
}
// 既存の自分用ページに保存済みの全期間データを、接続先ごとの履歴へ引き継ぐ。
async function rememberViewerHistory(url, site, doc, cache = vpCache(), replaceDays = false) {
  if (!doc || !Array.isArray(doc.records)) return;
  const key = vpEndpointKey(url, site), cached = await cache.get(key), days = vpCachedDays(cached), updates = {};
  for (const row of doc.records) {
    if (typeof row?.day !== 'string') continue;
    if (!updates[row.day]) updates[row.day] = [];
    updates[row.day].push(row);
  }
  for (const [day, rows] of Object.entries(updates)) {
    if (!replaceDays && days.has(day)) { delete updates[day]; continue; } // 移行時にGoogleで確定済みの日は変更しない。
    const text = JSON.stringify(rows), hash = await vpClientHash(text); updates[day] = {[hash]: text};
  }
  if (!Object.keys(updates).length && cached?.header) return;
  const {records, ...header} = doc;
  await vpStoreHistory(cache, key, cached, updates, replaceDays ? header : cached?.header || header);
}
// 端末の旧本文に出てくる日 [bodyDays] が、すべて接続先の日別キャッシュにあるか。あるなら rememberViewerHistory は何もしない
// （全件の解析も保存も要らない）ので、旧本文を丸ごと解析しないで済ませる。日別キャッシュは1日ずつ読む。
// 確かめられない（旧形式・読めない）ときは false（呼び出し側は今までどおり rememberViewerHistory を使う）。
async function viewerHistoryCovers(url, site, bodyDays, cache = vpCache()) {
  if (!cache.stream) return false;
  let header = null;
  const have = new Set();
  try {
    for await (const value of cache.stream(vpEndpointKey(url, site))) {
      if (value.header) { header = value.header; continue; }
      if (Object.keys(value.parts || {}).length) have.add(value.day);
    }
  } catch { return false; }
  if (!header) return false;
  for (const day of bodyDays) if (!have.has(day)) return false;
  return true;
}
// 接続先の日別キャッシュがあるか（見出しだけを読む。日の本文は読まない）。読めないときは false。
async function viewerHistoryExists(url, site, cache = vpCache()) {
  if (!cache.stream) return false;
  try {
    for await (const value of cache.stream(vpEndpointKey(url, site))) return !!value.header;
  } catch { return false; }
  return false;
}
// 段階B7（2026-12-17）：日別キャッシュの見出しと、持っている全日の一覧（日の本文は読まない）。無い・読めないときは null。
async function readViewerHead(url, site, cache = vpCache()) {
  if (!cache.stream) return null;
  try {
    for await (const value of cache.stream(vpEndpointKey(url, site))) {
      return value.header ? {header: value.header, days: [...value.days].sort()} : null;
    }
  } catch { return null; }
  return null;
}
// 部品（fetchViewerParts）で更新してきた端末か：日別キャッシュの見出しに parts_at（部品の一覧の時刻）がある。
// rememberViewerHistory で全文から移しただけの見出しには無い（P’s CUBE版は読む前にいつも移すので、日別キャッシュが
// あるだけでは部品を使っていたとは言えない）。読めないときは false。2026-11-22。
async function viewerPartsHistory(url, site, cache = vpCache()) {
  if (!cache.stream) return false;
  try {
    for await (const value of cache.stream(vpEndpointKey(url, site))) return !!value.header?.parts_at;
  } catch { return false; }
  return false;
}
// 段階B0（VIEWER_DAY_STORE.md、2026-11-18 利用者「既存で進めて」）：端末の本体と日別キャッシュ（Googleの部品）が、
// 日ごとに同じ記録を持っているかを照合する。書き込みはしない。両方とも1件ずつ読み、日ごとに件数と、記録の全項目
// （キーを並べ替えた正規化JSON）の指紋の和だけを持つ（並び順に依存しない。全件のオブジェクトは同時に持たない）。
// 指紋は照合用の速い計算（暗号ではない）。readBody(each) は本体の記録を1件ずつ each に渡す（本体が無ければ false を返す）。normalize は表示前に
// 両方へ同じく掛ける整え（閲覧ページの lighten）。記録は normalize で書き換えてよい（呼ぶたびに新しく解析した値）。
function vpRowDigest(text) {
  let a = 0x811c9dc5, b = 0x9747b28c;
  for (let i = 0; i < text.length; i++) {
    const c = text.charCodeAt(i);
    a = Math.imul(a ^ c, 16777619);
    b = Math.imul(b ^ c, 0x5bd1e995); b ^= b >>> 15;
  }
  return [a >>> 0, b >>> 0];
}
async function compareViewerHistory(url, site, readBody, normalize = row => row, cache = vpCache()) {
  if (!cache.stream) return {status: 'unavailable'};
  const tally = (map, row) => {
    const day = row && typeof row === 'object' && typeof row.day === 'string' ? row.day : null;
    if (!day) return false;
    const [h1, h2] = vpRowDigest(vpCanonical(normalize(row)));
    const t = map.get(day) || {count: 0, a: 0, b: 0};
    t.count++; t.a = (t.a + h1) >>> 0; t.b = (t.b + h2) >>> 0;
    map.set(day, t);
    return true;
  };
  const body = new Map(), cached = new Map();
  let bodyRecords = 0, bodySkipped = 0, cacheRecords = 0, header = false;
  // 日別キャッシュを先に読む（無ければ本体を読まずに終える）。
  for await (const value of cache.stream(vpEndpointKey(url, site))) {
    if (value.header) { header = true; for (const day of value.days || []) cached.set(day, {count: 0, a: 0, b: 0}); continue; }
    for (const text of Object.values(value.parts || {})) {
      const rows = JSON.parse(text);
      if (!Array.isArray(rows)) throw new Error('保存した履歴が破損しています。');
      for (const row of rows) if (tally(cached, row)) cacheRecords++;
    }
  }
  if (!header) return {status: 'no-cache'};
  if (await readBody(row => { if (tally(body, row)) bodyRecords++; else bodySkipped++; }) === false) return {status: 'no-body'};
  // 記録の無い日はどちらにあっても件数0として比べる（キャッシュの空の日・本体に出てこない日）。
  const empty = {count: 0, a: 0, b: 0}, mismatched = [];
  for (const day of [...new Set([...body.keys(), ...cached.keys()])].sort()) {
    const x = body.get(day) || empty, y = cached.get(day) || empty;
    if (x.count !== y.count || x.a !== y.a || x.b !== y.b) mismatched.push({day, body: x.count, cache: y.count});
  }
  return {status: mismatched.length ? 'mismatch' : 'match', bodyDays: body.size, bodyRecords, bodySkipped,
    cacheDays: cached.size, cacheRecords, mismatchedDays: mismatched.length, examples: mismatched.slice(0, 3)};
}
// 段階B1（VIEWER_DAY_STORE.md、2026-11-18）：日別キャッシュを1日ずつ読み、その日の記録の一覧（表示前と同じ整え
// normalize を掛けたもの）を onDay(day, rows) に渡す。書き込みはしない。1日ずつ渡すので、全日の記録を同時には持たない
// （onDay が受け取ったあと、この関数は日の記録を持たない）。日別キャッシュが無ければ {status: 'no-cache'}。
// from（'YYYY-MM-DD'）を渡すと、それより前の日は解析せず渡さない（段階B2：採点に要る「対象の日と前30日」だけを読む）。
async function readViewerDays(url, site, onDay, normalize = row => row, cache = vpCache(), from = null, to = null) {
  if (!cache.stream) return {status: 'unavailable'};
  let header = false, days = 0, records = 0;
  for await (const value of cache.stream(vpEndpointKey(url, site), from, to)) {
    if (value.header) { header = true; continue; }
    if (from && value.day < from) continue; // stream が from を見ない作り（試験の差し替えなど）でも同じ結果にする
    if (to && value.day > to) continue;
    const rows = [];
    for (const text of Object.values(value.parts || {})) {
      const part = JSON.parse(text);
      if (!Array.isArray(part)) throw new Error('保存した履歴が破損しています。');
      for (const row of part) rows.push(normalize(row));
    }
    days++; records += rows.length;
    onDay(value.day, rows);
  }
  if (!header) return {status: 'no-cache'};
  return {status: 'ok', days, records};
}
async function vpClientHash(text) {
  const data = await globalThis.crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return [...new Uint8Array(data)].map(b => b.toString(16).padStart(2, '0')).join('');
}
async function readViewerHistory(url, site, cache = vpCache()) {
  if (cache.stream) {
    let header = null, days = [], records = [];
    for await (const value of cache.stream(vpEndpointKey(url, site))) {
      if (value.header) { header = value.header; days = value.days; continue; }
      for (const [hash, text] of Object.entries(value.parts || {})) {
        if (await vpClientHash(text) !== hash) throw new Error('保存した履歴が破損しています。オンラインで最新を読み込んでください。');
        const rows = JSON.parse(text);
        if (!Array.isArray(rows) || rows.some(r => r?.day !== value.day)) throw new Error('保存した履歴の日付が一致しません。');
        for (const row of rows) records.push(row);
      }
    }
    if (!header) return null;
    return {...header, history: true, history_days: days, records};
  }
  const cached = await cache.get(vpEndpointKey(url, site));
  if (!cached?.header) return null;
  if (cached.missingDays?.length) throw new Error('保存した履歴の一部がありません。オンラインで最新を読み込んでください。');
  const records = [];
  for (const [hash, text] of Object.entries(cached.parts)) {
    if (await vpClientHash(text) !== hash) throw new Error('保存した履歴が破損しています。オンラインで最新を読み込んでください。');
    records.push(...JSON.parse(text));
  }
  return {...cached.header, history: true, history_days: cached.days || [...vpCachedDays(cached).keys()], records};
}
// [window.from]（'YYYY-MM-DD'、段階B7）を渡すと、日別キャッシュは今までどおり全日を更新・検査し、返す内容の記録だけを
// その日以降にする（history_days は全日）。それより前の日の部品は解析した行を持たない（中身はハッシュで確かめる）。
async function fetchViewerParts(url, site, manifest, getJson, cache = vpCache(), window = {}) {
  const from = typeof window?.from === 'string' ? window.from : null;
  const rowsOf = (text, p) => from && p.day < from ? null : vpRows(text, p);
  const m = vpValidManifest(manifest, site), endpoint = new URL(url);
  endpoint.search = ''; endpoint.hash = '';
  const key = endpoint.href + '|' + site;
  let cached = null;
  try { cached = await cache.get(key); }
  catch { throw new Error('履歴を端末から読み出せませんでした。保存データは変更していません。'); }
  const parts = new Map(), missing = [];
  // 中身の一致を確かめ終えた部品（ハッシュ）と、その行。同じ部品を何度も計算・解析しない（更新1回のメモリの山を下げる、2026-11-18）。
  const verified = new Set(), parsedRows = new Map();
  // 端末の保存分ではなく、Google（または前回の読みかけ）から取り直した部品。端末の同じハッシュの本文が壊れていた日は、
  // 部品の顔ぶれ（ハッシュの一覧）が変わらないので、これで書き直す日に入れる（2026-11-22、Codexの点検 #4。以前は
  // 画面には直った内容が出るのに端末は壊れたままで、次にオフラインで開くと「破損」で止まった）。
  const fetched = new Set();
  for (const p of m.parts) {
    const text = cached?.parts?.[p.hash];
    // 端末内の欠損・破損も、当該パーツだけ再取得する。
    if (typeof text === 'string' && new TextEncoder().encode(text).length === p.bytes && await vpClientHash(text) === p.hash) {
      parsedRows.set(p.hash, rowsOf(text, p)); verified.add(p.hash); parts.set(p.hash, text);
    } else missing.push(p);
  }
  // 前回の読み込みが途中で失敗していたら、読み終えていた部品を使う（一致を確かめたものだけ）。
  const pending = cache.pending;
  if (pending && missing.length) {
    let saved = null;
    try { saved = await pending.take(key, new Set(m.parts.map(p => p.hash))); } catch { /* 使えなければ最初から読む */ }
    for (let i = missing.length - 1; saved && i >= 0; i--) {
      const p = missing[i], text = saved.get(p.hash);
      if (typeof text !== 'string' || new TextEncoder().encode(text).length !== p.bytes || await vpClientHash(text) !== p.hash) continue;
      let rows;
      try { rows = vpRows(text, p); if (from && p.day < from) rows = null; } catch { continue; }
      parsedRows.set(p.hash, rows); verified.add(p.hash); parts.set(p.hash, text); fetched.add(p.hash); missing.splice(i, 1);
    }
  }
  for (let i = 0; i < missing.length; i += VP_BATCH) {
    const batch = missing.slice(i, i + VP_BATCH), request = new URL(endpoint);
    if (site === 'pscube') request.searchParams.set('file', 'pscube');
    request.searchParams.set('revision', m.revision);
    request.searchParams.set('parts', batch.map(p => p.hash).join(','));
    const result = await getJson(request.href);
    if (result?.format !== VP_FORMAT || result.revision !== m.revision || !Array.isArray(result.parts) ||
        result.parts.length !== batch.length) throw new Error('閲覧用が更新されました。もう一度読み込んでください。');
    for (let j = 0; j < batch.length; j++) {
      const p = batch[j], item = result.parts[j];
      if (item?.hash !== p.hash || typeof item.text !== 'string' || new TextEncoder().encode(item.text).length !== p.bytes ||
          await vpClientHash(item.text) !== p.hash) throw new Error('閲覧用の日別データが一致しません。');
      const rows = vpRows(item.text, p); // 取り直した部品は形も確かめる（窓より前の日は解析した行を持たない）
      parsedRows.set(p.hash, from && p.day < from ? null : rows); verified.add(p.hash); parts.set(p.hash, item.text); fetched.add(p.hash);
    }
    // 次の部品で失敗しても、ここまでの分は次の読み込みで使う（残りが無ければ保存しない）。
    if (pending && i + VP_BATCH < missing.length) {
      try { await pending.put(key, batch.map(p => [p.hash, parts.get(p.hash)])); } catch { /* 保存できなくても読み込みは続ける */ }
    }
  }
  const covered = m.version === 2 ? m.days : [...new Set(m.parts.map(p => p.day))];
  if (cached?.missingDays?.some(day => !covered.includes(day))) {
    throw new Error('Googleにない過去の履歴が端末で欠損しています。元バックアップから復元してください。保存データは変更していません。');
  }
  // 現行一覧にある壊れたパーツは取得済みの正しい内容へ置換してから検査する。
  const restored = {...(cached?.parts || {})};
  for (const [hash, text] of parts) restored[hash] = text;
  for (const [hash, text] of Object.entries(restored)) {
    if (verified.has(hash) || await vpClientHash(text) === hash) { verified.add(hash); continue; }
    if (covered.includes(cached?.partDays?.[hash])) { delete restored[hash]; continue; }
    let day;
    try { day = JSON.parse(text)?.[0]?.day; } catch { /* 日付不明は自動で破棄しない */ }
    if (day && covered.includes(day)) { delete restored[hash]; continue; }
    throw new Error('保存した過去の履歴が破損しています。元バックアップから復元してください。保存データは変更していません。');
  }
  const history = vpCachedDays({parts: restored, partDays: cached?.partDays}), updates = {};
  // v1の対象範囲内で消えた日も完成版として空にする。期間外の古い日は残す。
  if (m.version === 1 && covered.length) {
    const sorted = covered.slice().sort();
    for (const day of history.keys()) if (day >= sorted[0] && day <= sorted.at(-1) && !covered.includes(day)) covered.push(day);
  }
  for (const day of covered) updates[day] = {};
  for (const p of m.parts) updates[p.day][p.hash] = parts.get(p.hash);
  for (const [day, value] of Object.entries(updates)) history.set(day, value);
  // 更新に入らない日の部品は、すべて restored の検査（上）を通っている（壊れたものは消すか、例外で止まる）。
  // ここで同じハッシュをもう一度計算しない。
  for (const [day, value] of history) {
    if (Object.hasOwn(updates, day)) continue;
    for (const [hash] of Object.entries(value)) if (!verified.has(hash)) {
      throw new Error('保存した過去の履歴が破損しています。元バックアップから復元してください。保存データは変更していません。');
    }
  }
  // 日別に保存した過去分も既存画面へ渡す。画面・採点規則は変えない。
  // グラフの線の参照（台の画面を開いたときに fetchViewerCurves で読む）は、端末に保存する見出しにも残す。
  const curveRefs = vpPublicCurves(m);
  // 窓で返すとき（段階B7）は、記録のある最も古い日も添える（イベントの統合の「記録より前の日」に、全日の記録と同じ日を使う）。
  const historyFirst = from ? [...history].filter(([, texts]) => Object.keys(texts).length).map(([day]) => day).sort()[0] ?? null : null;
  const doc = {...m.header, ...curveRefs, history: true, history_days: [...history.keys()].sort(), ...(from ? {history_first: historyFirst} : {}), records: [...history].sort(([a], [b]) => a.localeCompare(b))
    .filter(([day]) => !from || day >= from)
    .flatMap(([day, texts]) => Object.entries(texts).flatMap(([hash, text]) => {
      const rows = parsedRows.get(hash) ?? JSON.parse(text);
      if (!Array.isArray(rows) || rows.some(r => r?.day !== day)) throw new Error('保存した履歴の日付が一致しません。');
      return rows;
    }))};
  const previousDays = vpCachedDays(cached);
  const changed = Object.fromEntries(Object.entries(updates).filter(([day, value]) =>
    cached?.missingDays?.includes(day) || Object.keys(previousDays.get(day) || {}).sort().join(',') !== Object.keys(value).sort().join(',') ||
    Object.keys(value).some(hash => fetched.has(hash))));
  const store = () => vpStoreHistory(cache, key, cached, changed, {...m.header, ...curveRefs, parts_at: m.header.exported_at});
  try { await store(); }
  catch (e) {
    // 読みかけの分で容量が足りなかったときのため、読みかけを消してもう1回だけ保存する。
    let retried = false;
    if (pending) try { await pending.clear(key); await store(); retried = true; } catch { /* 下の知らせを出す */ }
    if (!retried) throw new Error('履歴を端末に保存できませんでした。前の保存データは保持しています。空き容量とブラウザの保存設定を確認してください。');
  }
  // 全部そろって保存したので、読みかけは要らない。
  if (pending) try { await pending.clear(key); } catch { /* 次に読むとき、一覧に無い分は消える */ }
  return doc;
}
// 1日分のグラフの線を読む（[通し番号, 線] の一覧）。refs は一覧の curve_parts のうちその日の分。
async function fetchViewerCurves(url, site, refs, getJson) {
  const endpoint = new URL(url); endpoint.search = ''; endpoint.hash = '';
  const rows = [];
  for (const ref of refs) {
    const request = new URL(endpoint);
    if (site === 'pscube') request.searchParams.set('file', 'pscube');
    request.searchParams.set('curves', ref.hash);
    const result = await getJson(request.href);
    if (result && typeof result.error === 'string') throw new Error(result.error);
    if (result?.format !== VP_CURVES_FORMAT || result.hash !== ref.hash || typeof result.text !== 'string' ||
        new TextEncoder().encode(result.text).length !== ref.bytes || await vpClientHash(result.text) !== ref.hash) {
      throw new Error('グラフの線のデータが一致しません。');
    }
    rows.push(...vpCurveRows(result.text, ref));
  }
  return rows;
}
// 部品を作り直す前の更新を見送るときの文（閲覧ページ web/index.html・P’s CUBE版 sync.mjs・共有カレンダーで同じ）。
const VP_PARTS_PENDING = 'Google側で閲覧用の日別の部品を作り直しているところです（PCの書き出しの直後）。少し待ってから更新してください。';
// load：部品の一覧を受け取って読む関数（省くと fetchViewerParts。共有カレンダーは syncViewerDays を渡す。2026-12-25）。
async function fetchViewerDocument(url, site, getJson, cache, load = parts => fetchViewerParts(url, site, parts, getJson, cache)) {
  const check = new URL(url); check.searchParams.set('check', '1');
  if (site === 'meruhen') check.searchParams.set('access', '1');
  // 更新途中の版変更は、一覧を取り直して1回だけ再試行する。
  for (let attempt = 0; ; attempt++) {
    const doc = await getJson(check.href);
    if (doc?.format !== 'drive-check') return doc; // 古いスクリプトが全文を返す。
    // Googleが日別の部品を作り直す前（PCの書き出しの直後、部品の無い目印だけの返事）に、部品で更新してきた端末が
    // ファイル全体を読むと重く、日別キャッシュと形も食い違う。閲覧ページ（web/index.html の fromRemote）と同じく、
    // 日別キャッシュを持つ端末は今回の更新を見送る（2026-11-22、Geminiの点検 M-5②。共有カレンダーが使う）。
    if (!doc.parts && globalThis.crypto?.subtle && await viewerPartsHistory(url, site, cache || undefined)) {
      throw new Error(VP_PARTS_PENDING);
    }
    if (!doc.parts || !globalThis.crypto?.subtle) return getJson(url);
    try { return await load(doc.parts); }
    catch (error) { if (attempt) throw error; }
  }
}

// ---- 1日ずつ読む（共有カレンダー、2026-12-25）----
// readViewerHistory・fetchViewerParts は、全日分の本文と行を持ってから返す。共有カレンダーはそのあと画面で使う小さな記録に
// 作り直して元を捨てるので、使い続けるのは約47MBなのに、読む間だけ描画プロセスが約560MB（開くとき）〜1,000MB（更新・初回）
// まで増えていた（合成15.3万件、Chromium）。ここの2つは、1日ぶんの本文を照合して行に戻し、build(day, rows) に渡したら手放す。
// 保存先・形・検査は上の2つと同じ。返すもの：{doc（見出し）, stamp（読んだときの保存の版）, days: Map(日 → {sig, value})}。
// sig はその日の部品のハッシュの並び、value は build が返したもの。
const vpHeadStamp = head => head ? JSON.stringify([head.revision ?? 0, head.header?.parts_at ?? null, head.header?.exported_at ?? null, head.days]) : '';
const VP_ASIDE = '|next';
function vpDayCache() {
  let opened = null;
  function open() {
    if (opened) return opened;
    opened = new Promise((resolve, reject) => {
      const request = indexedDB.open('database-viewer-parts-v1', 2);
      request.onupgradeneeded = () => {
        for (const name of ['snapshots', 'history-heads', 'history-days']) {
          if (!request.result.objectStoreNames.contains(name)) request.result.createObjectStore(name);
        }
      };
      request.onerror = () => reject(request.error);
      request.onblocked = () => reject(new Error('cache blocked'));
      request.onsuccess = () => resolve(request.result);
    });
    opened.catch(() => { opened = null; });
    return opened;
  }
  function close() { opened?.then(db => db.close(), () => { /* 開けなかった */ }); opened = null; }
  // work(取引) は、取引が終わってから結果を取り出す関数を返す（取引の中で照合・解析を待たない）。
  async function once(names, mode, work) {
    const db = await open();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(names, mode), result = work(tx);
      tx.oncomplete = () => resolve(result());
      tx.onabort = tx.onerror = () => reject(tx.error ?? new Error('cache aborted'));
    });
  }
  // 開いたままの接続は、iPhoneでほかのアプリへ移ったときなどに切れることがある。失敗した接続は捨て、読むだけの取引は
  // 開き直してもう1回だけ試す（書く取引は syncViewerDays の save が1回だけやり直す）。
  async function run(names, mode, work) {
    if (!globalThis.indexedDB) throw new Error('端末の保存領域を利用できません。');
    try { return await once(names, mode, work); }
    catch (error) { close(); if (mode !== 'readonly') throw error; }
    return once(names, mode, work);
  }
  const one = (name, id) => run(name, 'readonly', tx => { const q = tx.objectStore(name).get(id); return () => q.result ?? null; });
  const range = key => IDBKeyRange.bound(key + '|', key + '|\uffff');
  // その日を先に書いておく場所。見出しに無い日は、どの画面も読まないので本来の場所。見出しにある日は控えの場所。
  const place = (key, day, listed) => key + '|' + day + (listed.has(day) ? VP_ASIDE : '');
  return {
    head: async key => globalThis.indexedDB ? one('history-heads', key) : null,
    legacy: async key => globalThis.indexedDB ? run('snapshots', 'readonly', tx => { const q = tx.objectStore('snapshots').count(key); return () => q.result > 0; }) : false,
    // その日たちの本文を1つの取引で読む（無い日は null）。aside なら控えの場所を読む。
    async read(key, days, aside = false) {
      if (!globalThis.indexedDB) return days.map(() => null);
      return run('history-days', 'readonly', tx => {
        const found = days.map(() => null), store = tx.objectStore('history-days');
        days.forEach((day, i) => { store.get(key + '|' + day + (aside ? VP_ASIDE : '')).onsuccess = event => { found[i] = event.target.result ?? null; }; });
        return () => found;
      });
    },
    // 控えの場所に本文がある日（前回の更新が途中で止まった分）。
    async aside(key) {
      if (!globalThis.indexedDB) return [];
      return run('history-days', 'readonly', tx => {
        const q = tx.objectStore('history-days').getAllKeys(range(key));
        return () => q.result.map(String).filter(k => k.endsWith(VP_ASIDE)).map(k => k.slice(key.length + 1, -VP_ASIDE.length));
      });
    },
    // 確定の前に、読み終えた本文を先に書く。画面が読む内容（見出しと、見出しにある日の本文）は変えない。
    // 読み始めたときの版（stamp）から変わっていたら、書かずに false。
    async stage(key, stamp, updates) {
      return run(['history-heads', 'history-days'], 'readwrite', tx => {
        let ok = false;
        const q = tx.objectStore('history-heads').get(key), bodies = tx.objectStore('history-days');
        q.onsuccess = () => {
          if (vpHeadStamp(q.result) !== stamp) return;
          const listed = new Set(q.result?.days);
          for (const [day, parts] of Object.entries(updates)) bodies.put({parts}, place(key, day, listed));
          ok = true;
        };
        return () => ok;
      });
    },
    // 変わった日（updates と、先に書いた staged の日）と見出しを1つの取引で確定し、いまの見出しを返す。読み始めたときの版から
    // 変わっていた・もっと新しい一覧で保存済み・先に書いた日が無くなっていたときは、何も書かずに null。
    async commit(key, {header, updates, staged, stamp}) {
      return run(['history-heads', 'history-days'], 'readwrite', tx => {
        let next = null;
        const heads = tx.objectStore('history-heads'), bodies = tx.objectStore('history-days');
        const q = heads.get(key), keys = bodies.getAllKeys(range(key));
        keys.onsuccess = () => {
          const current = q.result ?? null, listed = new Set(current?.days), have = new Set(keys.result.map(String));
          if (vpHeadStamp(current) !== stamp || Date.parse(current?.header?.parts_at) > Date.parse(header.parts_at)) return;
          if (staged.some(day => !have.has(place(key, day, listed)))) return;
          const changed = [...new Set([...staged, ...Object.keys(updates)])], asides = [...have].filter(k => k.endsWith(VP_ASIDE));
          // 変わった日も見出しの違いも無ければ書かない（版だけ進めると、開いているほかのタブが次の更新で全日を読み直す）。
          if (current && !changed.length && !asides.length && vpCanonical(current.header) === vpCanonical(header)) { next = current; return; }
          for (const [day, parts] of Object.entries(updates)) bodies.put({parts}, key + '|' + day);
          // 控えの本文は1日ずつ本来の場所へ移し、終わったら控えを全部消す（使わなかった分も）。
          const moves = staged.filter(day => listed.has(day) && !Object.hasOwn(updates, day));
          const move = () => {
            const day = moves.pop();
            if (day === undefined) { for (const k of asides) bodies.delete(k); return; }
            bodies.get(place(key, day, listed)).onsuccess = event => { bodies.put(event.target.result, key + '|' + day); move(); };
          };
          move();
          next = {header, days: [...new Set([...listed, ...changed])].sort(), revision: (current?.revision || 0) + 1};
          heads.put(next, key);
        };
        return () => next;
      });
    },
    close,
  };
}
// 本文がハッシュ（とバイト数）に一致するかを答える関数を作る。文字をバイトに直す場所を1つだけ持って使い回す（部品ごとに新しく
// 作ると、掃除されるまでの分が積み上がる）。digest は呼んだその場で中身を写すので、待つ間に次の部品で上書きしてよい。
function vpTextChecker() {
  const encoder = new TextEncoder();
  let buffer = new Uint8Array(0);
  return async (text, hash, bytes = null) => {
    if (typeof text !== 'string') return false;
    const need = bytes ?? text.length * 3;
    if (buffer.length < need) buffer = new Uint8Array(need);
    const {read, written} = encoder.encodeInto(text, buffer);
    if (read !== text.length || (bytes != null && written !== bytes)) return false;
    const digest = await globalThis.crypto.subtle.digest('SHA-256', buffer.subarray(0, written));
    return [...new Uint8Array(digest)].map(b => b.toString(16).padStart(2, '0')).join('') === hash;
  };
}
// 端末に保存した1日ぶん（一覧に照らさない日）を照合して build に渡す。本文と行はこの関数の外へ出さない（長く待つ関数の
// 変数に入れると、使い終えても掃除されずに残る）。
async function vpStoredDay(day, body, build, broken, matches) {
  const parts = body?.parts;
  if (!parts || typeof parts !== 'object' || Array.isArray(parts)) throw new Error(broken);
  const rows = [];
  for (const [hash, text] of Object.entries(parts)) {
    if (!await matches(text, hash)) throw new Error(broken);
    const part = JSON.parse(text);
    if (!Array.isArray(part) || part.some(r => r?.day !== day)) throw new Error('保存した履歴の日付が一致しません。');
    for (const row of part) rows.push(row);
  }
  return {sig: Object.keys(parts).join(','), value: build(day, rows)};
}
/** 端末の日別キャッシュを1日ずつ読む。無ければ null。held（前に返したもの）と保存の版が同じなら、本文を読まずにそのまま使う。 */
async function loadViewerDays(url, site, build, held = null, cache = vpDayCache()) {
  const key = vpEndpointKey(url, site), matches = vpTextChecker();
  try {
    const head = await cache.head(key);
    if (!head?.header) return null;
    const stamp = vpHeadStamp(head), doc = {...head.header, history: true, history_days: head.days};
    if (held?.stamp === stamp) return {doc, stamp, days: held.days};
    const days = new Map();
    for (let i = 0; i < head.days.length; i += VP_BATCH) {
      const list = head.days.slice(i, i + VP_BATCH), found = await cache.read(key, list);
      for (let j = 0; j < list.length; j++) {
        const body = found[j]; found[j] = null; // 使った日の本文から手放す
        if (!body) throw new Error('保存した履歴の一部がありません。オンラインで最新を読み込んでください。');
        days.set(list[j], await vpStoredDay(list[j], body, build, '保存した履歴が破損しています。オンラインで最新を読み込んでください。', matches));
      }
    }
    // 読んでいる間に別のタブが書き換えていたら、新旧の日が混ざった内容を返さない。
    if (vpHeadStamp(await cache.head(key)) !== stamp) throw new Error('履歴が更新されました。もう一度読み込んでください。');
    return {doc, stamp, days};
  } finally { cache.close(); }
}
/**
 * 日別の部品で更新する。fetchViewerParts と同じ検査・同じ結果で、同時に持つ本文を8日・8部品ぶんまでにしたもの。
 * ・held（いま画面に出しているもの）と端末の版が同じで、部品の顔ぶれも同じ日は、読み直さずにそのまま使う。ふだんの更新で
 *   読むのは、変わった1〜2日だけになる。
 * ・それ以外の日は端末の本文を1日ずつ照合し、無い・壊れている部品だけを Google から取る。
 * ・取る部品がまだ続くあいだは、読み終えた日の本文を先に端末へ書いて手放す（stage）。通信が切れても、次は続きから読む。
 *   画面が読む内容は、全部そろって確定（commit）するまで変わらない。
 * 旧形式（snapshots）からの移行だけは fetchViewerParts に任せる（返すのは、records を持つ今までの形）。
 */
async function syncViewerDays(url, site, manifest, getJson, build, held = null, cache = vpDayCache(), pending = vpPendingStore()) {
  const m = vpValidManifest(manifest, site), key = vpEndpointKey(url, site), matches = vpTextChecker();
  const unreadable = () => new Error('履歴を端末から読み出せませんでした。保存データは変更していません。');
  const conflict = () => new Error('ほかの更新で新しい履歴が保存されています。もう一度読み込んでください。');
  // 前の版が残した読みかけで容量が足りなかったときのため、それを消してもう1回だけ保存する。
  const save = async work => {
    try { return await work(); } catch { /* 下でもう1回だけ試す */ }
    try { await pending.clear(key); return await work(); }
    catch { throw new Error('履歴を端末に保存できませんでした。前の保存データは保持しています。空き容量とブラウザの保存設定を確認してください。'); }
  };
  try {
    let head, legacy, resumed;
    try { head = await cache.head(key); legacy = !head && await cache.legacy(key); resumed = new Set(await cache.aside(key)); }
    catch { throw unreadable(); }
    if (legacy) return await fetchViewerParts(url, site, manifest, getJson);
    const stamp = vpHeadStamp(head), saved = new Set(head?.days), same = head && held?.stamp === stamp ? held.days : new Map();
    // 一覧にある日 → その日の部品。v1の対象範囲内で消えた日も完成版として空にする。期間外の古い日は残す。
    const wanted = new Map((m.version === 2 ? m.days : []).map(day => [day, []]));
    for (const p of m.parts) { if (!wanted.has(p.day)) wanted.set(p.day, []); wanted.get(p.day).push(p); }
    if (m.version === 1 && wanted.size) {
      const listed = [...wanted.keys()].sort();
      for (const day of saved) if (day >= listed[0] && day <= listed.at(-1) && !wanted.has(day)) wanted.set(day, []);
    }
    const signature = day => wanted.get(day).map(p => p.hash).join(',');
    const days = new Map([...new Set([...saved, ...wanted.keys()])].sort().map(day => [day, null]));
    const waiting = new Map(), missing = []; // 部品がそろうのを待つ日 → そろった分の本文／Google から取る部品
    const staged = new Set(); // 確定の前に、もう端末へ書いてある日
    let updates = {}; // 確定のときに書く日 → 本文
    // その日の部品がそろったら小さな記録にして、保存に使う本文（一覧の順）を返す。
    const finish = (day, found) => {
      const texts = {}, rows = [];
      for (const p of wanted.get(day)) { texts[p.hash] = found[p.hash]; for (const row of vpRows(found[p.hash], p)) rows.push(row); }
      days.set(day, {sig: signature(day), value: build(day, rows)});
      return texts;
    };
    // そろった日と、部品がまだそろわない日（partial）の本文を先に端末へ書いて手放す。
    const setAside = async (partial = {}) => {
      const entries = {...partial, ...updates};
      if (!Object.keys(entries).length) return;
      if (!await save(() => cache.stage(key, stamp, entries))) throw conflict();
      for (const day of Object.keys(updates)) staged.add(day);
      updates = {};
    };
    const names = body => Object.keys(body?.parts ?? {}).sort().join(',');
    const settle = async (day, body, aside) => {
      if (!wanted.has(day)) {
        if (!body) throw new Error('Googleにない過去の履歴が端末で欠損しています。元バックアップから復元してください。保存データは変更していません。');
        days.set(day, await vpStoredDay(day, body, build, '保存した過去の履歴が破損しています。元バックアップから復元してください。保存データは変更していません。', matches));
        return;
      }
      const found = {}, lost = [], sources = new Set();
      for (const p of wanted.get(day)) {
        const source = await matches(body?.parts?.[p.hash], p.hash, p.bytes) ? body
          : await matches(aside?.parts?.[p.hash], p.hash, p.bytes) ? aside : null;
        if (source) { found[p.hash] = source.parts[p.hash]; sources.add(source); } else lost.push(p);
      }
      if (lost.length) { waiting.set(day, found); missing.push(...lost); return; }
      const texts = finish(day, found), whole = source => names(source) === names({parts: texts}) && [...sources].every(x => x === source);
      if (saved.has(day) ? body && whole(body) : !body && !sources.size) return; // 端末は一覧のとおり（記録の無い新しい日も書かない）
      if (whole(saved.has(day) ? aside : body) && sources.size) staged.add(day); // 前回、先に書いた分がそのまま使える
      else updates[day] = texts;
    };
    const unread = [];
    for (const day of days.keys()) {
      const known = same.get(day);
      if (known && (!wanted.has(day) || known.sig === signature(day))) days.set(day, known); else unread.push(day);
    }
    for (let i = 0; i < unread.length; i += VP_BATCH) {
      const list = unread.slice(i, i + VP_BATCH), again = list.filter(day => resumed.has(day));
      let bodies, asides;
      try { bodies = await cache.read(key, list); asides = again.length ? await cache.read(key, again, true) : []; }
      catch { throw unreadable(); }
      for (let j = 0; j < list.length; j++) {
        const body = bodies[j]; bodies[j] = null; // 使った日の本文から手放す
        await settle(list[j], body, asides[again.indexOf(list[j])]);
      }
      if (Object.keys(updates).length >= VP_BATCH) await setAside();
    }
    for (let i = 0; i < missing.length; i += VP_BATCH) {
      const batch = missing.slice(i, i + VP_BATCH), request = new URL(url), partial = {};
      request.search = ''; request.hash = '';
      if (site === 'pscube') request.searchParams.set('file', 'pscube');
      request.searchParams.set('revision', m.revision);
      request.searchParams.set('parts', batch.map(p => p.hash).join(','));
      cache.close(); // 通信を待つ間は保存先を開いたままにしない
      const result = await getJson(request.href);
      if (result?.format !== VP_FORMAT || result.revision !== m.revision || !Array.isArray(result.parts) ||
          result.parts.length !== batch.length) throw new Error('閲覧用が更新されました。もう一度読み込んでください。');
      for (let j = 0; j < batch.length; j++) {
        const p = batch[j], item = result.parts[j];
        if (item?.hash !== p.hash || !await matches(item.text, p.hash, p.bytes)) throw new Error('閲覧用の日別データが一致しません。');
        const found = waiting.get(p.day);
        found[p.hash] = item.text;
        if (Object.keys(found).length < wanted.get(p.day).length) { vpRows(item.text, p); partial[p.day] = found; continue; } // 形だけ先に確かめる
        updates[p.day] = finish(p.day, found); waiting.delete(p.day); delete partial[p.day];
      }
      if (i + VP_BATCH < missing.length) await setAside(partial);
    }
    const header = {...m.header, ...vpPublicCurves(m), parts_at: m.header.exported_at};
    const next = await save(() => cache.commit(key, {header, updates, staged: [...staged], stamp}));
    if (!next) throw conflict();
    // 前の版の作りで残った読みかけは、もう使わない。
    try { await pending.clear(key); } catch { /* 残っていても使わない */ }
    const listed = [...days].filter(([day, d]) => wanted.has(day) || d.sig).map(([day]) => day); // 空になって一覧からも外れた日は入れない
    return {doc: {...m.header, ...vpPublicCurves(m), history: true, history_days: listed}, stamp: vpHeadStamp(next), days};
  } finally { cache.close(); }
}
