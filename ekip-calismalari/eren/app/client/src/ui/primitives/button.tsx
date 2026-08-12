import {
  AccessibilityRole,
  AccessibilityState,
  ActivityIndicator,
  Pressable,
  StyleSheet,
  Text,
} from 'react-native';

import { palette, radius, spacing } from '../theme';

export type ButtonVariant = 'primary' | 'secondary' | 'danger' | 'ghost';

export interface ButtonProps {
  title: string;
  onPress(): void;
  loading?: boolean;
  disabled?: boolean;
  variant?: ButtonVariant;
  compact?: boolean;
  accessibilityLabel?: string;
  accessibilityRole?: AccessibilityRole;
  accessibilityState?: AccessibilityState;
}

export function Button({
  title,
  onPress,
  loading = false,
  disabled = false,
  variant = 'primary',
  compact = false,
  accessibilityLabel = title,
  accessibilityRole = 'button',
  accessibilityState,
}: ButtonProps) {
  const inactive = disabled || loading;
  return (
    <Pressable
      accessibilityRole={accessibilityRole}
      accessibilityLabel={accessibilityLabel}
      aria-selected={accessibilityState?.selected}
      accessibilityState={{
        ...accessibilityState,
        busy: loading || accessibilityState?.busy,
        disabled: inactive,
      }}
      disabled={inactive}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        compact && styles.compact,
        styles[variant],
        inactive && styles.disabled,
        pressed && !inactive && styles.pressed,
      ]}>
      {loading ? (
        <ActivityIndicator color={variant === 'primary' ? palette.white : palette.primary} />
      ) : (
        <Text style={[styles.text, styles[`${variant}Text`]]}>{title}</Text>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  button: {
    minHeight: 50,
    paddingHorizontal: spacing.xl,
    borderRadius: radius.md,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
  },
  compact: { minHeight: 40, paddingHorizontal: spacing.lg },
  primary: { backgroundColor: palette.primary, borderColor: palette.primary },
  secondary: { backgroundColor: palette.primarySoft, borderColor: palette.primarySoft },
  danger: { backgroundColor: palette.dangerSoft, borderColor: palette.dangerSoft },
  ghost: { backgroundColor: 'transparent', borderColor: palette.line },
  disabled: { opacity: 0.45 },
  pressed: { opacity: 0.72 },
  text: { fontWeight: '800', fontSize: 14 },
  primaryText: { color: palette.white },
  secondaryText: { color: palette.primaryDark },
  dangerText: { color: palette.danger },
  ghostText: { color: palette.ink },
});
