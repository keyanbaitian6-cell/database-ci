// 履歴モード。全期間のレコードを組み立てず、入力1本と変更日の完成版だけを扱う。
// 確定点は閲覧一覧1本。日別の原本と閲覧パーツは不変で、一覧を最後に書く。
function vhBytes(text) { return Utilities.newBlob(text).getBytes().length; }
function vhRead(ref) {
  const f = DriveApp.getFileById(ref.id);
  if (f.isTrashed() || f.getName() !== ref.name || f.getSize() !== ref.bytes || ref.bytes > VP_MAX_BYTES) {
    throw new Error('履歴の日別原本が見つかりません。元バックアップからの復旧が必要です。');
  }
  const text = f.getBlob().getDataAsString('UTF-8');
  if (vpHash(text) !== ref.hash) throw new Error('履歴の日別原本が破損しています。上書きせず停止しました。');
  const value = JSON.parse(text);
  if (value.day !== ref.day || value.site !== ref.site) throw new Error('履歴の日別原本の日付が不正です。');
  return value;
}
function vhImmutable(folder, name, text, write) {
  const hash = vpHash(text), bytes = vhBytes(text);
  if (bytes > VP_MAX_BYTES) throw new Error('1日分の統合原本が48MiBを超えます。既存の履歴は保持しました。');
  const matches = folder.getFilesByName(name); let file = null;
  while (matches.hasNext()) {
    const f = matches.next();
    if (!f.isTrashed() && f.getSize() === bytes && vpHash(f.getBlob().getDataAsString('UTF-8')) === hash) { file = f; break; }
  }
  const created = !file;
  if (!file) file = write(folder, null, name, text);
  return {id: file.getId(), name, hash, bytes, created};
}
function vhDayParts(folder, site, day, rows, write) {
  const parts = [], curveParts = []; let batch = [], size = 2, written = 0, writtenBytes = 0;
  const flush = () => {
    if (!batch.length) return;
    const text = '[' + batch.join(',') + ']', hash = vpHash(text), name = vpPartName(site, hash);
    const ref = vhImmutable(folder, name, text, write);
    parts.push({day, hash, count: batch.length, bytes: ref.bytes, id: ref.id,
      file_version: vpVersion(DriveApp.getFileById(ref.id))});
    if (ref.created) { written++; writtenBytes += ref.bytes; }
    batch = []; size = 2;
  };
  // メルヘンは線を外した軽い記録を日別パーツに、線は線パーツに置く（viewer_curves_split.js）。
  // 1本で線パーツの上限を超える線は外さない。
  const split = site === 'meruhen'
    ? vpSplitCurves(rows, curve => vhBytes(vpCanonical(curve)) + 64 <= VP_PART_BYTES)
    : {rows, curves: []};
  for (const row of split.rows.map(vpCanonical).sort()) {
    const bytes = vhBytes(row);
    if (bytes + 2 > VP_PART_BYTES) throw new Error('1台の閲覧用データが1MiBを超えています。');
    if (size + bytes + (batch.length ? 1 : 0) > VP_PART_BYTES) flush();
    size += bytes + (batch.length ? 1 : 0); batch.push(row);
  }
  flush();
  let curveBatch = [], curveSize = 0;
  const head = '{"curves":[', tail = '],"day":' + JSON.stringify(day) + '}';
  const flushCurves = () => {
    if (!curveBatch.length) return;
    const text = head + curveBatch.join(',') + tail, hash = vpHash(text);
    const ref = vhImmutable(folder, vpCurveName(site, hash), text, write);
    curveParts.push({day, hash, count: curveBatch.length, bytes: ref.bytes, id: ref.id});
    if (ref.created) { written++; writtenBytes += ref.bytes; }
    curveBatch = []; curveSize = 0;
  };
  for (const entry of split.curves) {
    const text = vpCanonical(entry), bytes = vhBytes(text);
    if (vhBytes(head + tail) + curveSize + bytes + (curveBatch.length ? 1 : 0) > VP_PART_BYTES) flushCurves();
    curveSize += bytes + (curveBatch.length ? 1 : 0); curveBatch.push(text);
  }
  flushCurves();
  return {parts, curveParts, written, writtenBytes};
}

