import type { ReactNode } from 'react';

import { Button } from '../primitives/button';
import { Notice } from '../primitives/notice';
import { FormSection } from '../layout/form-section';

export function EmptyState({
  message,
  actionTitle,
  onAction,
}: {
  message: ReactNode;
  actionTitle?: string;
  onAction?(): void;
}) {
  return (
    <FormSection>
      <Notice>{message}</Notice>
      {actionTitle && onAction ? <Button title={actionTitle} onPress={onAction} /> : null}
    </FormSection>
  );
}
