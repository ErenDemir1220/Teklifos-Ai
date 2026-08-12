import type { PropsWithChildren } from 'react';
import {
  AccessibilityRole,
  StyleProp,
  StyleSheet,
  View,
  ViewStyle,
} from 'react-native';

import { spacing } from '../theme';

type Gap = 'sm' | 'md';

export function ActionRow({
  children,
  gap = 'sm',
  style,
  accessibilityRole,
}: PropsWithChildren<{
  gap?: Gap;
  style?: StyleProp<ViewStyle>;
  accessibilityRole?: AccessibilityRole;
}>) {
  return (
    <View
      accessibilityRole={accessibilityRole}
      style={[styles.row, gap === 'md' && styles.mediumGap, style]}>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  mediumGap: { gap: spacing.md },
});
