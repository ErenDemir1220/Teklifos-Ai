import { readOrCreateDeviceId } from '@/auth/storage';

import { request } from './http-client';
import type {
  Account,
  AuthResponse,
  RegistrationPayload,
  VerificationDispatch,
  VerificationStatus,
} from './types';

export const authApi = {
  login(email: string, password: string) {
    return request<AuthResponse>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },

  async register(payload: RegistrationPayload) {
    const deviceId = await readOrCreateDeviceId();
    return request<AuthResponse>('/api/v1/auth/register', {
      method: 'POST',
      headers: { 'X-Device-ID': deviceId },
      body: JSON.stringify(payload),
    });
  },

  account(token: string) {
    return request<Account>('/api/v1/account/me', {}, { token });
  },

  requestVerification(
    token: string,
    workspaceId: string | null,
    channel: 'email' | 'phone',
  ) {
    return request<VerificationDispatch>(
      `/api/v1/auth/verification/${channel}/request`,
      { method: 'POST' },
      { token, workspaceId },
    );
  },

  confirmVerification(
    token: string,
    workspaceId: string | null,
    channel: 'email' | 'phone',
    secret: string,
  ) {
    return request<VerificationStatus>(
      `/api/v1/auth/verification/${channel}/confirm`,
      { method: 'POST', body: JSON.stringify({ secret }) },
      { token, workspaceId },
    );
  },
};
