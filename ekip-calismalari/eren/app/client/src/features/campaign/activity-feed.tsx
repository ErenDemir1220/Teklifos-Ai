import { StyleSheet, Text, View } from 'react-native';

import type { Activity, TeamMember } from '@/api/types';
import {
  Card,
  EmptyState,
  Metric,
  MetricGrid,
  Notice,
  PageSection,
  SectionTitle,
  StatusBadge,
} from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';
import { formatShortDate, membershipRoleLabel } from '@/utils/formatters';

const activityLabels: Record<string, string> = {
  'business.created': 'İşletme havuzu oluşturuldu',
  'business.settings_updated': 'Genel kampanya ayarları güncellendi',
  'product.created': 'Ürün havuza eklendi',
  'product.updated': 'Ürün bilgileri güncellendi',
  'product.deleted': 'Ürün havuzdan silindi',
  'product.image_uploaded': 'Yeni ürün görseli yüklendi',
  'product.image_analyzed': 'Ürün görseli analiz edildi',
  'campaign.recommendation_created': 'Kampanya önerisi üretildi',
  'campaign.override_applied': 'Kampanyaya manuel kullanıcı kararı uygulandı',
  'campaign.recommendation_selected': 'Kampanya kararı seçildi',
  'campaign.published': 'Kampanya QR ve bağlantıyla yayınlandı',
  'campaign.coupon_redeemed': 'Kupon kasada kullanıldı',
  'campaign.coupon_redemption_reversed': 'Kupon kullanımı geri alındı',
  'campaign.performance_updated': 'Kampanya performansı güncellendi',
  'team.invitation_created': 'Ekip daveti oluşturuldu',
  'team.invitation_cancelled': 'Bekleyen davet iptal edildi',
  'team.invitation_accepted': 'Ekip daveti kabul edildi',
  'team.member_role_updated': 'Ekip üyesinin rolü değiştirildi',
  'team.member_removed': 'Ekip üyesinin erişimi kaldırıldı',
  'team.admin_transferred': 'İşletme yöneticiliği devredildi',
  'privacy.model_training_consent_granted': 'Model geliştirme izni verildi',
  'privacy.model_training_consent_revoked': 'Model geliştirme izni geri alındı',
};

type ActivityCategory = 'product' | 'campaign' | 'team' | 'business';

function activityCategory(activity: Activity): ActivityCategory {
  if (['product', 'product_image_version', 'analysis_run'].includes(activity.entity_type)) return 'product';
  if (activity.entity_type === 'campaign') return 'campaign';
  if (['user', 'team_invitation'].includes(activity.entity_type)) return 'team';
  return 'business';
}

function activityDetail(activity: Activity): string {
  const email = typeof activity.details.email === 'string' ? activity.details.email : null;
  const role = membershipRoleLabel(activity.details.role);
  const previousRole = membershipRoleLabel(activity.details.previous_role);
  if (email && role) return `${email} · ${role}`;
  if (email) return email;
  if (previousRole && role) return `${previousRole} → ${role}`;
  if (role) return role;
  const category = activityCategory(activity);
  if (category === 'product') return 'Ürün ve görsel kaydı';
  if (category === 'campaign') return 'Kampanya kaydı';
  if (category === 'team') return 'İşletme erişim kaydı';
  return 'İşletme ayarı';
}

export function ActivityFeed({
  activities,
  teamMembers,
  loadError,
}: {
  activities: Activity[];
  teamMembers: TeamMember[];
  loadError: string | null;
}) {
  const productCount = activities.filter((item) => activityCategory(item) === 'product').length;
  const campaignCount = activities.filter((item) => activityCategory(item) === 'campaign').length;
  const teamCount = activities.filter((item) => activityCategory(item) === 'team').length;
  const actorNames = new Map(teamMembers.map((member) => [member.user_id, member.display_name]));

  return (
    <PageSection>
      <Card style={styles.heroCard}>
        <SectionTitle
          eyebrow="DENETİM KAYDI"
          title="İşletme hareketleri"
          description="Ürün ve ekip değişiklikleri kimin, ne zaman, hangi işlemi yaptığını gösterecek şekilde işletme havuzunda saklanır."
        />
        <MetricGrid>
          <Metric label="TOPLAM HAREKET" value={activities.length} accent />
          <Metric label="ÜRÜN İŞLEMİ" value={productCount} />
          <Metric label="KAMPANYA İŞLEMİ" value={campaignCount} />
          <Metric label="EKİP İŞLEMİ" value={teamCount} />
          <Metric label="SON HAREKET" value={activities[0] ? formatShortDate(activities[0].created_at) : 'Henüz yok'} />
        </MetricGrid>
      </Card>

      <Card>
        <SectionTitle
          eyebrow="SON KAYITLAR"
          title="Son 50 işletme olayı"
          description="Ücretsiz plan geçmiş süresini sınırlar; premium plan tüm denetim geçmişine erişebilir."
        />
        {loadError ? <Notice kind="danger">Hareketler alınamadı: {loadError}</Notice> : null}
        {!loadError && activities.length === 0 ? (
          <EmptyState message="Henüz kayıtlı hareket yok. Ürün eklediğinde veya ekip daveti oluşturduğunda bu alan canlı olarak dolacak." />
        ) : null}
        <View style={styles.timeline}>
          {activities.map((activity) => {
            const category = activityCategory(activity);
            const icon = category === 'product' ? 'Ü' : category === 'campaign' ? 'K' : category === 'team' ? 'E' : 'İ';
            return (
              <View key={activity.id} style={styles.activityRow}>
                <View style={[
                  styles.activityIcon,
                  category === 'product' && styles.productIcon,
                  category === 'campaign' && styles.campaignIcon,
                  category === 'team' && styles.teamIcon,
                  category === 'business' && styles.businessIcon,
                ]}>
                  <Text style={styles.activityIconText}>{icon}</Text>
                </View>
                <View style={styles.activityCopy}>
                  <Text style={styles.activityTitle}>{activityLabels[activity.action] ?? activity.action}</Text>
                  <Text style={styles.activityDetail}>{activityDetail(activity)}</Text>
                  <Text style={styles.activityMeta}>
                    {actorNames.get(activity.actor_user_id) ?? 'Ekip üyesi'} · {formatShortDate(activity.created_at)}
                  </Text>
                </View>
                <StatusBadge tone="success">KAYITLI</StatusBadge>
              </View>
            );
          })}
        </View>
      </Card>
    </PageSection>
  );
}

const styles = StyleSheet.create({
  heroCard: { borderColor: '#B5D4C6' },
  timeline: { gap: spacing.sm },
  activityRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.md,
    backgroundColor: palette.surface,
  },
  activityIcon: {
    width: 42,
    height: 42,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.md,
  },
  productIcon: { backgroundColor: palette.primarySoft },
  campaignIcon: { backgroundColor: '#E8E2F4' },
  teamIcon: { backgroundColor: palette.accentSoft },
  businessIcon: { backgroundColor: palette.dangerSoft },
  activityIconText: { color: palette.ink, fontWeight: '900' },
  activityCopy: { flex: 1, minWidth: 170, gap: spacing.xs },
  activityTitle: { color: palette.ink, fontSize: 14, fontWeight: '900' },
  activityDetail: { color: palette.inkMuted, fontSize: 12, lineHeight: 18 },
  activityMeta: { color: palette.inkMuted, fontSize: 11, fontWeight: '700' },
});
