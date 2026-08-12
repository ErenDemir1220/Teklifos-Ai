import { useState } from 'react';
import {
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { ApiError, API_URL } from '@/api/client';
import type { RegistrationType } from '@/api/types';
import { useSession } from '@/auth/session-context';
import {
  Button,
  Card,
  Choice,
  Field,
  FormSection,
  Notice,
  PublicHeader,
  SectionTitle,
  SegmentedControl,
} from '@/ui/components';
import { maxContentWidth, palette, spacing } from '@/ui/theme';
import { TurnstileChallenge } from './turnstile-challenge';

type AuthMode = 'login' | 'register';

interface AuthScreenProps {
  initialMode?: AuthMode;
  contextMessage?: string;
}

const turnstileSiteKey = process.env.EXPO_PUBLIC_TURNSTILE_SITE_KEY?.trim() ?? '';
const turnstileAction = process.env.EXPO_PUBLIC_TURNSTILE_ACTION?.trim() || 'register';
const turnstileOrigin =
  process.env.EXPO_PUBLIC_TURNSTILE_ORIGIN?.trim() ||
  process.env.EXPO_PUBLIC_WEB_URL?.trim() ||
  API_URL;

export function AuthScreen({ initialMode = 'login', contextMessage }: AuthScreenProps = {}) {
  const { login, register } = useSession();
  const { width } = useWindowDimensions();
  const compact = width < 760;
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [registrationType, setRegistrationType] = useState<RegistrationType>('business');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [businessName, setBusinessName] = useState('');
  const [sector, setSector] = useState('');
  const [city, setCity] = useState('');
  const [phone, setPhone] = useState('+90');
  const [captchaToken, setCaptchaToken] = useState<string | null>(null);
  const [captchaError, setCaptchaError] = useState<string | null>(null);
  const [captchaResetKey, setCaptchaResetKey] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function changeMode(nextMode: AuthMode) {
    setMode(nextMode);
    setError(null);
    if (nextMode === 'register') {
      setCaptchaToken(null);
      setCaptchaError(null);
      setCaptchaResetKey((current) => current + 1);
    }
  }

  async function submit() {
    setLoading(true);
    setError(null);
    try {
      if (mode === 'login') {
        await login(email.trim(), password);
      } else {
        await register({
          email: email.trim(),
          password,
          display_name: displayName.trim(),
          registration_type: registrationType,
          ...(captchaToken ? { captcha_token: captchaToken } : {}),
          ...(registrationType === 'business'
            ? {
                business_name: businessName.trim(),
                business_sector: sector.trim(),
                business_city: city.trim(),
                phone_number: phone.replace(/\s/g, ''),
              }
            : {}),
        });
      }
    } catch (reason) {
      if (mode === 'register') {
        setCaptchaToken(null);
        setCaptchaResetKey((current) => current + 1);
      }
      if (reason instanceof ApiError && reason.code === 'CAPTCHA_REQUIRED' && !turnstileSiteKey) {
        setError(
          'Kayıt için güvenlik doğrulaması gerekiyor; EXPO_PUBLIC_TURNSTILE_SITE_KEY yapılandırılmamış.',
        );
      } else {
        setError(reason instanceof ApiError ? reason.message : 'Beklenmeyen bir hata oluştu.');
      }
    } finally {
      setLoading(false);
    }
  }

  const normalizedPhone = phone.replace(/\s/g, '');
  const canSubmit =
    email.trim().length > 3 &&
    password.length >= (mode === 'register' ? 8 : 1) &&
    (mode === 'login' ||
      (displayName.trim().length >= 2 &&
        (!turnstileSiteKey || Boolean(captchaToken)) &&
        (registrationType === 'individual' ||
          (businessName.trim().length >= 2 &&
            sector.trim().length >= 2 &&
            city.trim().length >= 2 &&
            /^\+[1-9]\d{7,14}$/.test(normalizedPhone)))));

  return (
    <SafeAreaView style={styles.safeArea}>
      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView
          contentContainerStyle={[styles.page, compact && styles.pageCompact]}
          keyboardShouldPersistTaps="handled">
          <View style={[styles.shell, !compact && styles.shellDesktop, compact && styles.shellCompact]}>
            <View style={[styles.intro, compact && styles.introCompact]}>
              <PublicHeader />
              <View style={styles.heroCopy}>
                <Text style={styles.kicker}>TEKNİK SERVİS YÖNETİM SİSTEMİ</Text>
                <Text style={[styles.heroTitle, compact && styles.heroTitleCompact]}>
                  Servis talebini{`\n`}kayıptan sonuca kadar yönet.
                </Text>
                <Text style={styles.heroText}>
                  Müşteri, cihaz ve arıza bilgilerini tek akışta kaydet; ekip erişimini ve servis
                  sürecini aynı işletme alanından takip et.
                </Text>
              </View>
              <View style={styles.featureGrid}>
                {[
                  ['01', 'Düzenli talep kaydı', 'Müşteri ve cihaz bilgilerini eksiksiz tut.'],
                  ['02', 'Güvenlik önce', 'Risk beyanlarını servis başlamadan kaydet.'],
                  ['03', 'Tek hesap, tüm cihazlar', 'Web ve mobil aynı servis alanını kullanır.'],
                ].map(([number, title, detail]) => (
                  <View key={number} style={styles.feature}>
                    <Text style={styles.featureNumber}>{number}</Text>
                    <View style={styles.featureText}>
                      <Text style={styles.featureTitle}>{title}</Text>
                      <Text style={styles.featureDetail}>{detail}</Text>
                    </View>
                  </View>
                ))}
              </View>
            </View>

            <Card style={[styles.authCard, compact && styles.authCardCompact]}>
              <SectionTitle
                eyebrow={mode === 'login' ? 'TEKRAR HOŞ GELDİN' : 'YENİ HESAP'}
                title={mode === 'login' ? 'İşletmene giriş yap' : 'TEKLİFOS AI’a katıl'}
                description={
                  mode === 'login'
                    ? 'Servis alanına kaldığın yerden devam et.'
                    : 'Önce hesap türünü seç; gereksiz işletme alanı oluşturmayalım.'
                }
              />

              {contextMessage ? <Notice>{contextMessage}</Notice> : null}

              <SegmentedControl
                value={mode}
                options={[
                  { value: 'login', label: 'Giriş' },
                  { value: 'register', label: 'Kayıt ol' },
                ]}
                onChange={changeMode}
              />

              {mode === 'register' ? (
                <FormSection>
                  <Choice
                    title="İşletme hesabı"
                    subtitle="Kendi işletme havuzumu ve ücretsiz planımı oluştur."
                    selected={registrationType === 'business'}
                    onPress={() => setRegistrationType('business')}
                  />
                  <Choice
                    title="Bireysel hesap"
                    subtitle="Şimdilik yalnızca hesap aç; daha sonra bir işletmeye davetle katıl."
                    selected={registrationType === 'individual'}
                    onPress={() => setRegistrationType('individual')}
                  />
                  <Field
                    label="Ad soyad"
                    value={displayName}
                    onChangeText={setDisplayName}
                    autoCapitalize="words"
                    placeholder="Eren Demir"
                  />
                </FormSection>
              ) : null}

              <Field
                label="E-posta"
                value={email}
                onChangeText={setEmail}
                autoCapitalize="none"
                keyboardType="email-address"
                autoComplete="email"
                placeholder="eren@ornek.com"
              />
              <Field
                label="Şifre"
                value={password}
                onChangeText={setPassword}
                secureTextEntry
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                placeholder={mode === 'login' ? 'Şifren' : 'En az 8 karakter'}
              />

              {mode === 'register' && registrationType === 'business' ? (
                <FormSection>
                  <Field
                    label="İşletme adı"
                    value={businessName}
                    onChangeText={setBusinessName}
                    placeholder="Mahalle Kahvesi"
                  />
                  <View style={styles.twoColumns}>
                    <View style={styles.column}>
                      <Field
                        label="Sektör"
                        value={sector}
                        onChangeText={setSector}
                        placeholder="Yeme & İçme"
                      />
                    </View>
                    <View style={styles.column}>
                      <Field
                        label="Şehir"
                        value={city}
                        onChangeText={setCity}
                        placeholder="Ankara"
                      />
                    </View>
                  </View>
                  <Field
                    label="İşletme telefonu"
                    value={phone}
                    onChangeText={setPhone}
                    keyboardType="phone-pad"
                    placeholder="+905551234567"
                    hint="E.164 biçimi: +90 ile başlayan, boşluksuz numara."
                  />
                </FormSection>
              ) : null}

              {mode === 'register' && turnstileSiteKey ? (
                <FormSection>
                  <Text style={styles.captchaLabel}>Güvenlik doğrulaması</Text>
                  <TurnstileChallenge
                    siteKey={turnstileSiteKey}
                    action={turnstileAction}
                    origin={turnstileOrigin}
                    resetKey={captchaResetKey}
                    onTokenChange={setCaptchaToken}
                    onError={setCaptchaError}
                  />
                  {captchaError ? <Notice kind="danger">{captchaError}</Notice> : null}
                  {captchaError ? (
                    <Button
                      title="Güvenlik doğrulamasını yeniden yükle"
                      variant="ghost"
                      compact
                      onPress={() => {
                        setCaptchaToken(null);
                        setCaptchaError(null);
                        setCaptchaResetKey((current) => current + 1);
                      }}
                    />
                  ) : null}
                </FormSection>
              ) : null}

              {error ? <Notice kind="danger">{error}</Notice> : null}
              <Button
                title={mode === 'login' ? 'Giriş yap' : 'Hesabımı oluştur'}
                onPress={() => void submit()}
                loading={loading}
                disabled={!canSubmit}
              />
              {__DEV__ ? <Text style={styles.apiHint}>Bağlı API: {API_URL}</Text> : null}
            </Card>
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  safeArea: { flex: 1, backgroundColor: palette.canvas },
  page: { flexGrow: 1, alignItems: 'center', justifyContent: 'center', padding: spacing.xl },
  pageCompact: { alignItems: 'stretch', paddingHorizontal: spacing.lg },
  shell: {
    maxWidth: maxContentWidth,
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.huge,
    alignItems: 'center',
  },
  shellDesktop: { width: '100%' },
  shellCompact: {
    alignSelf: 'stretch',
    flexDirection: 'column',
    alignItems: 'stretch',
    gap: spacing.xxl,
  },
  intro: { flex: 1.15, minWidth: 300, gap: spacing.huge },
  introCompact: {
    flexGrow: 0,
    flexShrink: 1,
    flexBasis: 'auto',
    minWidth: 0,
    width: 'auto',
    alignSelf: 'stretch',
    gap: spacing.xxl,
  },
  heroCopy: { gap: spacing.lg },
  kicker: { color: palette.accent, fontSize: 12, fontWeight: '900', letterSpacing: 1.5 },
  heroTitle: {
    color: palette.ink,
    fontSize: 44,
    lineHeight: 50,
    fontWeight: '900',
    letterSpacing: -1.5,
  },
  heroTitleCompact: { fontSize: 36, lineHeight: 42, letterSpacing: -1 },
  heroText: { color: palette.inkMuted, fontSize: 16, lineHeight: 25, maxWidth: 560 },
  featureGrid: { gap: spacing.lg },
  feature: { flexDirection: 'row', gap: spacing.lg, alignItems: 'center' },
  featureNumber: { color: palette.accent, fontSize: 13, fontWeight: '900', width: 28 },
  featureText: { flex: 1, gap: 2 },
  featureTitle: { color: palette.ink, fontWeight: '800', fontSize: 14 },
  featureDetail: { color: palette.inkMuted, fontSize: 12, lineHeight: 17 },
  authCard: { flex: 0.85, minWidth: 310, maxWidth: 470 },
  authCardCompact: {
    flexGrow: 0,
    flexShrink: 1,
    flexBasis: 'auto',
    minWidth: 0,
    maxWidth: '100%',
    width: 'auto',
    alignSelf: 'stretch',
  },
  twoColumns: { flexDirection: 'row', gap: spacing.md },
  column: { flex: 1 },
  captchaLabel: { color: palette.ink, fontWeight: '700', fontSize: 13 },
  apiHint: { color: palette.inkMuted, fontSize: 10, textAlign: 'center' },
});
