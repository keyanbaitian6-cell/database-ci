// 台データオンライン：グラフが途中の台で出なくなったとき、出た台を途中保存し、読み込み直して残りを取る（2026-12-22）。
// 実サイトのお試し1回目で、31台中2台だけ出て3台目が出ずに止まった（2・3回目は31台そろった）ため。合成ページだけを使う。
import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {existsSync, readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

const venvPython = new URL('../../database/.venv/Scripts/python.exe', import.meta.url);
const python = process.env.PYTHON || (existsSync(venvPython) ? fileURLToPath(venvPython) : 'python');
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fixture = JSON.parse(execFileSync(python,
  ['-c', 'import json,sys;sys.path.insert(0,"tests");from smoke_daidata_session import fixture_html,GRAPH_SOURCE;print(json.dumps({"graphs":fixture_html("graphs").decode(),"url":GRAPH_SOURCE}))'],
  {cwd: new URL('../../database/', import.meta.url), encoding: 'utf8', env: {...process.env, PYTHONUTF8: '1'}}));
const asset = name => readFileSync(new URL(`../../database/assets/${name}`, import.meta.url), 'utf8');
const scripts = [asset('capture_card.js'), asset('daidata_capture.js'), asset('daidata_overlay.js')];

async function run(brokenLoads) {
  const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined});
  try {
    const page = await browser.newPage({viewport: {width: 430, height: 900}});
    let loads = 0, remaining = [1001, 1002, 1003, 1004], enabled = true;
    const saved = [], notes = [], skipped = [], stops = [];
    const state = () => ({enabled, epoch: 1, day: '2026-12-21', until: null, queue: [], finished_days: [],
      days: ['2026-12-22', '2026-12-21'], status: '', added: 0, kept: 0, ready: enabled, navigating: false,
      direction: 'top', unfinished_from: '2026-12-22', today_ok: false});
    await page.exposeFunction('__py', async (name, args) => {
      if (name === 'note') { notes.push(JSON.parse(args[0])); return null; }
      if (name === 'pause') { enabled = false; stops.push(args[1]); return state(); }
      if (name === 'skip_graph') { skipped.push(args[0]); remaining = remaining.filter(r => r !== args[0]); return {ok: true, state: state()}; }
      if (name === 'capture') {
        const p = JSON.parse(args[0]);
        if (p.deferred_graphs) return remaining.length ? {state: state(), prepare_graphs: true, wanted_racks: remaining} : (enabled = false, {state: state()});
        saved.push(p.graphs.map(g => g.rack));
        remaining = remaining.filter(r => !p.graphs.some(g => g.rack === r));
        if (!p.partial_graphs) enabled = false;
        return {state: state(), partial_saved: !!p.partial_graphs};
      }
      return state();
    });
    await page.addInitScript(() => {
      Object.assign(window, {__daidataGraphWaitMs: 400, __daidataNudgeMs: 150, __daidataRetryMs: 200});
      window.pywebview = {api: new Proxy({}, {get: (_, name) => (...args) => window.__py(name, args)})};
    });
    await page.route('**/*', route => {
      loads++;
      const broken = loads <= brokenLoads ? '<script>window.EMPTY_RACK=1003</script>' : '';
      return route.fulfill({contentType: 'text/html; charset=utf-8', body: broken + fixture.graphs});
    });
    page.on('load', async () => { try { for (const s of scripts) await page.evaluate(s); } catch (_) { /* 読み込み直しの途中 */ } });
    await page.goto(fixture.url);
    for (let i = 0; enabled && i < 300; i++) await new Promise(r => setTimeout(r, 100));
    return {loads, remaining, saved, notes, skipped, stops, enabled};
  } finally {
    await browser.close();
  }
}

test('1回だけ出なかった台は、出た台を残したまま読み込み直して取れる', async () => {
  const r = await run(1);
  assert.equal(r.enabled, false);
  assert.deepEqual(r.stops, []);
  assert.deepEqual(r.skipped, []);
  assert.equal(r.loads, 2, '読み込み直しは1回だけ');
  assert.deepEqual(r.remaining, []);
  assert.equal(r.saved.flat().filter(x => x === 1001).length, 1, '取れた台を取り直さない');
  const wait = r.notes.find(n => n.kind === 'graph_wait');
  assert.equal(wait.rack, 1003);
  for (const key of ['site_failed', 'requesting', 'top', 'view']) assert.ok(key in wait, key);
});

test('ずっと出ない台は、読み込み直し3回のあとその台だけグラフなしにする', async () => {
  const r = await run(99);
  assert.equal(r.loads, 4, '最初の1回＋読み込み直し3回で止まる');
  assert.deepEqual(r.skipped, [1003]);
  assert.deepEqual(r.stops, []);
  assert.deepEqual(r.remaining, []);
});
