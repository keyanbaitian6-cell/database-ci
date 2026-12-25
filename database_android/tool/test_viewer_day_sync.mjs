// 共有カレンダーが使う「1日ずつ読む」読み込み・更新（loadViewerDays・syncViewerDays、2026-12-25）。
// まとめて読む今までの版（readViewerHistory・fetchViewerParts）と、同じ Google・同じ端末の状態から並べて動かし、
// 返す内容と端末に残る内容が同じこと、失敗しても前の内容が残ること、同時に持つ本文が少ないことを確かめる。
// 端末の保存（IndexedDB）は、取引ごとに確定・取り消しをする小さな写しで動かす（実物は test_share_memory_browser.mjs）。
import assert from 'node:assert/strict';
import test from 'node:test';
import v8 from 'node:v8';
import vm from 'node:vm';
import {createHash} from 'node:crypto';
import {fetchViewerDocument, fetchViewerParts, loadViewerDays, readViewerHistory, rememberViewerHistory, syncViewerDays} from '../web/viewer_parts.mjs';

// ---- 小さな IndexedDB ----
function device() {
  const dbs = new Map(), hooks = {put: null, get: null, lost: null}; let opens = 0;
  const request = () => ({result: undefined, onsuccess: null, onerror: null});
  class Tx {
    constructor(db, names, mode) { Object.assign(this, {db, mode, names: [names].flat(), queue: [], copy: new Map(), error: null}); }
    objectStore(name) {
      assert.ok(this.names.includes(name), `取引に入れていない保存先：${name}`);
      const tx = this, data = () => tx.copy.get(name) ?? tx.db.stores.get(name);
      const edit = () => { assert.equal(tx.mode, 'readwrite'); if (!tx.copy.has(name)) tx.copy.set(name, new Map(tx.db.stores.get(name))); return tx.copy.get(name); };
      const inside = range => [...data().keys()].filter(k => range === undefined || (k >= range.lower && k <= range.upper)).sort();
      const add = work => { assert.ok(!tx.finished, '終わった取引は使えない'); const r = request(); tx.queue.push([r, work]); return r; };
      return {
        get: key => add(() => { hooks.get?.(name, key); return structuredClone(data().get(key)); }),
        count: key => add(() => Number(data().has(key))),
        getAllKeys: range => add(() => inside(range)),
        put: (value, key) => { const copy = structuredClone(value); return add(() => { hooks.put?.(name, key, copy); edit().set(key, copy); return key; }); },
        delete: key => add(() => { for (const k of typeof key === 'string' ? [key] : inside(key)) edit().delete(k); }),
        openCursor: range => {
          const keys = inside(range); let i = 0;
          const r = add(function step() {
            if (i >= keys.length) return null;
            const key = keys[i++];
            return {key, value: data().get(key), delete: () => add(() => { edit().delete(key); }), continue: () => { tx.queue.push([r, step]); }};
          });
          return r;
        },
      };
    }
    async run() {
      try {
        while (this.queue.length) {
          const [r, work] = this.queue.shift();
          r.result = work(); await null; r.onsuccess?.({target: r});
        }
        this.finished = true;
        for (const [name, map] of this.copy) this.db.stores.set(name, map);
        this.oncomplete?.();
      } catch (error) { this.finished = true; this.error = error; (this.onabort ?? this.onerror)?.(); }
    }
  }
  const open = name => {
    const r = request();
    setImmediate(() => {
      const isNew = !dbs.has(name);
      if (isNew) dbs.set(name, {stores: new Map(), last: Promise.resolve()});
      const db = dbs.get(name), id = ++opens;
      r.result = {objectStoreNames: {contains: n => db.stores.has(n)}, createObjectStore: n => { db.stores.set(n, new Map()); }, close() {},
        // 取引は作った順に1つずつ動かす（重なる書き込みの順番を守る）。
        transaction(names, mode = 'readonly') { if (hooks.lost?.(id, mode)) throw new Error('接続が切れました'); const tx = new Tx(db, names, mode); db.last = db.last.then(() => tx.run()); return tx; }};
      if (isNew) r.onupgradeneeded?.();
      r.onsuccess?.();
    });
    return r;
  };
  const store = name => dbs.get('database-viewer-parts-v1')?.stores.get(name) ?? new Map();
  return {hooks, store, dbs,
    // この端末で動かす（保存先はグローバルの indexedDB なので、端末を1台ずつ使う）。
    async use(work) { globalThis.indexedDB = {open}; globalThis.IDBKeyRange = {bound: (lower, upper) => ({lower, upper})}; return work(); },
    // 画面が読む内容：見出しにある日の本文だけ（控えや、見出しに無い日の書きかけは読まない）。
    visible: () => Object.fromEntries([...store('history-heads')].map(([key, head]) => [key, {header: head.header,
      days: Object.fromEntries(head.days.map(day => [day, store('history-days').get(key + '|' + day)]))}])),
  };
}

