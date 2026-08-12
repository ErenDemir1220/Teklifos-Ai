import {
  Button,
  Card,
  Notice,
  PageShell,
  PublicHeader,
  SectionTitle,
} from '@/ui/components';

export function SessionRecoveryScreen({
  message,
  onRetry,
}: {
  message: string;
  onRetry(): void;
}) {
  return (
    <PageShell maxWidth={620}>
      <PublicHeader />
      <Card>
        <SectionTitle
          eyebrow="BAĞLANTI DURUMU"
          title="Kayıtlı oturum doğrulanamadı"
          description="Oturumun silinmedi. Sunucu bağlantısı geri geldiğinde güvenli biçimde yeniden kontrol edebilirsin."
        />
        <Notice kind="danger">{message}</Notice>
        <Button title="Oturumu yeniden kontrol et" onPress={onRetry} />
      </Card>
    </PageShell>
  );
}
