import assert from 'node:assert/strict';
import test from 'node:test';

import {
  fallbackClientUuid,
  fallbackStorageDigest,
} from './client-crypto-fallback.ts';

test('fallbackClientUuid returns a valid version 4 UUID', () => {
  assert.match(
    fallbackClientUuid(),
    /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i,
  );
});

test('fallbackStorageDigest is stable, distinct and storage-safe', () => {
  const first = fallbackStorageDigest('product-create:first');
  const repeated = fallbackStorageDigest('product-create:first');
  const second = fallbackStorageDigest('product-create:second');

  assert.match(first, /^[0-9a-f]{64}$/);
  assert.equal(first, repeated);
  assert.notEqual(first, second);
});
