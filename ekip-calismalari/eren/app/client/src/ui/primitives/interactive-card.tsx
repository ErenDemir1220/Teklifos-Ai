import type { PropsWithChildren } from 'react';
import { Pressable, StyleProp, StyleSheet, ViewStyle } from 'react-native';

export function InteractiveCard({
  children,
  accessibilityLabel,
  disabled = false,
  selected = false,
  onPress,
  style,
}: PropsWithChildren<{
  accessibilityLabel: string;
  disabled?: boolean;
  selected?: boolean;
  onPress(): void;
  style?: StyleProp<ViewStyle>;
}>) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      accessibilityState={{ disabled, selected }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        style,
        disabled && styles.disabled,
        pressed && !disabled && styles.pressed,
      ]}>
      {children}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  disabled: { opacity: 0.45 },
  pressed: { opacity: 0.72 },
});
