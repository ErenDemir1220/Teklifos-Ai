import { StyleProp, StyleSheet, ViewStyle } from 'react-native';

import { spacing } from '../theme';
import { ActionRow } from '../layout/action-row';
import { Button } from './button';

interface SegmentedOption<Value extends string> {
  value: Value;
  label: string;
  disabled?: boolean;
}

export function SegmentedControl<Value extends string>({
  value,
  options,
  disabled = false,
  onChange,
  style,
}: {
  value: Value;
  options: readonly SegmentedOption<Value>[];
  disabled?: boolean;
  onChange(value: Value): void;
  style?: StyleProp<ViewStyle>;
}) {
  return (
    <ActionRow gap="sm" style={[styles.control, style]} accessibilityRole="tablist">
      {options.map((option) => {
        const selected = option.value === value;
        return (
          <Button
            key={option.value}
            title={option.label}
            onPress={() => onChange(option.value)}
            disabled={disabled || option.disabled}
            variant={selected ? 'primary' : 'ghost'}
            compact
            accessibilityRole="tab"
            accessibilityState={{ selected }}
          />
        );
      })}
    </ActionRow>
  );
}

const styles = StyleSheet.create({
  control: { gap: spacing.sm },
});
