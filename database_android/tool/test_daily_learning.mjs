import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import vm from 'node:vm';
import test from 'node:test';
import {dailyPanel, dailyStale, dailyView, defaultDailyTarget, loadDailyLearning, openDailyLearning, validateDailyLearning} from '../../share_viewer/daily_learning.mjs';

const fixture=()=>({format:'daily-learning',version:1,status:'比較中',updated_at:'2026-11-11T07:30:00+09:00',
  inputs:{private:'公開しない'},models:{private:'公開しない'},days:[{target:'2026-11-11',input_day:'2026-11-10',
    saved_at:'2026-11-11T07:30:00+09:00',version:'test',groups:[{store:'nagamachiminami',name:'<試験>',active:'current',
      status:'改善未確認',selected:[['nagamachiminami','','<試験>',101]],current:[],learned:[],private:'公開しない'}]}]});
const source=readFileSync(new URL('./daily_learning_projection.js',import.meta.url),'utf8').replace(/\r\n/g,'\n');
const context=vm.createContext({});vm.runInContext(source,context);
test('公開項目だけに限定し形式と日時表記を検査する（閲覧側の時間帯拒否なし）',()=>{
  const out=context.projectDailyLearning(fixture());
  assert.ok(!JSON.stringify(out).includes('公開しない'));
  const raw=fixture();raw.days[0].saved_at='2026-11-11T07:30:00';
  assert.throws(()=>context.projectDailyLearning(raw));
  // 2026-11-25 利用者の決定で閲覧側の保存時間帯チェックを撤廃（タイムゾーン付き日時形式のみ検査）。
  for(const [stamp,ok] of [['2026-11-10T23:30:00+09:00',true],['2026-11-10T23:29:59+09:00',true],['2026-11-11T00:00:00+09:00',true],
      ['2026-11-11T08:00:00+09:00',true],['2026-11-11T15:30:00+09:00',true],['2026-11-11T23:30:00+09:00',true],
      ['2026-11-10T14:30:00Z',true],['2026-11-11T07:30:00',false],['not-a-date',false],['',false]]) {
    const night=fixture();night.days[0].saved_at=stamp;
    if(ok) assert.equal(context.projectDailyLearning(night).days[0].groups[0].saved_at,stamp);
    else assert.throws(()=>context.projectDailyLearning(night),undefined,stamp);
    if(ok) assert.ok(text(dailyPanel(night,'nagamachiminami','2026-11-11')).includes('101番'),stamp);
    else assert.throws(()=>dailyPanel(night,'nagamachiminami','2026-11-11'),undefined,stamp);
  }
  assert.throws(()=>context.projectDailyLearning({}));
});
const text=html=>html.replace(/<[^>]+>/g,'');
test('共有ページの対象日・方式・候補・欠測・文字を検査する',()=>{
  const html=dailyPanel(fixture(),'nagamachiminami','2026-11-11');
  assert.ok(text(html).includes('採用中 従来方式')&&text(html).includes('101番'));
  assert.ok(html.includes('&lt;試験&gt;')&&!html.includes('<試験>'));
  assert.ok(dailyPanel(fixture(),'saiwaichou','2026-11-11').includes('保存済み候補はありません'));
});
// 2026-11-14 利用者「各台番号をタップした際に当日のデータへ飛ぶように」：台番号はサイトのその台・対象日のページを別タブで開く。
test('台番号はサイトのその台・対象日のページへのリンク',async()=>{
  const {dailyRackUrl}=await import('../../share_viewer/daily_learning.mjs');
  const now=Date.parse('2026-11-14T10:00:00+09:00');
  assert.equal(dailyRackUrl('nagamachiminami',1162,'2026-11-14',now),'https://meruhenworld.pt.teramoba2.com/nagamachiminami/standgraph/?rack_no=1162&target_date=2026-11-14');
  assert.equal(dailyRackUrl('saiwaichou','710','2026-11-13',now),'https://meruhenworld.pt.teramoba2.com/saiwaichou/standgraph/?rack_no=710&target_date=2026-11-13');
  // P-STATION：サイトセブンの台の「出玉詳細」（2026-11-15 利用者「P-STATIONのリンクはP'SCUBEではなくサイトセブンにしてほしい」）。
  // 形は利用者の窓の大当り一覧の控え（D4000.do?pmc=04034001&mdc=120141&dtdd=0&dn=1286）と同じ。dtdd は日本時間3時切り替えの何日前。
  const models=new Map([[1286,'120141']]);
  const site777=(day,at=now)=>dailyRackUrl('pscube:c740601:20',1286,day,at,models);
  assert.equal(site777('2026-11-14'),'https://m.site777.jp/f/D4000.do?pmc=04034001&mdc=120141&dtdd=0&dn=1286');
  assert.equal(site777('2026-11-13'),'https://m.site777.jp/f/D4000.do?pmc=04034001&mdc=120141&dtdd=1&dn=1286');
  assert.equal(site777('2026-11-15'),'https://m.site777.jp/f/D4000.do?pmc=04034001&mdc=120141&dtdd=0&dn=1286','翌日の分は今日の分を開く');
  assert.equal(site777('2026-11-13',Date.parse('2026-11-14T02:30:00+09:00')),'https://m.site777.jp/f/D4000.do?pmc=04034001&mdc=120141&dtdd=0&dn=1286','3時までは前の営業日');
  assert.equal(site777('2026-11-08'),'https://m.site777.jp/f/D4000.do?pmc=04034001&mdc=120141&dtdd=6&dn=1286');
  // サイトが見せるのは8日分（0〜7日前。2026-11-07 に利用者の窓で 10/30〜11/6 を確認。PCの取り込みと同じ）。2026-11-15 レビューで7日分から直した。
  assert.equal(site777('2026-11-07'),'https://m.site777.jp/f/D4000.do?pmc=04034001&mdc=120141&dtdd=7&dn=1286');
  assert.equal(site777('2026-11-06'),null,'サイトが見せる8日分より古い日はリンクにしない');
  // 形だけ合う実在しない日は、dtdd=NaN のリンクにしない（2026-11-15 レビュー）。
  for(const day of ['2026-13-01','2026-11-00','2026-00-10']) assert.equal(site777(day),null,day);
  assert.equal(dailyRackUrl('pscube:c740601:20',1287,'2026-11-14',now,models),null,'機種の番号が分からない台はリンクにしない');
  assert.equal(dailyRackUrl('pscube:c740601:20',1286,'2026-11-14',now),null);
  assert.ok(!site777('2026-11-14').includes('pscube.jp'),'P’s CUBEへは飛ばさない');
  // 機種の番号は、その台のいちばん新しいサイトセブンの記録の出典URLから引く（入れ替えた台は新しい機種）。
  const {site777ModelCode}=await import('../../share_viewer/data.mjs');
  const src=mdc=>`https://m.site777.jp/f/D3300.do?pmc=04034001&urt=2000&mdc=${mdc}&bn=1&soc=1&sw=1&pan=1&dtdd=0`;
  assert.equal(site777ModelCode({source_site:'site777',source_url:src('120141')}),'120141');
  for(const raw of [{source_site:'anaslo',source_url:src('1')},{source_site:'site777',source_url:'https://example.com/?mdc=1'},{source_site:'site777',source_url:src('1x')},{}])
    assert.equal(site777ModelCode(raw),null);
  const {rackModelCodes}=await import('../../share_viewer/daily_learning.mjs');
  const rows=[{store:'pscube:c740601:20',rack:1286,day:'2026-11-10',model_code:'111'},{store:'pscube:c740601:20',rack:1286,day:'2026-11-12',model_code:'120141'},
    {store:'pscube:c740601:20',rack:1286,day:'2026-11-11',model_code:'222'},{store:'pscube:c740601:20',rack:1300,day:'2026-11-12',model_code:null},
    {store:'saiwaichou',rack:1286,day:'2026-11-13',model_code:'999'}];
  assert.deepEqual([...rackModelCodes(rows,'pscube:c740601:20')],[[1286,'120141']]);
  const pstation=fixture();pstation.days[0].groups[0].store='pscube:c740601:20';pstation.days[0].groups[0].selected=[['pscube:c740601:20','20','試験',1286]];
  const linked=dailyPanel(pstation,'pscube:c740601:20','2026-11-11',now,undefined,[{store:'pscube:c740601:20',rack:1286,day:'2026-11-12',model_code:'120141'}]);
  assert.ok(linked.includes('href="https://m.site777.jp/f/D4000.do?pmc=04034001&amp;mdc=120141&amp;dtdd=3&amp;dn=1286"'),linked);
  assert.ok(linked.includes('aria-label="1286番の11月11日（水）のデータをサイトで開く"'),linked);
  // 翌日候補（対象日が今日より先）は今日の分を開くので、読み上げの文も今日の日付にする（2026-11-15 レビュー）。
  Object.assign(pstation.days[0],{target:'2026-11-15',input_day:'2026-11-14',saved_at:'2026-11-14T23:45:00+09:00'});
  const tomorrow=dailyPanel(pstation,'pscube:c740601:20','2026-11-15',now,undefined,[{store:'pscube:c740601:20',rack:1286,day:'2026-11-12',model_code:'120141'}]);
  assert.ok(tomorrow.includes('dtdd=0&amp;dn=1286'),tomorrow);
  assert.ok(tomorrow.includes('aria-label="1286番の11月14日（土）のデータをサイトで開く"'),tomorrow);
  const {dailyRackLinkDay}=await import('../../share_viewer/daily_learning.mjs');
  assert.equal(dailyRackLinkDay('pscube:c740601:20','2026-11-15',now),'2026-11-14');
  assert.equal(dailyRackLinkDay('pscube:c740601:20','2026-11-12',now),'2026-11-12');
  assert.equal(dailyRackLinkDay('saiwaichou','2026-11-15',now),'2026-11-15','メルヘンは対象日のページを開く');
  for(const [store,rack,day] of [['unknown',1,'2026-11-14'],['saiwaichou',0,'2026-11-14'],['saiwaichou','1"x','2026-11-14'],['saiwaichou',1.5,'2026-11-14'],['saiwaichou',1,'11/14']])
    assert.equal(dailyRackUrl(store,rack,day,now),null,`${store} ${rack} ${day}`);
  const html=dailyPanel(fixture(),'nagamachiminami','2026-11-11',now);
  // 四角全体を押せるよう、リンクのある台は li の余白をリンク側へ移す（2026-11-14 利用者「おしやすいように」）。
  assert.ok(html.includes('<li class="daily-rack-linked"><a class="daily-rack-link" href="https://meruhenworld.pt.teramoba2.com/nagamachiminami/standgraph/?rack_no=101&amp;target_date=2026-11-11" target="_blank" rel="noopener noreferrer"'));
  assert.ok(text(html).includes('101番'));
  // 知らない店舗の候補はリンクにせず、台番号だけ出す。
  const other=fixture();other.days[0].groups[0].store='other';other.days[0].groups[0].selected=[['other','','<試験>',5]];
  const plain=dailyPanel(other,'other','2026-11-11',now);
  assert.ok(text(plain).includes('5番')&&!plain.includes('daily-rack-link'));
});
// 2026-11-12：4画面で同じ順・意味にそろえた表示。保存済みの台と順番をそのまま出し、候補数は表示中の候補から数える。
const many=()=>({format:'daily-learning',version:1,updated_at:'2026-11-12T00:30:00+09:00',
  status:'長町南：11/12の事前予測は保存済みです／幸町：処理失敗（原本DBを読めません）。従来方式を使用してください／P-STATION：取り込み待ち：P-STATIONの確定前データが残っています／同期先未設定または利用不可',
  days:[{target:'2026-11-12',input_day:'2026-11-11',saved_at:'2026-11-12T00:02:00+09:00',groups:[
    {store:'nagamachiminami',name:'L MHRｻﾝﾌﾞﾚｲｸXA',active:'learned',status:'改善を確認して採用中',saved_at:'2026-11-12T00:02:00+09:00',
      selected:[['nagamachiminami','','L MHRｻﾝﾌﾞﾚｲｸXA',1162],['nagamachiminami','','L MHRｻﾝﾌﾞﾚｲｸXA',1157]]},
    {store:'nagamachiminami',name:'とても長い機種名の表示を確かめるための試験機・スーパーロングネームエディション',active:'current',status:'学習済み・将来成績を比較中',
      selected:[['nagamachiminami','','とても長い機種名の表示を確かめるための試験機・スーパーロングネームエディション',7]]},
    {store:'nagamachiminami',name:'バラエティ',active:'current',status:'学習データ不足・従来方式',
      selected:[['nagamachiminami','','機種A',301],['nagamachiminami','','機種B',305]]},
    {store:'saiwaichou',name:'試験機',active:'current',status:'x',selected:[['saiwaichou','','試験機',1]]}]}]});
