import assert from 'node:assert/strict';
import test from 'node:test';

import { validateImageCandidate } from './image-validation.ts';

test('image validation accepts a supported product image', () => {
  assert.equal(validateImageCandidate({
    type: 'image',
    mimeType: 'image/jpeg',
    fileSize: 2_000_000,
    width: 3000,
    height: 4000,
  }), null);
});

test('image validation rejects unsupported, oversized and over-dimensioned images', () => {
  assert.match(validateImageCandidate({
    type: 'video',
    mimeType: 'video/mp4',
  }) ?? '', /Yalnızca ürün görseli/);
  assert.match(validateImageCandidate({
    type: 'image',
    mimeType: 'image/png',
    fileSize: 8 * 1024 * 1024 + 1,
  }) ?? '', /8 MB/);
  assert.match(validateImageCandidate({
    type: 'image',
    mimeType: 'image/webp',
    width: 5000,
    height: 5000,
  }) ?? '', /20 milyon piksel/);
  assert.match(validateImageCandidate({
    type: 'image',
    mimeType: 'image/heic',
  }) ?? '', /JPEG, PNG veya WebP/);
  assert.match(validateImageCandidate({
    type: 'image',
    fileName: 'urun.AVIF',
  }) ?? '', /JPEG, PNG veya WebP/);
  assert.match(validateImageCandidate({
    type: 'image',
    mimeType: 'image/png',
    width: 63,
    height: 64,
  }) ?? '', /64×64/);
  assert.match(validateImageCandidate({
    type: 'image',
    mimeType: 'image/png',
    width: 704,
    height: 64,
  }) ?? '', /10:1/);
});

test('service request photos enforce the 640x480 minimum without changing product defaults', () => {
  const options = { minWidth: 640, minHeight: 480, subjectLabel: 'Talep fotoğrafı' };
  assert.match(validateImageCandidate({
    type: 'image',
    mimeType: 'image/jpeg',
    width: 639,
    height: 480,
  }, options) ?? '', /Talep fotoğrafı en az 640×480/);
  assert.equal(validateImageCandidate({
    type: 'image',
    mimeType: 'image/webp',
    width: 640,
    height: 480,
  }, options), null);
  assert.equal(validateImageCandidate({
    type: 'image',
    mimeType: 'image/png',
    width: 64,
    height: 64,
  }), null);
});