// ---- Google の閲覧用（日別の部品）----
const URL_A = 'https://a.test/exec', sha = text => createHash('sha256').update(text).digest('hex');
function google(site = 'meruhen') {
  const days = new Map(); let serial = 0, version = 2;
  const g = {days, site, asked: [], fail: null, version: v => { version = v; },
    set: (day, rows) => { days.set(day, rows); }, drop: day => days.delete(day),
    manifest(size = 3) {
      const parts = [], texts = new Map();
      for (const day of [...days.keys()].sort()) for (let i = 0; i < days.get(day).length; i += size) {
        const text = JSON.stringify(days.get(day).slice(i, i + size)), hash = sha(text);
        texts.set(hash, text); parts.push({day, hash, count: Math.min(size, days.get(day).length - i), bytes: Buffer.byteLength(text)});
      }
      g.texts = new Map([...(g.texts ?? []), ...texts]);
      return {format: 'database-viewer-parts', version, site, count: parts.reduce((n, p) => n + p.count, 0), parts,
        revision: sha(JSON.stringify(parts)), ...(version === 2 ? {days: [...days.keys()].sort()} : {}),
        header: {format: site === 'meruhen' ? 'database-backup' : 'pscube-viewer', version: 1, source: 'pc-viewer',
          exported_at: new Date(Date.UTC(2026, 11, 1) + ++serial * 1000).toISOString(), date_events: [{day: '2026-12-01', store: 'saiwaichou', name: `回${serial}`}]}};
    },
    // m の一覧に答える通信。g.fail 回目の部品の読み込みで切れる。
    read: m => async href => {
      const q = new URL(href).searchParams;
      assert.equal(q.get('revision'), m.revision); assert.equal(q.get('file'), site === 'pscube' ? 'pscube' : null);
      const hashes = q.get('parts').split(','); assert.ok(hashes.length <= 8);
      if (g.fail != null && --g.fail === 0) throw new Error('通信の打ち切り');
      g.asked.push(...hashes);
      return {format: 'database-viewer-parts', revision: m.revision, parts: hashes.map(hash => ({hash, text: g.texts.get(hash)}))};
    }};
  return g;
}
const row = (day, rack, games = 100) => ({day, rack, games, store: 'saiwaichou', machine: '試験🌈機種'});
const day = i => new Date(Date.UTC(2026, 9, 1 + i)).toISOString().slice(0, 10);
const keep = (d, rows) => rows; // 行をそのまま返す作り（比べるため）
/** syncViewerDays・loadViewerDays の結果を、今までの版と同じ形（全日の行をつないだもの）にする。 */
const whole = result => result && {...result.doc, records: [...result.days].flatMap(([, d]) => d.value)};
const sorted = value => JSON.parse(JSON.stringify(value));
/** 比べる形。v1の一覧（日の一覧を持たない古い形）では、記録の無い日を日の一覧に入れるかどうかは問わない。 */
const same = (doc, v1) => { const x = sorted(doc), have = new Set(x.records.map(r => r.day)); return v1 ? {...x, history_days: x.history_days.filter(d => have.has(d))} : x; };

