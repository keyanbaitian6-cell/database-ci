// サイトセブンで「データのない台」だった日の1行（2026-12-07）：共有カレンダーの読み方と文。
// PC の database/site777_absent.py が書く pscube-absent-days.json を、Googleの ?file=pscube-absent から読む。
import assert from 'node:assert/strict';
import test from 'node:test';
import {absentDayText, parseAbsentDays} from '../../share_viewer/data.mjs';

const doc = {format: 'pscube-absent-days', version: 1, store: 'pscube:c740601:20',
  days: [{day: '2026-12-06', machines: 23, racks: 69}, {day: 'x', machines: 1, racks: 1}, {day: '2026-12-05', machines: 0, racks: 0}]};

test('データのない台：P-STATIONのその日だけ1行を出す', () => {
  const parsed = parseAbsentDays(doc);
  assert.deepEqual(Object.keys(parsed.days), ['2026-12-06']);
  assert.equal(absentDayText(parsed, 'pscube:c740601:20', '2026-12-06'), 'サイトにデータが無い台：23機種・69台（取り込んでいません）');
  assert.equal(absentDayText(parsed, 'pscube:c740601:20', '2026-12-05'), '');
  assert.equal(absentDayText(parsed, 'saiwaichou', '2026-12-06'), '', 'ほかの店には出さない');
});

test('データのない台：古いスクリプトの返事・形の違う文書は読まない', () => {
  assert.equal(parseAbsentDays({error: '指定できないファイルです。'}), null);
  assert.equal(parseAbsentDays({format: 'pscube-absent-days', version: 2, days: []}), null);
  assert.equal(parseAbsentDays(null), null);
  assert.equal(absentDayText(null, 'pscube:c740601:20', '2026-12-06'), '');
});
