import * as ImagePicker from 'expo-image-picker';
import { useRef, useState } from 'react';
import { Platform } from 'react-native';

import { api, ApiError } from '@/api/client';
import type {
  AccountUsage,
  AnalysisMode,
  Product,
  ProductAnalysis,
  ProductImageVersion,
} from '@/api/types';
import { imageUploadBody } from '@/utils/image-upload';

import { demoAnalysisEnabled } from './campaign-workspace-utils';
import { validateImageCandidate } from './image-validation';
import type { InteractionState } from './use-workspace-mutation';

interface RefValue<T> {
  current: T;
}

interface ProductMediaActionsOptions {
  token: string | null;
  accountId: string | null;
  workspaceId: string | null;
  product: Product | null;
  currentImageVersion: ProductImageVersion | null;
  canEdit: boolean;
  aiFeaturesEnabled: boolean;
  analysisMode: AnalysisMode;
  useDemoAnalysis: boolean;
  interactionBusy: boolean;
  workspaceHydrated: boolean;
  activeWorkspaceIdRef: RefValue<string | null>;
  selectedProductIdRef: RefValue<string | null>;
  workspaceRequestGenerationRef: RefValue<number>;
  interactionStateRef: RefValue<InteractionState>;
  onImageUploaded(version: ProductImageVersion, products: Product[]): void;
  onAnalysisCompleted(analysis: ProductAnalysis): void;
  onUsageUpdated(usage: AccountUsage): void;
  onError(message: string | null): void;
  onSuccess(message: string | null): void;
}

export function useProductMediaActions({
  token,
  accountId,
  workspaceId,
  product,
  currentImageVersion,
  canEdit,
  aiFeaturesEnabled,
  analysisMode,
  useDemoAnalysis,
  interactionBusy,
  workspaceHydrated,
  activeWorkspaceIdRef,
  selectedProductIdRef,
  workspaceRequestGenerationRef,
  interactionStateRef,
  onImageUploaded,
  onAnalysisCompleted,
  onUsageUpdated,
  onError,
  onSuccess,
}: ProductMediaActionsOptions) {
  const [mediaOperation, setMediaOperation] = useState<'upload' | 'analysis' | null>(null);
  const mediaOperationRef = useRef<'upload' | 'analysis' | null>(null);

  async function runMediaOperation(
    kind: 'upload' | 'analysis',
    operation: () => Promise<void>,
  ): Promise<boolean> {
    if (
      mediaOperationRef.current
      || interactionStateRef.current !== 'idle'
      || !workspaceId
      || !workspaceHydrated
    ) return false;
    mediaOperationRef.current = kind;
    setMediaOperation(kind);
    workspaceRequestGenerationRef.current += 1;
    try {
      await operation();
      return true;
    } finally {
      if (mediaOperationRef.current === kind) {
        mediaOperationRef.current = null;
        setMediaOperation(null);
      }
    }
  }

  async function chooseProductImage(source: 'library' | 'camera') {
    if (
      interactionBusy
      || mediaOperationRef.current
      || !token
      || !workspaceId
      || !product
      || !canEdit
    ) return;
    const targetWorkspaceId = workspaceId;
    const targetProduct = product;
    onError(null);
    onSuccess(null);

    try {
      if (source === 'camera' && Platform.OS !== 'web') {
        const permission = await ImagePicker.requestCameraPermissionsAsync();
        if (!permission.granted) {
          onError('Kameradan ürün görseli eklemek için kamera izni vermelisin.');
          return;
        }
      }
      const result = source === 'camera'
        ? await ImagePicker.launchCameraAsync({
            mediaTypes: ['images'],
            allowsEditing: true,
            quality: 0.9,
          })
        : await ImagePicker.launchImageLibraryAsync({
            mediaTypes: ['images'],
            allowsEditing: true,
            quality: 0.9,
            selectionLimit: 1,
          });
      if (result.canceled || !result.assets[0]) return;
      const asset = result.assets[0];
      const validationError = validateImageCandidate(asset);
      if (validationError) {
        onError(validationError);
        return;
      }
      if (
        activeWorkspaceIdRef.current !== targetWorkspaceId
        || selectedProductIdRef.current !== targetProduct.id
      ) {
        onError('Ürün veya işletme seçimi değiştiği için görsel yüklenmedi.');
        return;
      }
      await runMediaOperation('upload', async () => {
        onError(null);
        try {
          const version = await api.uploadProductImage(
            token,
            targetWorkspaceId,
            targetProduct.id,
            imageUploadBody(asset, 'urun-gorseli'),
          );
          if (
            activeWorkspaceIdRef.current !== targetWorkspaceId
            || selectedProductIdRef.current !== targetProduct.id
          ) return;
          const products = await api.products(token, targetWorkspaceId);
          if (activeWorkspaceIdRef.current !== targetWorkspaceId) return;
          onImageUploaded(version, products);
          onSuccess(
            `${targetProduct.name} görseli güvenli biçimde yüklendi `
            + `(${version.width_pixels ?? '?'}×${version.height_pixels ?? '?'} px).`,
          );
        } catch (reason) {
          if (activeWorkspaceIdRef.current === targetWorkspaceId) {
            onError(reason instanceof ApiError ? reason.message : 'Ürün görseli yüklenemedi.');
          }
        }
      });
    } catch (reason) {
      onError(reason instanceof Error ? reason.message : 'Görsel seçici açılamadı.');
    }
  }

  async function analyzeSelectedProductImage() {
    if (
      interactionBusy
      || mediaOperationRef.current
      || !token
      || !accountId
      || !workspaceId
      || !product
      || !currentImageVersion
      || !canEdit
      || !aiFeaturesEnabled
    ) return;
    const targetWorkspaceId = workspaceId;
    const targetProduct = product;
    const targetImageVersion = currentImageVersion;
    await runMediaOperation('analysis', async () => {
      onError(null);
      onSuccess(null);
      try {
        const result = await api.analyzeProductImage(
          token,
          accountId,
          targetWorkspaceId,
          targetProduct.id,
          targetImageVersion.id,
          analysisMode,
          demoAnalysisEnabled && useDemoAnalysis,
        );
        if (
          activeWorkspaceIdRef.current !== targetWorkspaceId
          || selectedProductIdRef.current !== targetProduct.id
        ) return;
        onAnalysisCompleted(result);
        if (result.charged_quantity > 0) {
          const usage = await api.usage(token, targetWorkspaceId);
          if (activeWorkspaceIdRef.current === targetWorkspaceId) onUsageUpdated(usage);
        }
        onSuccess(
          result.image_analysis
            ? `${targetProduct.name} için ${
                result.source === 'preview'
                  ? 'ön izleme'
                  : analysisMode === 'fast'
                    ? 'hızlı'
                    : 'detaylı'
              } analiz tamamlandı.`
            : 'Analiz servisi sonuç üretemedi; kayıt ve uyarılar güvenli biçimde saklandı.',
        );
      } catch (reason) {
        if (activeWorkspaceIdRef.current === targetWorkspaceId) {
          onError(reason instanceof ApiError ? reason.message : 'Ürün görseli analiz edilemedi.');
        }
      }
    });
  }

  return {
    mediaBusy: mediaOperation !== null,
    chooseProductImage,
    analyzeSelectedProductImage,
  };
}
