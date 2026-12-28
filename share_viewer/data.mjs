// 閲覧専用の共有ページ（2026-10-09）のデータ：Driveのファイル（読むだけのスクリプトが返す）から、
// 店ごとの台・日別の総差枚・イベント・その日のTOP10と強かった機種5選を作る。数え方は
// database_android の dailyNet・calendarDaySummary・PC event_calendar と同じ。
export {roundHalfAway};
import {meruhenNetDetail, meruhenNetHidden, roundHalfAway} from './net.mjs';

export const MERUHEN_STORES = {
  nagamachiminami: {name: 'メルヘンワールド長町南店', short: '長町南'},
  saiwaichou: {name: 'スーパーメルヘンワールド幸町', short: '幸町'},
  vegasnakakecho: {name: 'ベガスベガス名掛丁店', short: 'ベガス名掛丁'},
};
export const STRONG_MACHINE_MIN_RACKS = 2;
/** 差枚ランキングは50位まで（はじめの10位までを開いて見せ、残りは折りたたむ）。強かった機種は10位まで。 */
export const TOP_RACKS = 50, TOP_RACKS_OPEN = 10, TOP_MACHINES = 10;
const DAY = /^\d{4}-\d{2}-\d{2}$/;

/**
 * 表示しない機種（PC core.HIDDEN_MACHINE_WORDS・Android excluded_machines.dart の hiddenMachineWords と同じ）。
 * 幸町の聖闘士星矢 海皇覚醒（1279番台、ずっと稼働停止）は 2026-10-11 利用者の指定で、取り込まず表示もしない。
 * 古い閲覧用ファイルに残っていても出さない。
 */
const HIDDEN_MACHINE_WORDS = {saiwaichou: ['聖闘士星矢海皇覚醒']};

export function isHiddenMachine(store, name) {
  const text = String(name ?? '').normalize('NFKC').replace(/\s+/g, '');
  return (HIDDEN_MACHINE_WORDS[store] ?? []).some(word => text.includes(word));
}

/** 画面に出す機種名：半角カナだけ全角にそろえる（list_views.displayMachineName と同じ）。 */
export function displayMachineName(name) {
  return String(name ?? '').replace(/[｡-ﾟ]+/g, s => s.normalize('NFKC'));
}

/** 機種名の同一判定：半角カナ→全角カナ・`+` と連続空白をそろえて比べる（P-STATION の旧P’s CUBE⇔サイトセブン跨ぎなど）。 */
export function machineIdentity(name) {
  return displayMachineName(name).replaceAll('+', ' ').replace(/\s+/g, ' ').trim();
}

export function sameMachineName(a, b) {
  return a != null && b != null && machineIdentity(a) === machineIdentity(b);
}

export function storeLabel(store, short = false) {
  if (MERUHEN_STORES[store]) return short ? MERUHEN_STORES[store].short : MERUHEN_STORES[store].name;
  const m = /^pscube:c\d+:(\d+(?:\.\d+)?)$/.exec(store);
  // この閲覧専用ページでは「P-STATION」と表記する（利用者指定 2026-10-09。データの名前は pscube のまま）。
  return m ? `P-STATION（${m[1]}スロ）` : store;
}

const int = (v) => (typeof v === 'number' && Number.isFinite(v) ? Math.trunc(v) : null);

/** サイトの数値が異常な台（整備中の 88888888 など）。models.hasImplausibleNumbers と同じ。 */
function implausible(r) {
  return r.games > 20000 || r.bb > 500 || r.rb > 500 || (r.output ?? 0) > 100000;
}

/** 線を外した記録（2026-10-25、tool/viewer_curves_split.js）は、線があるうちにGoogleで計算した推定差枚を使う。
 * 最大持玉・回転数が計算時と違えば、線なしで計算し直すと値がずれるため出さない。線のある記録は null。 */
function remoteCurveNet(graph, r) {
  if (!graph || graph.curve_remote !== true || Array.isArray(graph.curve)) return null;
  const e = graph.net_estimate;
  if (!e || (e.value !== null && !Number.isInteger(e.value)) || typeof e.needs_check !== 'boolean' ||
      e.max_hold !== (r.output ?? null) || e.games !== r.games) return {value: null, needsCheck: false};
  return {value: e.value, needsCheck: e.needs_check};
}

/** メルヘンの閲覧用ファイル（database-viewer.json）の台。差枚は推定差枚。 */
export function meruhenRecords(doc) {
  if (!doc || !Array.isArray(doc.records)) return [];
  const result = [];
  for (const raw of doc.records) {
    if (!raw || !MERUHEN_STORES[raw.store ?? 'nagamachiminami'] || !DAY.test(raw.day ?? '')) continue;
    const rack = int(raw.rack);
    if (rack == null || typeof raw.machine !== 'string') continue;
    if (isHiddenMachine(raw.store ?? 'nagamachiminami', raw.machine)) continue;
    const r = {
      store: raw.store ?? 'nagamachiminami', day: raw.day, machine: raw.machine, rack,
      games: int(raw.games) ?? 0, bb: int(raw.bb) ?? 0, rb: int(raw.rb) ?? 0, output: int(raw.max_hold),
      // 確定が出た台の印🌈（PCで付ける。RAINBOW.md）と、付け外しした時刻（iPhone・共有ページの印と比べる）。
      rainbow: raw.rainbow === true,
      rainbowAt: typeof raw.rainbow_at === 'string' ? raw.rainbow_at : null,
      // 過去7日の70点判定にも、閲覧ページと同じ元の4点・最大持玉を使う。
      graph: raw.graph_measurement ?? null,
    };
    // ジャグラーオンラインの差枚（お試し、JUGGLER_ONLINE.md）があれば推定差枚より優先する。
    if (Number.isInteger(raw.jo_net)) {
      r.net = raw.jo_net;
      r.needsCheck = false;
      r.estimated = false;
    } else {
      const net = meruhenNetHidden(r.store, r.day) ? {value: null, needsCheck: false}
        : remoteCurveNet(raw.graph_measurement, r) ?? meruhenNetDetail(raw.graph_measurement, r.output, r.games);
      r.net = net.value;
      r.needsCheck = net.needsCheck;
      r.estimated = true;
    }
    result.push(r);
  }
  return result;
}

export const RAINBOW = '🌈';

/** 台番号の横の印（確定が出た台は🌈）。 */
export const rackMark = (r) => (r.rainbow ? RAINBOW : '');

/** その店に🌈の付いた台が1台でもあるか（無い店では最終🌈の欄を出さない）。 */
export function storeHasRainbow(byDay, store) {
  for (const [key, racks] of byDay) if (key.startsWith(`${store}|`) && racks.some((r) => r.rainbow)) return true;
  return false;
}

/**
 * 最終🌈：同じ店・同じ台番号で、day 以前に最後に🌈が付いた日（無ければ null）。台番号で見る
 * （PC版 last_rainbow_days・閲覧ページ lastRainbowDay と同じ）。
 */
export function lastRainbowDay(byDay, store, rack, day) {
  let last = null;
  for (const [key, racks] of byDay) {
    const [s, d] = key.split('|');
    if (s !== store || d > day || (last && d <= last)) continue;
    if (racks.some((r) => r.rack === rack && r.rainbow)) last = d;
  }
  return last;
}

/** 最終🌈の表示：その日なら「当日」、前の日なら「9/26（15日前）」、無ければ「なし」。 */
export function lastRainbowText(last, day) {
  if (!last) return 'なし';
  if (last === day) return '当日';
  const days = Math.round((Date.parse(`${day}T00:00:00Z`) - Date.parse(`${last}T00:00:00Z`)) / 86400000);
  return `${Number(last.slice(5, 7))}/${Number(last.slice(8, 10))}（${days}日前）`;
}

/** P’s CUBEの閲覧用ファイル（pscube-viewer-drive.json）の台。差枚は元グラフの差枚。店舗は `pscube:店:貸玉`。 */
/** 補った台の推定差枚（PC anaslo_net.valid・site777_net.valid、閲覧ページ validPscubeNetEstimate・
 *  validSite777NetEstimate と同じ形）。アナスロ（2026-11-06）とサイトセブン（画像の目盛り、2026-11-07）。方式は出典と合わせる。 */
export function pscubeNetEstimate(raw) {
  const e = raw?.net_estimate;
  if (raw?.net_medals != null || !e || typeof e !== 'object') return null;
  if (Object.keys(e).length !== 3 || !Number.isInteger(e.value) || Math.abs(e.value) > 1000000 ||
      typeof e.sure !== 'boolean') return null;
  const supported = raw.source_site === 'site777'
    ? e.method === 'site777-axis-pixels-v2' || (e.method === 'site777-axis-pixels-v1' && e.value % 50 === 0)
    : (raw.source_site === 'anaslo' && e.method === 'anaslo-graph-v1') ||
      (raw.source_site === 'daidata' && e.method === 'daidata-graph-v1');
  if (!supported) return null;
  return {value: e.value, sure: e.sure};
}

/** サイトセブンの台の出典URL（大当り一覧 D3300）の機種の番号。サイトセブン以外・形が違うときは null。 */
export function site777ModelCode(raw) {
  if (raw?.source_site !== 'site777' || typeof raw.source_url !== 'string') return null;
  try {
    const u = new URL(raw.source_url);
    const mdc = u.searchParams.get('mdc');
    return u.origin === 'https://m.site777.jp' && /^\d{1,10}$/.test(mdc ?? '') ? mdc : null;
  } catch { return null; }
}

export function pscubeRecords(doc) {
  if (!doc || doc.format !== 'pscube-viewer' || !Array.isArray(doc.records)) return [];
  const result = [];
  for (const raw of doc.records) {
    if (!raw || !/^c\d+$/.test(raw.store ?? '') || !/^\d+(?:\.\d+)?$/.test(raw.rate ?? '') || !DAY.test(raw.day ?? '')) continue;
    const rack = int(raw.rack);
    if (rack == null || typeof raw.machine !== 'string') continue;
    // 利用者が外すと決めた機種（閲覧ページの pscubeViewerRecords と同じ）。
    if (['沖ドキ', 'オキドキ'].some(word => displayMachineName(raw.machine).includes(word))) continue;
    // 本当の差枚が無い補完の台は推定差枚（確かでなければ※）。合計・順位にも入る（2026-11-06 利用者「全部入れる」）。
    const estimate = pscubeNetEstimate(raw);
    result.push({
      store: `pscube:${raw.store}:${raw.rate}`, day: raw.day, machine: raw.machine, rack,
      games: int(raw.games) ?? 0, bb: int(raw.bb) ?? 0, rb: int(raw.rb) ?? 0, output: int(raw.my),
      net: int(raw.net_medals) ?? estimate?.value ?? null, needsCheck: estimate ? !estimate.sure : false, estimated: !!estimate,
      net_capture:raw.net_capture ?? null,source_site:raw.source_site,
      // サイトセブンで取り込んだ台の機種の番号（出典URLの mdc）。翌日候補の台番から、サイトセブンのその台のページを
      // 開くのに使う（2026-11-15 利用者「P-STATIONのリンクはP'SCUBEではなくサイトセブンにしてほしい」）。
      model_code: site777ModelCode(raw),
    });
  }
  return result;
}

/** 店・日ごとの台（数値異常の台は除く）。 */
export function indexRecords(records) {
  const byDay = new Map(), groups = new Map();
  byDay.issues = [];
  const canonical = v => Array.isArray(v) ? v.map(canonical) : v && typeof v === 'object'
    ? Object.fromEntries(Object.keys(v).sort().map(k => [k, canonical(v[k])])) : v;
  // 通常の1件だけの台は本文を文字列化しない。重複したキーだけ全内容を比較する。
  // P’s CUBE（店は貸玉込み）は同じ営業日・台番号を1台として、機種名違いの衝突も見逃さない（2026-12-13 点検①）。
  // メルヘンは今までどおり機種名も含めて比べる（2026-12-13 利用者「メルヘンは今まで通りにして、P’s CUBEだけ変えて」。
  // 機種の入れ替え日などに同じ台番号へ2機種ある日があり、その日を衝突にして日の集計を消さないため）。
  for (const r of records) {
    const id = JSON.stringify(String(r.store).startsWith('pscube:') ? [r.store, r.day, r.rack] : [r.store, r.day, r.machine, r.rack]);
    const group = groups.get(id);
    if (!group) groups.set(id, {record:r, count:1, signature:null, conflict:false});
    else {
      group.count++;
      group.signature ??= JSON.stringify(canonical(group.record));
      if (JSON.stringify(canonical(r)) !== group.signature) group.conflict = true;
    }
  }
  for (const {record:r, count, conflict} of groups.values()) {
    const key = `${r.store}|${r.day}`;
    if (count > 1) byDay.issues.push({store:r.store, day:r.day, rack:r.rack, machine:r.machine,
      kind:conflict ? 'conflict' : 'duplicate', count});
    if (!byDay.has(key)) byDay.set(key, []);
    if (!conflict && !implausible(r)) byDay.get(key).push(r);
  }
  return byDay;
}

/**
 * 1日ずつ作る（2026-12-25 利用者「メモリ処理も重くなってないか確認してね。クオリティを落とさないように気をつけて」）。
 * 読んだ行（1日ぶん。古いスクリプトの全文なら全部）を台に直して重複・競合を判定し、画面で使う項目だけの小さな記録にする。
 * 元の行は呼び出し側が手放す。1台は日をまたがないので、joinDayRacks でつなぐと、全日をまとめて indexRecords に掛けたときと
 * 並び・重複・競合まで同じになる（値はどれも変えない）。strings は、同じ文字（店・日・機種名など）を1つだけ持つための表。
 */
export function dayRacks(site, rows, strings = new Map()) {
  const one = text => {
    if (typeof text !== 'string') return text;
    if (!strings.has(text)) strings.set(text, text);
    return strings.get(text);
  };
  const byDay = indexRecords(site === 'pscube' ? pscubeRecords({format: 'pscube-viewer', records: rows}) : meruhenRecords({records: rows}));
  const slim = site === 'pscube' ? slimPscube : slimMeruhen;
  return {racks: new Map([...byDay].map(([key, list]) => [key, list.map(r => slim(r, one))])), issues: byDay.issues};
}

