// 公開用の項目だけを取り出す。入力・係数・原本DBを公開しない。
// 2026-12-11 ベガス名掛丁を加えた。配布済みのAndroidアプリ・古い画面（?file=daily-learning）は、知らない店の組が
// 1つでもあると画面全体を「候補の形式が違います」で止めるので、古い読み方は3店、新しい読み方（?file=daily-learning-v2、
// withLater=true）は4店の許可リストに残る組だけ通し、知らない店の組は止めずに読み飛ばす。
const DAILY_LEARNING_MAX_RAW_GROUPS=1200;
const DAILY_LEARNING_MAX_GROUPS=400;
const DAILY_LEARNING_LATER_PREFIXES=['vegasnakakecho：','ベガス名掛丁：'];

function filterDailyStatus(status, excludedPrefixes) {
  if(!excludedPrefixes.length) return status;
  return status.split('／').map(s=>s.trim()).filter(Boolean)
    .filter(part=>!excludedPrefixes.some(p=>part.startsWith(p))).join('／');
}

function projectDailyLearning(raw, withLater) {
  if(!raw||typeof raw!=='object'||Array.isArray(raw)||raw.format!=='daily-learning'||raw.version!==1||
     !Array.isArray(raw.days)||raw.days.length>31||
     typeof raw.status!=='string'||typeof raw.updated_at!=='string') throw Error('日次学習の形式が不正です');
  const later=['vegasnakakecho'];
  const stores=['nagamachiminami','saiwaichou','pscube:c740601:20',...(withLater?later:[])];
  const skippedStores=new Set();
  const days=raw.days.map(d=>{
    if(!d||typeof d!=='object'||Array.isArray(d)||!/^\d{4}-\d{2}-\d{2}$/.test(d.target)||
       !Array.isArray(d.groups)||d.groups.length>DAILY_LEARNING_MAX_RAW_GROUPS) throw Error('対象日が不正です');
    const kept=[];
    for(const g of d.groups) {
      if(!g||typeof g!=='object'||Array.isArray(g)||typeof g.store!=='string'||!g.store)
        throw Error('候補の形式または保存時刻が不正です');
      if(!stores.includes(g.store)) {
        skippedStores.add(g.store);
        continue;
      }
      kept.push(g);
    }
    if(kept.length>DAILY_LEARNING_MAX_GROUPS) throw Error('対象日が不正です');
    const groups=kept.map(g=>{
      const stamp=g.saved_at??d.saved_at, time=Date.parse(stamp);
      // 2026-11-25 利用者の決定で閲覧側の保存時間帯チェックを撤廃（対象日の保存時刻はPC側だけで管理し、ここでは日時形式のみ検査）。
      if(typeof g.name!=='string'||typeof g.status!=='string'||
        !['current','learned'].includes(g.active)||!Number.isFinite(time)||
        !/(Z|[+-]\d\d:\d\d)$/.test(stamp))
        throw Error('候補の形式または保存時刻が不正です');
      const out={store:g.store,name:g.name,active:g.active,status:g.status,saved_at:stamp};
      for(const key of ['selected','current','learned']) {
        if(!Array.isArray(g[key])||g[key].length>500) throw Error('候補数が不正です');
        out[key]=g[key].map(id=>{
          if(!Array.isArray(id)||id.length!==4||id[0]!==g.store||typeof id[1]!=='string'||typeof id[2]!=='string'||!Number.isInteger(id[3])) throw Error('台の形式が不正です');
          return id.slice();
        });
      }
      return out;
    });
    return {target:d.target,input_day:d.input_day,saved_at:d.saved_at,version:d.version,groups};
  });
  const excludedPrefixes=[
    ...(withLater?[]:DAILY_LEARNING_LATER_PREFIXES),
    ...[...skippedStores].map(s=>`${s}：`),
  ];
  return {format:'daily-learning',version:1,updated_at:raw.updated_at,
    status:filterDailyStatus(raw.status,excludedPrefixes),days};
}

function readDailyLearning(withLater) {
  try {
    const folder=folderBeside('database-viewer.json');
    const files=folder.getFilesByName('daily-learning.json');
    let latest=null;
    while(files.hasNext()) {
      const f=files.next();
      if(!f.isTrashed()&&(!latest||f.getLastUpdated()>latest.getLastUpdated())) latest=f;
    }
    if(!latest) return respond(JSON.stringify({error:'日次学習の出力はまだありません'}));
    if(latest.getSize()>4*1024*1024) throw Error('日次学習ファイルが大きすぎます');
    return respond(JSON.stringify(projectDailyLearning(JSON.parse(latest.getBlob().getDataAsString('UTF-8')),withLater===true)));
  } catch (_) { return respond(JSON.stringify({error:'日次学習の保存先または形式を確認してください'})); }
}
