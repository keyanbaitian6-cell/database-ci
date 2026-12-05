// 店舗別・イベント別の注目候補（参考・検証中）：GAS射影・両GAS一致・通信許可リスト・共有カレンダー表示の試験。
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import test from 'node:test';
import vm from 'node:vm';
import {eventCandidatesCardHtml, eventCandidatesEntry, nextIsoDay, parseEventCandidates, upcomingEventCandidates} from '../../share_viewer/event_candidates.mjs';
import {dailyPanel} from '../../share_viewer/daily_learning.mjs';

const fixture = () => ({
  format: 'event-candidates',
  version: 1,
  updated_at: '2026-12-04T00:35:00+09:00',
  private_secret: '公開しない',
  days: [{
    target: '2026-12-04',
    input_day: '2026-12-03',
    generated_at: '2026-12-04T00:35:00+09:00',
    stores: [
      {
        store: 'pscube:c740601:20',
        event_name: '整列ドリラー取材',
        private_extra: '公開しない',
        tags: [{label: '整列ドリラー取材', tone: 'info'}],
        sections: [
          {
            title: '設置ちょうど3台機種（全台系候補・1機種）',
            badge: '前向き検証中',
            tone: 'strong',
            note: '4・9欠番と500G未満台も含めて自動抽出しています。',
            collapsed: false,
            metrics: [],
            racks: [],
            groups: [{
              title: 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF',
              racks: [1233, 1235, 1236],
              machine: 'L ｽﾏｽﾛ東京ﾘﾍﾞﾝｼﾞｬｰｽﾞ ZF',
              detail: '直近3日合計 -1,500枚・日次候補 2/3台',
              tags: ['設置3台', '採用2台'],
            }],
          },
          {
            title: '整列取材の立ち回り注意',
            badge: '注意',
            tone: 'caution',
            note: '非対象台は弱めのメリハリ傾向でした。',
            collapsed: true,
            metrics: [],
            racks: [],
            groups: [],
          },
        ],
        caveat: '過去の記録に基づく参考候補です。既存の採点・翌日候補・日次学習の判定には入っていません。',
      },
      {
        store: 'nagamachiminami',
        event_name: '<バラエティ週>',
        tags: [{label: 'バラエティ週', tone: 'info'}],
        sections: [{
          title: 'バラエティ注目候補（参考）',
          badge: '参考（探索）',
          tone: 'strong',
          note: '島ブロック別の注目台',
          collapsed: false,
          metrics: [{label: '500番台（A・BT）', value: '平均+250枚・+3千超 2機種', tone: 'plus'}],
          racks: [{
            rack: 501,
            machine: 'ﾏｲｼﾞｬｸﾞﾗｰV<試験>',
            detail: '前日 3,500G・-700枚・週+3千未達',
            tags: ['500番台', '高稼働不発'],
          }],
          groups: [],
        }],
        caveat: '参考候補です。',
      },
    ],
  }],
});

