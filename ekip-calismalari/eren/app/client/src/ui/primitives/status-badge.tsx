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
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
    borderRadius: radius.pill,
  },
  neutral: { backgroundColor: palette.line },
  primary: { backgroundColor: palette.primary },
  success: { backgroundColor: palette.successSoft },
  info: { backgroundColor: palette.primarySoft },
  warning: { backgroundColor: palette.warningSoft },
  danger: { backgroundColor: palette.dangerSoft },
  muted: { backgroundColor: palette.inkMuted },
  text: { color: palette.ink, fontSize: 11, fontWeight: '900', letterSpacing: 0.6 },
  neutralText: { color: palette.ink },
  primaryText: { color: palette.white },
  successText: { color: palette.success },
  infoText: { color: palette.primaryDark },
  warningText: { color: palette.warning },
  dangerText: { color: palette.danger },
  mutedText: { color: palette.white },
});
