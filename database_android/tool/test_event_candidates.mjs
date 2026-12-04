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
