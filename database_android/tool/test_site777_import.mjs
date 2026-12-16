import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {validateData,mergeData,site777Final} from '../web/pscube/data.mjs';
import {pscubeRecords,indexRecords,dayNet} from '../../share_viewer/data.mjs';
import {netCaptureLabel} from '../web/capture_health.mjs';
import {buildCloudScript} from './build_pscube_cloud_sync.mjs';

const fixture=()=>JSON.parse(readFileSync(new URL('../test/fixtures/site777_backup.json',import.meta.url),'utf8'));
const plain=value=>JSON.parse(JSON.stringify(value));

test('サイトセブンの未知ART・MY・差枚・出典が往復で保持される',()=>{
  const parsed=validateData(fixture());
  assert.equal(parsed.records[0].at_art,null);
  assert.equal(parsed.records[1].at_art,0);
  assert.equal(parsed.records[0].my,900);
  assert.equal(parsed.records[0].net_medals,null);
  assert.deepEqual(validateData(plain(parsed)),parsed);
  assert.equal(parsed.records[0].source_captured_at,fixture().records[0].source_captured_at);
  const missing=fixture();missing.records[1].my=null;
  assert.equal(validateData(missing).records[1].my,null);
  assert.equal(pscubeRecords(validateData(missing))[1].output,null);
});

test('共有カレンダーも差枚を0にせず、MYと出典を表示用データへ保持する',()=>{
  const result=pscubeRecords(validateData(fixture()));
  assert.equal(result.length,2);
  assert.equal(result[0].output,900);
  assert.equal(result[0].net,null);
  assert.equal(result[0].source_site,'site777');
  assert.equal(netCaptureLabel(fixture().records[0]),'出典に差枚なし');
});

test('既存の台・日は、別名でもサイトセブンで上書きしない',()=>{
  const stored=fixture();
  stored.records=[stored.records[0]];
  stored.records[0].games=1234;
  const incoming=fixture();
  incoming.machines[0].machine='別表記';
  incoming.records.forEach(r=>r.machine='別表記');
  const merged=mergeData(stored,incoming);
  assert.equal(merged.records.length,2);
  assert.equal(merged.records.find(r=>r.rack===101).games,1234);
});

test('P’s CUBEの本来の記録はサイトセブンより優先し、再復元でも戻らない',()=>{
  const old=fixture(),fresh=fixture();
  fresh.machines[0].url='https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c740601/cgi-bin/nc-v05-011.php?cd_ps=2&bai=20';
  delete fresh.machines[0].source_site;
  fresh.records=[{...fresh.records[0],source_site:undefined,at_art:0,my:123,games:100,
    detail_url:'https://www.pscube.jp/dedamajyoho-P-townDMMpachi/c740601/cgi-bin/nc-v06-001.php?cd_dai=101#20261106'}];
  const merged=mergeData(old,fresh);
  assert.equal(merged.records.find(r=>r.rack===101).my,123);
  assert.equal(mergeData(merged,old).records.find(r=>r.rack===101).my,123);
});

test('別店舗・別日・架空の差枚・型違い・重複項目を拒否する',()=>{
  for(const patch of [{source_day_label:'11/5'},{rate:'5'},{net_medals:0},{my:'900'},
    {source_url:fixture().records[0].source_url+'&dtdd=2'},
    {source_url:fixture().records[0].source_url.replace('04034001','1234')},
    {source_captured_at:'2026-12-01T00:00:00+09:00'}]){
    const value=fixture();Object.assign(value.records[0],patch);
    assert.throws(()=>validateData(value));
  }
});

test('読み取れない曲線は明示的な理由つきの不明を保持する',()=>{
  const value=fixture();
  value.records[0].graph=null;
  value.records[0].source_graph.error='curve_unknown';
  assert.equal(validateData(value).records[0].graph,null);
  delete value.records[0].source_graph.error;
  assert.throws(()=>validateData(value));
});

test('生成するGoogle同期スクリプトとブラウザの検証結果が同じになる',()=>{
  const context=vm.createContext({});
  vm.runInContext(buildCloudScript(),context,{timeout:5000});
  const result=context.validateData(fixture());
  assert.deepEqual(plain(result),plain(validateData(fixture())));
  const invalid=fixture();invalid.records[0].source_url+='&mdc=999';
  assert.throws(()=>context.validateData(invalid));
});

