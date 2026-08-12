const FNV_PRIME = 0x01000193;
const FALLBACK_HASH_SEEDS = [
  0x811c9dc5,
  0x9e3779b9,
  0x85ebca6b,
  0xc2b2ae35,
  0x27d4eb2f,
  0x165667b1,
  0xd3a2646c,
  0xfd7046c5,
];

export function fallbackClientUuid(): string {
  const bytes = new Uint8Array(16);
  let timestamp = Date.now();
  for (let index = 0; index < bytes.length; index += 1) {
    const timePart = timestamp & 0xff;
    bytes[index] = Math.floor(Math.random() * 256) ^ timePart;
    timestamp = Math.floor(timestamp / 256) || Date.now();
  }
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (value) => value.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

export function fallbackStorageDigest(value: string): string {
  return FALLBACK_HASH_SEEDS.map((seed) => {
    let hash = seed;
    for (let index = 0; index < value.length; index += 1) {
      hash ^= value.charCodeAt(index);
      hash = Math.imul(hash, FNV_PRIME);
      hash ^= hash >>> 13;
    }
    return (hash >>> 0).toString(16).padStart(8, '0');
  }).join('');
}
