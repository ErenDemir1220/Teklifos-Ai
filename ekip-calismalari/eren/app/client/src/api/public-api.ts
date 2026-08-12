import { readOrCreateVisitorId } from '@/auth/storage';

import { request } from './http-client';
import type { PublicCoupon } from './types';

export const publicApi = {
  publicCoupon(code: string) {
    return request<PublicCoupon>(`/api/v1/public/coupons/${encodeURIComponent(code)}`);
  },

  async countCouponView(code: string) {
    const visitorId = await readOrCreateVisitorId(code);
    return request<{ counted: boolean }>(
      `/api/v1/public/coupons/${encodeURIComponent(code)}/view`,
      { method: 'POST', headers: { 'X-Visitor-ID': visitorId } },
    );
  },
};
