export const IDEMPOTENCY_KEY_TTL_MS = 30 * 60 * 1_000;

export interface PersistedMutationKey {
  key: string;
  createdAt: number;
}

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function canonicalizeOperationValue(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(canonicalizeOperationValue);
  if (value === null || typeof value !== 'object') return value;

  return Object.fromEntries(
    Object.entries(value as Record<string, unknown>)
      .filter(([, item]) => item !== undefined)
      .sort(([left], [right]) => (left < right ? -1 : left > right ? 1 : 0))
      .map(([key, item]) => [key, canonicalizeOperationValue(item)]),
  );
}

export function mutationOperation(
  kind: string,
  actorId: string,
  workspaceId: string,
  payload: unknown,
): string {
  return JSON.stringify(
    canonicalizeOperationValue({
      version: 2,
      kind,
      actor_id: actorId,
      workspace_id: workspaceId,
      payload,
    }),
  );
}

export function serializeMutationKey(entry: PersistedMutationKey): string {
  return JSON.stringify(entry);
}

export function parseMutationKey(
  value: string | null,
  now = Date.now(),
): PersistedMutationKey | null {
  if (!value) return null;
  try {
    const parsed = JSON.parse(value) as Partial<PersistedMutationKey>;
    if (
      typeof parsed.key !== 'string'
      || !UUID_PATTERN.test(parsed.key)
      || typeof parsed.createdAt !== 'number'
      || !Number.isFinite(parsed.createdAt)
      || parsed.createdAt > now + 60_000
      || now - parsed.createdAt > IDEMPOTENCY_KEY_TTL_MS
    ) {
      return null;
    }
    return { key: parsed.key, createdAt: parsed.createdAt };
  } catch {
    // Eski sürümlerde yalnız UUID saklanıyordu. Yaşı bilinmeyen anahtarları
    // tekrar kullanmak yerine yeni ve süreli bir işlem niyeti oluştururuz.
    return null;
  }
}
