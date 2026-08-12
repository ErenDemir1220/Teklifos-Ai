import { api } from '@/api/client';
import type {
  AccountUsage,
  AnalysisMode,
  CampaignGoal,
  CampaignPerformance,
  CampaignPublication,
  CampaignRecommendationResponse,
  CampaignRecord,
  DiscountType,
} from '@/api/types';

import {
  demoAnalysis,
  demoAnalysisEnabled,
} from './campaign-workspace-utils';

interface CreateRecommendationOptions {
  token: string;
  actorId: string;
  workspaceId: string;
  productId: string;
  productUpdatedAt: string;
  imageVersionId: string | null;
  effectiveProfitTarget: number;
  effectiveDiscountLimit: number;
  goals: CampaignGoal[];
  analysisMode: AnalysisMode;
  useDemoAnalysis: boolean;
  customProfit: boolean;
  profitTarget: number;
  customDiscountLimit: boolean;
  discountLimit: number;
}

export interface CreateRecommendationResult {
  recommendation: CampaignRecommendationResponse;
  campaigns?: CampaignRecord[];
  usage?: AccountUsage;
  refreshFailed: boolean;
}

export async function createRecommendation({
  token,
  actorId,
  workspaceId,
  productId,
  productUpdatedAt,
  imageVersionId,
  effectiveProfitTarget,
  effectiveDiscountLimit,
  goals,
  analysisMode,
  useDemoAnalysis,
  customProfit,
  profitTarget,
  customDiscountLimit,
  discountLimit,
}: CreateRecommendationOptions): Promise<CreateRecommendationResult> {
  const previewEnabled = demoAnalysisEnabled && useDemoAnalysis;
  const analysis = previewEnabled ? demoAnalysis() : {};
  const recommendation = await api.recommend(
    token,
    actorId,
    workspaceId,
    {
      product_id: productId,
      goals: goals.map((goal, index) => ({ goal, priority: index + 1 })),
      analysis_mode: analysisMode,
      demo_mode: previewEnabled,
      ...(customProfit ? { profit_target_percentage: profitTarget } : {}),
      ...(customDiscountLimit
        ? { max_automatic_discount_percentage: discountLimit }
        : {}),
      ...analysis,
    },
    {
      product_updated_at: productUpdatedAt,
      image_version_id: imageVersionId,
      effective_profit_target: effectiveProfitTarget,
      effective_discount_limit: effectiveDiscountLimit,
    },
  );

  if (recommendation.mode !== 'ready') {
    return { recommendation, refreshFailed: false };
  }

  try {
    const [usage, campaigns] = await Promise.all([
      api.usage(token, workspaceId),
      api.campaigns(token, workspaceId),
    ]);
    return {
      recommendation,
      campaigns,
      usage,
      refreshFailed: false,
    };
  } catch {
    return { recommendation, refreshFailed: true };
  }
}

interface OverrideCampaignOptions {
  token: string;
  workspaceId: string;
  campaignId: string;
  discountType: DiscountType;
  value: number;
}

export interface OverrideCampaignResult {
  record: CampaignRecord;
  campaigns?: CampaignRecord[];
  publication?: CampaignPublication;
  performance?: CampaignPerformance;
  refreshFailed: boolean;
}

export async function overrideCampaign({
  token,
  workspaceId,
  campaignId,
  discountType,
  value,
}: OverrideCampaignOptions): Promise<OverrideCampaignResult> {
  const record = await api.overrideCampaign(token, workspaceId, campaignId, {
    discount_type: discountType,
    value,
  });

  try {
    const campaignsPromise = api.campaigns(token, workspaceId);
    if (!record.public_code) {
      return {
        record,
        campaigns: await campaignsPromise,
        refreshFailed: false,
      };
    }

    const [campaigns, publication, performance] = await Promise.all([
      campaignsPromise,
      api.publication(token, workspaceId, record.id),
      api.performance(token, workspaceId, record.id),
    ]);
    return {
      record,
      campaigns,
      publication,
      performance,
      refreshFailed: false,
    };
  } catch {
    return { record, refreshFailed: true };
  }
}
