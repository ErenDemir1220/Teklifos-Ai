import { StyleSheet, Text, View } from 'react-native';

import {
  ActionRow,
  Button,
  Card,
  InteractiveCard,
  Metric,
  MetricGrid,
  Notice,
  PageSection,
  SectionTitle,
  StatusBadge,
  type StatusBadgeTone,
} from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';

export type ShowcaseTarget = 'campaign' | 'team' | 'history' | 'settings' | 'plans' | 'activity';

type FeatureStatus = 'Canlı arayüz' | 'Ön izleme' | 'Entegrasyon hazır' | 'Yol haritası';

interface FeatureShowcaseProps {
  planCode: string;
  roleLabel: string;
  aiEnabled: boolean;
  emailVerified: boolean;
  phoneVerified: boolean;
  productCount: number;
  campaignCount: number;
  publishedCount: number;
  teamMemberCount: number;
  analysisCount: number;
  activityCount: number;
  trainingConsentGranted: boolean | null;
  demoAnalysisAvailable: boolean;
  onNavigate(target: ShowcaseTarget): void;
}

interface TourStep {
  number: string;
  title: string;
  detail: string;
  target: ShowcaseTarget;
}

interface Capability {
  group: string;
  title: string;
  detail: string;
  status: FeatureStatus;
  target: ShowcaseTarget;
}

const tourSteps: TourStep[] = [
  {
    number: '01',
    title: 'Ürünü ve görseli hazırla',
    detail: 'Fiyat, maliyet, stok, ürün sınırları, kamera/galeri ve görsel sürümleri.',
    target: 'campaign',
  },
  {
    number: '02',
    title: 'AI analizini çalıştır',
    detail: 'Hızlı veya detaylı analiz; kalite skorları, geçmiş ve güvenli ön izleme.',
    target: 'campaign',
  },
  {
    number: '03',
    title: 'Kampanya kararını karşılaştır',
    detail: 'Amaç sırası, kâr hedefi, indirim sınırı, ana öneri ve iki alternatif.',
    target: 'campaign',
  },
  {
    number: '04',
    title: 'İşletme kararını uygula',
    detail: 'Sistem önerisini seç veya yüzde/sabit TL manuel override ile değiştir.',
    target: 'campaign',
  },
  {
    number: '05',
    title: 'QR ve bağlantıyla yayınla',
    detail: 'Tek kampanyaya bağlı QR, yedek link ve hazır kanal metinleri.',
    target: 'history',
  },
  {
    number: '06',
    title: 'Sonucu ekipçe takip et',
    detail: 'Satış, ciro, kupon kullanımı, geçmiş ve rol tabanlı ortak işletme havuzu.',
    target: 'team',
  },
  {
    number: '07',
    title: 'Plan ve limitleri karşılaştır',
    detail: 'Ücretsiz/premium faydaları, kullanım sayaçları ve hazır ödeme yol haritası.',
    target: 'plans',
  },
  {
    number: '08',
    title: 'Denetim kaydını göster',
    detail: 'Ürün ve ekip işlemlerini aktör ve zaman bilgisiyle canlı hareket akışında izle.',
    target: 'activity',
  },
];

