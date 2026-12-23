import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {validateData, mergeData, site777Final} from '../web/pscube/data.mjs';
import {pscubeRecords, indexRecords, dayNet, netEstimateNote} from '../../share_viewer/data.mjs';
import {netCaptureLabel as webNetCaptureLabel} from '../web/capture_health.mjs';
import {netCaptureLabel as shareNetCaptureLabel} from '../../share_viewer/capture_health.mjs';
import {buildCloudScript} from './build_pscube_cloud_sync.mjs';

const fixture = () => JSON.parse(readFileSync(new URL('../test/fixtures/daidata_backup.json', import.meta.url), 'utf8'));
const plain = value => JSON.parse(JSON.stringify(value));

test('台データオンラインの未知ART・MY・差枚・出典が往復で保持される', () => {
  const parsed = validateData(fixture());
  assert.equal(parsed.records[0].at_art, null);
  assert.equal(parsed.records[1].at_art, 0);
  assert.equal(parsed.records[0].my, 900);
  assert.equal(parsed.records[0].net_medals, null);
  assert.equal(parsed.records[0].source_site, 'daidata');
  assert.equal(parsed.records[0].source_day_label, '2026-12-21');
  assert.deepEqual(validateData(plain(parsed)), parsed);

  const shown = pscubeRecords(parsed);
  assert.equal(shown.length, 2);
  assert.equal(shown[0].output, 900);
  assert.equal(shown[0].net, null);
  assert.equal(shown[0].source_site, 'daidata');
  assert.equal(webNetCaptureLabel(parsed.records[0]), '出典に差枚なし');
  assert.equal(shareNetCaptureLabel(parsed.records[0]), '出典に差枚なし');
});

test('不正な出典URL・重複キー・別店舗・架空差枚・推定差枚・原グラフ不一致を拒否する', () => {
  const goodUrl = fixture().records[0].source_url;
  for (const patch of [
    {source_day_label: '2026-12-20'},
    {rate: '5'},
    {net_medals: 0},
    {net_estimate: {value: 100, sure: true, method: 'anaslo-graph-v1'}},
    {net_estimate: {value: 100, sure: true, method: 'site777-axis-pixels-v2'}},
    {net_estimate: {value: 100, sure: 1, method: 'daidata-graph-v1'}},
    {net_estimate: {value: 1.5, sure: true, method: 'daidata-graph-v1'}},
    {my: '900'},
    {source_url: goodUrl.replace('tab=graph', 'tab=list')},
    {source_url: goodUrl + '&hist_num=2'},
    {source_url: goodUrl.replace('/101200/', '/999999/')},
    {source_captured_at: '2027-01-10T00:00:00+09:00'},
    {source_graph: {format: 'daidata-svg-v1', width: 260, height: 400, svg_sha256: 'a'.repeat(64)}},
  ]) {
    const value = fixture();
    Object.assign(value.records[0], patch);
    assert.throws(() => validateData(value), JSON.stringify(patch));
  }
});

test('グラフから求めた推定差枚が、閲覧・Google同期・共有カレンダーで同じ値のまま残る', () => {
  const value = fixture();
  value.records[0].net_estimate = {value: -767, sure: true, method: 'daidata-graph-v1'};
  value.records[1].net_estimate = {value: 78, sure: false, method: 'daidata-graph-v1'};
  const parsed = validateData(value);
  assert.deepEqual(parsed.records.map(r => r.net_estimate.value), [-767, 78]);
  const context = vm.createContext({});
  vm.runInContext(readFileSync(new URL('./pscube_cloud_sync.gs', import.meta.url), 'utf8'), context, {timeout: 5000});
  assert.deepEqual(plain(context.validateData(value)), plain(parsed));
  const shown = pscubeRecords(parsed);
  assert.deepEqual(shown.map(r => [r.net, r.estimated]), [[-767, true], [78, true]]);
  assert.match(netEstimateNote(shown), /台データオンラインの推定差枚/);
  assert.doesNotMatch(netEstimateNote(shown), /アナスロ|サイトセブン/);
  assert.equal(shareNetCaptureLabel(parsed.records[0]), '出典に差枚なし（推定あり）');
});

