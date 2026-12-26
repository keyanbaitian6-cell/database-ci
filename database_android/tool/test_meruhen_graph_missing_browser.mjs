// メルヘンPC：台の数値は出ているのにグラフの欄（svg.today）だけが無いページを見分ける（2026-12-26、ベガス名掛丁で
// グラフが消え、取り込み窓が最初の台で待ち続けた）。20秒待っても出なければ graph_missing を返す。読み込み途中や
// 別の画面、あとからグラフが出たページは、グラフなしとしない。切り替えの判断は database/tests/test_meruhen_graphless.py。
// 対象サイトへは接続しない（すべて page.route で返す）。
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const overlay = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-c',
  'import json,browser_import as b; print(json.dumps(b.OVERLAY_JS))'],
  {cwd: new URL('../../database/', import.meta.url), encoding: 'utf8'}));

const url = rack => `https://meruhenworld.pt.teramoba2.com/saiwaichou/standgraph?dai_hall_id=821&rack_no=${rack}&target_date=2026-12-25`;
const numbers = rack => `<p>${rack}番台</p><select><option selected>2026/12/25</option></select><p>BB 1</p><p>総回転数 522</p><p>最大持玉 859</p>`;
const svg = '<svg class="today" viewBox="0 0 300 150" width="300" height="150"><g class="path-slump"><path d="M0 75 L300 35"/></g>' +
  '<g class="back-line-middle"><line y1="75"/></g><text class="info_soukaiten">522</text></svg>';

