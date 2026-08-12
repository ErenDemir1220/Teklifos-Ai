import { Pressable, Text, View } from 'react-native';

import type {
  CampaignDecision,
  CampaignRecommendation,
  DiscountType,
} from '@/api/types';
import {
  Button,
  Card,
  Field,
  Metric,
  MetricGrid,
  Notice,
  SectionTitle,
  SegmentedControl,
} from '@/ui/components';

import { ProductMetric } from './campaign-workspace-controls';
import { styles } from './campaign-workspace.styles';
import { formatDiscount, money, shortDate } from './campaign-workspace-utils';

interface RecommendationPanelProps {
  recommendation: CampaignRecommendation;
  selectedRank: number;
  selectionPersisted: boolean;
  onSelect(rank: number): void;
  selectedDecision: CampaignDecision | null;
  overrideType: DiscountType;
  overrideValue: string;
  onOverrideType(value: DiscountType): void;
  onOverrideValue(value: string): void;
  onOverride(): void;
  canEdit: boolean;
  loading: boolean;
  disabled: boolean;
  compactLayout: boolean;
}

interface RecommendationOption {
  rank: number;
  title: string;
  label: string;
  decision: CampaignDecision;
  score: number | null;
  additionalRevenue: number | null;
  ownerDecision?: boolean;
}

const discountTypeOptions = [
  { value: 'percentage', label: 'Yüzde' },
  { value: 'fixed_amount', label: 'Sabit TL' },
] as const;