// 画面で使う項目だけの記録（項目を1つずつ書くのは、書き写しの { ...r } より1台あたりの大きさが小さくなるため）。
// 競合の判定は、減らす前の全項目で済ませてある。meruhenRecords・pscubeRecords に項目を足したら、ここにも足す
// （test_share_day_racks.mjs が書き忘れを見つける）。グラフは、勝ち負けと70点判定に使う3つの高さだけを持つ。
const slimMeruhen = (r, one) => ({
  store: one(r.store), day: one(r.day), machine: one(r.machine), rack: r.rack, games: r.games, bb: r.bb, rb: r.rb, output: r.output,
  rainbow: r.rainbow, rainbowAt: one(r.rainbowAt),
  graph: r.graph && typeof r.graph === 'object' ? {baseline_y: r.graph.baseline_y, peak_y: r.graph.peak_y, end_y: r.graph.end_y} : r.graph,
  net: r.net, needsCheck: r.needsCheck, estimated: r.estimated,
});
// 差枚を取ったときの控え（net_capture）は、共有カレンダーでは表示に使わないので持ち続けない。
const slimPscube = (r, one) => ({
  store: one(r.store), day: one(r.day), machine: one(r.machine), rack: r.rack, games: r.games, bb: r.bb, rb: r.rb, output: r.output,
  net: r.net, needsCheck: r.needsCheck, estimated: r.estimated, source_site: one(r.source_site), model_code: one(r.model_code),
});

/** dayRacks の結果を順につなぐ（indexRecords と同じ形）。台の配列と記録は写さず、そのまま使う。 */
export function joinDayRacks(parts) {
  const byDay = new Map();
  byDay.issues = [];
  for (const {racks, issues} of parts) {
    for (const [key, list] of racks) byDay.set(key, list);
    for (const issue of issues) byDay.issues.push(issue);
  }
  return byDay;
}

/** 混在する取得元を列挙する。画像由来にアナスロの誤差を流用しない。 */
export function netEstimateNote(records) {
  const sources = new Set(records.filter(r => r.estimated && r.net != null).map(r =>
    !r.store?.startsWith('pscube:') ? 'meruhen' : r.source_site ?? 'unknown'));
  if (!sources.size) return '';
  const notes = {
    site777:'サイトセブンの推定差枚は、グラフ画像の目盛りと線の終点から計算しています。1枚単位の表示でも、1枚単位の精度を保証するものではありません。',
    daidata:'台データオンラインの推定差枚は、日別と7日間のグラフの縮尺・最大持ち玉・BB・RB・G数から計算しています。グラフの1目盛りぶん（数枚〜数十枚）の誤差があります。',
    anaslo:'アナスロの推定差枚は、グラフとBB・RB・G数から計算した集計時点の値です。閉店後の値とずれる場合があります。',
    meruhen:'メルヘンの推定差枚は、グラフと最大持玉から計算しています。',
    unknown:'推定差枚には、取得元の情報から計算した値を含みます。',
  };
  return [...sources].map(site => notes[site] ?? notes.unknown).join('') + '推定値は確定値ではありません。※は要確認の値です。';
}

/**
 * 月間差枚の内訳（2026-12-18 利用者「はいお願い」。SHARED_CALENDAR_UPDATE_20261110.md「推定値をどれだけ含むか」の案）。
 * records には月間差枚と同じ台（byDay の、重複を1件にし、競合・ありえない値を外したあと）を渡す。延べ台数で数える。
 * 取得値＝取得元の差枚（営業終了後の最終値とは限らない）、推定値＝グラフなどから計算した値、
 * 要確認＝推定値のうち確かめが要るもの（推定値の内数で、別に足さない）、差枚なし＝台の記録はあるが差枚が分からない台
 * （月間差枚に入らない）。記録の無い台・日は数えない（設置台数などの母数を推測しない）。
 */
export function netBreakdown(records) {
  const result = {obtained: 0, estimated: 0, review: 0, missing: 0};
  for (const r of records) {
    if (r.net == null) result.missing++;
    else if (r.estimated) { result.estimated++; if (r.needsCheck) result.review++; }
    else result.obtained++;
  }
  return result;
}

/** 内訳の1行（例「取得値 1,200台・推定値 600台（うち要確認 12台）・差枚なし 34台」）。0台の区分は出さない。 */
export function netBreakdownText({obtained, estimated, review, missing}) {
  const n = (v) => v.toLocaleString('en-US');
  return [
    obtained ? `取得値 ${n(obtained)}台` : '',
    estimated ? `推定値 ${n(estimated)}台${review ? `（うち要確認 ${n(review)}台）` : ''}` : '',
    missing ? `差枚なし ${n(missing)}台` : '',
  ].filter(Boolean).join('・');
}

/** 交換単価は丸めず、表示だけ丸める。小額は円で符号を保持する。 */
export function exchangeValue(net, payout) {
  if (net == null || !payout) return '—';
  if (net === 0) return '0円';
  const yen = net * 1000 / payout;
  const sign = net > 0 ? '＋' : '−';
  return Math.abs(yen) < 10000
    ? `約${sign}${Math.round(Math.abs(yen)).toLocaleString('ja-JP')}円`
    : `約${sign}${(Math.abs(yen) / 10000).toLocaleString('ja-JP', {minimumFractionDigits:1, maximumFractionDigits:1})}万円`;
}

/**
 * その台がプラスで終わったか（true/false）、分からなければ null（勝率に数えない）。差枚があればその符号、
 * 無ければグラフの終点がゼロ線より上か（採点の終点と同じく1ピクセル以内はプラスにしない。アナスロ補完は
 * こちらで決まる）。大当たり0回でグラフを取らない台はマイナス。PC core.rack_won・Android SlotRecord.won と同じ。
 */
export function rackWon(r) {
  if (!(r.games > 0)) return null;
  if (r.net != null) return r.net > 0;
  if (r.store.startsWith('pscube:') || meruhenNetHidden(r.store, r.day)) return null;
  const g = r.graph;
  if (g && typeof g === 'object') {
    const end = Number(g.baseline_y) - Number(g.end_y);
    return Number.isFinite(end) ? end > 1 : null;
  }
  return r.bb + r.rb === 0 ? false : null;
}

/**
 * その日の台（店の全台 racks）から、台ごとの勝ち負けを答える関数を返す。差枚もグラフも1台も無い日は、どの台も null
 * （勝率に数えない。2026-12-24）。そういう日に分かるのは「大当たり0回＝マイナス」の台だけなので、そのまま数えると
 * 実際の結果に関係なく必ず「勝率0%」になるため。グラフか差枚が1台でもある日は今までどおり rackWon。
 * PC core.day_results・Android dayOutcomesKnown と同じ。
 */
export const dayOutcomesKnown = (racks) => racks.some(r => r.net != null || (r.graph && typeof r.graph === 'object'));
export const dayWon = (racks) => (dayOutcomesKnown(racks) ? rackWon : () => null);

/**
 * カレンダーの1日に総差枚の代わりに勝率を出すか：差枚の分かる台が、勝ち負けの分かる台の半分に満たない日
 * （2026-10-17 利用者「差枚を出せないところについては勝率を書いてほしい」）。PC core.show_win_rate と同じ。
 */
export const showWinRate = (captured, judged) => judged > 0 && captured * 2 < judged;

/** 「勝率48%」。整数で四捨五入（0.5は切り上げ）。PC core.win_rate_text と同じ。 */
export const winRateText = (won, judged) => `勝率${Math.floor((200 * won + judged) / (2 * judged))}%`;

/**
 * その日の総差枚（差枚のある台だけ足す。1台も無ければ total は null で、0にしない）と、勝ち負けの分かる台数・プラスの台数。
 * racks が1機種だけのときは、wonOf にその日の全台から作った dayWon を渡す。
 */
export function dayNet(racks, wonOf = dayWon(racks)) {
  const nets = racks.filter(r => r.net != null);
  const results = racks.map(r => wonOf(r)).filter(w => w != null);
  const judged = results.length, won = results.filter(Boolean).length;
  return {total: nets.length ? nets.reduce((s, r) => s + r.net, 0) : null, captured: nets.length, racks: racks.length,
          judged, won, winRate: showWinRate(nets.length, judged)};
}

/** 「0回転」「500回転未満」として数える境目（その日のまとめの注記用）。 */
export const LOW_GAMES = 500;

/** その日の台のうち、0回転の台数と、1〜499回転（0回転は含めない）の台数。差枚の取れていない台の目安。 */
export function lowGames(racks) {
  const zero = racks.filter(r => r.games === 0).length;
  const short = racks.filter(r => r.games > 0 && r.games < LOW_GAMES).length;
  return {zero, short};
}

/** 「（40台が0回転。8台が500回転未満）」。どちらも0台なら空。 */
// サイトセブンで「データのない台」だった日ごとの機種数・台数（PCの database/site777_absent.py が書き、Googleの
// 閲覧用スクリプトの ?file=pscube-absent で読む。2026-12-07）。形が違えば null（古いスクリプトの「指定できない」も null）。
export function parseAbsentDays(raw) {
  if (!raw || typeof raw !== 'object' || raw.error || raw.format !== 'pscube-absent-days' || raw.version !== 1 || !Array.isArray(raw.days)) return null;
  const days = {};
  for (const d of raw.days) {
    if (!d || !/^\d{4}-\d{2}-\d{2}$/.test(d.day) || !Number.isSafeInteger(d.machines) || !Number.isSafeInteger(d.racks) || d.machines < 1 || d.racks < 1) continue;
    days[d.day] = {machines: d.machines, racks: d.racks};
  }
  return {store: typeof raw.store === 'string' ? raw.store : 'pscube:c740601:20', days};
}

/** その店・その日の「サイトにデータが無い台」の1行。無ければ ''。 */
export function absentDayText(doc, store, day) {
  const entry = doc && doc.store === store ? doc.days?.[day] : null;
  return entry ? `サイトにデータが無い台：${entry.machines}機種・${entry.racks}台（取り込んでいません）` : '';
}

export function lowGamesNote(racks) {
  const {zero, short} = lowGames(racks);
  const parts = [zero ? `${zero}台が0回転` : '', short ? `${short}台が${LOW_GAMES}回転未満` : ''].filter(Boolean);
  return parts.length ? `（${parts.join('。')}）` : '';
}

/**
 * 閲覧用ファイルの day_summaries（保存したアナスロのHTMLからの日ごとの「何台中何台プラス」。台の数値は無い。
 * 2026-10-18 利用者「各日の勝率、何台中何台プラスで終わったかをそれだけを乗せて欲しい」、PC html_day_summary.py）。
 * `${store}|${day}` → {racks, judged, won}。形のおかしい日は捨てる。カレンダーは台データの無い日にだけ使う。
 */
export function daySummaries(doc) {
  const out = new Map();
  if (!doc || !Array.isArray(doc.day_summaries)) return out;
  for (const d of doc.day_summaries) {
    if (!d || !MERUHEN_STORES[d.store] || !DAY.test(d.day ?? '')) continue;
    const {racks, judged, won} = d;
    if (![racks, judged, won].every(Number.isSafeInteger) || !(0 <= won && won <= judged && judged <= racks)) continue;
    out.set(`${d.store}|${d.day}`, {racks, judged, won});
  }
  return out;
}

/** 台の記録はあるのに、差枚も勝率も出せない日か（カレンダーは代わりに平均回転数を出す。2026-12-24）。 */
export const gamesOnly = (net) => net.racks > 0 && net.total == null && !net.winRate;

/** カレンダーの1日に出すもの：台データがあればその日の差枚・勝率（dayNet）、無ければHTMLの集計（summary）。 */
export function calendarDay(racks, summary) {
  if (racks.length || !summary || summary.judged === 0) return {...dayNet(racks), summary: null};
  return {total: null, captured: 0, racks: summary.racks, judged: summary.judged, won: summary.won, winRate: true, summary};
}

/**
 * カレンダーマスのヒートマップ強弱段階（色覚に配慮した青×橙の発散スケール用）。
 * 店舗ごとの設置台数差に左右されないよう、1台あたりの平均差枚（total / captured）で判定する。
 * 返り値：'plus-3'（+250枚〜）/'plus-2'（+100枚〜）/'plus-1'（+1枚〜）/'zero'（0枚）/
 *         'minus-1'（-99〜-1枚）/'minus-2'（〜-100枚）/'rate'（勝率表示のみ）/
 *         'games'（台の記録はあるが差枚も勝率も無い日＝平均回転数だけ。2026-12-24）/'empty'（記録なし）。
 */
export function dayHeatLevel(net) {
  if (!net) return 'empty';
  if (net.winRate) return 'rate';
  if (gamesOnly(net)) return 'games';
  if (net.total == null || !(net.captured > 0)) return 'empty';
  const avg = net.total / net.captured;
  if (avg >= 250) return 'plus-3';
  if (avg >= 100) return 'plus-2';
  if (avg > 0) return 'plus-1';
  if (avg === 0) return 'zero';
  if (avg > -100) return 'minus-1';
  return 'minus-2';
}

/**
 * 読み込みの失敗の理由（2026-10-18 利用者「最新を読み込んでも毎回一部の更新に失敗しましたと出る」。どの店が何で失敗したか
 * 分からなかった）。Promise.allSettled の1件 r から短い文。成功なら ''。
 */
export function loadFailureReason(r) {
  if (r.status === 'fulfilled') return r.value && !r.value.error ? '' : String(r.value?.error || '中身が空でした').slice(0, 80);
  const e = r.reason;
  if (e?.name === 'AbortError') return '時間切れ（30秒）';
  if (e instanceof TypeError) return '通信できませんでした';
  return String(e?.message || e || '不明なエラー').slice(0, 80);
}

/** [[店の名前, allSettled の1件], …] → 「メルヘン：時間切れ（30秒）、P-STATION：…」（失敗したものだけ）。 */
export const loadFailureText = (entries) => entries.map(([label, r]) => [label, loadFailureReason(r)])
  .filter(([, why]) => why).map(([label, why]) => `${label}：${why}`).join('、');

/** その月の日（`2026-10-01`〜）。month は1〜12。 */
export function monthDayList(year, month) {
  const last = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const ym = `${year}-${String(month).padStart(2, '0')}`;
  return Array.from({length: last}, (_, i) => `${ym}-${String(i + 1).padStart(2, '0')}`);
}

/**
 * 日の並び days の勝率（2026-10-18 利用者「月ごとに月間の勝率出すのと、年間でも見れるページ」）。日ごとにカレンダーと同じ元
 * （台データ、無い日はHTMLの集計）の「勝ち負けの分かる台」「プラスの台」を足して割る（日の勝率の平均ではない）。
 * days＝勝ち負けの分かる台が1台以上あった日の数。
 */
export function periodWinRate(byDay, summaries, store, days) {
  let judged = 0, won = 0, counted = 0;
  for (const day of days) {
    const key = `${store}|${day}`;
    const d = calendarDay(byDay.get(key) ?? [], summaries.get(key));
    if (d.judged > 0) { judged += d.judged; won += d.won; counted++; }
  }
  return {judged, won, days: counted};
}

