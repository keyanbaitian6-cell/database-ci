import test from 'node:test';
import assert from 'node:assert/strict';
import { readBinaryPlist, readWebArchive } from '../web/pscube/archive.mjs';
import { emptyData, validateData, mergeData, progress, siteUrl, isExcludedMachine, cleanEventName, dateEventNames, partitionSharedDateEvents } from '../web/pscube/data.mjs';
import {netMedalsOfProbe, applyGraphProbe} from '../web/pscube/graph_probe.mjs';
import {readPscubeFiles, createPscubeBridge} from '../web/pscube/viewer_bridge.mjs';

const base = 'https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c1/cgi-bin/';
const machine = { store: 'c1', rate: '20', machine: '試験機種', expected_count: 2, url: `${base}nc-v05-011.php?cd_ps=2&bai=20` };
const graph = { kind: 'daily', zero_y: 10, points: [[0, 10], [10, 2]] };
const record = { ...machine, rack: 1, day: '2026-10-01', bb: 3, rb: 1, at_art: 0, games: 600, my: 120,
  observed_at: '2026-10-01T10:00:00+09:00', detail_url: `${base}nc-v06-001.php?cd_dai=1#20261001`, graph };
const data = (patch = {}, machinePatch = {}) => ({ ...emptyData(), machines: [{ ...machine, ...machinePatch }], records: [{ ...record, ...patch }] });

test('手動ファイルは全文textを使わず、グラフ・MY・数値を保持して読む', async () => {
  const file = new File([JSON.stringify(data())], 'fixture.json', {type:'application/json'});
  file.text = () => { throw new Error('ファイル全体を文字列にしない'); };
  const result = JSON.parse(await readPscubeFiles([file], emptyData()));
  assert.equal(result.records[0].games, record.games);
  assert.equal(result.records[0].my, record.my);
  assert.deepEqual(result.records[0].graph, graph);
});

test('MY and source identity survive round trip without max_hold conversion', () => {
  const saved = validateData(JSON.parse(JSON.stringify(data())));
  assert.equal(saved.records[0].my, 120); assert.equal(saved.records[0].max_hold, undefined);
  assert.deepEqual(validateData(saved), saved);
});
test('source graph gives signed daily net medals and keeps MY independent', () => {
  const probe = {rack:1, day:'20261001', graph:{datas:{
    g:[{YMD_biz:20261001, xField:'out-1', yField:'value-1'}],
    p:[{'out-1':0,'value-1':7092},{'out-1':25,'value-1':21210}],
  }}};
  assert.equal(netMedalsOfProbe(probe).get('2026-10-01'), 14118);
  assert.equal(netMedalsOfProbe({...probe,rack:'1'}).get('2026-10-01'), 14118);
  const updated = applyGraphProbe(data(), probe);
  assert.equal(applyGraphProbe(data(), {...probe,rack:'1'}).records[0].net_medals, 14118);
  assert.equal(updated.records[0].net_medals, 14118);
  assert.equal(updated.records[0].my, 120);
  assert.equal(mergeData(updated, data()).records[0].net_medals, 14118);
  assert.equal(mergeData(updated, data({games:700})).records[0].net_medals, undefined,
    'newer changed site numbers require a fresh graph measurement');
  assert.equal(validateData(JSON.parse(JSON.stringify(updated))).records[0].net_medals, 14118);
  for (const bad of [
    {...probe, graph:{datas:{...probe.graph.datas,g:[{...probe.graph.datas.g[0],YMD_biz:20261002}]}}},
    {...probe, graph:{datas:{...probe.graph.datas,p:[{'out-1':0,'value-1':0}]}}},
    {...probe, graph:{...probe.graph,anjYUnit:-1}},
  ]) assert.throws(() => netMedalsOfProbe(bad));
  assert.throws(() => validateData(data({net_medals:1.5})));
});
test('新台の空の過去系列はその日だけ未取得にし、有効な2日分の差枚を返す', () => {
  const probe = {rack:1, day:'20261002', graph:{datas:{
    g:[
      {YMD_biz:20261002, xField:'out-1', yField:'value-1'},
      {YMD_biz:20261001, xField:'out-2', yField:'value-2'},
      {YMD_biz:20260930, xField:'out-3', yField:'value-3'},
    ],
    p:[{'out-1':0,'value-1':0},{'out-1':10,'value-1':200},
       {'out-2':0,'value-2':200},{'out-2':10,'value-2':150}],
  }}};
  const reasons = new Map();
  assert.deepEqual([...netMedalsOfProbe(probe, {reasons})], [['2026-10-02',200],['2026-10-01',-50]]);
  assert.equal(reasons.get('2026-09-30'), 'empty');
  // 片側だけ欠けた1点は空と区別し、その日だけ未取得。0で埋めない。
  const partial = structuredClone(probe);
  partial.graph.datas.p.push({'out-3':0,'value-3':null});
  const partialReasons = new Map();
  assert.deepEqual([...netMedalsOfProbe(partial, {reasons:partialReasons})], [['2026-10-02',200],['2026-10-01',-50]]);
  assert.equal(partialReasons.get('2026-09-30'), 'short_series');
  // 日付の重複など、系列との対応が曖昧な応答は全体を拒否する。
  const duplicate = structuredClone(probe);
  duplicate.graph.datas.g.push({YMD_biz:20260930,xField:'out-4',yField:'value-4'});
  assert.throws(() => netMedalsOfProbe(duplicate), /日付・系列が不正/);
  // 選択日が空なら手動貼り付けでは拒否し、取り込みでは過去日だけ返す。
  const selectedEmpty = structuredClone(probe);
  selectedEmpty.graph.datas.p = selectedEmpty.graph.datas.p.filter(p => !Object.hasOwn(p,'out-1'));
  assert.throws(() => netMedalsOfProbe(selectedEmpty), /選択日のグラフがありません/);
  assert.deepEqual([...netMedalsOfProbe(selectedEmpty, {requireSelected:false})], [['2026-10-01',-50]]);
});