// グラフ画像の目盛りから読んだ推定差枚（PC site777_net.py、2026-11-07）。
const estimate=(value,sure=true)=>({value,sure,method:'site777-axis-pixels-v2'});
const legacyEstimate=(value,sure=true)=>({value,sure,method:'site777-axis-pixels-v1'});

test('サイトセブンの推定差枚を保持し、共有カレンダーでは推定（確かでなければ※）として数える',()=>{
  const value=fixture();
  value.records[0].net_estimate=estimate(-573);
  value.records[1].net_estimate=legacyEstimate(50,false);
  const parsed=validateData(value);
  assert.deepEqual(parsed.records[0].net_estimate,estimate(-573));
  assert.equal(parsed.records[0].net_medals,null);
  assert.deepEqual(validateData(plain(parsed)),parsed);
  const shown=pscubeRecords(parsed);
  assert.deepEqual([shown[0].net,shown[0].needsCheck,shown[0].estimated],[-573,false,true]);
  assert.deepEqual([shown[1].net,shown[1].needsCheck],[50,true]);
  assert.equal(shown[0].output,900,'MYはMYのまま');
  assert.equal(netCaptureLabel(parsed.records[0]),'出典に差枚なし（推定あり）');
  assert.equal(pscubeRecords(validateData(fixture()))[0].net,null,'推定の無い台は差枚なしのまま（MYを入れない）');
});

test('方式・出典の合わない推定差枚や旧方式の50枚単位でない値は拒否する',()=>{
  for(const bad of [{...estimate(-700),method:'anaslo-graph-v1'},legacyEstimate(-703),{value:-700,sure:true}]){
    const value=fixture();value.records[0].net_estimate=bad;
    assert.throws(()=>validateData(value),/推定差枚|サイトセブン/);
  }
  const anaslo={source_site:'anaslo',net_medals:null,net_estimate:estimate(-700)};
  assert.equal(pscubeRecords({format:'pscube-viewer',records:[{...fixture().records[0],...anaslo}]})[0].net,null);
});

test('同じ表・同じ画像から後で付けた推定差枚だけを保存済みの台へ移す',()=>{
  const legacy=fixture();
  legacy.records[0].net_estimate=legacyEstimate(-550);
  const later=fixture();
  later.records[0].net_estimate=estimate(-573);
  later.records[1].net_estimate=estimate(300);
  later.records[1].source_graph={...later.records[1].source_graph,image_sha256:'f'.repeat(64)};
  const merged=mergeData(validateData(legacy),validateData(later));
  const restored=mergeData(merged,validateData(legacy));
  assert.deepEqual(restored.records.find(r=>r.rack===later.records[0].rack).net_estimate,estimate(-573));
  assert.equal('net_estimate' in merged.records.find(r=>r.rack===later.records[1].rack),false);
});

test('生成するGoogle同期スクリプトも推定差枚を落とさない',()=>{
  const context=vm.createContext({});
  vm.runInContext(buildCloudScript(),context,{timeout:5000});
  const value=fixture();value.records[0].net_estimate=estimate(521);
  assert.deepEqual(plain(context.validateData(value)),plain(validateData(value)));
  assert.deepEqual(plain(context.validateData(value)).records[0].net_estimate,estimate(521));
});

test('サイトセブンはアナスロで補った台を置き換え（別表記でも）、アナスロが後から来ても戻らない',()=>{
  // 2026-11-07 利用者「サイトセブンのを取り込んでっていってるの」（PC import_backup・Android と同じ規則）。
  const site=fixture(), base=site.records[0];
  const anaslo={store:base.store,rate:base.rate,machine:'アナスロの別表記',rack:base.rack,day:base.day,games:1000,bb:1,rb:1,at_art:0,
    my:null,detail_url:null,observed_at:null,graph:null,net_medals:null,source_site:'anaslo',
    source_url:`https://ana-slo.com/${base.day}-p-stationii-data/`,source_sha256:'a'.repeat(64),source_machine:'アナスロの別表記'};
  const anasloDoc={format:'pscube-viewer',version:1,machines:[{store:base.store,rate:base.rate,machine:'アナスロの別表記',
    expected_count:null,machine_type:null,url:null,source_site:'anaslo'}],records:[anaslo]};
  const merged=mergeData(validateData(anasloDoc),validateData(site));
  const same=merged.records.filter(r=>r.rack===base.rack&&r.day===base.day);
  assert.equal(same.length,1,'同じ台・日に2つ残らない');
  assert.equal(same[0].source_site,'site777');
  const again=mergeData(merged,validateData(anasloDoc));
  assert.equal(again.records.find(r=>r.rack===base.rack&&r.day===base.day).source_site,'site777','アナスロでは戻らない');
});

