import { Platform } from 'react-native';

import { parseApiErrorBody } from './error-parser';

const developmentApiUrl = Platform.select({
  android: 'http://10.0.2.2:8000',
  default: 'http://127.0.0.1:8000',
});

function resolveApiUrl(): string {
  const configured = process.env.EXPO_PUBLIC_API_URL?.trim();
  const candidate = configured || (__DEV__ ? developmentApiUrl : undefined);
  if (!candidate) {
    throw new Error('Production paketinde EXPO_PUBLIC_API_URL zorunludur.');
  }

  let parsed: URL;
  try {
    parsed = new URL(candidate);
  } catch {
    throw new Error('EXPO_PUBLIC_API_URL geçerli bir mutlak adres olmalıdır.');
  }
  if (!['http:', 'https:'].includes(parsed.protocol)) {
    throw new Error('EXPO_PUBLIC_API_URL yalnız HTTP veya HTTPS olabilir.');
  }
  if (!__DEV__ && parsed.protocol !== 'https:') {
    throw new Error('Production paketinde API bağlantısı HTTPS olmalıdır.');
  }
  if (parsed.username || parsed.password) {
    throw new Error('EXPO_PUBLIC_API_URL kullanıcı adı veya parola içeremez.');
  }
  if (parsed.search || parsed.hash || !['', '/'].includes(parsed.pathname)) {
    throw new Error('EXPO_PUBLIC_API_URL yalnız API origin adresini içermelidir.');
  }
  return parsed.origin;
}

export const API_URL = resolveApiUrl();

const configuredTimeout = Number(process.env.EXPO_PUBLIC_API_TIMEOUT_MS);
const REQUEST_TIMEOUT_MS =
  Number.isFinite(configuredTimeout) && configuredTimeout >= 1_000 && configuredTimeout <= 60_000
    ? configuredTimeout
    : 15_000;

const configuredAnalysisTimeout = Number(process.env.EXPO_PUBLIC_ANALYSIS_TIMEOUT_MS);
export const ANALYSIS_TIMEOUT_MS =
  Number.isFinite(configuredAnalysisTimeout)
  && configuredAnalysisTimeout >= 20_000
  && configuredAnalysisTimeout <= 120_000
    ? configuredAnalysisTimeout
    : 45_000;

const configuredUploadTimeout = Number(process.env.EXPO_PUBLIC_UPLOAD_TIMEOUT_MS);
export const UPLOAD_TIMEOUT_MS =
  Number.isFinite(configuredUploadTimeout)
  && configuredUploadTimeout >= 30_000
  && configuredUploadTimeout <= 180_000
    ? configuredUploadTimeout
    : 120_000;

type UnauthorizedHandler = (failedToken: string) => void;
let unauthorizedHandler: UnauthorizedHandler | null = null;

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): () => void {
  unauthorizedHandler = handler;
  return () => {
    if (unauthorizedHandler === handler) unauthorizedHandler = null;
  };
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code?: string,
    public readonly details?: unknown,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

async function responseBody(response: Response): Promise<unknown> {
  if (response.status === 204) return null;
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return text;
  }
}

export async function request<T>(
  path: string,
  options: RequestInit = {},
  auth?: { token: string; workspaceId?: string | null },
  timeoutMs = REQUEST_TIMEOUT_MS,
): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set('Accept', 'application/json');
  const isFormData = typeof FormData !== 'undefined' && options.body instanceof FormData;
  if (options.body && !isFormData) headers.set('Content-Type', 'application/json');
  if (auth?.token) headers.set('Authorization', `Bearer ${auth.token}`);
  if (auth?.workspaceId) headers.set('X-Business-ID', auth.workspaceId);

  const controller = new AbortController();
  let timedOut = false;
  const abortFromCaller = () => controller.abort();
  if (options.signal?.aborted) controller.abort();
  else options.signal?.addEventListener('abort', abortFromCaller, { once: true });
  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    const response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers,
      signal: controller.signal,
    });
    const body = await responseBody(response);
    if (!response.ok) {
      const parsed = parseApiErrorBody(body);
      if (response.status === 401 && auth?.token) unauthorizedHandler?.(auth.token);
      throw new ApiError(parsed.message, response.status, parsed.code, parsed.details);
    }
    return body as T;
  } catch (reason) {
    if (reason instanceof ApiError) throw reason;
    if (timedOut) {
      throw new ApiError('Sunucu zamanında yanıt vermedi. Lütfen tekrar dene.', 0, 'REQUEST_TIMEOUT');
    }
    if (controller.signal.aborted) {
      throw new ApiError('İstek iptal edildi.', 0, 'REQUEST_ABORTED');
    }
    throw new ApiError(
      __DEV__
        ? `Sunucuya ulaşılamadı. API adresini ve servisi kontrol et: ${API_URL}`
        : 'Hizmete ulaşılamadı. İnternet bağlantını kontrol edip tekrar dene.',
      0,
      'NETWORK_ERROR',
      reason,
    );
  } finally {
    clearTimeout(timeout);
    options.signal?.removeEventListener('abort', abortFromCaller);
  }
}
