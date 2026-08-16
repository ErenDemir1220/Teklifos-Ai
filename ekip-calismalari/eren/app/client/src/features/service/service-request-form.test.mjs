import assert from 'node:assert/strict';
import test from 'node:test';

import {
  buildCustomerPayload,
  buildServiceRequestPayload,
  firstInvalidStep,
  initialServiceRequestDraft,
  validateServiceRequestStep,
} from './service-request-form.ts';

const validDraft = {
  ...initialServiceRequestDraft,
  fullName: '  Demo Customer  ',
  phone: '+90 555 111 22 33',
  email: ' demo.customer@example.com ',
  brand: ' Apple ',
  model: ' iPhone 11 ',
  faultCategory: 'SCREEN_DAMAGE',
  description: 'Ekran düştükten sonra görüntü vermiyor.',
  touchscreenOperational: 'no',
  chargingOperational: 'yes',
  damageVisible: 'yes',
  preferredDate: '2026-08-06',
  preferredTime: '14:30',
};

test('Demo Customer iPhone 11 ekran hasarı akışı üç adımda geçerlidir', () => {
  assert.equal(firstInvalidStep(validDraft), null);
  assert.deepEqual(validateServiceRequestStep(validDraft, 1), {});
  assert.deepEqual(validateServiceRequestStep(validDraft, 2), {});
  assert.deepEqual(validateServiceRequestStep(validDraft, 3), {});
});

test('müşteri ve talep API gövdelerini normalize eder', () => {
  assert.deepStrictEqual(buildCustomerPayload(validDraft), {
    full_name: 'Demo Customer',
    phone: '+905551112233',
    email: 'demo.customer@example.com',
    notes: null,
    whatsapp_consent: false,
    sms_consent: false,
    preferred_notification_channel: 'NONE',
  });
  assert.deepEqual(buildServiceRequestPayload(validDraft, 'customer-id'), {
    customer_id: 'customer-id',
    device_type: 'SMARTPHONE',
    brand: 'Apple',
    model: 'iPhone 11',
    serial_number: null,
    fault_category: 'SCREEN_DAMAGE',
    customer_description: 'Ekran düştükten sonra görüntü vermiyor.',
    device_operational: true,
    touchscreen_operational: false,
    charging_operational: true,
    data_loss_risk: false,
    liquid_contact: false,
    battery_swelling: false,
    overheating: false,
    burning_smell: false,
    electrical_hazard: false,
    damage_visible_by_user: true,
    preferred_date: '2026-08-06',
    preferred_time: '14:30:00',
    urgent_requested: false,
  });
});

test('hatalı telefon, kısa açıklama ve zaman biçimini doğru adıma bağlar', () => {
  const draft = {
    ...validDraft,
    phone: '0555',
    description: 'kısa',
    preferredTime: '31:90',
  };
  assert.equal(firstInvalidStep(draft), 1);
  assert.ok(validateServiceRequestStep(draft, 1).phone);
  assert.ok(validateServiceRequestStep(draft, 2).description);
  assert.ok(validateServiceRequestStep(draft, 3).preferredTime);
});

test('telefon arızası dizüstü cihazda seçilemez', () => {
  const errors = validateServiceRequestStep(
    { ...validDraft, deviceType: 'LAPTOP', faultCategory: 'CAMERA_ISSUE' },
    2,
  );
  assert.ok(errors.faultCategory);
});
