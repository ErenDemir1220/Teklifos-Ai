import type { JsonNumber, QuotationUpdatePayload } from '@/api/types';

function parseOptionalNumber(value: string, integer = false): number | null {
  const normalized = value.trim().replace(',', '.');
  if (!normalized) return null;
  const parsed = Number(normalized);
  if (!Number.isFinite(parsed) || parsed < 0 || (integer && !Number.isInteger(parsed))) {
    throw new Error(integer ? 'Süreyi pozitif tam sayı olarak gir.' : 'Fiyatı geçerli bir sayı olarak gir.');
  }
  if (integer && parsed === 0) throw new Error('Süre sıfırdan büyük olmalıdır.');
  return parsed;
}

export function buildQuotationUpdate(
  price: string,
  duration: string,
  message: string,
): QuotationUpdatePayload {
  const normalizedMessage = message.trim();
  if (normalizedMessage.length < 10) {
    throw new Error('Teklif mesajı en az 10 karakter olmalıdır.');
  }
  return {
    quoted_price: parseOptionalNumber(price),
    quoted_duration_minutes: parseOptionalNumber(duration, true),
    message: normalizedMessage,
  };
}

export function editableNumber(value: JsonNumber | null): string {
  return value === null ? '' : String(value);
}

export function formatMoneyRange(minimum: JsonNumber | null, maximum: JsonNumber | null): string {
  if (minimum === null || maximum === null) return 'Manuel inceleme gerekli';
  const format = new Intl.NumberFormat('tr-TR', { style: 'currency', currency: 'TRY' });
  return `${format.format(Number(minimum))} – ${format.format(Number(maximum))}`;
}

export function formatDurationRange(minimum: number | null, maximum: number | null): string {
  if (minimum === null || maximum === null) return 'Manuel süre gerekli';
  return `${minimum}–${maximum} dakika`;
}