test('まとめて読む版と、返す内容・端末に残る内容が同じ（追加・修正・削除・分割・破損・欠け・再起動をまぜる）', async () => {
  let seed = Number(process.env.DAY_SYNC_SEED ?? 20261225); const random = n => { seed = Math.imul(seed ^ seed >>> 15, 2246822519) + 1 >>> 0; return seed % n; };
  let checked = 0, held = null;
  for (let round = 0; round < 12; round++) {
    const site = round % 2 ? 'pscube' : 'meruhen', g = google(site), old = device(), now = device(), key = `${URL_A}|${site}`;
    held = null; const v1 = round % 5 === 4; if (v1) g.version(1);
    for (let i = 0; i < 4 + random(30); i++) g.set(day(i), Array.from({length: 1 + random(9)}, (_, k) => row(day(i), k + 1)));
    for (let step = 0; step < 12; step++) {
      const what = step === 0 ? 'refresh' : ['change', 'change', 'add', 'empty', 'drop', 'split', 'reopen', 'corrupt', 'lose'][random(9)];
      const list = [...g.days.keys()], pick = list[random(list.length)];
      if (what === 'change') g.set(pick, Array.from({length: 1 + random(9)}, (_, k) => row(pick, k + 1, 100 + random(50))));
      if (what === 'add') for (let n = random(12); n >= 0; n--) g.set(day(list.length + n), [row(day(list.length + n), 1)]);
      if (what === 'empty') g.set(pick, []);
      if (what === 'drop' && list.length > 3) g.drop(pick);
      // 端末の本文を、両方の端末で同じように壊す・無くす。いまの一覧にある日だけ（無い日は次の試験）。
      if (what === 'corrupt' || what === 'lose') for (const d of [old, now]) {
        const id = `${key}|${pick}`, body = d.store('history-days').get(id); if (!body || !g.days.get(pick)?.length) continue;
        if (what === 'lose') d.store('history-days').delete(id); else for (const h of Object.keys(body.parts)) body.parts[h] = body.parts[h].replace('"rack"', '"rakk"');
      }
      if (what === 'corrupt' || what === 'lose') held = null; // 壊れたのに気づくのは、開き直したとき
      if (what === 'reopen') {
        const a = await old.use(() => readViewerHistory(URL_A, site)), result = await now.use(() => loadViewerDays(URL_A, site, keep));
        assert.deepEqual(same(whole(result), v1), same(a, v1), `${round}-${step} 開き直し`); held = result; checked++; continue;
      }
      const m = g.manifest(what === 'split' ? 2 : 3);
      const a = await old.use(() => fetchViewerParts(URL_A, site, m, g.read(m)));
      const askedOld = g.asked.splice(0);
      const result = await now.use(() => syncViewerDays(URL_A, site, m, g.read(m), keep, random(4) ? held : null));
      assert.deepEqual(same(whole(result), v1), same(a, v1), `${round}-${step} ${what}`);
      assert.deepEqual(g.asked.splice(0).sort(), askedOld.sort(), `${round}-${step} ${what}：取り直す部品も同じ`);
      const x = old.visible()[key], y = now.visible()[key];
      assert.deepEqual(y, x, `${round}-${step} ${what}：端末に残る内容`);
      assert.deepEqual(Object.values(y.days).map(b => Object.keys(b.parts)), Object.values(x.days).map(b => Object.keys(b.parts)), '部品の並びも同じ');
      assert.deepEqual([...now.store('history-days').keys()].filter(k => k.endsWith('|next')), [], '控えは残さない');
      held = result; checked++;
    }
  }
  assert.ok(checked > 120);
});