export function RecommendationPanel({
  recommendation,
  selectedRank,
  selectionPersisted,
  onSelect,
  selectedDecision,
  overrideType,
  overrideValue,
  onOverrideType,
  onOverrideValue,
  onOverride,
  canEdit,
  loading,
  disabled,
  compactLayout,
}: RecommendationPanelProps) {
  if (recommendation.mode === 'preview' || !recommendation.system_recommendation) {
    return (
      <Card>
        <SectionTitle
          eyebrow="ÖN İZLEME"
          title="Bu öneri henüz uygulanamaz"
          description="Eksik analiz alanları tamamlandığında sistem gerçek bir kampanya kararı üretecek."
        />
        {recommendation.demo_mode ? (
          <Notice kind="danger">
            ÖN İZLEME SONUCU — Bu sonuç gerçek ML/CV sağlayıcısından gelmemiştir; karar vermeden
            önce ürün verilerini doğrula.
          </Notice>
        ) : null}
        {recommendation.warnings.map((warning, index) => (
          <Notice key={`${warning}-${index}`}>{warning}</Notice>
        ))}
      </Card>
    );
  }

  const mainMetrics = recommendation.main_recommendation_metrics;
  const analysisSources = Object.entries(recommendation.analysis_sources ?? {})
    .map(([source, version]) => `${source}: ${version}`)
    .join(' · ');
  const options: RecommendationOption[] = [];

  if (recommendation.final_decision?.source === 'user_override') {
    options.push({
      rank: 0,
      title: 'Son kararım',
      label: 'KULLANICI KARARI',
      decision: recommendation.final_decision,
      score: recommendation.decision_score,
      additionalRevenue: recommendation.estimated_additional_revenue,
      ownerDecision: true,
    });
  }
  options.push({
    rank: 1,
    title: 'Ana öneri',
    label: 'SİSTEMİN SEÇİMİ',
    decision: recommendation.system_recommendation,
    score: mainMetrics?.decision_score ?? (
      recommendation.selected_decision_rank === 1 ? recommendation.decision_score : null
    ),
    additionalRevenue: mainMetrics?.estimated_additional_revenue ?? (
      recommendation.selected_decision_rank === 1
        ? recommendation.estimated_additional_revenue
        : null
    ),
  });
  recommendation.alternative_recommendations.forEach((alternative) => {
    options.push({
      rank: alternative.rank,
      title: `${alternative.rank}. alternatif`,
      label: 'ALTERNATİF',
      decision: alternative.decision,
      score: alternative.decision_score,
      additionalRevenue: alternative.estimated_additional_revenue,
    });
  });
  const selectedOption = options.find((option) => option.rank === selectedRank) ?? options[0];

  return (
    <Card style={styles.resultCard}>
      <SectionTitle
        eyebrow="4 · SONUÇ"
        title="Ana öneri ve alternatifler"
        description="Ana öneri varsayılan seçilidir. Ekonomik sonucu karşılaştırmak için kartlara dokun."
      />
      {recommendation.demo_mode ? (
        <Notice kind="danger">
          ÖN İZLEME SONUCU — Bu sonuç gerçek ML/CV sağlayıcısından gelmemiştir; karar vermeden
          önce ürün verilerini doğrula.
        </Notice>
      ) : null}
      {recommendation.analysis_run_id ? (
        <Notice>
          Bu karar {recommendation.analysis_mode === 'detailed' ? 'detaylı' : 'hızlı'} analiz
          kaydıyla üretildi · kayıt {recommendation.analysis_run_id.slice(0, 8)}…
          {analysisSources ? ` · ${analysisSources}` : ''}
        </Notice>
      ) : (
        <Notice>Bu kampanya kaydında bağlı bir görsel analiz kimliği bulunmuyor.</Notice>
      )}
      <View accessibilityRole="radiogroup" style={styles.comparisonGrid}>
        {options.map((option) => (
          <RecommendationOptionCard
            key={option.rank}
            {...option}
            selected={selectedRank === option.rank}
            disabled={disabled}
            compactLayout={compactLayout}
            onPress={() => onSelect(option.rank)}
          />
        ))}
      </View>
      {selectedDecision ? (
        <DecisionDetail
          decision={selectedDecision}
          score={selectedOption.score}
          additionalRevenue={selectedOption.additionalRevenue}
          selectionPersisted={selectionPersisted}
        />
      ) : null}
      {recommendation.campaign_id && canEdit ? (
        <View style={styles.overrideBox}>
          <Text style={styles.reasonTitle}>Sistem önerisini değiştirmek ister misin?</Text>
          <Text style={styles.overrideDescription}>
            Bu bilinçli karar sistem sınırlarını aşabilir. Uyarılarla birlikte kaydedilir ve özgün
            öneri silinmez; ikinci bir kampanya kotası harcanmaz.
          </Text>
          <SegmentedControl<DiscountType>
            value={overrideType}
            options={discountTypeOptions}
            disabled={disabled}
            onChange={onOverrideType}
          />
          <Field
            label={overrideType === 'percentage' ? 'Manuel indirim (%)' : 'Manuel indirim (TL)'}
            accessibilityLabel={
              overrideType === 'percentage'
                ? 'Manuel indirim yüzdesi'
                : 'Manuel indirim Türk lirası'
            }
            value={overrideValue}
            onChangeText={onOverrideValue}
            editable={!disabled}
            keyboardType="decimal-pad"
            placeholder={overrideType === 'percentage' ? '20' : '50'}
          />
          <Button
            title="Manuel kararı kaydet"
            onPress={onOverride}
            loading={loading}
            disabled={disabled || !overrideValue.trim()}
            variant="danger"
          />
        </View>
      ) : null}
    </Card>
  );
}

interface RecommendationOptionCardProps extends RecommendationOption {
  selected: boolean;
  disabled: boolean;
  compactLayout: boolean;
  onPress(): void;
}

