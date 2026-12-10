// 日次学習・採用中の候補（共有カレンダー）。PCが固定保存した候補をそのまま並べる。画面側で再学習・再計算しない。
// 2026-11-12：PC・Android・iPhone閲覧ページと同じ順にそろえた（切り替え → 重要な注意 → 候補数 → 機種ごとの候補 → 開閉式の説明）。
import {displayMachineName} from './data.mjs';
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const DAILY_STORE_NAMES={nagamachiminami:'長町南',saiwaichou:'幸町','pscube:c740601:20':'P-STATION',vegasnakakecho:'ベガス名掛丁'};
/** 表示側と同じ水準で日次学習の返事を検査する（2026-12-11。Dart の parseDailyLearning と同じ基準、g.store は空でない文字列まで）。 */
export function validateDailyLearning(doc) {
  if(!doc||typeof doc!=='object'||Array.isArray(doc)||doc.format!=='daily-learning'||doc.version!==1||
     !Array.isArray(doc.days)||typeof doc.status!=='string'||typeof doc.updated_at!=='string')
    throw Error('日次学習の形式が不正です');
  for(const day of doc.days) {
    if(!day||typeof day!=='object'||Array.isArray(day)||typeof day.target!=='string'||
       !/^\d{4}-\d{2}-\d{2}$/.test(day.target)||!Array.isArray(day.groups))
      throw Error('対象日の形式が不正です');
    for(const g of day.groups) {
      if(!g||typeof g!=='object'||Array.isArray(g)||typeof g.store!=='string'||!g.store||
         typeof g.name!=='string'||typeof g.status!=='string'||!['current','learned'].includes(g.active)||
         !Array.isArray(g.selected))
        throw Error('事前予測の確認に失敗しました');
      const stamp=g.saved_at??day.saved_at, at=Date.parse(stamp);
      // 2026-11-25 利用者の決定で閲覧側の保存時間帯チェックを撤廃（対象日の保存時刻はPC側だけで管理し、ここでは日時形式のみ検査）。
      if(typeof stamp!=='string'||!/(Z|[+-]\d\d:\d\d)$/.test(stamp)||!Number.isFinite(at))
        throw Error('事前予測の確認に失敗しました');
      for(const id of g.selected) {
        if(!Array.isArray(id)||id.length!==4||id[0]!==g.store||typeof id[2]!=='string'||!Number.isInteger(id[3]))
          throw Error('事前予測の確認に失敗しました');
      }
    }
  }
  return doc;
}
/** 日次学習を読む（2026-12-11）。名掛丁の組は新しい読み方（?file=daily-learning-v2）にだけ入る。Googleのスクリプトが
 * まだ古い・v2の返事が表示側の検査（validateDailyLearning）に不合格のときは、今までの読み方（名掛丁なし）で読み直す。 */
