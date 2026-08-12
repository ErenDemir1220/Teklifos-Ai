import assert from 'node:assert/strict';
import test from 'node:test';

import {
  buildWorkOrderUpdate,
  requestStatusLabels,
  workOrderCanComplete,
} from './service-workflow.ts';

test('work order actual values are normalized without inventing data', () => {
  assert.deepEqual(buildWorkOrderUpdate('3150,50', '125', '  Test edildi.  '), {
    actual_price: 3150.5,
    actual_duration_minutes: 125,
    notes: 'Test edildi.',
  });
  assert.throws(() => buildWorkOrderUpdate('x', '20', ''), /fiyat/);
  assert.throws(() => buildWorkOrderUpdate('10', '2.5', ''), /süre/);
});

test('completion requires persisted actual price and duration', () => {
  assert.equal(
    workOrderCanComplete({ actual_price: '10.00', actual_duration_minutes: 30 }),
    true,
  );
  assert.equal(workOrderCanComplete({ actual_price: null, actual_duration_minutes: 30 }), false);
  assert.equal(requestStatusLabels.WAITING_FOR_PART, 'Parça bekleniyor');
});
