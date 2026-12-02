// サイトセブンの「読み込み待ち」カード（site777_waiting.js）：取り込みカードが入れられず消した（overlay_failed の
// REMOVE_WAITING_JS）あとに、遅れて動いた waiting_card が入れ直さないこと（2026-12-02 レビュー指摘9）。
// 本物の site777_waiting.js と site777_browser.py の REMOVE_WAITING_JS を、最小の模擬ページで動かす。
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';

const root = new URL('../../database/', import.meta.url);
const waiting = await readFile(new URL('assets/site777_waiting.js', root), 'utf8');
const browser = await readFile(new URL('site777_browser.py', root), 'utf8');
const removeJs = [...browser.match(/REMOVE_WAITING_JS = \(([\s\S]*?)\)\r?\n/)[1].matchAll(/"([^"]*)"/g)].map(m => m[1]).join('');
assert.match(removeJs, /__site777WaitingDone=true/, '消すときに印を立てる');

function page() {
  const nodes = new Map();
  const ctx = {
    URL, Date, setInterval: () => 0, clearInterval: () => {},
    location: {href: 'https://m.site777.jp/f/D0300.do?pmc=04034001&urt=2000'},
    document: {
      body: {},
      getElementById: id => nodes.get(id) || null,
      createElement: () => ({style: {}, append() {}}),
    },
    databaseCaptureCard: ({id}) => {
      const card = {isConnected: true, append() {}, remove() { nodes.delete(id); card.isConnected = false; }};
      return {card, mount: () => nodes.set(id, card)};
    },
  };
  ctx.window = ctx;
  return {ctx: vm.createContext(ctx), nodes};
}

{
  const {ctx, nodes} = page();
  assert.equal(vm.runInContext(waiting, ctx), true, 'ふだんは出す');
  assert.ok(nodes.has('database-site777-waiting'));
  vm.runInContext(removeJs, ctx);
  assert.ok(!nodes.has('database-site777-waiting'), '消える');
  assert.equal(vm.runInContext(waiting, ctx), false, '消したあとに遅れて動いても入れ直さない');
  assert.ok(!nodes.has('database-site777-waiting'));
}
{
  // 遅れて動く順番が逆（消す前に入った）でも、消せば残らない
  const {ctx, nodes} = page();
  vm.runInContext(removeJs, ctx);
  assert.equal(vm.runInContext(waiting, ctx), false);
  assert.equal(nodes.size, 0);
}
console.log('PASS: Site777 waiting card stays removed after overlay_failed even if the delayed thread runs late');
