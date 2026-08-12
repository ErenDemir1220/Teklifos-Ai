import { Image } from 'expo-image';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { API_URL } from '@/api/client';
import type {
  AnalysisMode,
  Product,
  ProductAnalysis,
  ProductImageVersion,
} from '@/api/types';
import {
  ActionRow,
  Button,
  Choice,
  Metric,
  Notice,
} from '@/ui/components';

import { styles } from './campaign-workspace.styles';
import { shortDate } from './campaign-workspace-utils';

interface ProductAnalysisPanelProps {
  product: Product;
  currentImageVersion: ProductImageVersion | null;
  selectedAnalysis: ProductAnalysis | null;
  previousAnalyses: ProductAnalysis[];
  analysisHistoryCount: number;
  imageVersionsLoadError: string | null;
  analysisHistoryLoadError: string | null;
  token: string | null;
  workspaceId: string | null;
  canEdit: boolean;
  disabled: boolean;
  loading: boolean;
  aiFeaturesEnabled: boolean;
  useDemoAnalysis: boolean;
  analysisMode: AnalysisMode;
  onReload(): void;
  onChooseImage(source: 'library' | 'camera'): void;
  onAnalysisModeChange(mode: AnalysisMode): void;
  onAnalyze(): void;
  onSelectAnalysis(analysis: ProductAnalysis): void;
}

