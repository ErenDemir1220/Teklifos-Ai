import Slider from '@react-native-community/slider';
import { Text, View } from 'react-native';

import { Button, Field } from '@/ui/components';
import { palette } from '@/ui/theme';

import { SettingSwitch } from './campaign-workspace-controls';
import { styles } from './campaign-workspace.styles';
import type { ProductFormState } from './campaign-workspace-utils';

interface ProductFormPanelProps {
  form: ProductFormState;
  editing: boolean;
  settingsDiscountLimit: number;
  loading: boolean;
  disabled: boolean;
  onChange(form: ProductFormState): void;
  onSave(): void;
}

export function ProductFormPanel({
  form,
  editing,
  settingsDiscountLimit,
  loading,
  disabled,
  onChange,
  onSave,
}: ProductFormPanelProps) {
  return (
    <View style={styles.formBox}>
      <Text style={styles.formTitle}>{editing ? 'Ürünü düzenle' : 'Yeni ürün'}</Text>
      <Field
        label="Ürün adı"
        accessibilityLabel="Ürün adı"
        value={form.name}
        onChangeText={(name) => onChange({ ...form, name })}
        editable={!disabled}
        placeholder="Lego Seti"
      />
      <Field
        label="Kategori"
        accessibilityLabel="Ürün kategorisi"
        value={form.category}
        onChangeText={(category) => onChange({ ...form, category })}
        editable={!disabled}
        placeholder="Oyuncak / Yapı Seti"
      />
      <View style={styles.twoColumns}>
        <View style={styles.column}>
          <Field
            label="Satış fiyatı (TL)"
            accessibilityLabel="Satış fiyatı Türk lirası"
            value={form.price}
            onChangeText={(price) => onChange({ ...form, price })}
            editable={!disabled}
            keyboardType="decimal-pad"
            placeholder="199"
          />
        </View>
        <View style={styles.column}>
          <Field
            label="Alış maliyeti (TL)"
            accessibilityLabel="Alış maliyeti Türk lirası"
            value={form.cost}
            onChangeText={(cost) => onChange({ ...form, cost })}
            editable={!disabled}
            keyboardType="decimal-pad"
            placeholder="90"
          />
        </View>
      </View>
      <Field
        label="Stok"
        accessibilityLabel="Ürün stok adedi"
        value={form.stock}
        onChangeText={(stock) => onChange({ ...form, stock })}
        editable={!disabled}
        keyboardType="number-pad"
        placeholder="48"
      />
      <SettingSwitch
        label="Bu ürüne özel kâr hedefi"
        value={form.customProfitTarget}
        disabled={disabled}
        onValueChange={(customProfitTarget) => onChange({ ...form, customProfitTarget })}
      />
      {form.customProfitTarget ? (
        <View style={styles.sliderBox}>
          <View style={styles.sliderValueRow}>
            <Text style={styles.sliderLabel}>Maliyet üzerinden ürün hedefi</Text>
            <Text style={[styles.sliderValue, form.profitTarget < 0 && styles.negative]}>
              %{form.profitTarget > 0 ? '+' : ''}{form.profitTarget}
            </Text>
          </View>
          <Slider
            accessibilityLabel="Ürüne özel kâr hedefi"
            disabled={disabled}
            minimumValue={-50}
            maximumValue={100}
            step={1}
            value={form.profitTarget}
            onValueChange={(profitTarget) => onChange({ ...form, profitTarget })}
            minimumTrackTintColor={form.profitTarget < 0 ? palette.danger : palette.primary}
            maximumTrackTintColor={palette.line}
            thumbTintColor={form.profitTarget < 0 ? palette.danger : palette.primary}
          />
          <View style={styles.sliderScale}>
            <Text>%-50</Text>
            <Text>Nötr %0</Text>
            <Text>%+100</Text>
          </View>
        </View>
      ) : null}
      <SettingSwitch
        label="Bu ürüne özel otomatik indirim sınırı"
        value={form.customDiscountLimit}
        disabled={disabled}
        onValueChange={(customDiscountLimit) => onChange({ ...form, customDiscountLimit })}
      />
      {form.customDiscountLimit ? (
        <View style={styles.sliderBox}>
          <View style={styles.sliderValueRow}>
            <Text style={styles.sliderLabel}>Ürün indirim sınırı</Text>
            <Text style={styles.sliderValue}>%{form.discountLimit}</Text>
          </View>
          <Slider
            accessibilityLabel="Ürüne özel otomatik indirim sınırı"
            disabled={disabled}
            minimumValue={0}
            maximumValue={100}
            step={1}
            value={form.discountLimit}
            onValueChange={(discountLimit) => onChange({ ...form, discountLimit })}
            minimumTrackTintColor={palette.primary}
            maximumTrackTintColor={palette.line}
            thumbTintColor={palette.primary}
          />
          <View style={styles.sliderScale}>
            <Text>%0</Text>
            <Text>Genel ayar %{settingsDiscountLimit}</Text>
            <Text>%100</Text>
          </View>
        </View>
      ) : null}
      {!form.customProfitTarget || !form.customDiscountLimit ? (
        <Text style={styles.helperText}>
          Seçilmeyen ürün ayarları genel işletme ayarından alınır.
        </Text>
      ) : null}
      <Button
        title={editing ? 'Değişiklikleri kaydet' : 'Ürünü havuza ekle'}
        onPress={onSave}
        loading={loading}
        disabled={disabled}
      />
    </View>
  );
}