test('候補数・台の順番・採用方式・注意の振り分けが4画面の取り決めどおり',async()=>{
  const {dailyView,dailyStatusParts,dailyDateLabel,dailyTime}=await import('../../share_viewer/daily_learning.mjs');
  const now=Date.parse('2026-11-12T07:00:00+09:00');
  const v=dailyView(many(),'nagamachiminami','2026-11-12',now);
  assert.equal(v.count,5);
  assert.equal(v.scope,'2機種とバラエティ');
  assert.deepEqual(v.groups.map(g=>g.racks.map(r=>r.rack)),[[1162,1157],[7],[301,305]]);   // 保存した順のまま
  assert.deepEqual(v.groups[2].racks.map(r=>r.machine),['機種A','機種B']);                     // バラエティだけ台ごとの機種名
  assert.equal(v.groups[0].racks[0].machine,null);
  assert.deepEqual(v.groups.map(g=>g.learned),[true,false,false]);
  assert.deepEqual(v.alerts,['同期先未設定または利用不可']);                                      // ほかの店の失敗は、この店の注意にしない
  assert.deepEqual(dailyStatusParts(many().status,'saiwaichou').mine,['処理失敗（原本DBを読めません）。従来方式を使用してください']);
  assert.ok(dailyView(many(),'saiwaichou','2026-11-12',now).alerts[0].startsWith('処理失敗'));
  const html=dailyPanel(many(),'nagamachiminami','2026-11-12',now,['nagamachiminami','saiwaichou']);
  const plain=text(html);
  assert.ok(plain.includes('5台')&&plain.includes('採用中 日次学習版')&&plain.includes('採用中 従来方式'));
  assert.ok(plain.includes('L MHRサンブレイクXA'),'半角カナは全角にそろえる');
  assert.ok(!plain.includes('ｻﾝﾌﾞﾚｲｸ'));
  assert.ok(html.indexOf('data-learning-store')<html.indexOf('daily-alerts')&&html.indexOf('daily-alerts')<html.indexOf('daily-summary')
    &&html.indexOf('daily-summary')<html.indexOf('daily-group')&&html.lastIndexOf('daily-group')<html.indexOf('処理状況・日次学習について'));
  assert.ok(!html.includes('P-STATION</option>'),'共有ページで見られない店舗は選べない');
  assert.ok(/<details class="more daily-more"><summary>採用方式の説明・保存時刻/.test(html));
  assert.ok(!/<details[^>]*open/.test(html),'説明は閉じた状態');
  assert.ok(!/class="data-warning[^"]*"[^>]*>[^]*<details/.test(html.slice(0,html.indexOf('daily-summary'))),'注意は折りたたまない');
  assert.equal(dailyDateLabel('2026-11-12'),'11月12日（木）');
  assert.equal(dailyTime('2026-11-11T15:02:00Z'),'11月12日 0:02');
  // 過去日・未更新・候補なし
  const later=Date.parse('2026-11-14T09:00:00+09:00');
  const old=dailyView(many(),'nagamachiminami','2026-11-12',later).alerts.join('');
  assert.ok(old.includes('過去の対象日')&&old.includes('11月14日（土）の分の処理結果は届いていません'));
  const none=dailyView(many(),'pscube:c740601:20','2026-11-12',now);
  assert.equal(none.count,0);
  assert.ok(none.alerts.some(a=>a.includes('取り込み待ち'))&&none.alerts.some(a=>a.includes('保存済み候補はありません')));
  assert.ok(text(dailyPanel(many(),'pscube:c740601:20','2026-11-12',now)).includes('候補なし'));
});
test('最初に開く対象日は23:30から翌日、古い処理結果には注意を出す（2026-11-12）',()=>{
  const at=s=>Date.parse(s);
  assert.equal(defaultDailyTarget(at('2026-11-11T23:29:59+09:00')),'2026-11-11');
  assert.equal(defaultDailyTarget(at('2026-11-11T23:30:00+09:00')),'2026-11-12');
  assert.equal(defaultDailyTarget(at('2026-11-12T07:59:00+09:00')),'2026-11-12');
  assert.equal(defaultDailyTarget(at('2026-12-31T23:45:00+09:00')),'2027-01-01');
  const doc=fixture();
  assert.ok(dailyPanel(doc,'nagamachiminami','2026-11-11',at('2026-11-20T09:00:00+09:00')).includes('11月20日（金）の分の処理結果は届いていません'));
  assert.ok(!dailyPanel(doc,'nagamachiminami','2026-11-11',Date.parse(doc.updated_at)).includes('処理結果は届いていません'));
  // 2026-11-12：前の晩の23:30台に保存した候補に、0時を過ぎると「本日の処理結果は届いていません」と出ていた。
  // 最終処理の「日付」ではなく、最初に開く対象日の保存時間帯（その前日の23:30から）に入ってから届いたかで決める。
  const saved='2026-11-12T23:40:00+09:00';
  for(const now of ['2026-11-12T23:45:00+09:00','2026-11-13T00:10:00+09:00','2026-11-13T07:00:00+09:00','2026-11-13T15:00:00+09:00','2026-11-13T23:29:00+09:00'])
    assert.equal(dailyStale(saved,at(now)),false,now);
  assert.equal(dailyStale(saved,at('2026-11-13T23:30:00+09:00')),true);
  assert.equal(dailyStale('2026-11-12T08:10:00+09:00',at('2026-11-13T06:00:00+09:00')),true);
  assert.equal(dailyStale('2026-11-12T23:29:59+09:00',at('2026-11-12T23:45:00+09:00')),true);
  assert.equal(dailyStale('2026-11-12T14:40:00Z',at('2026-11-13T06:00:00+09:00')),false);
  for(const broken of ['',null,undefined,'x']) assert.equal(dailyStale(broken,at('2026-11-13T06:00:00+09:00')),true);
  const night=fixture();night.updated_at=saved;night.days[0].target='2026-11-13';night.days[0].saved_at=saved;
  assert.ok(!dailyPanel(night,'nagamachiminami','2026-11-13',at('2026-11-13T06:00:00+09:00')).includes('届いていません'));
});
test('両Googleスクリプトの生成物と元コードが一致する',()=>{
  for(const name of ['viewer_drive_script.gs','viewer_drive_script_readonly.gs']) {
    const text=readFileSync(new URL(name,import.meta.url),'utf8').replace(/\r\n/g,'\n');
    assert.ok(text.includes(source.trim()));
    assert.ok(text.includes("if (key === 'daily-learning' || key === 'daily-learning-v2') return readDailyLearning(key === 'daily-learning-v2');"));
    // 日次学習の部分は、履歴・日別読み込みの生成範囲より前に置く（末尾に置くと、ほかの生成が消す。2026-11-11）。
    const at=text.indexOf('// BEGIN DAILY_LEARNING');
    assert.ok(at>0 && at<text.indexOf('// BEGIN EVENT_HISTORY_SHARED') && at<text.indexOf('// BEGIN GENERATED VIEWER PARTS'));
    assert.equal(text.split('// BEGIN DAILY_LEARNING').length,2);
  }
  // 3つの生成スクリプトのどれで作り直しても変わらない（片方が、もう片方の部分を消さない）。
  for(const tool of ['build_daily_learning.mjs','build_event_history_share.mjs'])
    execFileSync(process.execPath,[fileURLToPath(new URL(tool,import.meta.url)),'--check']);
});
test('iPhoneの閲覧ページが日次学習をGoogleへ問い合わせられる（読める一覧に入っている）',async()=>{
  // 2026-11-12：shared_events.mjs の SHARED_FILES に 'daily-learning' が無く、iPhoneでは Google へ問い合わせる前に
  // 「読み込み先が不正です」で止まり、画面は「日次学習を読み込めません」になった。Dart の画面の試験は読み込みを
  // 差し替えるので気づけなかった。閲覧ページ（lib/）が fetchSharedEvents に渡す名前をすべて、ここで実際に通す。
  const {fetchShared,SHARED_FILES}=await import('../web/shared_events.mjs');
  const url='https://script.google.com/macros/s/AKfycbTEST/exec', calls=[];
  const fake=async(u)=>{calls.push(u);return new Response('{"format":"daily-learning"}',{status:200});};
  assert.equal(await fetchShared(url,'daily-learning',fake),'{"format":"daily-learning"}');
  assert.equal(await fetchShared(url,'daily-learning-v2',fake),'{"format":"daily-learning"}');
  assert.deepEqual(calls,[url+'?file=daily-learning',url+'?file=daily-learning-v2']);
  const lib=new URL('../lib/',import.meta.url);
  const names=new Set();
  for(const name of (await import('node:fs')).readdirSync(lib)) {
    const text=readFileSync(new URL(name,lib),'utf8');
    for(const m of text.matchAll(/fetchSharedEvents\(\s*[\w.]+,\s*'([\w-]+)'\s*\)/g)) names.add(m[1]);
  }
  assert.ok(names.has('daily-learning')&&names.has('daily-learning-v2')&&names.size>=7,[...names].join(','));
  for(const name of names) assert.ok(SHARED_FILES.includes(name),`${name} が SHARED_FILES に無い`);
});

