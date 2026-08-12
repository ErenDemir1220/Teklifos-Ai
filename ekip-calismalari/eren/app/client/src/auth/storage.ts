import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

import { createClientUuid, storageDigest } from '@/api/client-crypto';
import {
  parseMutationKey,
  serializeMutationKey,
  type PersistedMutationKey,
} from '@/api/idempotency-core';

const SESSION_STORAGE_KEY = 'esnafos.session.token';
const DEVICE_ID_KEY = 'esnafos.install.device-id';
const VISITOR_ID_PREFIX = 'esnafos.public.visitor-id.';
const WORKSPACE_ID_KEY = 'esnafos.session.workspace-id';
const MUTATION_KEY_PREFIX = 'esnafos.mutation.';
const REDEMPTION_INTENT_PREFIX = 'esnafos.intent.redemption.';
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

let cachedDeviceId: string | null = null;
let deviceIdPromise: Promise<string> | null = null;
const cachedVisitorIds = new Map<string, string>();
const visitorIdPromises = new Map<string, Promise<string>>();

function createDeviceId(): string {
  return createClientUuid();
}

function webSessionStorage(): Storage | null {
  if (typeof sessionStorage === 'undefined') return null;
  try {
    return sessionStorage;
  } catch {
    return null;
  }
}

function webLocalStorage(): Storage | null {
  if (typeof localStorage === 'undefined') return null;
  try {
    return localStorage;
  } catch {
    return null;
  }
}

export async function readToken(): Promise<string | null> {
  if (Platform.OS === 'web') {
    try {
      return webSessionStorage()?.getItem(SESSION_STORAGE_KEY) ?? null;
    } catch {
      return null;
    }
  }
  return SecureStore.getItemAsync(SESSION_STORAGE_KEY);
}

export async function writeToken(token: string): Promise<void> {
  if (Platform.OS === 'web') {
    const storage = webSessionStorage();
    if (!storage) throw new Error('Tarayıcı oturum depolaması kullanılamıyor.');
    storage.setItem(SESSION_STORAGE_KEY, token);
    return;
  }
  await SecureStore.setItemAsync(SESSION_STORAGE_KEY, token);
}

export async function clearToken(): Promise<void> {
  if (Platform.OS === 'web') {
    const storage = webSessionStorage();
    if (!storage) throw new Error('Tarayıcı oturum depolaması kullanılamıyor.');
    storage.removeItem(SESSION_STORAGE_KEY);
    if (storage.getItem(SESSION_STORAGE_KEY) !== null) {
      throw new Error('Tarayıcı oturum anahtarı silinemedi.');
    }
    return;
  }
  await SecureStore.deleteItemAsync(SESSION_STORAGE_KEY);
}

export async function readWorkspaceId(): Promise<string | null> {
  if (Platform.OS === 'web') return webSessionStorage()?.getItem(WORKSPACE_ID_KEY) ?? null;
  return SecureStore.getItemAsync(WORKSPACE_ID_KEY);
}

export async function writeWorkspaceId(workspaceId: string): Promise<void> {
  if (Platform.OS === 'web') {
    const storage = webSessionStorage();
    if (!storage) throw new Error('Tarayıcı oturum depolaması kullanılamıyor.');
    storage.setItem(WORKSPACE_ID_KEY, workspaceId);
    return;
  }
  await SecureStore.setItemAsync(WORKSPACE_ID_KEY, workspaceId);
}

export async function clearWorkspaceId(): Promise<void> {
  if (Platform.OS === 'web') {
    webSessionStorage()?.removeItem(WORKSPACE_ID_KEY);
    return;
  }
  await SecureStore.deleteItemAsync(WORKSPACE_ID_KEY);
}

function mutationStorageKey(operationHash: string): string {
  if (!/^[0-9a-f]{64}$/i.test(operationHash)) {
    throw new Error('Geçersiz işlem özeti.');
  }
  return `${MUTATION_KEY_PREFIX}${operationHash.toLowerCase()}`;
}

export async function readMutationKey(operationHash: string): Promise<PersistedMutationKey | null> {
  const key = mutationStorageKey(operationHash);
  const stored = Platform.OS === 'web'
    ? webLocalStorage()?.getItem(key) ?? null
    : await SecureStore.getItemAsync(key);
  const parsed = parseMutationKey(stored);
  if (!parsed && stored) await clearMutationKey(operationHash).catch(() => undefined);
  return parsed;
}

