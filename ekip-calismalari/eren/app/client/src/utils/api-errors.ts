import { ApiError } from '@/api/client';

export function mutationOutcomeIsUncertain(reason: unknown): boolean {
  return !(reason instanceof ApiError) || reason.status === 0 || reason.status >= 500;
}