const projSource = readFileSync(new URL('./event_candidates_projection.js', import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const projCtx = vm.createContext({});
vm.runInContext(projSource, projCtx);

test('GAS射影は公開項目だけに限定し、未知の秘密項目を落とし、不正形式を拒否する', () => {
  const out = projCtx.projectEventCandidates(fixture());
  const text = JSON.stringify(out);
  assert.ok(!text.includes('公開しない'));
  assert.equal(out.format, 'event-candidates');
  assert.equal(out.days[0].stores.length, 2);

  const badFormat = fixture(); badFormat.format = 'other';
  assert.throws(() => projCtx.projectEventCandidates(badFormat));
  const badStore = fixture(); badStore.days[0].stores[0].store = 'unknown-store';
  assert.throws(() => projCtx.projectEventCandidates(badStore));
  const badStamp = fixture(); badStamp.updated_at = '2026-12-04T00:35:00';
  assert.throws(() => projCtx.projectEventCandidates(badStamp));
  const badRack = fixture(); badRack.days[0].stores[1].sections[0].racks[0].rack = 0;
  assert.throws(() => projCtx.projectEventCandidates(badRack));
});

test('両Googleスクリプトが event-candidates の同じ公開結果を返し、生成ツール--checkがすべて通る', () => {
  const load = (name) => readFileSync(new URL(name, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  for (const name of ['viewer_drive_script.gs', 'viewer_drive_script_readonly.gs']) {
    const src = load(name);
    assert.ok(src.includes(projSource.trim()), name);
    assert.ok(src.includes("if (key === 'event-candidates') return readEventCandidates();"), name);
    const at = src.indexOf('// BEGIN EVENT_CANDIDATES');
    assert.ok(at > 0 && at < src.indexOf('// BEGIN DAILY_LEARNING'), name);
  }
  for (const tool of ['build_event_candidates.mjs', 'build_daily_learning.mjs', 'build_event_history_share.mjs']) {
    execFileSync(process.execPath, [fileURLToPath(new URL(tool, import.meta.url)), '--check']);
  }

  // 両GASで実際に ?file=event-candidates を動かして同じJSONになること
  const runGas = (name, payloadText) => {
    const shared = {
      getFilesByName: (n) => {
        const list = (n === 'event-candidates.json' && payloadText != null)
          ? [{isTrashed: () => false, getLastUpdated: () => new Date(1000), getSize: () => payloadText.length,
              getBlob: () => ({getDataAsString: () => payloadText})}]
          : [];
        let i = 0;
        return {hasNext: () => i < list.length, next: () => list[i++]};
      },
    };
    const anchor = {
      isTrashed: () => false, getLastUpdated: () => new Date(1000), getSize: () => 2,
      getBlob: () => ({getDataAsString: () => '{}'}),
      getParents: () => { let done = false; return {hasNext: () => !done, next: () => { done = true; return shared; }}; },
    };
    const ctx = {
      DriveApp: {
        getFilesByName: (n) => {
          const list = n === 'database-viewer.json' ? [anchor] : [];
          let i = 0;
          return {hasNext: () => i < list.length, next: () => list[i++]};
        },
        getRootFolder: () => shared,
      },
      LockService: {getScriptLock: () => ({waitLock() {}, releaseLock() {}})},
      ContentService: {MimeType: {JSON: 'json'}, createTextOutput: (body) => ({body, setMimeType() { return this; }})},
      JSON, Date, Object, Array, isNaN, console: {log() {}},
    };
    vm.createContext(ctx);
    vm.runInContext(load(name), ctx);
    return ctx.doGet({parameter: {file: 'event-candidates'}}).body;
  };
  const body = JSON.stringify(fixture());
  const mine = runGas('viewer_drive_script.gs', body);
  const ro = runGas('viewer_drive_script_readonly.gs', body);
  assert.equal(mine, ro);
  assert.ok(!mine.includes('公開しない'));
  // ファイル未作成時はエラーJSON
  assert.match(JSON.parse(runGas('viewer_drive_script_readonly.gs', null)).error, /まだありません/);
});

test('iPhone閲覧ページの shared_events.mjs が event-candidates を許可している', async () => {
  const {fetchShared, SHARED_FILES} = await import('../web/shared_events.mjs');
  assert.ok(SHARED_FILES.includes('event-candidates'));
  const url = 'https://script.google.com/macros/s/AKfycbTEST/exec';
  const calls = [];
  const fake = async (u) => { calls.push(u); return new Response('{"format":"event-candidates"}', {status: 200}); };
  assert.equal(await fetchShared(url, 'event-candidates', fake), '{"format":"event-candidates"}');
  assert.equal(calls[0], url + '?file=event-candidates');
});

test('共有カレンダーの描画：半角カナ正規化・XSSエスケープ・リンク・イベント変更注意・非該当日と旧GAS非表示', () => {
  assert.equal(parseEventCandidates({error: '指定できないファイルです。'}), null);
  assert.equal(parseEventCandidates(null), null);
  assert.equal(nextIsoDay('2026-12-31'), '2027-01-01');

  const doc = projCtx.projectEventCandidates(fixture());
  // 非該当店舗（幸町）は空文字
  assert.equal(eventCandidatesEntry(doc, 'saiwaichou', '2026-12-04'), null);
  assert.equal(eventCandidatesCardHtml(doc, 'saiwaichou', '2026-12-04'), '');

  // P-STATION：半角カナが全角になり、サイトセブンリンクが付き、collapsed=trueは折りたたみになる
  const now = Date.parse('2026-12-04T08:00:00+09:00');
  const psHtml = eventCandidatesCardHtml(doc, 'pscube:c740601:20', '2026-12-04', {
    now,
    records: [{store: 'pscube:c740601:20', rack: 1233, day: '2026-12-03', model_code: '120999'}],
    currentEventName: '整列ドリラー取材',
    headingPrefix: '今日',
  });
  assert.ok(psHtml.includes('L スマスロ東京リベンジャーズ ZF'));
  assert.ok(!/[｡-ﾟ]/.test(psHtml), '半角カナが残らないこと');
  assert.ok(psHtml.includes('https://m.site777.jp/f/D4000.do?pmc=04034001&amp;mdc=120999&amp;dtdd=0&amp;dn=1233'));
  assert.ok(psHtml.includes('<details class="more event-cand-more">'));
  assert.ok(!psHtml.includes('event-cand-stale'));

  // 長町南：XSSエスケープ・半角カナ変換・イベント名変更注意
  const nmHtml = eventCandidatesCardHtml(doc, 'nagamachiminami', '2026-12-04', {
    now,
    currentEventName: '別イベント',
  });
  assert.ok(nmHtml.includes('&lt;バラエティ週&gt;') && !nmHtml.includes('<バラエティ週>'));
  assert.ok(nmHtml.includes('マイジャグラーV&lt;試験&gt;') && !/[｡-ﾟ]/.test(nmHtml));
  assert.ok(nmHtml.includes('event-cand-stale'));
  assert.ok(nmHtml.includes('https://meruhenworld.pt.teramoba2.com/nagamachiminami/standgraph/?rack_no=501&amp;target_date=2026-12-04'));

  // upcomingEventCandidates（今日・明日）
  const up = upcomingEventCandidates(doc, 'pscube:c740601:20', '2026-12-03');
  assert.equal(up.length, 1);
  assert.equal(up[0].when, '明日');

  // dailyPanel の extraTopHtml 差し込み
  const dlDoc = {
    format: 'daily-learning', version: 1, status: '比較中', updated_at: '2026-12-04T00:30:00+09:00',
    days: [{
      target: '2026-12-04', input_day: '2026-12-03', saved_at: '2026-12-04T00:30:00+09:00', version: 'test',
      groups: [{
        store: 'nagamachiminami', name: 'テスト機', active: 'current', status: '維持',
        selected: [['nagamachiminami', '', 'テスト機', 501]], current: [], learned: [],
      }],
    }],
  };
  const panel = dailyPanel(dlDoc, 'nagamachiminami', '2026-12-04', now, ['nagamachiminami'], [], nmHtml);
  assert.ok(panel.indexOf('data-event-candidates') > 0);
  assert.ok(panel.indexOf('data-event-candidates') < panel.indexOf('daily-group'));
});

// 2026-12-05 レビュー③④⑤'の再発防止（共有カレンダー）。
test('共有カレンダー：＊付きの表示名では「変更」と出さず、消したイベントは消したと出す', async () => {
  const {eventLabel} = await import('../../share_viewer/data.mjs');
  const doc = projCtx.projectEventCandidates(fixture());
  const sameDay = {store: 'pscube:c740601:20', day: '2026-12-04', name: '整列ドリラー取材', updated_at: '2026-12-04T09:00:00+09:00'};
  assert.ok(eventLabel(sameDay).endsWith('＊'), '当日入力は＊付きで表示する前提');
  const ok = eventCandidatesCardHtml(doc, 'pscube:c740601:20', '2026-12-04', {currentEventName: sameDay.name});
  assert.ok(!ok.includes('event-cand-stale'));
  const removed = eventCandidatesCardHtml(doc, 'pscube:c740601:20', '2026-12-04', {currentEventName: ''});
  assert.ok(removed.includes('イベントがPC計算のあとで消されています'));
  // app.mjs は eventLabel（＊付き）ではなく名前そのものを渡す。
  const app = readFileSync(fileURLToPath(new URL('../../share_viewer/app.mjs', import.meta.url)), 'utf8');
  assert.ok(!/currentEventName:\s*eventLabel/.test(app));
  assert.ok(app.includes("currentEventName: event?.name ?? ''"));
});

test('共有カレンダー：入力日を出し、日の画面と違う日のデータなら注記する', () => {
  const doc = projCtx.projectEventCandidates(fixture());
  const html = eventCandidatesCardHtml(doc, 'pscube:c740601:20', '2026-12-04', {viewDay: '2026-12-03'});
  assert.ok(html.includes('12/3までのデータ'));
  assert.ok(!html.includes('この日のデータは使っていません'));
  const other = eventCandidatesCardHtml(doc, 'pscube:c740601:20', '2026-12-04', {viewDay: '2026-12-02'});
  assert.ok(other.includes('12/3までのデータで計算しています（この日のデータは使っていません）'));
  const stale = eventCandidatesCardHtml(doc, 'pscube:c740601:20', '2026-12-04', {stale: true});
  assert.ok(stale.includes('最新の読み込みに失敗・保存分'));
});

test('共有カレンダー：イベントがあるのにカードが無い理由（未書き出し・読み込み失敗・PC計算より後）を出し、該当なしは黙る', async () => {
  const {eventCandidatesNoticeHtml, eventCandidatesStatus, eventCandidatesStatusLine} = await import('../../share_viewer/event_candidates.mjs');
  const doc = projCtx.projectEventCandidates(fixture());
  assert.equal(eventCandidatesStatus({status: 'fulfilled', value: doc}), 'ok');
  assert.equal(eventCandidatesStatus({status: 'fulfilled', value: {error: 'イベント別候補の出力はまだありません'}}), 'none');
  assert.equal(eventCandidatesStatus({status: 'fulfilled', value: {error: 'イベント別候補の保存先または形式を確認してください'}}), 'error');
  assert.equal(eventCandidatesStatus({status: 'rejected', reason: new Error('x')}), 'error');
  const ev = (name, at) => ({store: 'saiwaichou', day: '2026-12-05', name, updated_at: at});
  const late = ev('華の日', '2026-12-04T10:00:00+09:00');
  const early = ev('華の日', '2026-12-03T10:00:00+09:00');
  assert.match(eventCandidatesNoticeHtml(doc, 'ok', 'saiwaichou', '2026-12-05', late), /PCの計算（.*）より後に入力されました/);
  assert.equal(eventCandidatesNoticeHtml(doc, 'ok', 'saiwaichou', '2026-12-05', early), '', '該当なしは何も出さない');
  assert.equal(eventCandidatesNoticeHtml(doc, 'ok', 'saiwaichou', '2026-12-05', null), '');
  assert.match(eventCandidatesNoticeHtml(null, 'none', 'saiwaichou', '2026-12-05', early), /PCがまだ注目候補を書き出していません/);
  assert.match(eventCandidatesNoticeHtml(null, 'error', 'saiwaichou', '2026-12-05', early), /読み込めませんでした/);
  // カードがある日は理由の1行を出さない
  assert.equal(eventCandidatesNoticeHtml(doc, 'none', 'pscube:c740601:20', '2026-12-04', ev('整列ドリラー取材', '2026-12-05T00:00:00+09:00')), '');
  assert.match(eventCandidatesStatusLine(doc, 'ok'), /PC計算/);
  assert.match(eventCandidatesStatusLine(doc, 'error'), /最新の読み込みに失敗/);
  assert.match(eventCandidatesStatusLine(null, 'none'), /まだ書き出していません/);
});

// 2026-12-05 レビュー⑩⑪の再発防止（店舗別入力日・正規化統一・AM6時切替・重複整理・最新再読込）。
test('GAS射影・共有カレンダー：店舗別の input_day / generated_at を通し、旧形式とも後方互換で描画する', () => {
  const payload = fixture();
  payload.days[0].input_day = '2026-12-03';
  payload.days[0].generated_at = '2026-12-04T00:35:00+09:00';
  payload.days[0].stores[0].input_day = '2026-12-03';
  payload.days[0].stores[0].generated_at = '2026-12-04T00:35:00+09:00';
  payload.days[0].stores[1].input_day = '2026-12-02';
  payload.days[0].stores[1].generated_at = '2026-12-03T23:50:00+09:00';

  const out = projCtx.projectEventCandidates(payload);
  assert.equal(out.days[0].stores[1].input_day, '2026-12-02');
  assert.equal(out.days[0].stores[1].generated_at, '2026-12-03T23:50:00+09:00');

  const nm = eventCandidatesEntry(out, 'nagamachiminami', '2026-12-04');
  assert.equal(nm.inputDay, '2026-12-02');
  assert.equal(nm.generatedAt, '2026-12-03T23:50:00+09:00');
  const html = eventCandidatesCardHtml(out, 'nagamachiminami', '2026-12-04', {viewDay: '2026-12-03'});
  assert.ok(html.includes('12/2までのデータで計算しています（この日のデータは使っていません）'));
  assert.ok(html.includes('23:50'));

  // 不正な店舗別 input_day / generated_at は拒否
  const badStoreDay = fixture();
  badStoreDay.days[0].stores[0].input_day = '2026/12/03';
  assert.throws(() => projCtx.projectEventCandidates(badStoreDay));
  const badStoreGen = fixture();
  badStoreGen.days[0].stores[0].generated_at = '2026-12-04T00:35:00';
  assert.throws(() => projCtx.projectEventCandidates(badStoreGen));
});

test('共有カレンダー：共通のイベント名正規化・AM6時切替・極シリーズ注意・重複整理・最新再読込が揃っている', async () => {
  const {normEventName, eventTrendNotes} = await import('../../share_viewer/data.mjs');
  const {eventCandidatesTodayJst, eventCandidatesNoticeHtml} = await import('../../share_viewer/event_candidates.mjs');
  const {openDailyLearning} = await import('../../share_viewer/daily_learning.mjs');

  // PC・閲覧ページと完全一致する共通ベクトル
  assert.equal(normEventName('整列ドリラー取材＊'), normEventName('整列ドリラー取材'));
  assert.equal(normEventName(' ＊4大おススメ＊ '), normEventName('4大オススメ'));
  assert.equal(normEventName('RE evolution'), normEventName('ｒｅ　ｅｖｏｌｕｔｉｏｎ'));
  assert.equal(normEventName('ﾏｲｼﾞｬｸﾞﾗｰⅤ'), normEventName('マイジャグラーV'));
  assert.equal(normEventName('華の日＊'), '華ノ日');
  assert.equal(normEventName('極＊'), '極');
  assert.equal(normEventName('  ＊＊  '), '');
  assert.notEqual(normEventName('A+B'), normEventName('AB'));

  // 日本時間 AM6:00 切替
  assert.equal(eventCandidatesTodayJst(Date.parse('2026-12-05T05:59:59+09:00')), '2026-12-04');
  assert.equal(eventCandidatesTodayJst(Date.parse('2026-12-05T06:00:00+09:00')), '2026-12-05');

  // 末尾＊付き・P-STATION極シリーズの参考メモ
  assert.ok(eventTrendNotes('saiwaichou', '2026-12-04', '華の日＊').some(n => n.tag.includes('華の日')));
  assert.ok(eventTrendNotes('nagamachiminami', '2026-12-04', '4大おススメ＊').some(n => n.tag.includes('4大おススメ')));
  assert.ok(eventTrendNotes('pscube:c740601:20', '2026-12-04', '極＊').some(n => n.tag.includes('極シリーズ')));

  // caveat 空のときのフォールバックと、エラー文言統一、stale 単体表示
  const minimal = projCtx.projectEventCandidates(fixture());
  minimal.days[0].generated_at = '';
  minimal.days[0].input_day = '';
  minimal.days[0].stores[0].caveat = '';
  const staleHtml = eventCandidatesCardHtml(minimal, 'pscube:c740601:20', '2026-12-04', {stale: true});
  assert.ok(staleHtml.includes('最新の読み込みに失敗・保存分'));
  assert.ok(staleHtml.includes('過去の記録に基づく参考候補です'));
  const errNotice = eventCandidatesNoticeHtml(null, 'error', 'saiwaichou', '2026-12-04', {name: '華の日'});
  assert.ok(errNotice.includes('次に読み込むときにまた試します'));

  // openDailyLearning が loadExtra を並列実行し、loadExtra の失敗で日次学習表示を壊さないこと
  let extraCalls = 0;
  const dlDoc = {
    format: 'daily-learning', version: 1, status: '比較中', updated_at: '2026-12-04T00:30:00+09:00',
    days: [{target: '2026-12-04', input_day: '2026-12-03', saved_at: '2026-12-04T00:30:00+09:00', version: 't', groups: []}],
  };
  const makeEl = () => ({
    className: '', innerHTML: '', textContent: '', tabIndex: 0,
    setAttribute() {}, append() {}, showModal() {}, close() {}, remove() {}, addEventListener() {},
    querySelector: () => ({onclick: null, onchange: null}),
  });
  const created = [];
  const prevDoc = globalThis.document;
  globalThis.document = {
    createElement: () => { const el = makeEl(); created.push(el); return el; },
    body: {append() {}},
  };
  try {
    await openDailyLearning({
      load: async () => dlDoc,
      loadExtra: async () => { extraCalls += 1; throw new Error('network'); },
      store: 'nagamachiminami',
      target: '2026-12-04',
      stores: ['nagamachiminami'],
      extraTop: () => '<div data-extra-ok></div>',
    });
  } finally {
    if (prevDoc === undefined) delete globalThis.document;
    else globalThis.document = prevDoc;
  }
  assert.equal(extraCalls, 1);
  assert.ok(created[1].innerHTML.includes('data-extra-ok'));

  // app.mjs が重複除外・AM6時切替・リンク切替時リセット・日次学習シート並列再読込を配線していること
  const app = readFileSync(fileURLToPath(new URL('../../share_viewer/app.mjs', import.meta.url)), 'utf8');
  assert.ok(app.includes('eventCandidatesTodayJst()'));
  assert.ok(app.includes('!eventCandidatesEntry(state.eventCandidates, state.store, it.day)'));
  assert.ok(app.includes('loadExtra:()=>refreshEventCandidatesForSheet('));
  assert.ok(app.includes('state.eventCandidates=null; state.eventCandidatesStatus=null;'));
});