test('negative day values stay negative; ambiguous rack and missing selected day are rejected', () => {
  const probe={rack:1,day:'20261001',graph:{datas:{
    g:[{YMD_biz:20261001,xField:'out-1',yField:'value-1'}],
    p:[{'out-1':0,'value-1':6000},{'out-1':20,'value-1':5000}],
  },anjYUnit:2}};
  assert.equal(applyGraphProbe(data(),probe).records[0].net_medals,-2000);
  const ambiguous=mergeData(data(),data({rate:'5'},{rate:'5',url:`${base}nc-v05-011.php?cd_ps=2&bai=5`}));
  assert.throws(()=>applyGraphProbe(ambiguous,probe),/複数店舗/);
  assert.throws(()=>applyGraphProbe(data(),{...probe,day:'20261002'}),/選択日のグラフ/);
});
test('missing counts, bad date, mismatched rack, shop and graph fail closed', () => {
  for (const patch of [{ my: null }, { day: '2026-02-30' }, { rack: 2 }, { store: 'c2' },
    { graph: { ...graph, points: [[2, 3], [1, 4]] } }, { observed_at: 'invalid' }]) {
    assert.throws(() => validateData(data(patch)));
  }
  assert.throws(() => siteUrl('javascript:alert(1)'));
  assert.throws(() => siteUrl('https://www.pscube.jp.evil.example/'));
});
test('duplicate records and unsupported backup versions are rejected', () => {
  const d = data(); d.records.push(d.records[0]); assert.throws(() => validateData(d));
  assert.throws(() => validateData({ ...data(), version: 2 }));
});
test('older input cannot replace newer numbers or detailed graph', () => {
  const old = data({ games: 500, observed_at: '2026-10-01T09:00:00+09:00' });
  assert.equal(mergeData(data(), old).records[0].games, 600);
  const sameOld = data({ graph: { ...graph, points: [[0, 10], [10, 9]] }, observed_at: '2026-10-01T09:00:00+09:00' });
  assert.deepEqual(mergeData(data(), sameOld).records[0].graph, graph);
});
test('unchanged numbers retain detailed graph; changed numbers require recapture', () => {
  const overview = data({ graph: { ...graph, kind: 'overview' }, observed_at: '2026-10-01T11:00:00+09:00' });
  assert.equal(mergeData(data(), overview).records[0].graph.kind, 'daily');
  const changed = data({ games: 700, graph: { ...graph, kind: 'overview' }, observed_at: '2026-10-01T11:00:00+09:00' });
  const merged = mergeData(data(), changed);
  assert.equal(progress(merged, machine, record.day).pending.length, 1);
});
test('partial lists never appear complete; racks without any hit need no seven-day page (2026-10-01 user rule)', () => {
  const d = validateData(data({ bb: 0, rb: 0, at_art: 0, graph: null }));
  assert.equal(progress(d, machine, record.day).complete, false);
  assert.equal(progress(d, machine, record.day).pending.length, 0, '当たりが1回もない台は台別7日分を待たない');
  const at = validateData(data({ bb: 0, rb: 0, at_art: 2, graph: null }));
  assert.equal(progress(at, machine, record.day).pending.length, 1, 'AT/ARTがあれば取る対象');
});
test('reimport is idempotent; category and other days are preserved', () => {
  const first = validateData(data({}, { machine_type: 'normal' }));
  const next = data({ day: '2026-09-30', detail_url: `${base}nc-v06-001.php?cd_dai=1#20260930` }, { expected_count: null });
  const merged = mergeData(first, next);
  assert.equal(merged.records.length, 2); assert.equal(merged.machines[0].expected_count, 2);
  assert.equal(merged.machines[0].machine_type, 'normal');
  assert.deepEqual(mergeData(merged, next), merged);
});
test('different rates cannot merge the same rack into one record', () => {
  const low = data({ rate: '5' }, { rate: '5', url: `${base}nc-v05-011.php?cd_ps=2&bai=5` });
  assert.equal(mergeData(data(), low).records.length, 2);
});
test('binary Safari archive reads Japanese HTML and rejects broken offsets', () => {
  // Synthetic plist generated with Python plistlib; no real site/authentication data.
  const fixture = Buffer.from('62706c6973743030d101025f100f5765624d61696e5265736f75726365d4030405060708090a5f100f5765625265736f75726365446174615f10135765625265736f757263654d494d45547970655f101b5765625265736f7572636554657874456e636f64696e674e616d655e5765625265736f7572636555524c4f10223c68746d6c3e3c7469746c653ee8a9a6e9a8933c2f7469746c653e3c2f68746d6c3e59746578742f68746d6c555554462d385f105268747470733a2f2f7777772e7073637562652e6a702f646564616d616a796f686f2d502d746f776e444d4d70616368692f63312f6367692d62696e2f6e632d7630332d3030312e7068703f63645f70733d320008000b001d00260038004e006c007b00a000aa00b00000000000000201000000000000000b00000000000000000000000000000105', 'hex');
  assert.match(readWebArchive(fixture).html, /試験/);
  const corrupt = Buffer.from(fixture); corrupt.fill(255, corrupt.length - 8);
  assert.throws(() => readBinaryPlist(corrupt));
  assert.throws(() => readBinaryPlist(fixture.subarray(0, 40)));
});

