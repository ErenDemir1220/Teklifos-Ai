import {
  clearMutationKey,
  readMutationKey,
  writeMutationKey,
} from '@/auth/storage';

import { createClientUuid, storageDigest } from './client-crypto';
import { ApiError } from './http-client';
import {
  IDEMPOTENCY_KEY_TTL_MS,
  type PersistedMutationKey,
} from './idempotency-core';

interface IdempotencyScope<T> {
  keys: Map<string, PersistedMutationKey>;
  requests: Map<string, Promise<T>>;
}

export function createIdempotencyScope<T>(): IdempotencyScope<T> {
  return {
    keys: new Map<string, PersistedMutationKey>(),
    requests: new Map<string, Promise<T>>(),
  };
}

function isDefiniteClientRejection(reason: unknown): boolean {
  return (
    reason instanceof ApiError
    && reason.status >= 400
    && reason.status < 500
    && reason.code !== 'IDEMPOTENCY_REQUEST_IN_PROGRESS'
  );
}

export { mutationOperation } from './idempotency-core';

export async function idempotentMutation<T>(
  operation: string,
  scope: IdempotencyScope<T>,
  execute: (idempotencyKey: string) => Promise<T>,
): Promise<T> {
  const inFlight = scope.requests.get(operation);
  if (inFlight) return inFlight;

  const pending = (async () => {
    const operationHash = await storageDigest(operation);
    const now = Date.now();
    let entry = scope.keys.get(operation);
    if (entry && now - entry.createdAt > IDEMPOTENCY_KEY_TTL_MS) {
      scope.keys.delete(operation);
      entry = undefined;
    }
    if (!entry) {
      entry = await readMutationKey(operationHash).catch(() => null) ?? {
        key: createClientUuid(),
        createdAt: now,
      };
      scope.keys.set(operation, entry);
      await writeMutationKey(operationHash, entry).catch(() => undefined);
    }
    try {
      const result = await execute(entry.key);
      scope.keys.delete(operation);
      await clearMutationKey(operationHash).catch(() => undefined);
      return result;
    } catch (reason) {
      // A timeout/network/5xx response may arrive after the server committed.
      // Preserve the key so the next identical attempt replays that result.
      if (isDefiniteClientRejection(reason)) {
        scope.keys.delete(operation);
        await clearMutationKey(operationHash).catch(() => undefined);
      }
      throw reason;
    }
  })();
  scope.requests.set(operation, pending);
  try {
    return await pending;
  } finally {
    scope.requests.delete(operation);
  }
}
