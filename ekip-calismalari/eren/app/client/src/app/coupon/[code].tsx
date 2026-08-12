import { useLocalSearchParams } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Platform, Share, StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '@/api/client';
import type { JsonNumber, PublicCoupon } from '@/api/types';
import {
  Button,
  Card,
  Notice,
  PageShell,
  PublicHeader,
  StatusBadge,
} from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';
import { formatLongDate, formatMoney } from '@/utils/formatters';

function percentage(value: JsonNumber): string {
  return Number(value).toLocaleString('tr-TR');
}

const statusText = {
  active: 'Kullanıma açık',
  scheduled: 'Yakında başlayacak',
  ended: 'Kampanya sona erdi',
};

export default function PublicCouponScreen() {
  const params = useLocalSearchParams<{ code?: string | string[] }>();
  const code = Array.isArray(params.code) ? params.code[0] : params.code;
  return <PublicCouponContent key={code ?? 'missing-code'} code={code} />;
}

function PublicCouponContent({ code }: { code?: string }) {
  const requestGeneration = useRef(0);
  const countedCode = useRef<string | null>(null);
  const countingCode = useRef<string | null>(null);
  const [coupon, setCoupon] = useState<PublicCoupon | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [shareFeedback, setShareFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (!code) return;
    const generation = ++requestGeneration.current;
    let cancelled = false;
    const couponCode = code;

    async function loadCoupon(initial: boolean) {
      try {
        const result = await api.publicCoupon(couponCode);
        if (cancelled || requestGeneration.current !== generation) return;
        setCoupon(result);
        setError(null);
        if (countedCode.current !== couponCode && countingCode.current !== couponCode) {
          countingCode.current = couponCode;
          void api
            .countCouponView(couponCode)
            .then(() => {
              countedCode.current = couponCode;
            })
            .catch(() => undefined)
            .finally(() => {
              if (countingCode.current === couponCode) countingCode.current = null;
            });
        }
      } catch (reason) {
        if (cancelled || requestGeneration.current !== generation) return;
        if (initial) {
          setCoupon(null);
          setError(reason instanceof ApiError ? reason.message : 'Kupon görüntülenemedi.');
        } else {
          setError('Kupon durumu yenilenemedi; gösterilen bilgiler son başarılı kontrolden kaldı.');
        }
      } finally {
        if (initial && !cancelled && requestGeneration.current === generation) setLoading(false);
      }
    }

    void loadCoupon(true);
    const statusRefresh = setInterval(() => void loadCoupon(false), 30_000);
    return () => {
      cancelled = true;
      clearInterval(statusRefresh);
    };
  }, [code]);

  async function shareCoupon() {
    if (!coupon) return;
    setShareFeedback(null);
    try {
      await Share.share({
        title: `${coupon.product_name} kampanyası`,
        message: coupon.public_link,
        url: coupon.public_link,
      });
    } catch {
      if (Platform.OS === 'web' && typeof navigator !== 'undefined' && navigator.clipboard) {
        try {
          await navigator.clipboard.writeText(coupon.public_link);
          setShareFeedback('Paylaşım penceresi açılamadı; bağlantı panoya kopyalandı.');
          return;
        } catch {
          // The selectable normal link below remains the final fallback.
        }
      }
      setShareFeedback('Paylaşım bu cihazda desteklenmiyor. Aşağıdaki bağlantıyı seçip kopyalayabilirsin.');
    }
  }

  return (
    <PageShell maxWidth={620}>
      <PublicHeader />
      {code && loading ? <ActivityIndicator color={palette.primary} size="large" /> : null}
      {!code ? <Notice kind="danger">Kupon bağlantısı eksik.</Notice> : null}
      {error ? <Notice kind="danger">{error}</Notice> : null}
      {coupon ? (
        <Card style={styles.couponCard}>
          <View style={styles.statusRow}>
            <StatusBadge
              tone={coupon.is_redeemable ? 'primary' : 'muted'}
              uppercase
              accessibilityLiveRegion="polite">
              {statusText[coupon.status]}
            </StatusBadge>
            <Text style={styles.business}>{coupon.business_name}</Text>
          </View>
          <View style={styles.hero}>
            <Text style={styles.eyebrow}>DİJİTAL KUPON</Text>
            <Text style={styles.product}>{coupon.product_name}</Text>
            <Text style={styles.discount}>
              {coupon.discount_type === 'fixed_amount'
                ? `${formatMoney(coupon.discount_amount)} indirim`
                : `%${percentage(coupon.discount_percentage)} indirim`}
            </Text>
          </View>
          <View style={styles.priceBox}>
            <Text style={styles.oldPrice}>{formatMoney(coupon.original_price)}</Text>
            <Text style={styles.newPrice}>{formatMoney(coupon.discounted_price)}</Text>
            <Text style={styles.saving}>{formatMoney(coupon.discount_amount)} cebinde kalır</Text>
          </View>
          <View style={styles.dates}>
            <View style={styles.dateItem}><Text style={styles.dateLabel}>Başlangıç</Text><Text style={styles.dateValue}>{formatLongDate(coupon.campaign_start)}</Text></View>
            <View style={styles.dateItem}><Text style={styles.dateLabel}>Bitiş</Text><Text style={styles.dateValue}>{formatLongDate(coupon.campaign_end)}</Text></View>
          </View>
          {coupon.is_redeemable ? (
            <Notice kind="success">Kuponu kasada işletme görevlisine göster. Kullanım kaydı görevli tarafından onaylanacaktır.</Notice>
          ) : (
            <Notice>{coupon.status === 'scheduled' ? 'Kampanya başladığında bu bağlantı otomatik olarak kullanıma açılır.' : 'Bu bağlantı kampanya geçmişi için görüntülenebilir ancak artık kullanılamaz.'}</Notice>
          )}
          <Button title="Bağlantıyı paylaş" onPress={() => void shareCoupon()} variant="secondary" />
          {shareFeedback ? <Notice>{shareFeedback}</Notice> : null}
          <Text accessibilityLabel="Kampanyanın normal bağlantısı" selectable style={styles.link}>{coupon.public_link}</Text>
        </Card>
      ) : null}
    </PageShell>
  );
}

const styles = StyleSheet.create({
  couponCard: { overflow: 'hidden' },
  statusRow: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: spacing.md },
  business: { color: palette.inkMuted, fontSize: 12, fontWeight: '800' },
  hero: { alignItems: 'center', gap: spacing.sm, paddingVertical: spacing.xl },
  eyebrow: { color: palette.accent, fontWeight: '900', fontSize: 11, letterSpacing: 1.5 },
  product: { color: palette.ink, fontWeight: '900', fontSize: 30, textAlign: 'center' },
  discount: { color: palette.primary, fontWeight: '900', fontSize: 20 },
  priceBox: { alignItems: 'center', padding: spacing.xl, borderRadius: radius.lg, backgroundColor: palette.primarySoft },
  oldPrice: { color: palette.inkMuted, fontSize: 16, textDecorationLine: 'line-through' },
  newPrice: { color: palette.primaryDark, fontSize: 42, fontWeight: '900' },
  saving: { color: palette.success, fontSize: 12, fontWeight: '800' },
  dates: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  dateItem: { flex: 1, minWidth: 180, padding: spacing.lg, borderWidth: 1, borderColor: palette.line, borderRadius: radius.md, gap: spacing.xs },
  dateLabel: { color: palette.inkMuted, fontSize: 11, fontWeight: '900' },
  dateValue: { color: palette.ink, fontSize: 12, fontWeight: '700' },
  link: { color: palette.primary, fontSize: 12, textAlign: 'center', textDecorationLine: 'underline' },
});
