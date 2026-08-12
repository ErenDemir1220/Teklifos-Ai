export interface ParsedApiError {
  message: string;
  code?: string;
  details?: unknown;
}

function messageFromList(value: unknown[]): string {
  return value
    .map((item) => {
      if (typeof item === 'string') return item;
      if (item && typeof item === 'object' && 'message' in item) return String(item.message);
      if (item && typeof item === 'object' && 'msg' in item) return String(item.msg);
      return JSON.stringify(item);
    })
    .join('\n');
}

export function parseApiErrorBody(body: unknown): ParsedApiError {
  const envelope =
    body && typeof body === 'object' && 'error' in body && body.error
      ? body.error
      : body;
  const detail =
    envelope && typeof envelope === 'object' && 'detail' in envelope
      ? envelope.detail
      : envelope;

  if (typeof detail === 'string' && detail.trim()) return { message: detail };
  if (Array.isArray(detail)) {
    return { message: messageFromList(detail), details: detail };
  }
  if (detail && typeof detail === 'object') {
    const message =
      'message' in detail && typeof detail.message === 'string' && detail.message.trim()
        ? detail.message
        : 'İşlem tamamlanamadı.';
    const code =
      'code' in detail && typeof detail.code === 'string' && detail.code.trim()
        ? detail.code
        : undefined;
    const details = 'details' in detail ? detail.details : detail;
    return { message, code, details };
  }
  return { message: 'İşlem tamamlanamadı.' };
}