export async function loadDailyLearning(getJson, base) {
  try {
    const value=await getJson(`${base}?file=daily-learning-v2`);
    return validateDailyLearning(value);
  } catch (_) {
    // 新しい読み方が使えない・形式が不合格なら、今までの読み方へ。
  }
  return getJson(`${base}?file=daily-learning`);
}
const WEEK='日月火水木金土';
// 台番号を押したときに開く、サイトのその台の対象日のページ（2026-11-14 利用者「各台番号をタップした際に当日のデータへ飛ぶように」）。
// 押したときだけ開く（先読みしない）。サイトの確認画面は利用者が押す。知らない店舗・不正な台番号はリンクにしない。
// メルヘン：台のグラフ（取り込みと同じ standgraph?rack_no=&target_date=）。
// P-STATION：サイトセブンの台の「出玉詳細」（大当り一覧の台番号のリンクと同じ D4000.do?pmc=&mdc=&dtdd=&dn=。2026-11-15
// 利用者「P-STATIONのリンクはP'SCUBEではなくサイトセブンにしてほしい。PscubeはCookieの問題でアクセス権限与えるのが
// めんどくさすぎる」。形は利用者の窓の大当り一覧の控えで確かめた：dn は台番号、dtdd は何日前、mdc は機種の番号）。
// 機種の番号は、その台のいちばん新しいサイトセブンの記録の出典URLから引く（models：台番号→機種の番号）。
// 何日前は、サイトセブンの取り込みと同じく日本時間3時切り替えの営業日から数える。対象日が今日より先なら0（今日の分）。
// サイトが見せる8日分（0〜7日前）より古い日、機種の番号が分からない台はリンクにしない（8日分は 2026-11-07 に利用者の窓で
// 10/30〜11/6 を確認。PCの取り込み site777_session.py の recent_business_days(count=8) と同じ。2026-11-15 レビューで7日分から直した）。
const MERUHEN='https://meruhenworld.pt.teramoba2.com/';
const TERAMOBA_STORE_URLS={
  nagamachiminami:`${MERUHEN}nagamachiminami`,
  saiwaichou:`${MERUHEN}saiwaichou`,
  vegasnakakecho:'https://vegasmobile.pt.teramoba2.com/hl-117',
};
const SITE777_HALLS={'pscube:c740601:20':'04034001'};
const SITE777_DAYS=8;
// サイトセブンの今の営業日（日本時間3時切り替え。PCの business_day と同じ）。
const site777Today=now=>new Date(now+(9-3)*3600000).toISOString().slice(0,10);
// 対象日がサイトセブンの何日前の分か。今日より先の日は今日の分（0）。実在しない日・サイトが見せない古い日は null。
function site777DaysBack(day, now) {
  const back=Math.max(0,Math.round((Date.parse(site777Today(now))-Date.parse(day))/86400000));
  return Number.isFinite(back)&&back<SITE777_DAYS?back:null;
}
export function dailyRackUrl(store, rack, day, now=Date.now(), models=new Map()) {
  const n=Number(rack);
  if(!Number.isInteger(n)||n<1||!/^\d{4}-\d{2}-\d{2}$/.test(String(day))) return null;
  if(TERAMOBA_STORE_URLS[store]) return `${TERAMOBA_STORE_URLS[store]}/standgraph/?rack_no=${n}&target_date=${day}`;
  const hall=SITE777_HALLS[store], model=models?.get?.(n);
  if(!hall||!/^\d{1,10}$/.test(String(model??''))) return null;
  const back=site777DaysBack(day,now);
  if(back===null) return null;
  return `https://m.site777.jp/f/D4000.do?pmc=${hall}&mdc=${model}&dtdd=${back}&dn=${n}`;
}
/** リンクが開く日（読み上げの文に使う）。サイトセブンは対象日が今日より先なら今日の分を開く。 */
export function dailyRackLinkDay(store, day, now=Date.now()) {
  if(!SITE777_HALLS[store]) return day;
  const today=site777Today(now);
  return day>today?today:day;
}
/** 台番号→機種の番号（サイトセブンの記録の出典URLの mdc）。同じ台は、いちばん新しい日の記録を使う。 */
export function rackModelCodes(records, store) {
  const latest=new Map();
  for(const r of records??[]) {
    if(r?.store!==store||!r.model_code||!Number.isInteger(r.rack)) continue;
    const seen=latest.get(r.rack);
    if(!seen||r.day>seen.day) latest.set(r.rack,{day:r.day,code:r.model_code});
  }
  return new Map([...latest].map(([rack,v])=>[rack,v.code]));
}
// 同じ記録の配列からは1回だけ作る（日を切り替えて描き直すたびに数万件をたどらない。2026-11-15 レビュー）。
const modelCodeCache=new WeakMap();
function cachedModelCodes(records, store) {
  if(!Array.isArray(records)) return rackModelCodes(records,store);
  let byStore=modelCodeCache.get(records);
  if(!byStore) modelCodeCache.set(records,byStore=new Map());
  if(!byStore.has(store)) byStore.set(store,rackModelCodes(records,store));
  return byStore.get(store);
}
// 最初に開く対象日の保存時間帯（その前日の23:30から）に入ってから、PCの処理結果が1回も届いていないか。
// 2026-11-12：以前は「最終処理の日付が今日でない」で見ていたので、前の晩の23:30台に保存した正しい候補にも、
// 0時を過ぎると「本日の処理結果は届いていません」と出ていた。
export function dailyStale(updated, now=Date.now()) {
  const start=Date.parse(defaultDailyTarget(now)+'T23:30:00+09:00')-86400000, at=Date.parse(updated);
  return !Number.isFinite(at)||at<start;
}
// 最初に開く対象日（日本時間）。23:30以降は、その夜に保存される翌日の分（2026-11-12）。
export function defaultDailyTarget(now=Date.now()) {
  const local=new Date(now+9*3600000), minutes=local.getUTCHours()*60+local.getUTCMinutes();
  return new Date(local.getTime()+(minutes>=1410?86400000:0)).toISOString().slice(0,10);
}
export function dailyDateLabel(day) {
  const d=new Date(day+'T00:00:00Z');
  return `${d.getUTCMonth()+1}月${d.getUTCDate()}日（${WEEK[d.getUTCDay()]}）`;
}
// 保存時刻などを日本時間の「11月12日 0:30」で出す。
export function dailyTime(stamp) {
  const ms=Date.parse(stamp);
  if(!Number.isFinite(ms)) return String(stamp??'');
  const d=new Date(ms+9*3600000);
  return `${d.getUTCMonth()+1}月${d.getUTCDate()}日 ${d.getUTCHours()}:${String(d.getUTCMinutes()).padStart(2,'0')}`;
}
// 状態の文（「長町南：…／幸町：…／同期先…」）を、この店舗の分と全体の分に分ける。
export function dailyStatusParts(status, store) {
  const prefixes=Object.entries(DAILY_STORE_NAMES).flatMap(([id,name])=>[id+'：',name+'：']);
  const own=[DAILY_STORE_NAMES[store]+'：',store+'：'], mine=[], general=[];
  for(const part of String(status??'').split('／').map(s=>s.trim()).filter(Boolean)) {
    const hit=own.find(p=>part.startsWith(p));
    if(hit) mine.push(part.slice(hit.length));
    else if(!prefixes.some(p=>part.startsWith(p))) general.push(part);
  }
  return {mine,general};
}
const IMPORTANT=/処理失敗|取り込み待ち|同期先|書けません|読めません/;
// 表示する中身（4画面で同じ意味・順序）。保存済みの selected の台と順番をそのまま使う。
export function dailyView(doc, store, target, now=Date.now()) {
  validateDailyLearning(doc);
  const day=doc.days.find(d=>d.target===target);
  const found=(day?.groups??[]).filter(g=>g.store===store);
  const groups=found.map(g=>({name:g.name,learned:g.active==='learned',status:g.status,saved:g.saved_at??day.saved_at,
    racks:g.selected.map(id=>({rack:id[3],machine:id[2]!==g.name?id[2]:null}))}));
  const {mine,general}=dailyStatusParts(doc.status,store);
  const alerts=[...mine,...general].filter(s=>IMPORTANT.test(s));
  if(dailyStale(doc.updated_at,now)) alerts.push(`${dailyDateLabel(defaultDailyTarget(now))}の分の処理結果は届いていません。古い候補をこの日の予測として使わないでください。`);
  if(target<defaultDailyTarget(now)) alerts.push(`${dailyDateLabel(target)}は過去の対象日です。記録として表示しています。次の営業日の候補として使わないでください。`);
  if(!groups.length) alerts.push('この日の保存済み候補はありません。データ不足・取り込み待ち・PC停止などを確認してください。');
  const count=groups.reduce((n,g)=>n+g.racks.length,0);
  const machines=groups.filter(g=>g.name!=='バラエティ').length, variety=groups.some(g=>g.name==='バラエティ');
  const scope=machines&&variety?`${machines}機種とバラエティ`:variety?'バラエティ':`${machines}機種`;
  const dates=[...new Set([defaultDailyTarget(now),target,...doc.days.map(d=>d.target)])].sort().reverse();
  return {groups,count,scope,alerts,mine,general,updated:doc.updated_at,dates,
    past:target<defaultDailyTarget(now)};
}
const METHOD_TEXT={
  learned:'日次学習版：毎晩データを学習して更新する方式です。完全盲検の過去検証または将来の成績判定で採用し、28日ごとに成績を監視して悪化時は自動で従来方式へ切り戻します。',
  current:'従来方式：これまでの翌日候補と同じ選び方です。この対象は、将来の成績で改善を確認するまで従来方式を維持します。'};
