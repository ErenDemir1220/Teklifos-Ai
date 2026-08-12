import type { ServiceRequestStatus, WorkOrder, WorkOrderUpdatePayload } from '@/api/types';

export const requestStatusLabels: Record<ServiceRequestStatus, string> = {
  NEW: 'Yeni',
  ANALYZED: 'Analiz edildi',
  QUOTATION_CREATED: 'Teklif hazır',
  WAITING_CUSTOMER_APPROVAL: 'Müşteri onayı bekleniyor',
  APPROVED: 'Onaylandı',
  APPOINTMENT_SCHEDULED: 'Randevu planlandı',
  IN_PROGRESS: 'İşlemde',
  WAITING_FOR_PART: 'Parça bekleniyor',
  COMPLETED: 'Tamamlandı',
  REJECTED: 'Reddedildi',
  CANCELLED: 'İptal edildi',
};

export function notificationOutcomeMessage(outcome?: string): string {
  switch (outcome) {
    case 'QUEUED':
      return 'Durum güncellendi, müşteri bildirimi sıraya alındı.';
    case 'SKIPPED_NO_CHANNEL':
      return 'Durum güncellendi. Bildirim kanalı seçilmedi.';
    case 'SKIPPED_NO_CONSENT':
      return 'Durum güncellendi. Müşteri izni olmadığı için bildirim gönderilmedi.';
    case 'SKIPPED_INVALID_PHONE':
      return 'Durum güncellendi. Geçerli telefon numarası bulunamadı.';
    case 'NOT_REQUIRED':
    default:
      return 'Durum başarıyla güncellendi.';
  }
}

export function formatIstanbulDateTime(value: string): string {
  return new Intl.DateTimeFormat('tr-TR', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'Europe/Istanbul',
  }).format(new Date(value));
}

function optionalNumber(value: string, label: string, integer = false): number | null {
  const normalized = value.trim().replace(',', '.');
  if (!normalized) return null;
  const result = Number(normalized);
  if (!Number.isFinite(result) || result < 0 || (integer && !Number.isInteger(result))) {
    throw new Error(`${label} geçerli ve pozitif bir sayı olmalıdır.`);
  }
  return result;
}

export function buildWorkOrderUpdate(
  actualPrice: string,
  actualDurationMinutes: string,
  notes: string,
): WorkOrderUpdatePayload {
  const actual_price = optionalNumber(actualPrice, 'Gerçekleşen fiyat');
  const actual_duration_minutes = optionalNumber(
    actualDurationMinutes,
    'Gerçekleşen süre',
    true,
  );
  if (actual_duration_minutes === 0) {
    throw new Error('Gerçekleşen süre sıfırdan büyük olmalıdır.');
  }
  return { actual_price, actual_duration_minutes, notes: notes.trim() || null };
}

export function workOrderCanComplete(workOrder: WorkOrder): boolean {
  return workOrder.actual_price !== null && workOrder.actual_duration_minutes !== null;
}
