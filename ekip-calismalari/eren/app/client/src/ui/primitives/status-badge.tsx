import type { PropsWithChildren } from 'react';
import { StyleSheet, Text, TextProps, View } from 'react-native';

import { palette, radius, spacing } from '../theme';

export type StatusBadgeTone =
  | 'neutral'
  | 'primary'
  | 'success'
  | 'info'
  | 'warning'
  | 'danger'
  | 'muted';

export function StatusBadge({
  children,
  tone = 'neutral',
  uppercase = false,
  accessibilityLiveRegion,
}: PropsWithChildren<{
  tone?: StatusBadgeTone;
  uppercase?: boolean;
  accessibilityLiveRegion?: TextProps['accessibilityLiveRegion'];
}>) {
  return (
    <View style={[styles.badge, styles[tone]]}>
      <Text
        accessibilityLiveRegion={accessibilityLiveRegion}
        style={[styles.text, styles[`${tone}Text`]]}>
        {uppercase && typeof children === 'string'
          ? children.toLocaleUpperCase('tr-TR')
          : children}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  badge: {
    alignSelf: 'flex-start',
    paddingHorizontal: spacing.sm + 2,
    paddingVertical: 3,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: 'transparent',
  },
  neutral: { backgroundColor: '#F1F5F9', borderColor: palette.line },
  primary: { backgroundColor: palette.primarySoft, borderColor: '#BFDBFE' },
  success: { backgroundColor: palette.successSoft, borderColor: '#BBF7D0' },
  info: { backgroundColor: palette.primarySoft, borderColor: '#BFDBFE' },
  warning: { backgroundColor: palette.warningSoft, borderColor: '#FDE68A' },
  danger: { backgroundColor: palette.dangerSoft, borderColor: '#FECACA' },
  muted: { backgroundColor: '#F1F5F9', borderColor: palette.line },
  text: { fontSize: 11, fontWeight: '700', letterSpacing: 0.2 },
  neutralText: { color: palette.inkMuted },
  primaryText: { color: palette.primary },
  successText: { color: '#15803D' },
  infoText: { color: '#1D4ED8' },
  warningText: { color: '#B45309' },
  dangerText: { color: '#B91C1C' },
  mutedText: { color: palette.inkMuted },
});
