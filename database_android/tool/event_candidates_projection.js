// 公開用の項目だけを取り出す。原本DB・係数・成績表は含まない。
function projectEventCandidates(raw) {
  const iso=/^\d{4}-\d{2}-\d{2}$/;
  const tz=/(Z|[+-]\d\d:\d\d)$/;
  const stores=['nagamachiminami','saiwaichou','pscube:c740601:20'];
  const tones=['strong','info','caution'];
  const mTones=['plus','minus','neutral'];
  const str=(v,max)=>{
    if(typeof v!=='string'||v.length>max||/[\x00-\x08\x0b\x0c\x0e-\x1f]/.test(v)) throw Error('文字列が不正です');
    return v;
  };
  const stamp=v=>{
    if(typeof v!=='string'||!tz.test(v)||!Number.isFinite(Date.parse(v))) throw Error('日時が不正です');
    return v;
  };
  const tagList=(arr,max,maxLen)=>{
    if(!Array.isArray(arr)||arr.length>max) throw Error('タグが不正です');
    return arr.map(t=>str(t,maxLen));
  };
  if(raw?.format!=='event-candidates'||raw.version!==1||!Array.isArray(raw.days)||raw.days.length>14)
    throw Error('イベント別候補の形式が不正です');
  const updated_at=stamp(raw.updated_at);
  const days=raw.days.map(d=>{
    if(!d||!iso.test(d.target)||!iso.test(d.input_day)||!Array.isArray(d.stores)||d.stores.length>5)
      throw Error('対象日が不正です');
    const generated_at=stamp(d.generated_at);
    const list=d.stores.map(s=>{
      if(!s||!stores.includes(s.store)||!Array.isArray(s.tags)||s.tags.length>8||
         !Array.isArray(s.sections)||s.sections.length>12)
        throw Error('店舗候補の形式が不正です');
      const tags=s.tags.map(t=>{
        if(!t||!tones.includes(t.tone)) throw Error('イベントタグが不正です');
        return {label:str(t.label,80),tone:t.tone};
      });
      const sections=s.sections.map(sec=>{
        if(!sec||!tones.includes(sec.tone)||typeof sec.collapsed!=='boolean'||
           !Array.isArray(sec.metrics)||sec.metrics.length>8||
           !Array.isArray(sec.racks)||sec.racks.length>24||
           !Array.isArray(sec.groups)||sec.groups.length>16)
          throw Error('セクション形式が不正です');
        const metrics=sec.metrics.map(m=>{
          const tone=m?.tone??'neutral';
          if(!m||!mTones.includes(tone)) throw Error('指標形式が不正です');
          return {label:str(m.label,80),value:str(m.value,120),tone};
        });
        const racks=sec.racks.map(r=>{
          if(!r||!Number.isInteger(r.rack)||r.rack<1||r.rack>99999) throw Error('台番号が不正です');
          return {rack:r.rack,machine:str(r.machine,160),detail:str(r.detail,240),tags:tagList(r.tags??[],5,40)};
        });
        const groups=sec.groups.map(g=>{
          if(!g||!Array.isArray(g.racks)||g.racks.length>20||
             g.racks.some(rk=>!Number.isInteger(rk)||rk<1||rk>99999))
            throw Error('グループ形式が不正です');
          return {title:str(g.title,200),racks:g.racks.slice(),machine:str(g.machine??'',160),
            detail:str(g.detail,240),tags:tagList(g.tags??[],5,40)};
        });
        return {title:str(sec.title,200),badge:str(sec.badge,40),tone:sec.tone,
          note:str(sec.note,600),collapsed:sec.collapsed,metrics,racks,groups};
      });
      const out={store:s.store,event_name:str(s.event_name??'',200),tags,sections,caveat:str(s.caveat??'',400)};
      if(s.input_day!=null){if(!iso.test(s.input_day)) throw Error('店舗の入力日が不正です');out.input_day=s.input_day;}
      if(s.generated_at!=null) out.generated_at=stamp(s.generated_at);
      return out;
    });
    return {target:d.target,input_day:d.input_day,generated_at,stores:list};
  });
  return {format:'event-candidates',version:1,updated_at,days};
}

function readEventCandidates() {
  try {
    const folder=folderBeside('database-viewer.json');
    const files=folder.getFilesByName('event-candidates.json');
    let latest=null;
    while(files.hasNext()) {
      const f=files.next();
      if(!f.isTrashed()&&(!latest||f.getLastUpdated()>latest.getLastUpdated())) latest=f;
    }
    if(!latest) return respond(JSON.stringify({error:'イベント別候補の出力はまだありません'}));
    if(latest.getSize()>2*1024*1024) throw Error('イベント別候補ファイルが大きすぎます');
    return respond(JSON.stringify(projectEventCandidates(JSON.parse(latest.getBlob().getDataAsString('UTF-8')))));
  } catch (_) { return respond(JSON.stringify({error:'イベント別候補の保存先または形式を確認してください'})); }
}