/** その年の月ごとの勝率（1〜12月）と年間。 */
export function yearWinRates(byDay, summaries, store, year) {
  const months = Array.from({length: 12}, (_, i) => ({month: i + 1, ...periodWinRate(byDay, summaries, store, monthDayList(year, i + 1))}));
  const total = months.reduce((t, m) => ({judged: t.judged + m.judged, won: t.won + m.won, days: t.days + m.days}), {judged: 0, won: 0, days: 0});
  return {months, total};
}

/** 勝率の出せる年（新しい順）。台データの日とHTMLの集計の日から。 */
export function winRateYears(byDay, summaries, store) {
  const years = new Set();
  for (const map of [byDay, summaries]) {
    for (const key of map.keys()) {
      const [s, day] = key.split('|');
      if (s === store) years.add(Number(day.slice(0, 4)));
    }
  }
  return [...years].sort((a, b) => b - a);
}

/** 台番の末尾（0〜9）。差枚の一覧で選んだ末尾の台に印を付ける（2026-11-05）。 */
export const rackSuffix = (rack) => Math.abs(Math.trunc(rack)) % 10;

function groupByMachine(racks) {
  const byMachine = new Map();
  for (const r of racks) {
    if (!byMachine.has(r.machine)) byMachine.set(r.machine, []);
    byMachine.get(r.machine).push(r);
  }
  return byMachine;
}

/** 1台あたりの平均回転数（0回転の台も入れる。四捨五入）。台が無ければ呼ばない。 */
export const averageGames = racks => Math.round(racks.reduce((sum, r) => sum + r.games, 0) / racks.length);

/** その日の差枚TOP50（差枚の多い順）と強かった機種10選（1台あたりの平均回転数、2台以上の機種）。 */
export function daySummary(racks) {
  const top = racks.filter(r => r.net != null).sort((a, b) =>
    b.net - a.net || b.games - a.games || a.rack - b.rack).slice(0, TOP_RACKS);
  const machines = [...groupByMachine(racks)].filter(([, list]) => list.length >= STRONG_MACHINE_MIN_RACKS)
    .map(([machine, list]) => ({machine, racks: list.length, average: averageGames(list)}))
    .sort((a, b) => b.average - a.average || b.racks - a.racks || (a.machine < b.machine ? -1 : a.machine > b.machine ? 1 : 0))
    .slice(0, TOP_MACHINES);
  return {top, machines};
}

/** 機種別の合計差枚上位7件。平均差枚は差枚を取得できた台、平均G数はその機種の記録がある全台で計算する。 */
export function machinePickups(racks) {
  const pickups = [];
  for (const [machine, list] of groupByMachine(racks)) {
    const {total, captured, judged, won} = dayNet(list);
    if (total == null) continue;
    pickups.push({machine, total, captured, racks: list.length, judged, won,
      averageNet: roundHalfAway(total / captured), averageGames: averageGames(list),
      estimated: list.some(r => r.net != null && r.estimated)});
  }
  return pickups.sort((a, b) => b.total - a.total || a.machine.localeCompare(b.machine, 'ja')).slice(0, 7);
}

/** 回転数の多い順の上位（差枚も勝率も無い日の TOP50。同じ回転数は台番号の小さい順。0回転は入れない）。 */
export const gamesTop = (racks) => racks.filter(r => r.games > 0)
  .sort((a, b) => b.games - a.games || a.rack - b.rack).slice(0, TOP_RACKS);

/**
 * 「この日のまとめをコピー」で貼り付ける文（2026-12-24。LINEなどにそのまま貼れる形）。店・日付・イベント名・総差枚・
 * プラスの台数・平均回転数と、機種3つ・台5つ。差枚の分からない台が多い日は総差枚を出さず勝率だけ、差枚も勝率も無い日は
 * 平均回転数だけ（画面のカレンダーと同じ決まり）。その日は機種・台とも回転数の順にする。
 * 接続先（スクリプトのID）を含むリンクは入れない。採点も入れない。
 */
export function dayShareText({store, day, event = '', racks}) {
  if (!racks.length) return '';
  const net = dayNet(racks), byNet = net.total != null && !net.winRate;
  const {top, machines} = daySummary(racks), number = n => n.toLocaleString('en-US');
  const week = '日月火水木金土'[new Date(`${day}T00:00:00Z`).getUTCDay()];
  const estimated = byNet && racks.some(r => r.net != null && r.estimated);
  const head = [
    `${storeLabel(store, true)} ${Number(day.slice(0, 4))}/${Number(day.slice(5, 7))}/${Number(day.slice(8))}（${week}）`,
    event ? `イベント：${event}` : '',
    byNet ? `総差枚：${signed(net.total)}枚（${estimated ? '推定含む・' : ''}${net.racks}台中${net.captured}台分）`
      : net.winRate ? '' : '差枚：記録なし',
    net.judged ? `プラス：${net.judged}台中${net.won}台（${winRateText(net.won, net.judged)}）` : '',
    `平均回転数：${number(averageGames(racks))}G（${net.racks}台）`,
  ];
  const machineLines = byNet
    ? machinePickups(racks).slice(0, 3).map(x => `${displayMachineName(x.machine)} ${signed(x.total)}枚（${x.racks}台）`)
    : machines.slice(0, 3).map(x => `${displayMachineName(x.machine)} 平均${number(x.average)}G（${x.racks}台）`);
  const rackLines = byNet
    ? top.slice(0, 5).map(r => `${r.rack}番 ${displayMachineName(r.machine)} ${signed(r.net)}枚`)
    : gamesTop(racks).slice(0, 5).map(r => `${r.rack}番 ${displayMachineName(r.machine)} ${number(r.games)}G`);
  const part = (title, lines) => (lines.length ? ['', title, ...lines.map((line, i) => `${i + 1}. ${line}`)] : []);
  return [...head.filter(Boolean),
    ...part(byNet ? '機種（合計差枚の多い順）' : '機種（平均回転数の多い順）', machineLines),
    ...part(byNet ? '台（差枚の多い順）' : '台（回転数の多い順）', rackLines)].join('\n');
}

const TIME = /^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:?\d{2})$/;
function parseEventTime(value) {
  if (typeof value !== 'string') return null;
  const m = TIME.exec(value);
  if (!m) return null;
  const fraction = (m[2] ?? '').slice(0, 6).padEnd(6, '0');
  const zone = m[3] === 'Z' ? 'Z' : m[3].replace(/^([+-]\d{2}):?(\d{2})$/, '$1:$2');
  const ms = Date.parse(`${m[1]}.${fraction.slice(0, 3)}${zone}`);
  return Number.isFinite(ms) ? {ms, us: Number(fraction.slice(3, 6))} : null;
}
const compareEventTime = (a, b) => (a.ms !== b.ms ? a.ms - b.ms : a.us - b.us);

/** イベントをまとめる：同じ店・日は入力時刻の新しい方（同じなら後から足した方）、時刻のある方が時刻の無い方に勝つ。 */
export function mergeEvents(...lists) {
  const merged = new Map();
  for (const list of lists) {
    for (const raw of Array.isArray(list) ? list : []) {
      if (!raw || !DAY.test(raw.day ?? '') || typeof raw.store !== 'string') continue;
      const store = raw.rate == null ? raw.store : `pscube:${raw.store}:${raw.rate}`;
      const name = typeof raw.name === 'string' && raw.name.trim() ? raw.name.trim() : null;
      const time = parseEventTime(raw.updated_at);
      const event = {store, day: raw.day, name, at: time ? time.ms : null, atUs: time ? time.us : 0};
      if (event.name == null && event.at == null) continue;
      const key = `${store}|${raw.day}`;
      const old = merged.get(key);
      if (!old || (time != null && (old.at == null || compareEventTime(time, {ms: old.at, us: old.atUs ?? 0}) >= 0))) {
        merged.set(key, event);
      }
    }
  }
  return merged;
}

/** その日の03:00（日本時間、2026-10-26に2時から3時へ）より前に入力したか（＊を付けない）。date_events.enteredInAdvance と同じ。 */
export function enteredInAdvance(event) {
  if (!event) return false;
  let ms = event.at;
  if (ms == null && typeof event.updated_at === 'string') {
    const parsed = parseEventTime(event.updated_at);
    if (!parsed) return false;
    ms = parsed.ms;
  }
  if (ms == null) return false;
  const [y, m, d] = event.day.split('-').map(Number);
  return ms < Date.UTC(y, m - 1, d, 3 - 9);
}

export function eventLabel(event) {
  if (!event || event.name == null) return '';
  return event.name + (enteredInAdvance(event) ? '' : '＊');
}

/** 同じ店・同じイベント名の直近3回。長町南は月曜から日曜までを1回とする。 */
export function eventComparison(events, byDay, store, day) {
  const name = events.get(`${store}|${day}`)?.name;
  if (!name) return {name: '', rounds: [], machines: []};
  const matchingDays = [...events.values()]
    .filter(event => event.store === store && event.name === name)
    .map(event => event.day).sort();
  const mondayOf = (date) => {
    const d = new Date(`${date}T00:00:00Z`);
    return d.setUTCDate(d.getUTCDate() - (d.getUTCDay() + 6) % 7);
  };
  const periods = [];
  for (const eventDay of matchingDays) {
    const days = periods.at(-1);
    const previous = days?.at(-1);
    if (previous && (store === 'nagamachiminami'
      ? mondayOf(previous) === mondayOf(eventDay)
      : calendarDays(previous, eventDay) === 2)) days.push(eventDay);
    else periods.push([eventDay]);
  }
  const latest = periods.findIndex(days => days.includes(day));
  const machines = new Set();
  const rounds = periods.slice(Math.max(0, latest - 2), latest + 1).reverse().map(days => {
    const byMachine = new Map();
    let recordedDays = 0;
    for (const date of days) {
      const racks = byDay.get(`${store}|${date}`) ?? [];
      if (racks.length) recordedDays++;
      const wonOf = dayWon(racks);
      for (const rack of racks) {
        const machine = displayMachineName(rack.machine);
        if (!byMachine.has(machine)) {
          machines.add(machine);
          byMachine.set(machine, {won: 0, judged: 0, captured: 0, total: 0, estimated: false});
        }
        const result = byMachine.get(machine);
        const won = wonOf(rack);
        if (won != null) result.judged++;
        if (won) result.won++;
        if (rack.net != null) {
          result.captured++;
          result.total += rack.net;
          result.estimated ||= rack.estimated === true;
        }
      }
    }
    return {from: days[0], to: days.at(-1), days: days.length, recordedDays, byMachine};
  });
  return {name, rounds, machines: [...machines].sort((a, b) => a.localeCompare(b, 'ja'))};
}

export function signed(n) {
  return (n > 0 ? '+' : n < 0 ? '-' : '') + Math.abs(n).toLocaleString('en-US');
}

/** カレンダーのマス用：10万枚以上は「+13.4万」（狭い画面で桁が切れないため）。 */
export function compactSigned(n) {
  if (Math.abs(n) < 100000) return signed(n);
  return (n > 0 ? '+' : '-') + (Math.round(Math.abs(n) / 1000) / 10).toFixed(1) + '万';
}

/** 日曜始まりの週。月の外は null。 */
export function monthWeeks(year, month) {
  const first = new Date(Date.UTC(year, month - 1, 1));
  const start = new Date(first.getTime() - first.getUTCDay() * 86400000);
  const weeks = [];
  for (let d = start; ; d = new Date(d.getTime() + 7 * 86400000)) {
    const week = Array.from({length: 7}, (_, i) => new Date(d.getTime() + i * 86400000));
    if (week[0].getUTCMonth() !== month - 1 && week[0] > first) break;
    weeks.push(week.map(x => (x.getUTCMonth() === month - 1 ? x.toISOString().slice(0, 10) : null)));
  }
  return weeks;
}

/** リンク・URL・ID のどれからでも、スクリプトのIDを取り出す。 */
export function scriptIdFrom(text) {
  const value = String(text ?? '').trim();
  const match = /#(?:.*&)?s=([A-Za-z0-9_-]+)/.exec(value) || /\/macros\/s\/([A-Za-z0-9_-]+)\/exec/.exec(value);
  const id = match ? match[1] : value;
  return /^[A-Za-z0-9_-]{20,120}$/.test(id) ? id : null;
}

/** リンクの # の後ろの u=（渡した相手の呼び名、英数字と - _ だけ）。無ければ null。 */
export function viewerNameFrom(text) {
  const match = /#(?:.*&)?u=([A-Za-z0-9_-]{1,40})(?:&|$)/.exec(String(text ?? ''));
  return match ? match[1] : null;
}

/** バラエティ（その日その店で1〜3台の機種）。Android `varietyMaxRacks` と同じ。 */
export const VARIETY_MAX_RACKS = 3;
/** 幸町は1〜2台（2026-10-13利用者指定）、ほかの店舗は1〜3台。 */
export const varietyMaxRacksFor = store => store === 'saiwaichou' ? 2 : VARIETY_MAX_RACKS;

// 幸町のバラエティ履歴（2026-10-29 利用者指定）。PC event_history_data・閲覧ページ event_history_model と同じ判定。
// 優・良は表示のたびに機種のその日の合計差枚から決める（保存しない。手入力が優先）。
// 赤字は、今日を除いた直前5暦日に合計差枚が+800枚を超えた日も優の日も無い機種。記録なし・差枚不明の日は超えていないと数える。
export const SAIWAICHOU_GAP_NET = 800, SAIWAICHOU_GAP_DAYS = 5;

/** その日のその保存名の台（indexRecords の、数値異常を除いた台）の合計差枚。台数が週表と違う・差枚の分からない台があれば null。 */
export function saiwaichouMachineNet(racks, count) {
  if (!racks.length || racks.length !== count || racks.some(r => typeof r.net !== 'number' || !Number.isFinite(r.net))) return null;
  return racks.reduce((sum, r) => sum + r.net, 0);
}

/** 2,500枚以上は優、0〜2,499枚は良。マイナス・不明は空欄。 */
export const saiwaichouGrade = total => total == null || total < 0 ? '' : total >= 2500 ? '優' : '良';

/** 赤字判定の最終日：表示週の最後の記録日。ただし今日（日本時間）は含めない。 */
export function saiwaichouGapEnd(lastRecordDay, now = Date.now()) {
  if (!lastRecordDay) return null;
  const yesterday = new Date(now + 9 * 3600000 - 86400000).toISOString().slice(0, 10);
  return lastRecordDay < yesterday ? lastRecordDay : yesterday;
}

