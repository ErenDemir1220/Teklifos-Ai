import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '@/api/client';
import type {
  ServiceRequest,
  ServiceRequestStatus,
  StatusHistory,
  WorkOrder,
} from '@/api/types';
import {
  ActionRow,
  Button,
  Card,
  EmptyState,
  Field,
  Notice,
  SectionTitle,
  StatusBadge,
} from '@/ui/components';
import QRCode from 'react-native-qrcode-svg';
import { palette, radius, spacing } from '@/ui/theme';

import {
  buildWorkOrderUpdate,
  formatIstanbulDateTime,
  requestStatusLabels,
  workOrderCanComplete,
  notificationOutcomeMessage,
} from './service-workflow';

export function ServiceWorkOrdersView({
  token,
  workspaceId,
  requests,
  canEdit,
  initialSelectedRequestId,
  onInitialSelectionConsumed,
  onRequestUpdated,
}: {
  token: string;
  workspaceId: string;
  requests: ServiceRequest[];
  canEdit: boolean;
  initialSelectedRequestId?: string;
  onInitialSelectionConsumed?: () => void;
  onRequestUpdated(request: ServiceRequest): void;
}) {
  const [orders, setOrders] = useState<WorkOrder[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [history, setHistory] = useState<StatusHistory[]>([]);
  const [actualPrice, setActualPrice] = useState('');
  const [actualDuration, setActualDuration] = useState('');
  const [notes, setNotes] = useState('');
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const requestsById = useMemo(
    () => new Map(requests.map((item) => [item.id, item])),
    [requests],
  );
  const selected = orders.find((item) => item.id === selectedId) ?? null;

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setOrders(await api.workOrders(token, workspaceId));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'İş emirleri alınamadı.');
    } finally {
      setLoading(false);
    }
  }, [token, workspaceId]);

  useEffect(() => {
    let cancelled = false;
    void Promise.resolve().then(() => {
      if (!cancelled) return load();
      return undefined;
    });
    return () => {
      cancelled = true;
    };
  }, [load]);

  const autoOpenedRef = useRef(false);

  useEffect(() => {
    if (autoOpenedRef.current || !initialSelectedRequestId || loading || orders.length === 0) return;
    const targetOrder = orders.find((o) => o.service_request_id === initialSelectedRequestId);
    if (targetOrder) {
      autoOpenedRef.current = true;
      void openOrder(targetOrder);
      onInitialSelectionConsumed?.();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialSelectedRequestId, orders, loading, onInitialSelectionConsumed]);

  async function openOrder(order: WorkOrder) {
    setSelectedId(order.id);
    setActualPrice(order.actual_price === null ? '' : String(order.actual_price));
    setActualDuration(
      order.actual_duration_minutes === null ? '' : String(order.actual_duration_minutes),
    );
    setNotes(order.notes ?? '');
    setError(null);
    try {
      setHistory(await api.statusHistory(token, workspaceId, order.service_request_id));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Durum geçmişi alınamadı.');
    }
  }

  function replaceOrder(order: WorkOrder) {
    setOrders((current) => current.map((item) => (item.id === order.id ? order : item)));
    setActualPrice(order.actual_price === null ? '' : String(order.actual_price));
    setActualDuration(
      order.actual_duration_minutes === null ? '' : String(order.actual_duration_minutes),
    );
    setNotes(order.notes ?? '');
  }

  async function saveActuals() {
    if (!selected || !canEdit || working) return;
    setWorking(true);
    setError(null);
    setSuccess(null);
    try {
      const updated = await api.updateWorkOrder(
        token,
        workspaceId,
        selected.id,
        buildWorkOrderUpdate(actualPrice, actualDuration, notes),
      );
      replaceOrder(updated);
      setSuccess('İş emri gerçekleşen değerleri kaydedildi.');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'İş emri kaydedilemedi.');
    } finally {
      setWorking(false);
    }
  }

  async function changeStatus(status: ServiceRequestStatus) {
    if (!selected || !canEdit || working) return;
    setWorking(true);
    setError(null);
    setSuccess(null);
    try {
      const request = await api.updateServiceRequestStatus(
        token,
        workspaceId,
        selected.service_request_id,
        status,
      );
      onRequestUpdated(request.service_request);
      const [nextOrders, nextHistory] = await Promise.all([
        api.workOrders(token, workspaceId),
        api.statusHistory(token, workspaceId, selected.service_request_id),
      ]);
      setOrders(nextOrders);
      setHistory(nextHistory);
      setSuccess(notificationOutcomeMessage(request.notification_outcome));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Durum güncellenemedi.');
    } finally {
      setWorking(false);
    }
  }

  return (
    <View style={styles.page}>
      <Card>
        <View style={styles.headingRow}>
          <SectionTitle
            eyebrow="İŞ EMİRLERİ"
            title="Aktif servis işleri"
            description="Randevu oluşturulduğunda iş emri otomatik açılır ve tüm durum değişiklikleri kayda alınır."
          />
          <Button title={loading ? 'Yenileniyor…' : 'Yenile'} onPress={() => void load()} disabled={loading} variant="ghost" compact />
        </View>
        {error ? <Notice kind="danger">{error}</Notice> : null}
        {success ? <Notice kind="success">{success}</Notice> : null}
        {!loading && orders.length === 0 ? (
          <EmptyState message="Henüz oluşturulmuş bir iş emri bulunmuyor." />
        ) : null}
        <View style={styles.list}>
          {orders.map((order) => {
            const request = requestsById.get(order.service_request_id);
            return (
              <View key={order.id} style={styles.row}>
                <View style={styles.copy}>
                  <Text style={styles.title}>{request?.tracking_code ?? 'Servis işi'}</Text>
                  <Text style={styles.detail}>
                    {order.assigned_user_name} · {order.priority === 'urgent' ? 'Acil' : 'Normal'} öncelik
                  </Text>
                </View>
                <View style={styles.actions}>
                  <StatusBadge tone={order.status === 'COMPLETED' ? 'success' : 'info'}>
                    {requestStatusLabels[order.status]}
                  </StatusBadge>
                  <Button title="Detayı aç" onPress={() => void openOrder(order)} variant="secondary" compact />
                </View>
              </View>
            );
          })}
        </View>
      </Card>

      {selected ? (
        <Card>
          <View style={styles.headingRow}>
            <SectionTitle
              eyebrow="İŞ EMRİ DETAYI"
              title={requestsById.get(selected.service_request_id)?.tracking_code ?? selected.id}
              description={`Atanan çalışan: ${selected.assigned_user_name}`}
            />
            <Button title="Detayı kapat" onPress={() => setSelectedId(null)} variant="ghost" compact />
          </View>
          <View style={styles.formGrid}>
            <Field label="Gerçekleşen fiyat (TL)" value={actualPrice} onChangeText={setActualPrice} keyboardType="decimal-pad" editable={canEdit && !working} />
            <Field label="Gerçekleşen süre (dakika)" value={actualDuration} onChangeText={setActualDuration} keyboardType="number-pad" editable={canEdit && !working} />
          </View>
          <Field label="Servis notları" value={notes} onChangeText={setNotes} multiline editable={canEdit && !working} />
          
          <View style={styles.qrContainer}>
            <Text style={styles.groupTitle}>Servis Kaydına Hızlı Erişim</Text>
            {requestsById.get(selected.service_request_id)?.public_token ? (
              <QRCode
                value={`esnafos://resolve/${requestsById.get(selected.service_request_id)!.public_token}`}
                size={120}
              />
            ) : null}
            <Text style={styles.trackingCodeText}>
              {requestsById.get(selected.service_request_id)?.tracking_code}
            </Text>
            <Text style={styles.detail}>
              Yetkili personel bu kodu uygulama üzerinden tarayarak servis kaydını açabilir.
            </Text>
          </View>

          <ActionRow>
            <Button title="İş emrini kaydet" onPress={() => void saveActuals()} disabled={!canEdit || working} />
            {selected.status === 'APPOINTMENT_SCHEDULED' ? (
              <Button title="İşe başla" onPress={() => void changeStatus('IN_PROGRESS')} disabled={!canEdit || working} variant="secondary" />
            ) : null}
            {selected.status === 'IN_PROGRESS' ? (
              <Button title="Parça bekleniyor" onPress={() => void changeStatus('WAITING_FOR_PART')} disabled={!canEdit || working} variant="ghost" />
            ) : null}
            {selected.status === 'WAITING_FOR_PART' ? (
              <Button title="İşe devam et" onPress={() => void changeStatus('IN_PROGRESS')} disabled={!canEdit || working} variant="secondary" />
            ) : null}
            {selected.status === 'IN_PROGRESS' ? (
              <Button title="İşi tamamla" onPress={() => void changeStatus('COMPLETED')} disabled={!canEdit || working || !workOrderCanComplete(selected)} />
            ) : null}
          </ActionRow>
          {selected.status === 'IN_PROGRESS' && !workOrderCanComplete(selected) ? (
            <Notice>İşi tamamlamadan önce gerçekleşen fiyat ve süreyi kaydet.</Notice>
          ) : null}
          {!canEdit ? <Notice>Görüntüleyici rolü iş emrini değiştiremez.</Notice> : null}

          <SectionTitle eyebrow="DURUM GEÇMİŞİ" title="Değişiklik kayıtları" />
          <View style={styles.history}>
            {history.map((item) => (
              <View key={item.id} style={styles.historyRow}>
                <Text style={styles.historyTitle}>{requestStatusLabels[item.new_status]}</Text>
                <Text style={styles.detail}>{formatIstanbulDateTime(item.created_at)}</Text>
                {item.note ? <Text style={styles.detail}>{item.note}</Text> : null}
              </View>
            ))}
          </View>
        </Card>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  page: { gap: spacing.xl },
  headingRow: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: spacing.lg },
  list: { gap: spacing.md },
  row: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: spacing.md, padding: spacing.lg, borderWidth: 1, borderColor: palette.line, borderRadius: radius.md, backgroundColor: palette.surface },
  copy: { flex: 1, minWidth: 220, gap: spacing.xs },
  actions: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm },
  title: { color: palette.ink, fontSize: 15, fontWeight: '900' },
  detail: { color: palette.inkMuted, fontSize: 13, lineHeight: 18 },
  formGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg },
  history: { gap: spacing.sm },
  historyRow: { gap: spacing.xs, padding: spacing.md, borderLeftWidth: 3, borderLeftColor: palette.primary, backgroundColor: palette.surface },
  historyTitle: { color: palette.ink, fontSize: 13, fontWeight: '900' },
  qrContainer: { padding: spacing.md, borderWidth: 1, borderColor: palette.line, borderRadius: radius.md, backgroundColor: palette.surface, gap: spacing.sm, alignItems: 'center' },
  groupTitle: { color: palette.ink, fontSize: 15, fontWeight: '900' },
  trackingCodeText: { color: palette.ink, fontSize: 14, fontWeight: '700', letterSpacing: 1.2, marginTop: spacing.xs },
});