test('生成するGoogle同期スクリプトと保存済みpscube_cloud_sync.gsが同じ検証・統合を行う', () => {
  const generated = buildCloudScript();
  assert.ok(!generated.includes('\r'), '生成物の改行は LF にそろえること（取り出した場所の改行で変わらない）');
  const saved = readFileSync(new URL('./pscube_cloud_sync.gs', import.meta.url), 'utf8').replaceAll('\r\n', '\n');
  assert.equal(saved, generated, 'pscube_cloud_sync.gs は build_pscube_cloud_sync.mjs の出力と一致すること');

  const context = vm.createContext({});
  vm.runInContext(saved, context, {timeout: 5000});
  const result = context.validateData(fixture());
  assert.deepEqual(plain(result), plain(validateData(fixture())));

  const dup = fixture();
  dup.records[0].source_url += '&tab=graph';
  assert.throws(() => context.validateData(dup));
});

function daidataHistoryMergers() {
  const context = vm.createContext({});
  vm.runInContext(readFileSync(new URL('./pscube_cloud_sync.gs', import.meta.url), 'utf8'), context, {timeout: 5000});
  context.vhSync = (_folder, _base, _props, adapter) => adapter;
  const history = context.vhPscube({}, {}, {}, 0);
  return [
    ['閲覧', mergeData],
    ['Google同期', (a, b) => plain(context.pscubeCloudMerge(a, b))],
    ['Google履歴方式のPC入力', (old, fresh) => plain(history.merge({data: old}, fresh, {kind: 'pc'}).data)],
  ];
}

function daidataCapture(time, patch = {}, machine) {
  const doc = fixture();
  doc.records = [doc.records[0]];
  Object.assign(doc.records[0], {source_captured_at: `2026-12-21T${time}+09:00`}, patch);
  if (machine) doc.machines[0].machine = doc.records[0].machine = machine;
  return validateData(doc);
}

test('確定前後更新・簡略曲線保護・アナスロ置換・正規記録優先が全経路で一致する', () => {
  const early = daidataCapture('23:20:00');
  const {graph, source_graph: source} = early.records[0];
  const shortGraph = {...graph, points: [graph.points[0], graph.points.at(-1)]};
  assert.equal(site777Final({day: '2026-12-21', source_captured_at: '2026-12-21T23:29:59+09:00'}), false);
  assert.equal(site777Final({day: '2026-12-21', source_captured_at: '2026-12-21T23:30:00+09:00'}), true);

  for (const [label, merge] of daidataHistoryMergers()) {
    // 同じSVGハッシュの簡略曲線は既存詳細点列を保持し、別SVGハッシュでは保持しない
    for (const sha of [source.svg_sha256, '9'.repeat(64)]) {
      const next = daidataCapture('23:35:00', {games: 3400, graph: shortGraph, source_graph: {...source, svg_sha256: sha}});
      const merged = merge(early, next);
      assert.equal(merged.records.length, 1, label);
      assert.equal(merged.records[0].games, 3400, label);
      assert.deepEqual(merged.records[0].graph, sha === source.svg_sha256 ? graph : shortGraph, label);
      // 確定後の上書きはされない
      const later = daidataCapture('23:55:00', {games: 4100});
      assert.equal(merge(merged, later).records[0].games, 3400, label);
    }

    // 正規記録（別表記）は daidata を置き換え、共有カレンダーで競合しない
    const base = early.records[0];
    const native = validateData({
      format: 'pscube-viewer', version: 1,
      machines: [{store: base.store, rate: base.rate, machine: '正規表記', expected_count: 2, machine_type: null,
        url: `https://www.pscube.jp/dedamajyoho-P-townDMMpachi/${base.store}/cgi-bin/nc-v05-011.php?cd_ps=2&bai=${base.rate}`}],
      records: [{store: base.store, rate: base.rate, machine: '正規表記', rack: base.rack, day: base.day,
        bb: 12, rb: 9, at_art: 0, games: 3600, my: 1300, net_medals: 500, observed_at: `${base.day}T23:50:00+09:00`,
        detail_url: `https://www.pscube.jp/dedamajyoho-P-townDMMpachi/${base.store}/cgi-bin/nc-v06-001.php?cd_dai=${base.rack}#${base.day.replaceAll('-', '')}`,
        graph: null}],
    });
    for (const [a, b] of [[early, native], [native, early]]) {
      const unified = merge(a, b);
      assert.equal(unified.records.length, 1, label);
      assert.equal(unified.records[0].source_site, undefined, label);
      assert.equal(unified.records[0].net_medals, 500, label);
      const byDay = indexRecords(pscubeRecords(unified));
      assert.deepEqual(byDay.issues, [], label);
      const net = dayNet(byDay.get(`pscube:${base.store}:${base.rate}|${base.day}`));
      assert.deepEqual([net.racks, net.captured, net.total], [1, 1, 500], label);
    }
  }
});