/** endDay までの5暦日に、合計差枚が+800枚を超えた日も優の日も無ければ true。dayInfo(日) は {net, grade}。 */
export function saiwaichouGap(endDay, dayInfo) {
  if (!endDay) return false;
  const end = Date.parse(`${endDay}T00:00:00Z`);
  for (let i = 0; i < SAIWAICHOU_GAP_DAYS; i++) {
    const {net, grade} = dayInfo(new Date(end - i * 86400000).toISOString().slice(0, 10));
    if ((net != null && net > SAIWAICHOU_GAP_NET) || grade === '優') return false;
  }
  return true;
}
/** 回っていない台：期間（カレンダーの日数）とゲーム数の選択肢・既定値（閲覧ページ variety_idle.dart と同じ）。 */
export const IDLE_DAY_CHOICES = [3, 5, 7, 10, 14], IDLE_DEFAULT_DAYS = 7;
export const IDLE_GAMES_CHOICES = [500, 1000, 1500, 2000, 3000], IDLE_DEFAULT_GAMES = 1000;

/** [from] から [to] までのカレンダーの日数（両端を含む）。 */
export function calendarDays(from, to) {
  return Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86400000) + 1;
}

/** 店の記録のある日（新しい順）。 */
export function storeDays(byDay, store) {
  const prefix = `${store}|`;
  return [...byDay.keys()].filter(k => k.startsWith(prefix)).map(k => k.slice(prefix.length)).sort().reverse();
}

// 更新すると日別の配列も作り直す。同じ配列では索引を再利用し、印の変更は行の参照に反映される。
const idleDayIndexes = new WeakMap();
function idleDayIndex(rows) {
  let index = idleDayIndexes.get(rows);
  if (!index) {
    index = new Map(rows.map(r => [`${r.machine}|${r.rack}`, r]));
    idleDayIndexes.set(rows, index);
  }
  return index;
}

/**
 * [store] の [day] にバラエティの台のうち、[day] から前へ、記録のある日がどれも [gamesLimit] G未満のまま
 * [minDays] 日（カレンダーの日数）以上続いている台。期間の長い順（同じなら台番号の順）。
 * 同じ店・機種・台番号の記録だけを数え、店に記録がある日にその台の記録が無ければそこで止める（入れ替え前の
 * 別機種を混ぜない）。店に記録が無い日（サイトが落ちていた日など）は飛ばし、期間には含める。
 * 閲覧ページ `idleVarietyRacks`（database_android/lib/variety_idle.dart）と同じ規則。
 */
export function idleVarietyRacks(byDay, store, day, {minDays = IDLE_DEFAULT_DAYS, gamesLimit = IDLE_DEFAULT_GAMES} = {}) {
  const days = storeDays(byDay, store).filter(d => d <= day);
  if (!days.length || days[0] !== day) return [];
  const dayRows = byDay.get(`${store}|${day}`);
  const counts = new Map();
  for (const r of dayRows) counts.set(r.machine, (counts.get(r.machine) ?? 0) + 1);
  const result = [];
  for (const r of dayRows) {
    if (counts.get(r.machine) > varietyMaxRacksFor(store)) continue;
    const run = [];
    const key = `${r.machine}|${r.rack}`;
    for (const d of days) {
      const row = idleDayIndex(byDay.get(`${store}|${d}`)).get(key);
      if (!row || row.games >= gamesLimit) break;
      run.push(row);
    }
    if (!run.length) continue;
    const from = run[run.length - 1].day;
    const span = calendarDays(from, day);
    if (span >= minDays) {
      result.push({latest: run[0], days: run, from, span, maxGames: Math.max(...run.map(x => x.games))});
    }
  }
  return result.sort((a, b) => b.span - a.span || a.latest.rack - b.latest.rack);
}

/*
 * 共有ページから🌈を付ける（2026-10-11 利用者「この虹マークを付けるだけの機能なら共有の方にもつけたい」
 * 「共有の方にも店舗別のバラエティ一覧つけて同じようにしたい」、RAINBOW.md「共有ページから付ける」）。
 * 印は {store, day, rack, on, updated_at}。台の記録の rainbowAt（PCで付け外しした時刻）より新しい印だけ表示に使う。
 */

/** ISOの時刻をミリ秒に（イベントと同じ parseEventTime を共用）。読めなければ NaN。 */
export function isoTime(text) {
  const parsed = parseEventTime(text);
  return parsed ? parsed.ms : NaN;
}

/** 印の形を確かめる（メルヘンの店だけ）。 */
export function validMark(m) {
  return !!m && typeof m === 'object' && Object.hasOwn(MERUHEN_STORES, m.store) && DAY.test(m.day ?? '')
    && Number.isInteger(m.rack) && m.rack > 0 && typeof m.on === 'boolean' && parseEventTime(m.updated_at) != null;
}

/**
 * 🌈を付け外しする前の値を控える（はじめの1回だけ）。更新で変わらなかった日の記録はそのまま使い回すので、印を付け直す前に
 * restoreRainbows で読んだときの値へ戻す（戻さないと、共有から消えた印が残る。2026-12-25）。
 */
export function keepRainbow(before, r) {
  if (before && !before.has(r)) before.set(r, [r.rainbow, r.rainbowAt]);
}
export function restoreRainbows(before) {
  for (const [r, [rainbow, rainbowAt]] of before) { r.rainbow = rainbow; r.rainbowAt = rainbowAt; }
  before.clear();
}

/** 印を台に反映する（小数6桁の時刻比較。新しい方、小数6桁まで同じ時刻なら印を優先し、同内容なら無変更）。変えた台の数を返す。 */
export function applyRainbowMarks(byDay, marks, before = null) {
  let changed = 0;
  for (const m of marks) {
    if (!validMark(m)) continue;
    const markAt = parseEventTime(m.updated_at);
    for (const r of byDay.get(`${m.store}|${m.day}`) ?? []) {
      if (r.rack !== m.rack) continue;
      const rowAt = r.rainbowAt ? parseEventTime(r.rainbowAt) : null;
      if (rowAt && compareEventTime(markAt, rowAt) < 0) continue;
      if (Boolean(r.rainbow) === m.on && r.rainbowAt === m.updated_at) continue;
      keepRainbow(before, r);
      r.rainbow = m.on;
      r.rainbowAt = m.updated_at;
      changed++;
    }
  }
  return changed;
}

/** 印を [into] に足す（同じ店・日・台は小数6桁の時刻の新しい方、同じ時刻なら後から来た方）。 */
export function mergeMarks(into, incoming) {
  const map = new Map();
  for (const list of [into, incoming]) {
    for (const m of list) {
      if (!validMark(m)) continue;
      const key = `${m.store}|${m.day}|${m.rack}`;
      const old = map.get(key);
      if (old && compareEventTime(parseEventTime(m.updated_at), parseEventTime(old.updated_at)) < 0) continue;
      map.set(key, m);
    }
  }
  return [...map.values()];
}

/** 新しく付け外しするときの時刻：今（台の rainbowAt・前の印より必ず後）。 */
export function markTime(now, ...previous) {
  let at = now;
  for (const p of previous) {
    const t = parseEventTime(p);
    if (t && at <= t.ms) at = t.ms + 1;
  }
  return new Date(at).toISOString();
}

/** 🌈の回数を数える日数（選んだ日を含めて30日、PCのバラエティ🌈と同じ）。 */
export const RAINBOW_COUNT_DAYS = 30;

/** 店の台番号ごとの、[day] 以前の最後の🌈と、[day] までの30日の🌈の日数。 */
function rainbowHistory(byDay, store, day) {
  const from = new Date(Date.parse(`${day}T00:00:00Z`) - (RAINBOW_COUNT_DAYS - 1) * 86400000).toISOString().slice(0, 10);
  const last = new Map(), counts = new Map();
  for (const [key, racks] of byDay) {
    const [s, d] = key.split('|');
    if (s !== store || d > day) continue;
    for (const r of racks) {
      if (!r.rainbow) continue;
      if (!last.has(r.rack) || last.get(r.rack) < d) last.set(r.rack, d);
      if (d >= from) counts.set(r.rack, (counts.get(r.rack) ?? 0) + 1);
    }
  }
  return {last, counts};
}

/**
 * バラエティ🌈の一覧（PCのバラエティ🌈のタブ variety_rainbow.variety_rows と同じ）。並べる台と機種名は、その店の
 * 最新の記録の日のバラエティ（その日1〜3台の機種）。数値と🌈は選んだ日 [day] の同じ台番号の記録（無ければ record は null）。
 * 最終🌈（last、その日以前）と30日の🌈の日数（count）。台番号の順。
 */
export function varietyRainbowRows(byDay, store, day) {
  const latest = lineupDay(byDay, store);
  if (!latest) return [];
  const lineup = byDay.get(`${store}|${latest}`) ?? [];
  const counts = new Map();
  for (const r of lineup) counts.set(r.machine, (counts.get(r.machine) ?? 0) + 1);
  const onDay = new Map((byDay.get(`${store}|${day}`) ?? []).map(r => [r.rack, r]));
  const {last, counts: rainbowCounts} = rainbowHistory(byDay, store, day);
  const max = rainbowVarietyMax(store);
  return lineup.filter(r => counts.get(r.machine) <= max)
    .map(current => {
      const record = onDay.get(current.rack) ?? null;
      return {rack: current.rack, machine: current.machine, record,
        dayMachine: record && record.machine !== current.machine ? record.machine : null,
        last: last.get(current.rack) ?? null, count: rainbowCounts.get(current.rack) ?? 0};
    })
    .sort((a, b) => a.rack - b.rack);
}

/**
 * 7日表の並べ方（2026-11-01 利用者「回転数とかでもソートできるようにしておいてほしい」）。値は端末に覚える。
 * 回転数は表示中の日の記録の値。記録の無い台（本日の未取得など）は多い順・少ない順のどちらでも最後（PC版の
 * variety_rainbow の「回転数の多い順・少ない順」と同じ）。同じ回転数は台番号順。
 */
export const ROTATION_SORTS = {grid: '台番号順（7日表）', 'games-desc': '回転数の多い順（7日表）', 'games-asc': '回転数の少ない順（7日表）'};
export function rotationOrder(rows, sort) {
  if (sort !== 'games-desc' && sort !== 'games-asc') return rows;
  const sign = sort === 'games-desc' ? -1 : 1;
  const games = x => (Number.isFinite(x.record?.games) ? x.record.games : null);
  return [...rows].sort((a, b) => Number(games(a) == null) - Number(games(b) == null)
    || sign * ((games(a) ?? 0) - (games(b) ?? 0)) || a.rack - b.rack);
}

/**
 * 全機種の台一覧（2026-11-01 利用者「バラエティ以外の他の機種を一覧でだしつつ、機種だけみたいときは（プルダウン）で
 * 切り替えられるように」「媒体は全て」「共有カレンダーには採点はいらないよ」）。その日のバラエティ🌈の機種
 * （rainbowVarietyMax 台以下の機種）は入れない。並べ方はPC版の機種一覧と同じ（数値の無い台は最後、同じ値は台番号順）。
 */
export const ALL_RACKS_SORTS = {
  rack: '台番号順', 'games-desc': '回転数の多い順', 'games-asc': '回転数の少ない順',
  'net-desc': '差枚の多い順', 'net-asc': '差枚の少ない順', machine: '機種順',
};
export function nonVarietyRacks(racks, store) {
  const counts = new Map();
  for (const r of racks) counts.set(r.machine, (counts.get(r.machine) ?? 0) + 1);
  return racks.filter(r => counts.get(r.machine) > rainbowVarietyMax(store)).sort((a, b) => a.rack - b.rack);
}
export function allRacksOrder(rows, sort) {
  const field = sort.startsWith('games') ? 'games' : sort.startsWith('net') ? 'net' : null;
  const sign = sort.endsWith('-desc') ? -1 : 1;
  const value = x => (field && Number.isFinite(x[field]) ? x[field] : null);
  return [...rows].sort((a, b) => (sort === 'machine' ? displayMachineName(a.machine).localeCompare(displayMachineName(b.machine), 'ja')
    : field ? Number(value(a) == null) - Number(value(b) == null) || sign * ((value(a) ?? 0) - (value(b) ?? 0)) : 0)
    || a.rack - b.rack);
}

/** 本日用の印一覧。未取得の数値行を byDay へ足さず、印だけを別に扱う。 */
export function rainbowTodayRows(byDay, marks, store, day) {
  if (store !== 'saiwaichou') return {lineupDay: null, rows: []};
  const known = new Map([...byDay].filter(([key]) => key.startsWith(`${store}|`) && key.slice(store.length + 1) <= day));
  const source = lineupDay(known, store);
  const markMap = new Map(mergeMarks([], marks).map(m => [`${m.store}|${m.day}|${m.rack}`, m]));
  const rows = varietyRainbowRows(known, store, day).map(x => {
    const actual = x.record;
    const marker = {store, day, rack: x.rack, machine: actual?.machine ?? x.machine,
      rainbow: actual?.rainbow ?? false, rainbowAt: actual?.rainbowAt ?? null};
    const mark = markMap.get(`${store}|${day}|${x.rack}`);
    const rowAt = marker.rainbowAt ? parseEventTime(marker.rainbowAt) : null;
    if (mark && (!rowAt || compareEventTime(parseEventTime(mark.updated_at), rowAt) >= 0)) {
      marker.rainbow = mark.on;
      marker.rainbowAt = mark.updated_at;
    }
    return {...x, marker, imported: !!actual};
  });
  return {lineupDay: source, rows};
}

/**
 * 共有ページ「🌈の記録」（表・空き順）の行（2026-10-16 利用者「青い枠で囲まれてるところが本日みたいな雰囲気でてしまうので、
 * 本日＝開いている日、見ている日に」）。varietyRainbowRows に、選んだ日 [day] が本日 [today] のときの取り込み前の印
 * （rainbowTodayRows と同じ。幸町だけ）を足す。mark＝選んだ日に付け外しする相手（その日の記録か、本日の取り込み前の印。
 * どちらも無ければ null）、open＝台番号を押したときに開く記録（選んだ日に無ければ、それより前の最新の記録）。
 */
export function varietyRecordRows(byDay, marks, store, day, today) {
  const pending = day === today
    ? new Map(rainbowTodayRows(byDay, marks, store, day).rows.map(x => [x.rack, x.marker])) : new Map();
  const before = storeDays(byDay, store).filter(d => d <= day);
  return varietyRainbowRows(byDay, store, day).map(x => {
    const mark = x.record ?? pending.get(x.rack) ?? null;
    let open = x.record;
    for (const d of before) {
      if (open) break;
      open = (byDay.get(`${store}|${d}`) ?? []).find(r => r.rack === x.rack) ?? null;
    }
    return {...x, mark, open, last: mark?.rainbow ? day : x.last};
  });
}