const capabilities: Capability[] = [
  {
    group: 'HESAP & PLAN',
    title: 'Bireysel veya işletme kaydı',
    detail: 'E-posta doğrulama, işletme telefonu, cihaz güvenliği ve çoklu işletme geçişi.',
    status: 'Canlı arayüz',
    target: 'settings',
  },
  {
    group: 'HESAP & GÜVENLİK',
    title: 'E-posta, telefon ve kayıt güvenliği',
    detail: 'Tek kullanımlık doğrulamalar, Turnstile, kalıcı cihaz kimliği, hız sınırı ve geçici e-posta koruması.',
    status: 'Canlı arayüz',
    target: 'settings',
  },
  {
    group: 'İŞLETME HAVUZU',
    title: 'Bir hesapla birden fazla işletme',
    detail: 'Aynı kullanıcı hesabı, yetkili olduğu işletmeler arasında veri karıştırmadan geçiş yapabilir.',
    status: 'Canlı arayüz',
    target: 'settings',
  },
  {
    group: 'İŞLETME HAVUZU',
    title: 'Bireysel hesaptan işletme oluşturma',
    detail: 'Bireysel kullanıcıların daha sonra kendi işletme havuzunu açacağı akış backend yol haritasındadır.',
    status: 'Yol haritası',
    target: 'settings',
  },
  {
    group: 'ÜRÜN YÖNETİMİ',
    title: 'Ortak ürün ve stok havuzu',
    detail: 'Ürün ekleme, düzenleme, güvenli silme, fiyat, maliyet, stok ve ürün bazlı sınırlar.',
    status: 'Canlı arayüz',
    target: 'campaign',
  },
  {
    group: 'GÖRSEL ZEKA',
    title: 'Kamera, galeri ve sürüm geçmişi',
    detail: 'Güvenli yükleme, EXIF temizleme, değişmez görsel sürümleri ve analiz geçmişi.',
    status: 'Canlı arayüz',
    target: 'campaign',
  },
  {
    group: 'GÖRSEL ZEKA',
    title: 'Canlı CV ve ML sağlayıcı zinciri',
    detail: 'Görsel önce doğrulanmış CV çıktısına, ardından kampanya tahmin servisine bağlanır; servis hatasında güvenli ön izleme döner.',
    status: 'Entegrasyon hazır',
    target: 'campaign',
  },
  {
    group: 'GÖRSEL ZEKA',
    title: 'Hızlı ve detaylı analiz',
    detail: 'Kalite, ışık, netlik ve ürün görünürlüğü skorları; servis yoksa açıkça etiketli ön izleme.',
    status: 'Ön izleme',
    target: 'campaign',
  },
  {
    group: 'KAMPANYA MOTORU',
    title: 'Birden fazla kampanya amacı',
    detail: 'Stok eritme, kâr, satış ve dengeli amaçları kullanıcı önceliğine göre puanlar.',
    status: 'Canlı arayüz',
    target: 'campaign',
  },
  {
    group: 'KAMPANYA MOTORU',
    title: 'Ayarlanabilir ekonomik sınırlar',
    detail: '−%50/+%100 kâr hedefi, %0–100 otomatik indirim sınırı ve ürün/genel ayar önceliği.',
    status: 'Canlı arayüz',
    target: 'settings',
  },
  {
    group: 'KARAR DESTEĞİ',
    title: 'Ana öneri ve alternatifler',
    detail: 'Yeni fiyat, indirim, birim kâr, karar puanı ve tahmini ek ciro aynı ölçülerle karşılaştırılır.',
    status: 'Canlı arayüz',
    target: 'campaign',
  },
  {
    group: 'KARAR DESTEĞİ',
    title: 'Manuel karar kontrolü',
    detail: 'Kullanıcı yüzde veya sabit TL indirimle sistemi geçersiz kılabilir; özgün öneri korunur.',
    status: 'Canlı arayüz',
    target: 'campaign',
  },
  {
    group: 'ZAMAN & KANAL',
    title: 'Otomatik zaman ve kanal önerisi',
    detail: 'Paylaşım, başlangıç ve bitiş zamanı ile kanal önerisi ML sözleşmesinden karar kartına gelir.',
    status: 'Entegrasyon hazır',
    target: 'campaign',
  },
  {
    group: 'YAYIN',
    title: 'QR kupon ve normal bağlantı',
    detail: 'QR okunamazsa aynı herkese açık kupon yedek bağlantıdan açılır; iki yol aynı sayacı kullanır.',
    status: 'Canlı arayüz',
    target: 'history',
  },
  {
    group: 'YAYIN',
    title: 'Müşteriye açık dijital kupon',
    detail: 'Giriş gerektirmeyen sayfa kampanya durumunu, indirimi, tarihleri ve paylaşılabilir normal bağlantıyı gösterir.',
    status: 'Canlı arayüz',
    target: 'history',
  },
  {
    group: 'YAYIN',
    title: 'Instagram, WhatsApp ve web metinleri',
    detail: 'Hazır kampanya metinleri cihaz paylaşım menüsüne gönderilir; doğrudan platform API yayını sonraki aşamadır.',
    status: 'Yol haritası',
    target: 'history',
  },
  {
    group: 'ÖLÇÜM',
    title: 'Kampanya performansı',
    detail: 'Görüntülenme, kasada kullanım, gerçek satış, ciro ve işletme notu tek kampanyada saklanır.',
    status: 'Canlı arayüz',
    target: 'history',
  },
  {
    group: 'EKİP',
    title: 'Admin, düzenleyici ve görüntüleyici',
    detail: 'Davet, rol değiştirme, erişim kaldırma, yöneticilik devri ve bekleyen davet yönetimi.',
    status: 'Canlı arayüz',
    target: 'team',
  },
  {
    group: 'EKİP',
    title: 'Davet e-postasının otomatik gönderimi',
    detail: 'Güvenli davet bağlantısı hazır ve paylaşılabilir; otomatik e-posta teslimat sağlayıcısı sonraki entegrasyondur.',
    status: 'Entegrasyon hazır',
    target: 'team',
  },
  {
    group: 'DENETİM',
    title: 'İşletme hareket günlüğü',
    detail: 'Ürün ve ekip değişiklikleri aktör, zaman, varlık ve işlem ayrıntılarıyla kalıcı olarak listelenir.',
    status: 'Canlı arayüz',
    target: 'activity',
  },
  {
    group: 'ABONELİK',
    title: 'Ücretsiz ve premium limit altyapısı',
    detail: 'Ürün, kampanya, analiz, aktif QR, ekip ve geçmiş sınırları plan bazında izlenir.',
    status: 'Canlı arayüz',
    target: 'plans',
  },
  {
    group: 'ABONELİK',
    title: 'Plan karşılaştırma ekranı',
    detail: 'Ürün, kampanya, analiz, QR, ekip ve geçmiş sınırları backend plan tanımlarından canlı karşılaştırılır.',
    status: 'Canlı arayüz',
    target: 'plans',
  },
  {
    group: 'ABONELİK',
    title: 'Premium ödeme ve otomatik yükseltme',
    detail: 'Paket ve limit mimarisi hazırdır; ödeme sağlayıcısı ve tahsilat akışı henüz bağlı değildir.',
    status: 'Yol haritası',
    target: 'plans',
  },
  {
    group: 'VERİ & İZİN',
    title: 'Model geliştirme izni',
    detail: 'Varsayılan kapalı, açık onaylı ve geri alınabilir izin; normal analiz kullanımından bağımsızdır.',
    status: 'Canlı arayüz',
    target: 'settings',
  },
  {
    group: 'DAYANIKLILIK',
    title: 'Güvenli tekrar ve servis kesintisi',
    detail: 'Idempotency, ayrı timeout değerleri, audit kayıtları ve güvenli cache/ön izleme davranışı.',
    status: 'Entegrasyon hazır',
    target: 'campaign',
  },
];

