/* 台データオンライン（P-STATION 101200）の表示済みDOM・SVGだけを読む。独自fetch・URL推測は行わない。 */
(() => {
  if (window.databaseDaidata) return;
  const HALL = '101200';
  const ORIGIN = 'https://daidata.goraggio.com';
  const norm = value => String(value || '').normalize('NFKC').replace(/\s+/g, ' ').trim();
  const cleanText = value => String(value || '').replace(/\s+/g, ' ').trim();
  const clean = raw => {
    if (typeof raw !== 'string' || !raw) return null;
    let u;
    try { u = new URL(raw, location.href); } catch (_) { return null; }
    if (u.origin !== ORIGIN || u.username || u.password) return null;
    const path = u.pathname.replace(/\/+$/, '') || '/';
    const safe = new URL(ORIGIN + path);
    const keep = [];
    if (path === `/${HALL}/list`) {
      if (u.searchParams.get('mode') !== 'psModelNameSearch' || u.searchParams.get('ps') !== 'S') return null;
      const bp = u.searchParams.get('ballPrice');
      if (bp !== null && bp !== '20.00') return null;
      keep.push(['mode', 'psModelNameSearch'], ['ps', 'S']);
      if (bp === '20.00') keep.push(['ballPrice', '20.00']);
    } else if (path === `/${HALL}/unit_list`) {
      const tab = u.searchParams.get('tab') || 'list';
      if (tab !== 'list' && tab !== 'graph') return null;
      const model = u.searchParams.get('model') || '';
      // 当日の台一覧のタブは hist_num= （空）で送る。無いのと同じ（当日）として扱う。
      const hist = u.searchParams.get('hist_num') || null;
      if (u.searchParams.get('ps') !== 'S' || u.searchParams.get('ballPrice') !== '20.00' || !model.trim()) return null;
      if (hist !== null && !/^[0-7]$/.test(hist)) return null;
      keep.push(['ballPrice', '20.00'], ['model', model], ['ps', 'S']);
      if (hist !== null) keep.push(['hist_num', hist]);
      if (tab !== 'list') keep.push(['tab', tab]);
    } else if (path === `/${HALL}`) {
      // 店舗トップ
    } else if (path === `/${HALL}/ballPriceList`) {
      if (u.searchParams.get('ps') !== 'S') return null;
      keep.push(['ps', 'S']);
    } else {
      return null;
    }
    keep.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
    for (const [k, v] of keep) safe.searchParams.set(k, v);
    return safe.href;
  };
  const samePage = (first, second) => {
    const a = clean(first);
    return a !== null && a === clean(second);
  };
  const visible = el => {
    if (!el || el.closest('[aria-hidden="true"]')) return false;
    for (let p = el; p; p = p.parentElement) {
      const style = getComputedStyle(p);
      if (style.display === 'none' || style.visibility === 'hidden') return false;
    }
    return el.getClientRects().length > 0;
  };
  const remember = urls => {
    try {
      const old = JSON.parse(sessionStorage.getItem('database-daidata-links') || '[]');
      sessionStorage.setItem('database-daidata-links', JSON.stringify([...new Set([...old, ...urls].map(clean).filter(Boolean))].slice(-5000)));
    } catch (_) {}
  };
  const parseRack = raw => {
    const s = norm(raw).replace(/,/g, '');
    return /^\d+$/.test(s) ? Number(s) : null;
  };
  const parseUnitItem = li => {
    let data = null;
    const rawAttr = li.getAttribute('data-unit');
    if (rawAttr) {
      try { data = JSON.parse(rawAttr); } catch (_) { data = null; }
    }
    const rackText = norm(li.querySelector('.graphView-header .num')?.textContent);
    const rack = parseRack(data?.['台番号'] ?? rackText);
    if (!Number.isSafeInteger(rack) || rack <= 0) {
      throw new Error('グラフ一覧の台番号を確認できません。');
    }
    const table = li.querySelector('table.unit-description-table');
    const byHeader = {};
    if (table) {
      const ths = Array.from(table.querySelectorAll('thead th')).map(th => norm(th.textContent));
      const tds = Array.from(table.querySelectorAll('tbody td')).map(td => norm(td.textContent));
      if (ths.length && ths.length === tds.length) {
        ths.forEach((h, i) => { byHeader[h] = tds[i]; });
      }
    }
    const pick = key => (data && Object.hasOwn(data, key)) ? data[key] : byHeader[key];
    const dayText = norm(li.querySelector('time[data-graph-id="day"]')?.textContent);
    const dayMatch = dayText.match(/^(\d{4})[\/-](\d{2})[\/-](\d{2})$/);
    return {
      li,
      rack,
      day: dayMatch ? `${dayMatch[1]}-${dayMatch[2]}-${dayMatch[3]}` : null,
      unit: {
        rack,
        games: pick('累計スタート'),
        bb: pick('BB回数'),
        rb: pick('RB回数'),
        at_art: pick('ART回数'),
        my: pick('最大持ち玉'),
      },
    };
  };
  const graphItems = () => {
    const list = Array.from(document.querySelectorAll('ul.js-slampGraphList > li.js-slampGraphItem')).filter(visible);
    const racks = new Set();
    const items = list.map(li => {
      const item = parseUnitItem(li);
      if (racks.has(item.rack)) throw new Error('グラフ一覧の台番号が重複しています。');
      racks.add(item.rack);
      return item;
    });
    return items;
  };
  const graphBoxReady = li => {
    const holder = li.querySelector('.js-unit-graph');
    if (!holder) return false;
    if (holder.getAttribute('data-loaded') !== '1') return false;
    if (holder.querySelector('.unit-graph-loading')) return false;
    // 読み込み済みの印だけで日別グラフが無い台は、通信の失敗かもしれない。待ち・読み込み直し・グラフなしの上限に通す。
    return !!daySvgOf(li);
  };
  const daySvgOf = li => {
    const holder = li.querySelector('.js-unit-graph');
    if (!holder) return null;
    return holder.querySelector('[data-graph-id="day"] svg[viewBox]');
  };
  // 同じ応答に入っている7日間のグラフ。差枚の縮尺を決めるのに使う（表示の切り替え・追加の読み込みはしない）。
  const weekSvgOf = li => li.querySelector('.js-unit-graph [data-graph-id="week"] svg[viewBox]');
  const readyRacks = (wantedRacks = null) => graphItems()
    .filter(({li, rack}) => (wantedRacks === null || wantedRacks.includes(rack)) && graphBoxReady(li))
    .map(g => g.rack);

  const read = (metadataOnly = false, wantedRacks = null) => {
    const sourceUrl = location.href;
    const url = clean(sourceUrl);
    if (!url) throw new Error('P-STATIONの20円スロットの機種一覧・台一覧・グラフ表示を開いてください。');
    const u = new URL(url);
    const hall = norm(document.querySelector('#shopInfo dt, #shopInfo')?.textContent);
    if (!/P[\s-]*STATION/i.test(hall) || !/スロット館/.test(hall) || document.querySelector('input[type=password]')) {
      throw new Error('P-STATION&Ⅱスロット館の画面を確認できません。');
    }
    const path = u.pathname;
    const tab = u.searchParams.get('tab') || 'list';
    const kind = path === `/${HALL}/list` ? 'index'
      : path === `/${HALL}/unit_list` ? (tab === 'graph' ? 'graphs' : 'list')
      : path === `/${HALL}` ? 'top' : 'rates';
    const indexUrl = `${ORIGIN}/${HALL}/list?ballPrice=20.00&mode=psModelNameSearch&ps=S`;
    const result = {
      url,
      kind,
      hall,
      model_id: u.searchParams.get('model'),
      hist_num: Number(u.searchParams.get('hist_num') || '0'),
      machine: null,
      count: null,
      selected_day: null,
      days: [],
      updated: norm(document.querySelector('.suppleMeta time, .supple time')?.textContent),
      index_url: indexUrl,
    };

    if (kind === 'index') {
      const anchors = Array.from(document.querySelectorAll('ul.m_list li.Slot a[href]'));
      result.machines = anchors.map(a => {
        const href = clean(a.href);
        if (!href) return null;
        const mu = new URL(href);
        if (mu.pathname !== `/${HALL}/unit_list`) return null;
        const model = mu.searchParams.get('model') || '';
        const text = norm(a.textContent);
        const cm = text.match(/\|\s*(\d+)台$/);
        const name = model || text.replace(/\s*20円スロット\s*\|\s*\d+台$/, '').trim();
        return {name, model_id: model, count: cm ? Number(cm[1]) : null, url: href};
      }).filter(Boolean);
      remember(result.machines.map(m => m.url));
    } else if (kind === 'list') {
      const title = cleanText(document.querySelector('#graph-sel h2')?.textContent);
      const rateText = norm(document.querySelector('#graph-sel')?.textContent);
      if (!title || !rateText.includes('20円スロット')) {
        throw new Error('20円スロットの機種名を確認できません。');
      }
      result.machine = title;
      const select = document.querySelector('select[name="hist_num"]');
      if (!select) throw new Error('日付選択（hist_num）を確認できません。');
      const options = Array.from(select.querySelectorAll('option')).map(opt => ({
        hist_num: String(opt.value),
        day: norm(opt.textContent),
        selected: opt.selected,
      })).filter(o => /^\d{4}-\d{2}-\d{2}$/.test(o.day) && /^[0-7]$/.test(o.hist_num));
      const active = options.filter(o => o.selected);
      if (active.length !== 1) throw new Error('選択中の日付を一つに特定できません。');
      result.selected_day = active[0].day;
      result.hist_num = Number(active[0].hist_num);
      result.days = options;
      const tables = Array.from(document.querySelectorAll('#graph table.tablesorter')).filter(visible);
      if (tables.length !== 1) throw new Error('表示中の台一覧表を一つに特定できません。');
      const headers = Array.from(tables[0].querySelectorAll('thead tr:first-child th')).map(th => norm(th.textContent));
      const idx = {
        rack: headers.indexOf('台番号'),
        games: headers.indexOf('累計スタート'),
        bb: headers.indexOf('BB回数'),
        rb: headers.indexOf('RB回数'),
        at_art: headers.indexOf('ART回数'),
        my: headers.indexOf('最大持ち玉'),
      };
      if (Object.values(idx).some(i => i < 0)) {
        throw new Error('台一覧表の必要な列（台番号・累計スタート・BB・RB・ART・最大持ち玉）を確認できません。');
      }
      const rows = Array.from(tables[0].querySelectorAll('tbody tr')).map(tr => {
        const cells = Array.from(tr.children).map(td => norm(td.textContent));
        return {
          rack: cells[idx.rack],
          games: cells[idx.games],
          bb: cells[idx.bb],
          rb: cells[idx.rb],
          at_art: cells[idx.at_art],
          my: cells[idx.my],
        };
      });
      result.units = rows;
      result.count = rows.length;
      result.has_graph_tab = !!document.querySelector('form input[name="tab"][value="graph"]');
    } else if (kind === 'graphs') {
      const title = cleanText(document.querySelector('#graph-sel h2')?.textContent);
      const rateText = norm(document.querySelector('#graph-sel')?.textContent);
      if (!title || !rateText.includes('20円スロット')) {
        throw new Error('20円スロットの機種名を確認できません。');
      }
      result.machine = title;
      const items = graphItems();
      if (!items.length) throw new Error('グラフ一覧の台を読み取れません。');
      const days = [...new Set(items.map(i => i.day).filter(Boolean))];
      if (days.length !== 1) throw new Error('グラフ一覧の対象日付を一つに特定できません。');
      result.selected_day = days[0];
      result.units = items.map(i => i.unit);
      result.count = items.length;
      result.graph_racks = items.map(i => i.rack);
      result.day_links = Array.from(document.querySelectorAll('a[href*="/unit_list?"][href*="hist_num="]'))
        .map(a => {
          const href = clean(a.href);
          if (!href) return null;
          const lu = new URL(href);
          return {
            hist_num: lu.searchParams.get('hist_num'),
            label: norm(a.textContent),
            url: href,
          };
        })
        .filter(d => d && /^[0-7]$/.test(d.hist_num || '') && /^\d{1,2}\/\d{1,2}$/.test(d.label));
      if (metadataOnly) {
        result.deferred_graphs = true;
        return result;
      }
      result.graphs = items
        .filter(i => wantedRacks === null || wantedRacks.includes(i.rack))
        .map(({li, rack}) => {
          if (!graphBoxReady(li)) {
            throw new Error('グラフの読み込み完了を待ってください。');
          }
          return {rack, svg: daySvgOf(li).outerHTML, week_svg: weekSvgOf(li)?.outerHTML || null};
        });
    }
    if (!samePage(sourceUrl, location.href)) throw new Error('読み取り中にページが変わりました。');
    return result;
  };

  // 機種のリンクに対象日（hist_num）を足す。日付の切り替えボタンが開くのと同じURL。当日（0）は元のリンクのまま。
  const dated = action => {
    const url = new URL(clean(action.url));
    if (/^[1-7]$/.test(String(action.hist_num ?? ''))) url.searchParams.set('hist_num', String(action.hist_num));
    return url.href;
  };

  const go = action => {
    if (!action || typeof action !== 'object') throw new Error('移動指示が不正です。');
    if (action.type === 'select_day' && /^[0-7]$/.test(String(action.hist_num))) {
      const sel = document.querySelector('select[name="hist_num"]');
      if (sel && sel.form) {
        sel.value = String(action.hist_num);
        sel.form.submit();
        return true;
      }
      const link = Array.from(document.querySelectorAll('a[href*="/unit_list?"][href*="hist_num="]'))
        .find(a => {
          const href = clean(a.href);
          return href && new URL(href).searchParams.get('hist_num') === String(action.hist_num);
        });
      if (link) { link.click(); return true; }
      throw new Error('日付の切り替え操作が見つかりません。');
    }
    if (action.type === 'tab_graph') {
      const input = document.querySelector('form input[name="tab"][value="graph"]');
      const form = input?.closest('form');
      const btn = form?.querySelector('button');
      if (btn) { btn.click(); return true; }
      if (form) { form.submit(); return true; }
      throw new Error('グラフ表示タブのボタンが見つかりません。');
    }
    if ((action.type === 'link' || action.type === 'listed') && clean(action.url)) {
      let target = Array.from(document.querySelectorAll('a[href]')).find(a => samePage(a.href, action.url));
      const withDay = action.type === 'listed' && dated(action) !== new URL(clean(action.url)).href;
      if ((!target || withDay) && action.type === 'listed') {
        let known = target ? [clean(action.url)] : [];
        if (!target) try { known = JSON.parse(sessionStorage.getItem('database-daidata-links') || '[]'); } catch (_) {}
        if (Array.isArray(known) && known.includes(clean(action.url))) {
          target = document.createElement('a');
          target.href = dated(action);
          target.target = '_self';
          document.body.appendChild(target);
          target.click();
          target.remove();
          return true;
        }
      }
      if (!target && action.type === 'link' && new URL(clean(action.url)).pathname === `/${HALL}/list`) {
        target = document.createElement('a');
        target.href = clean(action.url);
        target.target = '_self';
        document.body.appendChild(target);
        target.click();
        target.remove();
        return true;
      }
      if (target) { target.click(); return true; }
    }
    throw new Error('移動先のリンクが表示中のページにありません。自動取り込みを止めます。');
  };

  const nudge = async (el, cancelled) => {
    const room = document.documentElement.scrollHeight - innerHeight;
    const step = Math.max(80, innerHeight);
    if (room > 0) {
      window.scrollBy({top: scrollY + step <= room ? step : -step, behavior: 'instant'});
      await new Promise(resolve => setTimeout(resolve, 350));
      if (cancelled()) throw new Error('停止しました。');
    } else {
      window.dispatchEvent(new Event('scroll'));
      window.dispatchEvent(new Event('resize'));
    }
    el.scrollIntoView({block: 'center', behavior: 'instant'});
  };

  const pageHidden = () => document.visibilityState === 'hidden';
  const prepare = async (cancelled, wantedRacks = null, onHidden = null) => {
    // サイト自身の遅延読み込み（.js-unit-graph）を通常のスクロール操作だけで進める。
    for (const {li, rack} of graphItems()) {
      if (cancelled()) throw new Error('停止しました。');
      if (wantedRacks !== null && !wantedRacks.includes(rack)) continue;
      const current = () => graphItems().find(g => g.rack === rack);
      const ready = () => {
        const c = current();
        return !!c && graphBoxReady(c.li);
      };
      if (ready()) continue;
      li.scrollIntoView({block: 'center', behavior: 'instant'});
      const wait = window.__daidataGraphWaitMs || 12000;
      const nudgeEvery = window.__daidataNudgeMs || 3000;
      let until = Date.now() + wait;
      let nextNudge = Date.now() + nudgeEvery;
      while (!ready() && Date.now() < until) {
        if (cancelled()) throw new Error('停止しました。');
        if (pageHidden()) {
          onHidden?.(true);
          while (pageHidden() && !ready()) {
            if (cancelled()) throw new Error('停止しました。');
            await new Promise(resolve => setTimeout(resolve, 250));
          }
          onHidden?.(false);
          until = Date.now() + wait;
          nextNudge = Date.now() + nudgeEvery;
          continue;
        }
        if (Date.now() >= nextNudge) {
          await nudge(current()?.li || li, cancelled);
          nextNudge = Date.now() + nudgeEvery;
          continue;
        }
        await new Promise(resolve => setTimeout(resolve, 250));
      }
      if (!ready()) {
        const error = new Error('グラフが読み込まれないため停止しました。');
        error.stalled = true;
        const latest = current();
        const holder = latest?.li.querySelector('.js-unit-graph');
        error.graph_wait = {
          rack,
          loaded: holder?.getAttribute('data-loaded') || null,
          has_loading: !!holder?.querySelector('.unit-graph-loading'),
          has_svg: !!(latest && daySvgOf(latest.li)),
          // 通信の失敗（サイトは「グラフを読み込めませんでした」と出し、自分では取り直さない）と、読み込みが始まらない場合を見分ける。
          site_failed: /読み込めませんでした/.test(holder?.textContent || ''),
          requesting: holder?.dataset.loading === '1',
          top: Math.round(holder?.getBoundingClientRect().top ?? -1),
          view: innerHeight,
          visibility: document.visibilityState,
          focused: document.hasFocus(),
        };
        throw error;
      }
    }
  };

  window.databaseDaidata = {read, go, prepare, samePage, readyRacks, pageHidden};
})();