/**
 * 🌈の一覧で「バラエティ」とする台数（2026-10-12 利用者「幸町のバラエティは1台機種限定にして欲しい」）。幸町は1台だけの機種、
 * ほかの店は1〜3台（VARIETY_MAX_RACKS）。回っていない台・翌日候補の「バラエティ」は1〜3台のまま。PC版
 * variety_rainbow.RAINBOW_VARIETY_MAX_RACKS と同じ。
 */
export const RAINBOW_VARIETY_MAX_RACKS = {saiwaichou: 1};
export const rainbowVarietyMax = (store) => RAINBOW_VARIETY_MAX_RACKS[store] ?? VARIETY_MAX_RACKS;

/** ローテーション表の日数（選んだ日を右端に、カレンダーの日数で7日）。 */
export const ROTATION_DAYS = 7;

/** [day] を右端にした [n] 日（カレンダーの日、古い順）。 */
export function windowDays(day, n = ROTATION_DAYS) {
  const end = Date.parse(`${day}T00:00:00Z`);
  return Array.from({length: n}, (_, i) => new Date(end - (n - 1 - i) * 86400000).toISOString().slice(0, 10));
}

/** 閲覧ページ lib/scoring.dart scoreRecord のメルヘン採点v12。推定差枚は採点に使わない。 */
export function meruhenScore(row, history) {
  if (row.games <= 500 || row.bb < 0 || row.rb < 0 || (row.output ?? 0) < 0 || implausible(row)) {
    return {total: null, provisional: true};
  }
  const first = windowDays(row.day, 31)[0];
  const target = Math.max(500, row.games);
  const refs = history.filter(r => r.store === row.store && r.machine === row.machine
    && r.day >= first && r.day < row.day && r.games >= Math.max(500, target / 2)
    && r.games <= target * 2 && !implausible(r));
  const hitRefs = refs.filter(r => r.bb >= 0 && r.rb >= 0);
  const holdRefs = refs.filter(r => r.output != null && r.output >= 0);
  const days = list => new Set(list.map(r => r.day)).size;
  const rank = (value, list, field, maximum) => {
    if (value == null || !list.length) return null;
    const values = list.map(field);
    const percentile = (values.filter(v => v < value).length + 0.5 * values.filter(v => v === value).length) / values.length;
    const weight = Math.pow(row.games / (row.games + 1500) * list.length / (list.length + 20)
      * days(list) / (days(list) + 3), 1 / 3);
    return maximum * (0.5 + weight * (percentile - 0.5));
  };
  const rate = r => (r.bb + r.rb) / r.games;
  const hit = rank(rate(row), hitRefs, rate, 60);
  const rankedHold = rank(row.output, holdRefs, r => r.output, 20);
  const hold = rankedHold == null ? null : Math.max(rankedHold, 20 * Math.min(1, row.output / 19000));
  let positive = null, retention = null;
  const g = row.graph;
  if (g == null && row.bb + row.rb === 0) {
    positive = retention = 0;
  } else if (g && [g.baseline_y, g.peak_y, g.end_y].every(v => typeof v === 'number' && Number.isFinite(v))) {
    const peak = Math.max(0, g.baseline_y - g.peak_y), end = g.baseline_y - g.end_y;
    if (end === 0 || Math.abs(end) > 1) {
      positive = end > 0 ? 10 : 0;
      retention = peak === 0 ? 0 : 10 * Math.max(0, Math.min(1, end / peak));
    }
  }
  const parts = [[hit, 60], [hold, 20], [positive, 10], [retention, 10]];
  const missing = parts.reduce((sum, [value, max]) => sum + (value == null ? max : 0), 0);
  const observed = parts.reduce((sum, [value]) => sum + (value ?? 0), 0);
  return {total: Math.round((observed + missing / 2) * 10) / 10,
    provisional: missing > 0 || row.games < 1500 || Math.min(hitRefs.length, holdRefs.length) < 20
      || Math.min(days(hitRefs), days(holdRefs)) < 3};
}

// 採点の比較相手は店舗・機種ごと。印の付け外しでは採点が変わらないため結果も覚える。
const weeklyScoreCache = new WeakMap();
function weeklyScorer(byDay) {
  let cached = weeklyScoreCache.get(byDay);
  if (!cached) {
    const histories = new Map(), scores = new WeakMap();
    for (const rows of byDay.values()) for (const r of rows) {
      const key = `${r.store}|${r.machine}`;
      if (!histories.has(key)) histories.set(key, []);
      histories.get(key).push(r);
    }
    cached = r => {
      if (!scores.has(r)) scores.set(r, meruhenScore(r, histories.get(`${r.store}|${r.machine}`) ?? []));
      return scores.get(r);
    };
    weeklyScoreCache.set(byDay, cached);
  }
  return cached;
}

/** 幸町の最新の並びの1台機種。選択日を含む7日（2026-10-13 利用者「当日を含む7日間」）、台番号ごと（既存の🌈表と同じ）。 */
export function varietyWeek(byDay, store, day) {
  const days = windowDays(day), score = weeklyScorer(byDay);
  const rows = store === 'saiwaichou' ? varietyRainbowRows(byDay, store, day).map(x => {
    const records = rackDays(byDay, store, x.rack, days).filter(Boolean);
    const high = records.map(record => ({record, score: score(record)})).filter(x => x.score.total != null && x.score.total >= 70);
    high.sort((a, b) => b.score.total - a.score.total || b.record.day.localeCompare(a.record.day));
    return {...x, records, high, rainbowDays: records.filter(r => r.rainbow).length,
      observedDays: records.length, openRecord: high[0]?.record ?? records.at(-1) ?? x.record};
  }) : [];
  return {days, rows, high: rows.filter(x => x.high.length),
    noRainbow: rows.filter(x => x.observedDays > 0 && x.rainbowDays === 0),
    unknown: rows.filter(x => x.observedDays === 0)};
}

/**
 * ローテーション表の1台分：[days] の各日の、同じ台番号の記録（無ければ null）。🌈は record.rainbow。
 * 台番号で見る（機種が入れ替わっても同じ台番号なら続けて並べる。最終🌈と同じ）。
 */
export function rackDays(byDay, store, rack, days) {
  return days.map(d => (byDay.get(`${store}|${d}`) ?? []).find(r => r.rack === rack) ?? null);
}

/** 最後の🌈から何日（[day] に付いていれば0、一度も無ければ null）。 */
export function daysSinceRainbow(last, day) {
  if (!last) return null;
  return Math.round((Date.parse(`${day}T00:00:00Z`) - Date.parse(`${last}T00:00:00Z`)) / 86400000);
}

/** 空き順：最後の🌈から長い台が上（一度も無い台がいちばん上、同じなら台番号の順）。 */
export function byLongestGap(rows, day) {
  const gap = (x) => {
    const n = daysSinceRainbow(x.last, day);
    return n == null ? Infinity : n;
  };
  return [...rows].sort((a, b) => gap(b) - gap(a) || a.rack - b.rack);
}

/**
 * バラエティ🌈の並べる台を取る日：新しい日から見て、その店のふだんの台数（直近14日でいちばん多い日）の8割以上の記録がある日
 * （2026-10-12、サイトが落ちていて一部しか取れていない日の並びにしない）。PC版 variety_rainbow.lineup_day と同じ。
 */
export function lineupDay(byDay, store) {
  const days = storeDays(byDay, store).slice(0, 14);
  if (!days.length) return null;
  const counts = days.map(d => (byDay.get(`${store}|${d}`) ?? []).length);
  const usual = Math.max(...counts);
  return days[counts.findIndex(n => n >= usual * 0.8)];
}

/** 並べ方（PCと同じ）。 */
export const VARIETY_SORTS = {
  '台番順': (a, b) => a.rack - b.rack,
  '最終🌈の古い順': (a, b) => Number(!!a.record?.rainbow) - Number(!!b.record?.rainbow)
    || (a.last ?? '').localeCompare(b.last ?? '') || a.rack - b.rack,
  '機種順': (a, b) => a.machine.localeCompare(b.machine, 'ja') || a.rack - b.rack,
};

/*
 * 末尾別データまとめ（2026-10-12 利用者「幸町にもつくってもらうだけでいい」。閲覧ページ・Android版の
 * database_android/lib/pscube_suffix.dart と同じ店・末尾・ゾロ目）。このページは採点を持たないので、順位は平均差枚の高い順
 * （閲覧ページ・Android版は平均点の順）。差枚の分からない台は平均に入れない。
 */
export const SUFFIX_STORES = ['saiwaichou', 'vegasnakakecho'];
export const SUFFIXES = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9];
export const ZOROME = 100;
export const ZOROME_ENDINGS = [0, 11, 22, 33, 44, 55, 66, 77, 88, 99];
// P’s CUBE（このページでは P-STATION）の末尾・ゾロ目（2026-10-12 利用者「共有のP-stationの方にも末尾データほしいです」。
// 閲覧ページ・Android版の pscubeSuffixes・pscubeZoromeEndings と同じ。台番号に4・9が無い）。
export const PSCUBE_SUFFIXES = [0, 1, 2, 3, 5, 6, 7, 8];
export const PSCUBE_ZOROME_ENDINGS = [0, 11, 22, 33, 55, 66, 77, 88];
export const SUFFIX_PERIODS = {day: ['選択日', 1], week: ['過去7日', 7], month: ['過去30日', 30]};
const isPscube = (store) => /^pscube:/.test(store ?? '');
/** 末尾別データまとめを出す店（幸町と、P’s CUBEの店すべて）。 */
export const hasSuffixSummary = (store) => SUFFIX_STORES.includes(store) || isPscube(store);
export const suffixesOf = (store) => (isPscube(store) ? PSCUBE_SUFFIXES : SUFFIXES);
export const zoromeEndingsOf = (store) => (isPscube(store) ? PSCUBE_ZOROME_ENDINGS : ZOROME_ENDINGS);
export const isZorome = (rack, store = 'saiwaichou') => rack >= 10 && zoromeEndingsOf(store).includes(rack % 100);
export const suffixLabel = (suffix) => (suffix === ZOROME ? 'ゾロ目' : `末尾${suffix}`);

function summarizeSuffix(suffix, entries) {
  const nets = entries.map(r => r.net).filter(v => Number.isFinite(v));
  return {
    suffix, label: suffixLabel(suffix), entries,
    records: entries.length,
    racks: new Set(entries.map(r => r.rack)).size,
    averageGames: entries.length ? entries.reduce((n, r) => n + r.games, 0) / entries.length : null,
    nets: nets.length,
    averageNet: nets.length ? nets.reduce((a, b) => a + b, 0) / nets.length : null,
    plus: nets.filter(v => v > 0).length,
  };
}

/** [store] の [day] までの [days] 日（カレンダーの日）の末尾別のまとめ。順位は平均差枚（表示と同じ整数）の高い順、同じなら同順位。 */
export function suffixReport(byDay, store, day, days = 1) {
  const start = new Date(Date.parse(`${day}T00:00:00Z`) - (days - 1) * 86400000).toISOString().slice(0, 10);
  const suffixes = suffixesOf(store);
  const grouped = new Map(suffixes.map(s => [s, []]));
  const zorome = [];
  for (const d of storeDays(byDay, store)) {
    if (d > day || d < start) continue;
    for (const r of byDay.get(`${store}|${d}`) ?? []) {
      grouped.get(r.rack % 10)?.push(r);   // P’s CUBEの末尾4・9（ほぼ無い）は数えない
      if (isZorome(r.rack, store)) zorome.push(r);
    }
  }
  const order = (a, b) => b.day.localeCompare(a.day) || a.rack - b.rack;
  const summaries = [...suffixes.map(s => summarizeSuffix(s, grouped.get(s).sort(order))), summarizeSuffix(ZOROME, zorome.sort(order))];
  const shown = s => roundHalfAway(s.averageNet);
  const ranked = summaries.filter(s => s.averageNet != null).sort((a, b) => shown(b) - shown(a) || a.suffix - b.suffix);
  const rankOf = s => 1 + ranked.filter(x => shown(x) > shown(s)).length;
  const plain = summaries.filter(s => s.suffix !== ZOROME);
  return {
    summaries, ranked, rankOf, start, end: day,
    leaders: ranked.filter(s => rankOf(s) === 1),
    records: plain.reduce((n, s) => n + s.records, 0),
    racks: plain.reduce((n, s) => n + s.racks, 0),
    days: new Set(summaries.flatMap(s => s.entries.map(r => r.day))).size,
  };
}

