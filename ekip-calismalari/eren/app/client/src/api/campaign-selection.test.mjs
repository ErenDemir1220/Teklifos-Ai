import assert from 'node:assert/strict';
import test from 'node:test';

import { campaignSelectionPayload } from './campaign-selection.ts';

test('campaign selection maps owner override, main and alternative ranks', () => {
  assert.deepEqual(campaignSelectionPayload(0), { selection: 'user_override' });
  assert.deepEqual(campaignSelectionPayload(1), { selection: 'main' });
  assert.deepEqual(campaignSelectionPayload(2), {
    selection: 'alternative',
    alternative_rank: 2,
  });
});

test('campaign selection rejects ranks outside the API contract', () => {
  assert.equal(campaignSelectionPayload(-1), null);
  assert.equal(campaignSelectionPayload(21), null);
  assert.equal(campaignSelectionPayload(1.5), null);
});
