import assert from 'node:assert/strict';
import test from 'node:test';

import {
  IDEMPOTENCY_KEY_TTL_MS,
  mutationOperation,
  parseMutationKey,
  serializeMutationKey,
} from './idempotency-core.ts';

const KEY = '7e21d6ef-0e67-4ad8-a952-a297405389d3';

test('mutation operation is canonical and resource snapshots change its identity', () => {
  const first = mutationOperation('analysis', 'actor', 'workspace', {
    product_id: 'product',
    image_version_id: 'image-1',
    nested: { second: 2, first: 1 },
  });
  const same = mutationOperation('analysis', 'actor', 'workspace', {
    nested: { first: 1, second: 2 },
    image_version_id: 'image-1',
    product_id: 'product',
  });
  const changed = mutationOperation('analysis', 'actor', 'workspace', {
    product_id: 'product',
    image_version_id: 'image-2',
    nested: { first: 1, second: 2 },
  });

  assert.equal(first, same);
  assert.notEqual(first, changed);
});

test('persisted mutation keys expire and legacy unbounded values are rejected', () => {
  const now = 2_000_000_000_000;
  const serialized = serializeMutationKey({ key: KEY, createdAt: now });
  assert.deepEqual(parseMutationKey(serialized, now + 1_000), {
    key: KEY,
    createdAt: now,
  });
  assert.equal(
    parseMutationKey(serialized, now + IDEMPOTENCY_KEY_TTL_MS + 1),
    null,
  );
  assert.equal(parseMutationKey(KEY, now), null);
});
