import { request } from './http-client';
import type {
  AccountUsage,
  Activity,
  BusinessSettings,
  BusinessSettingsPayload,
  Plan,
} from './types';

export const workspaceApi = {
  businessSettings(token: string, workspaceId: string) {
    return request<BusinessSettings>(
      '/api/v1/business/settings',
      {},
      { token, workspaceId },
    );
  },

  updateBusinessSettings(
    token: string,
    workspaceId: string,
    payload: BusinessSettingsPayload,
  ) {
    return request<BusinessSettings>(
      '/api/v1/business/settings',
      { method: 'PATCH', body: JSON.stringify(payload) },
      { token, workspaceId },
    );
  },

  usage(token: string, workspaceId: string) {
    return request<AccountUsage>('/api/v1/account/usage', {}, { token, workspaceId });
  },

  plans() {
    return request<Plan[]>('/api/v1/plans');
  },

  activity(token: string, workspaceId: string, limit = 50, offset = 0) {
    const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    return request<Activity[]>(
      `/api/v1/activity?${query.toString()}`,
      {},
      { token, workspaceId },
    );
  },
};
