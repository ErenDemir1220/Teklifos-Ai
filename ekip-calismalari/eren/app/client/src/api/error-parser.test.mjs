import assert from 'node:assert/strict';
import test from 'node:test';

import { parseApiErrorBody } from './error-parser.ts';

test('TEKLİFOS hata zarfındaki mesaj, kod ve ayrıntıları okur', () => {
  assert.deepEqual(
    parseApiErrorBody({
      error: {
        code: 'VALIDATION_ERROR',
        message: 'Gönderilen alanları kontrol edin.',
        details: { fields: [{ field: 'phone', message: 'Telefon geçersiz.' }] },
      },
    }),
    {
      code: 'VALIDATION_ERROR',
      message: 'Gönderilen alanları kontrol edin.',
      details: { fields: [{ field: 'phone', message: 'Telefon geçersiz.' }] },
    },
  );
});

test('legacy detail hata biçimini korur', () => {
  assert.deepEqual(parseApiErrorBody({ detail: 'Yetkin bulunmuyor.' }), {
    message: 'Yetkin bulunmuyor.',
  });
});
