/* 読み込み待ちのカード（2026-11-30 利用者「オーバーレイがなかなか立ち上がらないことがある」）。
   本文は出ているのにサイトの部品の読み込みが終わらず、取り込みカードがまだ入れられない間だけ出す。
   PCとは話さない（ボタンも無い）。取り込みカード（site777_overlay.js）が入るときに消える。
   対象のページの判定は site777_overlay.js と同じ。最後の値（出したか）を PC の記録に使う。 */
(() => {
  const u=new URL(location.href);
  if(u.hostname!=='m.site777.jp' || !/^\/f\/D(?:0300|2300|3300|4300)\.do$/.test(u.pathname) ||
     u.searchParams.get('pmc')!=='04034001' || u.searchParams.get('urt')!=='2000' || !document.body || window.__site777WaitingDone ||
     document.getElementById('database-site777') || document.getElementById('database-site777-waiting')) return false;
  const {card,mount}=databaseCaptureCard({id:'database-site777-waiting',layout:window.__site777Layout||{}});
  const text=document.createElement('div');
  text.style.cssText='font-size:12px;line-height:1.5;padding:2px 4px';
  card.append(text);
  const started=Date.now();
  const show=()=>{
    const seconds=Math.floor((Date.now()-started)/1000);
    text.textContent='サイトのページの読み込みが終わるのを待っています'+(seconds?`（${seconds}秒）`:'')+
      '。終わると取り込みカードに替わります。';
  };
  show();mount();
  const timer=setInterval(()=>{if(!card.isConnected){clearInterval(timer);return;}show();},1000);
  return true;
})();
