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
    ? 'BUGÜNKÜ GELİR'
    : summary?.revenue_kind === 'estimated'
      ? 'BUGÜNKÜ TAHMİNİ GELİR'
      : 'BUGÜNKÜ GELİR';

  return (
    <Card>
      <View style={styles.titleRow}>
        <SectionTitle
          eyebrow="DASHBOARD"
          title="Servis operasyonları"
          description="Talepleri, iş emirlerini ve günlük operasyon durumunu tek ekrandan takip edin."
        />
        <ActionRow gap="sm">
          <Button title="QR Tara" onPress={() => router.push('/scan' as any)} disabled={loading} variant="secondary" />
          <Button title="Yeni Talep" onPress={onNewRequest} disabled={loading} />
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
          message="Henüz kayıtlı servis talebi bulunmuyor. Yeni servis talebi oluşturarak başlayabilirsiniz."
          actionTitle="Yeni servis talebi oluştur"
          onAction={onNewRequest}
        />
      ) : (
        <>
          <MetricGrid>
            <Metric label="BEKLEYEN TALEPLER" value={summary.pending_requests} />
            <Metric label="DEVAM EDEN İŞLER" value={summary.in_progress_jobs} />
            <Metric label="TAMAMLANAN İŞLER" value={summary.completed_jobs} />
            <Metric label={revenueLabel} value={currency(summary.revenue_amount)} />
          </MetricGrid>

          <View style={styles.secondaryStatsRow}>
            <Text style={styles.secondaryStatItem}>
              Bugünkü randevu: <Text style={styles.secondaryStatBold}>{summary.today_appointments}</Text>
            </Text>
            <Text style={styles.secondaryStatDivider}>•</Text>
            <Text style={styles.secondaryStatItem}>
              Gönderilen teklif: <Text style={styles.secondaryStatBold}>{summary.quotations_sent}</Text>
            </Text>
          </View>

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
                  <StatusBadge tone="info">Planlandı</StatusBadge>
                </View>
              ))
            ) : (
              <View style={styles.emptyStateBox}>
                <Text style={styles.emptyStateText}>Yaklaşan randevu bulunmuyor.</Text>
              </View>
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
                  {request.urgent_requested ? <StatusBadge tone="warning">Acil</StatusBadge> : null}
                  <StatusBadge tone={request.status === 'COMPLETED' ? 'success' : request.status === 'REJECTED' || request.status === 'CANCELLED' ? 'danger' : 'info'}>
                    {requestStatusLabels[request.status]}
                  </StatusBadge>
                  <Button
                    title="Detay"
                    onPress={() => onOpenQuotation(request)}
                    disabled={loading}
                    variant="secondary"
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
          Gelir göstergesi bugünkü planlı randevuların onaylanmış teklif tutarlarından hesaplanan tahmindir;
          iş tamamlandığında kesinleşmiş ciroya dönüşür.
        </Notice>
      ) : null}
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
  secondaryStatsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    paddingHorizontal: spacing.sm,
    marginTop: -spacing.xs,
  },
  secondaryStatItem: {
    color: palette.inkMuted,
    fontSize: 13,
  },
  secondaryStatBold: {
    color: palette.ink,
    fontWeight: '700',
  },
  secondaryStatDivider: {
    color: palette.line,
    fontSize: 12,
  },
  list: { gap: spacing.md },
  loadState: { alignItems: 'flex-start', gap: spacing.md },
  listTitle: { color: palette.ink, fontSize: 15, fontWeight: '700' },
  requestRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.md,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.sm,
    backgroundColor: palette.surface,
  },
  requestCopy: { flex: 1, minWidth: 200, gap: 2 },
  requestActions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: spacing.sm,
  },
  requestTitle: { color: palette.ink, fontSize: 14, fontWeight: '700' },
  requestDetail: { color: palette.inkMuted, fontSize: 12, lineHeight: 16 },
  emptyStateBox: {
    paddingVertical: spacing.md,
    paddingHorizontal: spacing.lg,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.sm,
    backgroundColor: palette.surface,
  },
  emptyStateText: {
    color: palette.inkMuted,
    fontSize: 13,
  },
});
