import type { ReactNode } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { palette, radius, spacing } from '../theme';

export function Metric({
  label,
  value,
  subtitle,
}: {
  label: string;
  value: ReactNode;
  accent?: boolean;
  subtitle?: string;
}) {
  return (
    <View style={styles.metric}>
      <Text style={styles.label}>{label}</Text>
      <Text style={styles.value}>{value}</Text>
      {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  metric: {
    flex: 1,
    minWidth: 140,
    gap: spacing.xs,
    padding: spacing.lg,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: palette.line,
    backgroundColor: palette.surface,
  },
  label: { color: palette.inkMuted, fontSize: 12, fontWeight: '700', letterSpacing: 0.5 },
  value: { color: palette.ink, fontSize: 26, fontWeight: '800' },
  subtitle: { color: palette.inkMuted, fontSize: 11, marginTop: 2 },
});