test('確定はその日の23:30以降。確定前の台だけ、あとで取った台で置き換える（PC・Android と同じ。生成する同期スクリプトも）',()=>{
  // 2026-11-10 利用者「23時半以降に取り込みだしたやつも飛ばしていいです。23時45分くらいに最終更新だから」（11/8 は翌0:30だった）。
  const capture=(at,games,sha,machine)=>{
    const value=fixture();
    for(const r of value.records){r.source_captured_at=at;r.source_sha256=sha.repeat(64);if(machine){r.machine=machine;}}
    if(machine)for(const m of value.machines)m.machine=machine;
    value.records[0].games=games;return validateData(value);
  };
  const rack=fixture().records[0].rack;
  const context=vm.createContext({});
  vm.runInContext(buildCloudScript(),context,{timeout:5000});
  for(const [name,merge,final] of [['data.mjs',mergeData,site777Final],['同期スクリプト',(a,b)=>plain(context.mergeData(a,b)),context.site777Final]]){
    const early=capture('2026-11-06T23:20:00+09:00',3000,'a');
    assert.equal(final({day:'2026-11-06',source_captured_at:'2026-11-06T23:29:59+09:00'}),false,name);
    assert.equal(final({day:'2026-11-06',source_captured_at:'2026-11-06T23:30:00+09:00'}),true,name);
    const pick=data=>{const same=data.records.filter(r=>r.rack===rack);assert.equal(same.length,1,name+'：同じ台・日に2つ残らない');return same[0];};
    let merged=merge(early,capture('2026-11-07T10:00:00+09:00',8000,'b','表記の違う名前'));
    assert.equal(pick(merged).games,8000,name+'：確定前の台は、あとで取った台で置き換える（機種名の表記が違っても）');
    merged=merge(merged,capture('2026-11-07T11:00:00+09:00',9000,'c'));
    assert.equal(pick(merged).games,8000,name+'：確定した台は置き換えない');
    merged=merge(merged,early);
    assert.equal(pick(merged).games,8000,name+'：古い取り込みでは戻らない');
  }
});

function site777HistoryMergers() {
  const context = vm.createContext({});
  vm.runInContext(readFileSync(new URL('./pscube_cloud_sync.gs', import.meta.url), 'utf8'), context, {timeout: 5000});
  context.vhSync = (_folder, _base, _props, adapter) => adapter;
  const history = context.vhPscube({}, {}, {}, 0);
  return [
    ['閲覧', mergeData],
    ['Google履歴方式のPC入力', (old, fresh) => plain(history.merge({data: old}, fresh, {kind: 'pc'}).data)],
  ];
}

function site777Capture(time, patch = {}, machine) {
  const doc = fixture();
  doc.records = [doc.records[0]];
  Object.assign(doc.records[0], {source_captured_at: `2026-11-06T${time}+09:00`}, patch);
  if (machine) doc.machines[0].machine = doc.records[0].machine = machine;
  return validateData(doc);
}

test('01：回転数が減る・同じ・増える場合も確定後の台を優先し、再取込で戻さない', () => {
  const early = site777Capture('23:29:59');
  for (const [label, merge] of site777HistoryMergers()) {
    for (const machine of [undefined, '別の機種表記']) {
      for (const games of [2800, 3000, 3100]) {
        const final = site777Capture('23:30:00', {games, source_sha256: 'b'.repeat(64)}, machine);
        const detail = `${label}・${machine ?? '同じ機種表記'}・${games}G`;
        const merged = merge(early, final);
        assert.deepEqual(merged.records, final.records, detail);
        const later = site777Capture('23:45:00', {games: 4000}, machine);
        assert.deepEqual(merge(merged, later).records, final.records, detail);
      }
    }
  }
});

