import {
  ANALYSIS_TIMEOUT_MS,
  ApiError,
  request,
} from './http-client';
import { campaignSelectionPayload } from './campaign-selection';
import {
  createIdempotencyScope,
  idempotentMutation,
  mutationOperation,
} from './idempotency';
import { createClientUuid } from './client-crypto';
import type {
  CampaignPerformance,
  CampaignPublication,
  CampaignRecommendationResponse,
  CampaignRecord,
  CampaignRequest,
  DiscountType,
} from './types';

const recommendationMutationScope =
  createIdempotencyScope<CampaignRecommendationResponse>();
const redemptionMutationScope = createIdempotencyScope<CampaignPerformance>();

function recommendationOperationPayload(payload: CampaignRequest): CampaignRequest {
  if (!payload.demo_mode || !payload.ml_prediction?.campaign_candidates) return payload;
  return {
    ...payload,
    ml_prediction: {
      ...payload.ml_prediction,
      campaign_candidates: payload.ml_prediction.campaign_candidates.map((candidate) => ({
        ...candidate,
        campaign_start: '<demo-timestamp>',
        campaign_end: '<demo-timestamp>',
        share_time: '<demo-timestamp>',
      })),
    },
  };
}

export const campaignsApi = {
  recommend(
    token: string,
    actorId: string,
    workspaceId: string,
    payload: CampaignRequest,
    resourceSnapshot?: {
      product_updated_at: string;
      image_version_id: string | null;
      effective_profit_target: number;
      effective_discount_limit: number;
    },
  ) {
    const operation = mutationOperation(
      'campaign-recommendation',
      actorId,
      workspaceId,
      {
        request: recommendationOperationPayload(payload),
        resource_snapshot: resourceSnapshot,
      },
    );
    return idempotentMutation(operation, recommendationMutationScope, (idempotencyKey) =>
      request<CampaignRecommendationResponse>(
        '/api/v1/campaigns/recommend',
        {
          method: 'POST',
          headers: { 'Idempotency-Key': idempotencyKey },
          body: JSON.stringify(payload),
        },
        { token, workspaceId },
        ANALYSIS_TIMEOUT_MS,
      ));
  },

  campaigns(token: string, workspaceId: string) {
    return request<CampaignRecord[]>(
      '/api/v1/campaigns?limit=20&offset=0',
      {},
      { token, workspaceId },
    );
  },

  overrideCampaign(
    token: string,
    workspaceId: string,
    campaignId: string,
    payload: { discount_type: DiscountType; value: number },
  ) {
    return request<CampaignRecord>(
      `/api/v1/campaigns/${campaignId}/override`,
      { method: 'POST', body: JSON.stringify(payload) },
      { token, workspaceId },
    );
  },

  selectCampaignDecision(
    token: string,
    workspaceId: string,
    campaignId: string,
    rank: number,
  ) {
    const payload = campaignSelectionPayload(rank);
    if (!payload) {
      return Promise.reject(
        new ApiError('Kampanya seçimi için geçerli bir öneri sırası gerekli.', 422),
      );
    }
    return request<CampaignRecord>(
      `/api/v1/campaigns/${campaignId}/selection`,
      { method: 'POST', body: JSON.stringify(payload) },
      { token, workspaceId },
    );
  },

  publishCampaign(token: string, workspaceId: string, campaignId: string) {
    return request<CampaignPublication>(
      `/api/v1/campaigns/${campaignId}/publish`,
      { method: 'POST' },
      { token, workspaceId },
    );
  },

  publication(token: string, workspaceId: string, campaignId: string) {
    return request<CampaignPublication>(
      `/api/v1/campaigns/${campaignId}/publication`,
      {},
      { token, workspaceId },
    );
  },

  performance(token: string, workspaceId: string, campaignId: string) {
    return request<CampaignPerformance>(
      `/api/v1/campaigns/${campaignId}/performance`,
      {},
      { token, workspaceId },
    );
  },

  changeRedemption(
    token: string,
    actorId: string,
    workspaceId: string,
    campaignId: string,
    action: 'redeem' | 'reverse',
    intentId = createClientUuid(),
  ) {
    const operation = mutationOperation('coupon-redemption', actorId, workspaceId, {
      campaign_id: campaignId,
      action,
      intent_id: intentId,
    });
    return idempotentMutation(operation, redemptionMutationScope, (idempotencyKey) =>
      request<CampaignPerformance>(
        `/api/v1/campaigns/${campaignId}/redemptions`,
        {
          method: 'POST',
          headers: { 'Idempotency-Key': idempotencyKey },
          body: JSON.stringify({ action }),
        },
        { token, workspaceId },
      ));
  },

  updatePerformance(
    token: string,
    workspaceId: string,
    campaignId: string,
    payload: { sold_quantity: number; realized_revenue: number; notes?: string | null },
  ) {
    return request<CampaignPerformance>(
      `/api/v1/campaigns/${campaignId}/performance`,
      { method: 'PATCH', body: JSON.stringify(payload) },
      { token, workspaceId },
    );
  },
};
