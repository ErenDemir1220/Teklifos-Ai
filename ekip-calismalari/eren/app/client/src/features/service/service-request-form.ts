import type {
  CustomerPayload,
  DeviceType,
  FaultCategory,
  ServiceRequestPayload,
} from '@/api/types';

export type TriState = 'unknown' | 'yes' | 'no';

export interface ServiceRequestDraft {
  fullName: string;
  phone: string;
  email: string;
  customerNotes: string;
  whatsappConsent: boolean;
  smsConsent: boolean;
  preferredNotificationChannel: 'NONE' | 'WHATSAPP' | 'SMS';
  deviceType: DeviceType;
  brand: string;
  model: string;
  serialNumber: string;
  faultCategory: FaultCategory;
  description: string;
  deviceOperational: boolean;
  touchscreenOperational: TriState;
  chargingOperational: TriState;
  dataLossRisk: boolean;
  liquidContact: boolean;
  batterySwelling: boolean;
  overheating: boolean;
  burningSmell: boolean;
  electricalHazard: boolean;
  damageVisible: TriState;
  preferredDate: string;
  preferredTime: string;
  urgentRequested: boolean;
}

export type ServiceFormErrors = Partial<Record<keyof ServiceRequestDraft, string>>;

export const initialServiceRequestDraft: ServiceRequestDraft = {
  fullName: '',
  phone: '+90',
  email: '',
  customerNotes: '',
  whatsappConsent: false,
  smsConsent: false,
  preferredNotificationChannel: 'NONE',
  deviceType: 'SMARTPHONE',
  brand: '',
  model: '',
  serialNumber: '',
  faultCategory: 'SCREEN_DAMAGE',
  description: '',
  deviceOperational: true,
  touchscreenOperational: 'unknown',
  chargingOperational: 'unknown',
  dataLossRisk: false,
  liquidContact: false,
  batterySwelling: false,
  overheating: false,
  burningSmell: false,
  electricalHazard: false,
  damageVisible: 'unknown',
  preferredDate: '',
  preferredTime: '',
  urgentRequested: false,
};

export const faultCategoryOptions: readonly {
  value: FaultCategory;
  label: string;
  deviceTypes: readonly DeviceType[];
}[] = [
  { value: 'SCREEN_DAMAGE', label: 'Ekran kırığı / hasarı', deviceTypes: ['SMARTPHONE', 'LAPTOP'] },
  { value: 'TOUCHSCREEN_FAILURE', label: 'Dokunmatik arızası', deviceTypes: ['SMARTPHONE'] },
  { value: 'BATTERY_ISSUE', label: 'Batarya sorunu', deviceTypes: ['SMARTPHONE', 'LAPTOP'] },
  { value: 'CHARGING_PORT_OR_ADAPTER', label: 'Şarj girişi / adaptör', deviceTypes: ['SMARTPHONE', 'LAPTOP'] },
  { value: 'CAMERA_ISSUE', label: 'Kamera sorunu', deviceTypes: ['SMARTPHONE'] },
  { value: 'SPEAKER_OR_MICROPHONE', label: 'Hoparlör / mikrofon', deviceTypes: ['SMARTPHONE'] },
  { value: 'LIQUID_CONTACT', label: 'Sıvı teması', deviceTypes: ['SMARTPHONE', 'LAPTOP'] },
  { value: 'SOFTWARE_ISSUE', label: 'Yazılım sorunu', deviceTypes: ['SMARTPHONE', 'LAPTOP'] },
  { value: 'DEVICE_NOT_POWERING_ON', label: 'Cihaz açılmıyor', deviceTypes: ['SMARTPHONE', 'LAPTOP'] },
  { value: 'OVERHEATING', label: 'Aşırı ısınma', deviceTypes: ['LAPTOP'] },
  { value: 'SLOW_PERFORMANCE', label: 'Yavaş çalışma', deviceTypes: ['LAPTOP'] },
  { value: 'DISK_FAILURE', label: 'Disk arızası', deviceTypes: ['LAPTOP'] },
  { value: 'RAM_ISSUE', label: 'Bellek (RAM) sorunu', deviceTypes: ['LAPTOP'] },
  { value: 'KEYBOARD_OR_TOUCHPAD', label: 'Klavye / touchpad', deviceTypes: ['LAPTOP'] },
  { value: 'SOFTWARE_INSTALLATION', label: 'Yazılım kurulumu', deviceTypes: ['LAPTOP'] },
  { value: 'OTHER', label: 'Diğer', deviceTypes: ['SMARTPHONE', 'LAPTOP'] },
];