function vhSync(folder, base, props, adapter, startedAt) {
  const {site, write} = adapter, indexName = vpManifestName(site);
  const indexFile = vpUnique(folder, indexName);
  const old = indexFile ? vpReadManifest(indexFile, site) : null;
  const baseVersion = base ? vpVersion(base) : '';
  // v1の閲覧パーツも消さずに引き継ぐ。原本が無い日は最初の更新時だけパーツから戻す。
  const m = old ? JSON.parse(JSON.stringify(old)) : {header: adapter.header(), parts: [], count: 0};
  m.format = VP_FORMAT; m.version = 2; m.site = site; m.base = baseVersion;
  // Apps Scriptの保存時に解釈できる通常の代入で初期化する。
  if (!m.history_inputs) m.history_inputs = {};
  if (!m.history_progress) m.history_progress = {};
  if (!m.history_baselines) m.history_baselines = {};
  // 入力ごと・日ごとの「前回読んだ中身の目印」と「そのとき出来た日別原本の目印」（2026-12-01）。
  // PCは60日分を毎回書き出すが、変わるのはふつう最新の1日だけ。同じ中身の日を読み直さないことで、
  // 新しい日が1回目の実行で閲覧用に入る（以前は30分ごとの数回に分かれ、2店目が1〜2時間遅れた）。
  if (!m.history_day_inputs) m.history_day_inputs = {};
  if (!m.cloud_days) m.cloud_days = [];
  const days = new Map(m.cloud_days.map(d => [d.day, d]));
  const parts = new Map(), curves = new Map();
  for (const p of m.parts) { if (!parts.has(p.day)) parts.set(p.day, []); parts.get(p.day).push(p); }
  for (const c of m.curve_parts || []) { if (!curves.has(c.day)) curves.set(c.day, []); curves.get(c.day).push(c); }
  const loadDay = day => {
    if (days.has(day)) return vhRead(days.get(day));
    // 日別原本の無い古い日は閲覧用パーツから戻す。外した線も戻す。
    const rows = (parts.get(day) || []).flatMap(p => vpRows(vpReadPart(site, p), p));
    const saved = (curves.get(day) || []).flatMap(c => vpCurveRows(vpReadCurves(site, c), c));
    return adapter.fromViewer(day, m.header, vpRestoreCurves(rows, saved));
  };
  // 線を外す前に作った閲覧用パーツは、日別原本から1回だけ作り直す（30分ごとに24日分ずつ）。
  // 新しく作る一覧は最初から線を外すので作り直さない。
  if (site === 'meruhen' && !props.getProperty('meruhenCurvesSplit')) {
    if (old && old.parts.length) { props.setProperty(site + 'HistoryRebuild', '1'); m.history_rebuild_next = 0; }
    props.setProperty('meruhenCurvesSplit', '1');
  }
  // 移行元・PC再出力も版が変わった場合だけ読む。入力原本は変更・削除しない。
  const inputs = adapter.inputs();
  const failures = adapter.failures();
  const live = new Set(inputs.map(i => i.id));
  for (const table of [m.history_inputs, m.history_progress, m.history_baselines, m.history_day_inputs, failures.reasons, failures.versions]) {
    for (const id of Object.keys(table)) if (!live.has(id)) delete table[id];
  }
  const newFailures = []; let processed = 0, changedDays = 0, written = 0, bytes = 0, readBytes = 0;
  const saveDay=(day,value)=>{
    if (site==='pscube') trimNetProbes(value.data.records);
    const rawText=vpCanonical(value),rawHash=vpHash(rawText);
    if (days.get(day)?.hash===rawHash) return false;
    const rows=adapter.viewer(value);
    if (rows.length>100000) throw new Error('1日分の閲覧記録が10万件を超えています。');
    const published=vhDayParts(folder,site,day,rows,write);
    const rawName='database-history-day-'+site+'-'+day+'-'+rawHash+'.json';
    const {created,...rawRef}=vhImmutable(folder,rawName,rawText,write);
    const probes=site==='pscube' ? value.data.records.filter(r=>r.net_capture?.probe) : [];
    const probeInfo=probes.length ? {probe_bytes:probes.reduce((n,r)=>n+JSON.stringify(r.net_capture.probe).length,0),
      probe_next_expiry:Math.min(...probes.map(r=>Date.parse(r.net_capture.checked_at)+NET_PROBE_DAYS*86400000))} : {};
    days.set(day,{...rawRef,day,site,count:rows.length,...probeInfo});parts.set(day,published.parts);curves.set(day,published.curveParts);
    written+=published.written;bytes+=published.writtenBytes;changedDays++;
    return true;
  };
  const needsInput = i => (m.history_inputs[i.id] !== i.version || (i.baseline && m.history_baselines[i.id] !== i.baseline)) && failures.versions[i.id] !== i.version;
  const pending = inputs.filter(needsInput);
  const touchedMarks = [];
  for (const input of pending.slice(0, 10)) {
    if (readBytes && (Date.now() - startedAt > 150000 || readBytes + input.size > 64 * 1024 * 1024)) break;
    let incoming;
    try { incoming = adapter.read(input); }
    catch (error) {
      if (adapter.transient(error)) continue;
      const f = {name: input.name, reason: String(error.message || error).slice(0, 120), version: input.version,
        checked_at: new Date().toISOString(), size: input.size};
      failures.reasons[input.id] = f; failures.versions[input.id] = input.version; newFailures.push(f);
      continue;
    }
    readBytes += input.size;
    if (vpVersion(input.file) !== input.version) continue;
    const grouped = adapter.group(incoming), allDays = [...grouped.keys()].sort();
    const savedProgress = m.history_progress[input.id];
    const resume = savedProgress?.version === input.version ? savedProgress : null;
    const start = resume?.next || 0;
    let next = start;
    const marks = adapter.dayFingerprint ? (m.history_day_inputs[input.id] || {}) : null;
    // 大きい初回入力は日付単位で途中確定し、次の30分実行で続きから処理する。
    for (; next < allDays.length; next++) {
      if (changedDays >= 24 || (next > start && Date.now() - startedAt > 150000)) break;
      const day = allDays[next], fresh = grouped.get(day);
      const mark = marks ? adapter.dayFingerprint(fresh, input) : null;
      const seen = mark ? marks[day] : null;
      // 前回と同じ中身で、日別原本もそのとき出来たまま（ほかの入力で変わっていない）なら、統合しても同じ原本になる。
      if (seen && seen.in === mark && days.has(day) && days.get(day).hash === seen.out) {
        touchedMarks.push([input.id, day]);
        continue;
      }
      const prior = loadDay(day);
      const value = adapter.merge(prior, fresh, input);
      if (value.day !== day || value.site !== site) throw new Error('統合後の日付が不正です。');
      saveDay(day,value);
      if (mark && days.has(day)) {
        marks[day] = {in: mark, out: days.get(day).hash};
        touchedMarks.push([input.id, day]);
      } else if (marks) delete marks[day];
    }
    if (marks) {
      // 入力から外れた日（60日より前になった日など）の目印は残さない。
      if (next >= allDays.length) { const live = new Set(allDays); for (const day of Object.keys(marks)) if (!live.has(day)) delete marks[day]; }
      if (Object.keys(marks).length) m.history_day_inputs[input.id] = marks; else delete m.history_day_inputs[input.id];
    }
    if (next < allDays.length) m.history_progress[input.id] = {version: input.version, next,
      ...(input.baseline ? {baseline:resume?.baseline || input.baseline} : {})};
    else {
      m.history_inputs[input.id] = input.version;
      if (input.baseline) m.history_baselines[input.id] = resume?.baseline || input.baseline;
      delete m.history_progress[input.id];
      delete failures.versions[input.id]; delete failures.reasons[input.id]; processed++;
    }
    m.header = adapter.mergeHeader(m.header, incoming, input);
    if (next < allDays.length) break;
  }
  // 同じ同期回で後続の入力（3ファイル分割の2店目など）が日別原本を更新した場合、
  // 先に扱った入力の out も最終ハッシュへそろえる（2026-12-02）。
  for (const [id, day] of touchedMarks) {
    const entry = m.history_day_inputs[id] && m.history_day_inputs[id][day];
    if (entry && days.has(day)) entry.out = days.get(day).hash;
  }
  if (site==='pscube') for (const [day,ref] of days) {
    if (changedDays>=24 || Date.now()-startedAt>150000) break;
    if (Number.isFinite(ref.probe_next_expiry) && ref.probe_next_expiry<=Date.now()) saveDay(day,loadDay(day));
  }
  if (props.getProperty(site + 'HistoryRebuild')) {
    let next = m.history_rebuild_next || 0;
    const ordered = [...days.keys()].sort();
    for (; next < ordered.length; next++) {
      if (changedDays >= 24 || Date.now() - startedAt > 150000) break;
      const day = ordered[next], value = vhRead(days.get(day));
      const published = vhDayParts(folder, site, day, adapter.viewer(value), write);
      parts.set(day, published.parts); curves.set(day, published.curveParts);
      written += published.written; bytes += published.writtenBytes; changedDays++;
    }
    m.history_rebuild_next = next < ordered.length ? next : null;
  }
  if (base && vpVersion(base) !== baseVersion) throw new Error('PCの閲覧用が処理中に変更されました。次回やり直します。');
  m.parts = [...parts].sort(([a], [b]) => a.localeCompare(b)).flatMap(([, p]) => p);
  const curveParts = [...curves].sort(([a], [b]) => a.localeCompare(b)).flatMap(([, c]) => c);
  if (curveParts.length) m.curve_parts = curveParts; else delete m.curve_parts;
  m.cloud_days = [...days.values()].sort((a, b) => a.day.localeCompare(b.day));
  m.days = [...new Set([...parts.keys(), ...days.keys()])].sort();
  m.count = m.parts.reduce((n, p) => n + p.count, 0);
  const health=mergeSyncStatus(m.header.sync_status);
  const remainingNow=inputs.filter(needsInput).length+(m.history_rebuild_next != null ? 1 : 0);
  const failuresNow=Object.keys(failures.versions).length;
  const browserReports=pending.filter(i=>i.report).map(i=>i.report);
  const supplement=browserReports.length ? {at:new Date().toISOString(),
    ...Object.fromEntries(['applied','unmatched','mismatched','known'].map(k=>[k,browserReports.reduce((n,r)=>n+(r[k] || 0),0)]))} : null;
  m.header.sync_status={version:1,writes:[],...health,processor_release:SCRIPT_RELEASE,pending:remainingNow,failed_inputs:failuresNow,
    ...(site==='pscube' ? {supplement_supported:true} : {}),
    ...((changedDays || processed || !health?.processed_at) ? {processed_at:new Date().toISOString()} : {}),...(supplement ? {supplement} : {})};
  const {exported_at, ...stableHeader} = m.header;
  m.signature = vpHash(vpCanonical({parts: m.parts.map(({day, hash}) => ({day, hash})), days: m.days, header: stableHeader,
    ...(m.curve_parts ? {curves: m.curve_parts.map(({day, hash}) => ({day, hash}))} : {})}));
  if (old?.signature !== m.signature) m.header.exported_at = new Date(Math.max(Date.now(), Date.parse(old?.header?.exported_at || '') + 1 || 0)).toISOString();
  m.revision = vpHash(vpCanonical({base: m.base, parts: m.parts, days: m.days, header: m.header,
    ...(m.curve_parts ? {curve_parts: m.curve_parts} : {})}));
  vpValidManifest(m, site);
  const text = JSON.stringify(m);
  // 一覧だけに独立した上限。レコード総容量の48MiB制限は適用しない。
  if (vhBytes(text) > 1024 * 1024) throw new Error('履歴の更新一覧が1MiBを超えます。元データを保持して停止しました。');
  if (!old || vpCanonical(old) !== vpCanonical(m)) write(folder, indexFile, indexName, text);
  if (props.getProperty(site + 'HistoryRebuild') && m.history_rebuild_next === null) props.deleteProperty(site + 'HistoryRebuild');
  // 故障した原本の自動削除はしない。未参照の生成物だけ7日後に整理する。
  vpMaintain(folder, site, props, startedAt);
  vhMaintain(folder, site, props, startedAt);
  const remaining = inputs.filter(needsInput).length + (m.history_rebuild_next != null ? 1 : 0);
  const status = {at: new Date().toISOString(), result: Object.keys(failures.versions).length ? 'partial' : 'ok', history: true,
    message: '履歴を日別に保存・' + changedDays + '日更新', processed, remaining,
    viewer_records: m.count, android_records: m.count, backup_records: m.count, records: m.count,
    viewer_bytes: m.parts.reduce((n, p) => n + p.bytes, 0),
    backup_bytes: m.cloud_days.reduce((n, d) => n + d.bytes, 0),
    incremental: {parts: written, bytes}, elapsed_ms: Date.now() - startedAt};
  adapter.save(status, failures);
  return {changed: changedDays > 0, pending: remaining, newFailures, status};
}

