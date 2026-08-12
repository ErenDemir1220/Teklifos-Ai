import Slider from '@react-native-community/slider';
import { Text, View } from 'react-native';

import type { AnalysisMode } from '@/api/types';
import { Button, Card, Notice, SectionTitle } from '@/ui/components';
import { palette } from '@/ui/theme';

import { SettingSwitch } from './campaign-workspace-controls';
import { styles } from './campaign-workspace.styles';
import { demoAnalysisEnabled } from './campaign-workspace-utils';

interface CampaignConstraintsSectionProps {
  customProfit: boolean;
  profitTarget: number;
  inheritedProfitSource: string;
  inheritedProfitTarget: number;
  customDiscountLimit: boolean;
  discountLimit: number;
  inheritedDiscountSource: string;
  inheritedDiscountLimit: number;
  useDemoAnalysis: boolean;
  analysisMode: AnalysisMode;
  canEdit: boolean;
  disabled: boolean;
  loading: boolean;
  selectedProduct: boolean;
  hasGoals: boolean;
  aiFeaturesEnabled: boolean;
  onCustomProfitChange(value: boolean): void;
  onProfitTargetChange(value: number): void;
  onCustomDiscountLimitChange(value: boolean): void;
  onDiscountLimitChange(value: number): void;
  onDemoAnalysisChange(value: boolean): void;
  onGenerateRecommendation(): void;
}

export function CampaignConstraintsSection({
  customProfit,
  profitTarget,
  inheritedProfitSource,
  inheritedProfitTarget,
  customDiscountLimit,
  discountLimit,
  inheritedDiscountSource,
  inheritedDiscountLimit,
  useDemoAnalysis,
  analysisMode,
  canEdit,
  disabled,
  loading,
  selectedProduct,
  hasGoals,
  aiFeaturesEnabled,
  onCustomProfitChange,
  onProfitTargetChange,
  onCustomDiscountLimitChange,
  onDiscountLimitChange,
  onDemoAnalysisChange,
  onGenerateRecommendation,
}: CampaignConstraintsSectionProps) {
  const controlsDisabled = !canEdit || disabled;

  return (
    <Card>
      <SectionTitle
        eyebrow="3 · SINIRLAR"
        title="Bu kampanya nasıl davransın?"
        description="Özel seçim yapmazsan ürün ayarı, o da yoksa genel işletme ayarı kullanılır."
      />
      <SettingSwitch
        label="Bu kampanyaya özel kâr hedefi"
        value={customProfit}
        disabled={controlsDisabled}
        onValueChange={onCustomProfitChange}
      />
      {customProfit ? (
        <View style={styles.sliderBox}>
          <View style={styles.sliderValueRow}>
            <Text style={styles.sliderLabel}>Maliyet üzerinden hedef</Text>
            <Text style={[styles.sliderValue, profitTarget < 0 && styles.negative]}>
              %{profitTarget > 0 ? '+' : ''}{profitTarget}
            </Text>
          </View>
          <Slider
            accessibilityLabel="Maliyet üzerinden kâr hedefi"
            disabled={controlsDisabled}
            minimumValue={-50}
            maximumValue={100}
            step={1}
            value={profitTarget}
            onValueChange={onProfitTargetChange}
            minimumTrackTintColor={profitTarget < 0 ? palette.danger : palette.primary}
            maximumTrackTintColor={palette.line}
            thumbTintColor={profitTarget < 0 ? palette.danger : palette.primary}
          />
          <View style={styles.sliderScale}>
            <Text>%-50</Text>
            <Text>Nötr %0</Text>
            <Text>%+100</Text>
          </View>
          {profitTarget < 0 ? (
            <Notice kind="danger">
              Bu hedef maliyetin altında satışa izin verebilir. Sistem sonucu açık bir
              uyarıyla gösterecek.
            </Notice>
          ) : null}
        </View>
      ) : (
        <View style={styles.inheritedSetting}>
          <Text style={styles.inheritedSettingLabel}>{inheritedProfitSource}</Text>
          <Text
            style={[
              styles.inheritedSettingValue,
              inheritedProfitTarget < 0 && styles.negative,
            ]}>
            %{inheritedProfitTarget > 0 ? '+' : ''}{inheritedProfitTarget}
          </Text>
        </View>
      )}

      <SettingSwitch
        label="Bu kampanyaya özel otomatik indirim sınırı"
        value={customDiscountLimit}
        disabled={controlsDisabled}
        onValueChange={onCustomDiscountLimitChange}
      />
      {customDiscountLimit ? (
        <View style={styles.sliderBox}>
          <View style={styles.sliderValueRow}>
            <Text style={styles.sliderLabel}>En yüksek otomatik indirim</Text>
            <Text style={styles.sliderValue}>%{discountLimit}</Text>
          </View>
          <Slider
            accessibilityLabel="En yüksek otomatik indirim yüzdesi"
            disabled={controlsDisabled}
            minimumValue={0}
            maximumValue={100}
            step={1}
            value={discountLimit}
            onValueChange={onDiscountLimitChange}
            minimumTrackTintColor={palette.primary}
            maximumTrackTintColor={palette.line}
            thumbTintColor={palette.primary}
          />
          <View style={styles.sliderScale}>
            <Text>%0</Text>
            <Text>Varsayılan %30</Text>
            <Text>%100</Text>
          </View>
        </View>
      ) : (
        <View style={styles.inheritedSetting}>
          <Text style={styles.inheritedSettingLabel}>{inheritedDiscountSource}</Text>
          <Text style={styles.inheritedSettingValue}>%{inheritedDiscountLimit}</Text>
        </View>
      )}

      {demoAnalysisEnabled ? (
        <>
          <SettingSwitch
            label="Ön izleme analiz verisini kullan"
            value={useDemoAnalysis}
            disabled={controlsDisabled}
            onValueChange={onDemoAnalysisChange}
          />
          <Notice>
            {useDemoAnalysis
              ? 'Görsel tarama ve kampanya önerisi kontrollü ön izleme verisiyle çalışır; analiz hakkı kullanılmaz.'
              : `Canlı analiz otomatik çalışır. ${
                analysisMode === 'fast' ? 'Hızlı' : 'Detaylı'
              } mod seçili; servis kesilirse güvenli geri dönüş kuralları uygulanır.`}
          </Notice>
        </>
      ) : (
        <Notice>
          Canlı analiz otomatik çalışır. Seçili hız:{' '}
          {analysisMode === 'fast' ? 'Hızlı sonuç' : 'Detaylı sonuç'}.
        </Notice>
      )}

      <Button
        title="Kampanya önerisini üret"
        onPress={onGenerateRecommendation}
        loading={loading}
        disabled={
          disabled
          || !canEdit
          || !selectedProduct
          || !hasGoals
          || !aiFeaturesEnabled
        }
      />
      {!canEdit ? (
        <Text style={styles.disabledHint}>
          Görüntüleyici rolü kampanya ve ürünleri inceleyebilir ancak değiştiremez.
        </Text>
      ) : null}
      {!aiFeaturesEnabled ? (
        <Text style={styles.disabledHint}>
          Öneri üretebilmek için hesap doğrulamalarını tamamla.
        </Text>
      ) : null}
    </Card>
  );
}
