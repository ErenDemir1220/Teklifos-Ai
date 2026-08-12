export interface TurnstileChallengeProps {
  siteKey: string;
  action: string;
  origin: string;
  resetKey: number;
  onTokenChange(token: string | null): void;
  onError(message: string | null): void;
}
