import { api } from '@/api/client';
import type {
  AccountUsage,
  CampaignPerformance,
  CampaignPublication,
  CampaignRecord,
} from '@/api/types';

interface PublishedCampaignDetails {
  publication: CampaignPublication;
  performance: CampaignPerformance;
}

export function loadPublishedCampaignDetails(
  token: string,
  workspaceId: string,
  campaignId: string,
): Promise<PublishedCampaignDetails> {
  return Promise.all([
    api.publication(token, workspaceId, campaignId),
    api.performance(token, workspaceId, campaignId),
  ]).then(([publication, performance]) => ({ publication, performance }));
}

interface PublishCampaignOptions {
  token: string;
  workspaceId: string;
  campaignId: string;
}

export interface PublishCampaignResult {
  publication: CampaignPublication;
  performance?: CampaignPerformance;
  campaigns?: CampaignRecord[];
  usage?: AccountUsage;
  refreshFailed: boolean;
}

export async function publishCampaign({
  token,
  workspaceId,
  campaignId,
}: PublishCampaignOptions): Promise<PublishCampaignResult> {
  const publication = await api.publishCampaign(token, workspaceId, campaignId);
  try {
    const [performance, campaigns, usage] = await Promise.all([
      api.performance(token, workspaceId, campaignId),
      api.campaigns(token, workspaceId),
      api.usage(token, workspaceId),
    ]);
    return {
      publication,
      performance,
      campaigns,
      usage,
      refreshFailed: false,
    };
  } catch {
    return {
      publication,
      refreshFailed: true,
    };
  }
}

interface ChangeRedemptionOptions {
  token: string;
  actorId: string;
  workspaceId: string;
  campaignId: string;
  action: 'redeem' | 'reverse';
  intentId: string;
}

export interface PerformanceMutationResult {
  performance: CampaignPerformance;
  campaigns?: CampaignRecord[];
  refreshFailed: boolean;
}

export async function changeCampaignRedemption({
  token,
  actorId,
  workspaceId,
  campaignId,
  action,
  intentId,
}: ChangeRedemptionOptions): Promise<PerformanceMutationResult> {
  const performance = await api.changeRedemption(
    token,
    actorId,
    workspaceId,
    campaignId,
    action,
    intentId,
  );
  try {
    return {
      performance,
      campaigns: await api.campaigns(token, workspaceId),
      refreshFailed: false,
    };
  } catch {
    return { performance, refreshFailed: true };
  }
}

interface SaveCampaignPerformanceOptions {
  token: string;
  workspaceId: string;
  campaignId: string;
  soldQuantity: number;
  realizedRevenue: number;
  notes: string | null;
}

export async function saveCampaignPerformance({
  token,
  workspaceId,
  campaignId,
  soldQuantity,
  realizedRevenue,
  notes,
}: SaveCampaignPerformanceOptions): Promise<PerformanceMutationResult> {
  const performance = await api.updatePerformance(
    token,
    workspaceId,
    campaignId,
    {
      sold_quantity: soldQuantity,
      realized_revenue: realizedRevenue,
      notes,
    },
  );
  try {
    return {
      performance,
      campaigns: await api.campaigns(token, workspaceId),
      refreshFailed: false,
    };
  } catch {
    return { performance, refreshFailed: true };
  }
}
