import { StyleSheet, Text, View } from 'react-native';
import { router } from 'expo-router';

import type {
  Customer,
  DashboardSummary,
  DashboardToday,
  ServiceRequest,
} from '@/api/types';
import {
  Button,
  Card,
  EmptyState,
  Metric,
  MetricGrid,
  Notice,
  SectionTitle,
  StatusBadge,
  ActionRow,
} from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';

import { faultCategoryLabel } from './service-request-form';
import { requestStatusLabels } from './service-workflow';

function shortDate(value: string): string {
  return new Intl.DateTimeFormat('tr-TR', { dateStyle: 'medium', timeStyle: 'short' }).format(
    new Date(value),
  );
}

function currency(value: number | string): string {
  return new Intl.NumberFormat('tr-TR', {
    style: 'currency',
    currency: 'TRY',
    maximumFractionDigits: 2,
  }).format(Number(value));
}

export function ServiceDashboard({
  customers,
  requests,
  summary,
  today,
  loading,
  onRetry,
  onNewRequest,
  onOpenMedia,
  onOpenQuotation,
}: {
  customers: Customer[];
  requests: ServiceRequest[];
  summary: DashboardSummary | null;
  today: DashboardToday | null;
  loading: boolean;
  onRetry(): void;
  onNewRequest(): void;
  onOpenMedia(request: ServiceRequest): void;
  onOpenQuotation(request: ServiceRequest): void;
}) {
  const customersById = new Map(customers.map((customer) => [customer.id, customer]));
  const revenueLabel = summary?.revenue_kind === 'actual'
    ? 'BUGÜN GERÇEKLEŞEN GELİR'
    : summary?.revenue_kind === 'estimated'
      ? 'BUGÜN TAHMİNİ GELİR'
      : 'BUGÜN GELİR';

  return (
    <Card>
      <View style={styles.titleRow}>
        <SectionTitle
          eyebrow="DASHBOARD"
          title="Servis merkezinin güncel görünümü"
          description="Talep, randevu, iş emri ve gelir göstergeleri doğrudan bu işletmenin güncel kayıtlarından hesaplanır."
        />
        <ActionRow>
          <Button title="QR Tara" onPress={() => router.push('/scan' as any)} disabled={loading} variant="secondary" />
          <Button title="Yeni Talep Oluştur" onPress={onNewRequest} disabled={loading} />
        </ActionRow>
      </View>

      {summary === null ? (
        <View style={styles.loadState}>
          <Notice kind={loading ? 'info' : 'danger'}>
            {loading
              ? 'Dashboard verileri yükleniyor.'
              : 'Dashboard verileri alınamadı. Bağlantıyı kontrol edip yeniden deneyebilirsin.'}
          </Notice>
          {!loading ? <Button title="Yeniden Dene" onPress={onRetry} variant="secondary" /> : null}
        </View>
      ) : requests.length === 0 && summary.today_appointments === 0 ? (
        <EmptyState
          message="Henüz müşteri veya servis talebi bulunmuyor. İlk gerçek kaydı oluşturarak başlayabilirsin."
          actionTitle="İlk talebi oluştur"
          onAction={onNewRequest}
        />
      ) : (
        <>
          <MetricGrid>
            <Metric label="BUGÜNKÜ RANDEVU" value={summary.today_appointments} />
            <Metric label="BEKLEYEN TALEP" value={summary.pending_requests} accent />
            <Metric label="TEKLİF GÖNDERİLDİ" value={summary.quotations_sent} />
            <Metric label="DEVAM EDEN İŞ" value={summary.in_progress_jobs} />
            <Metric label="TAMAMLANAN İŞ" value={summary.completed_jobs} />
            <Metric label={revenueLabel} value={currency(summary.revenue_amount)} accent />
          </MetricGrid>

          <View style={styles.list}>
            <Text style={styles.listTitle}>Yaklaşan randevular</Text>
            {today?.upcoming_appointments.length ? (
              today.upcoming_appointments.map((appointment) => (
                <View key={appointment.id} style={styles.requestRow}>
                  <View style={styles.requestCopy}>
                    <Text style={styles.requestTitle}>
                      {appointment.customer_name} · {appointment.device_name}
                    </Text>
                    <Text style={styles.requestDetail}>
                      {shortDate(appointment.starts_at)} · {appointment.assigned_user_name} ·{' '}
                      {appointment.tracking_code}
                    </Text>
                  </View>
                  <StatusBadge tone="info">PLANLANDI</StatusBadge>
                </View>
              ))
            ) : (
              <Notice>Yaklaşan randevu bulunmuyor.</Notice>
            )}
          </View>

          <View style={styles.list}>
            <Text style={styles.listTitle}>Son servis talepleri</Text>
            {requests.slice(0, 5).map((request) => (
              <View key={request.id} style={styles.requestRow}>
                <View style={styles.requestCopy}>
                  <Text style={styles.requestTitle}>
                    {customersById.get(request.customer_id)?.full_name ?? 'Müşteri'} ·{' '}
                    {[request.brand, request.model].filter(Boolean).join(' ') || request.device_type}
                  </Text>
                  <Text style={styles.requestDetail}>
                    {faultCategoryLabel(request.fault_category)} · {request.tracking_code} ·{' '}
                    {shortDate(request.created_at)}
                  </Text>
                </View>
                <View style={styles.requestActions}>
                  {request.urgent_requested ? <StatusBadge tone="warning">ACİL</StatusBadge> : null}
                  <StatusBadge tone={request.status === 'COMPLETED' ? 'success' : request.status === 'REJECTED' || request.status === 'CANCELLED' ? 'danger' : 'info'}>
                    {requestStatusLabels[request.status]}
                  </StatusBadge>
                  <Button
                    title="Analiz ve teklif"
                    onPress={() => onOpenQuotation(request)}
                    disabled={loading}
                    variant="secondary"
                    compact
                  />
                  <Button
                    title="Fotoğraf ve kalite"
                    onPress={() => onOpenMedia(request)}
                    disabled={loading}
                    variant="ghost"
                    compact
                  />
                </View>
              </View>
            ))}
          </View>
        </>
      )}

      {summary?.revenue_kind === 'estimated' ? (
        <Notice kind="info">
          Gelir değeri bugünkü planlı randevuların son tekliflerinden hesaplanan tahmindir;
          tamamlanan iş kaydı oluştuğunda gerçekleşen gelir gösterilir.
        </Notice>
      ) : (
        <Notice>
          Dashboard yalnızca kaydedilmiş operasyon verilerini gösterir; sahte sayaç kullanılmaz.
        </Notice>
      )}
    </Card>
  );
}

const styles = StyleSheet.create({
  titleRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: spacing.lg,
  },
  list: { gap: spacing.md },
  loadState: { alignItems: 'flex-start', gap: spacing.md },
  listTitle: { color: palette.ink, fontSize: 16, fontWeight: '900' },
  requestRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.md,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.md,
    backgroundColor: palette.surface,
  },
  requestCopy: { flex: 1, minWidth: 0, gap: spacing.xs },
  requestActions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: spacing.sm,
  },
  requestTitle: { color: palette.ink, fontSize: 14, fontWeight: '900' },
  requestDetail: { color: palette.inkMuted, fontSize: 12, lineHeight: 17 },
});
