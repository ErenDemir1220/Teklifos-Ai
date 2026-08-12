import * as Clipboard from 'expo-clipboard';
import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '@/api/client';
import type { Estimation, Quotation, ServiceRequest } from '@/api/types';
import {
  ActionRow,
  Button,
  Card,
  Field,
  Metric,
  MetricGrid,
  Notice,
  SectionTitle,
  StatusBadge,
} from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';

import {
  buildQuotationUpdate,
  editableNumber,
  formatDurationRange,
  formatMoneyRange,
} from './service-quotation';
import { ServiceSchedulingPanel } from './service-scheduling-panel';
import { requestStatusLabels, notificationOutcomeMessage } from './service-workflow';

const matchLabels = {
  model: 'Model eşleşmesi',
  brand: 'Marka eşleşmesi',
  device: 'Cihaz türü eşleşmesi',
  fault: 'Arıza eşleşmesi',
  none: 'Katalog eşleşmesi yok',
} as const;

function latestFirst<T extends { created_at: string }>(items: T[]): T[] {
  return [...items].sort((left, right) => right.created_at.localeCompare(left.created_at));
}

function quoteTone(level: Estimation['safety_level']): 'success' | 'warning' | 'danger' {
  if (level === 'low') return 'success';
  if (level === 'medium') return 'warning';
  return 'danger';
}

