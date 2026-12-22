// 台データオンライン用の合成ページを全要求へ返す。実サイト・実DBは使わない。
import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {existsSync, readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

const venvPython = new URL('../../database/.venv/Scripts/python.exe', import.meta.url);
const python = process.env.PYTHON || (existsSync(venvPython) ? fileURLToPath(venvPython) : 'python');
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');

const fixture = JSON.parse(execFileSync(
  python,
  ['-c', 'import json,sys;sys.path.insert(0,"tests");from smoke_daidata_session import fixture_html,INDEX_SOURCE,LIST_SOURCE,GRAPH_SOURCE;print(json.dumps({"index":fixture_html("index").decode(),"list":fixture_html("list").decode(),"graphs":fixture_html("graphs").decode(),"today":fixture_html("today").decode(),"indexUrl":INDEX_SOURCE,"listUrl":LIST_SOURCE,"graphUrl":GRAPH_SOURCE}))'],
  {cwd: new URL('../../database/', import.meta.url), encoding: 'utf8', env: {...process.env, PYTHONUTF8: '1'}},
));
const reader = readFileSync(new URL('../../database/assets/daidata_capture.js', import.meta.url), 'utf8');
const card = readFileSync(new URL('../../database/assets/capture_card.js', import.meta.url), 'utf8');
const overlay = readFileSync(new URL('../../database/assets/daidata_overlay.js', import.meta.url), 'utf8');
const waiting = readFileSync(new URL('../../database/assets/daidata_waiting.js', import.meta.url), 'utf8');

test('台データオンライン：一覧・リスト・31台遅延SVGグラフ・カード操作・待機カードを合成ページで検証', async () => {
  const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined});
  try {
    const page = await browser.newPage({viewport: {width: 430, height: 900}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    let body = null;
    await page.route('**/*', async route => {
      const u = new URL(route.request().url());
      const html = body ?? (u.pathname === '/101200/list' ? fixture.index
        : u.searchParams.get('tab') === 'graph' ? fixture.graphs : fixture.list);
      await route.fulfill({contentType: 'text/html; charset=utf-8', body: html});
    });

    // 1. 機種一覧とバッジ表示
    await page.goto(fixture.indexUrl);
    await page.evaluate(reader);
    const idx = await page.evaluate(() => window.databaseDaidata.read());
    assert.equal(idx.kind, 'index');
    assert.deepEqual(idx.machines.map(m => [m.name, m.count]), [['試験ｼﾞｬｸﾞﾗｰ3', 31], ['L試験AT', 1]]);

    // waiting カードの表示と消去
    await page.evaluate(card);
    await page.evaluate(waiting);
    assert.ok(await page.locator('#database-daidata-waiting').isVisible());

    // overlay カード＋機種バッジ
    await page.evaluate(() => {
      const calls = [];
      window.__calls = calls;
      const st = {
        enabled: false, epoch: 1, day: '2026-12-21', until: null, queue: [], finished_days: [],
        days: ['2026-12-22', '2026-12-21', '2026-12-20'], status: '待機中', added: 0, kept: 0,
        ready: false, navigating: false, direction: 'top', unfinished_from: '2026-12-22', today_ok: false,
      };
      window.pywebview = {
        api: {
          state: async () => st,
          configure: async (...args) => { calls.push(['configure', args]); st.enabled = args[0]; if (args[3]) st.direction = args[3]; return {...st}; },
          pause: async (...args) => { calls.push(['pause', args]); st.enabled = false; return {...st}; },
          capture: async () => ({state: st}),
          machine_status: async () => ({day: '2026-12-21', status: [{done: 31, total: 31, excluded: false}, {done: 0, total: 1, excluded: false}]}),
          save_overlay_layout: async () => {},
        },
      };
    });
    await page.evaluate(overlay);
    await page.waitForFunction(() => document.querySelectorAll('.database-daidata-badge').length === 2);
    assert.equal(await page.locator('#database-daidata-waiting').count(), 0, 'overlay表示時に待機カードは消える');
    const badges = await page.evaluate(() => [...document.querySelectorAll('.database-daidata-badge')].map(el => el.textContent));
    assert.deepEqual(badges, ['12/21 済 31/31', '12/21 未取込']);
    await page.click('#database-daidata-tenth');
    assert.equal(await page.getAttribute('#database-daidata-tenth', 'aria-pressed'), 'true');
    await page.click('#database-daidata-auto');
    assert.equal(await page.evaluate(() => window.__calls.some(c => c[0] === 'pause')), true);

    // 2. リスト表示（31台）と samePage
    await page.goto(fixture.listUrl);
    await page.evaluate(reader);
    const list = await page.evaluate(() => window.databaseDaidata.read());
    assert.equal(list.kind, 'list');
    assert.equal(list.machine, '試験ｼﾞｬｸﾞﾗｰ3');
    assert.equal(list.units.length, 31);
    assert.equal(list.has_graph_tab, true);
    assert.equal(await page.evaluate(u => window.databaseDaidata.samePage(location.href, u), fixture.listUrl + '&tab=list#top'), true);
    assert.equal(await page.evaluate(u => window.databaseDaidata.samePage(location.href, u), fixture.graphUrl), false);

    // 3. グラフ表示（31台遅延ロード・絞り込み読取・キャンセル）
    await page.goto(fixture.graphUrl);
    await page.evaluate(reader);
    assert.equal(await page.evaluate(() => window.databaseDaidata.read(true).deferred_graphs), true);
    await assert.rejects(page.evaluate(() => window.databaseDaidata.prepare(() => true)), /停止しました/);
    await page.evaluate(() => window.databaseDaidata.prepare(() => false, [1001, 1031]));
    const partial = await page.evaluate(() => window.databaseDaidata.read(false, [1001, 1031]));
    assert.deepEqual(partial.graphs.map(g => g.rack), [1001, 1031]);
    assert.ok(partial.graphs.every(g => g.svg.includes('viewBox="0,0,370,400"') && g.week_svg.includes('viewBox="0,0,340,400"')));

    await page.evaluate(() => window.databaseDaidata.prepare(() => false));
    const allGraphs = await page.evaluate(() => window.databaseDaidata.read());
    assert.equal(allGraphs.graphs.length, 31);

    // 4. 当日の台一覧：「グラフ表示」は hist_num= （空）で送られる。当日のグラフのページとして読める（2026-12-22）
    const todayUrl = fixture.listUrl.replace('hist_num=1&', '');
    body = fixture.today;
    await page.goto(todayUrl);
    await page.evaluate(reader);
    assert.equal(await page.evaluate(() => window.databaseDaidata.read().hist_num), 0);
    body = null;
    await Promise.all([page.waitForURL(/tab=graph/), page.evaluate(() => { window.databaseDaidata.go({type: 'tab_graph'}); })]);
    assert.match(page.url(), /[?&]hist_num=(&|$)/);
    await page.evaluate(reader);
    const graphUrl = await page.evaluate(() => window.databaseDaidata.read(true).url);
    assert.doesNotMatch(graphUrl, /hist_num/);

    // 4b. 次の機種は対象日の台一覧を直接開く（2026-12-22。当日の一覧を経由すると1機種3回の読み込みになる）
    await page.goto(fixture.indexUrl);
    await page.evaluate(reader);
    const next = await page.evaluate(() => window.databaseDaidata.read().machines[1].url);
    const open = async action => {
      await Promise.all([page.waitForNavigation(), page.evaluate(a => { window.databaseDaidata.go(a); }, action)]);
      await page.evaluate(reader);
      return new URL(page.url()).searchParams;
    };
    for (const from of [fixture.indexUrl, fixture.graphUrl]) {
      await page.goto(from);
      await page.evaluate(reader);
      const opened = await open({type: 'listed', url: next, hist_num: '1'});
      assert.equal(opened.get('hist_num'), '1', from);
      assert.equal(opened.get('model'), new URL(next).searchParams.get('model'));
    }
    await page.goto(fixture.graphUrl);
    await page.evaluate(reader);
    assert.equal((await open({type: 'listed', url: next})).get('hist_num'), null, '並びが分からないときは元のリンク');

    // 5. 読み込み済みの印だけで中身が空の台は「出ていない」とみなし、空のまま先へ進めない（2026-12-22）
    await page.addInitScript(() => { window.EMPTY_RACK = 1003; });
    await page.goto(fixture.graphUrl);
    await page.evaluate(reader);
    await page.evaluate(() => window.databaseDaidata.prepare(() => false, [1001]));
    await page.evaluate(() => document.querySelector('[data-rack="1003"]').scrollIntoView());
    await page.waitForFunction(() => document.querySelector('[data-rack="1003"]').getAttribute('data-loaded') === '1');
    await assert.rejects(page.evaluate(() => window.databaseDaidata.read(false, [1003])), /読み込み完了を待って/);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
});
