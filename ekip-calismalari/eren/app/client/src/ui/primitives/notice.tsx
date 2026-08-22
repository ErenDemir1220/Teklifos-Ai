import type { PropsWithChildren } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { palette, radius, spacing } from '../theme';

export type NoticeKind = 'info' | 'warning' | 'danger' | 'success';

export function Notice({
  children,
  kind = 'info',
}: PropsWithChildren<{ kind?: NoticeKind }>) {
  return (
    <View style={[styles.notice, styles[kind]]}>
      <Text style={[styles.text, styles[`${kind}Text`]]}>{children}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  notice: { padding: spacing.md, borderRadius: radius.sm, borderWidth: 1 },
  info: { backgroundColor: palette.primarySoft, borderColor: '#BFDBFE' },
  warning: { backgroundColor: palette.warningSoft, borderColor: '#FDE68A' },
  danger: { backgroundColor: palette.dangerSoft, borderColor: '#FECACA' },
  success: { backgroundColor: palette.successSoft, borderColor: '#BBF7D0' },
  text: { fontSize: 13, lineHeight: 18, fontWeight: '600' },
  infoText: { color: palette.primary },
  warningText: { color: '#B45309' },
  dangerText: { color: '#B91C1C' },
  successText: { color: '#15803D' },
});
