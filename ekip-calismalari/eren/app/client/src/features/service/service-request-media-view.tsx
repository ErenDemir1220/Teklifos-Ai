import { Image } from 'expo-image';
import * as ImagePicker from 'expo-image-picker';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Platform, StyleSheet, Text, View } from 'react-native';

import { API_URL, api, ApiError } from '@/api/client';
import type { AnalysisMode, ImageAssessment, RequestImage, ServiceRequest } from '@/api/types';
import {
  ActionRow,
  Button,
  Card,
  Choice,
  ConfirmActionPanel,
  Metric,
  MetricGrid,
  Notice,
  SectionTitle,
  StatusBadge,
} from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';
import { imageUploadBody } from '@/utils/image-upload';

import { validateImageCandidate } from '../campaign/image-validation';
import { faultCategoryLabel } from './service-request-form';

type BusyOperation = 'loading' | 'uploading' | 'removing' | 'assessing' | null;

export function ServiceRequestMediaView({
  token,
  workspaceId,
  request,
  canEdit,
  onBack,
}: {
  token: string;
  workspaceId: string;
  request: ServiceRequest;
  canEdit: boolean;
  onBack(): void;
}) {
  const [images, setImages] = useState<RequestImage[]>([]);
  const [assessments, setAssessments] = useState<ImageAssessment[]>([]);
  const [selectedAsset, setSelectedAsset] = useState<ImagePicker.ImagePickerAsset | null>(null);
  const [analysisMode, setAnalysisMode] = useState<AnalysisMode>('fast');
  const [busy, setBusy] = useState<BusyOperation>('loading');
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [confirmRemove, setConfirmRemove] = useState(false);
  const generation = useRef(0);
  const currentImage = useMemo(
    () => images.find((image) => image.is_current) ?? null,
    [images],
  );
  const latestAssessment = useMemo(
    () =>
      currentImage
        ? (assessments.find(
            (assessment) => assessment.request_image_id === currentImage.id,
          ) ?? null)
        : null,
    [assessments, currentImage],
  );

  const reload = useCallback(async () => {
    const currentGeneration = ++generation.current;
    setBusy('loading');
    setError(null);
    try {
      const [nextImages, nextAssessments] = await Promise.all([
        api.requestImages(token, workspaceId, request.id),
        api.imageAssessments(token, workspaceId, request.id),
      ]);
      if (currentGeneration !== generation.current) return;
      setImages(nextImages);
      setAssessments(nextAssessments);
    } catch (reason) {
      if (currentGeneration === generation.current) {
        setError(reason instanceof ApiError ? reason.message : 'Fotoğraf bilgileri alınamadı.');
      }
    } finally {
      if (currentGeneration === generation.current) setBusy(null);
    }
  }, [request.id, token, workspaceId]);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      await Promise.resolve();
      if (!cancelled) await reload();
    })();
    return () => {
      cancelled = true;
      generation.current += 1;
    };
  }, [reload]);

  function acceptAsset(asset: ImagePicker.ImagePickerAsset) {
    const validationError = validateImageCandidate(asset, {
      minWidth: 640,
      minHeight: 480,
      subjectLabel: 'Talep fotoğrafı',
    });
    if (validationError) {
      setError(validationError);
      return;
    }
    setError(null);
    setSuccess(null);
    setSelectedAsset(asset);
  }

  async function chooseImage(source: 'library' | 'camera') {
    if (busy) return;
    setError(null);
    try {
      if (source === 'camera' && Platform.OS !== 'web') {
        const permission = await ImagePicker.requestCameraPermissionsAsync();
        if (!permission.granted) {
          setError('Fotoğraf çekmek için kamera izni vermelisin.');
          return;
        }
      }
      const result = source === 'camera'
        ? await ImagePicker.launchCameraAsync({
            mediaTypes: ['images'],
            allowsEditing: true,
            quality: 0.9,
          })
        : await ImagePicker.launchImageLibraryAsync({
            mediaTypes: ['images'],
            allowsEditing: true,
            quality: 0.9,
            selectionLimit: 1,
          });
      if (!result.canceled && result.assets[0]) acceptAsset(result.assets[0]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Fotoğraf seçici açılamadı.');
    }
  }

  async function uploadSelected() {
    if (!selectedAsset || busy) return;
    setBusy('uploading');
    setError(null);
    setSuccess(null);
    try {
      await api.uploadRequestImage(
        token,
        workspaceId,
        request.id,
        imageUploadBody(selectedAsset, 'talep-fotografi'),
      );
      setSelectedAsset(null);
      setSuccess('Talep fotoğrafı güvenli biçimde yüklendi.');
      await reload();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Fotoğraf yüklenemedi.');
      setBusy(null);
    }
  }

  async function removeCurrent() {
    if (!currentImage || busy) return;
    setBusy('removing');
    setError(null);
    try {
      await api.removeCurrentRequestImage(token, workspaceId, request.id);
      setConfirmRemove(false);
      setSuccess('Fotoğraf kaldırıldı. İstersen yeni bir fotoğraf yükleyebilirsin.');
      await reload();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Fotoğraf kaldırılamadı.');
      setBusy(null);
    }
  }

  async function assessCurrent() {
    if (!currentImage || busy) return;
    setBusy('assessing');
    setError(null);
    setSuccess(null);
    try {
      const result = await api.assessRequestImage(
        token,
        workspaceId,
        request.id,
        currentImage.id,
        analysisMode,
      );
      setAssessments((current) => [result, ...current]);
      setSuccess(
        result.status === 'completed'
          ? 'Fotoğraf kalite değerlendirmesi tamamlandı.'
          : 'Servis sonuç üretemedi. Kayıt saklandı; tekrar deneyebilir veya manuel inceleyebilirsin.',
      );
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Fotoğraf değerlendirilemedi.');
    } finally {
      setBusy(null);
    }
  }

  const imageSource = selectedAsset
    ? { uri: selectedAsset.uri }
    : currentImage
      ? {
          uri: `${API_URL}/api/v1/service-requests/${encodeURIComponent(request.id)}/images/${encodeURIComponent(currentImage.id)}/content`,
          headers: { Authorization: `Bearer ${token}`, 'X-Business-ID': workspaceId },
        }
      : null;

  return (
    <Card>
      <View style={styles.headerRow}>
        <SectionTitle
          eyebrow={`TALEP ${request.tracking_code}`}
          title="Fotoğraf ve kalite kontrolü"
          description={`${[request.brand, request.model].filter(Boolean).join(' ') || request.device_type} · ${faultCategoryLabel(request.fault_category)}`}
        />
        <Button title="Dashboard'a dön" onPress={onBack} disabled={Boolean(busy)} variant="ghost" compact />
      </View>

      <Notice>
        Fotoğraf yalnız teknik kalite açısından ölçülür. Sonuç arızayı veya hasarı otomatik
        olarak tespit etmez; müşteri beyanını destekleyen bir ön kontroldür.
      </Notice>
      {error ? <Notice kind="danger">{error}</Notice> : null}
      {success ? <Notice kind="success">{success}</Notice> : null}

      {imageSource ? (
        <View style={styles.previewBox}>
          <Image
            accessibilityLabel={selectedAsset ? 'Seçilen talep fotoğrafı ön izlemesi' : 'Kayıtlı talep fotoğrafı'}
            source={imageSource}
            cachePolicy="none"
            contentFit="contain"
            style={styles.preview}
          />
          <View style={styles.previewCopy}>
            <StatusBadge tone={selectedAsset ? 'warning' : 'success'}>
              {selectedAsset ? 'YÜKLEME ÖNCESİ ÖN İZLEME' : `KAYITLI SÜRÜM ${currentImage?.version_number}`}
            </StatusBadge>
            <Text style={styles.previewTitle}>
              {selectedAsset?.fileName ?? currentImage?.original_filename ?? 'Talep fotoğrafı'}
            </Text>
            <Text style={styles.helperText}>
              {selectedAsset?.width ?? currentImage?.width_pixels ?? '?'}×
              {selectedAsset?.height ?? currentImage?.height_pixels ?? '?'} px
            </Text>
          </View>
        </View>
      ) : (
        <Notice>Henüz bu talebe ait fotoğraf yok. En az 640×480 JPEG, PNG veya WebP seç.</Notice>
      )}

      {canEdit ? (
        <ActionRow>
          <Button
            title={currentImage ? 'Galeriden değiştir' : 'Galeriden seç'}
            onPress={() => void chooseImage('library')}
            disabled={Boolean(busy)}
            variant="secondary"
          />
          <Button
            title="Kamerayla çek"
            onPress={() => void chooseImage('camera')}
            disabled={Boolean(busy)}
            variant="secondary"
          />
        </ActionRow>
      ) : null}

      {selectedAsset ? (
        <ActionRow>
          <Button
            title="Bu fotoğrafı yükle"
            onPress={() => void uploadSelected()}
            loading={busy === 'uploading'}
            disabled={Boolean(busy)}
          />
          <Button
            title="Seçimi kaldır"
            onPress={() => setSelectedAsset(null)}
            disabled={Boolean(busy)}
            variant="ghost"
          />
        </ActionRow>
      ) : null}

      {currentImage && canEdit && !selectedAsset ? (
        <View style={styles.analysisBox}>
          <Text style={styles.sectionLabel}>KALİTE DEĞERLENDİRMESİ</Text>
          <View style={styles.choiceRow}>
            <Choice
              title="Hızlı sonuç"
              subtitle="Netlik, ışık ve çözünürlük kontrolü."
              selected={analysisMode === 'fast'}
              disabled={Boolean(busy)}
              onPress={() => setAnalysisMode('fast')}
            />
            <Choice
              title="Detaylı sonuç"
              subtitle="Kadraj kontrolünü de sağlayıcıdan ister."
              selected={analysisMode === 'detailed'}
              disabled={Boolean(busy)}
              onPress={() => setAnalysisMode('detailed')}
            />
          </View>
          <ActionRow>
            <Button
              title={latestAssessment?.status === 'failed' ? 'Kalite kontrolünü tekrar dene' : 'Fotoğraf kalitesini ölç'}
              onPress={() => void assessCurrent()}
              loading={busy === 'assessing'}
              disabled={Boolean(busy)}
            />
            <Button
              title="Fotoğrafı kaldır"
              onPress={() => setConfirmRemove(true)}
              disabled={Boolean(busy)}
              variant="danger"
            />
            <Button title="Yenile" onPress={() => void reload()} disabled={Boolean(busy)} variant="ghost" />
          </ActionRow>
        </View>
      ) : null}

      {confirmRemove ? (
        <ConfirmActionPanel
          message="Güncel fotoğraf depolamadan kaldırılacak. Önceki kalite kayıtları denetim geçmişinde kalır."
          confirmTitle="Fotoğrafı kaldır"
          onConfirm={() => void removeCurrent()}
          onCancel={() => setConfirmRemove(false)}
          loading={busy === 'removing'}
          disabled={Boolean(busy)}
        />
      ) : null}

      {latestAssessment ? <AssessmentResult assessment={latestAssessment} /> : null}
    </Card>
  );
}

