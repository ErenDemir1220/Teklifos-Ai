import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '@/api/client';
import type {
  DeviceType,
  FaultCategory,
  ServiceCatalogItem,
  ServiceCatalogPayload,
} from '@/api/types';
import {
  ActionRow,
  Button,
  Card,
  Choice,
  EmptyState,
  Field,
  Notice,
  SectionTitle,
  StatusBadge,
} from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';

import { faultCategoryLabel, faultCategoryOptions } from './service-request-form';

type Scope = DeviceType | 'ALL';

interface CatalogDraft {
  scope: Scope;
  brand: string;
  model: string;
  faultCategory: FaultCategory;
  serviceName: string;
  minimumPrice: string;
  maximumPrice: string;
  minimumDuration: string;
  maximumDuration: string;
  requiredPart: string;
}

const emptyDraft: CatalogDraft = {
  scope: 'SMARTPHONE',
  brand: '',
  model: '',
  faultCategory: 'SCREEN_DAMAGE',
  serviceName: '',
  minimumPrice: '',
  maximumPrice: '',
  minimumDuration: '',
  maximumDuration: '',
  requiredPart: '',
};

function optional(value: string): string | null {
  return value.trim() || null;
}

function positiveNumber(value: string, field: string): number {
  const parsed = Number(value.trim().replace(',', '.'));
  if (!Number.isFinite(parsed) || parsed < 0) throw new Error(`${field} geçerli bir sayı olmalıdır.`);
  return parsed;
}

function positiveInteger(value: string, field: string): number {
  const parsed = positiveNumber(value, field);
  if (!Number.isInteger(parsed) || parsed === 0) throw new Error(`${field} pozitif tam sayı olmalıdır.`);
  return parsed;
}

function buildPayload(draft: CatalogDraft): ServiceCatalogPayload {
  const serviceName = draft.serviceName.trim();
  if (serviceName.length < 2) throw new Error('Hizmet adı en az 2 karakter olmalıdır.');
  const minimumPrice = positiveNumber(draft.minimumPrice, 'Asgari fiyat');
  const maximumPrice = positiveNumber(draft.maximumPrice, 'Azami fiyat');
  const minimumDuration = positiveInteger(draft.minimumDuration, 'Asgari süre');
  const maximumDuration = positiveInteger(draft.maximumDuration, 'Azami süre');
  if (maximumPrice < minimumPrice) throw new Error('Azami fiyat asgari fiyattan düşük olamaz.');
  if (maximumDuration < minimumDuration) throw new Error('Azami süre asgari süreden düşük olamaz.');
  const brand = optional(draft.brand);
  const model = optional(draft.model);
  if (draft.scope === 'ALL' && (brand || model)) throw new Error('Tüm cihazlar kapsamında marka veya model kullanılamaz.');
  if (model && !brand) throw new Error('Model kapsamı için marka gereklidir.');
  return {
    device_type: draft.scope === 'ALL' ? null : draft.scope,
    brand,
    model,
    fault_category: draft.faultCategory,
    service_name: serviceName,
    minimum_price: minimumPrice,
    maximum_price: maximumPrice,
    minimum_duration_minutes: minimumDuration,
    maximum_duration_minutes: maximumDuration,
    required_part: optional(draft.requiredPart),
    is_active: true,
  };
}

function draftFromItem(item: ServiceCatalogItem): CatalogDraft {
  return {
    scope: item.device_type ?? 'ALL',
    brand: item.brand ?? '',
    model: item.model ?? '',
    faultCategory: item.fault_category,
    serviceName: item.service_name,
    minimumPrice: String(item.minimum_price),
    maximumPrice: String(item.maximum_price),
    minimumDuration: String(item.minimum_duration_minutes),
    maximumDuration: String(item.maximum_duration_minutes),
    requiredPart: item.required_part ?? '',
  };
}

function scopeLabel(item: ServiceCatalogItem): string {
  const scope = item.device_type === 'SMARTPHONE' ? 'Telefon' : item.device_type === 'LAPTOP' ? 'Dizüstü' : 'Tüm cihazlar';
  return [scope, item.brand, item.model].filter(Boolean).join(' · ');
}

