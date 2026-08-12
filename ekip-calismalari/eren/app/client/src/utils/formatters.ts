import type { JsonNumber, MembershipRole } from '@/api/types';

export function parseApiDate(value: string): Date {
  const hasExplicitTimezone = /(?:Z|[+-]\d{2}:\d{2})$/i.test(value);
  return new Date(hasExplicitTimezone ? value : `${value}Z`);
}

export function formatMoney(value: JsonNumber): string {
  return new Intl.NumberFormat('tr-TR', {
    style: 'currency',
    currency: 'TRY',
  }).format(Number(value));
}

export function formatShortDate(
  value: string | null,
  fallback = 'Belirtilmedi',
): string {
  if (!value) return fallback;
  return new Intl.DateTimeFormat('tr-TR', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(parseApiDate(value));
}

export function formatLongDate(value: string | null): string {
  if (!value) return 'Belirtilmedi';
  return new Intl.DateTimeFormat('tr-TR', {
    dateStyle: 'long',
    timeStyle: 'short',
  }).format(parseApiDate(value));
}

export function membershipRoleLabel(role: MembershipRole): string;
export function membershipRoleLabel(role: unknown): string | null;
export function membershipRoleLabel(role: unknown): string | null {
  if (role === 'admin') return 'Yönetici';
  if (role === 'editor') return 'Düzenleyici';
  if (role === 'viewer') return 'Görüntüleyici';
  return null;
}
