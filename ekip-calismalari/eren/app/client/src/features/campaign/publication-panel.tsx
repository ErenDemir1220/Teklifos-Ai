import { useState } from 'react';
import { Linking, Platform, Share, Text, View } from 'react-native';
import { Image } from 'expo-image';

import type { CampaignPerformance, CampaignPublication } from '@/api/types';
import {
  ActionRow,
  Button,
  Card,
  Field,
  Metric,
  MetricGrid,
  Notice,
  SectionTitle,
} from '@/ui/components';

import { styles } from './campaign-workspace.styles';
import { money } from './campaign-workspace-utils';

interface PerformanceForm {
  sold: string;
  revenue: string;
  notes: string;
}

interface PublicationPanelProps {
  publication: CampaignPublication;
  performance: CampaignPerformance;
  form: PerformanceForm;
  onFormChange(value: PerformanceForm): void;
  onRedeem(action: 'redeem' | 'reverse'): void;
  onSave(): void;
  canEdit: boolean;
  loading: boolean;
  disabled: boolean;
}

async function copyOnWeb(value: string): Promise<boolean> {
  if (Platform.OS !== 'web' || typeof navigator === 'undefined' || !navigator.clipboard) {
    return false;
  }
  try {
    await navigator.clipboard.writeText(value);
    return true;
  } catch {
    return false;
  }
}

