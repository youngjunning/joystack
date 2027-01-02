import test from 'node:test';
import assert from 'node:assert/strict';
import {load, notes} from '../site/releases.mjs';

const old = {tag_name: 'v1.0.0', published_at: '2026-06-01T11:00:00Z'};
const fresh = {tag_name: 'v1.1.0', published_at: '2026-06-02T11:00:00Z'};
const ok = rows => ({ok: true, json: async () => rows});

test('a release published after the build wins, ignoring drafts and previews', async () => {
  const result = await load(url => url.startsWith('/') ? ok([old]) :
    ok([old, {...fresh, draft: true}, {...fresh, prerelease: true}, fresh]));
  assert.deepEqual(result, {rows: [fresh, old], snapshot: false});
});

test('blocked, rate limited or invalid feed falls back to a labelled snapshot', async () => {
  for (const fail of [() => { throw new Error('offline'); }, () => ({ok:false}), () => ok({})]) {
    assert.deepEqual(await load(url => url === '/releases.json' ? ok([old]) : fail()),
      {rows: [old], snapshot: true});
  }
  assert.deepEqual(await load(() => ok([])), {rows: []});
});

test('separate proposed plans and accept only repository comparisons', () => {
  const compare = 'https://github.com/youngjunning/joystack/compare/v1.0.0...v1.1.0';
  assert.deepEqual(notes('## 更新摘要\n- a &lt; b\n- 下一版计划（拟议）\n**Full Changelog**: ' + compare),
    {changes: ['a < b'], plans: ['下一版计划（拟议）'], compare});
  assert.equal(notes('**Full Changelog**: javascript:alert(1)').compare, undefined);
});