test('同じ端末を、今までの版と新しい版が交互に使っても、どちらも正しく読める（前の版に戻しても困らない）', async () => {
  let seed = 7; const random = n => { seed = Math.imul(seed ^ seed >>> 15, 2246822519) + 1 >>> 0; return seed % n; };
  const g = google(), d = device(), e = device(); let held = null;
  for (let i = 0; i < 30; i++) g.set(day(i), Array.from({length: 5}, (_, k) => row(day(i), k + 1)));
  for (let step = 0; step < 60; step++) {
    const pick = day(random(30)); g.set(pick, Array.from({length: 1 + random(9)}, (_, k) => row(pick, k + 1, random(9000))));
    // 途中で通信が切れて控えが残った端末も、前の版がそのまま使えること。
    if (step % 10 === 9) {
      for (let i = 0; i < 30; i++) g.set(day(i), [row(day(i), 1, step)]);
      const cut = g.manifest(); g.fail = 3;
      await assert.rejects(d.use(() => syncViewerDays(URL_A, 'meruhen', cut, g.read(cut), keep, held)), /打ち切り/); g.fail = null;
    }
    const m = g.manifest(), expected = await e.use(() => fetchViewerParts(URL_A, 'meruhen', m, g.read(m)));
    if (random(2)) assert.deepEqual(sorted(await d.use(() => fetchViewerParts(URL_A, 'meruhen', m, g.read(m)))), sorted(expected), `${step} 今までの版`);
    else { held = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep, held)); assert.deepEqual(sorted(whole(held)), sorted(expected), `${step} 新しい版`); }
    const key = `${URL_A}|meruhen`, x = d.visible()[key], y = e.visible()[key];
    assert.deepEqual(x, y, `${step} 端末に残る内容`);
    assert.deepEqual(sorted(await d.use(() => readViewerHistory(URL_A, 'meruhen'))), sorted(await e.use(() => readViewerHistory(URL_A, 'meruhen'))), `${step} 開き直し`);
  }
});

test('変わらなかった日は読み直さない・変わりが無ければ書かない', async () => {
  const g = google(), d = device(), reads = [], writes = [];
  for (let i = 0; i < 30; i++) g.set(day(i), [row(day(i), 1), row(day(i), 2)]);
  let m = g.manifest(), held = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep));
  d.hooks.get = (store, key) => { if (store === 'history-days') reads.push(key.split('|').at(-1)); };
  d.hooks.put = (store, key) => writes.push(`${store}|${key.split('|').at(-1)}`);
  g.set(day(29), [row(day(29), 1, 999)]); g.set(day(30), [row(day(30), 1)]);
  const before = held.days, asked = g.asked.length; m = g.manifest();
  held = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep, held));
  assert.deepEqual(reads, [day(29), day(30)], '本文を読むのは変わった日・増えた日だけ');
  assert.equal(g.asked.length - asked, 2);
  assert.deepEqual(writes.sort(), [`history-days|${day(29)}`, `history-days|${day(30)}`, 'history-heads|meruhen']);
  assert.equal([...before].filter(([k, v]) => held.days.get(k) === v).length, 29, '変わらない日の記録は、同じものを使い回す');
  assert.equal(held.days.get(day(29)).value[0].games, 999);
  // 同じ一覧でもう1回：読まない・書かない・版も進めない（開いているほかのタブに読み直しをさせない）。
  reads.length = writes.length = 0; const stamp = held.stamp;
  held = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep, held));
  assert.deepEqual([reads, writes, held.stamp === stamp], [[], [], true]);
  // 開き直しでも、画面に出している分と端末の版が同じなら本文を読まない。
  assert.equal((await d.use(() => loadViewerDays(URL_A, 'meruhen', keep, held))).days, held.days);
  assert.deepEqual(reads, []);
});

