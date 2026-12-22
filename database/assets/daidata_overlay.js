/* 枠・ドラッグ・倍率はメルヘン・サイトセブンと共通。台データオンライン（101200）の読み取りとページ送りだけ差し替える。 */
(() => {
  document.getElementById('database-daidata-waiting')?.remove();
  const u = new URL(location.href);
  const path = u.pathname.replace(/\/+$/, '');
  if (u.hostname !== 'daidata.goraggio.com' ||
      (path !== '/101200/list' && path !== '/101200/unit_list') ||
      u.searchParams.get('ps') !== 'S' ||
      document.getElementById('database-daidata')) return;
  const {card, grip, mount} = databaseCaptureCard({
    id: 'database-daidata',
    layout: window.__daidataLayout || {},
    save: value => window.pywebview.api.save_overlay_layout(JSON.stringify(value)),
  });
  const makeButton = text => {
    const b = document.createElement('button');
    b.textContent = text;
    b.style.cssText = 'padding:8px 10px;border:none;border-radius:6px;background:#304d6e;color:white;cursor:pointer;font-size:12px;width:100%';
    return b;
  };
  const capture = makeButton('この画面を取り込む');
  const auto = makeButton('自動取り込み：OFF（押すと開始）');
  capture.id = 'database-daidata-capture';
  auto.id = 'database-daidata-auto';
  const starts = {
    top: makeButton('上から取り込む'),
    bottom: makeButton('下から取り込む'),
    tenth: makeButton('10機種目から取り込む'),
    twentieth: makeButton('20機種目から取り込む'),
  };
  starts.top.id = 'database-daidata-top';
  starts.bottom.id = 'database-daidata-bottom';
  starts.tenth.id = 'database-daidata-tenth';
  starts.twentieth.id = 'database-daidata-twentieth';
  const startRow = document.createElement('div');
  startRow.style.cssText = 'display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px';
  startRow.append(...Object.values(starts));
  const dayLabel = document.createElement('label'), day = document.createElement('select');
  dayLabel.textContent = '日付指定取り込み（から）';
  day.id = 'database-daidata-day';
  day.setAttribute('aria-label', '取り込む日付（から）');
  day.style.cssText = 'width:100%;padding:5px;margin-top:4px';
  dayLabel.append(day);
  const untilLabel = document.createElement('label'), until = document.createElement('select');
  untilLabel.textContent = '（まで）';
  until.id = 'database-daidata-until';
  until.setAttribute('aria-label', '取り込む日付（まで）');
  until.style.cssText = 'width:100%;padding:5px;margin-top:4px';
  untilLabel.append(until);
  const progress = document.createElement('div');
  progress.id = 'database-daidata-range';
  progress.style.cssText = 'font-size:11px;white-space:normal;overflow-wrap:anywhere';
  const interval = document.createElement('div');
  interval.textContent = '間隔：3〜5秒ランダム';
  interval.style.fontSize = '11px';
  const status = document.createElement('div');
  status.id = 'database-daidata-status';
  status.style.cssText = 'font-size:11px;white-space:normal;overflow-wrap:anywhere';
  const previous = document.createElement('div');
  previous.id = 'database-daidata-previous';
  previous.style.cssText = 'font-size:11px;white-space:normal;overflow-wrap:anywhere;background:#fff6dc;color:#3a2a00;border-radius:4px;padding:4px;display:none';
  card.append(grip, capture, auto, startRow, dayLabel, untilLabel, progress, previous, interval, status);
  mount();

  let busy = false, alive = true, token = 0, current = null;
  const api = () => window.pywebview.api;
  let markedKey = null;

  const markMachines = async s => {
    if (path !== '/101200/list' || !api().machine_status) return;
    const key = [s.day, s.added, s.kept, s.epoch].join('|');
    if (key === markedKey) return;
    markedKey = key;
    try {
      const machines = (databaseDaidata.read(true).machines || []).map(m => ({model_id: m.model_id, name: m.name, count: m.count}));
      const data = await api().machine_status(JSON.stringify({machines}));
      const byModel = new Map(machines.map((m, i) => [m.model_id, data.status?.[i]]));
      const md = data.day ? `${+data.day.slice(5, 7)}/${+data.day.slice(8, 10)} ` : '';
      for (const a of document.querySelectorAll('ul.m_list li.Slot a[href]')) {
        let model = null;
        try {
          const href = new URL(a.href);
          if (href.pathname.replace(/\/+$/, '') === '/101200/unit_list') model = href.searchParams.get('model');
        } catch (_) {}
        if (!model || !byModel.has(model)) continue;
        a.querySelector('.database-daidata-badge')?.remove();
        const st = byModel.get(model), badge = document.createElement('span');
        badge.className = 'database-daidata-badge';
        let text, bg, fg;
        if (st?.excluded) { text = '対象外'; bg = 'transparent'; fg = '#8a94a6'; }
        else if (!st || !st.done) { text = md + '未取込'; bg = '#e2e2e5'; fg = '#707070'; }
        else if (st.total && st.done >= st.total) { text = `${md}済 ${st.done}/${st.total}`; bg = '#0d8b74'; fg = '#fff'; }
        else { text = `${md}${st.done}/${st.total ?? '?'}`; bg = '#f5a623'; fg = '#1d1d1f'; }
        badge.textContent = text;
        badge.style.cssText = `display:inline-block;margin-left:8px;padding:1px 9px;border-radius:980px;font:600 12px system-ui;background:${bg};color:${fg}`;
        a.append(badge);
      }
    } catch (_) { markedKey = null; }
  };

  const render = s => {
    current = s;
    const dates = s.days || [];
    for (const select of [day, until]) {
      if (Array.from(select.options).map(o => o.value).join() !== dates.join()) {
        select.replaceChildren(...dates.map(value => {
          const o = document.createElement('option');
          o.value = value;
          o.textContent = value;
          return o;
        }));
      }
    }
    day.value = s.day || '';
    until.value = s.until || s.day || '';
    day.disabled = until.disabled = busy || s.enabled;
    capture.disabled = busy || s.enabled || !!s.navigating;
    const chosenDirection = Object.hasOwn(starts, s.direction) ? s.direction : 'top';
    for (const [direction, button] of Object.entries(starts)) {
      button.disabled = busy || s.enabled;
      button.style.opacity = button.disabled ? '.5' : '1';
      const chosen = direction === chosenDirection;
      button.style.outline = chosen ? '3px solid #087d59' : '';
      button.setAttribute('aria-pressed', String(chosen));
    }
    const rest = s.queue || [];
    progress.textContent = (s.finished_days || []).length || rest.length
      ? `済み：${(s.finished_days || []).join('、') || 'なし'}／この後：${rest.join('、') || 'なし'}` : '';
    auto.textContent = s.enabled ? '自動取り込み：ON（押すと停止）'
      : s.resume_at ? `自動取り込み：${s.resume_at}に再開予定（押すと取り消し）`
      : '自動取り込み：OFF（押すと開始）';
    auto.style.background = s.enabled || s.resume_at ? '#b74237' : '#304d6e';
    status.textContent = s.status;
    previous.textContent = s.previous || '';
    previous.style.display = s.previous ? 'block' : 'none';
  };

  const MAX_RETRIES = 3, RETRY_MS = 4000, retryKey = 'database-daidata-retries';
  const HIDDEN_TEXT = '窓が最小化されているため、グラフが読み込まれません。窓を元に戻すと続きます（ほかの窓の後ろに置くのは問題ありません）。';
  const notifyHidden = (hidden, phase) => {
    try {
      api().note?.(JSON.stringify({
        kind: hidden ? 'graph_hidden' : 'graph_visible',
        day: current?.day,
        ...(phase ? {phase} : {}),
      }))?.catch?.(() => {});
    } catch (_) {}
  };
  const retryCounts = () => {
    try {
      const v = JSON.parse(sessionStorage.getItem(retryKey) || '{}');
      return v && typeof v === 'object' && !Array.isArray(v) ? v : null;
    } catch (_) { return null; }
  };
  const retryLater = async (mine, epoch, wanted, stalledRack) => {
    const meta = databaseDaidata.read(true), url = meta.url, counts = retryCounts();
    const targets = meta.graph_racks?.filter(r => wanted === null || wanted.includes(r));
    const recovered = () => {
      if (!targets || !databaseDaidata.readyRacks) return false;
      const nowMeta = databaseDaidata.read(true);
      if (!databaseDaidata.samePage(nowMeta.url, url) || nowMeta.graph_racks?.join() !== meta.graph_racks.join()) return false;
      const ready = databaseDaidata.readyRacks(targets);
      if (Number.isInteger(stalledRack) && meta.graph_racks.includes(stalledRack)) {
        return !targets.includes(stalledRack) || ready.includes(stalledRack);
      }
      return targets.every(r => ready.includes(r));
    };
    const stillCurrent = async () => {
      const s = await api().state();
      return alive && token === mine && s.enabled && s.epoch === epoch;
    };
    if (recovered()) return await stillCurrent() ? 'recovered' : true;
    if (!counts) return 'storage';
    const count = (Number(counts[url]) || 0) + 1;
    if (count > MAX_RETRIES) return 'limit';
    let untilAt = Date.now() + (window.__daidataRetryMs || RETRY_MS), wasHidden = false;
    try {
      while (Date.now() < untilAt) {
        if (!alive || token !== mine) return true;
        if (recovered()) return await stillCurrent() ? 'recovered' : true;
        if (databaseDaidata.pageHidden?.()) {
          if (!wasHidden) { wasHidden = true; notifyHidden(true, 'retry'); }
          status.textContent = HIDDEN_TEXT;
          await new Promise(resolve => setTimeout(resolve, 250));
          untilAt = Date.now() + (window.__daidataRetryMs || RETRY_MS);
          continue;
        }
        if (wasHidden) { wasHidden = false; notifyHidden(false, 'retry'); }
        status.textContent = `グラフが表示されないため、${Math.ceil((untilAt - Date.now()) / 1000)}秒後にこのページを読み込み直して続けます（${count}/${MAX_RETRIES}回目）。`;
        await new Promise(resolve => setTimeout(resolve, Math.min(1000, Math.max(0, untilAt - Date.now()))));
      }
    } finally {
      if (wasHidden) notifyHidden(false, 'retry');
    }
    if (!await stillCurrent()) return true;
    if (recovered()) return 'recovered';
    try {
      sessionStorage.setItem(retryKey, JSON.stringify({...counts, [url]: count}));
      if (Number(retryCounts()?.[url]) !== count) return 'storage';
    } catch (_) { return 'storage'; }
    status.textContent = 'このページを読み込み直しています…';
    location.reload();
    return true;
  };

  const stop = async (message, reason, retries) => {
    token++;
    const s = await api().pause(message || null, reason || null, Number.isInteger(retries) ? retries : null);
    render(s);
  };

  const cycle = async automatic => {
    if (busy || !alive) return;
    busy = true;
    const mine = token;
    let epoch = null, wanted = null;
    try {
      const s = await api().state();
      render(s);
      if (automatic && !s.enabled) return;
      epoch = s.epoch;
      let result = await api().capture(JSON.stringify(databaseDaidata.read(true)), epoch);
      if (result.prepare_graphs) {
        status.textContent = '表示されていないグラフを順に読み込んでいます…';
        wanted = result.wanted_racks ?? null;
        await databaseDaidata.prepare(() => !alive || token !== mine, wanted, hidden => {
          status.textContent = hidden ? HIDDEN_TEXT : '表示されていないグラフを順に読み込んでいます…';
          notifyHidden(hidden);
        });
        if (!alive || token !== mine) return;
        result = await api().capture(JSON.stringify(databaseDaidata.read(false, wanted)), epoch);
      }
      if (!alive || token !== mine) return;
      if (result.state) render(result.state);
      if (result.error) { status.textContent = result.error; return; }
      const latest = await api().state();
      if (latest.epoch !== epoch || (automatic && !latest.enabled)) return;
      if (result.action) {
        const before = databaseDaidata.read(true).url;
        databaseDaidata.go(result.action);
        setTimeout(async () => {
          if (!alive || token !== mine) return;
          try {
            const st = await api().state();
            if (st.epoch !== epoch) { render(st); return; }
            if (databaseDaidata.samePage(databaseDaidata.read(true).url, before)) {
              await stop('リンクを押しても移動しないため停止しました。画面を確認してください。', 'not_moved');
            }
          } catch (_) {}
        }, 8000);
      }
    } catch (error) {
      if (error?.graph_wait && alive && token === mine) {
        try { await api().note?.(JSON.stringify({kind: 'graph_wait', ...error.graph_wait, day: current?.day})); } catch (_) {}
      }
      if (error?.stalled && automatic && alive && token === mine) {
        try {
          const ready = databaseDaidata.readyRacks?.(wanted) || [];
          if (ready.length) {
            const payload = databaseDaidata.read(false, ready);
            payload.partial_graphs = true;
            const staged = await api().capture(JSON.stringify(payload), epoch);
            if (!alive || token !== mine) return;
            if (staged.state) render(staged.state);
            if (staged.error || staged.stale) return;
            if (!staged.partial_saved) throw new Error('グラフの途中保存を確認できませんでした。');
            if (wanted !== null) wanted = wanted.filter(r => !ready.includes(r));
          }
        } catch (failure) {
          if (alive && token === mine) await stop(failure.message || String(failure), 'card_error');
          return;
        }
        let retried = 'storage';
        try { retried = await retryLater(mine, epoch, wanted, error.graph_wait?.rack); } catch (_) {}
        if (retried === true || retried === 'recovered') return;
        if (retried === 'limit' && Number.isInteger(error.graph_wait?.rack) && alive && token === mine) {
          let skipped = null;
          try { skipped = await api().skip_graph?.(error.graph_wait.rack, epoch); } catch (_) {}
          if (skipped?.ok && alive && token === mine) { if (skipped.state) render(skipped.state); return; }
        }
        if (alive && token === mine) {
          await (retried === 'limit'
            ? stop(`${MAX_RETRIES}回読み込み直してもグラフが表示されないため停止しました。画面を確認してください。`, 'graph_retry_limit', MAX_RETRIES)
            : stop('グラフが表示されないため停止しました（読み込み直しの回数を残せないため、読み込み直していません）。画面を確認してください。', 'graph_retry_storage', 0));
        }
        return;
      }
      if (alive && token === mine) await stop(error.message || String(error), 'card_error');
    } finally {
      busy = false;
      if (alive && current) render(current);
    }
  };

  const unfinishedOk = (first, last) => {
    const from = current?.unfinished_from, [a, b] = [first, last || first].sort();
    if (!from || !a || b < from) return false;
    const label = (a > from ? a : from).slice(5).replace('-', '/');
    return confirm(`${label}の分はまだ確定していません（閉店23:30・23:35ごろ最終更新）。\n今取り込むと、営業中・更新前の数値で保存されます。その日の23:30以降に取り込み直すと置き換わります。\n今取り込むときは「OK」を押してください。`) ? true : null;
  };
  const range = () => [day.value || null, until.value && until.value !== day.value ? until.value : null];

  capture.onclick = async () => {
    if (current && !current.today_ok) {
      const ok = unfinishedOk(current.day, current.until);
      if (ok === null) return;
      if (ok) {
        try {
          token++;
          render(await api().configure(false, current.day, current.until || null, null, true));
        } catch (error) { status.textContent = error.message || String(error); return; }
      }
    }
    cycle(false);
  };
  const start = async direction => {
    try {
      if (current?.enabled || current?.resume_at) { await stop(null, 'user_stop'); return; }
      const [first, last] = range(), ok = unfinishedOk(first, last);
      if (ok === null) return;
      try { sessionStorage.removeItem(retryKey); } catch (_) {}
      token++;
      render(await api().configure(true, first, last, direction, ok));
    } catch (error) { status.textContent = error.message || String(error); }
  };
  auto.onclick = () => start(null);
  for (const [direction, button] of Object.entries(starts)) {
    button.onclick = () => { if (!current?.enabled) start(direction); };
  }
  day.onchange = async () => {
    try { token++; render(await api().configure(false, day.value || null)); }
    catch (error) { status.textContent = error.message || String(error); }
  };
  until.onchange = async () => {
    try { token++; render(await api().configure(false, day.value || null, until.value || null)); }
    catch (error) { status.textContent = error.message || String(error); }
  };

  const tick = async () => {
    if (!alive) return;
    try {
      const s = await api().state();
      if (!alive) return;
      render(s);
      markMachines(s);
      if (s.enabled && s.ready && !busy) await cycle(true);
    } catch (_) {}
  };
  addEventListener('beforeunload', () => { alive = false; token++; });
  tick();
  setInterval(tick, 1000);
})();