export function ServiceCatalogView({
  token,
  workspaceId,
  isAdmin,
}: {
  token: string;
  workspaceId: string;
  isAdmin: boolean;
}) {
  const [items, setItems] = useState<ServiceCatalogItem[]>([]);
  const [draft, setDraft] = useState<CatalogDraft>(emptyDraft);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setItems(await api.serviceCatalog(token, workspaceId));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Hizmet kataloğu alınamadı.');
    } finally {
      setLoading(false);
    }
  }, [token, workspaceId]);

  useEffect(() => {
    let cancelled = false;
    void Promise.resolve().then(() => {
      if (!cancelled) return load();
      return undefined;
    });
    return () => {
      cancelled = true;
    };
  }, [load]);

  function updateDraft<K extends keyof CatalogDraft>(key: K, value: CatalogDraft[K]) {
    setDraft((current) => ({ ...current, [key]: value }));
  }

  function resetForm() {
    setEditingId(null);
    setDraft(emptyDraft);
  }

  async function seedDefaults() {
    if (!isAdmin || working) return;
    setWorking(true);
    setError(null);
    setSuccess(null);
    try {
      setItems(await api.seedServiceCatalog(token, workspaceId));
      setSuccess('Varsayılan servis kalemleri eklendi. Mevcut kayıtlar tekrar oluşturulmadı.');
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Katalog başlangıç kayıtları eklenemedi.');
    } finally {
      setWorking(false);
    }
  }

  async function save() {
    if (!isAdmin || working) return;
    setWorking(true);
    setError(null);
    setSuccess(null);
    try {
      const payload = buildPayload(draft);
      if (editingId) {
        await api.updateServiceCatalogItem(token, workspaceId, editingId, payload);
        setSuccess('Katalog kaydı güncellendi.');
      } else {
        await api.createServiceCatalogItem(token, workspaceId, payload);
        setSuccess('Katalog kaydı oluşturuldu.');
      }
      resetForm();
      await load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Katalog kaydı saklanamadı.');
    } finally {
      setWorking(false);
    }
  }

  async function deactivate() {
    if (!isAdmin || !editingId || working) return;
    setWorking(true);
    setError(null);
    setSuccess(null);
    try {
      await api.removeServiceCatalogItem(token, workspaceId, editingId);
      resetForm();
      await load();
      setSuccess('Katalog kaydı pasifleştirildi. Geçmiş analizler korunur.');
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Katalog kaydı pasifleştirilemedi.');
    } finally {
      setWorking(false);
    }
  }

  return (
    <View style={styles.stack}>
      <Card>
        <View style={styles.headingRow}>
          <SectionTitle
            eyebrow="HİZMET KATALOĞU"
            title="Servis fiyat ve süre kuralları"
            description="Analiz motoru en özel model kaydından genel arıza kaydına doğru eşleşir; eşleşme yoksa fiyat uydurmaz."
          />
          {isAdmin ? <Button title="Varsayılan kataloğu ekle" onPress={() => void seedDefaults()} disabled={working} variant="ghost" /> : null}
        </View>
        {error ? <Notice kind="danger">{error}</Notice> : null}
        {success ? <Notice kind="success">{success}</Notice> : null}
        {!isAdmin ? <Notice>Katalog kayıtlarını görebilirsin; yalnız işletme yöneticisi değişiklik yapabilir.</Notice> : null}
        {loading ? <Notice>Katalog yükleniyor…</Notice> : null}
        {!loading && items.length === 0 ? (
          <EmptyState message="Henüz katalog kaydı yok. Eşleşmeyen taleplerde sistem fiyat üretmeyecek." />
        ) : (
          <View style={styles.list}>
            {items.map((item) => (
              <View key={item.id} style={styles.itemRow}>
                <View style={styles.itemCopy}>
                  <Text style={styles.itemTitle}>{item.service_name}</Text>
                  <Text style={styles.itemDetail}>{scopeLabel(item)} · {faultCategoryLabel(item.fault_category)}</Text>
                  <Text style={styles.itemDetail}>
                    {Number(item.minimum_price).toLocaleString('tr-TR')}–{Number(item.maximum_price).toLocaleString('tr-TR')} TL · {item.minimum_duration_minutes}–{item.maximum_duration_minutes} dk
                  </Text>
                </View>
                <StatusBadge tone="success">AKTİF</StatusBadge>
                {isAdmin ? (
                  <Button
                    title="Düzenle"
                    onPress={() => {
                      setEditingId(item.id);
                      setDraft(draftFromItem(item));
                      setError(null);
                      setSuccess(null);
                    }}
                    variant="ghost"
                    compact
                  />
                ) : null}
              </View>
            ))}
          </View>
        )}
      </Card>

      {isAdmin ? (
        <Card>
          <SectionTitle
            eyebrow={editingId ? 'KAYDI DÜZENLE' : 'YENİ KATALOG KAYDI'}
            title={editingId ? 'Servis kalemini güncelle' : 'Fiyat kuralı oluştur'}
            description="Model ve marka alanlarını boş bırakarak daha genel bir eşleşme kuralı oluşturabilirsin."
          />
          <View style={styles.choiceRow}>
            {([
              ['SMARTPHONE', 'Telefon'],
              ['LAPTOP', 'Dizüstü'],
              ['ALL', 'Tüm cihazlar'],
            ] as const).map(([value, title]) => (
              <Choice key={value} title={title} selected={draft.scope === value} disabled={working} onPress={() => updateDraft('scope', value)} />
            ))}
          </View>
          <View style={styles.formGrid}>
            <View style={styles.formCell}><Field label="Marka (isteğe bağlı)" value={draft.brand} onChangeText={(value) => updateDraft('brand', value)} editable={!working && draft.scope !== 'ALL'} /></View>
            <View style={styles.formCell}><Field label="Model (isteğe bağlı)" value={draft.model} onChangeText={(value) => updateDraft('model', value)} editable={!working && draft.scope !== 'ALL'} /></View>
          </View>
          <Text style={styles.subheading}>Arıza kategorisi</Text>
          <View style={styles.faultGrid}>
            {faultCategoryOptions
              .filter((option) => draft.scope === 'ALL' || option.deviceTypes.includes(draft.scope))
              .map((option) => (
                <Button
                  key={option.value}
                  title={option.label}
                  onPress={() => updateDraft('faultCategory', option.value)}
                  disabled={working}
                  variant={draft.faultCategory === option.value ? 'primary' : 'ghost'}
                  compact
                />
              ))}
          </View>
          <Field label="Hizmet adı" value={draft.serviceName} onChangeText={(value) => updateDraft('serviceName', value)} editable={!working} />
          <View style={styles.formGrid}>
            <View style={styles.formCell}><Field label="Asgari fiyat (TL)" value={draft.minimumPrice} onChangeText={(value) => updateDraft('minimumPrice', value)} keyboardType="decimal-pad" editable={!working} /></View>
            <View style={styles.formCell}><Field label="Azami fiyat (TL)" value={draft.maximumPrice} onChangeText={(value) => updateDraft('maximumPrice', value)} keyboardType="decimal-pad" editable={!working} /></View>
            <View style={styles.formCell}><Field label="Asgari süre (dk)" value={draft.minimumDuration} onChangeText={(value) => updateDraft('minimumDuration', value)} keyboardType="number-pad" editable={!working} /></View>
            <View style={styles.formCell}><Field label="Azami süre (dk)" value={draft.maximumDuration} onChangeText={(value) => updateDraft('maximumDuration', value)} keyboardType="number-pad" editable={!working} /></View>
          </View>
          <Field label="Gerekli parça (isteğe bağlı)" value={draft.requiredPart} onChangeText={(value) => updateDraft('requiredPart', value)} editable={!working} />
          <ActionRow>
            <Button title={editingId ? 'Değişiklikleri kaydet' : 'Katalog kaydı oluştur'} onPress={() => void save()} disabled={working} />
            {editingId ? <Button title="Vazgeç" onPress={resetForm} disabled={working} variant="ghost" /> : null}
            {editingId ? <Button title="Kaydı pasifleştir" onPress={() => void deactivate()} disabled={working} variant="danger" /> : null}
          </ActionRow>
        </Card>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  stack: { gap: spacing.xl },
  headingRow: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: spacing.lg },
  list: { gap: spacing.md },
  itemRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.md, padding: spacing.lg, borderWidth: 1, borderColor: palette.line, borderRadius: radius.md, backgroundColor: palette.surface },
  itemCopy: { flex: 1, minWidth: 220, gap: spacing.xs },
  itemTitle: { color: palette.ink, fontSize: 14, fontWeight: '900' },
  itemDetail: { color: palette.inkMuted, fontSize: 12, lineHeight: 17 },
  choiceRow: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  formGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg },
  formCell: { flex: 1, minWidth: 220 },
  faultGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  subheading: { color: palette.ink, fontSize: 13, fontWeight: '900' },
});
