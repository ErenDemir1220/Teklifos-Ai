import { StyleProp, ViewStyle } from 'react-native';

import { Button } from '../primitives/button';
import { Field } from '../primitives/field';
import { Notice } from '../primitives/notice';
import { FormSection } from '../layout/form-section';

export function VerificationPanel({
  label,
  message,
  code,
  hint,
  loading = false,
  disabled = false,
  onCodeChange,
  onConfirm,
  style,
}: {
  label: string;
  message: string;
  code: string;
  hint?: string;
  loading?: boolean;
  disabled?: boolean;
  onCodeChange(code: string): void;
  onConfirm(): void;
  style?: StyleProp<ViewStyle>;
}) {
  return (
    <FormSection style={style}>
      <Notice>{message}</Notice>
      <Field
        label={label}
        value={code}
        onChangeText={onCodeChange}
        editable={!disabled}
        accessibilityState={{ disabled }}
        autoCapitalize="none"
        placeholder="Kod"
        hint={hint}
      />
      <Button
        title="Kodu doğrula"
        onPress={onConfirm}
        loading={loading}
        disabled={disabled || code.trim().length < 6}
      />
    </FormSection>
  );
}
