import test from 'node:test';
import assert from 'node:assert/strict';
import {deliveryLinkChanges} from './worktree_delivery_links.mjs';

const cr = {
  provider: 'delivery-system', kind: 'change-request', id: 'CR-42',
  url: 'https://delivery.example.test/CR-42', status: 'approved',
  observed_at: '2026-12-11T08:10:00+00:00',
};

test('an old page saving unrelated fields does not recreate an unchanged deleted link', () => {
  const result = deliveryLinkChanges([cr], [{...cr}]);
  assert.deepEqual(result, {updates: [], removals: []});
});

test('only changed snapshots are upserted and removals keep the reviewed observation', () => {
  const mr = {...cr, provider: 'code-host', kind: 'merge-request', id: 'MR-9'};
  const changed = {...cr, status: 'merged', observed_at: '2026-12-11T08:20:00+00:00'};
  assert.deepEqual(deliveryLinkChanges([cr, mr], [changed]), {
    updates: [changed],
    removals: [{provider: 'code-host', kind: 'merge-request', id: 'MR-9',
                observed_at: '2026-12-11T08:10:00+00:00'}],
  });
});
