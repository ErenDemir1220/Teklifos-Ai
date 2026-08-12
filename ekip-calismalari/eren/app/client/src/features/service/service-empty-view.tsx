import { Card, EmptyState, SectionTitle } from '@/ui/components';

export function ServiceEmptyView({
  eyebrow,
  title,
  description,
  message,
  actionTitle,
  onAction,
}: {
  eyebrow: string;
  title: string;
  description: string;
  message: string;
  actionTitle?: string;
  onAction?(): void;
}) {
  return (
    <Card>
      <SectionTitle eyebrow={eyebrow} title={title} description={description} />
      <EmptyState message={message} actionTitle={actionTitle} onAction={onAction} />
    </Card>
  );
}
