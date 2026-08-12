import type { PropsWithChildren } from 'react';
import {
  ScrollView,
  ScrollViewProps,
  StyleProp,
  StyleSheet,
  View,
  ViewStyle,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { maxContentWidth, palette, spacing } from '../theme';

export function PageShell({
  children,
  maxWidth = maxContentWidth,
  centered = true,
  keyboardShouldPersistTaps,
  contentStyle,
  shellStyle,
}: PropsWithChildren<{
  maxWidth?: number;
  centered?: boolean;
  keyboardShouldPersistTaps?: ScrollViewProps['keyboardShouldPersistTaps'];
  contentStyle?: StyleProp<ViewStyle>;
  shellStyle?: StyleProp<ViewStyle>;
}>) {
  return (
    <SafeAreaView style={styles.safeArea}>
      <ScrollView
        contentContainerStyle={[
          styles.content,
          centered && styles.centered,
          contentStyle,
        ]}
        keyboardShouldPersistTaps={keyboardShouldPersistTaps}>
        <View style={[styles.shell, { maxWidth }, shellStyle]}>{children}</View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: { flex: 1, backgroundColor: palette.canvas },
  content: { flexGrow: 1, alignItems: 'center', padding: spacing.xl },
  centered: { justifyContent: 'center' },
  shell: { width: '100%', gap: spacing.xl },
});
