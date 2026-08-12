import type { PropsWithChildren } from 'react';
import { StyleSheet, View } from 'react-native';

import { spacing } from '../theme';
import { Brand } from './brand';

export function PublicHeader({ children }: PropsWithChildren) {
  return (
    <View style={styles.header}>
      <Brand />
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  header: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.md,
  },
});
