import assert from 'node:assert/strict';
import test from 'node:test';

import {
  buildQuotationUpdate,
  editableNumber,
  formatDurationRange,
  formatMoneyRange,
} from './service-quotation.ts';

test('buildQuotationUpdate normalizes editable fields', () => {
  assert.deepEqual(buildQuotationUpdate('1250,50', '90', '  Müşteriye sunulacak teklif metni.  '), {
    quoted_price: 1250.5,
    quoted_duration_minutes: 90,
    message: 'Müşteriye sunulacak teklif metni.',
  });
  assert.equal(editableNumber(null), '');
  assert.equal(editableNumber('1200.00'), '1200.00');
});

test('quotation helpers keep missing estimates explicit', () => {
  assert.equal(formatMoneyRange(null, null), 'Manuel inceleme gerekli');
  assert.equal(formatDurationRange(null, null), 'Manuel süre gerekli');
  assert.throws(() => buildQuotationUpdate('x', '30', 'Geçerli teklif mesajı'), /Fiyat/);
  assert.throws(() => buildQuotationUpdate('100', '2.5', 'Geçerli teklif mesajı'), /tam sayı/);
});
