import assert from 'node:assert/strict';
import test from 'node:test';

import { parseApiDate } from './formatters.ts';

test('parseApiDate treats timezone-less backend timestamps as UTC', () => {
  assert.equal(
    parseApiDate('2026-07-29T07:27:00').toISOString(),
    '2026-07-29T07:27:00.000Z',
  );
});

test('parseApiDate preserves timestamps that already include a timezone', () => {
  assert.equal(
    parseApiDate('2026-07-29T10:27:00+03:00').toISOString(),
    '2026-07-29T07:27:00.000Z',
  );
});
