const MAX_IMAGE_BYTES = 8 * 1024 * 1024;
const MAX_IMAGE_PIXELS = 20_000_000;
const MIN_IMAGE_WIDTH = 64;
const MIN_IMAGE_HEIGHT = 64;
const MAX_IMAGE_ASPECT_RATIO = 10;
const ALLOWED_IMAGE_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp']);

interface ImageCandidate {
  fileSize?: number | null;
  width?: number | null;
  height?: number | null;
  mimeType?: string | null;
  type?: string | null;
  fileName?: string | null;
}

interface ImageValidationOptions {
  minWidth?: number;
  minHeight?: number;
  subjectLabel?: string;
}

export function validateImageCandidate(
  candidate: ImageCandidate,
  options: ImageValidationOptions = {},
): string | null {
  const minWidth = options.minWidth ?? MIN_IMAGE_WIDTH;
  const minHeight = options.minHeight ?? MIN_IMAGE_HEIGHT;
  const subjectLabel = options.subjectLabel ?? 'Ürün görseli';
  if (candidate.type && candidate.type !== 'image') {
    return `Yalnızca ${subjectLabel.toLocaleLowerCase('tr-TR')} seçebilirsin.`;
  }
  if (
    typeof candidate.fileSize === 'number'
    && (!Number.isFinite(candidate.fileSize) || candidate.fileSize <= 0)
  ) {
    return 'Seçilen görselin dosya boyutu geçersiz.';
  }
  if (typeof candidate.fileSize === 'number' && candidate.fileSize > MAX_IMAGE_BYTES) {
    return 'Ürün görseli en fazla 8 MB olabilir.';
  }
  if (
    typeof candidate.width === 'number'
    && typeof candidate.height === 'number'
    && candidate.width > 0
    && candidate.height > 0
  ) {
    if (candidate.width * candidate.height > MAX_IMAGE_PIXELS) {
      return 'Ürün görseli en fazla 20 milyon piksel olabilir.';
    }
    if (candidate.width < minWidth || candidate.height < minHeight) {
      return `${subjectLabel} en az ${minWidth}×${minHeight} piksel olmalıdır.`;
    }
    const aspectRatio = Math.max(
      candidate.width / candidate.height,
      candidate.height / candidate.width,
    );
    if (aspectRatio > MAX_IMAGE_ASPECT_RATIO) {
      return 'Ürün görselinin en-boy oranı 10:1 sınırını aşamaz.';
    }
  }
  const mimeType = candidate.mimeType?.trim().toLowerCase();
  if (mimeType && !ALLOWED_IMAGE_TYPES.has(mimeType)) {
    return 'Yalnızca JPEG, PNG veya WebP görsel yükleyebilirsin.';
  }
  const filename = candidate.fileName?.trim().toLowerCase();
  if (!mimeType && filename && /\.(heic|heif|avif|gif|bmp|tiff?)$/.test(filename)) {
    return 'Yalnızca JPEG, PNG veya WebP görsel yükleyebilirsin.';
  }
  return null;
}
