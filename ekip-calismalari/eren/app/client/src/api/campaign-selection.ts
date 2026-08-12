export type CampaignSelectionPayload =
  | { selection: 'user_override' }
  | { selection: 'main' }
  | { selection: 'alternative'; alternative_rank: number };

export function campaignSelectionPayload(rank: number): CampaignSelectionPayload | null {
  if (!Number.isInteger(rank) || rank < 0 || rank > 20) return null;
  if (rank === 0) return { selection: 'user_override' };
  if (rank === 1) return { selection: 'main' };
  return { selection: 'alternative', alternative_rank: rank };
}