test('途中で通信が切れても、画面が読む内容は前のまま・次は続きから読む・控えは残さない', async () => {
  for (const known of [false, true]) {
    const g = google(), d = device(), key = `${URL_A}|meruhen`; let held = null, m;
    for (let i = 0; i < 40; i++) g.set(day(i), [row(day(i), 1)]);
    if (known) { m = g.manifest(); held = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep)); }
    // 全部の日が変わる更新（書き出しの形が変わったときなど）の、4回目の通信で切れる。
    for (let i = 0; i < 40; i++) g.set(day(i), [row(day(i), 1, 500)]);
    m = g.manifest(); g.asked.length = 0; g.fail = 4;
    const before = sorted(d.visible());
    await assert.rejects(d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep, held)), /打ち切り/);
    assert.deepEqual(sorted(d.visible()), before, '画面が読む内容は変わらない');
    const shown = await d.use(() => loadViewerDays(URL_A, 'meruhen', keep));
    if (known) assert.ok([...shown.days.values()].every(x => x.value[0].games === 100)); else assert.equal(shown, null, '途中までの分は出さない');
    assert.equal(g.asked.length, 24); g.asked.length = 0; g.fail = null;
    const result = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep, held));
    assert.equal(g.asked.length, 16, '読み終えた24部品は取り直さない');
    assert.ok([...result.days.values()].every(x => x.value[0].games === 500));
    assert.deepEqual([...d.store('history-days').keys()].sort(), Array.from({length: 40}, (_, i) => `${key}|${day(i)}`), '控えは残さない');
    const reopened = await d.use(() => loadViewerDays(URL_A, 'meruhen', keep));
    assert.deepEqual(sorted(whole(reopened).records), sorted(whole(result).records));
  }
});

test('続きの途中で一覧が変わった・控えが壊れていたら、その分だけ取り直す', async () => {
  const g = google(), d = device();
  for (let i = 0; i < 30; i++) g.set(day(i), [row(day(i), 1)]);
  let m = g.manifest(), held = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep));
  for (let i = 0; i < 30; i++) g.set(day(i), [row(day(i), 1, 500)]);
  m = g.manifest(); g.fail = 3;
  await assert.rejects(d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep, held)), /打ち切り/);
  const aside = [...d.store('history-days').keys()].filter(k => k.endsWith('|next'));
  assert.equal(aside.length, 16);
  const body = d.store('history-days').get(aside[0]); body.parts[Object.keys(body.parts)[0]] = '[]';
  g.set(day(1), [row(day(1), 1, 700)]); m = g.manifest(); g.fail = null; g.asked.length = 0;
  const result = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep, held));
  assert.equal(g.asked.length, 14 + 2, '残り14日と、壊れた1日・変わった1日');
  assert.deepEqual([...result.days.values()].map(x => x.value[0].games), Array.from({length: 30}, (_, i) => i === 1 ? 700 : 500));
  assert.equal([...d.store('history-days').keys()].filter(k => k.endsWith('|next')).length, 0);
});

test('1日の途中の部品で切れても、読み終えた部品は取り直さない', async () => {
  for (const known of [false, true]) {
    const g = google(), d = device(); let held = null, m;
    g.set(day(0), [row(day(0), 1)]);
    if (known) { m = g.manifest(); held = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep)); }
    g.set(day(0), Array.from({length: 20}, (_, i) => row(day(0), i + 1, 300)));
    m = g.manifest(1); assert.equal(m.parts.length, 20); g.fail = 3; g.asked.length = 0;
    await assert.rejects(d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep, held)), /打ち切り/);
    g.fail = null; g.asked.length = 0;
    const result = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep, held));
    assert.equal(g.asked.length, 4);
    assert.deepEqual(result.days.get(day(0)).value.map(r => r.rack), Array.from({length: 20}, (_, i) => i + 1), '並びは一覧の順');
  }
});

