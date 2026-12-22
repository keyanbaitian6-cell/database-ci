/* 設定付きパチンコSAO（4円・1機種）のグラフ表示ページを読む。独自の通信はせず、サイト自身の遅延読み込みをスクロールで進めるだけ。 */
window.databaseSao = window.databaseSao || (() => {
  const text = el => String(el?.textContent || '').replace(/\s+/g, ' ').trim();
  const svgOf = (li, id) => li.querySelector(`.js-unit-graph [data-graph-id="${id}"] svg[viewBox]`)?.outerHTML || null;
  const step = () => {
    const list = Array.from(document.querySelectorAll('ul.js-slampGraphList > li.js-slampGraphItem'));
    const items = list.map(li => {
      let unit = null;
      try { unit = JSON.parse(li.getAttribute('data-unit') || 'null'); } catch (_) {}
      return {unit, day: text(li.querySelector('time[data-graph-id="day"]')), svg: svgOf(li, 'day'), week_svg: svgOf(li, 'week')};
    });
    const next = items.findIndex(i => !i.svg);
    if (next >= 0) list[next].scrollIntoView({block: 'center', behavior: 'instant'});
    const days = Array.from(document.querySelectorAll('a[href*="/unit_list?"][href*="hist_num="]')).map(a => ({
      hist_num: new URL(a.href, location.href).searchParams.get('hist_num'), label: text(a)}));
    return {url: location.href, path: location.pathname.replace(/\/+$/, ''), title: document.title,
      heading: text(document.querySelector('#graph-sel')), items, days, ready: items.length > 0 && next < 0};
  };
  return {step};
})();