// 2026-12-11 ベガス名掛丁を日次学習に加えた（利用者「今日からはじめていって」）。
const withVegas=()=>{const raw=fixture();raw.days[0].groups.push({store:'vegasnakakecho',name:'ﾏｲｼﾞｬｸﾞﾗｰV',active:'current',
  status:'学習データ不足・従来方式',selected:[['vegasnakakecho','','ﾏｲｼﾞｬｸﾞﾗｰV',525]],current:[['vegasnakakecho','','ﾏｲｼﾞｬｸﾞﾗｰV',525]],learned:[]});return raw;};
const makeGroup=(store,n)=>({store,name:`機種${n}`,active:'current',status:'従来方式',
  selected:[[store,'',`機種${n}`,n]],current:[[store,'',`機種${n}`,n]],learned:[]});

test('#11：4店＋知らない5店目を両方の読み方に通して止まらない。組の形が壊れていればエラー',()=>{
  const raw=withVegas();
  raw.days[0].groups.push(
    makeGroup('saiwaichou',201),
    makeGroup('pscube:c740601:20',301),
    // 知らない5店目は中身が将来形式でも止めずに読み飛ばす。
    {store:'futurestore',name:null,active:'v2-only',selected:'not-array'},
  );
  const legacy=context.projectDailyLearning(raw);
  assert.deepEqual([...legacy.days[0].groups.map(g=>g.store)],['nagamachiminami','saiwaichou','pscube:c740601:20']);
  const v2=context.projectDailyLearning(raw,true);
  assert.deepEqual([...v2.days[0].groups.map(g=>g.store)],['nagamachiminami','vegasnakakecho','saiwaichou','pscube:c740601:20']);
  assert.ok(!JSON.stringify(v2).includes('公開しない'));
  // 許可リスト内の店で台や形が壊れていれば止める。
  const broken=withVegas();broken.days[0].groups[1].selected=[['saiwaichou','','x',1]];
  assert.throws(()=>context.projectDailyLearning(broken,true));
  // 組の形そのものが壊れている（null・配列・store欠損・空文字・非文字列）は両方で止める。
  for(const badGroup of [null,['bad'],{name:'x'},{store:''},{store:123}]) {
    const bad=withVegas();bad.days[0].groups.push(badGroup);
    assert.throws(()=>context.projectDailyLearning(bad,false),undefined,JSON.stringify(badGroup));
    assert.throws(()=>context.projectDailyLearning(bad,true),undefined,JSON.stringify(badGroup));
  }
});

