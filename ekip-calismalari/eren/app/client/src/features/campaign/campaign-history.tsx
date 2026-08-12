import { useState } from 'react';
import { Text, View } from 'react-native';

import type { CampaignRecord } from '@/api/types';
import { Button, Card, EmptyState, SectionTitle, StatusBadge } from '@/ui/components';

import { styles } from './campaign-workspace.styles';
import { money, shortDate } from './campaign-workspace-utils';

interface CampaignHistoryProps {
  campaigns: CampaignRecord[];
  disabled: boolean;
  onOpen(campaign: CampaignRecord): void;
}

function discountLabel(campaign: CampaignRecord): string {
  if (campaign.discount_value === null) return '';
  const value = Number(campaign.discount_value).toLocaleString('tr-TR');
  if (campaign.discount_type === 'percentage') return `%${value} indirim`;
  if (campaign.discount_type === 'fixed_amount') return `${value} TL indirim`;
  return `${value} indirim`;
}

export function CampaignHistory({
  campaigns,
  disabled,
  onOpen,
}: CampaignHistoryProps) {
  const [visibleCount, setVisibleCount] = useState(8);
  const visibleCampaigns = campaigns.slice(0, visibleCount);
  return (
    <Card>
      <SectionTitle
        eyebrow="GEÇMİŞ"
        title="Son kampanya kararları"
        description="Bu ekranda son 20 kampanya kaydı gösterilir. Sistem ve kullanıcı kararları ayrı saklanır."
      />
      {campaigns.length === 0 ? (
        <EmptyState message="Henüz kaydedilmiş bir kampanya yok." />
      ) : (
        <View style={styles.stack}>
          {visibleCampaigns.map((campaign) => (
            <View key={campaign.id} style={styles.historyRow}>
              <View style={styles.historyCopy}>
                <Text style={styles.historyTitle}>{campaign.product_name}</Text>
                <StatusBadge tone={campaign.public_code ? 'success' : 'warning'}>
                  {campaign.public_code ? 'YAYINLANDI' : 'TASLAK'}
                </StatusBadge>
                <Text style={styles.historyMeta}>
                  {campaign.decision_details.demo_mode ? 'ÖN İZLEME · ' : ''}
                  {shortDate(campaign.created_at)}
                  {' · '}
                  {campaign.owner_override ? 'Kullanıcı kararı' : 'Sistem önerisi'}
                </Text>
              </View>
              <View style={styles.historyPrice}>
                <Text style={styles.historyPriceValue}>
                  {campaign.discounted_price === null
                    ? '—'
                    : money(Number(campaign.discounted_price))}
                </Text>
                <Text style={styles.historyDiscount}>{discountLabel(campaign)}</Text>
                <Button
                  title="Aç / yönet"
                  onPress={() => onOpen(campaign)}
                  disabled={disabled}
                  variant="ghost"
                  compact
                />
              </View>
            </View>
          ))}
          {visibleCount < campaigns.length ? (
            <Button
              title={`Daha fazla göster (${campaigns.length - visibleCount})`}
              onPress={() => setVisibleCount((current) => Math.min(current + 8, campaigns.length))}
              disabled={disabled}
              variant="ghost"
              compact
            />
          ) : null}
        </View>
      )}
    </Card>
  );
}