export function PublicationPanel({
  publication,
  performance,
  form,
  onFormChange,
  onRedeem,
  onSave,
  canEdit,
  loading,
  disabled,
}: PublicationPanelProps) {
  const statusLabel = publication.status === 'active'
    ? 'Yayında'
    : publication.status === 'scheduled'
      ? 'Planlandı'
      : 'Sona erdi';
  const [shareFeedback, setShareFeedback] = useState<string | null>(null);
  const texts = [
    ['Instagram', publication.texts.instagram],
    ['WhatsApp', publication.texts.whatsapp],
    ['Web', publication.texts.web],
  ] as const;

  async function shareContent(title: string, message: string, url?: string) {
    setShareFeedback(null);
    try {
      await Share.share({ title, message, ...(url ? { url } : {}) });
    } catch {
      const copied = await copyOnWeb(url ?? message);
      setShareFeedback(copied
        ? 'Paylaşım penceresi açılamadı; içerik panoya kopyalandı.'
        : 'Paylaşım bu cihazda desteklenmiyor. Aşağıdaki normal bağlantıyı seçip kopyalayabilirsin.');
    }
  }

  async function openPublicLink() {
    setShareFeedback(null);
    try {
      await Linking.openURL(publication.public_link);
    } catch {
      setShareFeedback(
        'Bağlantı açılamadı. Aşağıdaki normal bağlantıyı seçip tarayıcıya kopyalayabilirsin.',
      );
    }
  }

  return (
    <Card style={styles.publicationCard}>
      <SectionTitle
        eyebrow="YAYIN HAZIR"
        title="QR ve bağlantı aynı kampanyaya bağlı"
        description="QR taraması ve normal link, aynı kupon sayfasına gider; performans sayıları tek kampanyada birleşir."
      />
      <View style={styles.publicationStatus}>
        <Text accessibilityLiveRegion="polite" style={styles.publicationStatusText}>
          {statusLabel}
        </Text>
      </View>
      <View style={styles.qrWrap}>
        <Image
          source={publication.qr_image_url}
          style={styles.qrImage}
          contentFit="contain"
          accessibilityLabel="Kampanya QR kodu"
        />
        <Text style={styles.qrHint}>
          QR görselini dijital veya basılı kampanya materyallerinde kullanabilirsin.
        </Text>
      </View>
      <View style={styles.linkBox}>
        <Text style={styles.miniLabel}>NORMAL BAĞLANTI</Text>
        <Text selectable style={styles.publicLink}>{publication.public_link}</Text>
        <ActionRow>
          <Button
            title="Bağlantıyı aç"
            onPress={() => void openPublicLink()}
            variant="secondary"
            compact
          />
          <Button
            title="Bağlantıyı paylaş"
            onPress={() => void shareContent(
              'EsnafOS AI kampanyası',
              publication.public_link,
              publication.public_link,
            )}
            variant="ghost"
            compact
          />
        </ActionRow>
        {shareFeedback ? <Notice>{shareFeedback}</Notice> : null}
      </View>

      <MetricGrid>
        <Metric label="Kupon görüntülenme" value={performance.qr_view_count} accent />
        <Metric label="Kasada kullanım" value={performance.redemption_count} />
        <Metric label="Gerçek satış" value={performance.sold_quantity} />
        <Metric label="Gerçek ciro" value={money(performance.realized_revenue)} />
      </MetricGrid>

      <View style={styles.redemptionBox}>
        <Text style={styles.reasonTitle}>Kasada kupon kullanımı</Text>
        <Text style={styles.helperText}>
          Müşteri kuponu gösterdiğinde kullanımı işaretle. Hatalı kayıt son işlem sayacından geri
          alınabilir.
        </Text>
        {canEdit ? (
          <ActionRow>
            <Button
              title="+ Kullanıldı"
              onPress={() => onRedeem('redeem')}
              loading={loading}
              disabled={disabled || publication.status !== 'active'}
            />
            <Button
              title="Son kullanımı geri al"
              onPress={() => onRedeem('reverse')}
              loading={loading}
              disabled={disabled || performance.redemption_count === 0}
              variant="ghost"
            />
          </ActionRow>
        ) : (
          <Notice>Görüntüleyici rolü kupon kullanım sayılarını değiştiremez.</Notice>
        )}
      </View>

      <View style={styles.performanceBox}>
        <Text style={styles.reasonTitle}>Manuel performans kaydı</Text>
        <View style={styles.twoColumns}>
          <View style={styles.column}>
            <Field
              label="Gerçek satış adedi"
              accessibilityLabel="Gerçek satış adedi"
              accessibilityState={{ disabled: !canEdit || disabled }}
              editable={canEdit && !disabled}
              value={form.sold}
              onChangeText={(sold) => onFormChange({ ...form, sold })}
              keyboardType="number-pad"
            />
          </View>
          <View style={styles.column}>
            <Field
              label="Kampanya cirosu (TL)"
              accessibilityLabel="Kampanya cirosu Türk lirası"
              accessibilityState={{ disabled: !canEdit || disabled }}
              editable={canEdit && !disabled}
              value={form.revenue}
              onChangeText={(revenue) => onFormChange({ ...form, revenue })}
              keyboardType="decimal-pad"
            />
          </View>
        </View>
        <Field
          label="Not"
          accessibilityLabel="Kampanya performans notu"
          accessibilityState={{ disabled: !canEdit || disabled }}
          editable={canEdit && !disabled}
          value={form.notes}
          onChangeText={(notes) => onFormChange({ ...form, notes })}
          multiline
          placeholder="Gün sonu kasa kaydı, gözlem veya açıklama"
        />
        {canEdit ? (
          <Button
            title="Performansı kaydet"
            onPress={onSave}
            loading={loading}
            disabled={disabled}
          />
        ) : null}
        <Text style={styles.helperText}>
          Tahmini ek ciro: {
            performance.estimated_additional_revenue === null
              ? 'hesaplanamadı'
              : money(performance.estimated_additional_revenue)
          }
        </Text>
      </View>

      <View style={styles.textsBox}>
        <Text style={styles.reasonTitle}>Hazır kampanya metinleri</Text>
        {texts.map(([channel, text]) => (
          <View key={channel} style={styles.channelText}>
            <Text style={styles.channelLabel}>{channel}</Text>
            <Text selectable style={styles.channelBody}>{text}</Text>
            <Button
              title={`${channel} metnini paylaş`}
              onPress={() => void shareContent(`${channel} kampanya metni`, text)}
              variant="ghost"
              compact
            />
          </View>
        ))}
      </View>
    </Card>
  );
}