test('#14：許可リストで外したあとに400組を検査する（旧店1＋名掛丁400／旧店1＋知らない店400／1201組）',()=>{
  const withManyVegas=fixture();
  withManyVegas.days[0].groups=[makeGroup('nagamachiminami',1),...Array.from({length:400},(_,i)=>makeGroup('vegasnakakecho',i+10))];
  const legacyOnly=context.projectDailyLearning(withManyVegas,false);
  assert.equal(legacyOnly.days[0].groups.length,1);
  assert.equal(legacyOnly.days[0].groups[0].store,'nagamachiminami');
  assert.throws(()=>context.projectDailyLearning(withManyVegas,true),'v2は401組なので400組上限で止める');

  const withManyUnknown=fixture();
  withManyUnknown.days[0].groups=[makeGroup('nagamachiminami',1),...Array.from({length:400},(_,i)=>makeGroup('futurestore',i+10))];
  assert.equal(context.projectDailyLearning(withManyUnknown,false).days[0].groups.length,1);
  assert.equal(context.projectDailyLearning(withManyUnknown,true).days[0].groups.length,1);

  const tooManyRaw=fixture();
  tooManyRaw.days[0].groups=[makeGroup('nagamachiminami',1),...Array.from({length:1200},(_,i)=>makeGroup('futurestore',i+10))];
  assert.throws(()=>context.projectDailyLearning(tooManyRaw,false),'外す前の暴走上限1200組超は止める');
  assert.throws(()=>context.projectDailyLearning(tooManyRaw,true));
});