// キャラ誕生日（EVENT_CALENDAR.md「キャラ誕生日」、2026-10-18 利用者「足してほしかった」）。
// PC `event_calendar.load_character_birthdays`・Flutter `character_birthdays.dart` と同じ規則：実在する月日だけ、
// 同じ名前・作品は1つ、名前順。一覧は「名前（作品）」、うるう年でない年は2/29生まれを3/1に「（作品、2/29生まれ）」で出す。
export const birthdayKey = (month, day) => `${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;

/** 誕生日一覧（character_birthdays.json の中身）を月日（mm-dd）ごとに読む。形が違えば空。 */
export function parseCharacterBirthdays(doc) {
  const found = new Map();
  if (!doc || typeof doc !== 'object' || !Array.isArray(doc.entries)) return found;
  for (const raw of doc.entries) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) continue;
    const {month, day, name} = raw;
    if (!Number.isInteger(month) || !Number.isInteger(day) || typeof name !== 'string') continue;
    // 実在する月日だけ（うるう年の2024年で確かめるので2/29も入る）。
    const date = new Date(Date.UTC(2024, month - 1, day));
    if (date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) continue;
    const trimmed = name.trim();
    if (!trimmed) continue;
    const work = typeof raw.work === 'string' ? raw.work.trim() : '';
    const key = birthdayKey(month, day);
    const list = found.get(key) ?? [];
    if (!list.some(b => b.name === trimmed && b.work === work)) list.push({name: trimmed, work});
    found.set(key, list);
  }
  const order = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  for (const list of found.values()) list.sort((a, b) => order(a.name, b.name) || order(a.work, b.work));
  return found;
}

/** 一覧に出す「名前（作品）」。[note] は作品の後ろに「、」で足す（2/29生まれなど）。 */
export function characterBirthdayLabel(name, work, note = '') {
  const inside = [work, note].filter(Boolean).join('、');
  return inside ? `${name}（${inside}）` : name;
}

/** その日（yyyy-mm-dd）のキャラ誕生日 [{name, label}]。 */
export function characterBirthdaysOn(birthdays, day) {
  const [y, m, d] = day.split('-').map(Number);
  const shown = (birthdays.get(birthdayKey(m, d)) ?? []).map(b => ({name: b.name, label: characterBirthdayLabel(b.name, b.work)}));
  const leapYear = new Date(Date.UTC(y, 1, 29)).getUTCMonth() === 1;
  if (m === 3 && d === 1 && !leapYear) {
    for (const b of birthdays.get(birthdayKey(2, 29)) ?? []) {
      shown.push({name: b.name, label: characterBirthdayLabel(b.name, b.work, '2/29生まれ')});
    }
  }
  return shown;
}

/** マスに出す「🎂 名前2人＋ほか○名」（閲覧ページ・Androidのマスと同じ）。 */
export function characterBirthdayCellLabel(names) {
  if (!names.length) return '';
  const more = names.length > 2 ? ` ほか${names.length - 2}名` : '';
  return `🎂 ${names.slice(0, 2).join('・')}${more}`;
}

// 宮城県の店舗周年日（EVENT_CALENDAR.md「宮城県の店舗周年日」、2026-12-28）。
// キャラ誕生日と同じ規則：実在する月日だけ（2/29含む）、重複排除、名前順。うるう年でない年は2/29を3/1に「2/29」注記付きで出す。

/** 店舗周年日一覧（miyagi_store_anniversaries.json の中身）を月日（mm-dd）ごとに読む。形が違えば空。 */
export function parseStoreAnniversaries(doc) {
  const found = new Map();
  if (!doc || typeof doc !== 'object' || !Array.isArray(doc.entries)) return found;
  for (const raw of doc.entries) {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) continue;
    const {month, day, name} = raw;
    if (!Number.isInteger(month) || !Number.isInteger(day) || typeof name !== 'string') continue;
    const date = new Date(Date.UTC(2024, month - 1, day));
    if (date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) continue;
    const trimmed = name.trim();
    if (!trimmed) continue;
    const city = typeof raw.city === 'string' ? raw.city.trim() : '';
    const year = Number.isInteger(raw.year) && raw.year >= 1900 && raw.year <= 2100 ? raw.year : null;
    const note = typeof raw.note === 'string' ? raw.note.trim() : '';
    const key = birthdayKey(month, day);
    const list = found.get(key) ?? [];
    if (!list.some(a => a.name === trimmed && a.city === city && a.year === year && a.note === note)) {
      list.push({name: trimmed, city, year, note});
    }
    found.set(key, list);
  }
  const order = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  for (const list of found.values()) {
    list.sort((a, b) => order(a.name, b.name) || order(a.city, b.city) || order(a.note, b.note));
  }
  return found;
}

/** 一覧に出す「店舗名（市区町村・○周年／○年〜・注記）」。 */
export function storeAnniversaryLabel(entry, viewYear, extraNote = '') {
  const parts = [];
  if (entry.city) parts.push(entry.city);
  if (Number.isInteger(entry.year)) {
    if (Number.isInteger(viewYear) && viewYear > entry.year) {
      parts.push(`${viewYear - entry.year}周年／${entry.year}年〜`);
    } else if (Number.isInteger(viewYear) && viewYear === entry.year) {
      parts.push(`${entry.year}年開店`);
    } else {
      parts.push(`${entry.year}年〜`);
    }
  }
  if (entry.note) parts.push(entry.note);
  if (extraNote) parts.push(extraNote);
  return parts.length ? `${entry.name}（${parts.join('・')}）` : entry.name;
}

/** その日（yyyy-mm-dd）の店舗周年日 [{name, city, year, note, label}]。 */
export function storeAnniversariesOn(anniversaries, day) {
  if (!(anniversaries instanceof Map) || !DAY.test(day ?? '')) return [];
  const [y, m, d] = day.split('-').map(Number);
  const shown = (anniversaries.get(birthdayKey(m, d)) ?? []).map(a => ({
    ...a, label: storeAnniversaryLabel(a, y),
  }));
  const leapYear = new Date(Date.UTC(y, 1, 29)).getUTCMonth() === 1;
  if (m === 3 && d === 1 && !leapYear) {
    for (const a of anniversaries.get(birthdayKey(2, 29)) ?? []) {
      shown.push({...a, label: storeAnniversaryLabel(a, y, '2/29')});
    }
  }
  return shown;
}

/** マスに出す「🎉 店舗名2店＋ほか○店」（キャラ誕生日と並列表示）。 */
export function storeAnniversaryCellLabel(names) {
  if (!names.length) return '';
  const more = names.length > 2 ? ` ほか${names.length - 2}店` : '';
  return `🎉 ${names.slice(0, 2).join('・')}${more}`;
}

// 旧Googleスクリプトの1回5,000件制限を守り、失敗時は以降を送らない。
// 呼び出し元は端末の印を保持し、次の操作で再送する（部分成功も同じ時刻で安全に再送）。
export async function sendRainbowBatches(marks, post, canBatch = async () => false) {
  if (marks.length > 5000 && await canBatch() !== true) {
    return {error: '5,000件を超える🌈の共有にはGoogleスクリプトの更新が必要です。端末の印は保持しています。'};
  }
  for (let start = 0; start < marks.length; start += 5000) {
    const result = await post({file: 'rainbow', marks: marks.slice(start, start + 5000)});
    if (result?.ok !== true) return result ?? {error: '返事が読めません'};
  }
  return {ok: true};
}

// 独立保存の印は、一部でも読めなければ書き込みを止める。表示用の寛容な統合とは分ける。
export function storedRainbowMarks(text) {
  if (text === null) return [];
  const marks = JSON.parse(text);
  if (!Array.isArray(marks) || marks.some(m => !validMark(m))) {
    throw new Error('保存済みの🌈を確認できません。');
  }
  return mergeMarks([], marks);
}

export function sharedRainbowCanBatch(doc) {
  return doc?.format === 'database-release' && Array.isArray(doc.capabilities) && doc.capabilities.includes('rainbow-storage-v2');
}

/**
 * お店のひとこと（2026-11-04、利用者が選んだ「お店の昨日のひとこと」。共有カレンダー・閲覧ページの両方で同じ文。
 * 閲覧ページは database_android/lib/day_comment.dart。文の決め方は同じ試験データ day_comment_cases.json で照らし合わせる）。
 *
 * その日の数字から、言い切れることだけを短く書く。設定や勝ちを言い当てる言い方はしない。
 * 1. その日の総差枚（差枚の分かる台が半分以上のときだけ。推定なら「（推定）」）と、何台中何台がプラスか。イベントがあれば先に。
 * 2. この30日（比べられる日＝勝ち負けの分かる台が20台以上の日が10日以上あるとき）の中で、プラスの台の割合が
 *    高い方（4分の3以上の日より高い）・低い方（4分の3以上の日より低い）・真ん中くらいのどれか。
 * 3. 1台あたりの平均差枚がいちばんの機種（差枚の分かる台が3台以上の機種。どれもマイナスならそう書く）。
 * 4. 台番号が4台以上続けてプラスだった所（いちばん長い所）。無ければ、全体より2割以上プラスの割合が高い末尾（8台以上）。
 * racks：{rack, machine, net（null可）, won（null可）, estimated}。recent：前の30日の {judged, won}。
 */
export const COMMENT_RECENT_DAYS = 30, COMMENT_MIN_DAYS = 10, COMMENT_MIN_JUDGED = 20;
export const COMMENT_MACHINE_MIN = 3, COMMENT_RUN_MIN = 4, COMMENT_SUFFIX_MIN = 8;
const COMMENT_WEEKDAYS = ['日', '月', '火', '水', '木', '金', '土'];
export function dayComment({day, event = null, racks, recent = []}) {
  const judged = racks.filter(r => r.won != null), won = judged.filter(r => r.won).length;
  if (!judged.length) return '';
  const nets = racks.filter(r => r.net != null), netsKnown = nets.length * 2 >= judged.length;
  const est = nets.some(r => r.estimated) ? '（推定）' : '';
  const [y, m, d] = day.split('-').map(Number);
  const label = `${m}/${d}（${COMMENT_WEEKDAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()]}）`;
  const total = nets.reduce((s, r) => s + r.net, 0);
  const result = `${netsKnown ? `総差枚${signed(total)}枚${est}で、` : ''}${judged.length}台中${won}台がプラスでした。`;
  const lines = [event ? `${label}はイベント「${event}」の日。${result}` : `${label}は、${result}`];
  // 割合は整数の掛け算で比べる（閲覧ページの Dart と小数の丸めで食い違わないように）。
  const others = recent.filter(x => x.judged >= COMMENT_MIN_JUDGED);
  if (judged.length >= COMMENT_MIN_JUDGED && others.length >= COMMENT_MIN_DAYS) {
    const lower = others.filter(x => x.won * judged.length < won * x.judged).length;
    const higher = others.filter(x => x.won * judged.length > won * x.judged).length;
    const place = lower * 4 >= others.length * 3 ? '高い方' : higher * 4 >= others.length * 3 ? '低い方' : '真ん中くらい';
    lines.push(`この${COMMENT_RECENT_DAYS}日で記録のある${others.length}日の中では、プラスの台の割合が${place}でした。`);
  }
  if (netsKnown) {
    const byMachine = new Map();
    for (const r of nets) byMachine.set(r.machine, [...(byMachine.get(r.machine) ?? []), r.net]);
    const machines = [...byMachine].filter(([, list]) => list.length >= COMMENT_MACHINE_MIN)
      .map(([machine, list]) => ({machine, count: list.length, average: roundHalfAway(list.reduce((s, n) => s + n, 0) / list.length)}))
      .sort((a, b) => b.average - a.average || b.count - a.count || (a.machine < b.machine ? -1 : a.machine > b.machine ? 1 : 0));
    if (machines.length && machines[0].average > 0) {
      const best = machines[0];
      lines.push(`機種別では、${displayMachineName(best.machine)}（${best.count}台）が1台あたり${signed(best.average)}枚${est}でいちばんでした。`);
    } else if (machines.length >= 3) {
      lines.push(`${COMMENT_MACHINE_MIN}台以上ある機種は、どれも1台あたりではマイナスでした。`);
    }
  }
  const plus = new Set(judged.filter(r => r.won).map(r => r.rack));
  let run = null;
  for (const start of [...plus].sort((a, b) => a - b)) {
    if (plus.has(start - 1)) continue;
    let end = start;
    while (plus.has(end + 1)) end++;
    if (end - start + 1 >= COMMENT_RUN_MIN && (!run || end - start > run.end - run.start)) run = {start, end};
  }
  if (run) {
    lines.push(`${run.start}〜${run.end}番は${run.end - run.start + 1}台続けてプラスでした。`);
  } else {
    const bySuffix = new Map();
    for (const r of judged) bySuffix.set(r.rack % 10, [...(bySuffix.get(r.rack % 10) ?? []), r.won]);
    const best = [...bySuffix].filter(([, list]) => list.length >= COMMENT_SUFFIX_MIN)
      .map(([suffix, list]) => ({suffix, judged: list.length, won: list.filter(Boolean).length}))
      .sort((a, b) => b.won * a.judged - a.won * b.judged || b.judged - a.judged || a.suffix - b.suffix)[0];
    // 末尾の割合が全体より2割（COMMENT_SUFFIX_GAP）以上高い：(w/j − W/J) × 5 ≥ 1 を整数で。
    if (best && (best.won * judged.length - won * best.judged) * 5 >= best.judged * judged.length) {
      lines.push(`末尾${best.suffix}は${best.judged}台中${best.won}台がプラスでした。`);
    }
  }
  return lines.join('');
}

/** その店の [day] のひとこと（前の30日の勝ち負けと、その日のイベントを添える）。 */
export function storeDayComment(byDay, store, day, event = null) {
  const own = byDay.get(`${store}|${day}`) ?? [], wonOf = dayWon(own);
  const racks = own.map(r => ({...r, won: wonOf(r)}));
  const recent = [];
  const base = Date.parse(`${day}T00:00:00Z`);
  for (let back = 1; back <= COMMENT_RECENT_DAYS; back++) {
    const other = new Date(base - back * 86400000).toISOString().slice(0, 10);
    const before = byDay.get(`${store}|${other}`) ?? [];
    const results = before.map(dayWon(before)).filter(w => w != null);
    if (results.length) recent.push({judged: results.length, won: results.filter(Boolean).length});
  }
  return dayComment({day, event, racks, recent});
}

/**
 * 台詳細画面の「直近7日間の推移」（2026-11-27）。
 * 同じ店・同じ台番号で [day] 以前に記録のある直近 [limit] 営業日（新しい順）を返す。
 * 機種が入れ替わった前の日も sameMachine=false で区別して含め、履歴の断絶が分かるようにする。
 */
export function rackRecentHistory(byDay, events, store, rack, day, limit = 7) {
  if (!(limit > 0)) return [];
  const found = [];
  for (const d of storeDays(byDay, store)) {
    if (d > day) continue;
    const racks = byDay.get(`${store}|${d}`) ?? [];
    const r = racks.find(x => x.rack === rack);
    if (!r) continue;
    found.push({...r, won: dayWon(racks)(r)});
    if (found.length >= limit) break;
  }
  const currentMachine = found[0]?.machine ?? null;
  return found.map(r => ({
    day: r.day,
    machine: r.machine,
    sameMachine: sameMachineName(r.machine, currentMachine),
    games: r.games,
    bb: r.bb,
    rb: r.rb,
    net: r.net,
    estimated: r.estimated === true,
    needsCheck: r.needsCheck === true,
    rainbow: r.rainbow === true,
    won: r.won,
    event: eventLabel(events?.get(`${store}|${r.day}`)),
  }));
}

/** 検索用の文字正規化：半角カナ・全角英数・カタカナ／ひらがな・大小文字・連続空白のゆらぎを吸収する。 */
export function normalizeSearchText(text) {
  return String(text ?? '')
    .normalize('NFKC')
    .replace(/[\u30a1-\u30f6]/g, ch => String.fromCharCode(ch.charCodeAt(0) - 0x60))
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * 機種名・台番号のクイック検索（2026-11-27）。
 * 対象日配列 [days] に含まれる記録から機種別・台番号別に集計し、クエリに一致する一覧を返す。
 * 機種名は半角カナ→全角カナ（displayMachineName）で統一し、表記ゆれを1つにまとめる。
 */
export function searchStoreEntities(byDay, store, days, query = '') {
  const orderedDays = [...new Set(days)].sort().reverse();
  const machineMap = new Map();
  const rackMap = new Map();
  for (const day of orderedDays) {
    const list = byDay.get(`${store}|${day}`);
    if (!list?.length) continue;
    const wonOf = dayWon(list);
    for (const r of list) {
      const mName = displayMachineName(r.machine);
      // 同じ機種かは machineIdentity でまとめる（2026-11-28 レビュー③。`L 北斗の拳` と `L+北斗の拳` を1件に）。
      // 見出しは新しい日から数えるので、いちばん新しい日の名前（displayMachineName）。
      const mKey = machineIdentity(r.machine);
      let m = machineMap.get(mKey);
      if (!m) {
        m = {
          machine: mName, racksSet: new Set(), records: 0, gamesSum: 0,
          totalNet: 0, captured: 0, judged: 0, won: 0, estimated: false,
          latestDay: day, dayStats: new Map(),
        };
        machineMap.set(mKey, m);
      }
      m.racksSet.add(r.rack);
      m.records++;
      m.gamesSum += r.games;
      const w = wonOf(r);
      if (w != null) m.judged++;
      if (w) m.won++;
      let ds = m.dayStats.get(day);
      if (!ds) { ds = {total: 0, captured: 0, judged: 0, won: 0}; m.dayStats.set(day, ds); }
      if (w != null) ds.judged++;
      if (w) ds.won++;
      if (r.net != null) {
        m.captured++;
        m.totalNet += r.net;
        m.estimated ||= r.estimated === true;
        ds.captured++;
        ds.total += r.net;
      }

      let k = rackMap.get(r.rack);
      if (!k) {
        k = {
          rack: r.rack, latestMachine: mName, latestDay: day,
          daysCount: 0, plusDays: 0, judged: 0, totalNet: 0, captured: 0,
          gamesSum: 0, rainbowDays: 0, estimated: false,
        };
        rackMap.set(r.rack, k);
      }
      k.daysCount++;
      k.gamesSum += r.games;
      if (w != null) k.judged++;
      if (w) k.plusDays++;
      if (r.rainbow) k.rainbowDays++;
      if (r.net != null) {
        k.captured++;
        k.totalNet += r.net;
        k.estimated ||= r.estimated === true;
      }
    }
  }

  const allMachines = [...machineMap.values()].map(m => {
    let plusDays = 0;
    for (const ds of m.dayStats.values()) {
      if (ds.captured > 0 ? ds.total > 0 : ds.judged > 0 && ds.won * 2 > ds.judged) plusDays++;
    }
    return {
      machine: m.machine,
      daysCount: m.dayStats.size,
      plusDays,
      racks: m.racksSet.size,
      records: m.records,
      totalNet: m.captured ? m.totalNet : null,
      captured: m.captured,
      averageNet: m.captured ? roundHalfAway(m.totalNet / m.captured) : null,
      averageGames: m.records ? Math.round(m.gamesSum / m.records) : 0,
      judged: m.judged,
      won: m.won,
      winRatePct: m.judged ? Math.floor((200 * m.won + m.judged) / (2 * m.judged)) : null,
      estimated: m.estimated,
      latestDay: m.latestDay,
    };
  });
  const byPopularity = (a, b) => b.records - a.records || (b.totalNet ?? -Infinity) - (a.totalNet ?? -Infinity) || a.machine.localeCompare(b.machine, 'ja');
  allMachines.sort(byPopularity);

  const norm = normalizeSearchText(query);
  if (!norm) {
    return {
      query: '',
      numericOnly: false,
      featured: allMachines.slice(0, 8),
      machines: allMachines,
      racks: [],
      totalRacks: 0,
    };
  }

  const tokens = norm.split(' ').filter(Boolean);
  const compactQuery = tokens.join('');
  const machines = allMachines.filter(m => {
    const nm = normalizeSearchText(m.machine);
    const nmCompact = nm.replace(/ /g, '');
    return tokens.every(t => nm.includes(t) || nmCompact.includes(t));
  }).sort((a, b) => {
    const na = normalizeSearchText(a.machine).replace(/ /g, '');
    const nb = normalizeSearchText(b.machine).replace(/ /g, '');
    const ra = na === compactQuery ? 0 : na.startsWith(compactQuery) ? 1 : 2;
    const rb = nb === compactQuery ? 0 : nb.startsWith(compactQuery) ? 1 : 2;
    return ra - rb || byPopularity(a, b);
  });

  const strippedRack = norm.replace(/^(?:#|no\.?)|[番台\s]/g, '');
  const numericOnly = /^\d+$/.test(strippedRack);
  const digits = numericOnly ? strippedRack : (/\d+/.exec(norm)?.[0] ?? '');
  let racks = [];
  let totalRacks = 0;
  if (digits) {
    const matched = [...rackMap.values()].filter(k => String(k.rack).includes(digits)).map(k => ({
      rack: k.rack,
      latestMachine: k.latestMachine,
      latestDay: k.latestDay,
      daysCount: k.daysCount,
      plusDays: k.plusDays,
      judged: k.judged,
      totalNet: k.captured ? k.totalNet : null,
      captured: k.captured,
      averageGames: k.daysCount ? Math.round(k.gamesSum / k.daysCount) : 0,
      rainbowDays: k.rainbowDays,
      estimated: k.estimated,
    })).sort((a, b) => {
      const sa = String(a.rack), sb = String(b.rack);
      const ra = sa === digits ? 0 : sa.startsWith(digits) ? 1 : 2;
      const rb = sb === digits ? 0 : sb.startsWith(digits) ? 1 : 2;
      return ra - rb || a.rack - b.rack;
    });
    totalRacks = matched.length;
    racks = matched.slice(0, 50);
  }

  return {query: norm, numericOnly, featured: [], machines, racks, totalRacks};
}

/** 指定機種の日別推移（新しい順）と期間サマリー。 */
export function machineDayHistory(byDay, events, store, machineName, days) {
  const target = displayMachineName(machineName);
  const orderedDays = [...new Set(days)].sort().reverse();
  const entries = [];
  let plusDays = 0, totalRecords = 0, totalNet = 0, captured = 0, gamesSum = 0, judged = 0, won = 0, estimated = false;
  for (const day of orderedDays) {
    const all = byDay.get(`${store}|${day}`) ?? [];
    const list = all.filter(r => sameMachineName(r.machine, machineName));
    if (!list.length) continue;
    const net = dayNet(list, dayWon(all));
    const est = list.some(r => r.net != null && r.estimated);
    const avgNet = net.total != null && net.captured > 0 ? roundHalfAway(net.total / net.captured) : null;
    const avgGames = averageGames(list);
    const isPlus = net.total != null ? net.total > 0 : net.judged > 0 && net.won * 2 > net.judged;
    if (isPlus) plusDays++;
    totalRecords += list.length;
    gamesSum += list.reduce((s, r) => s + r.games, 0);
    judged += net.judged;
    won += net.won;
    if (net.total != null) {
      totalNet += net.total;
      captured += net.captured;
      estimated ||= est;
    }
    entries.push({
      day,
      rawMachine: list[0].machine,
      racks: list.length,
      captured: net.captured,
      total: net.total,
      averageNet: avgNet,
      averageGames: avgGames,
      judged: net.judged,
      won: net.won,
      winRatePct: net.judged ? Math.floor((200 * net.won + net.judged) / (2 * net.judged)) : null,
      rainbowCount: list.filter(r => r.rainbow).length,
      estimated: est,
      event: eventLabel(events?.get(`${store}|${day}`)),
    });
  }
  return {
    machine: target,
    entries,
    summary: {
      days: entries.length,
      plusDays,
      totalRecords,
      totalNet: captured ? totalNet : null,
      captured,
      averageNet: captured ? roundHalfAway(totalNet / captured) : null,
      averageGames: totalRecords ? Math.round(gamesSum / totalRecords) : 0,
      judged,
      won,
      winRatePct: judged ? Math.floor((200 * won + judged) / (2 * judged)) : null,
      estimated,
    },
  };
}

/** 指定台番号の日別推移（新しい順）と期間サマリー。 */
export function rackDayHistory(byDay, events, store, rack, days) {
  const orderedDays = [...new Set(days)].sort().reverse();
  const entries = [];
  let plusDays = 0, judged = 0, totalNet = 0, captured = 0, gamesSum = 0, rainbowDays = 0, estimated = false;
  for (const day of orderedDays) {
    const racks = byDay.get(`${store}|${day}`) ?? [];
    const r = racks.find(x => x.rack === rack);
    if (!r) continue;
    const w = dayWon(racks)(r);
    if (w != null) judged++;
    if (w) plusDays++;
    if (r.rainbow) rainbowDays++;
    gamesSum += r.games;
    if (r.net != null) {
      totalNet += r.net;
      captured++;
      estimated ||= r.estimated === true;
    }
    entries.push({
      day,
      record: r,
      machine: r.machine,
      games: r.games,
      bb: r.bb,
      rb: r.rb,
      net: r.net,
      estimated: r.estimated === true,
      needsCheck: r.needsCheck === true,
      rainbow: r.rainbow === true,
      won: w,
      event: eventLabel(events?.get(`${store}|${day}`)),
    });
  }
  return {
    rack,
    entries,
    summary: {
      days: entries.length,
      plusDays,
      judged,
      totalNet: captured ? totalNet : null,
      captured,
      averageNet: captured ? roundHalfAway(totalNet / captured) : null,
      averageGames: entries.length ? Math.round(gamesSum / entries.length) : 0,
      rainbowDays,
      estimated,
      latestMachine: entries[0] ? displayMachineName(entries[0].machine) : '',
    },
  };
}

/**
 * 各店舗の最新営業日を横並びで比較するまとめ（2026-11-27）。
 * 最新営業日は台データ（byDay）とアナスロHTML集計（summaries）のうち最も新しい日（同日は byDay 優先＝calendarDay と同じ）。
 */
export function latestStoreComparison(byDay, summaries, events, stores) {
  return stores.map(store => {
    const daySet = new Set(storeDays(byDay, store));
    if (summaries) {
      for (const [key, s] of summaries) {
        if (key.startsWith(`${store}|`) && s?.judged > 0) daySet.add(key.slice(store.length + 1));
      }
    }
    const day = [...daySet].sort().at(-1) ?? null;
    if (!day) {
      return {
        store, day: null, event: '', total: null, captured: 0, racks: 0,
        judged: 0, won: 0, winRate: false, winRatePct: null, averageNet: null,
        estimated: false, heat: 'empty', hasRacks: false, hasSummary: false, averageGames: null,
      };
    }
    const racks = byDay.get(`${store}|${day}`) ?? [];
    const summary = summaries?.get(`${store}|${day}`);
    const net = calendarDay(racks, summary);
    return {
      store,
      day,
      event: eventLabel(events?.get(`${store}|${day}`)),
      total: net.total,
      captured: net.captured,
      racks: net.racks,
      judged: net.judged,
      won: net.won,
      winRate: net.winRate,
      winRatePct: net.judged > 0 ? Math.floor((200 * net.won + net.judged) / (2 * net.judged)) : null,
      averageNet: net.total != null && net.captured > 0 ? roundHalfAway(net.total / net.captured) : null,
      estimated: racks.some(r => r.net != null && r.estimated),
      heat: dayHeatLevel(net),
      hasRacks: racks.length > 0,
      hasSummary: !!net.summary,
      // 差枚も勝率も出せない日だけ、平均回転数（それ以外は null）。
      averageGames: gamesOnly(net) ? averageGames(racks) : null,
    };
  });
}

/**
 * 共有カレンダー専用のイベント・特定日参考メモ（2026-12-03 利用者指定「共有カレンダーにだけ出しておいて」、2026-12-11 P-STATION公開取材整理を追記）。
 * 採点・翌日候補・差枚集計には一切使わない。過去データ（〜2026-11-11、P-STATION 暦は〜11-07）の探索結果および公開取材レポートの整理に基づく参考表示。
 */
export const EVENT_TREND_CAVEAT = '過去の記録（〜2026/11/11、P-STATION暦は〜11/7）の探索結果および公開取材レポートの整理に基づく参考メモです。採点・翌日候補には入っていません。公約はなく、今後も続くとは限りません。';

function parseIsoDayParts(day) {
  if (typeof day !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(day)) return null;
  const [y, m, d] = day.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== m - 1 || dt.getUTCDate() !== d) return null;
  return {y, m, d, weekday: dt.getUTCDay()};
}

const toKatakana = s => s.replace(/[\u3041-\u3096]/g, ch => String.fromCharCode(ch.charCodeAt(0) + 0x60));

/** PC・閲覧ページ・共有カレンダーで共通のイベント名正規化（2026-12-05 レビュー⑪）。
 * 先頭・末尾の空白と ＊/* を外し、NFKC・ひらがな→カタカナ・英字小文字化・空白除去する。 */
export function normEventName(eventName) {
  const stripped = String(eventName ?? '').replace(/^[\s\u3000＊*]+|[\s\u3000＊*]+$/g, '');
  return toKatakana(stripped.normalize('NFKC')).toLowerCase().replace(/[\s\u3000]+/g, '');
}

/**
 * 指定された店舗・日付・イベント名に該当する参考メモ一覧を返す（該当なしなら []）。
 * 各要素：{tag, tone: 'strong'|'info'|'caution', text}。
 */
export function eventTrendNotes(store, day, eventName = '') {
  const parts = parseIsoDayParts(day);
  if (!parts) return [];
  const {m, d, weekday} = parts;
  const ev = normEventName(eventName);
  const evUpper = ev.toUpperCase();
  const isDay5 = d === 5 || d === 15 || d === 25;
  const isZorome = d === 11 || d === 22 || m === d;
  const isWeekend = weekday === 0 || weekday === 6;
  const notes = [];

  if (store === 'saiwaichou') {
    const isHanaDay = d === 30 || ev.includes('華ノ日');
    if (isHanaDay) {
      notes.push({
        tag: '毎月30日／華の日',
        tone: 'strong',
        text: '過去421日中13回で通常ハナハナのプラス率59.7%（他日33.4%、+26.3pt・p=0.0002、平均8,508G）。同日のジャグラーは33.6%（他日37.4%、-3.8pt）と弱めでした。',
      });
    }
    if (isDay5) {
      notes.push({
        tag: '5のつく日（前向き検証中）',
        tone: 'strong',
        text: '過去421日中42回でジャグラーのプラス率40.3%（他日37.0%、+3.3pt・p=0.0034・合算p=0.0002）。ハナハナは合算やや低め（p=0.020）でした。',
      });
    }
    if (isZorome) {
      notes.push({
        tag: 'ゾロ目の日（前向き検証中）',
        tone: 'strong',
        text: '過去421日中40回でジャグラーのプラス率40.2%（他日37.0%、+3.2pt・p=0.0034・合算p=0.007）。',
      });
    }
    if (isWeekend && !isHanaDay) {
      notes.push({
        tag: '土日（ハナハナ注意）',
        tone: 'caution',
        text: '過去421日中119日で通常ハナハナのプラス率31.4%（平日35.4%、-4.0pt・p=0.0002）。ジャグラーは平日と差なし（37.3%）でした。',
      });
    }
    return notes;
  }

  if (store === 'pscube:c740601:20') {
    if (isDay5 || ev.includes('進撃')) {
      notes.push({
        tag: '5のつく日／進撃',
        tone: 'strong',
        text: '過去307日中31回でノーマル全体のプラス率45.5%（他日40.3%、+5.2pt・p=0.0002）。既報ではゴーゴージャグラー3が特に強め（22日中21日で月平均超）でした。',
      });
    }
    if (d === 23 || evUpper.includes('REEVOLUTION')) {
      notes.push({
        tag: '毎月23日／RE evolution',
        tone: 'strong',
        text: '過去307日中10回でノーマル全体のプラス率46.8%（他日40.6%、+6.2pt・p=0.0022）。既報では台番下2桁23（1323番マイジャグV）が好調、10/23は3台並び塊も多めでした。',
      });
    }
    if (ev.includes('スロセレ')) {
      notes.push({
        tag: 'スロセレ（前向き検証中）',
        tone: 'info',
        text: '公開レポ確認10回すべて金曜開催で、当日17〜18時中間公開の3機種時間差開示型（全国実測447回は平均-74枚で全体甘めではない）。自前DB過去4回中2回で全台系＋有意な3台並び塊（10/9マイV 22/28、10/30ファンキー 8/8）。当日発表機種と塊への後ヅモ向きでした。',
      });
    }
    if (ev.includes('整列')) {
      notes.push({
        tag: '整列ドリラー取材（前向き検証中）',
        tone: 'info',
        text: '過去3回・答え合わせ27箇所で設置ちょうど3台機種の全台系が4/27（無作為の約4.5倍・p=0.009）。ジャグ・ハナは機種内完結（0/11跨ぎ）、AT・A/BTは半数超が機種跨ぎ（9/16）。非対象台は弱め（32.5%・-294枚）のメリハリ傾向でした。',
      });
    }
    if (ev.includes('大和ノ神') || ev.includes('月読命') || ev.includes('天照大御神')
        || ev.includes('須佐之男命') || ev.includes('火乃迦具土') || ev.includes('建御雷')) {
      notes.push({
        tag: '大和の神（DMM・公開レポ参考）',
        tone: 'info',
        text: '公開レポ確認10回（10/26〜28の3日連続や2のつく日の月読命起用あり）。神名ごとに仕掛けの型が変わり、東北実測73回は平均-79枚・プラス率34.8%と全体甘めではないピックアップ集中型。機種名併記回（例：10/27 天照大御神マイジャグ全）は該当機種優先です。',
      });
    }
    if (evUpper.includes('超REPLAY') || evUpper.includes('REPLAY取材')) {
      notes.push({
        tag: '超RePlay取材（DMM・公開レポ参考）',
        tone: 'info',
        text: '公開レポ確認8回中7回が6のつく日（うち6回が26日）。スロット中心で毎回スマスロ上位台（+5,000〜+16,000pt）とジャグラー定番が掲載されますが、自前DB長期では6のつく日のノーマル全体は差なし（31回・p=0.878）のため一部主力機種の参考止まりです。',
      });
    }
    if (ev.includes('ツキヌケ')) {
      notes.push({
        tag: 'ツキヌケ取材（DMM・確認2回）',
        tone: 'info',
        text: '公開レポ確認2回（7/22・11/1）。11/1はスマスロ北斗が全台プラス（6/6・1088番+11,887pt）、7/22はSBJ・マギレコ・カバネリが掲載。スマスロ主力の強い塊向けですが回数少なく再現性は要観察（機種名併記があれば優先）。',
      });
    }
    if (ev.includes('終末ヘノ挑戦')) {
      notes.push({
        tag: '終末への挑戦（DMM・パチスロ混合）',
        tone: 'caution',
        text: '公開レポ確認6回すべて土日開催のパチ・スロ混合取材。L東京喰種・戦国乙女5・真打吉宗・SAO2等の掲載がある一方、パチンコ比重も高く、自前DB長期では土日のノーマル全体に差なし（87日・p=0.149）のため過度な期待は禁物です。',
      });
    }
    if (evUpper.includes('COMEBACK')) {
      notes.push({
        tag: 'COME BACK取材（DMM・1回のみ）',
        tone: 'info',
        text: '公開レポ確認1回（11/6・パチスロ混合。スロはかぐや様・ゴジエヴァ2掲載）。まだ1回のみで再現未確認です。',
      });
    }
    if (evUpper.includes('CLIMAX')) {
      notes.push({
        tag: 'CLIMAX（DMM・1回のみ）',
        tone: 'info',
        text: '公開レポ確認1回（6/30・パチスロ混合。スロはジャグラーガールズSS・カバネリ海門掲載）。まだ1回のみで再現未確認です。',
      });
    }
    if (ev.includes('アルティメットスロット') || evUpper.includes('ULTIMATESLOT')) {
      notes.push({
        tag: 'アルティメットスロット（DMM・1回のみ）',
        tone: 'info',
        text: '公開レポ確認1回（2/4・スロット専。モンキーV・L東京喰種掲載）。まだ1回のみで再現未確認です。',
      });
    }
    if (ev.includes('全国結集')) {
      notes.push({
        tag: '全国結集取材（DMM・1回のみ）',
        tone: 'info',
        text: '公開レポ確認1回（9/19。リコリコ+8,800枚・青ブタ+8,600枚・真打吉宗+7,900枚など機種単位で好調台複数）。まだ1回のみで再現未確認です。',
      });
    }
    if (ev.includes('スロパチガール')) {
      notes.push({
        tag: 'スロパチガール来店S（公開レポ参考）',
        tone: 'info',
        text: 'ホールナビ全国1,670件で平均+33枚・稼働+903G増。P-STATION詳細確認（11/14・並び85人・29台平均+1,728枚）では4〜5台並び×7箇所（AT/BT系は機種跨ぎ4箇所、マイジャグVIは機種内4台並び）。詳細確認1回のため再現は継続観察です。',
      });
    }
    if (!ev.includes('スロパチガール') && (ev.includes('スロパチステーション') || ev.includes('スロパチ来店'))) {
      notes.push({
        tag: 'スロパチ来店取材（公開レポ参考）',
        tone: 'info',
        text: 'P-STATION詳細確認（11/27赤・並び416人・109台平均+1,292枚）では真打吉宗4/4・スマスロ北斗6/6・マイV 10/11など全台・高配分が複数。一方ゴージャグ3（2/31）など非対象は弱めのメリハリ。詳細確認1回のため再現は継続観察です。',
      });
    }
    if (ev.includes('ジャンジャンドリドリ')) {
      notes.push({
        tag: 'ジャンジャンドリドリ（1回のみ）',
        tone: 'info',
        text: '11/7はプラス率46.9%・平均+277枚・ジャグラー61%・最長11台並び（p=0.007）。まだ1回のみで再現未確認です。',
      });
    }
    if (evUpper.includes('THECENTERA')) {
      notes.push({
        tag: 'THE CENTER A（注意）',
        tone: 'caution',
        text: '過去3回平均33.4%・-126枚で、全台・末尾・並びの有意検出はいずれも0回でした。',
      });
    }
    if (evUpper.includes('CODENUMBER')) {
      notes.push({
        tag: 'CODE NUMBER（注意）',
        tone: 'caution',
        text: '過去4回すべてで末尾の有意な偏りは確認されていません（0/4日）。',
      });
    }
    const isKiwami = ev.includes('極取材') || ev.includes('極調査') || ev.includes('極スロ')
      || ev.startsWith('極') || ev.endsWith('極');
    if (isKiwami && !notes.length) {
      notes.push({
        tag: '極シリーズ（注意）',
        tone: 'caution',
        text: '過去4回の調査では全台系の有意検出は0回でした。過度な期待は禁物です。',
      });
    }
    return notes;
  }

  if (store === 'nagamachiminami') {
    if (ev.includes('バラエティ')) {
      notes.push({
        tag: 'バラエティ週',
        tone: 'info',
        text: '過去7日で1〜3台機種のプラス率39.9%（他週35〜38%）、+3,000枚超が1日8〜10機種に増加。ただし前日や過去回からのローテーション読みは困難でした。',
      });
    }
    if (ev.includes('4台構成')) {
      notes.push({
        tag: '4台構成週',
        tone: 'info',
        text: '設置4台機種に+3,000枚超が出る割合が37.8%（他日31.0%）。フル収録7日の店全体は平均-37枚。前日トップ台の翌日外しなど台特定は困難でした。',
      });
    }
    if (ev.includes('4大オススメ')) {
      notes.push({
        tag: '4大おススメ',
        tone: 'info',
        text: '機種名が明記されている場合はその4機種が対象範囲候補（前向き検証中）。10月末の無記名週は全体33.5%・平均-109枚と低調でした。',
      });
    }
    if (ev.includes('半列')) {
      notes.push({
        tag: '半列',
        tone: 'info',
        text: '設置7〜8台機種が対象範囲（前向き検証中）。1機種に1台型のため機種平均のプラス率は薄まりやすい傾向でした。',
      });
    }
    return notes;
  }

  return notes;
}

/** 今日・明日（JST の YYYY-MM-DD 基準）に当てはまる参考メモを返す。 */
export function upcomingTrendNotes(store, todayDay, events) {
  const parts = parseIsoDayParts(todayDay);
  if (!parts) return [];
  const nextDt = new Date(Date.UTC(parts.y, parts.m - 1, parts.d + 1));
  const tomorrowDay = nextDt.toISOString().slice(0, 10);
  const out = [];
  for (const [when, day] of [['今日', todayDay], ['明日', tomorrowDay]]) {
    const rawEvent = events?.get(`${store}|${day}`);
    const eventName = eventLabel(rawEvent);
    const notes = eventTrendNotes(store, day, eventName);
    if (notes.length) out.push({when, day, eventName, notes});
  }
  return out;
}

/** 店舗ごとのイベント・特定日参考メモ一覧（折りたたみガイド用）。 */
export function storeTrendGuide(store) {
  if (store === 'saiwaichou') {
    return {
      strong: [
        '毎月30日（華の日）× 通常ハナハナ：421日中13回で59.7% vs 33.4%（+26.3pt・p=0.0002、平均8,508G）。同日ジャグラーは-3.8ptで弱め。',
        '5のつく日＆ゾロ目の日 × ジャグラー：5の日（42回）40.3% vs 37.0%（p=0.0034）、ゾロ目（40回）40.2% vs 37.0%（p=0.0034）。※前向き検証中',
      ],
      watch: [
        '土日 × 通常ハナハナ：119日で31.4% vs 平日35.4%（-4.0pt・p=0.0002）と低め。ジャグラーは平日と差なし（37.3%）。',
      ],
      avoid: [
        '10日・20日（p=0.628）、月曜（p=0.851）、7の日（p=0.111）、バラエティ5日空き赤字の翌日反発（3,998件で差なし・p=0.756）は過去データで根拠なし。',
      ],
    };
  }
  if (store === 'pscube:c740601:20') {
    return {
      strong: [
        '5のつく日（進撃連動）：307日中31回でノーマル45.5% vs 40.3%（p=0.0002）。特にゴーゴージャグラー3が強め。',
        '毎月23日（RE evolution連動）：307日中10回でノーマル46.8% vs 40.6%（p=0.0022）。台番下2桁23（1323番マイV）や3台並び塊に注目。',
        '機種名入り取材：名前に機種名が入る回（マイジャグ全11/12、北斗6/6）は該当機種が第一候補。',
      ],
      watch: [
        'スロセレ（金曜・17〜18時中間公開の3機種時間差開示）：全国実測447回は平均-74枚で全体甘めではないが、自前DB4回中2回で全台系＋有意な3台並び塊。当日発表機種への後ヅモ向き。※前向き検証中',
        '整列ドリラー取材：設置ちょうど3台機種の全台系が4/27（約4.5倍・p=0.009）。AT・A/BTは半数超が機種跨ぎ、ジャグ・ハナは機種内完結。非対象は弱めのメリハリ。※前向き検証中',
        '大和の神（DMM・公開レポ10回）：月読命・天照大御神・須佐之男命・火乃迦具土など神名別に展開（東北実測73回平均-79枚）。全体甘めではなくピックアップ集中型。機種名併記回は優先。',
        '超RePlay取材（公開レポ8回中7回が6のつく日・うち6回が26日）・ツキヌケ取材（2回・11/1北斗全台）：スマスロ上位台や一部主力機種向け。6のつく日のノーマル全体は差なし（p=0.878）。',
        'スロパチ系（公開レポ各1回詳細確認）：来店取材赤（11/27：吉宗・北斗・マイVなど複数全台/高配分＋非対象回収）、ガール来店S（11/14：4〜5台並び×7箇所・AT機種跨ぎ＆マイVI機種内）。再現は継続観察。',
        'ジャンジャンドリドリ（11/7）・番組収録（10/14）・全国結集取材（9/19）・COME BACK／CLIMAX／アルティメットは各1回のみで再現確認待ち。',
      ],
      avoid: [
        '6のつく日（p=0.878）・ゾロ目（p=0.452）・7の日（p=0.108）・土日（p=0.149）のノーマル、終末への挑戦（土日パチスロ混合）、THE CENTER A（3回平均33.4%）、CODE NUMBERの末尾（0/4日）、極シリーズ（4日全台0）は過去データで根拠薄め。',
      ],
    };
  }
  if (store === 'nagamachiminami') {
    return {
      strong: [
        '新しい施策の導入日（例：コンパス導入 10/3）：43.9%・+368枚・4,538Gと全体ベースアップ傾向。',
      ],
      watch: [
        'バラエティ週：1〜3台機種のプラス率39.9%（他週35〜38%）、+3,000枚超が1日8〜10機種へ増加。',
        '4台構成週：設置4台機種に+3,000枚超が出る割合が37.8%（他日31.0%）。ただしフル収録7日の全体平均は-37枚。',
        '機種名入りの4大おススメ・半列（7〜8台設置）：対象カテゴリの範囲絞り込みとして参考（前向き検証中）。',
      ],
      avoid: [
        '4台構成の前日トップ外し（21.5% vs 他日22.5%）やバラエティ週のローテ読み、口コミの5の日ジャグラー（設置なし）・4の日乙女（p=0.537）・30日ハナハナ（p=0.660）は根拠なし。',
      ],
    };
  }
  return null;
}