export function dailyPanel(doc, store, target, now=Date.now(), stores=Object.keys(DAILY_STORE_NAMES), records=[], extraTopHtml='') {
  const models=cachedModelCodes(records,store), linkDay=dailyRackLinkDay(store,target,now);
  const v=dailyView(doc,store,target,now);
  const storeOptions=(stores.includes(store)?stores:[store,...stores]).filter(s=>DAILY_STORE_NAMES[s])
    .map(s=>`<option value="${esc(s)}"${s===store?' selected':''}>${esc(DAILY_STORE_NAMES[s])}</option>`).join('');
  const dayOptions=v.dates.map(d=>`<option value="${esc(d)}"${d===target?' selected':''}>${esc(dailyDateLabel(d))}${d<defaultDailyTarget(now)?'・過去日':''}</option>`).join('');
  const cards=v.groups.map(g=>`<section class="daily-group">
      <h3 class="daily-machine">${esc(displayMachineName(g.name))}</h3>
      <div class="daily-group-head"><span class="daily-badge${g.learned?' daily-badge-learned':''}">採用中 ${g.learned?'日次学習版':'従来方式'}</span><span class="daily-count num">${g.racks.length}台</span></div>
      <ul class="daily-racks" aria-label="保存済み候補の台番号">${g.racks.map(r=>{
        const body=`<span class="daily-rack num">${esc(r.rack)}<span class="daily-unit">番</span></span>${r.machine?`<span class="daily-rack-machine">${esc(displayMachineName(r.machine))}</span>`:''}`;
        const url=dailyRackUrl(store,r.rack,target,now,models);
        return `<li${url?' class="daily-rack-linked"':''}>${url?`<a class="daily-rack-link" href="${esc(url)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(r.rack)}番の${esc(dailyDateLabel(linkDay))}のデータをサイトで開く">${body}</a>`:body}</li>`;
      }).join('')}</ul>
      <details class="more daily-more"><summary>採用方式の説明・保存時刻</summary>
        <p>${esc(g.status)}</p><p>${esc(METHOD_TEXT[g.learned?'learned':'current'])}</p><p>保存 ${esc(dailyTime(g.saved))}（日本時間）</p></details>
    </section>`).join('');
  return `<div class="daily-filters">
      <label><span class="caption">店舗</span><select data-learning-store>${storeOptions}</select></label>
      <label><span class="caption">対象日</span><select data-learning-day>${dayOptions}</select></label>
    </div>
    ${v.alerts.length?`<div class="data-warning daily-alerts" role="status">${v.alerts.map(a=>`<p>${esc(a)}</p>`).join('')}</div>`:''}
    <div class="daily-summary"><strong class="num">${v.count?`${v.count}台`:'候補なし'}</strong><span>${esc(DAILY_STORE_NAMES[store]??store)}・${esc(dailyDateLabel(target))}${v.count?`・${esc(v.scope)}の保存済み候補`:''}</span></div>
    <p class="daily-sub">最終処理 ${esc(dailyTime(v.updated))}（日本時間）</p>
    ${extraTopHtml || ''}
    ${cards}
    <details class="more daily-more"><summary>処理状況・日次学習について</summary>
      ${[...v.mine.map(s=>`${DAILY_STORE_NAMES[store]??store}：${s}`),...v.general].map(s=>`<p>${esc(s)}</p>`).join('')||'<p>処理状況の記録はありません。</p>'}
      <p>PCで対象日の前日23:30〜当日23:30に保存した候補を表示します。画面を開いても予測を作り直しません。</p>
      <p>幸町（通常機種）・P-STATIONは完全盲検の過去検証に基づき日次学習版を採用し、28日ごとの自動切り戻しで監視しています。幸町バラエティと長町南は将来の成績で改善を確認するまで従来方式を維持します。ベガス名掛丁は2026-12-11から学習を始め、データがたまるまで従来方式です。</p></details>
    <p class="daily-footer">毎日学習しても、毎日の改善を保証しません。設定確率・勝率・期待収支を示すものではありません。</p>`;
}