test('#15：古い形式のstatusから名掛丁と知らない店の節だけを外し、全店共通の文は残す',()=>{
  const raw=withVegas();
  raw.days[0].groups.push({store:'futurestore',future:true});
  raw.status=[
    '長町南：12/11の事前予測は保存済みです',
    'ベガス名掛丁：取り込み待ち：前日データが不足しています',
    'vegasnakakecho：処理失敗（x）',
    'futurestore：取り込み待ち：テスト',
    '同期先未設定または利用不可',
    '結果の記録で処理失敗（y）。次の実行でやり直します',
  ].join('／');
  const legacy=context.projectDailyLearning(raw,false);
  assert.equal(legacy.status,'長町南：12/11の事前予測は保存済みです／同期先未設定または利用不可／結果の記録で処理失敗（y）。次の実行でやり直します');
  // 古い3店画面の分類（0281dd4 相当）に通しても、名掛丁の文が全店共通の注意に入らず、同期失敗・全体エラーだけが残る。
  const oldStores={nagamachiminami:'長町南',saiwaichou:'幸町','pscube:c740601:20':'P-STATION'};
  const oldPrefixes=Object.entries(oldStores).flatMap(([id,name])=>[id+'：',name+'：']);
  const oldGeneral=legacy.status.split('／').map(s=>s.trim()).filter(Boolean)
    .filter(p=>!oldPrefixes.some(pre=>p.startsWith(pre)));
  assert.deepEqual(oldGeneral,['同期先未設定または利用不可','結果の記録で処理失敗（y）。次の実行でやり直します']);
  // v2 では名掛丁の節を残し、知らない店（futurestore）だけ外す。
  const v2=context.projectDailyLearning(raw,true);
  assert.ok(v2.status.includes('ベガス名掛丁：取り込み待ち：前日データが不足しています'));
  assert.ok(v2.status.includes('vegasnakakecho：処理失敗（x）'));
  assert.ok(!v2.status.includes('futurestore：'));
  assert.ok(v2.status.includes('同期先未設定または利用不可'));
  // 全部外れて空文字になっても表示側で安全に扱える。
  const onlyVegas=withVegas();
  onlyVegas.status='ベガス名掛丁：12/11の事前予測を固定保存しました';
  const emptyStatus=context.projectDailyLearning(onlyVegas,false);
  assert.equal(emptyStatus.status,'');
  assert.ok(dailyPanel(emptyStatus,'nagamachiminami','2026-11-11').includes('処理状況の記録はありません'));
});