const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined});
try {
  const page = await browser.newPage({viewport: {width: 900, height: 850}});
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  let content = '';
  await page.route('**/*', route => route.fulfill({status: 200, contentType: 'text/html; charset=utf-8',
    body: `<html><head><meta charset="utf-8"></head><body>${content}</body></html>`}));
  const open = async (rack, body, tables_only = false, at = url) => {
    content = body;
    await page.goto(at(rack));
    await page.evaluate(tables_only => {
      window.pywebview = {api: {
        retry_page: async () => {}, progress: async () => JSON.stringify({text: ''}),
        machine_status: async () => JSON.stringify({status: []}), save_overlay_layout: async () => true,
        get_auto_capture: async () => ({enabled: true, seconds: 3.5, revision: 1, message: 'ON', tables_only,
          days: [], target_day: '2026-12-25', direction: 'top', manual_continuation: false}),
      }};
    }, tables_only);
    await page.evaluate(overlay);
    await page.waitForFunction(() => document.getElementById('database-auto-toggle')?.textContent.includes('ON'));
  };
  const probe = () => page.evaluate(() => window.__databaseAutoProbe());
  const later = () => page.evaluate(() => { const now = Date.now; Date.now = () => now() + 20001; });

  await open(448, numbers(448));
  assert.match((await probe()).error, /グラフがありません/, 'すぐには決めない');
  await later();
  const missing = await probe();
  assert.deepEqual([missing.kind, missing.store, missing.day, missing.rack, missing.displayed_day],
    ['graph_missing', 'saiwaichou', '2026-12-25', 448, '2026-12-25'], JSON.stringify(missing));

  // 待っているあいだにグラフが出たら、ふつうに取り込む。
  await open(449, numbers(449));
  await probe();
  await page.evaluate(html => document.body.insertAdjacentHTML('beforeend', html), svg);
  await later();
  assert.equal((await probe()).kind, 'graph');
  // スロットの台は、操作カードに「SAO」の文字があっても、SAOの当り履歴を待たない（待つと1台ごとに20秒遅くなる）。
  await open(449, numbers(449) + '<p>Lソードアート・オンライン</p><p>初当り 3</p>' + svg);
  assert.equal((await probe()).kind, 'graph');

  // 台の番号・数値が出ていない画面（読み込み途中・エラー・別の台）は、いくら待ってもグラフなしとしない。
  for (const body of ['', '<p>ただいま混み合っています</p>', '<p>450番台</p>', numbers(451)]) {
    await open(450, body);
    await probe();
    await later();
    const result = await probe();
    assert.equal(result.kind, undefined, body);
    assert.match(result.error, /グラフを検出できません/);
  }

  // 名掛丁のSAO（2026-12-26）：グラフが無くても、当り履歴の表が全部そろえば取り込む。表はページの中にあるだけで、画面には
  // 出ていない。初めは9回分だけなので「続きを見る」を押す。日付が違う・そろわない・ほかの店では、グラフなしのまま。
  const sao = (rack, {hits = 11, day = '2026/12/25', stuck = false} = {}) => `<p>eｿｰﾄﾞｱｰﾄ･ｵﾝﾗｲﾝ ﾌｧﾝﾄﾑMJ6</p><p>${rack}番台</p>
    <select><option selected>2026/12/25</option></select><p>大当り</p><p>88888</p><p>${hits}</p><p>総回転数</p><p>888888</p><p>3045</p><p>初当り</p><p>888888</p><p>6</p><p>最大持玉</p><p>13500</p><p>当り履歴</p>
    <div style="display: none"><div class="bonus_history_area table"><p class="date">${day}  (1日前)</p><div class="sum">累計出玉数：2,970<br><span>目安</span></div><table><tbody>
    <tr class="wintitle"><th>回数</th><th>時刻</th><th>スタート</th><th>出玉</th><th>種別</th></tr></tbody></table><a class="next_page">続きを見る</a></div></div><script>
    const body = document.querySelector('.bonus_history_area tbody'), more = document.querySelector('.next_page');
    const add = (from, to) => { for (let i = from; i <= to; i++) body.insertAdjacentHTML('beforeend',
      '<tr class="winlist"><td>' + i + '</td><td>1' + (i % 10) + ':03</td><td>10</td><td>270</td><td><span>' + (i % 2 ? '大当' : '確変') + '</span></td></tr>'); };
    window.clicks = 0; add(1, Math.min(9, ${hits}));
    more.onclick = () => { window.clicks++; if (${stuck}) return; setTimeout(() => { add(10, ${hits}); more.style.display = 'none'; }, 50); };</script>`;
  const vegas = rack => `https://vegasmobile.pt.teramoba2.com/hl-117/standgraph?dai_hall_id=2737&rack_no=${rack}&target_date=2026-12-25`;
  const settle = async () => { await probe(); await page.waitForTimeout(200); await later(); return probe(); };
  await open(274, sao(274), false, vegas);
  const found = await settle();
  assert.equal(found.kind, 'graph', JSON.stringify(found));
  const raw = JSON.parse(found.raw);
  assert.deepEqual([raw.store, raw.rack, raw.target_date, raw.points, raw.baseline_y, raw.error], ['vegasnakakecho', 274, '2026-12-25', [], null, undefined]);
  assert.deepEqual([raw.hits.rows.length, raw.hits.rows[0], raw.hits.rows[10][0], raw.hits.paid], [11, ['1', '11:03', '10', '270', '大当'], '11', '2,970']);
  assert.equal(await page.evaluate(() => window.clicks), 1);
  assert.match(raw.page_text, /大当り[\s\S]*88888/);

  // 名掛丁はもうグラフが出ないので待たない（2026-12-27 利用者）。続けて2回、同じ内容を読めたら進む。待つ間は、読めた回数を出す。
  await open(279, sao(279), false, vegas);
  assert.match((await probe()).error, /当り履歴を読んでいます/);
  await page.waitForTimeout(200);
  assert.match((await probe()).error, /当り履歴を11回分読めました。もう一度/);
  await page.evaluate(() => { const p = Array.from(document.querySelectorAll('p')).find(p => p.textContent === '13500'); p.textContent = '14000'; });
  assert.equal((await probe()).kind, undefined, '数字が変わった直後は、まだ保存しない');
  const quick = await probe();
  assert.equal(quick.kind, 'graph');
  assert.match(JSON.parse(quick.raw).page_text, /14000/);

  // 幸町は、グラフが遅れて出るかもしれないので今までどおり20秒待つ。履歴を読めたことと、残りの秒数を出す。
  await open(306, sao(306), false, url);
  await probe();
  await page.waitForTimeout(200);
  for (let i = 0; i < 3; i++) assert.match((await probe()).error, /当り履歴を11回分読めました。あと約\d+秒グラフを待ち/);
  await later();
  assert.equal((await probe()).kind, 'graph');

  // 表が別の日を出していたら、取り込む日のボタンを押してから読む。押しても読み込み直し・移動は起きない。
  await open(278, sao(278, {day: '2026/12/24'}).replace('<table>', `<a href="" class="btn change_date" data-date="2026-12-24">12/24</a>
    <a href="" class="btn change_date" data-date="2026-12-25" onclick="document.querySelector('.date').textContent = '2026/12/25  (1日前)'">12/25</a><table>`), false, vegas);
  await page.evaluate(() => { window.stayed = true; });
  await probe(); await page.waitForTimeout(100);
  const switched = await settle();
  assert.equal(switched.kind, 'graph', JSON.stringify(switched));
  assert.deepEqual([JSON.parse(switched.raw).hits.day.slice(0, 10), JSON.parse(switched.raw).hits.rows.length], ['2026/12/25', 11]);
  assert.deepEqual([await page.evaluate(() => window.stayed), page.url()], [true, vegas(278)]);

  // 確かめの間隔が長くても、押して進んでいる途中では「読めない」と決めない（日付 → 続き → 読む、の3回で終わる）。
  await open(279, sao(279, {day: '2026/12/24'}).replace('<table>', `<a href="" class="btn change_date" data-date="2026-12-25"
    onclick="document.querySelector('.date').textContent = '2026/12/25  (1日前)'">12/25</a><table>`), false, vegas);
  const slow = [];
  for (let i = 0; i < 3; i++) { slow.push((await probe()).kind); await page.waitForTimeout(100); await later(); }
  assert.deepEqual(slow, [undefined, undefined, 'graph']);

  // 最大持玉の欄が無くなっても、待ち続けずに履歴を読んで進む。
  await open(276, sao(276).replace('<p>最大持玉</p><p>13500</p>', ''), false, vegas);
  const plain = await settle();
  assert.deepEqual([plain.kind, JSON.parse(plain.raw).hits.rows.length], ['graph', 11], JSON.stringify(plain));

  // 幸町も、グラフが無ければ当り履歴で進む（2026-12-26 利用者の決定）。
  await open(306, sao(306), false, url);
  const saiwai = await settle();
  assert.deepEqual([saiwai.kind, JSON.parse(saiwai.raw).store, JSON.parse(saiwai.raw).hits.rows.length], ['graph', 'saiwaichou', 11], JSON.stringify(saiwai));

  await open(275, sao(275, {hits: 0}), false, vegas);
  assert.deepEqual(JSON.parse((await settle()).raw).hits.rows, [], '当りの無い台は、空の履歴');
  for (const [name, rack, body, at] of [['別の日', 276, sao(276, {day: '2026/12/24'}), vegas], ['続きが出ない', 277, sao(277, {stuck: true}), vegas],
    ['当り履歴を使わない店', 306, sao(306), rack => url(rack).replace('saiwaichou', 'nagamachiminami')], ['スロットの台', 448, numbers(448), vegas]]) {
    await open(rack, body, false, at);
    let last = await settle();
    for (let i = 0; i < 5 && last.kind === undefined; i++) last = await probe();   // 押しても変わらないときは、4回で決める
    assert.equal(last.kind, 'graph_missing', name);
  }

  // 表だけのときは今までどおり、待たずに一覧へ戻る。
  await open(448, numbers(448), true);
  assert.equal((await probe()).kind, 'table_only_return');
  assert.deepEqual(errors, []);
  console.log('PASS: Meruhen PC tells a rack page without a graph from an unfinished page, after waiting 20s');
} finally {
  await browser.close();
}
