import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Platform,
  RefreshControl,
  ScrollView,
  Share,
  Text,
  useWindowDimensions,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, ApiError } from '@/api/client';
import { createClientUuid } from '@/api/client-crypto';
import type {
  AccountUsage,
  Activity,
  AnalysisMode,
  BusinessSettings,
  CampaignGoal,
  CampaignPerformance,
  CampaignPublication,
  CampaignRecommendation,
  CampaignRecord,
  DiscountType,
  ModelTrainingConsent,
  Plan,
  Product,
  TeamInvitation,
  TeamInvitationSummary,
  TeamMember,
  VerificationDispatch,
} from '@/api/types';
import { useSession } from '@/auth/session-context';
import {
  clearRedemptionIntent,
  readRedemptionIntent,
  writeRedemptionIntent,
} from '@/auth/storage';
import {
  Button,
  Card,
  Notice,
  SectionTitle,
  VerificationPanel,
} from '@/ui/components';
import { palette } from '@/ui/theme';
import { mutationOutcomeIsUncertain } from '@/utils/api-errors';

import { FeatureShowcase, type ShowcaseTarget } from './feature-showcase';
import { ActivityFeed } from './activity-feed';
import { CampaignHistory } from './campaign-history';
import {
  CampaignProgress,
  VerificationItem,
} from './campaign-workspace-controls';
import { CampaignConstraintsSection } from './campaign-constraints-section';
import { CampaignGoalsSection } from './campaign-goals-section';
import {
  changeCampaignRedemption,
  loadPublishedCampaignDetails,
  publishCampaign as publishCampaignRequest,
  saveCampaignPerformance,
} from './campaign-publication-service';
import {
  createRecommendation,
  overrideCampaign as overrideCampaignRequest,
} from './campaign-recommendation-service';
import { styles } from './campaign-workspace.styles';
import {
  demoAnalysisEnabled,
  campaignProgressStage,
  emptyProductForm,
  formatDiscount,
  money,
  numberValue,
  productPayloadFromForm,
  type ProductFormState,
  roleLabel,
  selectedCampaignDecision,
  storedDecisionRank,
  type WorkspaceView,
} from './campaign-workspace-utils';
import { PlanOverview } from './plan-overview';
import { ProductSection } from './product-section';
import { PublicationPanel } from './publication-panel';
import { RecommendationPanel } from './recommendation-panel';
import { SettingsView } from './settings-view';
import { TeamSection, type TeamConfirmation } from './team-section';
import {
  UsageMetrics,
  WorkspaceAccountHeader,
  WorkspaceHero,
  WorkspaceNavigation,
  WorkspaceSwitcher,
} from './workspace-shell';
import { useWorkspaceMutation } from './use-workspace-mutation';
import { useProductAnalysisData } from './use-product-analysis-data';
import { useProductMediaActions } from './use-product-media-actions';