test('#12：共有カレンダーはv2を表示側と同じ検査に通し、不合格は今までの読み方へ戻り、正常なdays:[]は戻らない',async()=>{
  const base='https://script.google.com/macros/s/AKfycbTEST/exec';
  const v2Doc=context.projectDailyLearning(withVegas(),true);
  const legacyDoc=context.projectDailyLearning(withVegas(),false);
  const emptyDaysDoc={format:'daily-learning',version:1,updated_at:'2026-12-11T00:40:00+09:00',status:'保存済み',days:[]};
  // 正常な v2 と正常な days: [] は戻らない（1回だけ要求）。
  for(const ok of [v2Doc,emptyDaysDoc]) {
    const calls=[];
    const getJson=async u=>{calls.push(u);return ok;};
    const out=await loadDailyLearning(getJson,base);
    assert.deepEqual(calls,[base+'?file=daily-learning-v2']);
    assert.equal(out,ok);
    assert.doesNotThrow(()=>dailyView(out,'nagamachiminami','2026-11-11'));
  }
  // 不合格の v2 はすべて今までの読み方へ戻る。
  const badDaysMissing=structuredClone(v2Doc);delete badDaysMissing.days;
  const badStatusMissing=structuredClone(v2Doc);delete badStatusMissing.status;
  const badUpdatedMissing=structuredClone(v2Doc);delete badUpdatedMissing.updated_at;
  const badTarget=structuredClone(v2Doc);badTarget.days[0].target='bad-day';
  const badGroupStore=structuredClone(v2Doc);badGroupStore.days[0].groups[0].store='';
  const badGroupActive=structuredClone(v2Doc);badGroupActive.days[0].groups[0].active='broken';
  const badGroupStamp=structuredClone(v2Doc);badGroupStamp.days[0].groups[0].saved_at='2026-11-11T07:30:00';
  const badGroupRack=structuredClone(v2Doc);badGroupRack.days[0].groups[0].selected=[['saiwaichou','','<試験>',101]];
  const badCases=[
    {error:'指定できないファイルです。'},
    '',
    null,
    'not-json',
    new Error('失敗'),
    {...structuredClone(v2Doc),version:2},
    badDaysMissing,
    badStatusMissing,
    badUpdatedMissing,
    badTarget,
    badGroupStore,
    badGroupActive,
    badGroupStamp,
    badGroupRack,
  ];
  for(const first of badCases) {
    const calls=[];
    const getJson=async u=>{
      calls.push(u);
      if(calls.length===1){if(first instanceof Error)throw first;return first;}
      return legacyDoc;
    };
    const out=await loadDailyLearning(getJson,base);
    assert.deepEqual(calls,[base+'?file=daily-learning-v2',base+'?file=daily-learning']);
    assert.equal(out,legacyDoc);
    if(!(first instanceof Error)) assert.throws(()=>validateDailyLearning(first));
  }
});

