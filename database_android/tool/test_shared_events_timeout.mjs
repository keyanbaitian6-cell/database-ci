// 共有ファイルの読み込み（web/shared_events.mjs の fetchShared）の中止期限（2026-12-15）。
// Googleが返事をしない・見出しのあと本文の途中で止まったとき、期限で必ず戻り、通信を打ち切り、タイマーを残さない。
// （それまでは期限が無く、合成試験で180秒たっても戻らず、閲覧ページの更新中の表示とボタンが戻らなかった。）
import test from 'node:test';
import assert from 'node:assert/strict';
import {fetchShared, SHARED_TIMEOUT_MS} from '../web/shared_events.mjs';

const url = 'https://script.google.com/macros/s/AKfycbSHAREDTIMEOUT/exec';
const timers = () => process.getActiveResourcesInfo().filter(name => name === 'Timeout').length;

test('期限は、出し直し（8秒ごとに最大4本）を待てる長さ', () => {
  assert.ok(SHARED_TIMEOUT_MS >= 30000 && SHARED_TIMEOUT_MS <= 60000, String(SHARED_TIMEOUT_MS));
});

test('応答が来ない：期限で打ち切って例外にする（通信の打ち切りも届く）', async () => {
  const signals = [];
  const before = timers();
  const started = Date.now();
  await assert.rejects(fetchShared(url, 'events', (input, options) => {
    signals.push(options.signal);
    return new Promise(() => {});  // 返事をしない（打ち切りの知らせも見ない）
  }, {timeoutMs: 300}), /共有カレンダーの読み込みが0秒で終わらなかったため、やめました。|共有カレンダーの読み込みが\d+秒で終わらなかった/);
  const took = Date.now() - started;
  assert.ok(took >= 250 && took < 3000, `期限どおりに戻る（${took}ms）`);
  assert.equal(signals.length, 1, '期限より前に出し直しの時刻（8秒）は来ない');
  assert.ok(signals.every(signal => signal.aborted), '出したリクエストを打ち切る');
  assert.equal(timers(), before, 'タイマーを残さない');
});

test('見出しが届いたあと、本文の途中で止まる：期限で打ち切る（本文の読み込みも止める）', async () => {
  let cancelled = false;
  const before = timers();
  await assert.rejects(fetchShared(url, 'rainbow', async (input, options) => {
    const body = new ReadableStream({
      start(controller) {
        controller.enqueue(new TextEncoder().encode('{"format":"database-rainbow","marks":['));
        // 続きは来ない。ブラウザーの fetch と同じく、打ち切りの知らせで本文の読み込みも止まる。
        options.signal.addEventListener('abort', () => { cancelled = true; controller.error(new DOMException('aborted', 'AbortError')); });
      },
    });
    return new Response(body, {status: 200, headers: {'content-type': 'application/json'}});
  }, {timeoutMs: 300}), /終わらなかったため、やめました/);
  assert.ok(cancelled, '本文の読み込みに打ち切りが届く');
  assert.equal(timers(), before, 'タイマーを残さない');
});

test('本文の途中で止まり、打ち切りの知らせを見ない実装でも、期限で必ず戻る', async () => {
  const started = Date.now();
  await assert.rejects(fetchShared(url, 'event-candidates', async () => new Response(new ReadableStream({
    start(controller) { controller.enqueue(new TextEncoder().encode('{"format"')); },
  }), {status: 200}), {timeoutMs: 200}), /終わらなかったため、やめました/);
  assert.ok(Date.now() - started < 3000);
});

test('ふつうに返る：本文をそのまま返し、タイマーを残さない。HTTPの失敗は今までどおりの文言', async () => {
  const before = timers();
  assert.equal(await fetchShared(url, 'events', async () => new Response('{"format":"database-events","events":[]}', {status: 200})),
    '{"format":"database-events","events":[]}');
  assert.equal(timers(), before, '期限のタイマーを消す（45秒の待ちを残さない）');
  await assert.rejects(fetchShared(url, 'events', async () => new Response('denied', {status: 403})), /共有カレンダーを読めませんでした（403）/);
  assert.equal(timers(), before);
  await assert.rejects(fetchShared(url, 'unknown-file', async () => new Response('x')), /不正/);
});
