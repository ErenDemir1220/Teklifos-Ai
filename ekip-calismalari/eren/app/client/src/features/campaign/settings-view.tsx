import Slider from '@react-native-community/slider';
import { Text, View } from 'react-native';

import type {
  BusinessSettings,
  MembershipRole,
  ModelTrainingConsent,
} from '@/api/types';
import { Button, Card, ConfirmActionPanel, Notice, SectionTitle } from '@/ui/components';
import { palette } from '@/ui/theme';

import { SettingSwitch } from './campaign-workspace-controls';
import { styles } from './campaign-workspace.styles';
import { consentScopeLabel, shortDate } from './campaign-workspace-utils';

interface BusinessSettingsCardProps {
  role: MembershipRole;
  profitTarget: number;
  discountLimit: number;
  loading: boolean;
  disabled: boolean;
  onProfitTargetChange(value: number): void;
  onDiscountLimitChange(value: number): void;
  onSave(): void;
}

function BusinessSettingsCard({
  role,
  profitTarget,
  discountLimit,
  loading,
  disabled,
  onProfitTargetChange,
  onDiscountLimitChange,
  onSave,
}: BusinessSettingsCardProps) {
  const editable = role === 'admin' && !disabled;

  return (
    <Card style={styles.settingsCard}>
      <SectionTitle
        eyebrow="İŞLETME AYARLARI"
        title="Kampanya varsayılanları"
        description="Kampanyada özel değer seçilmezse önce ürün ayarı, ürün ayarı da yoksa buradaki genel değer kullanılır."
      />
      <View style={styles.settingsGrid}>
        <View style={styles.settingsPanel}>
          <View style={styles.sliderValueRow}>
            <View style={styles.settingsLabelWrap}>
              <Text style={styles.reasonTitle}>Genel kâr hedefi</Text>
              <Text style={styles.helperText}>Ürün maliyeti üzerinden hesaplanır.</Text>
            </View>
            <Text style={[styles.sliderValue, profitTarget < 0 && styles.negative]}>
              %{profitTarget > 0 ? '+' : ''}{profitTarget}
            </Text>
          </View>
          <Slider
            accessibilityLabel="Genel kâr hedefi"
            disabled={!editable}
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
        </View>
        <View style={styles.settingsPanel}>
          <View style={styles.sliderValueRow}>
            <View style={styles.settingsLabelWrap}>
              <Text style={styles.reasonTitle}>Otomatik indirim sınırı</Text>
              <Text style={styles.helperText}>Sistem bu oranın üzerinde otomatik karar vermez.</Text>
            </View>
            <Text style={styles.sliderValue}>%{discountLimit}</Text>
          </View>
          <Slider
            accessibilityLabel="Genel otomatik indirim sınırı"
            disabled={!editable}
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
            <Text>Önerilen %30</Text>
            <Text>%100</Text>
          </View>
        </View>
      </View>
      {profitTarget < 0 ? (
        <Notice kind="danger">
          Genel hedef zararına satışa izin veriyor. Kullanıcı kampanya öncesinde ayrıca uyarılacak.
        </Notice>
      ) : null}
      {role === 'admin' ? (
        <Button
          title="Genel ayarları kaydet"
          onPress={onSave}
          loading={loading}
          disabled={disabled}
        />
      ) : (
        <Notice>Bu değerleri yalnızca işletme yöneticisi değiştirebilir.</Notice>
      )}
    </Card>
  );
}

interface ConsentCardProps {
  consent: ModelTrainingConsent;
  role: MembershipRole;
  acknowledged: boolean;
  revokeConfirmation: boolean;
  loading: boolean;
  disabled: boolean;
  onAcknowledgedChange(value: boolean): void;
  onRequestRevoke(): void;
  onCancelRevoke(): void;
  onChange(granted: boolean): void;
}

