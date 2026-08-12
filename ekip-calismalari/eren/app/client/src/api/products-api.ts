import { ANALYSIS_TIMEOUT_MS, request, UPLOAD_TIMEOUT_MS } from './http-client';
import {
  createIdempotencyScope,
  idempotentMutation,
  mutationOperation,
} from './idempotency';
import type {
  ModelTrainingConsent,
  Product,
  ProductAnalysis,
  ProductImageVersion,
  ProductPayload,
  ProductUpdatePayload,
} from './types';

const productMutationScope = createIdempotencyScope<Product>();
const analysisMutationScope = createIdempotencyScope<ProductAnalysis>();

export const productsApi = {
  products(token: string, workspaceId: string) {
    return request<Product[]>('/api/v1/products', {}, { token, workspaceId });
  },

  createProduct(
    token: string,
    actorId: string,
    workspaceId: string,
    payload: ProductPayload,
  ) {
    const operation = mutationOperation('product-create', actorId, workspaceId, payload);
    return idempotentMutation(operation, productMutationScope, (idempotencyKey) =>
      request<Product>(
        '/api/v1/products',
        {
          method: 'POST',
          headers: { 'Idempotency-Key': idempotencyKey },
          body: JSON.stringify(payload),
        },
        { token, workspaceId },
      ));
  },

  updateProduct(
    token: string,
    workspaceId: string,
    productId: string,
    payload: ProductUpdatePayload,
  ) {
    return request<Product>(
      `/api/v1/products/${encodeURIComponent(productId)}`,
      { method: 'PATCH', body: JSON.stringify(payload) },
      { token, workspaceId },
    );
  },

  deleteProduct(token: string, workspaceId: string, productId: string) {
    return request<null>(
      `/api/v1/products/${encodeURIComponent(productId)}`,
      { method: 'DELETE' },
      { token, workspaceId },
    );
  },

  uploadProductImage(
    token: string,
    workspaceId: string,
    productId: string,
    image: FormData,
  ) {
    return request<ProductImageVersion>(
      `/api/v1/products/${encodeURIComponent(productId)}/image`,
      { method: 'POST', body: image },
      { token, workspaceId },
      UPLOAD_TIMEOUT_MS,
    );
  },

  productImageVersions(token: string, workspaceId: string, productId: string) {
    return request<ProductImageVersion[]>(
      `/api/v1/products/${encodeURIComponent(productId)}/images`,
      {},
      { token, workspaceId },
    );
  },

  analyzeProductImage(
    token: string,
    actorId: string,
    workspaceId: string,
    productId: string,
    imageVersionId: string,
    analysisMode: 'fast' | 'detailed',
    demoMode: boolean,
  ) {
    const payload = {
      product_id: productId,
      image_version_id: imageVersionId,
      analysis_mode: analysisMode,
      demo_mode: demoMode,
    };
    const operation = mutationOperation('product-image-analysis', actorId, workspaceId, payload);
    return idempotentMutation(operation, analysisMutationScope, (idempotencyKey) =>
      request<ProductAnalysis>(
        `/api/v1/products/${encodeURIComponent(productId)}/analysis`,
        {
          method: 'POST',
          headers: { 'Idempotency-Key': idempotencyKey },
          body: JSON.stringify({ analysis_mode: analysisMode, demo_mode: demoMode }),
        },
        { token, workspaceId },
        ANALYSIS_TIMEOUT_MS,
      ));
  },

  productAnalyses(
    token: string,
    workspaceId: string,
    productId: string,
    limit = 10,
    offset = 0,
  ) {
    const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    return request<ProductAnalysis[]>(
      `/api/v1/products/${encodeURIComponent(productId)}/analyses?${query.toString()}`,
      {},
      { token, workspaceId },
    );
  },

  modelTrainingConsent(token: string, workspaceId: string) {
    return request<ModelTrainingConsent>(
      '/api/v1/privacy/model-training-consent',
      {},
      { token, workspaceId },
    );
  },

  updateModelTrainingConsent(
    token: string,
    workspaceId: string,
    payload: {
      granted: boolean;
      acknowledged?: boolean;
      policy_version?: string;
      notice_sha256?: string;
    },
  ) {
    return request<ModelTrainingConsent>(
      '/api/v1/privacy/model-training-consent',
      { method: 'POST', body: JSON.stringify(payload) },
      { token, workspaceId },
    );
  },
};