function optional(value: string): string | null {
  const trimmed = value.trim();
  return trimmed || null;
}

function triState(value: TriState): boolean | null {
  if (value === 'yes') return true;
  if (value === 'no') return false;
  return null;
}

export function validateServiceRequestStep(
  draft: ServiceRequestDraft,
  step: 1 | 2 | 3,
): ServiceFormErrors {
  const errors: ServiceFormErrors = {};
  if (step === 1) {
    if (draft.fullName.trim().length < 2) errors.fullName = 'Ad soyad en az 2 karakter olmalı.';
    if (!/^\+[1-9]\d{7,14}$/.test(draft.phone.replace(/\s/g, ''))) {
      errors.phone = 'Telefonu +905551234567 biçiminde gir.';
    }
    if (draft.email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(draft.email.trim())) {
      errors.email = 'Geçerli bir e-posta adresi gir.';
    }
    if (!draft.brand.trim()) errors.brand = 'Cihaz markasını gir.';
    if (!draft.model.trim()) errors.model = 'Cihaz modelini gir.';
  }
  if (step === 2) {
    const validFault = faultCategoryOptions.some(
      (option) => option.value === draft.faultCategory && option.deviceTypes.includes(draft.deviceType),
    );
    if (!validFault) errors.faultCategory = 'Cihaz türüyle uyumlu bir arıza seç.';
    if (draft.description.trim().length < 10) {
      errors.description = 'Arıza açıklaması en az 10 karakter olmalı.';
    }
  }
  if (step === 3) {
    if (draft.preferredDate && !/^\d{4}-\d{2}-\d{2}$/.test(draft.preferredDate)) {
      errors.preferredDate = 'Tarihi YYYY-AA-GG biçiminde gir.';
    }
    if (draft.preferredTime && !/^([01]\d|2[0-3]):[0-5]\d$/.test(draft.preferredTime)) {
      errors.preferredTime = 'Saati SS:DD biçiminde gir.';
    }
    if (draft.preferredNotificationChannel === 'WHATSAPP' && !draft.whatsappConsent) {
      errors.preferredNotificationChannel = 'WhatsApp bildirimleri için müşteri izni gereklidir.';
    }
    if (draft.preferredNotificationChannel === 'SMS' && !draft.smsConsent) {
      errors.preferredNotificationChannel = 'SMS bildirimleri için müşteri izni gereklidir.';
    }
  }
  return errors;
}

export function firstInvalidStep(draft: ServiceRequestDraft): 1 | 2 | 3 | null {
  for (const step of [1, 2, 3] as const) {
    if (Object.keys(validateServiceRequestStep(draft, step)).length) return step;
  }
  return null;
}

export function buildCustomerPayload(draft: ServiceRequestDraft): CustomerPayload {
  return {
    full_name: draft.fullName.trim(),
    phone: draft.phone.replace(/\s/g, ''),
    email: optional(draft.email),
    notes: optional(draft.customerNotes),
    whatsapp_consent: draft.whatsappConsent,
    sms_consent: draft.smsConsent,
    preferred_notification_channel: draft.preferredNotificationChannel,
  };
}

export function buildServiceRequestPayload(
  draft: ServiceRequestDraft,
  customerId: string,
): ServiceRequestPayload {
  return {
    customer_id: customerId,
    device_type: draft.deviceType,
    brand: optional(draft.brand),
    model: optional(draft.model),
    serial_number: optional(draft.serialNumber),
    fault_category: draft.faultCategory,
    customer_description: draft.description.trim(),
    device_operational: draft.deviceOperational,
    touchscreen_operational: triState(draft.touchscreenOperational),
    charging_operational: triState(draft.chargingOperational),
    data_loss_risk: draft.dataLossRisk,
    liquid_contact: draft.liquidContact,
    battery_swelling: draft.batterySwelling,
    overheating: draft.overheating,
    burning_smell: draft.burningSmell,
    electrical_hazard: draft.electricalHazard,
    damage_visible_by_user: triState(draft.damageVisible),
    preferred_date: optional(draft.preferredDate),
    preferred_time: draft.preferredTime ? `${draft.preferredTime}:00` : null,
    urgent_requested: draft.urgentRequested,
  };
}

export function faultCategoryLabel(value: FaultCategory): string {
  return faultCategoryOptions.find((option) => option.value === value)?.label ?? value;
}