test('一覧から外れた古い日は残し、壊れていれば止めて保存データを変えない', async () => {
  const g = google(), d = device(), id = `${URL_A}|meruhen|${day(0)}`;
  g.set(day(0), [row(day(0), 1)]); g.set(day(1), [row(day(1), 1)]);
  let m = g.manifest(); await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep));
  g.drop(day(0)); m = g.manifest();
  assert.deepEqual([...(await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep))).days.keys()], [day(0), day(1)]);
  const good = structuredClone(d.store('history-days').get(id));
  g.set(day(1), [row(day(1), 1, 777)]); m = g.manifest();
  for (const [broken, message] of [[{parts: Object.fromEntries(Object.keys(good.parts).map(h => [h, '[]']))}, /過去の履歴が破損/], [undefined, /端末で欠損/]]) {
    if (broken) d.store('history-days').set(id, broken); else d.store('history-days').delete(id);
    const before = sorted(d.visible());
    await assert.rejects(d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep)), message);
    assert.deepEqual(sorted(d.visible()), before);
    await assert.rejects(d.use(() => loadViewerDays(URL_A, 'meruhen', keep)), broken ? /破損/ : /一部がありません/);
  }
});

test('壊れた通信・版の違う返事は保存しない。更新の途中で版が変わったら、一覧を取り直して読む', async () => {
  const g = google(), d = device();
  g.set(day(0), [row(day(0), 1)]);
  const first = g.manifest(); await d.use(() => syncViewerDays(URL_A, 'meruhen', first, g.read(first), keep));
  g.set(day(0), [row(day(0), 1, 999)]);
  const m = g.manifest(), before = sorted(d.visible()), good = g.read(m);
  const change = edit => async href => { const r = await good(href); edit(r); return r; };
  for (const [edit, message] of [[r => { r.parts[0].text = '[]'; }, /一致しません/], [r => { r.revision = 'x'; }, /閲覧用が更新されました/], [r => { r.parts = []; }, /閲覧用が更新されました/]]) {
    await assert.rejects(d.use(() => syncViewerDays(URL_A, 'meruhen', m, change(edit), keep)), message);
    assert.deepEqual(sorted(d.visible()), before);
  }
  let checks = 0; g.set(day(0), [row(day(0), 1, 777)]); const latest = g.manifest();
  const getJson = async href => {
    const q = new URL(href).searchParams;
    if (q.has('check')) return {format: 'drive-check', version: 'x', parts: checks++ ? latest : m};
    return q.get('revision') === latest.revision ? g.read(latest)(href) : {error: '版が変わりました'};
  };
  const result = await d.use(() => fetchViewerDocument(URL_A, 'meruhen', getJson, undefined, parts => syncViewerDays(URL_A, 'meruhen', parts, getJson, keep)));
  assert.equal(result.days.get(day(0)).value[0].games, 777); assert.equal(checks, 2);
});

test('別のタブが先に保存していたら、混ぜずに読み直す・古い一覧で巻き戻さない', async () => {
  const g = google(), d = device();
  for (let i = 0; i < 20; i++) g.set(day(i), [row(day(i), 1)]);
  const m0 = g.manifest(), held = await d.use(() => syncViewerDays(URL_A, 'meruhen', m0, g.read(m0), keep));
  g.set(day(5), [row(day(5), 1, 200)]); const older = g.manifest();
  g.set(day(5), [row(day(5), 1, 300)]); g.set(day(6), [row(day(6), 1, 300)]); const newer = g.manifest();
  // こちらが部品を取っている間に、別のタブがもっと新しい一覧で保存を終える。
  const slow = async href => { const r = await g.read(older)(href); await syncViewerDays(URL_A, 'meruhen', newer, g.read(newer), keep); return r; };
  await assert.rejects(d.use(() => syncViewerDays(URL_A, 'meruhen', older, slow, keep, held)), /新しい履歴が保存されています/);
  const shown = await d.use(() => loadViewerDays(URL_A, 'meruhen', keep, held));
  assert.deepEqual([shown.days.get(day(5)).value[0].games, shown.days.get(day(6)).value[0].games], [300, 300], '新しい方が残る');
  // 端末の版が変わっているので、画面に出していた分（held）は使わず、端末から読み直す。
  const again = await d.use(() => syncViewerDays(URL_A, 'meruhen', newer, g.read(newer), keep, held));
  assert.equal(again.days.get(day(6)).value[0].games, 300);
  await assert.rejects(d.use(() => syncViewerDays(URL_A, 'meruhen', older, g.read(older), keep)), /新しい履歴が保存されています/, '古い一覧では巻き戻さない');
  // 初めて読む2つのタブが重なっても、あとから終わる方は読み直しになり、内容は壊れない。
  const e = device(), both = await e.use(() => Promise.allSettled([1, 2].map(() => fetchViewerDocument(URL_A, 'meruhen',
    async href => new URL(href).searchParams.has('check') ? {format: 'drive-check', version: 'x', parts: newer} : g.read(newer)(href), undefined,
    parts => syncViewerDays(URL_A, 'meruhen', parts, g.read(parts), keep)))));
  assert.deepEqual(both.map(r => r.status), ['fulfilled', 'fulfilled']);
  assert.equal(whole(await e.use(() => loadViewerDays(URL_A, 'meruhen', keep))).records.length, 20);
});