test('Okidoki machines (full- or half-width, either spelling) are excluded like Meruhen', () => {
  for (const name of ['沖ドキ!DUO', '沖ﾄﾞｷ!GOLD-30', 'オキドキ', 'ｵｷﾄﾞｷ!']) assert.equal(isExcludedMachine(name), true, name);
  assert.equal(isExcludedMachine('ﾏｲｼﾞｬｸﾞﾗｰV'), false);
});

const mark = (enabled = true, updated_at = '2026-10-02T00:00:00Z', patch = {}) =>
  ({store:'c1',rate:'20',day:'2026-10-01',enabled,updated_at,...patch});
const named = (name = '周年', updated_at = '2026-10-02T00:00:00Z', patch = {}) =>
  ({store:'c1',rate:'20',day:'2026-10-01',name,updated_at,...patch});
test('date events: free names, validated scope and dates; old suffix marks become 末尾イベ', () => {
  assert.equal(validateData(data()).date_events, undefined);
  assert.deepEqual(validateData({...data(),date_events:[named(' 周年 ')]}).date_events, [named('周年')]);
  assert.deepEqual(validateData({...data(),date_events:[named('')]}).date_events, [named(null)], '空はイベントなし');
  // 以前の末尾イベの印は「末尾イベ」という名前（外した印はイベントなし）に読み替える。
  assert.deepEqual(validateData({...data(),suffix_events:[mark()]}).date_events, [named('末尾イベ')]);
  assert.deepEqual(validateData({...data(),suffix_events:[mark(false)]}).date_events, [named(null)]);
  assert.equal(validateData({...data(),suffix_events:[mark()]}).suffix_events, undefined, '書き出しは新しい形だけ');
  // 同じ日に古い印と新しいイベント名があれば、更新時刻が新しい方。
  assert.deepEqual(validateData({...data(),suffix_events:[mark(true,'2026-10-05T00:00:00Z')],
    date_events:[named('周年','2026-10-04T00:00:00Z')]}).date_events, [named('末尾イベ','2026-10-05T00:00:00Z')]);
  for (const bad of [{day:'2026-02-30'}, {rate:20}, {store:'nagamachiminami'},
    {name:'x'.repeat(61)}, {name:'a\nb'}, {name:3}, {updated_at:'bad'}, {updated_at:'2026-10-02'}]) {
    assert.throws(() => validateData({...data(),date_events:[{...named(),...bad}]}), JSON.stringify(bad));
  }
  assert.throws(() => validateData({...data(),suffix_events:[mark('true')]}));
  assert.throws(() => validateData({...data(),date_events:{}}));
  assert.throws(() => validateData({...data(),date_events:[named(),named('別')]}));
  assert.equal(cleanEventName('  末尾イベ '), '末尾イベ');
  assert.equal(cleanEventName(' '), null);
  // 文字数は PC（Python の len）と同じく1字ずつ（2026-11-22、Codexの点検 #12）。59字＋🌈は60字で通り、61字は止める。
  assert.equal(cleanEventName('漢'.repeat(59) + '🌈'), '漢'.repeat(59) + '🌈');
  assert.throws(() => cleanEventName('漢'.repeat(60) + '🌈'), /1〜60文字/);
});
test('imports without events keep them; a newer removal survives an older named backup', () => {
  const event = {...data(),date_events:[named()]};
  assert.deepEqual(mergeData(event,data()).date_events,[named()]);
  const removed = {...data(),date_events:[named(null,'2026-10-03T00:00:00Z')]};
  assert.deepEqual(mergeData(removed,event).date_events,removed.date_events);
  assert.deepEqual(mergeData(event,removed).date_events,removed.date_events);
  const renamed = {...data(),date_events:[named('末尾イベ','2026-10-04T00:00:00Z')]};
  assert.deepEqual(mergeData(removed,renamed).date_events,renamed.date_events);
  assert.deepEqual(mergeData(removed,removed),validateData(removed));
  // 同じミリ秒内の小数秒6桁比較：.123900Zの削除は.123100Zの旧名で復活せず、時差表記違いの同一時刻は後着が勝つ。
  const usRemoved = {...data(),date_events:[named(null,'2026-11-26T00:00:00.123900Z')]};
  const usOld = {...data(),date_events:[named('旧名','2026-11-26T00:00:00.123100Z')]};
  assert.deepEqual(mergeData(usRemoved,usOld).date_events,usRemoved.date_events);
  assert.deepEqual(mergeData(usOld,usRemoved).date_events,usRemoved.date_events);
  const utcTie = {...data(),date_events:[named('UTC側','2026-11-26T03:00:00.123456Z')]};
  const jstTie = {...data(),date_events:[named('JST側','2026-11-26T12:00:00.123456+09:00')]};
  assert.deepEqual(mergeData(utcTie,jstTie).date_events,jstTie.date_events);
  assert.deepEqual(mergeData(jstTie,utcTie).date_events,utcTie.date_events);
  // 古い末尾イベの印のバックアップを読んでも、新しく付けた名前は戻らない。
  assert.deepEqual(mergeData(renamed,{...data(),suffix_events:[mark()]}).date_events,renamed.date_events);
});
test('date events are per store, rate and day; the pull-down lists used names newest first', () => {
  const events=[named('周年'),named('周年','2026-10-02T00:00:00Z',{rate:'5'}),named('末尾イベ','2026-10-03T00:00:00Z',{store:'c2'}),
    named(null,'2026-10-04T00:00:00Z',{day:'2026-09-30'}),named('旧イベ','2026-09-01T00:00:00Z',{day:'2026-09-29'})];
  const merged=mergeData({...data(),date_events:events},data());
  assert.equal(merged.date_events.length,5);
  assert.deepEqual(merged.records,validateData(data()).records);
  assert.deepEqual(merged.machines,validateData(data()).machines);
  assert.deepEqual(dateEventNames(merged.date_events),['末尾イベ','周年','旧イベ']);
});

