import { Pressable, Switch, Text, View } from 'react-native';

import type { Product } from '@/api/types';
import { Button } from '@/ui/components';
import { palette } from '@/ui/theme';

import { styles } from './campaign-workspace.styles';
import { money } from './campaign-workspace-utils';

interface ProductPickerProps {
  products: Product[];
  selectedProductId: string | null;
  disabled: boolean;
  tableLayout: boolean;
  onSelect(productId: string): void;
}

export function ProductPicker({
  products,
  selectedProductId,
  disabled,
  tableLayout,
  onSelect,
}: ProductPickerProps) {
  if (products.length === 0) return null;

  if (tableLayout) {
    return (
      <View accessibilityRole="radiogroup" style={styles.productTable}>
        <View style={styles.productTableHeader}>
          <Text style={[styles.productTableHeading, styles.productNameCell]}>ÜRÜN</Text>
          <Text style={[styles.productTableHeading, styles.productCategoryCell]}>KATEGORİ</Text>
          <Text style={[styles.productTableHeading, styles.productNumberCell]}>SATIŞ</Text>
          <Text style={[styles.productTableHeading, styles.productNumberCell]}>MALİYET</Text>
          <Text style={[styles.productTableHeading, styles.productStockCell]}>STOK</Text>
        </View>
        {products.map((product) => {
          const selected = product.id === selectedProductId;
          return (
            <Pressable
              key={product.id}
              accessibilityRole="radio"
              accessibilityLabel={`${product.name}, ${money(product.price)}, ${product.stock} stok`}
              accessibilityState={{ selected, disabled }}
              disabled={disabled}
              onPress={() => onSelect(product.id)}
              style={({ pressed }) => [
                styles.productTableRow,
                selected && styles.productTableRowSelected,
                disabled && styles.controlDisabled,
                pressed && !disabled && styles.controlPressed,
              ]}>
              <View style={styles.productNameCell}>
                <Text style={styles.productName}>{product.name}</Text>
                {selected ? <Text style={styles.productSelectedText}>✓ Kampanya ürünü</Text> : null}
              </View>
              <Text numberOfLines={2} style={[styles.productTableValue, styles.productCategoryCell]}>
                {product.category}
              </Text>
              <Text style={[styles.productTableValueStrong, styles.productNumberCell]}>
                {money(product.price)}
              </Text>
              <Text style={[styles.productTableValue, styles.productNumberCell]}>
                {money(product.cost)}
              </Text>
              <Text style={[styles.productTableValue, styles.productStockCell]}>{product.stock}</Text>
            </Pressable>
          );
        })}
      </View>
    );
  }

  return (
    <View accessibilityRole="radiogroup" style={styles.productCardList}>
      {products.map((product) => {
        const selected = product.id === selectedProductId;
        const grossProfit = Number(product.price) - Number(product.cost);
        return (
          <Pressable
            key={product.id}
            accessibilityRole="radio"
            accessibilityLabel={`${product.name}, ${money(product.price)}, ${product.stock} stok`}
            accessibilityState={{ selected, disabled }}
            disabled={disabled}
            onPress={() => onSelect(product.id)}
            style={({ pressed }) => [
              styles.productCard,
              selected && styles.productCardSelected,
              disabled && styles.controlDisabled,
              pressed && !disabled && styles.controlPressed,
            ]}>
            <View style={styles.productCardHeader}>
              <View style={styles.productCardTitleWrap}>
                <Text style={styles.productName}>{product.name}</Text>
                <Text style={styles.productCategory}>{product.category}</Text>
              </View>
              <View style={[styles.productRadio, selected && styles.productRadioSelected]}>
                {selected ? <Text style={styles.productRadioCheck}>✓</Text> : null}
              </View>
            </View>
            <View style={styles.productCardMetrics}>
              <ProductMetric label="Satış" value={money(product.price)} />
              <ProductMetric label="Birim kâr" value={money(grossProfit)} />
              <ProductMetric label="Stok" value={`${product.stock} adet`} />
            </View>
          </Pressable>
        );
      })}
    </View>
  );
}

export function ProductMetric({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.productMetric}>
      <Text style={styles.productMetricLabel}>{label}</Text>
      <Text style={styles.productMetricValue}>{value}</Text>
    </View>
  );
}

export function CampaignProgress({ currentStep }: { currentStep: number }) {
  const steps = [
    ['1', 'Ürün'],
    ['2', 'Amaç'],
    ['3', 'Sınırlar'],
    ['4', 'Karar'],
    ['5', 'Yayın'],
  ];

  return (
    <View accessibilityLabel={`Kampanya oluşturma adımı ${currentStep}/5`} style={styles.progressCard}>
      <View style={styles.progressHeader}>
        <View>
          <Text style={styles.miniLabel}>KAMPANYA AKIŞI</Text>
          <Text style={styles.progressTitle}>Beş adımda yayına hazırla</Text>
        </View>
        <Text style={styles.progressCount}>{currentStep}/5</Text>
      </View>
      <View style={styles.progressSteps}>
        {steps.map(([number, label], index) => {
          const step = index + 1;
          const completed = step < currentStep;
          const active = step === currentStep;
          return (
            <View key={number} style={[styles.progressStep, active && styles.progressStepActive]}>
              <View
                style={[
                  styles.progressDot,
                  completed && styles.progressDotDone,
                  active && styles.progressDotActive,
                ]}>
                <Text
                  style={[
                    styles.progressDotText,
                    (completed || active) && styles.progressDotTextActive,
                  ]}>
                  {completed ? '✓' : number}
                </Text>
              </View>
              <Text style={[styles.progressStepLabel, active && styles.progressStepLabelActive]}>
                {label}
              </Text>
            </View>
          );
        })}
      </View>
    </View>
  );
}

interface VerificationItemProps {
  label: string;
  verified: boolean;
  loading: boolean;
  disabled: boolean;
  onPress(): void;
}

export function VerificationItem({
  label,
  verified,
  loading,
  disabled,
  onPress,
}: VerificationItemProps) {
  return (
    <View style={styles.verificationItem}>
      <View style={[styles.statusDot, verified && styles.statusDotDone]}>
        <Text style={styles.statusDotText}>{verified ? '✓' : '!'}</Text>
      </View>
      <View style={styles.verificationText}>
        <Text style={styles.verificationLabel}>{label}</Text>
        <Text style={styles.verificationStatus}>
          {verified ? 'Doğrulandı' : 'Doğrulama gerekli'}
        </Text>
      </View>
      {!verified ? (
        <Button
          title="Kod iste"
          onPress={onPress}
          variant="secondary"
          compact
          loading={loading}
          disabled={disabled}
        />
      ) : null}
    </View>
  );
}

interface SettingSwitchProps {
  label: string;
  value: boolean;
  disabled?: boolean;
  onValueChange(value: boolean): void;
}

export function SettingSwitch({
  label,
  value,
  disabled = false,
  onValueChange,
}: SettingSwitchProps) {
  return (
    <View style={styles.switchRow}>
      <Text style={styles.switchLabel}>{label}</Text>
      <Switch
        accessibilityLabel={label}
        accessibilityRole="switch"
        accessibilityState={{ checked: value, disabled }}
        disabled={disabled}
        value={value}
        onValueChange={onValueChange}
        trackColor={{ false: palette.line, true: palette.primarySoft }}
        thumbColor={value ? palette.primary : '#F8F8F8'}
      />
    </View>
  );
}
