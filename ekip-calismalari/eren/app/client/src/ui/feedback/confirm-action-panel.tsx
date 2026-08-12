import { StyleProp, ViewStyle } from 'react-native';

import { ActionRow } from '../layout/action-row';
import { Button, ButtonVariant } from '../primitives/button';
import { Notice } from '../primitives/notice';
import { FormSection } from '../layout/form-section';

export function ConfirmActionPanel({
  message,
  confirmTitle,
  cancelTitle = 'Vazgeç',
  onConfirm,
  onCancel,
  loading = false,
  disabled = false,
  confirmVariant = 'danger',
  compact = true,
  style,
}: {
  message: string;
  confirmTitle: string;
  cancelTitle?: string;
  onConfirm(): void;
  onCancel(): void;
  loading?: boolean;
  disabled?: boolean;
  confirmVariant?: ButtonVariant;
  compact?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  return (
    <FormSection style={style}>
      <Notice kind={confirmVariant === 'danger' ? 'danger' : 'info'}>{message}</Notice>
      <ActionRow>
        <Button
          title={confirmTitle}
          onPress={onConfirm}
          loading={loading}
          disabled={disabled}
          variant={confirmVariant}
          compact={compact}
        />
        <Button
          title={cancelTitle}
          onPress={onCancel}
          disabled={disabled}
          variant="ghost"
          compact={compact}
        />
      </ActionRow>
    </FormSection>
  );
}