export async function writeMutationKey(
  operationHash: string,
  value: PersistedMutationKey,
): Promise<void> {
  const key = mutationStorageKey(operationHash);
  const serialized = serializeMutationKey(value);
  if (Platform.OS === 'web') {
    const storage = webLocalStorage();
    if (!storage) throw new Error('Tarayıcı kalıcı depolaması kullanılamıyor.');
    storage.setItem(key, serialized);
    return;
  }
  await SecureStore.setItemAsync(key, serialized);
}

export async function clearMutationKey(operationHash: string): Promise<void> {
  const key = mutationStorageKey(operationHash);
  if (Platform.OS === 'web') {
    webLocalStorage()?.removeItem(key);
    return;
  }
  await SecureStore.deleteItemAsync(key);
}

async function loadOrCreateInstallationId(
  storageKey: string,
  updateCache: (value: string) => void,
): Promise<string> {
  let stored: string | null = null;
  try {
    stored =
      Platform.OS === 'web'
        ? webLocalStorage()?.getItem(storageKey) ?? null
        : await SecureStore.getItemAsync(storageKey);
  } catch {
    stored = null;
  }

  if (stored && UUID_PATTERN.test(stored)) {
    updateCache(stored);
    return stored;
  }

  const generated = createDeviceId();
  try {
    if (Platform.OS === 'web') {
      webLocalStorage()?.setItem(storageKey, generated);
    } else {
      await SecureStore.setItemAsync(storageKey, generated);
    }
  } catch {
    // Depolama kapalı olsa bile uygulama ömrü boyunca aynı kimliği kullan.
  }
  updateCache(generated);
  return generated;
}

async function redemptionIntentStorageKey(
  workspaceId: string,
  campaignId: string,
  action: 'redeem' | 'reverse',
): Promise<string> {
  const digest = await storageDigest(`${workspaceId}:${campaignId}:${action}`);
  return `${REDEMPTION_INTENT_PREFIX}${digest}`;
}

export async function readRedemptionIntent(
  workspaceId: string,
  campaignId: string,
  action: 'redeem' | 'reverse',
): Promise<PersistedMutationKey | null> {
  const key = await redemptionIntentStorageKey(workspaceId, campaignId, action);
  const stored = Platform.OS === 'web'
    ? webLocalStorage()?.getItem(key) ?? null
    : await SecureStore.getItemAsync(key);
  const parsed = parseMutationKey(stored);
  if (!parsed && stored) {
    if (Platform.OS === 'web') webLocalStorage()?.removeItem(key);
    else await SecureStore.deleteItemAsync(key);
  }
  return parsed;
}

export async function writeRedemptionIntent(
  workspaceId: string,
  campaignId: string,
  action: 'redeem' | 'reverse',
  value: PersistedMutationKey,
): Promise<void> {
  const key = await redemptionIntentStorageKey(workspaceId, campaignId, action);
  const serialized = serializeMutationKey(value);
  if (Platform.OS === 'web') {
    const storage = webLocalStorage();
    if (!storage) throw new Error('Tarayıcı kalıcı depolaması kullanılamıyor.');
    storage.setItem(key, serialized);
    return;
  }
  await SecureStore.setItemAsync(key, serialized);
}

export async function clearRedemptionIntent(
  workspaceId: string,
  campaignId: string,
  action: 'redeem' | 'reverse',
): Promise<void> {
  const key = await redemptionIntentStorageKey(workspaceId, campaignId, action);
  if (Platform.OS === 'web') {
    webLocalStorage()?.removeItem(key);
    return;
  }
  await SecureStore.deleteItemAsync(key);
}

export function readOrCreateDeviceId(): Promise<string> {
  if (cachedDeviceId) return Promise.resolve(cachedDeviceId);
  if (!deviceIdPromise) {
    deviceIdPromise = loadOrCreateInstallationId(
      DEVICE_ID_KEY,
      (value) => { cachedDeviceId = value; },
    ).finally(() => {
      deviceIdPromise = null;
    });
  }
  return deviceIdPromise;
}

export async function readOrCreateVisitorId(couponCode: string): Promise<string> {
  const scope = await storageDigest(`coupon:${couponCode}`);
  const cached = cachedVisitorIds.get(scope);
  if (cached) return cached;
  const pending = visitorIdPromises.get(scope);
  if (pending) return pending;
  const created = loadOrCreateInstallationId(
    `${VISITOR_ID_PREFIX}${scope}`,
    (value) => { cachedVisitorIds.set(scope, value); },
  ).finally(() => {
    visitorIdPromises.delete(scope);
  });
  visitorIdPromises.set(scope, created);
  return created;
}