export function ProductAnalysisPanel({
  product,
  currentImageVersion,
  selectedAnalysis,
  previousAnalyses,
  analysisHistoryCount,
  imageVersionsLoadError,
  analysisHistoryLoadError,
  token,
  workspaceId,
  canEdit,
  disabled,
  loading,
  aiFeaturesEnabled,
  useDemoAnalysis,
  analysisMode,
  onReload,
  onChooseImage,
  onAnalysisModeChange,
  onAnalyze,
  onSelectAnalysis,
}: ProductAnalysisPanelProps) {
  const [visibleHistoryCount, setVisibleHistoryCount] = useState(5);
  return (
    <View style={styles.imageWorkbench}>
      <View style={styles.imageWorkbenchHeader}>
        <View style={styles.imageWorkbenchTitleWrap}>
          <Text style={styles.formTitle}>Ürün görseli ve analiz</Text>
          <Text style={styles.helperText}>
            JPEG, PNG veya WebP · en fazla 8 MB. Dosya doğrulanır, yeniden kodlanır ve
            metadata temizlenir.
          </Text>
        </View>
        <ActionRow>
          {currentImageVersion ? (
            <View style={styles.versionBadge}>
              <Text style={styles.versionBadgeText}>
                SÜRÜM {currentImageVersion.version_number}
              </Text>
            </View>
          ) : null}
          <Button
            title="Yenile"
            onPress={onReload}
            disabled={disabled}
            variant="ghost"
            compact
          />
        </ActionRow>
      </View>

      {imageVersionsLoadError || analysisHistoryLoadError ? (
        <View style={styles.stack}>
          {imageVersionsLoadError ? (
            <Notice kind="danger">Görsel sürümleri: {imageVersionsLoadError}</Notice>
          ) : null}
          {analysisHistoryLoadError ? (
            <Notice kind="danger">Analiz geçmişi: {analysisHistoryLoadError}</Notice>
          ) : null}
          <Button
            title="Görsel ve analiz verilerini tekrar yükle"
            onPress={onReload}
            disabled={disabled}
            variant="secondary"
            compact
          />
        </View>
      ) : null}

      {currentImageVersion && token && workspaceId ? (
        <View style={styles.imagePreviewBox}>
          <Image
            accessibilityLabel={`${product.name} ürün görseli`}
            source={{
              uri: `${API_URL}/api/v1/products/${encodeURIComponent(product.id)}/image-content?v=${encodeURIComponent(currentImageVersion.id)}`,
              headers: {
                Authorization: `Bearer ${token}`,
                'X-Business-ID': workspaceId,
              },
            }}
            recyclingKey={currentImageVersion.id}
            cachePolicy="none"
            contentFit="contain"
            style={styles.productImage}
          />
          <View style={styles.imageMeta}>
            <Text style={styles.productName}>
              {currentImageVersion.original_filename ?? 'Ürün görseli'}
            </Text>
            <Text style={styles.helperText}>
              {currentImageVersion.width_pixels ?? '?'}×
              {currentImageVersion.height_pixels ?? '?'} px · değişiklik{' '}
              {currentImageVersion.change_number}
            </Text>
            <Text style={currentImageVersion.credit_due ? styles.creditDue : styles.creditFree}>
              {currentImageVersion.credit_due
                ? 'Bu görsel değişikliği sonraki başarılı analizde 1 hak kullanır.'
                : 'Bu sürüm yeniden analiz edildiğinde yeni hak kullanmaz.'}
            </Text>
          </View>
        </View>
      ) : (
        <Notice>
          Bu ürün için henüz yüklenmiş bir görsel yok. Görsel analizi ve görsele dayalı
          kampanya önerisi için önce görsel ekle.
        </Notice>
      )}

      {canEdit ? (
        <ActionRow>
          <Button
            title={currentImageVersion ? 'Galeriden değiştir' : 'Galeriden seç'}
            onPress={() => onChooseImage('library')}
            disabled={disabled}
            variant="secondary"
            compact
          />
          <Button
            title="Kamerayla çek"
            onPress={() => onChooseImage('camera')}
            disabled={disabled}
            variant="secondary"
            compact
          />
        </ActionRow>
      ) : null}

      <View style={styles.analysisModeBox}>
        <Text style={styles.miniLabel}>ANALİZ HIZI</Text>
        <View style={styles.analysisModeRow}>
          <Choice
            title="Hızlı sonuç"
            subtitle="Daha kısa bekleme; temel görsel ve kampanya sinyalleri."
            selected={analysisMode === 'fast'}
            badge="HIZLI"
            disabled={disabled}
            onPress={() => onAnalysisModeChange('fast')}
          />
          <Choice
            title="Detaylı sonuç"
            subtitle="Daha fazla kontrol; daha uzun sürebilir."
            selected={analysisMode === 'detailed'}
            badge="DETAY"
            disabled={disabled}
            onPress={() => onAnalysisModeChange('detailed')}
          />
        </View>
      </View>
      {useDemoAnalysis ? (
        <Notice>Ön izleme modu aktif; bu görsel tarama analiz hakkı kullanmaz.</Notice>
      ) : null}
      {canEdit ? (
        <Button
          title={
            useDemoAnalysis
              ? 'Ön izleme görsel analizini başlat'
              : `${analysisMode === 'fast' ? 'Hızlı' : 'Detaylı'} görsel analizi başlat`
          }
          onPress={onAnalyze}
          loading={loading}
          disabled={disabled || !currentImageVersion || !aiFeaturesEnabled}
        />
      ) : null}

      {selectedAnalysis ? (
        <View style={styles.analysisResultBox}>
          <View style={styles.imageWorkbenchHeader}>
            <View>
              <Text style={styles.formTitle}>Analiz sonucu</Text>
              <Text style={styles.helperText}>
                {shortDate(selectedAnalysis.created_at)} · kaynak: {selectedAnalysis.source}
                {' · '}görsel sürümü {selectedAnalysis.image_version_number}
                {' · '}
                {selectedAnalysis.image_is_current ? 'güncel görsel' : 'eski görsel'}
              </Text>
            </View>
            <View style={styles.versionBadge}>
              <Text style={styles.versionBadgeText}>
                {selectedAnalysis.analysis_mode === 'fast' ? 'HIZLI' : 'DETAYLI'}
              </Text>
            </View>
          </View>
          {selectedAnalysis.image_analysis ? (
            <View style={styles.productCardMetrics}>
              <Metric
                label="GENEL KALİTE"
                value={`%${Math.round(selectedAnalysis.image_analysis.photo_quality_score)}`}
                accent
              />
              <Metric
                label="IŞIK"
                value={`%${Math.round(selectedAnalysis.image_analysis.light_score)}`}
              />
              <Metric
                label="NETLİK"
                value={`%${Math.round(selectedAnalysis.image_analysis.sharpness_score)}`}
              />
              <Metric
                label="ÜRÜN GÖRÜNÜRLÜĞÜ"
                value={`%${Math.round(selectedAnalysis.image_analysis.product_visibility_score)}`}
              />
            </View>
          ) : (
            <Notice>
              Servis bu çalışmada ölçüm üretemedi. Kampanya motoru güvenli geri dönüş
              kurallarıyla devam eder.
            </Notice>
          )}
          {selectedAnalysis.warnings.map((warning) => (
            <Notice key={warning}>{warning}</Notice>
          ))}
          <Text style={styles.helperText}>
            Bu çalışmada kullanılan hak: {selectedAnalysis.charged_quantity}
          </Text>
        </View>
      ) : null}

      {previousAnalyses.length > 0 ? (
        <View style={styles.analysisHistoryBox}>
          <View style={styles.imageWorkbenchHeader}>
            <View>
              <Text style={styles.formTitle}>Önceki analizler</Text>
              <Text style={styles.helperText}>
                Sunucuda kayıtlı son ürün analizlerinden birini açabilirsin.
              </Text>
            </View>
            <View style={styles.countBadge}>
              <Text style={styles.countBadgeText}>{analysisHistoryCount}</Text>
            </View>
          </View>
          {previousAnalyses.slice(0, visibleHistoryCount).map((analysis) => (
            <Pressable
              key={analysis.analysis_run_id}
              accessibilityRole="button"
              accessibilityLabel={`${shortDate(analysis.created_at)} tarihli ${
                analysis.analysis_mode === 'fast' ? 'hızlı' : 'detaylı'
              } analizi aç`}
              disabled={disabled}
              onPress={() => onSelectAnalysis(analysis)}
              style={({ pressed }) => [
                styles.analysisHistoryRow,
                disabled && styles.controlDisabled,
                pressed && !disabled && styles.controlPressed,
              ]}>
              <View style={styles.historyCopy}>
                <Text style={styles.historyTitle}>
                  {analysis.analysis_mode === 'fast' ? 'Hızlı analiz' : 'Detaylı analiz'}
                </Text>
                <Text style={styles.historyMeta}>
                  {shortDate(analysis.created_at)} · {analysis.source} · sürüm{' '}
                  {analysis.image_version_number}
                  {' · '}
                  {analysis.image_is_current ? 'güncel' : 'eski görsel'} ·{' '}
                  {analysis.charged_quantity} hak
                </Text>
              </View>
              <View style={styles.analysisHistoryScore}>
                <Text style={styles.analysisHistoryScoreValue}>
                  {analysis.image_analysis
                    ? `%${Math.round(analysis.image_analysis.photo_quality_score)}`
                    : '—'}
                </Text>
                <Text style={styles.miniLabel}>KALİTE</Text>
              </View>
            </Pressable>
          ))}
          {visibleHistoryCount < previousAnalyses.length ? (
            <Button
              title={`Daha fazla analiz göster (${previousAnalyses.length - visibleHistoryCount})`}
              onPress={() => setVisibleHistoryCount((current) => current + 5)}
              disabled={disabled}
              variant="ghost"
              compact
            />
          ) : null}
        </View>
      ) : null}
    </View>
  );
}
