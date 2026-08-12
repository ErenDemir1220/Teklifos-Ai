import type { ImagePickerAsset } from 'expo-image-picker';
import { Platform } from 'react-native';

export function imageUploadBody(asset: ImagePickerAsset, fallbackPrefix: string): FormData {
  const body = new FormData();
  const filename = asset.fileName?.trim() || `${fallbackPrefix}-${Date.now()}.jpg`;
  const contentType = asset.mimeType?.trim() || 'image/jpeg';

  if (Platform.OS === 'web' && asset.file) {
    body.append('image', asset.file, filename);
  } else {
    body.append('image', {
      uri: asset.uri,
      name: filename,
      type: contentType,
    } as unknown as Blob);
  }
  return body;
}
