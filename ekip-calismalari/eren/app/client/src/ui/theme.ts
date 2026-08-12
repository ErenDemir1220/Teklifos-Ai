export const palette = {
  ink: '#1E293B',        // Slate 800 - dark text
  inkMuted: '#64748B',   // Slate 500 - muted text
  canvas: '#F8FAFC',     // Slate 50 - background
  surface: '#FFFFFF',    // White - cards
  surfaceStrong: '#F1F5F9', // Slate 100 - active/hover surfaces
  line: '#E2E8F0',       // Slate 200 - borders
  primary: '#1E3A8A',    // Blue 900 - dark navy/indigo primary
  primaryDark: '#172554',// Blue 950
  primarySoft: '#DBEAFE',// Blue 100
  accent: '#0D9488',     // Teal 600 - turquoise/blue accent
  accentSoft: '#CCFBF1', // Teal 100
  danger: '#DC2626',     // Red 600
  dangerSoft: '#FEE2E2', // Red 100
  success: '#16A34A',    // Green 600
  successSoft: '#DCFCE7',// Green 100
  warning: '#D97706',    // Amber 600
  warningSoft: '#FEF3C7',// Amber 100
  white: '#FFFFFF',
} as const;

export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
  xxl: 32,
  huge: 48,
} as const;

export const radius = {
  sm: 8,
  md: 14,
  lg: 22,
  pill: 999,
} as const;

export const maxContentWidth = 1120;