function AssessmentResult({ assessment }: { assessment: ImageAssessment }) {
  if (assessment.status === 'failed') {
    return (
      <View style={styles.resultBox}>
        <SectionTitle
          eyebrow="SON DEĞERLENDİRME"
          title="Manuel inceleme gerekli"
          description="Sağlayıcı bu denemede ölçüm üretmedi; sahte veya varsayılan skor gösterilmiyor."
        />
        <Notice kind="danger">{assessment.error_message ?? 'Kalite servisi sonuç üretmedi.'}</Notice>
        <Text style={styles.helperText}>{assessment.damage_visibility_summary}</Text>
      </View>
    );
  }
  return (
    <View style={styles.resultBox}>
      <View style={styles.headerRow}>
        <SectionTitle
          eyebrow="SON DEĞERLENDİRME"
          title={assessment.photo_sufficient ? 'Fotoğraf yeterli' : 'Yeni fotoğraf önerilir'}
          description={`CV ${assessment.algorithm_version ?? 'sürüm bilgisi yok'} · sözleşme ${assessment.contract_version}`}
        />
        <StatusBadge tone={assessment.photo_sufficient ? 'success' : 'warning'}>
          {assessment.photo_sufficient ? 'YETERLİ' : 'YETERSİZ'}
        </StatusBadge>
      </View>
      <MetricGrid>
        <Metric label="TOPLAM KALİTE" value={`%${Math.round(assessment.total_quality_score ?? 0)}`} accent />
        <Metric label="NETLİK" value={`%${Math.round(assessment.sharpness_score ?? 0)}`} />
        <Metric label="AYDINLIK" value={`%${Math.round(assessment.light_score ?? 0)}`} />
        <Metric label="ÇÖZÜNÜRLÜK" value={`%${Math.round(assessment.resolution_score ?? 0)}`} />
      </MetricGrid>
      <Notice kind={assessment.photo_sufficient ? 'success' : 'danger'}>
        {assessment.damage_visibility_summary}
      </Notice>
    </View>
  );
}

const styles = StyleSheet.create({
  headerRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.lg,
  },
  previewBox: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.lg,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.md,
    backgroundColor: palette.surface,
  },
  preview: { width: 300, maxWidth: '100%', height: 220, borderRadius: radius.sm },
  previewCopy: { flex: 1, minWidth: 220, justifyContent: 'center', gap: spacing.sm },
  previewTitle: { color: palette.ink, fontSize: 16, fontWeight: '900' },
  helperText: { color: palette.inkMuted, fontSize: 13, lineHeight: 19 },
  sectionLabel: { color: palette.inkMuted, fontSize: 11, fontWeight: '900', letterSpacing: 1.1 },
  analysisBox: { gap: spacing.md },
  choiceRow: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  resultBox: {
    gap: spacing.lg,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.md,
    backgroundColor: palette.surfaceStrong,
  },
});