test('読んでいる間に別のタブが書き換えたら、新旧の日が混ざった内容を返さない', async () => {
  const g = google(), d = device();
  for (let i = 0; i < 240; i++) g.set(day(i), [row(day(i), 1)]);
  let m = g.manifest(); const held = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep));
  g.set(day(0), [row(day(0), 1, 900)]); g.set(day(239), [row(day(239), 1, 900)]); m = g.manifest();
  // はじめの日を読んだところで、別のタブが1日目と最後の日を書き換えて保存を終える。
  let writing = null; const seen = [];
  await assert.rejects(d.use(() => loadViewerDays(URL_A, 'meruhen', (x, rows) => { writing ??= syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep, held); seen.push(rows[0].games); return rows; })), /履歴が更新されました/);
  await writing;
  assert.deepEqual([seen[0], seen.at(-1)], [100, 900], '読んだ内容は混ざっていた（だから返さない）');
  const after = await d.use(() => loadViewerDays(URL_A, 'meruhen', keep));
  assert.deepEqual([after.days.get(day(0)).value[0].games, after.days.get(day(239)).value[0].games], [900, 900]);
});

test('端末に保存できないときは、前の版の読みかけを消してもう1回だけ試し、だめなら知らせて前の内容を残す', async () => {
  const g = google(), d = device();
  for (let i = 0; i < 20; i++) g.set(day(i), [row(day(i), 1)]);
  let m = g.manifest(); await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep));
  for (let i = 0; i < 20; i++) g.set(day(i), [row(day(i), 1, 800)]);
  m = g.manifest(); const before = sorted(d.visible());
  d.hooks.put = store => { if (store === 'history-days') throw new Error('容量不足'); };
  await assert.rejects(d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep)), /端末に保存できませんでした。前の保存データは保持/);
  assert.deepEqual(sorted(d.visible()), before);
  let once = 1; d.hooks.put = store => { if (store === 'history-days' && once-- > 0) throw new Error('容量不足'); };
  await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep));
  assert.ok([...(await d.use(() => loadViewerDays(URL_A, 'meruhen', keep))).days.values()].every(x => x.value[0].games === 800));
  // 保存先が無い環境でも、理由の分かる知らせで止まる。
  globalThis.indexedDB = undefined;
  await assert.rejects(syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep), /端末に保存できませんでした/);
  assert.equal(await loadViewerDays(URL_A, 'meruhen', keep), null);
});

test('開いたままの接続が途中で切れても、開き直して続ける（iPhoneでほかのアプリへ移ったときなど）', async () => {
  const g = google(), d = device();
  for (let i = 0; i < 40; i++) g.set(day(i), [row(day(i), 1)]);
  let m = g.manifest(), count = 0, broken = new Set(); await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep));
  // 3回目の取引ごとに、そのとき使っている接続が切れる（以後その接続は使えない）。
  d.hooks.lost = id => { if (++count % 3 === 0) broken.add(id); return broken.has(id); };
  assert.equal((await d.use(() => loadViewerDays(URL_A, 'meruhen', keep))).days.size, 40);
  assert.ok(broken.size >= 2, `読む間に${broken.size}回切れた`);
  for (let i = 0; i < 40; i++) g.set(day(i), [row(day(i), 1, 600)]);
  m = g.manifest();
  const result = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep));
  assert.ok([...result.days.values()].every(x => x.value[0].games === 600));
  // 開き直しても読めないままなら、今までと同じ知らせで止まり、保存した内容は変わらない。
  d.hooks.lost = () => true; const before = sorted(d.visible());
  await assert.rejects(d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep)), /端末から読み出せませんでした。保存データは変更していません/);
  assert.deepEqual(sorted(d.visible()), before);
});