function statusTone(status: FeatureStatus): StatusBadgeTone {
  if (status === 'Canlı arayüz') return 'success';
  if (status === 'Ön izleme') return 'warning';
  if (status === 'Entegrasyon hazır') return 'info';
  return 'danger';
}

export function FeatureShowcase({
  planCode,
  roleLabel: currentRoleLabel,
  aiEnabled,
  emailVerified,
  phoneVerified,
  productCount,
  campaignCount,
  publishedCount,
  teamMemberCount,
  analysisCount,
  activityCount,
  trainingConsentGranted,
  demoAnalysisAvailable,
  onNavigate,
}: FeatureShowcaseProps) {
  return (
    <PageSection>
      <Card style={styles.heroCard}>
        <View style={styles.heroCopy}>
          <Text style={styles.eyebrow}>ESNAFOS AI · ÜRÜN VİTRİNİ</Text>
          <Text style={styles.heroTitle}>Bir kampanyanın bütün yaşam döngüsü tek yerde</Text>
          <Text style={styles.heroDescription}>
            Ürün ve görselden başlayıp AI kararına, işletme onayına, QR yayınına,
            performans ölçümüne, ekip çalışmasına, planlara ve denetim kayıtlarına kadar bütün yetenekleri bu ekrandan gezebilirsin.
          </Text>
          <ActionRow gap="md">
            <Button title="Canlı kampanya akışını aç" onPress={() => onNavigate('campaign')} />
            <Button title="Ekip havuzunu göster" onPress={() => onNavigate('team')} variant="secondary" />
            <Button title="Planları karşılaştır" onPress={() => onNavigate('plans')} variant="secondary" />
          </ActionRow>
        </View>
        <View style={styles.heroSummary}>
          <Text style={styles.summaryLabel}>HESAP DURUMU</Text>
          <Text style={styles.summaryValue}>{aiEnabled ? 'AI hakları aktif' : 'Doğrulama bekleniyor'}</Text>
          <Text style={styles.summaryText}>{planCode.toLocaleUpperCase('tr-TR')} plan · {currentRoleLabel}</Text>
          <View style={styles.summaryDivider} />
          <Text style={styles.summaryText}>
            {demoAnalysisAvailable ? 'Ön izleme analizi kullanılabilir.' : 'Canlı sağlayıcı sözleşmesi hazır.'}
          </Text>
        </View>
      </Card>

      <MetricGrid>
        <Metric label="ÜRÜN" value={productCount} accent />
        <Metric label="KAMPANYA" value={campaignCount} />
        <Metric label="YAYINDA" value={publishedCount} />
        <Metric label="EKİP" value={teamMemberCount} />
        <Metric label="YÜKLÜ ANALİZ" value={analysisCount} />
        <Metric label="HAREKET" value={activityCount} />
      </MetricGrid>

      <Card>
        <SectionTitle
          eyebrow="8 ADIMDA KAMPANYA YÖNETİMİ"
          title="Uçtan uca kampanya yönetimi"
          description="Kartlardan ilgili çalışma alanına geçebilir, kampanyanın tüm adımlarını tek yerden yönetebilirsin."
        />
        <View style={styles.tourGrid}>
          {tourSteps.map((step) => (
            <InteractiveCard
              key={step.number}
              accessibilityLabel={`${step.number}. adım: ${step.title}`}
              onPress={() => onNavigate(step.target)}
              style={styles.tourCard}>
              <View style={styles.stepNumber}><Text style={styles.stepNumberText}>{step.number}</Text></View>
              <View style={styles.tourCopy}>
                <Text style={styles.tourTitle}>{step.title}</Text>
                <Text style={styles.tourDetail}>{step.detail}</Text>
              </View>
              <Text style={styles.openMark}>→</Text>
            </InteractiveCard>
          ))}
        </View>
      </Card>

      <Card>
        <SectionTitle
          eyebrow="TÜM ÖZELLİKLER"
          title="Çalışan, ön izleme ve sıradaki entegrasyonlar"
          description="Her yeteneğin kullanılabilirlik durumu açıkça gösterilir."
        />
        <View style={styles.legendRow}>
          {(['Canlı arayüz', 'Ön izleme', 'Entegrasyon hazır', 'Yol haritası'] as FeatureStatus[]).map((status) => (
            <StatusBadge key={status} tone={statusTone(status)} uppercase>{status}</StatusBadge>
          ))}
        </View>
        <View style={styles.capabilityGrid}>
          {capabilities.map((capability) => (
            <InteractiveCard
              key={`${capability.group}-${capability.title}`}
              accessibilityLabel={`${capability.title}, ${capability.status}`}
              onPress={() => onNavigate(capability.target)}
              style={styles.capabilityCard}>
              <View style={styles.capabilityHeader}>
                <Text style={styles.capabilityGroup}>{capability.group}</Text>
                <StatusBadge tone={statusTone(capability.status)} uppercase>
                  {capability.status}
                </StatusBadge>
              </View>
              <Text style={styles.capabilityTitle}>{capability.title}</Text>
              <Text style={styles.capabilityDetail}>{capability.detail}</Text>
              <Text style={styles.capabilityLink}>İlgili ekranı aç →</Text>
            </InteractiveCard>
          ))}
        </View>
      </Card>

      <Card>
        <SectionTitle
          eyebrow="HESAP & VERİ SAĞLIĞI"
          title="Hesap ve sistem durumu"
          description="Bu göstergeler mevcut hesabın doğrulama, erişim ve veri durumunu yansıtır."
        />
        <View style={styles.healthGrid}>
          <HealthItem label="E-posta" ready={emailVerified} readyText="Doğrulandı" pendingText="Doğrulama gerekli" />
          <HealthItem label="İşletme telefonu" ready={phoneVerified} readyText="Doğrulandı" pendingText="Plan durumuna göre gerekli" />
          <HealthItem label="AI özellikleri" ready={aiEnabled} readyText="Etkin" pendingText="Doğrulama bekliyor" />
          <HealthItem
            label="Model geliştirme izni"
            ready={trainingConsentGranted === true}
            readyText="İsteğe bağlı izin açık"
            pendingText={trainingConsentGranted === null ? 'Durum yükleniyor' : 'Kapalı — normal kullanım etkilenmez'}
          />
        </View>
        <Notice>
          Önerilen çalışma sırası: ürününü hazırla, analiz ve kampanya önerisini oluştur, kararını yayınla; ardından ekip, plan ve hareket kayıtlarını yönet.
        </Notice>
      </Card>
    </PageSection>
  );
}