function ConsentCard({
  consent,
  role,
  acknowledged,
  revokeConfirmation,
  loading,
  disabled,
  onAcknowledgedChange,
  onRequestRevoke,
  onCancelRevoke,
  onChange,
}: ConsentCardProps) {
  return (
    <Card>
      <SectionTitle
        eyebrow="GİZLİLİK VE İZİN"
        title="Model geliştirme tercihi"
        description="Bu izin EsnafOS AI'ın normal ürün analizi ve kampanya hizmetinden ayrıdır; uygulamayı kullanmak için zorunlu değildir."
      />
      <View style={styles.consentStatusBox}>
        <View style={[styles.statusDot, consent.granted && styles.statusDotDone]}>
          <Text style={styles.statusDotText}>{consent.granted ? '✓' : '–'}</Text>
        </View>
        <View style={styles.consentStatusText}>
          <Text style={styles.reasonTitle}>{consent.granted ? 'İzin açık' : 'İzin kapalı'}</Text>
          <Text style={styles.helperText}>
            {consent.decided_at
              ? `Son karar: ${shortDate(consent.decided_at)}`
              : 'Bu işletme için henüz izin verilmedi.'}
          </Text>
        </View>
        <View style={styles.versionBadge}>
          <Text style={styles.versionBadgeText}>{consent.policy_version}</Text>
        </View>
      </View>

      {consent.renewal_required ? (
        <Notice>
          İzin metni güncellendi. Önceki karar yeni sürüm için geçerli sayılmadı; güncel metni
          okuyup yeniden onaylayabilirsin.
        </Notice>
      ) : null}

      <View style={styles.consentNoticeBox}>
        <Text style={styles.consentNoticeText}>{consent.notice}</Text>
      </View>
      <View style={styles.consentScopes}>
        <Text style={styles.miniLabel}>İZİN KAPSAMI</Text>
        {consent.scopes.map((scope) => (
          <View key={scope} style={styles.consentScopeRow}>
            <Text style={styles.consentScopeBullet}>✓</Text>
            <Text style={styles.helperText}>{consentScopeLabel(scope)}</Text>
          </View>
        ))}
      </View>

      {role === 'admin' ? (
        consent.granted ? (
          revokeConfirmation ? (
            <ConfirmActionPanel
              message="İzin geri alındığında yeni model geliştirme kullanımları durdurulur. Normal analiz ve kampanya özellikleri çalışmaya devam eder."
              confirmTitle="İzni geri almayı onayla"
              onConfirm={() => onChange(false)}
              onCancel={onCancelRevoke}
              loading={loading}
              disabled={disabled}
              style={styles.deleteConfirmation}
            />
          ) : (
            <Button
              title="Model geliştirme iznini geri al"
              onPress={onRequestRevoke}
              disabled={disabled}
              variant="danger"
            />
          )
        ) : (
          <View style={styles.consentActionBox}>
            <SettingSwitch
              label="Bilgilendirme metnini okudum ve belirtilen ikincil kullanıma isteğe bağlı olarak izin veriyorum"
              value={acknowledged}
              disabled={disabled}
              onValueChange={onAcknowledgedChange}
            />
            <Button
              title="Model geliştirme izni ver"
              onPress={() => onChange(true)}
              loading={loading}
              disabled={disabled || !acknowledged}
            />
          </View>
        )
      ) : (
        <Notice>
          Bu tercihi yalnızca işletme yöneticisi değiştirebilir. Mevcut karar tüm ekip üyelerine
          görünür.
        </Notice>
      )}
    </Card>
  );
}

interface SettingsViewProps {
  settings: BusinessSettings | null;
  role: MembershipRole;
  profitTarget: number;
  discountLimit: number;
  consent: ModelTrainingConsent | null;
  consentLoadError: string | null;
  canReloadConsent: boolean;
  consentAcknowledged: boolean;
  revokeConsentConfirmation: boolean;
  loading: boolean;
  disabled: boolean;
  onProfitTargetChange(value: number): void;
  onDiscountLimitChange(value: number): void;
  onSaveSettings(): void;
  onReloadConsent(): void;
  onConsentAcknowledgedChange(value: boolean): void;
  onRequestConsentRevoke(): void;
  onCancelConsentRevoke(): void;
  onChangeConsent(granted: boolean): void;
}

export function SettingsView({
  settings,
  role,
  profitTarget,
  discountLimit,
  consent,
  consentLoadError,
  canReloadConsent,
  consentAcknowledged,
  revokeConsentConfirmation,
  loading,
  disabled,
  onProfitTargetChange,
  onDiscountLimitChange,
  onSaveSettings,
  onReloadConsent,
  onConsentAcknowledgedChange,
  onRequestConsentRevoke,
  onCancelConsentRevoke,
  onChangeConsent,
}: SettingsViewProps) {
  return (
    <>
      {settings ? (
        <BusinessSettingsCard
          role={role}
          profitTarget={profitTarget}
          discountLimit={discountLimit}
          loading={loading}
          disabled={disabled}
          onProfitTargetChange={onProfitTargetChange}
          onDiscountLimitChange={onDiscountLimitChange}
          onSave={onSaveSettings}
        />
      ) : null}

      {consentLoadError ? (
        <Card>
          <SectionTitle
            eyebrow="GİZLİLİK VE İZİN"
            title="Model geliştirme tercihi yüklenemedi"
            description="Bu ikincil ayar yüklenemese de ürün, kampanya ve işletme ekranlarını kullanmaya devam edebilirsin."
          />
          <Notice kind="danger">{consentLoadError}</Notice>
          {canReloadConsent ? (
            <Button
              title="İzin tercihini tekrar yükle"
              onPress={onReloadConsent}
              disabled={disabled}
              variant="secondary"
            />
          ) : null}
        </Card>
      ) : null}

      {consent ? (
        <ConsentCard
          consent={consent}
          role={role}
          acknowledged={consentAcknowledged}
          revokeConfirmation={revokeConsentConfirmation}
          loading={loading}
          disabled={disabled}
          onAcknowledgedChange={onConsentAcknowledgedChange}
          onRequestRevoke={onRequestConsentRevoke}
          onCancelRevoke={onCancelConsentRevoke}
          onChange={onChangeConsent}
        />
      ) : null}
    </>
  );
}