test('#13：共有ページに対象店が無い（5スロのみ）ならloadを呼ばず案内を出し、幸町＋5スロでは幸町だけを出す',async()=>{
  const makeEl=()=>({
    className:'',innerHTML:'',textContent:'',tabIndex:0,
    setAttribute(){},append(){},showModal(){},close(){},remove(){},addEventListener(){},
    querySelector:()=>({onclick:null,onchange:null}),
  });
  async function runOpen(opts) {
    const created=[], prevDoc=globalThis.document;
    globalThis.document={createElement:()=>{const el=makeEl();created.push(el);return el;},body:{append(){}}};
    try { await openDailyLearning(opts); }
    finally { if(prevDoc===undefined) delete globalThis.document; else globalThis.document=prevDoc; }
    return created[1].innerHTML;
  }
  // 5スロのみ：load も loadExtra も呼ばず、対象店舗なしの案内のみ。長町南や選択肢は出ない。
  let loadCalls=0, extraCalls=0;
  const noneHtml=await runOpen({
    load:async()=>{loadCalls++;return fixture();},
    loadExtra:async()=>{extraCalls++;},
    store:'pscube:c740601:5',
    target:'2026-11-11',
    stores:['pscube:c740601:5'],
  });
  assert.equal(loadCalls,0);
  assert.equal(extraCalls,0);
  assert.ok(noneHtml.includes('この共有ページには日次学習の対象店舗がありません。'),noneHtml);
  assert.ok(!noneHtml.includes('長町南')&&!noneHtml.includes('data-learning-store')&&!noneHtml.includes('101番'),noneHtml);

  // 幸町＋5スロ（5スロ選択中）：幸町だけで開き、選択肢も幸町のみ。
  const doc=fixture();
  doc.days[0].groups.push(makeGroup('saiwaichou',777));
  let saiLoads=0;
  const saiHtml=await runOpen({
    load:async()=>{saiLoads++;return doc;},
    store:'pscube:c740601:5',
    target:'2026-11-11',
    stores:['saiwaichou','pscube:c740601:5'],
  });
  assert.equal(saiLoads,1);
  assert.ok(saiHtml.includes('<option value="saiwaichou" selected>幸町</option>'),saiHtml);
  assert.ok(!saiHtml.includes('value="nagamachiminami"')&&!saiHtml.includes('value="vegasnakakecho"'),saiHtml);
  assert.ok(text(saiHtml).includes('777番')&&!text(saiHtml).includes('101番'));
});

test('共有カレンダーの日次学習で名掛丁を選べて、機種名は全角で出る',()=>{
  const raw=context.projectDailyLearning(withVegas(),true);
  const html=dailyPanel(raw,'vegasnakakecho','2026-11-11',Date.parse('2026-11-11T07:40:00+09:00'),
    ['nagamachiminami','saiwaichou','vegasnakakecho']);
  assert.ok(html.includes('ベガス名掛丁'));
  assert.ok(text(html).includes('525番'));
  assert.ok(!html.includes('ﾏｲｼﾞｬｸﾞﾗｰ'));
});
