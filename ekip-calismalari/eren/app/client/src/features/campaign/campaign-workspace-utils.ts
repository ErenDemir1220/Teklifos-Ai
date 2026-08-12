import type {
  CampaignDecision,
  CampaignGoal,
} from '@/api/types';
import {
  formatMoney,
  formatShortDate,
  membershipRoleLabel,
} from '@/utils/formatters';

export type WorkspaceView =
  | 'showcase'
  | 'campaign'
  | 'team'
  | 'history'
  | 'activity'
  | 'plans'
  | 'settings';

export {
  campaignProgressStage,
  emptyProductForm,
  numberValue,
  productPayloadFromForm,
  selectedCampaignDecision,
  storedDecisionRank,
} from './campaign-workspace-logic';
export type { ProductFormState } from './campaign-workspace-logic';

export const goalOptions: { value: CampaignGoal; title: string; detail: string }[] = [
  { value: 'clear_stock', title: 'Stok eritme', detail: 'Eldeki ürünü daha hızlı hareket ettir.' },
  { value: 'maximize_profit', title: 'Kârı artırma', detail: 'Birim kârı mümkün olduğunca koru.' },
  { value: 'increase_sales', title: 'Satış artırma', detail: 'Daha fazla adet satışa odaklan.' },
  { value: 'balanced', title: 'Dengeli', detail: 'Kâr, stok ve satış arasında denge kur.' },
];

export const demoAnalysisEnabled = process.env.EXPO_PUBLIC_ENABLE_DEMO_ANALYSIS === 'true';

export const money = formatMoney;
export function shortDate(value: string | null): string {
  return formatShortDate(value, 'Analiz bekleniyor');
}

export function demoAnalysis() {
  const now = Date.now();
  return {
    image_analysis: {
      photo_quality_score: 78,
      light_score: 75,
      sharpness_score: 80,
      background_score: 85,
      product_visibility_score: 90,
      framing_score: 82,
    },
    ml_prediction: {
      sales_potential: 'Orta-Yüksek',
      stock_risk: 'Yüksek',
      campaign_success_probability: 0.72,
      baseline_expected_sales: 5,
      campaign_expected_sales: 12,
      suggested_goal: 'clear_stock',
      suggested_goal_confidence: 0.81,
      campaign_candidates: [
        {
          campaign_start: new Date(now - 5 * 60 * 1000).toISOString(),
          campaign_end: new Date(now + 49 * 60 * 60 * 1000).toISOString(),
          share_time: new Date(now - 10 * 60 * 1000).toISOString(),
          platform: 'instagram',
          predicted_success_probability: 0.72,
          expected_sales: 12,
        },
      ],
    },
  };
}

export function consentScopeLabel(scope: string): string {
  const labels: Record<string, string> = {
    product_images: 'Ürün görselleri',
    analysis_results: 'Doğrulanmış analiz sonuçları',
    campaign_outcomes: 'Kampanya performans sonuçları',
  };
  return labels[scope] ?? scope;
}

export const roleLabel = membershipRoleLabel;

export function formatDiscount(decision: CampaignDecision): string {
  return `%${decision.discount.percentage.toLocaleString('tr-TR')} · ${money(decision.discount.amount)} indirim`;
}
