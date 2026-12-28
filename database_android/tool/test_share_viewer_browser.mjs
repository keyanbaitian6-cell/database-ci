// 閲覧専用の共有ページ（share_viewer/、お試し 2026-10-09）を隔離ブラウザで開く。スクリプトへの通信は偽の返事。
// カレンダーの差枚・イベント、日付を押したTOP50（11位からは折りたたみ）・10選、台を押す→その機種の台一覧→台のデータ、店の切り替え、リンクの # を消すこと、何も送らないこと、
// 利用者自身の閲覧ページの保存（database-viewer の名前）に触れないこと、狭い画面ではみ出さないこと。
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
// SHARE_WEB_ROOT（check_before_build.sh が渡す）があれば、公開するステージ（版 ?v= 付き）を試す。
const root = process.env.SHARE_WEB_ROOT || fileURLToPath(new URL('../../share_viewer/', import.meta.url));
const server = http.createServer(async (req, res) => {
  const name = new URL(req.url, 'http://x').pathname.replace(/^\/share\//, '') || 'index.html';
  const local = path.resolve(root, name);
  if (!local.startsWith(path.resolve(root))) { res.writeHead(403).end(); return; }
  try {
    const body = await fs.readFile(local);
    res.setHeader('content-type', local.endsWith('.mjs') ? 'text/javascript' : 'text/html; charset=utf-8');
    res.end(body);
  } catch { res.writeHead(404).end(); }
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const origin = `http://127.0.0.1:${server.address().port}`;
// SHARE_PUBLIC_URL（例 https://keyanbaitian6-cell.github.io/database-share/index.html）を渡すと、公開したページで試す。
const pageUrl = process.env.SHARE_PUBLIC_URL || `${origin}/share/index.html`;

// 今月（日本時間）の1日・2日に台を置く（ページは今月から開く）。
// 2026-11-22（Geminiの点検 M-8②）：以前は本当の今日を使い、1月（前の月が前の年）は年のシートと月の移動の確認を
// 飛ばしていた。ページと試験の今日を決まった日に固定する（SHARE_TEST_NOW で変えられる。例：2027-01-20T12:00:00+09:00）。
const FIXED_NOW = Date.parse(process.env.SHARE_TEST_NOW || '2026-11-20T12:00:00+09:00');
const now = new Date(FIXED_NOW + 9 * 3600000);
const ym = now.toISOString().slice(0, 7);
const d1 = `${ym}-01`, d2 = `${ym}-02`, d3 = `${ym}-03`;
// 先月の15日（保存したHTMLからの集計だけがある日。2026-10-18 day_summaries）。
const prev = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 1, 15)).toISOString().slice(0, 10);
// ページの時計（Date）も同じ日に固定する。タイマーはふだんどおり進む。
async function fixedContext(options) {
  const context = await browser.newContext(options);
  await context.clock.setFixedTime(FIXED_NOW);
  return context;
}
const curve = (heights) => {
  const c = heights.map((h, i) => [i * 10 + 0.5, 200.5 - h]);
  const ys = c.map(p => p[1]);
  return {baseline_y: 200.5, peak_y: Math.min(...ys), trough_y: Math.max(...ys), end_y: c.at(-1)[1], curve: c};
};
const meruhen = {format: 'database-backup', version: 1, exported_at: '2026-10-09T06:48:00+09:00', records: [
  {store: 'nagamachiminami', day: d1, machine: 'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3', rack: 101, games: 6000, bb: 30, rb: 20, max_hold: 2376, graph_measurement: curve([0, -63, 40, 147, 128])},
  {store: 'nagamachiminami', day: d1, machine: 'ｺﾞｰｺﾞｰｼﾞｬｸﾞﾗｰ3', rack: 102, games: 4000, bb: 10, rb: 5, max_hold: 2900, graph_measurement: curve([0, 120, 40, -50])},
  {store: 'nagamachiminami', day: d1, machine: '北斗<script>', rack: 103, games: 88888888, bb: 1, rb: 1, max_hold: 1},
  ...Array.from({length: 8}, (_, k) => ({store: 'nagamachiminami', day: d2,
    machine: k === 6 ? 'ﾃｽﾄ機種7 <長い機種名でも横にはみ出さずに読み取れることを確認する機種>' : `テスト機種${k + 1}`,
    rack: 401 + k, games: 6000, bb: 30, rb: 20, jo_net: (8 - k) * 100})),
  // 3日：ジャグラーオンラインの差枚の台が15台（TOP50の11位からは折りたたみ）。ネオアイム201〜214番は (i-7)*100 枚。
  {store: 'nagamachiminami', day: d3, machine: 'ハナハナ', rack: 301, games: 7000, bb: 30, rb: 20, jo_net: 5000},
  ...Array.from({length: 14}, (_, k) => ({store: 'nagamachiminami', day: d3, machine: 'ネオアイム', rack: 201 + k,
    games: 1000 * (k + 1), bb: 11 + k, rb: k + 6, max_hold: 1500, jo_net: (k - 6) * 100})),
  {store: 'saiwaichou', day: d2, machine: '幸町の機種', rack: 5, games: 3000, bb: 9, rb: 9, max_hold: 2376, graph_measurement: curve([0, -63, 40, 147, 128])},
  // 差枚の取れていない台：0回転と500回転未満（その日のまとめに台数を出す、2026-10-21）。
  {store: 'saiwaichou', day: d2, machine: '幸町の機種B', rack: 6, games: 0, bb: 0, rb: 0},
  {store: 'saiwaichou', day: d2, machine: '幸町の機種C', rack: 7, games: 300, bb: 1, rb: 0},
], date_events: [{store: 'nagamachiminami', day: d1, name: '半列<b>', updated_at: '2026-09-01T00:00:00Z'}],
// 保存したアナスロのHTMLからの日ごとの集計（台の数値は無い）。台データのある日（幸町の2日）には使わない。形のおかしい日は捨てる。
day_summaries: [
  {store: 'saiwaichou', day: d2, racks: 999, judged: 999, won: 0},
  {store: 'saiwaichou', day: d3, racks: 532, judged: 513, won: 190},
  {store: 'saiwaichou', day: prev, racks: 536, judged: 534, won: 201},
  {store: 'saiwaichou', day: `${ym}-04`, racks: 10, judged: 5, won: 6},
]};
const pscube = {format: 'pscube-viewer', version: 1, exported_at: '2026-10-09T06:40:00+09:00', machines: [], records: [
  {store: 'c740601', rate: '20', day: d2, machine: 'ﾏｲｼﾞｬｸﾞﾗｰV', rack: 1, games: 5000, bb: 20, rb: 10, my: 3000, net_medals: 4321},
  {store: 'c740601', rate: '20', day: d2, machine: 'ﾏｲｼﾞｬｸﾞﾗｰV', rack: 2, games: 2000, bb: 5, rb: 3, my: 1000, net_medals: -1200},
  {store: 'c740601', rate: '20', day: prev, machine: 'マイジャグラーV', rack: 1, games: 4000, bb: 15, rb: 10,
    source_site: 'site777', net_estimate: {method: 'site777-axis-pixels-v2', value: -800, sure: true}},
  {store: 'c740601', rate: '20', day: prev, machine: 'ハナハナ', rack: 3, games: 4000, bb: 15, rb: 10, net_medals: 0},
]};
const shared = {format: 'database-events', version: 1, kind: 'pscube', events: [
  ...[d2, d3, prev, `${prev.slice(0, 7)}-05`].map(day =>
    ({store: 'c740601', rate: '20', day, name: '末尾イベ', updated_at: '2026-09-01T00:00:00Z'}))]};
// キャラ誕生日：ページと一緒に置くファイルの読み込みを、決まった中身に差し替える（1日：2人、5日：台の無い日に3人）。
const [yy, mm] = ym.split('-').map(Number);
const birthdays = {entries: [
  {month: mm, day: 1, name: 'テスト<i>太郎', work: '作品A'},
  {month: mm, day: 1, name: 'アイウ', work: '作品B'},
  ...['カ', 'キ', 'ク'].map(name => ({month: mm, day: 5, name, work: '作品C'})),
]};
// 宮城県の店舗周年日（2026-12-28）：1日（誕生日と並列・HTMLエスケープ）、7日（周年日のみ・3店舗）。
const anniversaries = {entries: [
  {month: mm, day: 1, name: 'テスト<em>店', city: '仙台市青葉区', year: yy - 5},
  {month: mm, day: 1, name: 'アオバ店', city: '名取市', year: yy - 10, note: '候補①・屋号変更'},
  ...['サ店', 'シ店', 'ス店'].map(name => ({month: mm, day: 7, name, city: '石巻市', year: yy - 3})),
]};
const responses = {'': meruhen, pscube, events: {format: 'database-events', version: 1, kind: 'meruhen', events: []}, 'pscube-events': shared};
const id = 'AKfycbTEST' + 'x'.repeat(40);


responses.rainbow = {marks:[]};
responses['event-history'] = {format:'database-event-history',version:1,base:{version:2,store:'nagamachiminami',symbols:['😀'],weeks:[]}};
responses['event-candidates'] = {error: '指定できないファイルです。'};
// 設定付きパチンコSAO（2026-12-23）：P-STATIONの2日・4台。長町南には無いので入口も出ない。
responses.sao = {format: 'database-sao', version: 1, records: [prev, d2].flatMap(day => [308, 310, 321, 322].map((rack, i) => ({
  store: 'pscube:c740601:20', day, rack, machine: 'eｿｰﾄﾞｱｰﾄ･ｵﾝﾗｲﾝ ﾌｧﾝﾄﾑMJ6', starts: 1421 + i, hits: 68, first_hits: 7, chain_hits: 61, max_hold: 47770,
  last_start: 46, final: true, net: {value: 34080, low: 28980, high: 39170}, graph: {zero_y: 190, points: [[0, 190], [120, 230], [340, 60]]}})))};
// 3店舗別のまとめ（2026-12-23）：幸町は新しい日だけ。ベガス名掛丁はまだ無い。
responses.sao.records.push(...[306, 307].map(rack => ({store: 'saiwaichou', day: d2, rack, machine: 'eSAO ファントム・バレットMJ6', total_starts: 1918, normal_starts: 1320,
  normal_hits: 10, hits: 44, first_hits: 13, chain_hits: 31, final: true, net: {value: 13110, low: 13110, high: 13110}, graph: {zero_y: 200.5, points: [[0, 200.5], [340, 60]]}})));
// 307番は、サイトにグラフが無く当り履歴から作った推定（2026-12-26）。
responses.sao.records.at(-1).estimate = {net: {value: 13110, low: 10200, high: 14300}, graph: responses.sao.records.at(-1).graph};
delete responses.sao.records.at(-1).net;
delete responses.sao.records.at(-1).graph;
const browser = await chromium.launch({headless: true, executablePath: process.env.CHROMIUM_PATH || undefined, args: ['--no-sandbox']});
try {
  for (const width of [320, 393, 1280]) {
    const context = await fixedContext({viewport: {width, height: 860}});
    const methods = [];
    const urls = [];
    await context.route('https://script.google.com/**', route => {
      const request = route.request();
      methods.push(request.method());
      urls.push(new URL(request.url()).search);
      const file = new URL(request.url()).searchParams.get('file') ?? '';
      route.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'},
        body: JSON.stringify(responses[file] ?? {error: 'no'})});
    });
    await context.route('**/character_birthdays.json*', route => route.fulfill({status: 200, contentType: 'application/json',
      body: JSON.stringify(birthdays)}));
    await context.route('**/miyagi_store_anniversaries.json*', route => route.fulfill({status: 200, contentType: 'application/json',
      body: JSON.stringify(anniversaries)}));
    const page = await context.newPage();
    const errors = [];
    const modules = [];
    page.on('request', r => { if (/\.mjs(\?|$)/.test(r.url())) modules.push(new URL(r.url()).pathname + new URL(r.url()).search); });
    page.on('pageerror', e => errors.push(e.message));
    // 利用者自身の閲覧ページの保存（同じ github.io で開いたとき）を置いておき、触れないことを確かめる。
    await page.goto(pageUrl);
    await page.evaluate(() => localStorage.setItem('database-viewer-remote', 'mine'));
    await page.goto(`${pageUrl}#s=${id}&u=himawari`);
    await page.waitForSelector('.grid');
    assert.equal(new URL(page.url()).hash, '', 'リンクのIDと呼び名はアドレス欄から消す');
    const storage = await page.evaluate(() => Object.fromEntries(Object.keys(localStorage).map(k => [k, localStorage.getItem(k)])));
    assert.deepEqual(storage, {'database-viewer-remote': 'mine', 'database-share-script-id': id, 'database-share-name': 'himawari'});
    assert.deepEqual(urls.slice().sort(), [
      '?file=event-candidates', '?file=event-history', '?file=events', '?file=pscube&check=1',
      '?file=pscube-absent',
      '?file=pscube-events', '?file=rainbow', '?file=sao', '?u=himawari&check=1&access=1',
    ], '呼び名は最初の読み込みにだけ付ける');
    assert.equal(await page.locator('[data-event-candidates]').count(), 0, '旧GASでは注目候補を表示しない');
    assert.equal(await page.getByText('指定できないファイルです。', {exact: false}).count(), 0, '旧GASのエラーを表示しない');
    // 長町南：半px補正後は +1417-1122 = +295、イベント（HTMLとして解釈しない）。
    const cell = page.locator(`[data-open="${d1}"]`);
    assert.match(await cell.innerText(), /半列<b>/);
    assert.match(await cell.innerText(), /\+295/);
    assert.match(await cell.getAttribute('class'), /\bheat-plus-2\b/, '1台平均+147.5枚はheat-plus-2');
    assert.match(await cell.getAttribute('class'), /\bhas-event\b/, 'イベント日はhas-event');
    assert.equal(await page.locator('.weekdays span.sun').innerText(), '日');
    assert.equal(await page.locator('.weekdays span.sat').innerText(), '土');
    assert.equal(await page.locator('.cal-bar .cal-ym').innerText(), `${yy}年${mm}月`);
    assert.ok(await page.locator('.cal-key').isVisible(), 'ヒートマップ色凡例を表示');
    assert.equal(await page.locator('b').count(), 0);
    // キャラ誕生日：マスはイベント名と別に「🎂 名前2人＋ほか○名」。台の無い日でも押せる（2026-10-18）。
    const birthdayOnly = page.locator(`[data-birthday-open="${ym}-05"]`);
    await birthdayOnly.waitFor();
    assert.match(await birthdayOnly.innerText(), /🎂 カ・キ ほか1名/);
    assert.match(await cell.locator('.birthday').innerText(), /^🎂 アイウ・テスト<i>太郎$/, '名前順・HTMLとして解釈しない');
    assert.equal(await page.locator('i').count(), 0);
    assert.match(await cell.getAttribute('aria-label'), /キャラ誕生日 アイウ（作品B）、テスト<i>太郎（作品A）/);
    // 宮城県の店舗周年日：マスで誕生日と並列表示。HTMLエスケープし、周年日だけの日も押せる（2026-12-28）。
    const anniversaryOnly = page.locator(`[data-anniversary-open="${ym}-07"]`);
    await anniversaryOnly.waitFor();
    assert.match(await anniversaryOnly.innerText(), /🎉 サ店・シ店 ほか1店/);
    assert.match(await cell.locator('.anniversary').innerText(), /^🎉 アオバ店・テスト<em>店$/, '名前順・HTMLとして解釈しない');
    assert.equal(await page.locator('em').count(), 0);
    assert.match(await cell.getAttribute('aria-label'), new RegExp(`宮城県の店舗周年日 アオバ店（名取市・10周年／${yy - 10}年〜・候補①・屋号変更）、テスト<em>店（仙台市青葉区・5周年／${yy - 5}年〜）`));
    assert.match(await page.locator('.legend').last().innerText(), /🎉＝宮城県の店舗周年日（イベントとは別。押すと全店を見られる）。/);
    await cell.click();
    await page.waitForSelector('.sheet');
    const sheet = await page.locator('.sheet').innerText();
    assert.match(sheet, /キャラ誕生日（イベントとは別）\s*🎂 アイウ（作品B）\s*🎂 テスト<i>太郎（作品A）/);
    assert.match(sheet, new RegExp(`宮城県の店舗周年日（イベントとは別）\\s*🎉 アオバ店（名取市・10周年／${yy - 10}年〜・候補①・屋号変更）\\s*🎉 テスト<em>店（仙台市青葉区・5周年／${yy - 5}年〜）`));
    assert.match(sheet, /総推定差枚\s*\+295/);
    assert.match(sheet, /推定差枚がわかった台 2\/2台/, '数値異常の台は数えない');
    assert.match(sheet, /101番\s*ゴーゴージャグラー3\s*\+1,417/);
    assert.match(sheet, /ゴーゴージャグラー3\s*5,000G\s*2台/);
    assert.ok(!/script/.test(await page.locator('.sheet .list').first().innerText()), '数値異常の台はTOP10に入れない');
    const pickup = page.getByRole('region', {name: '機種別データピックアップ'});
    const pickupTables = pickup.getByRole('table');
    assert.equal(await pickupTables.count(), 1);
    assert.deepEqual(await pickupTables.first().getByRole('columnheader').allInnerTexts(), ['機種別差枚', '平均差枚', '平均G数', '勝率']);
    assert.deepEqual(await pickupTables.first().getByRole('cell').allInnerTexts(), ['+295', '+148', '5,000', '50.0% (1/2)']);
    assert.match(await pickupTables.first().locator('caption').innerText(), /推定を含む/);
    const beforePickup = urls.length;
    await page.getByRole('combobox', {name: '表示する日付'}).selectOption(d2);
    assert.deepEqual(await pickup.locator('.pickup-rank').allInnerTexts(), ['1位', '2位', '3位', '4位', '5位', '6位', '7位']);
    assert.equal(await pickup.getByText('テスト機種8').count(), 0);
    assert.deepEqual(await pickupTables.last().getByRole('cell').allInnerTexts(), ['+200', '+200', '6,000', '100.0% (1/1)']);
    assert.ok(await page.locator('.sheet').evaluate(e => e.scrollWidth <= e.clientWidth), `機種別ピックアップが横にはみ出す（${width}px）`);
    await pickup.getByRole('button', {name: /7位.*テスト機種7/}).click();
    assert.match(await page.locator('#sheet-title').innerText(), /^テスト機種7 <長い機種名/);
    assert.equal(await page.getByRole('combobox', {name: '表示する日付'}).inputValue(), d2);
    assert.equal(await page.locator('.sheet .list .row').count(), 1);
    assert.match(await page.locator('.sheet .list .row').innerText(), /407番/);
    await page.getByRole('button', {name: '‹ 戻る'}).click();
    assert.equal(await pickupTables.count(), 7);
    await page.getByRole('combobox', {name: '表示する日付'}).selectOption(d1);
    assert.equal(await pickupTables.count(), 1);
    assert.equal(urls.length, beforePickup, '機種別ピックアップと台一覧は読み込み済みの記録だけを使う');
    await page.getByRole('button', {name: /半列<b>.*直近3回を比較/}).click();
    assert.equal(await page.locator('#sheet-title').innerText(), '半列<b>');
    assert.equal(await page.locator('.event-compare-table thead th').count(), 1);
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('.sheet .head-title').innerText(), 'その日のまとめ');
    await page.keyboard.press('Escape');
    await page.waitForSelector('.sheet', {state: 'detached'});
    await birthdayOnly.click();
    await page.waitForSelector('.sheet');
    assert.equal(await page.locator('.sheet .head-title').innerText(), 'キャラ誕生日');
    assert.match(await page.locator('.sheet').innerText(), /🎂 カ（作品C）\s*🎂 キ（作品C）\s*🎂 ク（作品C）\s*この日は台のデータがありません。/);
    await page.keyboard.press('Escape');
    await page.waitForSelector('.sheet', {state: 'detached'});
    await anniversaryOnly.click();
    await page.waitForSelector('.sheet');
    assert.equal(await page.locator('.sheet .head-title').innerText(), '宮城県の店舗周年日');
    assert.match(await page.locator('.sheet').innerText(), new RegExp(`宮城県の店舗周年日（イベントとは別）\\s*🎉 サ店（石巻市・3周年／${yy - 3}年〜）\\s*🎉 シ店（石巻市・3周年／${yy - 3}年〜）\\s*🎉 ス店（石巻市・3周年／${yy - 3}年〜）\\s*この日は台のデータがありません。`));
    await page.keyboard.press('Escape');
    await page.waitForSelector('.sheet', {state: 'detached'});
    assert.equal(await page.locator(`[data-birthday-open="${ym}-06"]`).count(), 0, '誕生日も台も無い日は押せない');
    assert.equal(await page.locator(`[data-anniversary-open="${ym}-06"]`).count(), 0, '周年日も台も無い日は押せない');
    // 3日：はじめの10位までが見え、11〜15位は折りたたみ。台を押す→その機種の台一覧→台のデータ→戻る。
    await page.locator(`[data-open="${d3}"]`).click();
    const rows = page.locator('.sheet .list .row');
    assert.equal(await rows.count(), 15 + 1 + 1, '差枚15台と強かった機種1つ（ハナハナは1台なので入らない）と全機種の台一覧（2026-11-01）');
    assert.equal(await page.locator('.sheet > .list').first().locator('.row').count(), 10);
    const more = page.locator('.sheet details.more');
    assert.match(await more.locator('summary').innerText(), /11〜15位を見る（5台）/);
    assert.equal(await more.locator('.row').first().isVisible(), false, '11位からは折りたたむ');
    await more.locator('summary').click();
    const eleventh = more.locator('.row').first();
    assert.match(await eleventh.innerText(), /^11\s*205番\s*ネオアイム\s*-200/);
    await more.locator('.row').nth(1).click();
    assert.equal(await page.locator('#sheet-title').innerText(), 'ネオアイム');
    assert.match(await page.locator('.sheet').innerText(), /14台・平均7,500G/);
    const machineRows = page.locator('.sheet .list .row');
    assert.equal(await machineRows.count(), 14);
    assert.deepEqual((await machineRows.allInnerTexts()).map(t => Number(/(\d+)番/.exec(t)[1])),
      Array.from({length: 14}, (_, k) => 201 + k), '台番号の順');
    assert.match(await page.locator('.sheet li.current').innerText(), /204番/, '押した台に印');
    await page.locator('.sheet .row', {hasText: '204番'}).click();
    assert.equal(await page.locator('#sheet-title').innerText(), '204番台');
    const rack = await page.locator('.sheet').innerText();
    assert.match(rack, /差枚\s*-300/);
    assert.match(rack, /回転数\s*4,000G/);
    assert.match(rack, /BB確率\s*1\/285\.7/);
    assert.match(rack, /RB確率\s*1\/444\.4/);
    assert.match(rack, /合成確率\s*1\/173\.9/);
    assert.match(rack, /最大持玉\s*1,500/);
    assert.deepEqual(await page.locator('.sheet .stats dt').allInnerTexts(),
      ['回転数', '合成確率', 'BB', 'BB確率', 'RB', 'RB確率', '最大持玉'], '回転数・合成確率およびBB/RBと各確率を意味あるペアで並べる');
    // ボタンの連打でダブルタップ拡大しない（2本指の拡大は残す。2026-10-22）。
    assert.deepEqual(await page.evaluate(() => [document.documentElement, document.body].map(e => getComputedStyle(e).touchAction)),
      ['manipulation', 'manipulation'], 'ダブルタップ拡大を止める');
    // 重ねた画面では「閉じる」を出さない。台のデータは台一覧の順（台番号順）で前後の台へ送れる（2026-10-22）。
    assert.equal(await page.locator('.sheet [data-close]').isVisible(), false, '重ねた画面では閉じるを隠す');
    await page.locator('[data-rack-step="1"]').click();
    assert.equal(await page.locator('#sheet-title').innerText(), '205番台');
    assert.match(await page.locator('[data-rack-step="-1"]').innerText(), /前の台（204番）/);
    await page.locator('[data-rack-step="-1"]').click();
    await page.locator('[data-rack-step="-1"]').click();
    assert.equal(await page.locator('#sheet-title').innerText(), '203番台');
    await page.getByRole('button', {name: '‹ 戻る'}).click();
    assert.equal(await page.locator('#sheet-title').innerText(), 'ネオアイム');
    await page.keyboard.press('Escape');
    assert.ok(await page.locator('.sheet details.more').evaluate(e => e.open), '戻ると折りたたみは開いたまま');
    // 強かった機種を押しても、その機種の台一覧。
    await page.locator('.sheet .row[data-machine]').click();
    assert.equal(await page.locator('#sheet-title').innerText(), 'ネオアイム');
    assert.equal(await page.locator('.sheet li.current').count(), 0);
    // 下へ送っても、ボタンの帯の後ろに表が透けない。
    assert.equal(await page.locator('.sheet-head').evaluate(e => getComputedStyle(e).backgroundColor), 'rgb(255, 255, 255)');
    const sheetOverflow = await page.locator('.sheet').evaluate(e => e.scrollWidth - e.clientWidth);
    assert.ok(sheetOverflow <= 0, `シートが横にはみ出す（${width}px）`);
    await page.getByRole('button', {name: '‹ 戻る'}).click();
    await page.getByRole('button', {name: '閉じる'}).click();
    await page.waitForSelector('.sheet', {state: 'detached'});
    // P-STATION（データはP’s CUBE）：元グラフの差枚、共有のイベント。表記は P-STATION だけ。
    assert.equal(await page.getByText(/P’s CUBE/).count(), 0);
    // 選んでいる店は青で塗る（どこを選んでいるか分かる）。
    const pressed = page.locator('.anchor[aria-pressed="true"]');
    assert.equal(await pressed.innerText(), '長町南');
    assert.equal(await pressed.evaluate(e => getComputedStyle(e).backgroundColor), 'rgb(0, 113, 227)');
    assert.equal(await page.locator('.anchor[aria-pressed="false"]').first().evaluate(e => getComputedStyle(e).backgroundColor), 'rgba(0, 0, 0, 0)');
    await page.getByRole('button', {name: 'P-STATION', exact: true}).click();
    assert.match(await page.locator('[data-month-net]').innerText(), /月間差枚\s*\+3,121枚\s*取得分 1日・延べ2台/);
    // 月間差枚の内訳（2026-12-18）：元の差枚2台だけ。0台の区分は出さない。
    assert.match(await page.locator('[data-net-breakdown] > p').innerText(), /^差枚の内訳（延べ）：取得値 2台$/);
    assert.match(await page.locator('[data-month-exchange]').innerText(), /交換額換算（参考）\s*約＋5\.4万円/);
    assert.match(await page.locator('[data-month-exchange]').innerText(), /50枚貸し・58枚交換/);
    assert.equal(await pressed.innerText(), 'P-STATION');
    assert.match(await page.locator('.kicker').innerText(), /P-STATION（20スロ）/);
    const p2 = page.locator(`[data-open="${d2}"]`);
    assert.match(await p2.innerText(), /末尾イベ/);
    assert.match(await p2.innerText(), /\+3,121/);
    await p2.click();
    assert.match(await page.locator('.sheet').innerText(), /総差枚\s*\+3,121\s*差枚がわかった台 2\/2台\n/, '0回転・500回転未満の台が無ければ何も足さない');
    assert.deepEqual(await pickupTables.first().getByRole('cell').allInnerTexts(), ['+3,121', '+1,561', '3,500', '50.0% (1/2)']);
    const beforeComparison = urls.length;
    await page.getByRole('button', {name: /末尾イベ.*直近3回を比較/}).click();
    const comparison = page.locator('.event-compare-table');
    const periodHeadings = comparison.locator('thead th');
    assert.equal(await periodHeadings.count(), 3);
    assert.match(await periodHeadings.nth(0).innerText(), /\/2〜\s*\d+\/3\s*台記録 1\/2日/);
    assert.match(await periodHeadings.nth(2).innerText(), /台記録 0\/1日/);
    await page.locator('[data-event-machine]').selectOption('マイジャグラーV');
    assert.deepEqual(await comparison.locator('tbody td').allInnerTexts(),
      ['プラス 1/2台\n平均 +1,561枚', 'プラス 0/1台\n平均 -800枚\n推定含む', '—']);
    assert.deepEqual(await comparison.locator('tbody th').allInnerTexts(), ['マイジャグラーV']);
    assert.ok(await page.locator('.sheet').evaluate(e => e.scrollWidth <= e.clientWidth), `イベント比較が横にはみ出す（${width}px）`);
    await page.getByRole('button', {name: '‹ 戻る'}).click();
    assert.equal(await page.locator('.sheet .head-title').innerText(), 'その日のまとめ');
    assert.equal(urls.length, beforeComparison, 'イベント比較は読み込み済みの記録だけを使う');
    await page.locator('.sheet .row', {hasText: '1番'}).first().click();
    await page.locator('.sheet .row', {hasText: '1番'}).first().click();
    const pRack = await page.locator('.sheet').innerText();
    assert.match(pRack, /差枚\s*\+4,321/);
    assert.match(pRack, /MY\s*3,000/, 'P-STATIONはMY');
    assert.ok(!/最大持玉/.test(pRack));
    await page.getByRole('button', {name: '‹ 戻る'}).click();
    await page.getByRole('button', {name: '‹ 戻る'}).click();
    await page.getByRole('button', {name: '閉じる'}).click();
    await page.locator(`[data-event-open="${d3}"]`).click();
    assert.equal(await page.locator('.event-compare-table thead th').count(), 3, 'イベントだけの日でも比較を開く');
    await page.getByRole('button', {name: '閉じる'}).click();
    // 幸町は選んだまま次に開いても残る。月の切り替え。
    await page.getByRole('button', {name: '幸町'}).click();
    assert.match(await page.locator(`[data-open="${d2}"]`).innerText(), /\+1,417/);
    await page.locator(`[data-open="${d2}"]`).click();
    assert.match(await page.locator('.sheet').innerText(), /推定差枚がわかった台 1\/3台（1台が0回転。1台が500回転未満）/);
    await page.keyboard.press('Escape');
    await page.waitForSelector('.sheet', {state: 'detached'});
    assert.match(await page.locator('[data-month-net]').innerText(), /月間差枚（推定含む）\s*\+1,417枚\s*取得分 1日・延べ1台/);
    // 月間差枚の内訳（2026-12-18）：推定の1台は「取得分 延べ1台」と同じ数。差枚の分からない2台は別に数える。
    const breakdown = page.locator('[data-net-breakdown]');
    assert.match(await breakdown.locator('> p').innerText(), /^差枚の内訳（延べ）：推定値 1台・差枚なし 2台$/);
    await breakdown.locator('summary').click();
    assert.match(await breakdown.innerText(), /月間差枚には入っていません/);
    assert.match(await breakdown.innerText(), /メルヘンの推定差枚は、グラフと最大持玉から計算しています。/);
    assert.ok(await breakdown.evaluate(e => e.scrollWidth <= e.clientWidth), '内訳が横にはみ出さない');

    // お店のひとこと（2026-11-04）：台データのある最新の日（幸町は2日の1台）について、月の集計の下に1段。
    const comment = page.locator('[data-day-comment]');
    const commentText = await comment.innerText();
    assert.ok(commentText.startsWith('ひとこと'), commentText);
    assert.ok(commentText.endsWith(`${Number(d2.slice(5, 7))}/${Number(d2.slice(8))}（${'日月火水木金土'[new Date(`${d2}T00:00:00Z`).getUTCDay()]}）は、総差枚+1,417枚（推定）で、1台中1台がプラスでした。`), commentText);
    assert.ok(await comment.evaluate(e => e.scrollWidth <= e.clientWidth), `ひとことが横にはみ出す（${width}px）`);
    assert.match(await page.locator('[data-month-exchange]').innerText(), /約＋2\.8万円/);
    assert.match(await page.locator('[data-month-exchange]').innerText(), /46枚貸し・50枚交換/);
    assert.match(await page.locator('[data-month-exchange]').innerText(), /実収支ではありません/);
    const stats = await page.locator('.month-stats').evaluate(el => {
      const [rate, net] = [...el.children].map(e => e.getBoundingClientRect());
      return {sameRow: Math.abs(rate.top - net.top) < 1, sameWidth: Math.abs(rate.width - net.width) < 1, fits: el.scrollWidth <= el.clientWidth};
    });
    assert.deepEqual(stats, {sameRow: width > 600, sameWidth: true, fits: true}, '狭い画面では縦積みで数値を表示');
    // 台データの無い日：保存したHTMLからの勝率。押すと「何台中何台プラス」。日付送りは集計のある日どうし。
    assert.equal(await page.locator('[data-summary-open]').count(), 1, '台データのある日・形のおかしい日には出さない');
    const sumCell = page.locator(`[data-summary-open="${d3}"]`);
    assert.match(await sumCell.innerText(), /勝率37%/);
    assert.match(await sumCell.getAttribute('aria-label'), /513台中190台プラス、勝率37%/);
    await sumCell.click();
    await page.waitForSelector('.sheet');
    let sumSheet = await page.locator('.sheet').innerText();
    assert.match(sumSheet, /勝率\s*勝率37%\s*513台中190台プラス/);
    assert.match(sumSheet, /この日の台 532台/);
    assert.equal(await page.locator('.sheet .list').count(), 0, '台の一覧は無い');
    assert.ok(await page.locator('.sheet').evaluate(e => e.scrollWidth - e.clientWidth) <= 0, `集計のシートが横にはみ出す（${width}px）`);
    await page.getByRole('button', {name: '前の日'}).click();
    sumSheet = await page.locator('.sheet').innerText();
    assert.match(sumSheet, /534台中201台プラス/);
    assert.match(sumSheet, /勝率38%/);
    await page.getByRole('button', {name: '閉じる'}).click();
    await page.waitForSelector('.sheet', {state: 'detached'});
    // 月間の勝率（2日の台1台プラス＋3日の集計513台中190台）＝514台中191台、2日分。
    assert.match(await page.locator('[data-month-rate]').innerText(), /月間勝率\s*37%\s*2日分・191 \/ 514台プラス/);
    // 月別・年間の勝率：月を押すとその月のカレンダーへ。
    await page.getByRole('button', {name: '月別・年間の勝率'}).click();
    await page.waitForSelector('.sheet');
    const yearText = await page.locator('.sheet').innerText();
    assert.match(yearText, new RegExp(`${now.getUTCFullYear()}年`));
    const thisMonth = now.getUTCMonth() + 1, prevMonth = Number(prev.slice(5, 7));
    assert.match(await page.locator(`.sheet [data-month-jump="${thisMonth}"]`).innerText(), /2日・514台中191台プラス\s*勝率37%/);
    if (prev.slice(0, 4) === ym.slice(0, 4)) {
      assert.match(yearText, /年間の勝率\s*勝率37%\s*3日・1,048台中392台プラス/);
      assert.ok(await page.locator('.sheet').evaluate(e => e.scrollWidth - e.clientWidth) <= 0, `年のシートが横にはみ出す（${width}px）`);
      await page.locator(`.sheet [data-month-jump="${prevMonth}"]`).click();
      await page.waitForSelector('.sheet', {state: 'detached'});
      assert.match(await page.locator('.headline').innerText(), new RegExp(`${prevMonth}月`));
      assert.match(await page.locator('[data-month-rate]').innerText(), /月間勝率\s*38%\s*1日分・201 \/ 534台プラス/);
      assert.match(await page.locator('[data-month-net]').innerText(), /月間差枚（推定含む）\s*—\s*差枚データなし/);
      assert.match(await page.locator('[data-month-exchange] .exchange-value').innerText(), /^—$/);
      await page.getByRole('button', {name: '今月'}).click();
    } else {
      await page.getByRole('button', {name: '閉じる'}).click();
      await page.waitForSelector('.sheet', {state: 'detached'});
    }
    await page.getByRole('button', {name: '次の月'}).click();
    assert.equal(await page.locator('[data-open]').count(), 0);
    await page.getByRole('button', {name: '今月'}).click();
    assert.equal(await page.locator('[data-open]').count(), 1);
    // はみ出さない。
    const overflow = await page.evaluate(() => document.scrollingElement.scrollWidth - window.innerWidth);
    assert.ok(overflow <= 0, `横にはみ出す（${width}px、${overflow}px）`);
    // 2回目はリンクなしでも開ける（覚えたIDと店）。
    const beforeReload = urls.length;
    await page.goto(pageUrl);
    await page.waitForSelector('.grid');
    assert.equal(await page.locator('.anchor[aria-pressed="true"]').innerText(), '幸町');
    assert.equal(urls.length, beforeReload, '保存済みで起動するときはGoogleへ通信しない');
    await page.locator('#reload').click();
    await page.waitForFunction(() => !document.querySelector('#reload').disabled);
    assert.ok(urls.slice(beforeReload).includes('?u=himawari&check=1&access=1'), '手動更新時は覚えた呼び名で記録する');
    // SAO：どの店を選んでいても、トップの欄に3店舗が並ぶ。店を押して、日 → 台 → 前の日と進める。
    await page.locator('.anchors [data-store="nagamachiminami"]').click();
    assert.deepEqual(await page.locator('.sao-section .store-compare-name').allInnerTexts(), ['P-STATION', '幸町', 'ベガス名掛丁']);
    assert.match(await page.locator('[data-sao-card="saiwaichou"]').innerText(), /約\+26,200[\s\S]*2台/);
    assert.equal(await page.locator('[data-sao-open="vegasnakakecho"]').isDisabled(), true);
    assert.ok(await page.locator('.sao-section').evaluate(e => e.scrollWidth <= e.clientWidth && [...e.querySelectorAll('.store-compare-main, .store-compare-meta span, .store-compare-day')].every(x => x.getBoundingClientRect().right <= x.closest('article').getBoundingClientRect().right)), `SAOの欄がはみ出す（${width}px）`);
    await page.locator('[data-sao-open="pscube:c740601:20"]').click();
    assert.equal(await page.locator('.sao-rack').count(), 4);
    assert.match(await page.locator('.sheet').innerText(), /ソードアート・オンライン ファントム[\s\S]*約\+136,300[\s\S]*308番[\s\S]*約\+34,100[\s\S]*推定設定/);
    assert.ok(await page.locator('.sheet').evaluate(e => e.scrollWidth <= e.clientWidth), `SAOの日の画面が横にはみ出す（${width}px）`);
    // 傾向の学習：8つの傾向と、日×台の表。横にはみ出さない。
    assert.equal(await page.locator('.sao-patterns li').count(), 8);
    assert.match(await page.locator('.sao-learn').innerText(), /傾向の学習[\s\S]*順送り[\s\S]*日ごと・台ごと/);
    assert.deepEqual(await page.locator('.sao-calendar thead th').allInnerTexts(), ['日', '308', '310', '321', '322']);
    assert.equal(await page.locator('.sao-calendar tbody tr').count(), 2);
    assert.ok(await page.locator('.sao-calendar').evaluate(e => e.scrollWidth <= e.clientWidth), `SAOの日×台の表がはみ出す（${width}px）`);
    if (process.env.SAO_SHOT) await page.locator('.sao-learn').screenshot({path: `${process.env.SAO_SHOT}-${width}.png`});
    await page.locator('[data-sao-rack="321"]').click();
    assert.equal(await page.locator('#sheet-title').innerText(), '321番台');
    assert.equal(await page.locator('.sao-table tbody tr').count(), 5);
    assert.ok(await page.locator('.sheet').evaluate(e => e.scrollWidth <= e.clientWidth), `SAOの台の画面が横にはみ出す（${width}px）`);
    await page.getByRole('combobox', {name: '表示する日付'}).selectOption(prev);
    assert.equal(await page.locator('.sao-day.current').getAttribute('data-sao-day'), prev);
    await page.getByRole('button', {name: '‹ 戻る'}).click();
    assert.equal(await page.locator('.sao-rack').count(), 4);
    // 3店舗別のまとめから幸町へ切り替える。その日の無い店へは、その店のいちばん新しい日で。
    assert.equal(await page.locator('.sao-store').count(), 3);
    assert.match(await page.locator('.sao-store.empty').innerText(), /ベガス名掛丁[\s\S]*まだ記録がありません/);
    await page.getByRole('combobox', {name: '表示する日付'}).selectOption(prev);
    assert.match(await page.locator('[data-sao-store="saiwaichou"]').innerText(), /の記録なし/);
    await page.locator('[data-sao-store="saiwaichou"]').click();
    assert.equal(await page.locator('.sao-rack').count(), 2);
    assert.equal(await page.locator('[data-sao-store="saiwaichou"]').getAttribute('aria-pressed'), 'true');
    assert.equal(await page.getByRole('combobox', {name: '表示する日付'}).inputValue(), d2);
    assert.ok(await page.locator('.sheet').evaluate(e => e.scrollWidth <= e.clientWidth), `SAOの幸町の画面が横にはみ出す（${width}px）`);
    assert.equal(await page.locator('.sao-graph').count(), 2);
    assert.equal(await page.locator('.sao-guess').count(), 1);
    if (process.env.SAO_SHOT) await page.locator('.sheet').screenshot({path: `${process.env.SAO_SHOT}-guess-${width}.png`});
    await page.locator('[data-sao-rack="306"]').click();
    assert.match(await page.locator('.sheet').innerText(), /スーパーメルヘンワールド幸町[\s\S]*通常時約1,881回転・13回/);
    await page.getByRole('button', {name: '‹ 戻る'}).click();
    await page.keyboard.press('Escape');
    await page.waitForSelector('.sheet', {state: 'detached'});
    assert.deepEqual([...new Set(methods)], ['GET'], '読むだけ（POSTしない）');
    assert.deepEqual(errors, []);
    if (process.env.SHARE_WEB_ROOT || process.env.SHARE_PUBLIC_URL) {
      // 公開するページは、読むファイルすべてに同じ版を付ける（古い版を覚えた端末でも新しい版を読む）。
      const names = [...new Set(modules)].map(m => /\/(\w+\.mjs)\?v=([0-9a-f]{12})$/.exec(m));
      assert.ok(names.every(Boolean), `版の付いていない読み込み：${modules}`);
      assert.deepEqual(names.map(n => n[1]).sort(), [
        'app.mjs', 'capture_health.mjs', 'daily_learning.mjs', 'data.mjs', 'event_candidates.mjs',
        'event_history.mjs', 'net.mjs', 'offline.mjs', 'recommendations.mjs', 'sao.mjs', 'sao_patterns.mjs', 'viewer_parts.mjs',
      ]);
      assert.equal(new Set(names.map(n => n[2])).size, 1);
    }
    await context.close();
  }
  {
    // 更新の失敗：どの店が何で失敗したかを知らせに出す（2026-10-18）。
    const context = await fixedContext({viewport: {width: 393, height: 860}});
    let failing = {};
    await context.route('https://script.google.com/**', route => {
      const file = new URL(route.request().url()).searchParams.get('file') ?? '';
      if (failing[file] === 500) return route.fulfill({status: 500, body: ''});
      route.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'},
        body: JSON.stringify(failing[file] ?? responses[file] ?? {error: 'no'})});
    });
    const page = await context.newPage();
    await page.goto(`${pageUrl}#s=${id}`);
    await page.waitForSelector('.grid');
    failing = {pscube: {error: '閲覧用の日別ファイルが見つかりません。同期を再実行してください。'}};
    await page.locator('#reload').click();
    await page.waitForFunction(() => !document.querySelector('#reload').disabled);
    assert.match(await page.locator('.data-warning[role="status"]:not([data-aux-warning])').innerText(),
      /一部の更新に失敗しました（P-STATION：閲覧用の日別ファイルが見つかりません。同期を再実行してください。）/);
    failing = {'': 500, pscube: {error: '閲覧用が更新されました。もう一度読み込んでください。'}};
    await page.locator('#reload').click();
    await page.waitForFunction(() => !document.querySelector('#reload').disabled, null, {timeout: 30000});
    assert.match(await page.locator('.data-warning[role="status"]:not([data-aux-warning])').innerText(),
      /更新できませんでした（メルヘン：読み込めませんでした（500）、P-STATION：閲覧用が更新されました。もう一度読み込んでください。）/);
    await context.close();
  }
  {
    // SAOが0件で届いても、端末に保存した分を残す（2026-12-23）。Googleのスクリプトは、ファイルが無い・大きすぎるときに0件を返す。
    const context = await fixedContext({viewport: {width: 393, height: 860}});
    let sao = responses.sao;
    await context.route('https://script.google.com/**', route => {
      const file = new URL(route.request().url()).searchParams.get('file') ?? '';
      route.fulfill({status: 200, contentType: 'application/json', headers: {'access-control-allow-origin': '*'},
        body: JSON.stringify(file === 'sao' ? sao : responses[file] ?? {error: 'no'})});
    });
    const page = await context.newPage();
    await page.goto(`${pageUrl}#s=${id}`);
    await page.waitForSelector('.sao-section');
    const kept = () => page.evaluate(id => new Promise((done, fail) => {
      const open = indexedDB.open('database-share-offline', 1);
      open.onerror = () => fail(open.error);
      open.onsuccess = () => {
        const get = open.result.transaction('metadata').objectStore('metadata').get(id);
        get.onerror = () => fail(get.error);
        get.onsuccess = () => { open.result.close(); done(get.result?.sao?.records?.length ?? 0); };
      };
    }), id);
    const all = responses.sao.records.length;
    assert.equal(await kept(), all);
    const shown = await page.locator('.sao-section').innerText();
    for (const empty of [{format: 'database-sao', version: 1, records: []}, {error: '指定できないファイルです。'}]) {
      sao = empty;
      await page.locator('#reload').click();
      await page.waitForFunction(() => !document.querySelector('#reload').disabled);
      assert.equal(await page.locator('.sao-section').innerText(), shown, 'SAOの欄が消える');
      assert.equal(await kept(), all, '端末に保存したSAOが0件で上書きされる');
    }
    sao = {...responses.sao, records: responses.sao.records.slice(0, 4)};
    await page.locator('#reload').click();
    await page.waitForFunction(() => !document.querySelector('#reload').disabled);
    assert.equal(await kept(), 4, '記録が届いたときは入れ替える');
    await context.close();
  }
  {
    // 周年日JSONが404・破損JSONでもカレンダーが壊れないこと、および誕生日と周年日の同日（台データ無し）で見出しが「誕生日・店舗周年日」になること（2026-12-28）。
    for (const bad of [{status: 404, body: ''}, {status: 200, body: '{broken'}]) {
      const context = await fixedContext({viewport: {width: 393, height: 860}});
      await context.route('https://script.google.com/**', route => route.fulfill({status: 200, contentType: 'application/json',
        headers: {'access-control-allow-origin': '*'}, body: JSON.stringify(responses[new URL(route.request().url()).searchParams.get('file') ?? ''] ?? {})}));
      await context.route('**/character_birthdays.json*', route => route.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify(birthdays)}));
      await context.route('**/miyagi_store_anniversaries.json*', route => route.fulfill({status: bad.status, contentType: 'application/json', body: bad.body}));
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(`${pageUrl}#s=${id}`);
      await page.waitForSelector('.grid');
      assert.equal(await page.locator('.day .anniversary').count(), 0, '壊れた／無い周年日JSONでは周年日行を出さない');
      assert.equal(await page.locator(`[data-open="${d1}"]`).count(), 1, 'カレンダー本体は通常どおり表示される');
      assert.deepEqual(errors, []);
      await context.close();
    }
    const context = await fixedContext({viewport: {width: 393, height: 860}});
    await context.route('https://script.google.com/**', route => route.fulfill({status: 200, contentType: 'application/json',
      headers: {'access-control-allow-origin': '*'}, body: JSON.stringify(responses[new URL(route.request().url()).searchParams.get('file') ?? ''] ?? {})}));
    await context.route('**/character_birthdays.json*', route => route.fulfill({status: 200, contentType: 'application/json', body: JSON.stringify(birthdays)}));
    await context.route('**/miyagi_store_anniversaries.json*', route => route.fulfill({status: 200, contentType: 'application/json',
      body: JSON.stringify({entries: [{month: mm, day: 5, name: '同日テスト店', city: '仙台市泉区', year: yy - 2}]})}));
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(`${pageUrl}#s=${id}`);
    await page.waitForSelector('.grid');
    const bothCell = page.locator(`[data-birthday-open="${ym}-05"]`);
    assert.match(await bothCell.locator('.birthday').innerText(), /🎂 カ・キ ほか1名/);
    assert.match(await bothCell.locator('.anniversary').innerText(), /🎉 同日テスト店/);
    await bothCell.click();
    await page.waitForSelector('.sheet');
    assert.equal(await page.locator('.sheet .head-title').innerText(), '誕生日・店舗周年日');
    const bothSheet = await page.locator('.sheet').innerText();
    assert.match(bothSheet, /キャラ誕生日（イベントとは別）/);
    assert.match(bothSheet, new RegExp(`宮城県の店舗周年日（イベントとは別）\\s*🎉 同日テスト店（仙台市泉区・2周年／${yy - 2}年〜）`));
    assert.deepEqual(errors, []);
    await context.close();
  }
  // リンク無し：貼り付けの画面。形の違うものは断り、正しいリンクで開く。
  const context = await fixedContext({viewport: {width: 393, height: 860}});
  await context.route('https://script.google.com/**', route => route.fulfill({status: 200, contentType: 'application/json',
    headers: {'access-control-allow-origin': '*'}, body: JSON.stringify(responses[new URL(route.request().url()).searchParams.get('file') ?? ''] ?? {})}));
  const page = await context.newPage();
  await page.goto(pageUrl);
  await page.getByRole('textbox', {name: '受け取ったリンク'}).fill('https://example.com/');
  await page.getByRole('button', {name: '開く'}).click();
  await page.getByText('リンクの形が違います').waitFor();
  await page.getByRole('textbox', {name: '受け取ったリンク'}).fill(`https://keyanbaitian6-cell.github.io/database-share/#s=${id}`);
  await page.getByRole('button', {name: '開く'}).click();
  await page.waitForSelector('.grid');
  await context.close();
  console.log('PASS: share viewer calendar, day sheet, stores, months, read-only GET, own storage untouched, 320/393/1280px');
} finally {
  await browser.close();
  server.close();
}