test('アナスロの補完の推定差枚は読み取り・同期スクリプトで落とさず、同じページの補完に後から移す（2026-11-06）', () => {
  const ext = {store: 'c1', rate: '20', machine: '試験機種', url: null, expected_count: null, source_site: 'anaslo'};
  const anaslo = (extra = {}) => ({store: 'c1', rate: '20', machine: '試験機種', rack: 1, day: '2026-11-04', bb: 3, rb: 1, at_art: 0,
    games: 600, my: null, detail_url: null, observed_at: null, graph: null, net_medals: null, source_site: 'anaslo',
    source_url: 'https://ana-slo.com/2026-11-04-p-stationii-data/', source_sha256: 'a'.repeat(64), source_machine: '試験機種',
    source_probabilities: {}, source_graph: null, ...extra});
  const doc = rec => ({...emptyData(), machines: [ext], records: [rec]});
  const e = {value: -400, sure: false, method: 'anaslo-graph-v1'};
  assert.deepEqual(validateData(doc(anaslo({net_estimate: e}))).records[0].net_estimate, e);
  assert.equal('net_estimate' in validateData(doc(anaslo())).records[0], false);
  assert.throws(() => validateData(doc(anaslo({net_estimate: {...e, value: 1.5}}))), /推定差枚/);
  assert.throws(() => validateData({...emptyData(), machines: [machine], records: [{...record, net_estimate: e}]}), /推定差枚/,
    'P’s CUBEの実データには付けない');
  const merged = mergeData(doc(anaslo()), doc(anaslo({net_estimate: e, games: 999})));
  assert.deepEqual(merged.records[0].net_estimate, e);
  assert.equal(merged.records[0].games, 600, '数値・出典は先にある方のまま');
  const other = mergeData(doc(anaslo()), doc(anaslo({net_estimate: e, source_sha256: 'b'.repeat(64)})));
  assert.equal('net_estimate' in other.records[0], false, '別のページの推定は移さない');
});