function HealthItem({
  label,
  ready,
  readyText,
  pendingText,
}: {
  label: string;
  ready: boolean;
  readyText: string;
  pendingText: string;
}) {
  return (
    <View style={styles.healthItem}>
      <View style={[styles.healthDot, ready ? styles.healthDotReady : styles.healthDotPending]} />
      <View style={styles.healthCopy}>
        <Text style={styles.healthLabel}>{label}</Text>
        <Text style={styles.healthValue}>{ready ? readyText : pendingText}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  heroCard: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.xxl,
    backgroundColor: palette.primaryDark,
    borderColor: palette.primaryDark,
  },
  heroCopy: { flex: 2, minWidth: 280, gap: spacing.lg },
  eyebrow: { color: '#A9D4C0', fontSize: 10, fontWeight: '900', letterSpacing: 1.4 },
  heroTitle: { color: palette.white, fontSize: 30, lineHeight: 36, fontWeight: '900', maxWidth: 650 },
  heroDescription: { color: '#DCEDE5', fontSize: 14, lineHeight: 22, maxWidth: 680 },
  heroSummary: {
    flex: 1,
    minWidth: 230,
    gap: spacing.sm,
    padding: spacing.xl,
    borderRadius: radius.lg,
    backgroundColor: '#FFFFFF14',
    borderWidth: 1,
    borderColor: '#FFFFFF2E',
  },
  summaryLabel: { color: '#A9D4C0', fontSize: 9, fontWeight: '900', letterSpacing: 1.2 },
  summaryValue: { color: palette.white, fontSize: 22, lineHeight: 28, fontWeight: '900' },
  summaryText: { color: '#DCEDE5', fontSize: 12, lineHeight: 18 },
  summaryDivider: { height: 1, marginVertical: spacing.sm, backgroundColor: '#FFFFFF2E' },
  tourGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  tourCard: {
    flex: 1,
    flexBasis: 320,
    minWidth: 280,
    minHeight: 126,
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: spacing.md,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.md,
    backgroundColor: palette.surface,
  },
  stepNumber: {
    width: 42,
    height: 42,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.md,
    backgroundColor: palette.primary,
  },
  stepNumberText: { color: palette.white, fontSize: 13, fontWeight: '900' },
  tourCopy: { flex: 1, gap: spacing.xs },
  tourTitle: { color: palette.ink, fontSize: 15, fontWeight: '900' },
  tourDetail: { color: palette.inkMuted, fontSize: 12, lineHeight: 18 },
  openMark: { color: palette.accent, fontSize: 20, fontWeight: '900' },
  legendRow: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  capabilityGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  capabilityCard: {
    flex: 1,
    flexBasis: 320,
    minWidth: 270,
    minHeight: 190,
    gap: spacing.sm,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.md,
    backgroundColor: palette.surface,
  },
  capabilityHeader: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: spacing.sm },
  capabilityGroup: { color: palette.accent, fontSize: 9, fontWeight: '900', letterSpacing: 1.1 },
  capabilityTitle: { color: palette.ink, fontSize: 16, lineHeight: 21, fontWeight: '900' },
  capabilityDetail: { flex: 1, color: palette.inkMuted, fontSize: 12, lineHeight: 18 },
  capabilityLink: { color: palette.primary, fontSize: 11, fontWeight: '900' },
  healthGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  healthItem: {
    flex: 1,
    minWidth: 210,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    padding: spacing.lg,
    borderRadius: radius.md,
    backgroundColor: palette.surface,
  },
  healthDot: { width: 12, height: 12, borderRadius: radius.pill },
  healthDotReady: { backgroundColor: palette.success },
  healthDotPending: { backgroundColor: palette.accent },
  healthCopy: { flex: 1, gap: spacing.xs },
  healthLabel: { color: palette.ink, fontSize: 12, fontWeight: '900' },
  healthValue: { color: palette.inkMuted, fontSize: 11, lineHeight: 16 },
});