export function CampaignWorkspace() {
  const { workspaceId } = useSession();
  return <CampaignWorkspaceContent key={workspaceId ?? 'no-workspace'} />;
}
function CampaignWorkspaceContent() {
  const showInternalShowcase =
    __DEV__ && process.env.EXPO_PUBLIC_SHOW_FEATURE_SHOWCASE === 'true';
  const { token, account, workspaceId, selectWorkspace, refreshAccount, logout } = useSession();
  const { width } = useWindowDimensions();
  const compactLayout = width < 760;
  const [products, setProducts] = useState<Product[]>([]);
  const [campaigns, setCampaigns] = useState<CampaignRecord[]>([]);
  const [teamMembers, setTeamMembers] = useState<TeamMember[]>([]);
  const [pendingInvitations, setPendingInvitations] = useState<TeamInvitationSummary[]>([]);
  const [activities, setActivities] = useState<Activity[]>([]);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [usage, setUsage] = useState<AccountUsage | null>(null);
  const [activityLoadError, setActivityLoadError] = useState<string | null>(null);
  const [plansLoadError, setPlansLoadError] = useState<string | null>(null);
  const [businessSettings, setBusinessSettings] = useState<BusinessSettings | null>(null);
  const [settingsProfitTarget, setSettingsProfitTarget] = useState(0);
  const [settingsDiscountLimit, setSettingsDiscountLimit] = useState(30);
  const [selectedProductId, setSelectedProductId] = useState<string | null>(null);
  const [showProductForm, setShowProductForm] = useState(false);
  const [editingProductId, setEditingProductId] = useState<string | null>(null);
  const [deleteProductConfirmation, setDeleteProductConfirmation] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [initializingWorkspace, setInitializingWorkspace] = useState(Boolean(workspaceId));
  const [hydratedWorkspaceId, setHydratedWorkspaceId] = useState<string | null>(null);
  const [activeView, setActiveView] = useState<WorkspaceView>('campaign');
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [goals, setGoals] = useState<CampaignGoal[]>(['clear_stock', 'maximize_profit']);
  const [customProfit, setCustomProfit] = useState(false);
  const [profitTarget, setProfitTarget] = useState(0);
  const [customDiscountLimit, setCustomDiscountLimit] = useState(false);
  const [discountLimit, setDiscountLimit] = useState(30);
  const [useDemoAnalysis, setUseDemoAnalysis] = useState(false);
  const [analysisMode, setAnalysisMode] = useState<AnalysisMode>('fast');
  const [trainingConsent, setTrainingConsent] = useState<ModelTrainingConsent | null>(null);
  const [consentLoadError, setConsentLoadError] = useState<string | null>(null);
  const [consentAcknowledged, setConsentAcknowledged] = useState(false);
  const [revokeConsentConfirmation, setRevokeConsentConfirmation] = useState(false);
  const [recommendation, setRecommendation] = useState<CampaignRecommendation | null>(null);
  const [selectedDecision, setSelectedDecision] = useState(1);
  const [persistedDecisionRank, setPersistedDecisionRank] = useState(1);
  const [campaignAnalysisRunId, setCampaignAnalysisRunId] = useState<string | null>(null);
  const [overrideType, setOverrideType] = useState<DiscountType>('percentage');
  const [overrideValue, setOverrideValue] = useState('');
  const [publication, setPublication] = useState<CampaignPublication | null>(null);
  const [performance, setPerformance] = useState<CampaignPerformance | null>(null);
  const [performanceForm, setPerformanceForm] = useState({ sold: '0', revenue: '0', notes: '' });
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState<'editor' | 'viewer'>('editor');
  const [createdInvitation, setCreatedInvitation] = useState<TeamInvitation | null>(null);
  const [invitationShareFeedback, setInvitationShareFeedback] = useState<string | null>(null);
  const [teamConfirmation, setTeamConfirmation] = useState<TeamConfirmation | null>(null);
  const [cancelInvitationConfirmation, setCancelInvitationConfirmation] = useState<string | null>(null);
  const [verification, setVerification] = useState<{ channel: 'email' | 'phone'; secret: string; dispatch?: VerificationDispatch } | null>(null);
  const activeWorkspaceIdRef = useRef<string | null>(workspaceId);
  const selectedProductIdRef = useRef<string | null>(selectedProductId);
  const activeCampaignIdRef = useRef<string | null>(null);
  const workspaceRequestGeneration = useRef(0);
  const campaignDetailGeneration = useRef(0);
  const invitationRequestGeneration = useRef(0);
  const pendingRedemptionIntent = useRef<{
    campaignId: string;
    action: 'redeem' | 'reverse';
    id: string;
  } | null>(null);
  const hydratedWorkspaceIdRef = useRef<string | null>(null);

  const [productForm, setProductForm] = useState<ProductFormState>(emptyProductForm);
  const {
    currentImageVersion,
    productAnalysis,
    productAnalysisHistory,
    imageVersionsLoadError,
    analysisHistoryLoadError,
    reload: reloadProductAnalysisData,
    recordImageVersion,
    recordAnalysis,
    selectAnalysis,
  } = useProductAnalysisData({
    token,
    workspaceId,
    productId: selectedProductId,
  });
  const accountWorkspace = account?.workspaces.find((item) => item.id === workspaceId) ?? null;
  const currentTeamRole = teamMembers.find((member) => member.user_id === account?.id)?.role;
  const workspace = accountWorkspace
    ? { ...accountWorkspace, role: currentTeamRole ?? accountWorkspace.role }
    : null;
  const workspaceHydrated = !workspaceId || hydratedWorkspaceId === workspaceId;
  const {
    interactionStateRef,
    loading,
    runMutation,
    runWorkspaceMutation,
  } = useWorkspaceMutation({
    workspaceId,
    activeWorkspaceIdRef,
    hydratedWorkspaceIdRef,
    workspaceRequestGeneration,
  });

  const loadTrainingConsent = useCallback(async (
    targetWorkspaceId: string,
    generation = workspaceRequestGeneration.current,
  ): Promise<boolean> => {
    if (!token) return false;
    setConsentLoadError(null);
    try {
      const nextConsent = await api.modelTrainingConsent(token, targetWorkspaceId);
      if (
        generation !== workspaceRequestGeneration.current ||
        activeWorkspaceIdRef.current !== targetWorkspaceId
      ) return false;
      setTrainingConsent(nextConsent);
      setConsentAcknowledged(false);
      setRevokeConsentConfirmation(false);
      return true;
    } catch (reason) {
      if (
        generation === workspaceRequestGeneration.current &&
        activeWorkspaceIdRef.current === targetWorkspaceId
      ) {
        setTrainingConsent(null);
        setConsentLoadError(
          reason instanceof ApiError ? reason.message : 'Model geliştirme tercihi alınamadı.',
        );
      }
      return false;
    }
  }, [token]);

  const loadWorkspace = useCallback(async (showError = true): Promise<boolean> => {
    if (!token || !workspaceId) return false;
    const targetWorkspaceId = workspaceId;
    const generation = ++workspaceRequestGeneration.current;
    try {
      const plansRequest = api.plans()
        .then((value) => ({ value, error: null as string | null }))
        .catch((reason: unknown) => ({
          value: [] as Plan[],
          error: reason instanceof ApiError ? reason.message : 'Plan bilgileri alınamadı.',
        }));
      const activityRequest = api.activity(token, targetWorkspaceId, 50, 0)
        .then((value) => ({ value, error: null as string | null }))
        .catch((reason: unknown) => ({
          value: [] as Activity[],
          error: reason instanceof ApiError ? reason.message : 'İşletme hareketleri alınamadı.',
        }));
      const [nextProducts, nextUsage, nextCampaigns, nextTeamMembers, nextSettings, nextInvitations, nextPlans, nextActivities] = await Promise.all([
        api.products(token, targetWorkspaceId),
        api.usage(token, targetWorkspaceId),
        api.campaigns(token, targetWorkspaceId),
        api.team(token, targetWorkspaceId),
        api.businessSettings(token, targetWorkspaceId),
        api.pendingTeamInvitations(token, targetWorkspaceId).catch((reason: unknown) => {
          if (reason instanceof ApiError && reason.status === 403) return [];
          throw reason;
        }),
        plansRequest,
        activityRequest,
      ]);
      if (
        generation !== workspaceRequestGeneration.current ||
        activeWorkspaceIdRef.current !== targetWorkspaceId
      ) return false;
      setProducts(nextProducts);
      setUsage(nextUsage);
      setCampaigns(nextCampaigns);
      setTeamMembers(nextTeamMembers);
      setPendingInvitations(nextInvitations);
      setPlans(nextPlans.value);
      setPlansLoadError(nextPlans.error);
      setActivities(nextActivities.value);
      setActivityLoadError(nextActivities.error);
      setBusinessSettings(nextSettings);
      setSettingsProfitTarget(Number(nextSettings.default_profit_target_percentage));
      setSettingsDiscountLimit(Number(nextSettings.max_automatic_discount_percentage));
      setSelectedProductId((current) =>
        current && nextProducts.some((product) => product.id === current)
          ? current
          : nextProducts[0]?.id ?? null,
      );
      hydratedWorkspaceIdRef.current = targetWorkspaceId;
      setHydratedWorkspaceId(targetWorkspaceId);
      void loadTrainingConsent(targetWorkspaceId, generation);
      return true;
    } catch (reason) {
      if (
        showError &&
        generation === workspaceRequestGeneration.current &&
        activeWorkspaceIdRef.current === targetWorkspaceId
      ) {
        setError(reason instanceof ApiError ? reason.message : 'İşletme verileri alınamadı.');
      }
      return false;
    }
  }, [loadTrainingConsent, token, workspaceId]);

  useEffect(() => {
    let cancelled = false;
    activeWorkspaceIdRef.current = workspaceId;
    hydratedWorkspaceIdRef.current = null;
    const initializeWorkspace = async () => {
      await Promise.resolve();
      if (cancelled) return;
      setHydratedWorkspaceId(null);
      setInitializingWorkspace(Boolean(token && workspaceId));
      await loadWorkspace();
      if (!cancelled) setInitializingWorkspace(false);
    };
    void initializeWorkspace();
    return () => {
      cancelled = true;
      workspaceRequestGeneration.current += 1;
      campaignDetailGeneration.current += 1;
      invitationRequestGeneration.current += 1;
      activeCampaignIdRef.current = null;
    };
  }, [loadWorkspace, token, workspaceId]);

  useEffect(() => {
    selectedProductIdRef.current = selectedProductId;
  }, [selectedProductId]);

  const selectedProduct = products.find((product) => product.id === selectedProductId) ?? null;
  const selectedCurrentImageVersion = currentImageVersion?.product_id === selectedProductId
    ? currentImageVersion
    : null;
  const selectedProductAnalysisHistory = productAnalysisHistory.filter(
    (item) => item.product_id === selectedProductId,
  );
  const selectedProductAnalysis = campaignAnalysisRunId
    ? selectedProductAnalysisHistory.find(
        (item) => item.analysis_run_id === campaignAnalysisRunId,
      ) ?? null
    : productAnalysis?.product_id === selectedProductId
      ? productAnalysis
      : null;
  const otherProductAnalyses = selectedProductAnalysisHistory.filter(
    (item) => item.analysis_run_id !== selectedProductAnalysis?.analysis_run_id,
  );
  const canEdit = workspace?.role === 'admin' || workspace?.role === 'editor';
  const interactionBusy =
    loading || refreshing || initializingWorkspace || !workspaceHydrated;
  const {
    mediaBusy,
    chooseProductImage,
    analyzeSelectedProductImage,
  } = useProductMediaActions({
    token,
    accountId: account?.id ?? null,
    workspaceId,
    product: selectedProduct,
    currentImageVersion: selectedCurrentImageVersion,
    canEdit,
    aiFeaturesEnabled: Boolean(usage?.ai_features_enabled),
    analysisMode,
    useDemoAnalysis,
    interactionBusy,
    workspaceHydrated,
    activeWorkspaceIdRef,
    selectedProductIdRef,
    workspaceRequestGenerationRef: workspaceRequestGeneration,
    interactionStateRef,
    onImageUploaded: (version, nextProducts) => {
      clearRecommendationState();
      setProducts(nextProducts);
      recordImageVersion(version);
    },
    onAnalysisCompleted: recordAnalysis,
    onUsageUpdated: setUsage,
    onError: setError,
    onSuccess: setSuccess,
  });
  const sessionBusy = loading || refreshing || mediaBusy;
  const navigationBusy = interactionBusy;
  const campaignInteractionBusy = interactionBusy || mediaBusy;
  const inheritedProfitTarget = Number(
    selectedProduct?.profit_target_percentage ??
    businessSettings?.default_profit_target_percentage ??
    0,
  );
  const inheritedDiscountLimit = Number(
    selectedProduct?.max_automatic_discount_percentage ??
    businessSettings?.max_automatic_discount_percentage ??
    30,
  );
  const inheritedProfitSource = selectedProduct && selectedProduct.profit_target_percentage !== null
    ? 'Ürün ayarı'
    : 'Genel işletme ayarı';
  const inheritedDiscountSource = selectedProduct && selectedProduct.max_automatic_discount_percentage !== null
    ? 'Ürün ayarı'
    : 'Genel işletme ayarı';
  const needsEmailVerification = !account?.email_verified;
  const needsBusinessPhoneVerification = Boolean(
    workspace?.role === 'admin' &&
    usage?.subscription_status === 'pending_verification' &&
    !account?.phone_verified,
  );
  const waitingForWorkspaceAdmin = Boolean(
    workspace &&
    workspace.role !== 'admin' &&
    usage &&
    usage?.subscription_status !== 'active',
  );

  function changeWorkspace(nextWorkspaceId: string) {
    if (interactionStateRef.current !== 'idle' || nextWorkspaceId === workspaceId) return;
    activeWorkspaceIdRef.current = nextWorkspaceId;
    hydratedWorkspaceIdRef.current = null;
    setHydratedWorkspaceId(null);
    workspaceRequestGeneration.current += 1;
    campaignDetailGeneration.current += 1;
    invitationRequestGeneration.current += 1;
    activeCampaignIdRef.current = null;
    selectWorkspace(nextWorkspaceId);
  }

  function clearRecommendationState() {
    campaignDetailGeneration.current += 1;
    activeCampaignIdRef.current = null;
    pendingRedemptionIntent.current = null;
    setRecommendation(null);
    setPublication(null);
    setPerformance(null);
    setPerformanceForm({ sold: '0', revenue: '0', notes: '' });
    setSelectedDecision(1);
    setPersistedDecisionRank(1);
    setCampaignAnalysisRunId(null);
  }

  async function refresh() {
    if (interactionStateRef.current !== 'idle' || mediaBusy) return;
    interactionStateRef.current = 'refresh';
    setRefreshing(true);
    setError(null);
    const targetWorkspaceId = workspaceId;
    const campaignId = recommendation?.campaign_id;
    const detailGeneration = ++campaignDetailGeneration.current;
    try {
      await Promise.all([loadWorkspace(), refreshAccount()]);
      await reloadProductAnalysisData();
      if (token && targetWorkspaceId && campaignId && publication) {
        const details = await loadPublishedCampaignDetails(
          token,
          targetWorkspaceId,
          campaignId,
        );
        if (
          detailGeneration === campaignDetailGeneration.current &&
          activeWorkspaceIdRef.current === targetWorkspaceId
        ) {
          setPublication(details.publication);
          setPerformanceState(details.performance);
        }
      }
    } catch (reason) {
      if (
        detailGeneration === campaignDetailGeneration.current &&
        activeWorkspaceIdRef.current === targetWorkspaceId
      ) {
        setError(reason instanceof ApiError ? reason.message : 'Veriler yenilenemedi. Lütfen tekrar dene.');
      }
    } finally {
      if (interactionStateRef.current === 'refresh') {
        interactionStateRef.current = 'idle';
        setRefreshing(false);
      }
    }
  }

  function toggleGoal(goal: CampaignGoal) {
    if (interactionStateRef.current !== 'idle') return;
    clearRecommendationState();
    setGoals((current) =>
      current.includes(goal) ? current.filter((item) => item !== goal) : [...current, goal],
    );
  }

  function startNewProduct() {
    if (interactionStateRef.current !== 'idle') return;
    setEditingProductId(null);
    setDeleteProductConfirmation(null);
    setProductForm(emptyProductForm);
    setShowProductForm(true);
  }

  function startEditingProduct(product: Product) {
    if (interactionStateRef.current !== 'idle' || !canEdit) return;
    setEditingProductId(product.id);
    setDeleteProductConfirmation(null);
    setProductForm({
      name: product.name,
      category: product.category,
      price: String(product.price),
      cost: String(product.cost),
      stock: String(product.stock),
      customProfitTarget: product.profit_target_percentage !== null,
      profitTarget: Number(product.profit_target_percentage ?? businessSettings?.default_profit_target_percentage ?? 0),
      customDiscountLimit: product.max_automatic_discount_percentage !== null,
      discountLimit: Number(product.max_automatic_discount_percentage ?? businessSettings?.max_automatic_discount_percentage ?? 30),
    });
    setShowProductForm(true);
  }

  function closeProductForm() {
    if (interactionStateRef.current !== 'idle') return;
    setEditingProductId(null);
    setProductForm(emptyProductForm);
    setShowProductForm(false);
  }

  async function saveProduct() {
    if (loading || !token || !account || !workspaceId || !canEdit) return;
    const payload = productPayloadFromForm(productForm);
    if (!payload) {
      setSuccess(null);
      setError('Ürün alanlarını geçerli değerlerle doldurmalısın.');
      return;
    }
    const actorId = account.id;
    const targetWorkspaceId = workspaceId;
    const targetProductId = editingProductId;
    await runWorkspaceMutation(async () => {
      setError(null);
      setSuccess(null);
      try {
        const product = targetProductId
          ? await api.updateProduct(token, targetWorkspaceId, targetProductId, payload)
          : await api.createProduct(token, actorId, targetWorkspaceId, payload);
        if (activeWorkspaceIdRef.current !== targetWorkspaceId) return;
        clearRecommendationState();
        setProducts((current) => targetProductId
          ? current.map((item) => item.id === product.id ? product : item)
          : [product, ...current]);
        setSelectedProductId(product.id);
        setProductForm(emptyProductForm);
        setEditingProductId(null);
        setShowProductForm(false);
        setSuccess(targetProductId
          ? `${product.name} ürünü güncellendi.`
          : `${product.name} ürün havuzuna eklendi.`);
        if (!targetProductId) {
          try {
            const nextUsage = await api.usage(token, targetWorkspaceId);
            if (activeWorkspaceIdRef.current === targetWorkspaceId) setUsage(nextUsage);
          } catch {
            if (activeWorkspaceIdRef.current === targetWorkspaceId) setError('Ürün eklendi ancak kullanım sayacı yenilenemedi. Ekranı yenileyebilirsin.');
          }
        }
      } catch (reason) {
        if (activeWorkspaceIdRef.current === targetWorkspaceId) setError(reason instanceof ApiError ? reason.message : 'Ürün kaydedilemedi.');
      }
    });
  }

  async function deleteSelectedProduct() {
    if (
      loading || !token || !workspaceId || workspace?.role !== 'admin' ||
      !selectedProduct || deleteProductConfirmation !== selectedProduct.id
    ) return;
    const targetWorkspaceId = workspaceId;
    const targetProduct = selectedProduct;
    await runWorkspaceMutation(async () => {
      setError(null);
      setSuccess(null);
      try {
        await api.deleteProduct(token, targetWorkspaceId, targetProduct.id);
        if (activeWorkspaceIdRef.current !== targetWorkspaceId) return;
        const nextProducts = products.filter((item) => item.id !== targetProduct.id);
        clearRecommendationState();
        setProducts(nextProducts);
        setSelectedProductId(nextProducts[0]?.id ?? null);
        setDeleteProductConfirmation(null);
        setEditingProductId(null);
        setProductForm(emptyProductForm);
        setShowProductForm(false);
        setSuccess(`${targetProduct.name} ürün havuzundan silindi.`);
        try {
          const nextUsage = await api.usage(token, targetWorkspaceId);
          if (activeWorkspaceIdRef.current === targetWorkspaceId) setUsage(nextUsage);
        } catch {
          if (activeWorkspaceIdRef.current === targetWorkspaceId) setError('Ürün silindi ancak kullanım sayacı yenilenemedi.');
        }
      } catch (reason) {
        if (reason instanceof ApiError && reason.status === 0) {
          await loadWorkspace(false);
          if (activeWorkspaceIdRef.current === targetWorkspaceId) {
            setError('Silme yanıtı alınamadı; ürün listesi sunucudan yeniden yüklendi.');
          }
        } else if (activeWorkspaceIdRef.current === targetWorkspaceId) {
          setError(reason instanceof ApiError ? reason.message : 'Ürün silinemedi.');
        }
      }
    });
  }

  async function saveBusinessSettings() {
    if (loading || !token || !workspaceId || workspace?.role !== 'admin') return;
    const targetWorkspaceId = workspaceId;
    await runWorkspaceMutation(async () => {
      setError(null);
      setSuccess(null);
      try {
        const nextSettings = await api.updateBusinessSettings(token, targetWorkspaceId, {
          default_profit_target_percentage: settingsProfitTarget,
          max_automatic_discount_percentage: settingsDiscountLimit,
        });
        if (activeWorkspaceIdRef.current !== targetWorkspaceId) return;
        clearRecommendationState();
        setBusinessSettings(nextSettings);
        setSettingsProfitTarget(Number(nextSettings.default_profit_target_percentage));
        setSettingsDiscountLimit(Number(nextSettings.max_automatic_discount_percentage));
        setSuccess('Genel işletme ayarları kaydedildi. Yeni kampanyalar bu değerleri kullanacak.');
      } catch (reason) {
        if (activeWorkspaceIdRef.current === targetWorkspaceId) {
          setError(reason instanceof ApiError ? reason.message : 'İşletme ayarları kaydedilemedi.');
        }
      }
    });
  }

  async function changeTrainingConsent(granted: boolean) {
    if (loading || !token || !workspaceId || workspace?.role !== 'admin') return;
    if (granted && !consentAcknowledged) {
      setError('İzin vermeden önce bilgilendirme metnini okuyup onaylamalısın.');
      return;
    }
    if (!granted && !revokeConsentConfirmation) return;
    const targetWorkspaceId = workspaceId;
    await runWorkspaceMutation(async () => {
      setError(null);
      setSuccess(null);
      try {
        if (granted && !trainingConsent) {
          setError('Güncel izin metni yüklenmeden izin verilemez. Lütfen tekrar dene.');
          return;
        }
        const nextConsent = await api.updateModelTrainingConsent(
          token,
          targetWorkspaceId,
          {
            granted,
            acknowledged: granted ? true : undefined,
            ...(granted && trainingConsent
              ? {
                  policy_version: trainingConsent.policy_version,
                  notice_sha256: trainingConsent.notice_sha256,
                }
              : {}),
          },
        );
        if (activeWorkspaceIdRef.current !== targetWorkspaceId) return;
        setTrainingConsent(nextConsent);
        setConsentAcknowledged(false);
        setRevokeConsentConfirmation(false);
        setSuccess(
          granted
            ? 'İsteğe bağlı model geliştirme izni kaydedildi. Bu izin hizmeti kullanma şartı değildir.'
            : 'Model geliştirme izni geri alındı. Yeni ikincil kullanım için izin kapatıldı.',
        );
      } catch (reason) {
        if (activeWorkspaceIdRef.current === targetWorkspaceId) {
          setError(reason instanceof ApiError ? reason.message : 'Model geliştirme izni güncellenemedi.');
        }
      }
    });
  }

  async function shareTeamInvitation() {
    if (!createdInvitation) return;
    setInvitationShareFeedback(null);
    try {
      await Share.share({
        title: `${workspace?.name ?? 'EsnafOS AI'} ekip daveti`,
        message: createdInvitation.invite_link,
        url: createdInvitation.invite_link,
      });
    } catch {
      if (Platform.OS === 'web' && typeof navigator !== 'undefined' && navigator.clipboard) {
        try {
          await navigator.clipboard.writeText(createdInvitation.invite_link);
          setInvitationShareFeedback('Paylaşım penceresi açılamadı; davet bağlantısı panoya kopyalandı.');
          return;
        } catch {
          // The selectable invitation link below remains the final fallback.
        }
      }
      setInvitationShareFeedback('Paylaşım bu cihazda desteklenmiyor. Davet bağlantısını seçip kopyalayabilirsin.');
    }
  }

  async function createTeamInvitation() {
    if (loading || !token || !account || !workspaceId || workspace?.role !== 'admin') return;
    const actorId = account.id;
    const targetWorkspaceId = workspaceId;
    const email = inviteEmail.trim().toLowerCase();
    if (!email.includes('@')) {
      setError('Davet için geçerli bir e-posta adresi gir.');
      return;
    }
    await runWorkspaceMutation(async () => {
      const invitationGeneration = ++invitationRequestGeneration.current;
      setError(null);
      setSuccess(null);
      setCreatedInvitation(null);
      setInvitationShareFeedback(null);
      try {
        const invitation = await api.inviteTeamMember(token, actorId, targetWorkspaceId, {
          email,
          role: inviteRole,
        });
        if (
          invitationGeneration !== invitationRequestGeneration.current ||
          activeWorkspaceIdRef.current !== targetWorkspaceId
        ) return;
        setCreatedInvitation(invitation);
        setInviteEmail('');
        setSuccess(`${invitation.email} için ekip daveti oluşturuldu.`);
        try {
          const nextInvitations = await api.pendingTeamInvitations(token, targetWorkspaceId);
          if (
            invitationGeneration === invitationRequestGeneration.current &&
            activeWorkspaceIdRef.current === targetWorkspaceId
          ) setPendingInvitations(nextInvitations);
        } catch {
          if (
            invitationGeneration === invitationRequestGeneration.current &&
            activeWorkspaceIdRef.current === targetWorkspaceId
          ) setError('Davet oluşturuldu ancak bekleyen davet listesi yenilenemedi.');
        }
      } catch (reason) {
        if (
          invitationGeneration === invitationRequestGeneration.current &&
          activeWorkspaceIdRef.current === targetWorkspaceId
        ) setError(reason instanceof ApiError ? reason.message : 'Ekip daveti oluşturulamadı.');
      }
    });
  }

  async function cancelConfirmedInvitation(invitation: TeamInvitationSummary) {
    if (
      loading || !token || !workspaceId || workspace?.role !== 'admin' ||
      cancelInvitationConfirmation !== invitation.id
    ) return;
    const targetWorkspaceId = workspaceId;
    await runWorkspaceMutation(async () => {
      setError(null);
      setSuccess(null);
      try {
        await api.cancelTeamInvitation(token, targetWorkspaceId, invitation.id);
        if (activeWorkspaceIdRef.current !== targetWorkspaceId) return;
        setPendingInvitations((current) => current.filter((item) => item.id !== invitation.id));
        setCancelInvitationConfirmation(null);
        if (createdInvitation?.id === invitation.id) {
          setCreatedInvitation(null);
          setInvitationShareFeedback(null);
        }
        setSuccess(`${invitation.email} adresine gönderilen davet iptal edildi.`);
      } catch (reason) {
        if (reason instanceof ApiError && reason.status === 0) {
          const nextInvitations = await api.pendingTeamInvitations(token, targetWorkspaceId).catch(() => null);
          if (nextInvitations && activeWorkspaceIdRef.current === targetWorkspaceId) {
            setPendingInvitations(nextInvitations);
          }
          if (activeWorkspaceIdRef.current === targetWorkspaceId) {
            setError('İptal yanıtı alınamadı; bekleyen davetler sunucudan yeniden yüklendi.');
          }
        } else if (activeWorkspaceIdRef.current === targetWorkspaceId) {
          setError(reason instanceof ApiError ? reason.message : 'Davet iptal edilemedi.');
        }
      }
    });
  }

  async function changeTeamMemberRole(member: TeamMember, role: 'editor' | 'viewer') {
    if (
      loading || !token || !workspaceId || workspace?.role !== 'admin' ||
      member.role === 'admin' || member.role === role
    ) return;
    const targetWorkspaceId = workspaceId;
    await runWorkspaceMutation(async () => {
      setError(null);
      setSuccess(null);
      setTeamConfirmation(null);
      try {
        const updatedMember = await api.updateTeamMemberRole(
          token,
          targetWorkspaceId,
          member.user_id,
          role,
        );
        if (activeWorkspaceIdRef.current !== targetWorkspaceId) return;
        setTeamMembers((current) => current.map((item) =>
          item.user_id === updatedMember.user_id ? updatedMember : item));
        setSuccess(`${member.display_name} artık ${roleLabel(role)} rolünde.`);
      } catch (reason) {
        if (activeWorkspaceIdRef.current === targetWorkspaceId) {
          setError(reason instanceof ApiError ? reason.message : 'Ekip üyesinin rolü değiştirilemedi.');
        }
      }
    });
  }

  async function removeConfirmedTeamMember(member: TeamMember) {
    if (
      loading || !token || !workspaceId || workspace?.role !== 'admin' ||
      member.role === 'admin' || teamConfirmation?.action !== 'remove' ||
      teamConfirmation.userId !== member.user_id
    ) return;
    const targetWorkspaceId = workspaceId;
    await runWorkspaceMutation(async () => {
      setError(null);
      setSuccess(null);
      try {
        await api.removeTeamMember(token, targetWorkspaceId, member.user_id);
        if (activeWorkspaceIdRef.current !== targetWorkspaceId) return;
        setTeamMembers((current) => current.filter((item) => item.user_id !== member.user_id));
        setTeamConfirmation(null);
        setSuccess(`${member.display_name} ekip havuzundan çıkarıldı.`);
        try {
          const nextUsage = await api.usage(token, targetWorkspaceId);
          if (activeWorkspaceIdRef.current === targetWorkspaceId) setUsage(nextUsage);
        } catch {
          if (activeWorkspaceIdRef.current === targetWorkspaceId) setError('Üye çıkarıldı ancak ekip kullanım sayacı yenilenemedi.');
        }
      } catch (reason) {
        if (reason instanceof ApiError && reason.status === 0) {
          const nextTeam = await api.team(token, targetWorkspaceId).catch(() => null);
          if (nextTeam && activeWorkspaceIdRef.current === targetWorkspaceId) setTeamMembers(nextTeam);
          if (activeWorkspaceIdRef.current === targetWorkspaceId) setError('Üye çıkarma yanıtı alınamadı; ekip listesi sunucudan yeniden yüklendi.');
        } else if (activeWorkspaceIdRef.current === targetWorkspaceId) {
          setError(reason instanceof ApiError ? reason.message : 'Ekip üyesi çıkarılamadı.');
        }
      }
    });
  }

  async function transferConfirmedAdmin(member: TeamMember) {
    if (
      loading || !token || !workspaceId || workspace?.role !== 'admin' ||
      member.role === 'admin' || teamConfirmation?.action !== 'transfer' ||
      teamConfirmation.userId !== member.user_id
    ) return;
    const targetWorkspaceId = workspaceId;
    await runWorkspaceMutation(async () => {
      setError(null);
      setSuccess(null);
      try {
        const nextTeam = await api.transferTeamAdmin(token, targetWorkspaceId, member.user_id);
        if (activeWorkspaceIdRef.current !== targetWorkspaceId) return;
        setTeamMembers(nextTeam);
        setTeamConfirmation(null);
        try {
          await refreshAccount();
        } catch {
          if (activeWorkspaceIdRef.current === targetWorkspaceId) {
            setError('Yöneticilik devredildi ancak hesap özeti yenilenemedi. Güncel rol ekip listesinden uygulandı.');
          }
        }
        if (activeWorkspaceIdRef.current === targetWorkspaceId) {
          setSuccess(`Yöneticilik ${member.display_name} kullanıcısına devredildi. Rolün düzenleyici olarak güncellendi.`);
        }
      } catch (reason) {
        if (reason instanceof ApiError && reason.status === 0) {
          const nextTeam = await api.team(token, targetWorkspaceId).catch(() => null);
          if (nextTeam && activeWorkspaceIdRef.current === targetWorkspaceId) setTeamMembers(nextTeam);
          await refreshAccount().catch(() => undefined);
          if (activeWorkspaceIdRef.current === targetWorkspaceId) setError('Devir yanıtı alınamadı; ekip ve hesap bilgileri sunucudan yeniden yüklendi.');
        } else if (activeWorkspaceIdRef.current === targetWorkspaceId) {
          setError(reason instanceof ApiError ? reason.message : 'Yöneticilik devredilemedi.');
        }
      }
    });
  }

  async function signOut() {
    await runMutation(async () => {
      setError(null);
      setSuccess(null);
      try {
        await logout();
      } catch (reason) {
        setError(reason instanceof Error ? reason.message : 'Güvenli çıkış tamamlanamadı.');
      }
    });
  }

  async function generateRecommendation() {
    if (campaignInteractionBusy || !token || !account || !workspaceId || !selectedProduct || !canEdit) return;
    const actorId = account.id;
    const targetWorkspaceId = workspaceId;
    if (goals.length === 0) {
      setError('En az bir kampanya amacı seçmelisin. Seçim sırası önceliği belirler.');
      return;
    }
    await runWorkspaceMutation(async () => {
      const detailGeneration = ++campaignDetailGeneration.current;
      setError(null);
      setSuccess(null);
      try {
        const result = await createRecommendation({
          token,
          actorId,
          workspaceId: targetWorkspaceId,
          productId: selectedProduct.id,
          productUpdatedAt: selectedProduct.updated_at,
          imageVersionId: selectedCurrentImageVersion?.id ?? null,
          effectiveProfitTarget: customProfit ? profitTarget : inheritedProfitTarget,
          effectiveDiscountLimit: customDiscountLimit ? discountLimit : inheritedDiscountLimit,
          goals,
          analysisMode,
          useDemoAnalysis,
          customProfit,
          profitTarget,
          customDiscountLimit,
          discountLimit,
        });
        if (
          detailGeneration !== campaignDetailGeneration.current ||
          activeWorkspaceIdRef.current !== targetWorkspaceId
        ) return;
        activeCampaignIdRef.current = result.recommendation.campaign_id ?? null;
        setRecommendation(result.recommendation);
        setCampaignAnalysisRunId(result.recommendation.analysis_run_id ?? null);
        setSelectedDecision(1);
        setPersistedDecisionRank(1);
        if (result.usage) setUsage(result.usage);
        if (result.campaigns) setCampaigns(result.campaigns);
        if (result.refreshFailed) {
          setError('Öneri oluşturuldu ancak kullanım ve geçmiş bilgileri yenilenemedi.');
        }
      } catch (reason) {
        if (
          detailGeneration === campaignDetailGeneration.current &&
          activeWorkspaceIdRef.current === targetWorkspaceId
        ) setError(reason instanceof ApiError ? reason.message : 'Kampanya önerisi üretilemedi.');
      }
    });
  }

  async function applyOverride() {
    if (campaignInteractionBusy || !token || !workspaceId || !recommendation?.campaign_id || !canEdit) return;
    const targetWorkspaceId = workspaceId;
    const campaignId = recommendation.campaign_id;
    const value = numberValue(overrideValue);
    if (!Number.isFinite(value) || value < 0) {
      setError('Manuel indirim için sıfır veya daha büyük geçerli bir değer gir.');
      return;
    }
    if (overrideType === 'percentage' && (!Number.isInteger(value) || value > 100)) {
      setError('Yüzdelik manuel indirim 0-100 arasında tam sayı olmalıdır.');
      return;
    }
    await runWorkspaceMutation(async () => {
      const detailGeneration = ++campaignDetailGeneration.current;
      setError(null);
      try {
        const result = await overrideCampaignRequest({
          token,
          workspaceId: targetWorkspaceId,
          campaignId,
          discountType: overrideType,
          value,
        });
        if (
          detailGeneration !== campaignDetailGeneration.current ||
          activeWorkspaceIdRef.current !== targetWorkspaceId ||
          activeCampaignIdRef.current !== campaignId
        ) return;
        activeCampaignIdRef.current = result.record.id;
        setRecommendation({
          ...result.record.decision_details,
          campaign_id: result.record.id,
        });
        setSelectedDecision(0);
        setPersistedDecisionRank(0);
        setOverrideValue('');
        setSuccess('Manuel karar kaydedildi; sistemin özgün önerisi korunuyor.');
        if (result.campaigns) setCampaigns(result.campaigns);
        if (result.publication) setPublication(result.publication);
        if (result.performance) setPerformanceState(result.performance);
        if (result.refreshFailed) {
          setError('Manuel karar kaydedildi ancak kampanya ayrıntıları yenilenemedi.');
        }
      } catch (reason) {
        if (
          detailGeneration === campaignDetailGeneration.current &&
          activeWorkspaceIdRef.current === targetWorkspaceId &&
          activeCampaignIdRef.current === campaignId
        ) setError(reason instanceof ApiError ? reason.message : 'Manuel karar kaydedilemedi.');
      }
    });
  }

  async function selectRecommendationDecision(rank: number) {
    if (campaignInteractionBusy || !recommendation || rank === selectedDecision) return;
    if (
      !canEdit
      || !recommendation.campaign_id
      || !token
      || !workspaceId
    ) {
      setSelectedDecision(rank);
      return;
    }
    const targetWorkspaceId = workspaceId;
    const campaignId = recommendation.campaign_id;
    await runWorkspaceMutation(async () => {
      const detailGeneration = ++campaignDetailGeneration.current;
      setError(null);
      setSuccess(null);
      try {
        const record = await api.selectCampaignDecision(
          token,
          targetWorkspaceId,
          campaignId,
          rank,
        );
        if (
          detailGeneration !== campaignDetailGeneration.current
          || activeWorkspaceIdRef.current !== targetWorkspaceId
          || activeCampaignIdRef.current !== campaignId
        ) return;
        setRecommendation({ ...record.decision_details, campaign_id: record.id });
        setSelectedDecision(rank);
        setPersistedDecisionRank(rank);
        setCampaigns((current) => current.map((item) => (
          item.id === record.id ? record : item
        )));
        setSuccess('Kampanya kararı kaydedildi.');
      } catch (reason) {
        if (
          detailGeneration === campaignDetailGeneration.current
          && activeWorkspaceIdRef.current === targetWorkspaceId
          && activeCampaignIdRef.current === campaignId
        ) {
          setError(
            reason instanceof ApiError
              ? reason.message
              : 'Kampanya kararı kaydedilemedi.',
          );
        }
      }
    });
  }

  function setPerformanceState(next: CampaignPerformance) {
    setPerformance(next);
    setPerformanceForm({
      sold: String(next.sold_quantity),
      revenue: String(next.realized_revenue),
      notes: next.performance_notes ?? '',
    });
  }

  async function publishCampaign() {
    if (campaignInteractionBusy || !token || !workspaceId || !recommendation?.campaign_id || !canEdit) return;
    const targetWorkspaceId = workspaceId;
    const campaignId = recommendation.campaign_id;
    const decisionRank = selectedDecision;
    await runWorkspaceMutation(async () => {
      const detailGeneration = ++campaignDetailGeneration.current;
      setError(null);
      try {
        if (decisionRank !== persistedDecisionRank) {
          await api.selectCampaignDecision(
            token,
            targetWorkspaceId,
            campaignId,
            decisionRank,
          );
          if (
            detailGeneration !== campaignDetailGeneration.current ||
            activeWorkspaceIdRef.current !== targetWorkspaceId ||
            activeCampaignIdRef.current !== campaignId
          ) return;
          setPersistedDecisionRank(decisionRank);
        }
        const result = await publishCampaignRequest({
          token,
          workspaceId: targetWorkspaceId,
          campaignId,
        });
        if (
          detailGeneration !== campaignDetailGeneration.current ||
          activeWorkspaceIdRef.current !== targetWorkspaceId ||
          activeCampaignIdRef.current !== campaignId
        ) return;
        setPublication(result.publication);
        setSuccess('Kampanya yayınlandı; QR görseli ve normal bağlantı hazır.');
        if (result.performance) setPerformanceState(result.performance);
        if (result.campaigns) setCampaigns(result.campaigns);
        if (result.usage) setUsage(result.usage);
        if (result.refreshFailed) {
          setError(
            'Kampanya yayınlandı ancak performans veya kullanım bilgileri yenilenemedi.',
          );
        }
      } catch (reason) {
        if (
          detailGeneration === campaignDetailGeneration.current &&
          activeWorkspaceIdRef.current === targetWorkspaceId &&
          activeCampaignIdRef.current === campaignId
        ) setError(reason instanceof ApiError ? reason.message : 'Kampanya yayınlanamadı.');
      }
    });
  }

  async function changeRedemption(action: 'redeem' | 'reverse') {
    if (campaignInteractionBusy || !token || !account || !workspaceId || !recommendation?.campaign_id || !canEdit) return;
    const actorId = account.id;
    const targetWorkspaceId = workspaceId;
    const campaignId = recommendation.campaign_id;
    const storedIntent = await readRedemptionIntent(
      targetWorkspaceId,
      campaignId,
      action,
    ).catch(() => null);
    const previousIntent = pendingRedemptionIntent.current;
    const intent =
      previousIntent?.campaignId === campaignId && previousIntent.action === action
        ? previousIntent
        : {
            campaignId,
            action,
            id: storedIntent?.key ?? createClientUuid(),
          };
    pendingRedemptionIntent.current = intent;
    await writeRedemptionIntent(targetWorkspaceId, campaignId, action, {
      key: intent.id,
      createdAt: storedIntent?.createdAt ?? Date.now(),
    }).catch(() => undefined);
    await runWorkspaceMutation(async () => {
      const detailGeneration = ++campaignDetailGeneration.current;
      setError(null);
      try {
        const result = await changeCampaignRedemption({
          token,
          actorId,
          workspaceId: targetWorkspaceId,
          campaignId,
          action,
          intentId: intent.id,
        });
        if (
          detailGeneration !== campaignDetailGeneration.current ||
          activeWorkspaceIdRef.current !== targetWorkspaceId ||
          activeCampaignIdRef.current !== campaignId
        ) return;
        pendingRedemptionIntent.current = null;
        await clearRedemptionIntent(targetWorkspaceId, campaignId, action).catch(() => undefined);
        setPerformanceState(result.performance);
        setPublication((current) => current
          ? { ...current, redemption_count: result.performance.redemption_count }
          : current);
        setSuccess(
          action === 'redeem'
            ? 'Kupon kullanımı kaydedildi.'
            : 'Son kupon kullanımı geri alındı.',
        );
        if (result.campaigns) setCampaigns(result.campaigns);
        if (result.refreshFailed) {
          setError('Kupon kullanımı güncellendi ancak kampanya geçmişi yenilenemedi.');
        }
      } catch (reason) {
        if (!mutationOutcomeIsUncertain(reason)) {
          pendingRedemptionIntent.current = null;
          await clearRedemptionIntent(targetWorkspaceId, campaignId, action).catch(() => undefined);
        } else if (
          detailGeneration === campaignDetailGeneration.current
          && activeWorkspaceIdRef.current === targetWorkspaceId
          && activeCampaignIdRef.current === campaignId
        ) {
          setError(
            'Kupon işleminin sonucu bağlantı nedeniyle kesinleşmedi. Aynı düğmeye tekrar basarak önce bu işlemi uzlaştır; yeni bir kupon kaydı için başarılı yanıtı bekle.',
          );
          return;
        }
        if (
          detailGeneration === campaignDetailGeneration.current &&
          activeWorkspaceIdRef.current === targetWorkspaceId &&
          activeCampaignIdRef.current === campaignId
        ) setError(reason instanceof ApiError ? reason.message : 'Kupon kullanımı güncellenemedi.');
      }
    });
  }

  async function savePerformance() {
    if (campaignInteractionBusy || !token || !workspaceId || !recommendation?.campaign_id || !canEdit) return;
    const targetWorkspaceId = workspaceId;
    const campaignId = recommendation.campaign_id;
    if (!performanceForm.sold.trim() || !performanceForm.revenue.trim()) {
      setError('Satış adedi ve kampanya cirosu boş bırakılamaz.');
      return;
    }
    const sold = Number(performanceForm.sold);
    const revenue = numberValue(performanceForm.revenue);
    if (!Number.isInteger(sold) || sold < 0 || !Number.isFinite(revenue) || revenue < 0) {
      setError('Satış adedi tam sayı, ciro ise sıfır veya daha büyük bir tutar olmalıdır.');
      return;
    }
    await runWorkspaceMutation(async () => {
      const detailGeneration = ++campaignDetailGeneration.current;
      setError(null);
      try {
        const result = await saveCampaignPerformance({
          token,
          workspaceId: targetWorkspaceId,
          campaignId,
          soldQuantity: sold,
          realizedRevenue: revenue,
          notes: performanceForm.notes.trim() || null,
        });
        if (
          detailGeneration !== campaignDetailGeneration.current ||
          activeWorkspaceIdRef.current !== targetWorkspaceId ||
          activeCampaignIdRef.current !== campaignId
        ) return;
        setPerformanceState(result.performance);
        setSuccess('Kampanya performansı kaydedildi.');
        if (result.campaigns) setCampaigns(result.campaigns);
        if (result.refreshFailed) {
          setError('Performans kaydedildi ancak kampanya geçmişi yenilenemedi.');
        }
      } catch (reason) {
        if (
          detailGeneration === campaignDetailGeneration.current &&
          activeWorkspaceIdRef.current === targetWorkspaceId &&
          activeCampaignIdRef.current === campaignId
        ) setError(reason instanceof ApiError ? reason.message : 'Performans kaydedilemedi.');
      }
    });
  }

  async function openCampaign(campaign: CampaignRecord) {
    if (loading || !token || !workspaceId) return;
    const targetWorkspaceId = workspaceId;
    await runWorkspaceMutation(async () => {
      const detailGeneration = ++campaignDetailGeneration.current;
      setActiveView('campaign');
      activeCampaignIdRef.current = campaign.id;
      const storedRank = storedDecisionRank(campaign.decision_details, campaign.owner_override);
      setRecommendation({ ...campaign.decision_details, campaign_id: campaign.id });
      setCampaignAnalysisRunId(campaign.decision_details.analysis_run_id ?? null);
      setSelectedProductId(campaign.product_id);
      selectAnalysis(null);
      if (campaign.product_id === selectedProductId) void reloadProductAnalysisData();
      setSelectedDecision(storedRank);
      setPersistedDecisionRank(storedRank);
      setPublication(null);
      setPerformance(null);
      setPerformanceForm({ sold: '0', revenue: '0', notes: '' });
      setError(null);
      setSuccess(null);
      if (!campaign.public_code) return;
      try {
        const details = await loadPublishedCampaignDetails(
          token,
          targetWorkspaceId,
          campaign.id,
        );
        if (
          detailGeneration === campaignDetailGeneration.current &&
          activeWorkspaceIdRef.current === targetWorkspaceId &&
          activeCampaignIdRef.current === campaign.id
        ) {
          setPublication(details.publication);
          setPerformanceState(details.performance);
        }
      } catch (reason) {
        if (
          detailGeneration === campaignDetailGeneration.current &&
          activeWorkspaceIdRef.current === targetWorkspaceId &&
          activeCampaignIdRef.current === campaign.id
        ) {
          setError(reason instanceof ApiError ? reason.message : 'Kampanya ayrıntısı açılamadı.');
        }
      }
    });
  }

  async function requestCode(channel: 'email' | 'phone') {
    if (!token) return;
    const targetWorkspaceId = workspaceId;
    await runMutation(async () => {
      setError(null);
      try {
        const dispatch = await api.requestVerification(token, workspaceId, channel);
        if (activeWorkspaceIdRef.current === targetWorkspaceId) {
          setVerification({ channel, secret: dispatch.development_secret ?? '', dispatch });
        }
      } catch (reason) {
        if (activeWorkspaceIdRef.current === targetWorkspaceId) setError(reason instanceof ApiError ? reason.message : 'Doğrulama kodu istenemedi.');
      }
    });
  }

  async function confirmCode() {
    if (!token || !verification) return;
    const targetWorkspaceId = workspaceId;
    const verifiedChannel = verification.channel;
    await runMutation(async () => {
      setError(null);
      try {
        await api.confirmVerification(token, targetWorkspaceId, verifiedChannel, verification.secret.trim());
        if (activeWorkspaceIdRef.current !== targetWorkspaceId) return;
        setVerification(null);
        setSuccess(`${verifiedChannel === 'email' ? 'E-posta' : 'Telefon'} doğrulandı.`);
        try {
          await refreshAccount();
          if (targetWorkspaceId) {
            const refreshed = await loadWorkspace(false);
            if (!refreshed && activeWorkspaceIdRef.current === targetWorkspaceId) {
              setError('Doğrulama tamamlandı ancak işletme bilgileri yenilenemedi.');
            }
          }
        } catch {
          if (activeWorkspaceIdRef.current === targetWorkspaceId) setError('Doğrulama tamamlandı ancak hesap bilgileri yenilenemedi.');
        }
      } catch (reason) {
        if (activeWorkspaceIdRef.current === targetWorkspaceId) setError(reason instanceof ApiError ? reason.message : 'Kod doğrulanamadı.');
      }
    });
  }

  const selectedResult = selectedCampaignDecision(recommendation, selectedDecision);
  const campaignStage = campaignProgressStage({
    hasProduct: Boolean(selectedProduct),
    hasGoal: goals.length > 0,
    hasRecommendation: Boolean(recommendation),
    hasPublication: Boolean(publication),
  });

  function verificationCodeForm() {
    if (!verification) return null;
    return (
      <VerificationPanel
        label={`${verification.channel === 'email' ? 'E-posta' : 'Telefon'} doğrulama kodu`}
        message={verification.dispatch?.message ?? 'Doğrulama kodunu gir.'}
        code={verification.secret}
        onCodeChange={(secret) => setVerification({ ...verification, secret })}
        onConfirm={() => void confirmCode()}
        loading={loading}
        disabled={interactionBusy}
        hint={verification.dispatch?.development_secret ? 'Geliştirme modunda kod otomatik yerleştirildi.' : undefined}
        style={styles.codeBox}
      />
    );
  }

  if (!account || !token) return null;

  return (
    <SafeAreaView style={styles.safeArea}>
      <ScrollView
        refreshControl={(
          <RefreshControl
            enabled={!loading && !initializingWorkspace && !mediaBusy}
            refreshing={refreshing}
            onRefresh={() => void refresh()}
            tintColor={palette.primary}
          />
        )}
        contentContainerStyle={[styles.page, compactLayout && styles.pageCompact]}>
        <View style={styles.content}>
          <WorkspaceAccountHeader
            account={account}
            disabled={sessionBusy}
            onSignOut={() => void signOut()}
          />

          <WorkspaceSwitcher
            account={account}
            activeWorkspace={workspace}
            activeWorkspaceId={workspaceId}
            disabled={sessionBusy}
            onChange={changeWorkspace}
          />

          {error ? <Notice kind="danger">{error}</Notice> : null}
          {success ? <Notice kind="success">{success}</Notice> : null}
          {workspace && !workspaceHydrated && !initializingWorkspace && !refreshing ? (
            <Button
              title="İşletme verilerini yeniden yükle"
              onPress={() => void refresh()}
              disabled={loading}
              variant="secondary"
              compact
            />
          ) : null}

          {!workspace ? (
            <>
              <Card>
                <SectionTitle eyebrow="BİREYSEL HESAP" title="Henüz bir işletme havuzun yok" description="Bireysel hesap işletme alanı oluşturmaz. Bir işletme yöneticisinin davetini kabul ettiğinde ortak ürün ve kampanya havuzu burada görünür." />
              </Card>
              <Card style={styles.verificationCard}>
                <SectionTitle eyebrow="HESAP GÜVENLİĞİ" title="E-posta adresini doğrula" description="Ekip davetini kabul edebilmek için önce e-posta adresinin sana ait olduğunu doğrula." />
                <VerificationItem label="E-posta" verified={account.email_verified} onPress={() => void requestCode('email')} loading={loading} disabled={interactionBusy} />
                {verification?.channel === 'email' ? verificationCodeForm() : null}
                {account.email_verified ? <Notice kind="success">E-posta doğrulandı; ekip daveti için gereken kimlik doğrulama şartı tamamlandı.</Notice> : null}
              </Card>
            </>
          ) : (
            <>
              <WorkspaceHero workspace={workspace} />

              <WorkspaceNavigation
                activeView={activeView}
                disabled={navigationBusy}
                teamCount={teamMembers.length}
                campaignCount={campaigns.length}
                activityCount={activities.length}
                showSystemStatus={showInternalShowcase}
                onChange={setActiveView}
              />

              {(needsEmailVerification || needsBusinessPhoneVerification || waitingForWorkspaceAdmin) ? (
                <Card style={styles.verificationCard}>
                  <SectionTitle
                    eyebrow="HESAP GÜVENLİĞİ"
                    title="Ücretsiz AI haklarını etkinleştir"
                    description={workspace.role === 'admin'
                      ? 'İşletme planını etkinleştirmek için yönetici e-postası ve kayıtlı işletme telefonu doğrulanmalıdır.'
                      : 'Kendi e-postanı doğrula. İşletme planının telefon doğrulaması yalnızca işletme yöneticisine aittir.'}
                  />
                  <View style={styles.verificationSteps}>
                    <VerificationItem label="E-posta" verified={account.email_verified} onPress={() => void requestCode('email')} loading={loading} disabled={interactionBusy} />
                    {workspace.role === 'admin' && usage?.subscription_status === 'pending_verification' ? (
                      <VerificationItem label="İşletme telefonu" verified={account.phone_verified} onPress={() => void requestCode('phone')} loading={loading} disabled={interactionBusy} />
                    ) : null}
                  </View>
                  {waitingForWorkspaceAdmin && account.email_verified ? <Notice>İşletme yöneticisinin plan doğrulamasını tamamlaması bekleniyor.</Notice> : null}
                  {verificationCodeForm()}
                </Card>
              ) : null}

              {usage ? <UsageMetrics usage={usage} /> : null}

              {showInternalShowcase && activeView === 'showcase' ? (
                <FeatureShowcase
                  planCode={usage?.plan_code ?? workspace.plan_code}
                  roleLabel={roleLabel(workspace.role)}
                  aiEnabled={usage?.ai_features_enabled ?? false}
                  emailVerified={account.email_verified}
                  phoneVerified={account.phone_verified}
                  productCount={products.length}
                  campaignCount={campaigns.length}
                  publishedCount={campaigns.filter((campaign) => campaign.public_code !== null).length}
                  teamMemberCount={teamMembers.length}
                  analysisCount={productAnalysisHistory.length}
                  activityCount={activities.length}
                  trainingConsentGranted={trainingConsent?.granted ?? null}
                  demoAnalysisAvailable={demoAnalysisEnabled}
                  onNavigate={(target: ShowcaseTarget) => setActiveView(target)}
                />
              ) : null}

              {activeView === 'activity' ? (
                <ActivityFeed
                  activities={activities}
                  teamMembers={teamMembers}
                  loadError={activityLoadError}
                />
              ) : null}

              {activeView === 'plans' && usage ? (
                <PlanOverview plans={plans} usage={usage} loadError={plansLoadError} />
              ) : null}

              {activeView === 'settings' ? (
                <SettingsView
                  settings={businessSettings}
                  role={workspace.role}
                  profitTarget={settingsProfitTarget}
                  discountLimit={settingsDiscountLimit}
                  consent={trainingConsent}
                  consentLoadError={consentLoadError}
                  canReloadConsent={Boolean(workspaceId)}
                  consentAcknowledged={consentAcknowledged}
                  revokeConsentConfirmation={revokeConsentConfirmation}
                  loading={loading}
                  disabled={interactionBusy}
                  onProfitTargetChange={setSettingsProfitTarget}
                  onDiscountLimitChange={setSettingsDiscountLimit}
                  onSaveSettings={() => void saveBusinessSettings()}
                  onReloadConsent={() => {
                    if (workspaceId) void loadTrainingConsent(workspaceId);
                  }}
                  onConsentAcknowledgedChange={setConsentAcknowledged}
                  onRequestConsentRevoke={() => setRevokeConsentConfirmation(true)}
                  onCancelConsentRevoke={() => setRevokeConsentConfirmation(false)}
                  onChangeConsent={(granted) => void changeTrainingConsent(granted)}
                />
              ) : null}

              {activeView === 'team' ? (
                <TeamSection
                  teamMembers={teamMembers}
                  pendingInvitations={pendingInvitations}
                  currentUserId={account.id}
                  isAdmin={workspace.role === 'admin'}
                  subscriptionActive={usage?.subscription_status === 'active'}
                  loading={loading}
                  disabled={interactionBusy}
                  teamConfirmation={teamConfirmation}
                  cancelInvitationConfirmation={cancelInvitationConfirmation}
                  inviteEmail={inviteEmail}
                  inviteRole={inviteRole}
                  createdInvitation={createdInvitation}
                  invitationShareFeedback={invitationShareFeedback}
                  onInviteEmailChange={setInviteEmail}
                  onInviteRoleChange={setInviteRole}
                  onCreateInvitation={() => void createTeamInvitation()}
                  onShareInvitation={() => void shareTeamInvitation()}
                  onChangeMemberRole={(member, role) => void changeTeamMemberRole(member, role)}
                  onRequestTeamConfirmation={setTeamConfirmation}
                  onCancelTeamConfirmation={() => setTeamConfirmation(null)}
                  onRemoveMember={(member) => void removeConfirmedTeamMember(member)}
                  onTransferAdmin={(member) => void transferConfirmedAdmin(member)}
                  onRequestCancelInvitation={setCancelInvitationConfirmation}
                  onCancelInvitationConfirmation={() => setCancelInvitationConfirmation(null)}
                  onCancelInvitation={(invitation) => void cancelConfirmedInvitation(invitation)}
                />
              ) : null}

              {activeView === 'campaign' ? <>
              <CampaignProgress currentStep={campaignStage} />
              <View style={styles.mainGrid}>
                <View style={[styles.leftColumn, compactLayout && styles.columnCompact]}>
                  <ProductSection
                    products={products}
                    selectedProductId={selectedProductId}
                    selectedProduct={selectedProduct}
                    showProductForm={showProductForm}
                    editingProduct={Boolean(editingProductId)}
                    deleteProductConfirmation={deleteProductConfirmation}
                    productForm={productForm}
                    settingsDiscountLimit={settingsDiscountLimit}
                    currentImageVersion={selectedCurrentImageVersion}
                    selectedAnalysis={selectedProductAnalysis}
                    previousAnalyses={otherProductAnalyses}
                    analysisHistoryCount={selectedProductAnalysisHistory.length}
                    imageVersionsLoadError={imageVersionsLoadError}
                    analysisHistoryLoadError={analysisHistoryLoadError}
                    token={token}
                    workspaceId={workspaceId}
                    canEdit={canEdit}
                    isAdmin={workspace.role === 'admin'}
                    disabled={campaignInteractionBusy}
                    loading={loading || mediaBusy}
                    aiFeaturesEnabled={Boolean(usage?.ai_features_enabled)}
                    useDemoAnalysis={useDemoAnalysis}
                    analysisMode={analysisMode}
                    onStartNewProduct={startNewProduct}
                    onCloseProductForm={closeProductForm}
                    onProductFormChange={setProductForm}
                    onSaveProduct={() => void saveProduct()}
                    onSelectProduct={(productId) => {
                      setSelectedProductId(productId);
                      clearRecommendationState();
                    }}
                    onEditProduct={startEditingProduct}
                    onRequestDeleteProduct={setDeleteProductConfirmation}
                    onConfirmDeleteProduct={() => void deleteSelectedProduct()}
                    onCancelDeleteProduct={() => setDeleteProductConfirmation(null)}
                    onReloadAnalysis={() => void reloadProductAnalysisData()}
                    onChooseImage={(source) => void chooseProductImage(source)}
                    onAnalysisModeChange={(mode) => {
                      setAnalysisMode(mode);
                      selectAnalysis(null);
                      clearRecommendationState();
                    }}
                    onAnalyze={() => void analyzeSelectedProductImage()}
                    onSelectAnalysis={(analysis) => {
                      selectAnalysis(analysis);
                      clearRecommendationState();
                    }}
                  />

                  <CampaignGoalsSection
                    goals={goals}
                    disabled={campaignInteractionBusy}
                    onToggle={toggleGoal}
                  />
                </View>

                <View style={[styles.rightColumn, compactLayout && styles.columnCompact]}>
                  <CampaignConstraintsSection
                    customProfit={customProfit}
                    profitTarget={profitTarget}
                    inheritedProfitSource={inheritedProfitSource}
                    inheritedProfitTarget={inheritedProfitTarget}
                    customDiscountLimit={customDiscountLimit}
                    discountLimit={discountLimit}
                    inheritedDiscountSource={inheritedDiscountSource}
                    inheritedDiscountLimit={inheritedDiscountLimit}
                    useDemoAnalysis={useDemoAnalysis}
                    analysisMode={analysisMode}
                    canEdit={canEdit}
                    disabled={campaignInteractionBusy}
                    loading={loading || mediaBusy}
                    selectedProduct={Boolean(selectedProduct)}
                    hasGoals={goals.length > 0}
                    aiFeaturesEnabled={Boolean(usage?.ai_features_enabled)}
                    onCustomProfitChange={(value) => {
                      setCustomProfit(value);
                      clearRecommendationState();
                    }}
                    onProfitTargetChange={(value) => {
                      setProfitTarget(value);
                      clearRecommendationState();
                    }}
                    onCustomDiscountLimitChange={(value) => {
                      setCustomDiscountLimit(value);
                      clearRecommendationState();
                    }}
                    onDiscountLimitChange={(value) => {
                      setDiscountLimit(value);
                      clearRecommendationState();
                    }}
                    onDemoAnalysisChange={(value) => {
                      setUseDemoAnalysis(value);
                      selectAnalysis(null);
                      clearRecommendationState();
                    }}
                    onGenerateRecommendation={() => void generateRecommendation()}
                  />

                  {!recommendation ? (
                    <Card style={styles.emptyResult}>
                      <Text style={styles.emptyIcon}>↗</Text>
                      <Text style={styles.emptyTitle}>Karar alanın hazır</Text>
                      <Text style={styles.emptyText}>Ürününü, amaçlarını ve sınırlarını seçtiğinde ana öneri ile alternatifler burada karşılaştırılacak.</Text>
                    </Card>
                  ) : null}
                </View>
              </View>

              {recommendation ? (
                <RecommendationPanel
                  recommendation={recommendation}
                  selectedRank={selectedDecision}
                  selectionPersisted={selectedDecision === persistedDecisionRank}
                  onSelect={(rank) => void selectRecommendationDecision(rank)}
                  selectedDecision={selectedResult}
                  overrideType={overrideType}
                  overrideValue={overrideValue}
                  onOverrideType={setOverrideType}
                  onOverrideValue={setOverrideValue}
                  onOverride={() => void applyOverride()}
                  canEdit={canEdit}
                  loading={loading}
                  disabled={campaignInteractionBusy}
                  compactLayout={compactLayout}
                />
              ) : null}

              {canEdit && recommendation?.campaign_id && recommendation.applicable && !publication ? (
                <Card style={styles.publishCard}>
                  <SectionTitle eyebrow="5 · YAYINLA" title="QR ve normal bağlantıyı hazırla" description="İkisi de aynı herkese açık kupon sayfasına gider. QR okunamazsa bağlantıyı doğrudan paylaşabilirsin." />
                  {selectedResult ? <Notice kind="success">Yayınlanacak karar: {formatDiscount(selectedResult)} · {money(selectedResult.discounted_price)} yeni fiyat. Seçim yayınlamadan önce kampanya kaydına işlenecek.</Notice> : null}
                  <Notice>Yayınlama, ücretsiz plandaki aktif QR kampanyası hakkını kullanır. Aynı kampanyayı tekrar yayınlamak yeni hak tüketmez veya linki değiştirmez.</Notice>
                  <Button title="Kampanyayı yayınla" onPress={() => void publishCampaign()} loading={loading} disabled={campaignInteractionBusy} />
                </Card>
              ) : null}

              {publication && performance ? (
                <PublicationPanel
                  publication={publication}
                  performance={performance}
                  form={performanceForm}
                  onFormChange={setPerformanceForm}
                  onRedeem={(action) => void changeRedemption(action)}
                  onSave={() => void savePerformance()}
                  canEdit={canEdit}
                  loading={loading}
                  disabled={campaignInteractionBusy}
                />
              ) : null}
              </> : null}

              {activeView === 'history' ? (
                <CampaignHistory
                  campaigns={campaigns}
                  disabled={campaignInteractionBusy}
                  onOpen={(campaign) => void openCampaign(campaign)}
                />
              ) : null}
            </>
          )}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}