test('02：別画像の旧曲線を移さず、同じ画像の簡略曲線は詳細な点を保持する', () => {
  const early = site777Capture('23:20:00');
  const {graph, source_graph: source} = early.records[0];
  const shortGraph = {...graph, points: [graph.points[0], graph.points.at(-1)]};
  for (const [label, merge] of site777HistoryMergers()) {
    for (const image of [source.image_sha256, '9'.repeat(64)]) {
      const unknown = site777Capture('23:30:00', {graph: null,
        source_graph: {...source, image_sha256: image, error: 'curve_unknown'}});
      assert.deepEqual(merge(early, unknown).records, unknown.records, label);
      const short = site777Capture('23:30:00', {graph: shortGraph, source_graph: {...source, image_sha256: image}});
      const expected = image === source.image_sha256 ? graph : shortGraph;
      assert.deepEqual(merge(early, short).records, [{...short.records[0], graph: expected}], label);
    }
  }
});

test('別名のサイトセブン補完(+300)と正規記録(+500)は両順で1台・+500枚に統一し、正規同士の衝突は自動削除しない',()=>{
  // 2026-12-13 点検①：閲覧JS・GAS（pscubeCloudMerge）・共有カレンダー（indexRecords→dayNet）で一貫検証。
  const site=fixture();
  site.records=[site.records[0]];
  site.records[0].net_estimate=estimate(300);
  const base=site.records[0];
  const makeNative=(machineName,netMedals,games=3000)=>({
    format:'pscube-viewer',version:1,
    machines:[{store:base.store,rate:base.rate,machine:machineName,expected_count:2,machine_type:null,
      url:`https://www.pscube.jp/dedamajyoho-P-townDMMpachi/${base.store}/cgi-bin/nc-v05-011.php?cd_ps=2&bai=${base.rate}`}],
    records:[{store:base.store,rate:base.rate,machine:machineName,rack:base.rack,day:base.day,
      bb:10,rb:8,at_art:0,games,my:900,net_medals:netMedals,observed_at:`${base.day}T23:40:00+09:00`,
      detail_url:`https://www.pscube.jp/dedamajyoho-P-townDMMpachi/${base.store}/cgi-bin/nc-v06-001.php?cd_dai=${base.rack}#${base.day.replaceAll('-','')}`,
      graph:null}],
  });
  const nativeA=makeNative('旧表記ジャグラー3',500);
  const nativeB=makeNative('別正規ジャグラー3',600,3100);
  const gasSource=readFileSync(new URL('./pscube_cloud_sync.gs',import.meta.url),'utf8');
  const context=vm.createContext({});
  vm.runInContext(gasSource,context,{timeout:5000});

  for(const [label,merge] of [['data.mjs',mergeData],['pscube_cloud_sync.gs',(a,b)=>plain(context.pscubeCloudMerge(a,b))]]){
    for(const [order,first,second] of [['補完→正規',site,nativeA],['正規→補完',nativeA,site]]){
      const merged=merge(validateData(first),validateData(second));
      const same=merged.records.filter(r=>r.rack===base.rack&&r.day===base.day);
      assert.equal(same.length,1,`${label}(${order})：同じ台が2台にならない`);
      assert.equal(same[0].source_site,undefined,`${label}(${order})：正規記録を優先`);
      assert.equal(same[0].net_medals,500,`${label}(${order})：実差枚+500枚`);
      const byDay=indexRecords(pscubeRecords(merged));
      assert.deepEqual(byDay.issues,[],`${label}(${order})：共有集計で競合なし`);
      const net=dayNet(byDay.get(`pscube:${base.store}:${base.rate}|${base.day}`));
      assert.deepEqual([net.racks,net.captured,net.total],[1,1,500],`${label}(${order})：共有カレンダーも1台・+500枚`);
    }
    // 正規記録同士の別名衝突は片方を自動削除せず、共有集計では競合として二重計上を防ぐ。
    const bothNative=merge(validateData(nativeA),validateData(nativeB));
    const nativeSame=bothNative.records.filter(r=>r.rack===base.rack&&r.day===base.day);
    assert.equal(nativeSame.length,2,`${label}：正規記録同士の衝突は自動削除しない`);
    const byDayConflict=indexRecords(pscubeRecords(bothNative));
    assert.equal(byDayConflict.issues.length,1,`${label}：共有集計で別名衝突を検出`);
    assert.equal(byDayConflict.issues[0].kind,'conflict');
    const conflictNet=dayNet(byDayConflict.get(`pscube:${base.store}:${base.rate}|${base.day}`));
    assert.deepEqual([conflictNet.racks,conflictNet.total],[0,null],`${label}：衝突した台を二重計上しない`);
  }
});