test('機種タイプ変更は単一readwrite取引で対象機種だけ更新し、別タブ追加分を保持する（未指定戻し・Drive置換削除も維持）', async () => {
  // 2026-12-13 点検②：history_days 付きデータの機種タイプ変更で同日の2台目が消えないことを模擬IndexedDBで検証。
  const store = new Map();
  const txModes = [];
  let onBeforeReadWrite = null;
  const mockIdb = {
    open() {
      const req = {};
      queueMicrotask(() => {
        req.result = {
          createObjectStore() {},
          close() {},
          transaction(_name, mode = 'readonly') {
            txModes.push(mode);
            if (mode === 'readwrite' && onBeforeReadWrite) {
              const hook = onBeforeReadWrite;
              onBeforeReadWrite = null;
              hook();
            }
            let pending = 0, aborted = false;
            const tx = {
              error: null,
              abort() {
                aborted = true;
                queueMicrotask(() => tx.onabort?.());
              },
              objectStore() {
                const finish = () => {
                  pending--;
                  if (pending === 0 && !aborted) queueMicrotask(() => tx.oncomplete?.());
                };
                return {
                  get(key) {
                    pending++;
                    const r = {readyState: 'pending', result: undefined};
                    queueMicrotask(() => {
                      if (aborted) return;
                      r.readyState = 'done';
                      const v = store.get(key);
                      r.result = v === undefined ? undefined : structuredClone(v);
                      r.onsuccess?.();
                      finish();
                    });
                    return r;
                  },
                  put(value, key) {
                    pending++;
                    queueMicrotask(() => {
                      if (aborted) return;
                      store.set(key, structuredClone(value));
                      finish();
                    });
                  },
                };
              },
            };
            return tx;
          },
        };
        req.onsuccess?.();
      });
      return req;
    },
  };
  const prevIdb = globalThis.indexedDB;
  globalThis.indexedDB = mockIdb;
  try {
    const rack2 = {
      ...record, rack: 2, games: 1200, my: 400,
      detail_url: `${base}nc-v06-001.php?cd_dai=2#20261001`,
    };
    const oneRack = validateData({...data(), history_days: ['2026-10-01']});
    const twoRacks = validateData({
      ...emptyData(),
      machines: [machine],
      records: [record, rack2],
      history_days: ['2026-10-01'],
    });
    store.set('data', oneRack);
    store.set('meta', {file: 'Googleドライブ（自動）', exported_at: '2026-10-01T12:00:00+09:00'});

    const bridge = createPscubeBridge();
    // 編集画面を開いたあとに別タブが2台目を保存し、readwrite取引開始時点で2台になっている状況を再現。
    onBeforeReadWrite = () => { store.set('data', twoRacks); };
    txModes.length = 0;
    const savedText = await bridge.setPscubeType('pscube:c1:20', '試験機種', 'normal');
    assert.deepEqual(txModes, ['readwrite'], '1回のreadwrite取引だけで完結する');
    const returned = JSON.parse(savedText);
    assert.deepEqual(returned.records.map(r => r.rack).sort((a, b) => a - b), [1, 2], '返却本文に2台目が残る');
    assert.equal(returned.machines[0].machine_type, 'normal');
    const reloaded = JSON.parse(await bridge.load());
    assert.deepEqual(reloaded.records.map(r => r.rack).sort((a, b) => a - b), [1, 2], '再読み込み後も2台一致');
    assert.equal(reloaded.machines[0].machine_type, 'normal');

    // タイプを未指定（null）に戻しても2台とも残る。
    const cleared = JSON.parse(await bridge.setPscubeType('pscube:c1:20', '試験機種', null));
    assert.equal(cleared.machines[0].machine_type, null);
    assert.deepEqual(cleared.records.map(r => r.rack).sort((a, b) => a - b), [1, 2]);
    assert.equal(JSON.parse(await bridge.load()).machines[0].machine_type, null);

    // 対照：Drive が明示的に history_days を指定して1台目を残し2台目を削除した置換は引き続き反映される。
    await bridge.save(JSON.stringify(oneRack));
    const afterDriveDelete = JSON.parse(await bridge.load());
    assert.deepEqual(afterDriveDelete.records.map(r => r.rack), [1], 'Drive明示の置換日削除は維持される');
  } finally {
    globalThis.indexedDB = prevIdb;
  }
});

