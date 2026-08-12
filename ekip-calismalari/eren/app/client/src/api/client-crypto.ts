import * as Crypto from 'expo-crypto';

import {
  fallbackClientUuid,
  fallbackStorageDigest,
} from './client-crypto-fallback';

export function createClientUuid(): string {
  try {
    return Crypto.randomUUID();
  } catch {
    // Bu kimlik bir sır değildir. Web Crypto güvenli olmayan yerel ağ
    // adreslerinde kullanılamadığında düşük çakışma olasılıklı UUID üretir.
    return fallbackClientUuid();
  }
}

export async function storageDigest(value: string): Promise<string> {
  try {
    return await Crypto.digestStringAsync(
      Crypto.CryptoDigestAlgorithm.SHA256,
      value,
    );
  } catch {
    // Özet yalnız istemci depolama anahtarıdır; bir güvenlik veya imza
    // mekanizması değildir. Sunucuya gönderilen idempotency UUID'si ayrıdır.
    return fallbackStorageDigest(value);
  }
}
