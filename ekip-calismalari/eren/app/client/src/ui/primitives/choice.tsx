import { Pressable, StyleSheet, Text, View } from 'react-native';

import { palette, radius, spacing } from '../theme';

interface ChoiceProps {
  title: string;
  subtitle?: string;
  selected: boolean;
  badge?: string | number;
  disabled?: boolean;
  onPress(): void;
}

export function Choice({
  title,
  subtitle,
  selected,
  badge,
  disabled = false,
  onPress,
}: ChoiceProps) {
  return (
    <Pressable
      accessibilityRole="radio"
      accessibilityLabel={title}
      accessibilityHint={subtitle}
      accessibilityState={{ selected, disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.choice,
        selected && styles.selected,
        disabled && styles.disabled,
        pressed && !disabled && styles.pressed,
      ]}>
      {badge !== undefined ? (
        <View style={[styles.badge, selected && styles.selectedBadge]}>
          <Text style={[styles.badgeText, selected && styles.selectedBadgeText]}>{badge}</Text>
        </View>
      ) : null}
      <View style={styles.copy}>
        <Text style={styles.title}>{title}</Text>
        {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
      </View>
      <View style={[styles.radio, selected && styles.selectedRadio]} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  choice: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    minHeight: 52,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.sm,
    backgroundColor: palette.surface,
  },
  selected: { borderColor: palette.primary, backgroundColor: palette.primarySoft },
  disabled: { opacity: 0.45 },
  pressed: { opacity: 0.75 },
  badge: {
    width: 24,
    height: 24,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.sm,
    backgroundColor: palette.surfaceStrong,
  },
  selectedBadge: { backgroundColor: palette.primary },
  badgeText: { color: palette.inkMuted, fontWeight: '700', fontSize: 12 },
  selectedBadgeText: { color: palette.white },
  copy: { flex: 1, gap: 2 },
  title: { color: palette.ink, fontWeight: '700', fontSize: 14 },
  subtitle: { color: palette.inkMuted, fontSize: 12, lineHeight: 16 },
  radio: {
    width: 18,
    height: 18,
    borderRadius: 9,
    borderWidth: 1.5,
    borderColor: palette.line,
  },
  selectedRadio: {
    borderWidth: 5,
    borderColor: palette.primary,
    backgroundColor: palette.white,
  },
});