test('全文で保存した端末・旧形式（snapshots）の端末からも引き継げる', async () => {
  const g = google(), d = device();
  await d.use(() => rememberViewerHistory(URL_A, 'meruhen', {format: 'database-backup', records: [row('2025-01-01', 1)]}));
  g.set(day(0), [row(day(0), 1)]); let m = g.manifest();
  const moved = await d.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep));
  assert.deepEqual([...moved.days.keys()], ['2025-01-01', day(0)]);
  const s = device(), text = JSON.stringify([row('2025-02-02', 1)]);
  await s.use(() => loadViewerDays(URL_A, 'meruhen', keep)); // 保存先を作る
  s.store('snapshots').set(`${URL_A}|meruhen`, {parts: {[sha(text)]: text}});
  const migrated = await s.use(() => syncViewerDays(URL_A, 'meruhen', m, g.read(m), keep));
  assert.deepEqual(migrated.records.map(r => r.day), ['2025-02-02', day(0)], '旧形式の移行だけは、今までの版（全文の形）で返す');
  assert.deepEqual([...(await s.use(() => loadViewerDays(URL_A, 'meruhen', keep))).days.keys()], ['2025-02-02', day(0)]);
});

test('読んでいる間に持つ行は8日ぶんまで（まとめて読む版は全日ぶんを持つ）', async () => {
  v8.setFlagsFromString('--expose-gc'); const gc = vm.runInNewContext('gc');
  const DAYS = 80, g = google(), fill = games => { for (let i = 0; i < DAYS; i++) g.set(day(i), [row(day(i), 1, games)]); return g.manifest(); };
  // 解析した行に弱い印を付け、端末の1日を読むたび・通信のたびに掃除して、まだ持たれている日数の最大を数える。
  const parse = JSON.parse; let alive = [], most = 0;
  const sweep = () => { gc(); most = Math.max(most, alive.filter(w => w.deref()).length); };
  const held = async work => {
    alive = []; most = 0;
    JSON.parse = (...args) => { const value = parse(...args); if (Array.isArray(value) && value[0]?.day) alive.push(new WeakRef(value[0])); return value; };
    try { await work(); } finally { JSON.parse = parse; }
    return most;
  };
  const read = m => async href => { await new Promise(r => setImmediate(r)); sweep(); return g.read(m)(href); };
  const old = device(), now = device(), size = (d, rows) => rows.length;
  for (const d of [old, now]) d.hooks.get = store => { if (store === 'history-days') sweep(); };
  const both = async (label, before, after) => {
    const x = await held(() => old.use(before)), y = await held(() => now.use(after));
    assert.ok(y <= 8, `${label}：同時に持つのは${y}日`); assert.ok(x > DAYS / 2, `${label}：まとめて読む版は${x}日（この試験が違いを見分けられること）`);
  };
  const first = fill(100), second = fill(200);
  await both('初めて読む端末', () => fetchViewerParts(URL_A, 'meruhen', first, read(first)), () => syncViewerDays(URL_A, 'meruhen', first, read(first), size));
  await both('開くとき', () => readViewerHistory(URL_A, 'meruhen'), () => loadViewerDays(URL_A, 'meruhen', size));
  await both('全日が変わる更新', () => fetchViewerParts(URL_A, 'meruhen', second, read(second)), () => syncViewerDays(URL_A, 'meruhen', second, read(second), size));
});
