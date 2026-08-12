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
  notice: { padding: spacing.lg, borderRadius: radius.md, borderWidth: 1 },
  info: { backgroundColor: palette.primarySoft, borderColor: palette.line },
  warning: { backgroundColor: palette.warningSoft, borderColor: palette.line },
  danger: { backgroundColor: palette.dangerSoft, borderColor: palette.line },
  success: { backgroundColor: palette.successSoft, borderColor: palette.line },
  text: { fontSize: 13, lineHeight: 19, fontWeight: '600' },
  infoText: { color: palette.primaryDark },
  warningText: { color: palette.warning },
  dangerText: { color: palette.danger },
  successText: { color: palette.success },
});
