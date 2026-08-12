import { useState } from 'react';
import { View } from 'react-native';

import type {
  AnalysisMode,
  Product,
  ProductAnalysis,
  ProductImageVersion,
} from '@/api/types';
import {
  Button,
  Card,
  ConfirmActionPanel,
  Notice,
  SectionTitle,
} from '@/ui/components';

import { ProductPicker } from './campaign-workspace-controls';
import { styles } from './campaign-workspace.styles';
import type { ProductFormState } from './campaign-workspace-utils';
import { ProductAnalysisPanel } from './product-analysis-panel';
import { ProductFormPanel } from './product-form-panel';

interface ProductSectionProps {
  products: Product[];
  selectedProductId: string | null;
  selectedProduct: Product | null;
  showProductForm: boolean;
  editingProduct: boolean;
  deleteProductConfirmation: string | null;
  productForm: ProductFormState;
  settingsDiscountLimit: number;
  currentImageVersion: ProductImageVersion | null;
  selectedAnalysis: ProductAnalysis | null;
  previousAnalyses: ProductAnalysis[];
  analysisHistoryCount: number;
  imageVersionsLoadError: string | null;
  analysisHistoryLoadError: string | null;
  token: string | null;
  workspaceId: string | null;
  canEdit: boolean;
  isAdmin: boolean;
  disabled: boolean;
  loading: boolean;
  aiFeaturesEnabled: boolean;
  useDemoAnalysis: boolean;
  analysisMode: AnalysisMode;
  onStartNewProduct(): void;
  onCloseProductForm(): void;
  onProductFormChange(form: ProductFormState): void;
  onSaveProduct(): void;
  onSelectProduct(productId: string): void;
  onEditProduct(product: Product): void;
  onRequestDeleteProduct(productId: string): void;
  onConfirmDeleteProduct(): void;
  onCancelDeleteProduct(): void;
  onReloadAnalysis(): void;
  onChooseImage(source: 'library' | 'camera'): void;
  onAnalysisModeChange(mode: AnalysisMode): void;
  onAnalyze(): void;
  onSelectAnalysis(analysis: ProductAnalysis): void;
}

export function ProductSection({
  products,
  selectedProductId,
  selectedProduct,
  showProductForm,
  editingProduct,
  deleteProductConfirmation,
  productForm,
  settingsDiscountLimit,
  currentImageVersion,
  selectedAnalysis,
  previousAnalyses,
  analysisHistoryCount,
  imageVersionsLoadError,
  analysisHistoryLoadError,
  token,
  workspaceId,
  canEdit,
  isAdmin,
  disabled,
  loading,
  aiFeaturesEnabled,
  useDemoAnalysis,
  analysisMode,
  onStartNewProduct,
  onCloseProductForm,
  onProductFormChange,
  onSaveProduct,
  onSelectProduct,
  onEditProduct,
  onRequestDeleteProduct,
  onConfirmDeleteProduct,
  onCancelDeleteProduct,
  onReloadAnalysis,
  onChooseImage,
  onAnalysisModeChange,
  onAnalyze,
  onSelectAnalysis,
}: ProductSectionProps) {
  const [pickerWidth, setPickerWidth] = useState(0);

  return (
    <Card>
      <View style={styles.cardHeadingRow}>
        <SectionTitle
          eyebrow="1 · ÜRÜN"
          title="Kampanya ürününü seç"
          description="Fiyat ve maliyet, güvenlik için kayıtlı üründen okunur."
        />
        {canEdit ? (
          <Button
            title={showProductForm ? 'Vazgeç' : '+ Ürün ekle'}
            onPress={showProductForm ? onCloseProductForm : onStartNewProduct}
            disabled={disabled}
            variant="secondary"
            compact
          />
        ) : null}
      </View>

      {showProductForm && canEdit ? (
        <ProductFormPanel
          form={productForm}
          editing={editingProduct}
          settingsDiscountLimit={settingsDiscountLimit}
          loading={loading}
          disabled={disabled}
          onChange={onProductFormChange}
          onSave={onSaveProduct}
        />
      ) : null}

      {products.length === 0 && !showProductForm ? (
        <Notice>Henüz kayıtlı ürün yok. Kampanya oluşturmak için ilk ürününü ekle.</Notice>
      ) : null}
      <View
        onLayout={({ nativeEvent }) => {
          const nextWidth = nativeEvent.layout.width;
          setPickerWidth((current) => (
            Math.abs(current - nextWidth) >= 1 ? nextWidth : current
          ));
        }}>
        <ProductPicker
          products={products}
          selectedProductId={selectedProductId}
          disabled={disabled || showProductForm}
          tableLayout={pickerWidth >= 440}
          onSelect={onSelectProduct}
        />
      </View>

      {selectedProduct && canEdit && !showProductForm ? (
        <View style={styles.productActions}>
          <Button
            title="Seçili ürünü düzenle"
            onPress={() => onEditProduct(selectedProduct)}
            disabled={disabled}
            variant="secondary"
            compact
          />
          {isAdmin ? (
            <Button
              title={
                deleteProductConfirmation === selectedProduct.id
                  ? 'Silme seçildi'
                  : 'Ürünü sil'
              }
              onPress={() => onRequestDeleteProduct(selectedProduct.id)}
              disabled={disabled}
              variant="danger"
              compact
            />
          ) : null}
        </View>
      ) : null}

      {selectedProduct && !showProductForm ? (
        <ProductAnalysisPanel
          product={selectedProduct}
          currentImageVersion={currentImageVersion}
          selectedAnalysis={selectedAnalysis}
          previousAnalyses={previousAnalyses}
          analysisHistoryCount={analysisHistoryCount}
          imageVersionsLoadError={imageVersionsLoadError}
          analysisHistoryLoadError={analysisHistoryLoadError}
          token={token}
          workspaceId={workspaceId}
          canEdit={canEdit}
          disabled={disabled}
          loading={loading}
          aiFeaturesEnabled={aiFeaturesEnabled}
          useDemoAnalysis={useDemoAnalysis}
          analysisMode={analysisMode}
          onReload={onReloadAnalysis}
          onChooseImage={onChooseImage}
          onAnalysisModeChange={onAnalysisModeChange}
          onAnalyze={onAnalyze}
          onSelectAnalysis={onSelectAnalysis}
        />
      ) : null}

      {selectedProduct
        && deleteProductConfirmation === selectedProduct.id
        && !showProductForm ? (
          <ConfirmActionPanel
            message={`${selectedProduct.name} kalıcı olarak silinecek. Daha önce kampanyada kullanıldıysa sistem silmeye izin vermez.`}
            confirmTitle="Silme işlemini onayla"
            onConfirm={onConfirmDeleteProduct}
            onCancel={onCancelDeleteProduct}
            loading={loading}
            disabled={disabled}
            style={styles.deleteConfirmation}
          />
        ) : null}
    </Card>
  );
}
