/* SAO（4円パチンコ）のページに出す小さなカード。ボタンは「まだの日を取り込む」を頼むだけ（ページを開くのはPC側）。 */
(() => {
  const q = new URL(location.href).searchParams;
  if (!/^\/101200\/unit_list\/?$/.test(location.pathname) || q.get('ps') !== 'P' || q.get('ballPrice') !== '4.00' ||
      !String(q.get('model') || '').normalize('NFKC').includes('ソードアート・オンライン ファントム') ||
      document.getElementById('database-sao')) return;
  document.getElementById('database-daidata-waiting')?.remove();
  const {card, grip, mount} = databaseCaptureCard({
    id: 'database-sao',
    layout: window.__daidataLayout || {},
    save: value => window.pywebview.api.save_overlay_layout(JSON.stringify(value)),
  });
  const button = document.createElement('button');
  button.id = 'database-sao-capture';
  button.textContent = 'SAOを取り込む（まだの日を全部）';
  button.style.cssText = 'padding:8px 10px;border:none;border-radius:6px;background:#304d6e;color:white;cursor:pointer;font-size:12px;width:100%';
  const status = document.createElement('div');
  status.id = 'database-sao-status';
  status.style.cssText = 'font-size:11px;white-space:normal;overflow-wrap:anywhere';
  card.append(grip, button, status);
  mount();
  let alive = true;
  const show = s => { button.disabled = !!s.busy; button.style.opacity = s.busy ? '.5' : '1'; status.textContent = s.status; };
  const tick = async () => { try { const s = await window.pywebview.api.sao_state(); if (alive) show(s); } catch (_) {} };
  button.onclick = async () => {
    try { show(await window.pywebview.api.start_sao()); } catch (error) { status.textContent = error.message || String(error); }
  };
  addEventListener('beforeunload', () => { alive = false; });
  tick();
  setInterval(tick, 1000);
})();