export function ServiceEstimateQuoteView({
  token,
  actorId,
  workspaceId,
  request,
  canEdit,
  onBack,
  onRequestUpdated,
}: {
  token: string;
  actorId: string;
  workspaceId: string;
  request: ServiceRequest;
  canEdit: boolean;
  onBack(): void;
  onRequestUpdated(request: ServiceRequest): void;
}) {
  const [estimations, setEstimations] = useState<Estimation[]>([]);
  const [quotations, setQuotations] = useState<Quotation[]>([]);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [price, setPrice] = useState('');
  const [duration, setDuration] = useState('');
  const [message, setMessage] = useState('');

  const estimation = latestFirst(estimations)[0] ?? null;
  const quotation = latestFirst(quotations)[0] ?? null;

  async function syncRequest() {
    const updated = await api.serviceRequest(token, workspaceId, request.id);
    onRequestUpdated(updated);
    return updated;
  }

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [nextEstimations, nextQuotations] = await Promise.all([
        api.estimations(token, workspaceId, request.id),
        api.quotations(token, workspaceId, request.id),
      ]);
      setEstimations(nextEstimations);
      setQuotations(nextQuotations);
      const currentQuotation = latestFirst(nextQuotations)[0];
      if (currentQuotation) {
        setPrice(editableNumber(currentQuotation.quoted_price));
        setDuration(editableNumber(currentQuotation.quoted_duration_minutes));
        setMessage(currentQuotation.message);
      }
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Analiz ve teklifler alınamadı.');
    } finally {
      setLoading(false);
    }
  }, [request.id, token, workspaceId]);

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

  async function runAnalysis() {
    if (!canEdit || working) return;
    setWorking(true);
    setError(null);
    setSuccess(null);
    try {
      const result = await api.analyzeServiceRequest(token, actorId, workspaceId, request.id);
      setEstimations((current) => [result, ...current.filter((item) => item.id !== result.id)]);
      await syncRequest();
      setSuccess('Kural tabanlı analiz tamamlandı. Sonuç kayıt altına alındı.');
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Talep analiz edilemedi.');
    } finally {
      setWorking(false);
    }
  }

  async function createQuote() {
    if (!canEdit || !estimation || working) return;
    setWorking(true);
    setError(null);
    setSuccess(null);
    try {
      const result = await api.createQuotation(
        token,
        actorId,
        workspaceId,
        request.id,
        estimation.id,
      );
      setQuotations((current) => [result, ...current.filter((item) => item.id !== result.id)]);
      setPrice(editableNumber(result.quoted_price));
      setDuration(editableNumber(result.quoted_duration_minutes));
      setMessage(result.message);
      await syncRequest();
      setSuccess('Düzenlenebilir teklif taslağı oluşturuldu.');
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Teklif oluşturulamadı.');
    } finally {
      setWorking(false);
    }
  }

  async function saveQuote() {
    if (!canEdit || !quotation || working) return;
    setWorking(true);
    setError(null);
    setSuccess(null);
    try {
      const payload = buildQuotationUpdate(price, duration, message);
      const result = await api.updateQuotation(token, workspaceId, quotation.id, payload);
      setQuotations((current) => [result, ...current.filter((item) => item.id !== result.id)]);
      setPrice(editableNumber(result.quoted_price));
      setDuration(editableNumber(result.quoted_duration_minutes));
      setMessage(result.message);
      setSuccess('Teklif düzenlemeleri kaydedildi. Analiz sonucu değiştirilmedi.');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Teklif kaydedilemedi.');
    } finally {
      setWorking(false);
    }
  }

  async function copyQuote() {
    if (!quotation) return;
    try {
      await Clipboard.setStringAsync(quotation.message);
      setSuccess('Teklif mesajı panoya kopyalandı.');
      setError(null);
    } catch {
      setError('Teklif panoya kopyalanamadı. Metni seçerek manuel kopyalayabilirsin.');
    }
  }

  async function changeRequestStatus(
    status: 'WAITING_CUSTOMER_APPROVAL' | 'APPROVED' | 'REJECTED',
  ) {
    if (!canEdit || working) return;
    setWorking(true);
    setError(null);
    setSuccess(null);
    try {
      const updated = await api.updateServiceRequestStatus(
        token,
        workspaceId,
        request.id,
        status,
      );
      onRequestUpdated(updated.service_request);
      await load();
      setSuccess(notificationOutcomeMessage(updated.notification_outcome));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Talep durumu güncellenemedi.');
    } finally {
      setWorking(false);
    }
  }

  return (
    <View style={styles.stack}>
      <Card>
        <View style={styles.headingRow}>
          <SectionTitle
            eyebrow="ANALİZ VE TEKLİF"
            title={`${request.brand ?? request.device_type} ${request.model ?? ''}`.trim()}
            description={`${request.tracking_code} numaralı servis talebi için açıklanabilir kural sonucu ve düzenlenebilir müşteri teklifi.`}
          />
          <View style={styles.headingActions}>
            <StatusBadge tone="info">{requestStatusLabels[request.status]}</StatusBadge>
            <Button title="Taleplere dön" onPress={onBack} variant="ghost" compact />
          </View>
        </View>
        {error ? <Notice kind="danger">{error}</Notice> : null}
        {success ? <Notice kind="success">{success}</Notice> : null}
        {loading ? <Notice>Analiz geçmişi yükleniyor…</Notice> : null}
        {!loading && !estimation ? (
          <Notice>Henüz analiz yok. Sistem katalog ve servis talebi verilerinden kural tabanlı sonuç üretecek.</Notice>
        ) : null}
        <ActionRow>
          <Button
            title={working ? 'İşleniyor…' : estimation ? 'Yeniden analiz et' : 'Talebi analiz et'}
            onPress={() => void runAnalysis()}
            disabled={!canEdit || loading || working}
          />
        </ActionRow>
        {!canEdit ? <Notice>Görüntüleyici rolü analiz veya teklif değişikliği yapamaz.</Notice> : null}
      </Card>

      {estimation ? (
        <Card>
          <View style={styles.headingRow}>
            <SectionTitle
              eyebrow="SON ANALİZ"
              title="Fiyat, süre ve güvenlik değerlendirmesi"
              description={matchLabels[estimation.catalog_match_level]}
            />
            <StatusBadge tone={quoteTone(estimation.safety_level)}>
              {estimation.safety_level.toUpperCase()} RİSK
            </StatusBadge>
          </View>
          <MetricGrid>
            <Metric label="FİYAT ARALIĞI" value={formatMoneyRange(estimation.minimum_price, estimation.maximum_price)} accent />
            <Metric label="SÜRE" value={formatDurationRange(estimation.minimum_duration_minutes, estimation.maximum_duration_minutes)} />
            <Metric label="GÜVEN" value={`%${estimation.confidence_score}`} />
            <Metric label="ZORLUK" value={`%${estimation.difficulty_score}`} />
            <Metric label="ACİLİYET" value={`%${estimation.urgency_score}`} />
            <Metric label="GÜVENLİK" value={`%${estimation.safety_score}`} />
          </MetricGrid>
          {estimation.requires_manual_review ? (
            <Notice>Bu sonuç servis çalışanının manuel incelemesini gerektiriyor.</Notice>
          ) : null}
          <View style={styles.explanationGrid}>
            <View style={styles.explanationCard}>
              <Text style={styles.explanationTitle}>Neden bu sonuç?</Text>
              {estimation.reasons.map((reason) => <Text key={reason} style={styles.explanationText}>• {reason}</Text>)}
            </View>
            <View style={styles.explanationCard}>
              <Text style={styles.explanationTitle}>Uyarılar</Text>
              {estimation.warnings.length === 0
                ? <Text style={styles.explanationText}>Ek uyarı bulunmuyor.</Text>
                : estimation.warnings.map((warning) => <Text key={warning} style={styles.explanationText}>• {warning}</Text>)}
            </View>
          </View>
          {!quotation || quotation.estimation_id !== estimation.id ? (
            <Button
              title="Bu analizden teklif hazırla"
              onPress={() => void createQuote()}
              disabled={!canEdit || working}
            />
          ) : null}
        </Card>
      ) : null}

      {quotation ? (
        <Card>
          <View style={styles.headingRow}>
            <SectionTitle
              eyebrow="TEKLİF TASLAĞI"
              title={quotation.quotation_number}
              description="Fiyat, süre ve müşteri mesajını değiştirebilirsin; kaynak analiz kaydı değişmez."
            />
            <StatusBadge tone="info">{quotation.status.toUpperCase()}</StatusBadge>
          </View>
          {estimation && quotation.estimation_id !== estimation.id ? (
            <Notice>Bu taslak önceki analize bağlıdır. Düzenlemelerin korunuyor; istersen son analizden yeni teklif oluşturabilirsin.</Notice>
          ) : null}
          <View style={styles.formGrid}>
            <Field
              label="Teklif fiyatı (TL)"
              value={price}
              onChangeText={setPrice}
              keyboardType="decimal-pad"
              editable={canEdit && !working}
              hint="Boş bırakırsan müşteriye kesin fiyat gösterilmez."
            />
            <Field
              label="Tahmini süre (dakika)"
              value={duration}
              onChangeText={setDuration}
              keyboardType="number-pad"
              editable={canEdit && !working}
            />
          </View>
          <Field
            label="Müşteriye gönderilecek mesaj"
            value={message}
            onChangeText={setMessage}
            multiline
            editable={canEdit && !working}
          />
          <ActionRow>
            <Button title="Değişiklikleri kaydet" onPress={() => void saveQuote()} disabled={!canEdit || working} />
            <Button title="Mesajı panoya kopyala" onPress={() => void copyQuote()} variant="ghost" />
          </ActionRow>
          {request.status === 'QUOTATION_CREATED' ? (
            <ActionRow>
              <Button
                title="Teklif müşteriye iletildi"
                onPress={() => void changeRequestStatus('WAITING_CUSTOMER_APPROVAL')}
                disabled={!canEdit || working}
                variant="secondary"
              />
              <Button
                title="Müşteri onayladı"
                onPress={() => void changeRequestStatus('APPROVED')}
                disabled={!canEdit || working}
              />
              <Button
                title="Müşteri reddetti"
                onPress={() => void changeRequestStatus('REJECTED')}
                disabled={!canEdit || working}
                variant="ghost"
              />
            </ActionRow>
          ) : null}
          {request.status === 'WAITING_CUSTOMER_APPROVAL' ? (
            <ActionRow>
              <Button
                title="Müşteri onayladı"
                onPress={() => void changeRequestStatus('APPROVED')}
                disabled={!canEdit || working}
              />
              <Button
                title="Müşteri reddetti"
                onPress={() => void changeRequestStatus('REJECTED')}
                disabled={!canEdit || working}
                variant="ghost"
              />
            </ActionRow>
          ) : null}
        </Card>
      ) : null}

      {request.status === 'APPROVED' ? (
        <Card>
          <ServiceSchedulingPanel
            token={token}
            workspaceId={workspaceId}
            requestId={request.id}
            canEdit={canEdit}
            onScheduled={() => {
              setSuccess('Randevu ve iş emri oluşturuldu.');
              void syncRequest();
            }}
          />
        </Card>
      ) : null}

      {request.status === 'APPOINTMENT_SCHEDULED' ? (
        <Notice kind="success">
          Randevu ve iş emri oluşturuldu. Ayrıntılar Randevular ve İş Emirleri menülerinde hazır.
        </Notice>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  stack: { gap: spacing.xl },
  headingRow: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: spacing.lg },
  headingActions: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm },
  formGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg },
  explanationGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg },
  explanationCard: { flex: 1, minWidth: 260, gap: spacing.sm, padding: spacing.lg, borderWidth: 1, borderColor: palette.line, borderRadius: radius.md, backgroundColor: palette.surface },
  explanationTitle: { color: palette.ink, fontSize: 14, fontWeight: '900' },
  explanationText: { color: palette.inkMuted, fontSize: 13, lineHeight: 19 },
});