function RecommendationOptionCard({
  title,
  label,
  decision,
  score,
  additionalRevenue,
  selected,
  disabled,
  compactLayout,
  ownerDecision,
  onPress,
}: RecommendationOptionCardProps) {
  return (
    <Pressable
      accessibilityRole="radio"
      accessibilityLabel={`${title}, ${formatDiscount(decision)}, yeni fiyat ${money(decision.discounted_price)}`}
      accessibilityState={{ selected, disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.comparisonCard,
        compactLayout && styles.comparisonCardCompact,
        selected && styles.comparisonCardSelected,
        ownerDecision && styles.comparisonCardOwner,
        disabled && styles.controlDisabled,
        pressed && !disabled && styles.controlPressed,
      ]}>
      <View style={styles.comparisonHeader}>
        <View style={styles.comparisonHeaderCopy}>
          <Text style={[styles.comparisonLabel, ownerDecision && styles.comparisonLabelOwner]}>
            {label}
          </Text>
          <Text style={styles.comparisonTitle}>{title}</Text>
        </View>
        <View style={[styles.productRadio, selected && styles.productRadioSelected]}>
          {selected ? <Text style={styles.productRadioCheck}>✓</Text> : null}
        </View>
      </View>
      <View>
        <Text style={styles.comparisonPrice}>{money(decision.discounted_price)}</Text>
        <Text style={styles.comparisonDiscount}>{formatDiscount(decision)}</Text>
      </View>
      <View style={styles.comparisonMetrics}>
        <ProductMetric label="Birim kâr" value={money(decision.unit_gross_profit)} />
        <ProductMetric label="Karar puanı" value={score === null ? '—' : score.toFixed(1)} />
      </View>
      <View style={styles.comparisonRevenue}>
        <Text style={styles.productMetricLabel}>TAHMİNİ EK CİRO</Text>
        <Text style={styles.comparisonRevenueValue}>
          {additionalRevenue === null ? '—' : money(additionalRevenue)}
        </Text>
      </View>
    </Pressable>
  );
}

function DecisionDetail({
  decision,
  score,
  additionalRevenue,
  selectionPersisted,
}: {
  decision: CampaignDecision;
  score: number | null;
  additionalRevenue: number | null;
  selectionPersisted: boolean;
}) {
  return (
    <View style={styles.decisionDetail}>
      <View style={styles.heroPrice}>
        <View>
          <Text style={styles.miniLabel}>ÖNERİLEN YENİ FİYAT</Text>
          <Text style={styles.price}>{money(decision.discounted_price)}</Text>
          <Text style={styles.discountLine}>{formatDiscount(decision)}</Text>
        </View>
        <View style={styles.scoreCircle}>
          <Text style={styles.scoreValue}>{score?.toFixed(1) ?? '—'}</Text>
          <Text style={styles.scoreLabel}>KARAR PUANI</Text>
        </View>
      </View>
      <MetricGrid>
        <Metric label="Birim brüt kâr" value={money(decision.unit_gross_profit)} />
        <Metric
          label="Maliyet üstü kâr"
          value={
            decision.profit_percentage_on_cost === null
              ? 'Maliyet sıfır; oran hesaplanamaz'
              : `%${decision.profit_percentage_on_cost.toLocaleString('tr-TR')}`
          }
        />
        <Metric
          label="Tahmini ek ciro"
          value={additionalRevenue === null ? '—' : money(additionalRevenue)}
        />
      </MetricGrid>
      <View style={styles.scheduleBox}>
        <Text style={styles.scheduleTitle}>Planlanan yayın</Text>
        <Text style={styles.scheduleText}>Kanal: {decision.platform ?? 'Belirlenmedi'}</Text>
        <Text style={styles.scheduleText}>Paylaşım: {shortDate(decision.share_time)}</Text>
        <Text style={styles.scheduleText}>
          Kampanya: {shortDate(decision.campaign_start)} — {shortDate(decision.campaign_end)}
        </Text>
      </View>
      <View style={styles.reasonBox}>
        <Text style={styles.reasonTitle}>Sistem neden bunu önerdi?</Text>
        {decision.reasons.map((reason, index) => (
          <View key={`${reason}-${index}`} style={styles.reasonRow}>
            <Text style={styles.reasonBullet}>{index + 1}</Text>
            <Text style={styles.reasonText}>{reason}</Text>
          </View>
        ))}
      </View>
      {decision.warnings.map((warning, index) => (
        <Notice key={`${warning}-${index}`} kind="danger">{warning}</Notice>
      ))}
      <Notice kind={selectionPersisted ? 'success' : undefined}>
        {selectionPersisted
          ? 'Gösterilen karar kampanya kaydına işlendi. Özgün sistem önerisi geçmişte korunur.'
          : 'Bu seçim yalnız karşılaştırma amacıyla ekranda gösteriliyor; kampanya kaydını değiştirmedi.'}
      </Notice>
    </View>
  );
}
