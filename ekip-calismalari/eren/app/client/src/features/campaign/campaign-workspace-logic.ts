import type {
  CampaignDecision,
  CampaignRecommendation,
  ProductPayload,
} from '@/api/types';

export interface ProductFormState {
  name: string;
  category: string;
  price: string;
  cost: string;
  stock: string;
  customProfitTarget: boolean;
  profitTarget: number;
  customDiscountLimit: boolean;
  discountLimit: number;
}

export const emptyProductForm: ProductFormState = {
  name: '',
  category: '',
  price: '',
  cost: '',
  stock: '',
  customProfitTarget: false,
  profitTarget: 0,
  customDiscountLimit: false,
  discountLimit: 30,
};

export function numberValue(value: string): number {
  const normalized = value.trim().replace(',', '.');
  return normalized ? Number(normalized) : Number.NaN;
}

export function productPayloadFromForm(form: ProductFormState): ProductPayload | null {
  const payload: ProductPayload = {
    name: form.name.trim(),
    category: form.category.trim(),
    price: numberValue(form.price),
    cost: numberValue(form.cost),
    stock: Number(form.stock),
    profit_target_percentage: form.customProfitTarget ? form.profitTarget : null,
    max_automatic_discount_percentage: form.customDiscountLimit ? form.discountLimit : null,
  };
  const valid =
    Boolean(form.cost.trim())
    && Boolean(form.stock.trim())
    && Boolean(payload.name)
    && Boolean(payload.category)
    && Number.isFinite(payload.price)
    && payload.price > 0
    && Number.isFinite(payload.cost)
    && payload.cost >= 0
    && Number.isInteger(payload.stock)
    && payload.stock >= 0;
  return valid ? payload : null;
}

export function storedDecisionRank(
  recommendation: CampaignRecommendation,
  ownerOverride: boolean,
): number {
  if (
    recommendation.selected_decision_rank === null
    || recommendation.selected_decision_rank === undefined
  ) {
    return ownerOverride ? 0 : 1;
  }
  const rank = Number(recommendation.selected_decision_rank);
  if (Number.isInteger(rank) && rank >= 0) return rank;
  return ownerOverride ? 0 : 1;
}

export function selectedCampaignDecision(
  recommendation: CampaignRecommendation | null,
  selectedRank: number,
): CampaignDecision | null {
  if (!recommendation) return null;
  if (selectedRank === 0) return recommendation.final_decision;
  if (selectedRank === 1) return recommendation.system_recommendation;
  return recommendation.alternative_recommendations.find(
    (item) => item.rank === selectedRank,
  )?.decision ?? null;
}

export function campaignProgressStage({
  hasProduct,
  hasGoal,
  hasRecommendation,
  hasPublication,
}: {
  hasProduct: boolean;
  hasGoal: boolean;
  hasRecommendation: boolean;
  hasPublication: boolean;
}): 1 | 2 | 3 | 4 | 5 {
  if (hasPublication) return 5;
  if (hasRecommendation) return 4;
  if (hasProduct && hasGoal) return 3;
  if (hasProduct) return 2;
  return 1;
}