test('共有イベントの受理条件統一と既存不整合の通知：1件の不整合で正常イベント一式を落とさない（点検12）', async () => {
  // 1) partitionSharedDateEvents：実在日・+0900→+09:00正規化・店舗コード・削除nullの判定。
  const goodNormal = {store: 'c740601', rate: '20', day: '2026-02-28', name: '周年', updated_at: '2026-02-27T12:00:00+09:00'};
  const goodCompact = {store: 'c740601', rate: '20', day: '2026-03-01', name: '短縮時差', updated_at: '2026-02-27T12:00:00+0900'};
  const goodNull = {store: 'c740601', rate: '20', day: '2024-02-29', name: null, updated_at: '2026-02-27T12:00:00Z'};
  const badItems = [
    {store: 'c740601', rate: '20', day: '2026-02-30', name: '非実在日', updated_at: '2026-02-27T12:00:00+09:00'},
    {store: 'c740601', rate: '20', day: '2026-02-28', name: '非実在日時', updated_at: '2026-02-30T12:00:00+09:00'},
    {store: 'c740601', rate: '20', day: '2026-02-28', name: '時差なし', updated_at: '2026-02-27T12:00:00'},
    {store: 'nagamachiminami', rate: '20', day: '2026-02-28', name: '店舗不正', updated_at: '2026-02-27T12:00:00+09:00'},
    {store: 'c740601', rate: '20', day: '2026-02-28', name: '', updated_at: '2026-02-27T12:00:00+09:00'},
    {store: 'c740601', rate: '20', day: '2026-02-28', updated_at: '2026-02-27T12:00:00+09:00'},
  ];
  const part = partitionSharedDateEvents([goodNormal, goodCompact, goodNull, ...badItems]);
  assert.equal(part.invalid.length, badItems.length);
  assert.deepEqual(part.events.map(e => [e.day, e.name, e.updated_at]), [
    ['2026-02-28', '周年', '2026-02-27T12:00:00+09:00'],
    ['2026-03-01', '短縮時差', '2026-02-27T12:00:00+09:00'],
    ['2024-02-29', null, '2026-02-27T12:00:00Z'],
  ]);
  // validateData でも +0900 は +09:00 に正規化され、name 欠損・非実在日時は拒否される。
  const normalizedDoc = validateData({...data(), date_events: [
    {store: 'c1', rate: '20', day: '2026-02-28', name: '短縮', updated_at: '2026-02-27T12:00:00+0900'},
  ]});
  assert.equal(normalizedDoc.date_events[0].updated_at, '2026-02-27T12:00:00+09:00');
  assert.throws(() => validateData({...data(), date_events: [
    {store: 'c1', rate: '20', day: '2026-02-28', updated_at: '2026-02-27T12:00:00+09:00'},
  ]}), /イベント名/);
  assert.throws(() => validateData({...data(), date_events: [
    {store: 'c1', rate: '20', day: '2026-02-28', name: '非実在日時', updated_at: '2026-02-30T12:00:00+09:00'},
  ]}));

  // 2) viewer_bridge.mergeShared：不整合1件が混ざっていても正常分は端末へ取り込まれ、不整合は通知される。
  const store = new Map();
  const mockIdb = {
    open() {
      const req = {};
      queueMicrotask(() => {
        req.result = {
          createObjectStore() {},
          close() {},
          transaction() {
            let pending = 0, aborted = false;
            const tx = {
              error: null,
              abort() { aborted = true; queueMicrotask(() => tx.onabort?.()); },
              objectStore() {
                const finish = () => { pending--; if (pending === 0 && !aborted) queueMicrotask(() => tx.oncomplete?.()); };
                return {
                  get(key) {
                    pending++;
                    const r = {readyState: 'pending', result: undefined};
                    queueMicrotask(() => {
                      if (aborted) return;
                      r.readyState = 'done';
                      const v = store.get(key);
                      r.result = v === undefined ? undefined : structuredClone(v);
                      r.onsuccess?.();
                      finish();
                    });
                    return r;
                  },
                  put(value, key) {
                    pending++;
                    queueMicrotask(() => {
                      if (aborted) return;
                      store.set(key, structuredClone(value));
                      finish();
                    });
                  },
                };
              },
            };
            return tx;
          },
        };
        req.onsuccess?.();
      });
      return req;
    },
  };
  const prevIdb = globalThis.indexedDB;
  const prevWarn = console.warn;
  const warns = [];
  console.warn = (...args) => warns.push(args.join(' '));
  globalThis.indexedDB = mockIdb;
  try {
    store.set('data', validateData(data()));
    store.set('meta', {file: 'P’s CUBE'});
    const bridge = createPscubeBridge();
    const mixed = JSON.stringify({
      format: 'database-events', version: 1, kind: 'pscube',
      events: [
        {store: 'c1', rate: '20', day: '2026-02-28', name: '正常イベ', updated_at: '2026-02-27T12:00:00+0900'},
        {store: 'c1', rate: '20', day: '2026-02-30', name: '既存不整合', updated_at: '2026-02-27T12:00:00+09:00'},
      ],
    });
    const mergedText = await bridge.mergeShared(mixed);
    assert.ok(mergedText, '不整合1件が混ざっていても正常イベントは取り込まれる');
    const parsed = JSON.parse(mergedText);
    assert.deepEqual(parsed.date_events, [
      {store: 'c1', rate: '20', day: '2026-02-28', name: '正常イベ', updated_at: '2026-02-27T12:00:00+09:00'},
    ]);
    assert.match(bridge.sharedEventsNotice(), /1件/);
    assert.match(bridge.sharedEventsNotice(), /2026-02-30/);
    assert.ok(warns.some(w => w.includes('2026-02-30')), 'console.warn でも通知される');

    // 不整合の無い共有ファイルを読めば通知は解除される。
    const cleanOnly = JSON.stringify({
      format: 'database-events', version: 1, kind: 'pscube',
      events: [
        {store: 'c1', rate: '20', day: '2026-02-28', name: '正常イベ', updated_at: '2026-02-27T12:00:00+09:00'},
      ],
    });
    assert.equal(await bridge.mergeShared(cleanOnly), null);
    assert.equal(bridge.sharedEventsNotice(), null);
  } finally {
    console.warn = prevWarn;
    globalThis.indexedDB = prevIdb;
  }
});
