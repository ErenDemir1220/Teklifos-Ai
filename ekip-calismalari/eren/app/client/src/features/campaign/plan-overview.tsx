import { StyleSheet, Text, View } from 'react-native';

import type { AccountUsage, Plan } from '@/api/types';
import {
  Button,
  Card,
  EmptyState,
  KeyValueRow,
  Metric,
  MetricGrid,
  Notice,
  PageSection,
  SectionTitle,
  StatusBadge,
} from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';

function limit(value: number): string {
  return value >= 999_999 ? 'Sınırsız' : value.toLocaleString('tr-TR');
}

export function PlanOverview({
  plans,
  usage,
  loadError,
}: {
  plans: Plan[];
  usage: AccountUsage;
  loadError: string | null;
}) {
  return (
    <PageSection>
      <Card style={styles.heroCard}>
        <SectionTitle
          eyebrow="PLAN & KULLANIM"
          title="Büyüdükçe sınırlarını genişlet"
          description="Mevcut kullanımın ve plan sınırların hesabındaki güncel kayıtlardan gösterilir."
        />
        <MetricGrid>
          <Metric label="KAMPANYA" value={`${usage.campaign_recommendations.used}/${usage.campaign_recommendations.limit}`} accent />
          <Metric label="GÖRSEL ANALİZ" value={`${usage.image_analyses.used}/${usage.image_analyses.limit}`} />
          <Metric label="ÜRÜN" value={`${usage.products.used}/${usage.products.limit}`} />
          <Metric label="AKTİF QR" value={`${usage.active_qr_campaigns.used}/${usage.active_qr_campaigns.limit}`} />
          <Metric label="EKİP" value={`${usage.team_members.used}/${usage.team_members.limit}`} />
        </MetricGrid>
      </Card>

      <Card>
        <SectionTitle
          eyebrow="PLAN KARŞILAŞTIRMASI"
          title="Ücretsiz ve premium paketler"
          description="Paket değerleri API'deki güncel plan sözleşmesinden alınır."
        />
        {loadError ? <Notice kind="danger">Plan bilgileri alınamadı: {loadError}</Notice> : null}
        <View style={styles.planGrid}>
          {plans.map((plan) => {
            const current = plan.code === usage.plan_code;
            return (
              <View key={plan.code} style={[styles.planCard, plan.is_premium && styles.premiumCard, current && styles.currentCard]}>
                <View style={styles.planHeader}>
                  <View style={styles.planTitleWrap}>
                    <Text style={styles.planEyebrow}>{plan.is_premium ? 'BÜYÜME PLANI' : 'BAŞLANGIÇ PLANI'}</Text>
                    <Text style={styles.planTitle}>{plan.name}</Text>
                  </View>
                  <StatusBadge tone={current ? 'success' : 'warning'}>
                    {current ? 'MEVCUT PLAN' : plan.is_premium ? 'PREMIUM' : 'ÜCRETSİZ'}
                  </StatusBadge>
                </View>
                <KeyValueRow label="Ürün havuzu" value={limit(plan.product_limit)} />
                <KeyValueRow label="Aylık kampanya önerisi" value={limit(plan.monthly_campaign_recommendation_limit)} />
                <KeyValueRow label="Aylık görsel analiz" value={limit(plan.monthly_image_analysis_limit)} />
                <KeyValueRow label="Aktif QR kampanyası" value={limit(plan.active_qr_campaign_limit)} />
                <KeyValueRow label="Ekip üyesi" value={limit(plan.team_member_limit)} />
                <KeyValueRow label="Geçmiş" value={plan.history_days === null ? 'Tüm geçmiş' : `${plan.history_days} gün`} />
                <Button
                  title={current ? 'Şu an kullandığın plan' : 'Premium yakında'}
                  onPress={() => undefined}
                  disabled
                  variant={current ? 'secondary' : 'primary'}
                />
              </View>
            );
          })}
        </View>
        {!loadError && plans.length === 0 ? <EmptyState message="Plan tanımları henüz yüklenmedi." /> : null}
      </Card>

      <Notice>
        Premium plan satın alma işlemleri henüz kullanıma açık değildir. Mevcut ücretsiz planın
        ve kayıtların bundan etkilenmez.
      </Notice>
    </PageSection>
  );
}

const styles = StyleSheet.create({
  heroCard: { borderColor: '#B5D4C6' },
  planGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg },
  planCard: {
    flex: 1,
    flexBasis: 360,
    minWidth: 280,
    gap: spacing.md,
    padding: spacing.xl,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.lg,
    backgroundColor: palette.surface,
  },
  premiumCard: { backgroundColor: '#F2EEE7' },
  currentCard: { borderColor: palette.primary, borderWidth: 2 },
  planHeader: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'flex-start', gap: spacing.md },
  planTitleWrap: { gap: spacing.xs },
  planEyebrow: { color: palette.accent, fontSize: 11, fontWeight: '900', letterSpacing: 1.1 },
  planTitle: { color: palette.ink, fontSize: 24, fontWeight: '900' },
});
