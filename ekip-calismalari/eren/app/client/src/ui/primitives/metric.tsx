import type { ReactNode } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { palette, radius, spacing } from '../theme';

export function Metric({
  label,
  value,
  accent = false,
}: {
  label: string;
  value: ReactNode;
  accent?: boolean;
}) {
  return (
    <View style={[styles.metric, accent && styles.accent]}>
      <Text style={styles.label}>{label}</Text>
      <Text style={[styles.value, accent && styles.accentValue]}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  metric: {
    flex: 1,
    minWidth: 120,
    gap: spacing.xs,
    padding: spacing.lg,
    borderRadius: radius.md,
    backgroundColor: palette.surface,
  },
  accent: { backgroundColor: palette.primary },
  label: { color: palette.inkMuted, fontSize: 11, fontWeight: '700' },
  value: { color: palette.ink, fontSize: 20, fontWeight: '900' },
  accentValue: { color: palette.white },
});