export async function openDailyLearning({load,store,target,stores,records=()=>[],extraTop=null,loadExtra=null}) {
  const dialog=document.createElement('dialog');
  dialog.className='daily-sheet';
  dialog.setAttribute('aria-labelledby','daily-title');
  dialog.innerHTML='<div class="sheet-head"><div class="head-row"><span class="head-title" id="daily-title">日次学習・採用中の候補</span><button type="button" class="pill pill-outline" data-daily-close autofocus>閉じる</button></div></div>';
  const content=document.createElement('div'); content.className='daily-content'; content.textContent='日次学習を読み込んでいます';
  content.tabIndex=0; content.setAttribute('role','region'); content.setAttribute('aria-label','日次学習の候補一覧');
  dialog.querySelector('[data-daily-close]').onclick=()=>dialog.close();
  dialog.append(content); document.body.append(dialog); dialog.showModal();
  dialog.addEventListener('close',()=>dialog.remove(),{once:true});
  // この共有ページに見られる店舗のうち日次学習の対象店だけを出す。1つも無ければ他店へ逃がさず止める（2026-12-11）。
  const validStores=[...new Set((stores??[store]).filter(s=>DAILY_STORE_NAMES[s]))];
  if(!validStores.length) {
    content.innerHTML='<div class="data-warning daily-alerts" role="status"><p>この共有ページには日次学習の対象店舗がありません。</p></div>';
    return;
  }
  try {
    const [doc]=await Promise.all([
      load(),
      typeof loadExtra==='function' ? Promise.resolve().then(loadExtra).catch(()=>{}) : null,
    ]);
    const initialStore=validStores.includes(store)?store:validStores[0];
    let current={store:initialStore,target};
    // 店ごとの台の記録は、開いている間は変わらないので1回だけ集める（日・店を切り替えるたびに全記録をたどらない。2026-11-15 レビュー）。
    const recordCache=new Map();
    const recordsFor=s=>{if(!recordCache.has(s)) recordCache.set(s,records(s));return recordCache.get(s);};
    const render=()=>{
      const rows=recordsFor(current.store);
      const topHtml=typeof extraTop==='function' ? extraTop(current.store,current.target,rows) : '';
      content.innerHTML=dailyPanel(doc,current.store,current.target,Date.now(),validStores,rows,topHtml);
      content.querySelector('[data-learning-day]').onchange=e=>{current.target=e.target.value;render();};
      content.querySelector('[data-learning-store]').onchange=e=>{current.store=e.target.value;render();};
    };
    render();
  } catch (_) {content.innerHTML='<div class="data-warning daily-alerts" role="status"><p>日次学習を読み込めません。PCの出力・同期・閲覧用スクリプトを確認してください。従来候補は引き続き参考にできます。</p></div>';}
}
