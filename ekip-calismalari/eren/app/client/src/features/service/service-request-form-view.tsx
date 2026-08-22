import { useMemo, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import type { ServiceRequest } from '@/api/types';
import {
  ActionRow,
  Button,
  Card,
  Choice,
  Field,
  FormSection,
  KeyValueRow,
  Notice,
  SectionTitle,
  SegmentedControl,
} from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';

import {
  faultCategoryLabel,
  faultCategoryOptions,
  firstInvalidStep,
  initialServiceRequestDraft,
  type ServiceFormErrors,
  type ServiceRequestDraft,
  type TriState,
  validateServiceRequestStep,
} from './service-request-form';

interface ServiceRequestFormViewProps {
  canEdit: boolean;
  submitting: boolean;
  error: string | null;
  success: ServiceRequest | null;
  onSubmit(draft: ServiceRequestDraft): Promise<void>;
  onOpenMedia(request: ServiceRequest): void;
}

const triStateOptions = [
  { value: 'unknown', label: 'Bilinmiyor' },
  { value: 'yes', label: 'Evet' },
  { value: 'no', label: 'Hayır' },
] as const;

function ErrorText({ message }: { message?: string }) {
  return message ? <Text style={styles.errorText}>{message}</Text> : null;
}

function BooleanQuestion({
  label,
  value,
  disabled,
  onChange,
}: {
  label: string;
  value: boolean;
  disabled: boolean;
  onChange(value: boolean): void;
}) {
  return (
    <View style={styles.question}>
      <Text style={styles.questionLabel}>{label}</Text>
      <SegmentedControl
        value={value ? 'yes' : 'no'}
        options={[{ value: 'yes', label: 'Evet' }, { value: 'no', label: 'Hayır' }] as const}
        disabled={disabled}
        onChange={(next) => onChange(next === 'yes')}
      />
    </View>
  );
}

function TriStateQuestion({
  label,
  value,
  disabled,
  onChange,
}: {
  label: string;
  value: TriState;
  disabled: boolean;
  onChange(value: TriState): void;
}) {
  return (
    <View style={styles.question}>
      <Text style={styles.questionLabel}>{label}</Text>
      <SegmentedControl
        value={value}
        options={triStateOptions}
        disabled={disabled}
        onChange={onChange}
      />
    </View>
  );
}

export function ServiceRequestFormView({
  canEdit,
  submitting,
  error,
  success,
  onSubmit,
  onOpenMedia,
}: ServiceRequestFormViewProps) {
  const [draft, setDraft] = useState<ServiceRequestDraft>(initialServiceRequestDraft);
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [errors, setErrors] = useState<ServiceFormErrors>({});
  const compatibleFaults = useMemo(
    () => faultCategoryOptions.filter((option) => option.deviceTypes.includes(draft.deviceType)),
    [draft.deviceType],
  );

  function update<K extends keyof ServiceRequestDraft>(key: K, value: ServiceRequestDraft[K]) {
    setDraft((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
  }

  function goNext() {
    const nextErrors = validateServiceRequestStep(draft, step);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length === 0 && step < 3) setStep((step + 1) as 2 | 3);
  }

  async function submit() {
    const invalidStep = firstInvalidStep(draft);
    if (invalidStep) {
      setStep(invalidStep);
      setErrors(validateServiceRequestStep(draft, invalidStep));
      return;
    }
    setErrors({});
    await onSubmit(draft);
  }

  if (!canEdit) {
    return (
      <Card>
        <SectionTitle
          eyebrow="YENİ TALEP"
          title="Salt okunur erişim"
          description="Görüntüleyici rolü kayıtları inceleyebilir; yeni talebi yönetici veya servis çalışanı oluşturabilir."
        />
        <Notice>Bu işletmede yeni kayıt oluşturma yetkiniz bulunmuyor.</Notice>
      </Card>
    );
  }

  return (
    <Card>
      <SectionTitle
        eyebrow="YENİ SERVİS TALEBİ"
        title="Yeni servis talebi oluştur"
        description="Müşteri, cihaz ve arıza bilgilerini girerek yeni servis kaydı oluşturun."
      />

      <ActionRow accessibilityRole="tablist" gap="sm">
        {[
          [1, 'Müşteri ve cihaz'],
          [2, 'Arıza bilgileri'],
          [3, 'Kontrol ve kayıt'],
        ].map(([number, label]) => (
          <Button
            key={number}
            title={`${number}. ${label}`}
            onPress={() => setStep(number as 1 | 2 | 3)}
            variant={step === number ? 'primary' : 'ghost'}
            compact
            disabled={submitting}
            accessibilityRole="tab"
            accessibilityState={{ selected: step === number }}
          />
        ))}
      </ActionRow>

      {step === 1 ? (
        <FormSection>
          <Text style={styles.groupTitle}>Müşteri bilgileri</Text>
          <View style={styles.columns}>
            <View style={styles.column}>
              <Field
                label="Ad soyad *"
                value={draft.fullName}
                onChangeText={(value) => update('fullName', value)}
                editable={!submitting}
                autoCapitalize="words"
                placeholder="Örn. Ayşe Kaya"
              />
              <ErrorText message={errors.fullName} />
            </View>
            <View style={styles.column}>
              <Field
                label="Telefon *"
                value={draft.phone}
                onChangeText={(value) => update('phone', value)}
                editable={!submitting}
                keyboardType="phone-pad"
                placeholder="05xx xxx xx xx"
              />
              <ErrorText message={errors.phone} />
            </View>
          </View>
          <View style={styles.columns}>
            <View style={styles.column}>
              <Field
                label="E-posta"
                value={draft.email}
                onChangeText={(value) => update('email', value)}
                editable={!submitting}
                autoCapitalize="none"
                keyboardType="email-address"
                placeholder="ornek@firma.com"
              />
              <ErrorText message={errors.email} />
            </View>
            <View style={styles.column}>
              <Field
                label="Müşteri notu"
                value={draft.customerNotes}
                onChangeText={(value) => update('customerNotes', value)}
                editable={!submitting}
                placeholder="Teslimat veya ek servis notu..."
              />
            </View>
          </View>

          <Text style={styles.groupTitle}>Cihaz bilgileri</Text>
          <SegmentedControl
            value={draft.deviceType}
            options={[
              { value: 'SMARTPHONE', label: 'Akıllı telefon' },
              { value: 'LAPTOP', label: 'Dizüstü bilgisayar' },
            ] as const}
            disabled={submitting}
            onChange={(deviceType) => {
              const currentAllowed = faultCategoryOptions.some(
                (option) => option.value === draft.faultCategory && option.deviceTypes.includes(deviceType),
              );
              setDraft((current) => ({
                ...current,
                deviceType,
                faultCategory: currentAllowed ? current.faultCategory : 'SCREEN_DAMAGE',
              }));
            }}
          />
          <View style={styles.columns}>
            <View style={styles.column}>
              <Field
                label="Marka *"
                value={draft.brand}
                onChangeText={(value) => update('brand', value)}
                editable={!submitting}
                placeholder="Örn. Apple"
              />
              <ErrorText message={errors.brand} />
            </View>
            <View style={styles.column}>
              <Field
                label="Model *"
                value={draft.model}
                onChangeText={(value) => update('model', value)}
                editable={!submitting}
                placeholder="Örn. iPhone 11"
              />
              <ErrorText message={errors.model} />
            </View>
          </View>
          <Field
            label="Seri numarası"
            value={draft.serialNumber}
            onChangeText={(value) => update('serialNumber', value)}
            editable={!submitting}
            autoCapitalize="characters"
            placeholder="Varsa giriniz"
          />
        </FormSection>
      ) : null}

      {step === 2 ? (
        <FormSection>
          <Text style={styles.groupTitle}>Arıza kategorisi *</Text>
          <View style={styles.choiceGrid}>
            {compatibleFaults.map((option) => (
              <Choice
                key={option.value}
                title={option.label}
                selected={draft.faultCategory === option.value}
                disabled={submitting}
                onPress={() => update('faultCategory', option.value)}
              />
            ))}
          </View>
          <ErrorText message={errors.faultCategory} />
          <Field
            label="Müşterinin arıza açıklaması *"
            value={draft.description}
            onChangeText={(value) => update('description', value)}
            editable={!submitting}
            multiline
            placeholder="Örn. Cihaz düştükten sonra ekranda görüntü gelmiyor..."
          />
          <ErrorText message={errors.description} />

          <Text style={styles.groupTitle}>Çalışma durumu</Text>
          <BooleanQuestion
            label="Cihaz açılıyor mu?"
            value={draft.deviceOperational}
            disabled={submitting}
            onChange={(value) => update('deviceOperational', value)}
          />
          <TriStateQuestion
            label="Dokunmatik çalışıyor mu?"
            value={draft.touchscreenOperational}
            disabled={submitting}
            onChange={(value) => update('touchscreenOperational', value)}
          />
          <TriStateQuestion
            label="Şarj oluyor mu?"
            value={draft.chargingOperational}
            disabled={submitting}
            onChange={(value) => update('chargingOperational', value)}
          />
          <TriStateQuestion
            label="Hasar kullanıcı tarafından görülebiliyor mu?"
            value={draft.damageVisible}
            disabled={submitting}
            onChange={(value) => update('damageVisible', value)}
          />

          <Text style={styles.groupTitle}>Güvenlik beyanları</Text>
          <View style={styles.choiceGrid}>
            {([
              ['dataLossRisk', 'Veri kaybı riski'],
              ['liquidContact', 'Sıvı teması'],
              ['batterySwelling', 'Batarya şişmesi'],
              ['overheating', 'Aşırı ısınma'],
              ['burningSmell', 'Yanık kokusu'],
              ['electricalHazard', 'Kıvılcım / elektrik riski'],
            ] as const).map(([key, label]) => (
              <Choice
                key={key}
                title={label}
                subtitle={draft[key] ? 'Bildirildi' : 'Bildirilmedi'}
                selected={draft[key]}
                disabled={submitting}
                onPress={() => update(key, !draft[key])}
              />
            ))}
          </View>
        </FormSection>
      ) : null}

      {step === 3 ? (
        <FormSection>
          <Text style={styles.groupTitle}>Randevu tercihi</Text>
          <View style={styles.columns}>
            <View style={styles.column}>
              <Field
                label="Tercih edilen tarih"
                value={draft.preferredDate}
                onChangeText={(value) => update('preferredDate', value)}
                editable={!submitting}
                placeholder="2026-08-25"
                hint="İsteğe bağlı · YYYY-AA-GG"
              />
              <ErrorText message={errors.preferredDate} />
            </View>
            <View style={styles.column}>
              <Field
                label="Tercih edilen saat"
                value={draft.preferredTime}
                onChangeText={(value) => update('preferredTime', value)}
                editable={!submitting}
                placeholder="14:30"
                hint="İsteğe bağlı · SS:DD"
              />
              <ErrorText message={errors.preferredTime} />
            </View>
          </View>
          <Choice
            title="Acil servis talebi"
            subtitle="Müşteri talebin öncelikli değerlendirilmesini istiyor."
            selected={draft.urgentRequested}
            disabled={submitting}
            onPress={() => update('urgentRequested', !draft.urgentRequested)}
          />

          <Text style={styles.groupTitle}>Bildirim tercihleri (Kanal Seçimi)</Text>
          <View style={styles.choiceGrid}>
            <Choice
              title="Bildirim İstemiyor"
              subtitle="Durum güncellemeleri için bildirim gönderilmez."
              selected={draft.preferredNotificationChannel === 'NONE'}
              disabled={submitting}
              onPress={() => update('preferredNotificationChannel', 'NONE')}
            />
            <Choice
              title="WhatsApp İle Bildir"
              subtitle="Sistem üzerinden müşteriye WhatsApp mesajı gönderilir."
              selected={draft.preferredNotificationChannel === 'WHATSAPP'}
              disabled={submitting}
              onPress={() => update('preferredNotificationChannel', 'WHATSAPP')}
            />
            <Choice
              title="SMS İle Bildir"
              subtitle="Sistem üzerinden müşteriye kısa mesaj (SMS) gönderilir."
              selected={draft.preferredNotificationChannel === 'SMS'}
              disabled={submitting}
              onPress={() => update('preferredNotificationChannel', 'SMS')}
            />
          </View>

          <Text style={styles.groupTitle}>İletişim İzinleri (KVKK / ETK)</Text>
          <BooleanQuestion
            label="Müşteri WhatsApp üzerinden iletişime geçilmesine açıkça onay verdi mi?"
            value={draft.whatsappConsent}
            disabled={submitting}
            onChange={(val) => update('whatsappConsent', val)}
          />
          <BooleanQuestion
            label="Müşteri SMS üzerinden iletişime geçilmesine açıkça onay verdi mi?"
            value={draft.smsConsent}
            disabled={submitting}
            onChange={(val) => update('smsConsent', val)}
          />

          {draft.preferredNotificationChannel === 'WHATSAPP' && !draft.whatsappConsent && (
            <Notice kind="warning">WhatsApp kanalı seçildi, ancak iletişim izni (onay) işaretlenmediği için bildirim gönderilemeyecektir. Lütfen müşteri onayını teyit edin.</Notice>
          )}
          {draft.preferredNotificationChannel === 'SMS' && !draft.smsConsent && (
            <Notice kind="warning">SMS kanalı seçildi, ancak iletişim izni (onay) işaretlenmediği için bildirim gönderilemeyecektir. Lütfen müşteri onayını teyit edin.</Notice>
          )}

          <ErrorText message={errors.preferredNotificationChannel} />

          <View style={styles.reviewBox}>
            <Text style={styles.groupTitle}>Kayıt özeti</Text>
            <KeyValueRow label="Müşteri" value={draft.fullName || '—'} />
            <KeyValueRow label="Telefon" value={draft.phone || '—'} />
            <KeyValueRow
              label="Cihaz"
              value={[draft.brand, draft.model].filter(Boolean).join(' ') || '—'}
            />
            <KeyValueRow label="Arıza" value={faultCategoryLabel(draft.faultCategory)} />
            <KeyValueRow
              label="Tercih"
              value={[draft.preferredDate, draft.preferredTime].filter(Boolean).join(' ') || 'Belirtilmedi'}
            />
          </View>
        </FormSection>
      ) : null}

      {error ? <Notice kind="danger">{error}</Notice> : null}
      {success ? (
        <View style={styles.stack}>
          <Notice kind="success">
            Talep başarıyla kaydedildi. Takip kodu: {success.tracking_code}
          </Notice>
          <Button
            title="Talep fotoğrafı ekle"
            onPress={() => onOpenMedia(success)}
            disabled={submitting}
            variant="secondary"
          />
        </View>
      ) : null}

      <ActionRow style={styles.actions} gap="sm">
        {step > 1 ? (
          <Button
            title="Geri"
            variant="ghost"
            onPress={() => setStep((step - 1) as 1 | 2)}
            disabled={submitting}
          />
        ) : null}
        {step < 3 ? (
          <Button title="Devam et" onPress={goNext} disabled={submitting} />
        ) : (
          <Button
            title="Talebi kaydet"
            onPress={() => void submit()}
            loading={submitting}
            disabled={submitting}
          />
        )}
      </ActionRow>
    </Card>
  );
}

const styles = StyleSheet.create({
  stack: { gap: spacing.md },
  groupTitle: { color: palette.ink, fontSize: 14, fontWeight: '700' },
  columns: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  column: { flex: 1, minWidth: 220, gap: spacing.xs },
  choiceGrid: { gap: spacing.sm },
  question: {
    gap: spacing.sm,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.sm,
    backgroundColor: palette.surface,
  },
  questionLabel: { color: palette.ink, fontSize: 13, fontWeight: '700' },
  errorText: { color: palette.danger, fontSize: 12, fontWeight: '600' },
  reviewBox: {
    gap: spacing.md,
    padding: spacing.md,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.sm,
    backgroundColor: palette.surfaceStrong,
  },
  actions: { justifyContent: 'flex-end' },
});
