/* 台データオンラインの読み込み待ちカード。取り込みカードが入るときに消える。 */
(() => {
  const u = new URL(location.href);
  const path = u.pathname.replace(/\/+$/, '');
  if (u.hostname !== 'daidata.goraggio.com' ||
      (path !== '/101200/list' && path !== '/101200/unit_list') ||
      !document.body || window.__daidataWaitingDone ||
      document.getElementById('database-daidata') ||
      document.getElementById('database-daidata-waiting')) return false;
  const {card, mount} = databaseCaptureCard({id: 'database-daidata-waiting', layout: window.__daidataLayout || {}});
  const text = document.createElement('div');
  text.style.cssText = 'font-size:12px;line-height:1.5;padding:2px 4px';
  card.append(text);
  const started = Date.now();
  const show = () => {
    const seconds = Math.floor((Date.now() - started) / 1000);
    text.textContent = 'サイトのページの読み込みが終わるのを待っています' + (seconds ? `（${seconds}秒）` : '') +
      '。終わると取り込みカードに替わります。';
  };
  show();
  mount();
  const timer = setInterval(() => {
    if (!card.isConnected) { clearInterval(timer); return; }
    show();
  }, 1000);
  return true;
})();