// 元バックアップ・現行の全日原本・移行用控えは対象外。未参照の生成原本だけ7日後に整理。
// 時間の上限（VP_MAINTAIN_UNTIL_MS）と1回の上限（200件）で止まったら、続きの位置を残して次の回へ回し、最後まで
// 見たときだけ「整理した」と記録する（2026-11-23、Geminiの点検 M-5①。vpSweep）。
function vhMaintain(folder, site, props, startedAt = Date.now()) {
  const key = site + 'HistoryCleaned';
  if (Date.now() - Number(props.getProperty(key) || 0) < 6 * 3600000) return;
  try {
    const index = vpUnique(folder, vpManifestName(site)), revision = vpVersion(index);
    const m = vpReadManifest(index, site), active = new Set((m.cloud_days || []).map(d => d.id));
    const pattern = new RegExp('^database-history-day-' + site + '-\\d{4}-\\d{2}-\\d{2}-[a-f0-9]{64}\\.json$');
    const cutoff = Date.now() - 7 * 86400000;
    const swept = vpSweep(folder, props, site + 'HistoryCleanToken', startedAt + VP_MAINTAIN_UNTIL_MS, file => {
      if (file.isTrashed() || !pattern.test(file.getName()) || active.has(file.getId()) || file.getLastUpdated().getTime() >= cutoff) return false;
      if (vpVersion(index) !== revision) throw new Error('履歴一覧が更新されました。');
      file.setTrashed(true); return true;
    });
    if (swept.done) props.setProperty(key, String(Date.now()));
  } catch (error) { console.log('古い日別原本の整理は次回再試行します：' + String(error.message || error)); }
}
