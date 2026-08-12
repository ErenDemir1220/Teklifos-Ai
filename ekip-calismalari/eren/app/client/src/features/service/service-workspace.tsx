import { useCallback, useEffect, useRef, useState } from 'react';
import { StyleSheet, useWindowDimensions } from 'react-native';
import { useLocalSearchParams, router } from 'expo-router';

import { api, ApiError } from '@/api/client';
import type {
  Customer,
  DashboardSummary,
  DashboardToday,
  ServiceRequest,
} from '@/api/types';
import { useSession } from '@/auth/session-context';
import { Card, FullPageLoader, Notice, PageShell, SectionTitle } from '@/ui/components';
import { spacing } from '@/ui/theme';

import { ServiceDashboard } from './service-dashboard';
import { ServiceAppointmentsView } from './service-appointments-view';
import { ServiceCatalogView } from './service-catalog-view';
import { ServiceEstimateQuoteView } from './service-estimate-quote-view';
import {
  buildCustomerPayload,
  buildServiceRequestPayload,
  type ServiceRequestDraft,
} from './service-request-form';
import { ServiceRequestFormView } from './service-request-form-view';
import { ServiceRequestMediaView } from './service-request-media-view';
import { ServiceTeamView } from './service-team-view';
import { ServiceWorkOrdersView } from './service-work-orders-view';
import { ServicePoolView } from './service-pool-view';
import {
  ServiceAccountHeader,
  ServiceNavigation,
  ServiceWorkspaceHero,
  ServiceWorkspaceSwitcher,
  type ServiceWorkspaceView,
} from './service-workspace-shell';

interface PartialCustomerCreation {
  fingerprint: string;
  customer: Customer;
}

export function ServiceWorkspace() {
  const { workspaceId } = useSession();
  return <ServiceWorkspaceContent key={workspaceId ?? 'no-workspace'} />;
}

function ServiceWorkspaceContent() {
  const session = useSession();
  const { width } = useWindowDimensions();
  const [activeView, setActiveView] = useState<ServiceWorkspaceView>('dashboard');
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [requests, setRequests] = useState<ServiceRequest[]>([]);
  const [dashboardSummary, setDashboardSummary] = useState<DashboardSummary | null>(null);
  const [dashboardToday, setDashboardToday] = useState<DashboardToday | null>(null);
  const [recentRequests, setRecentRequests] = useState<ServiceRequest[]>([]);
  const [loadingData, setLoadingData] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [createdRequest, setCreatedRequest] = useState<ServiceRequest | null>(null);
  const [mediaRequest, setMediaRequest] = useState<ServiceRequest | null>(null);
  const [quotationRequest, setQuotationRequest] = useState<ServiceRequest | null>(null);
  const [formResetKey, setFormResetKey] = useState(0);
  const requestGeneration = useRef(0);
  const partialCustomer = useRef<PartialCustomerCreation | null>(null);

  const workspace = session.account?.workspaces.find((item) => item.id === session.workspaceId) ?? null;

  const { public_token } = useLocalSearchParams<{ public_token?: string }>();
  const [initialRequestId, setInitialRequestId] = useState<string | undefined>();
  
  useEffect(() => {
    let cancelled = false;
    if (public_token && session.token && workspace) {
      void (async () => {
        try {
          const { request_id } = await api.resolveServiceRequestToken(
            session.token as string,
            workspace.id,
            public_token
          );
          const request = await api.serviceRequest(
            session.token as string,
            workspace.id,
            request_id
          );
          if (!cancelled) {
            setRequests((current) => {
              if (current.some((r) => r.id === request.id)) {
                return current.map((r) => r.id === request.id ? request : r);
              }
              return [request, ...current];
            });
            setInitialRequestId(request.id);
            router.setParams({ public_token: undefined });
          }
        } catch (error) {
          if (!cancelled) {
            setLoadError('QR Kod çözümlenemedi veya bu kayda erişim izniniz yok.');
            router.setParams({ public_token: undefined });
          }
        }
      })();
    }
    return () => {
      cancelled = true;
    };
  }, [public_token, session.token, workspace]);

  const loadWorkspace = useCallback(async () => {
    if (!session.token || !workspace) return;
    const generation = ++requestGeneration.current;
    try {
      const [nextCustomers, nextRequests, nextSummary, nextToday, nextRecent] = await Promise.all([
        api.customers(session.token, workspace.id),
        api.serviceRequests(session.token, workspace.id),
        api.dashboardSummary(session.token, workspace.id),
        api.dashboardToday(session.token, workspace.id),
        api.dashboardRecentRequests(session.token, workspace.id),
      ]);
      if (generation !== requestGeneration.current) return;
      setCustomers(nextCustomers);
      setRequests(nextRequests);
      setDashboardSummary(nextSummary);
      setDashboardToday(nextToday);
      setRecentRequests(nextRecent);
    } catch (reason) {
      if (generation === requestGeneration.current) {
        setLoadError(reason instanceof ApiError ? reason.message : 'Servis kayıtları alınamadı.');
      }
    } finally {
      if (generation === requestGeneration.current) setLoadingData(false);
    }
  }, [session.token, workspace]);

  const refreshDashboard = useCallback(async () => {
    if (!session.token || !workspace) return;
    try {
      const [nextSummary, nextToday, nextRecent] = await Promise.all([
        api.dashboardSummary(session.token, workspace.id),
        api.dashboardToday(session.token, workspace.id),
        api.dashboardRecentRequests(session.token, workspace.id),
      ]);
      setDashboardSummary(nextSummary);
      setDashboardToday(nextToday);
      setRecentRequests(nextRecent);
    } catch (reason) {
      setLoadError(
        reason instanceof ApiError ? reason.message : 'Dashboard güncellenemedi.',
      );
    }
  }, [session.token, workspace]);

  const reloadWorkspace = useCallback(async () => {
    setLoadingData(true);
    setLoadError(null);
    await loadWorkspace();
  }, [loadWorkspace]);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      await Promise.resolve();
      if (!cancelled) await loadWorkspace();
    })();
    return () => {
      cancelled = true;
      requestGeneration.current += 1;
    };
  }, [loadWorkspace]);

  async function submitRequest(draft: ServiceRequestDraft) {
    if (!session.token || !session.account || !workspace || submitting || workspace.role === 'viewer') {
      return;
    }
    setSubmitting(true);
    setSubmitError(null);
    setCreatedRequest(null);
    const customerPayload = buildCustomerPayload(draft);
    const fingerprint = JSON.stringify(customerPayload);
    try {
      let customer = partialCustomer.current?.fingerprint === fingerprint
        ? partialCustomer.current.customer
        : null;
      if (!customer) {
        customer = await api.createCustomer(
          session.token,
          session.account.id,
          workspace.id,
          customerPayload,
        );
        partialCustomer.current = { fingerprint, customer };
      }
      const request = await api.createServiceRequest(
        session.token,
        session.account.id,
        workspace.id,
        buildServiceRequestPayload(draft, customer.id),
      );
      partialCustomer.current = null;
      setCreatedRequest(request);
      setFormResetKey((current) => current + 1);
      await reloadWorkspace();
    } catch (reason) {
      setSubmitError(
        reason instanceof ApiError
          ? reason.message
          : 'Talep kaydedilemedi. Bilgileri koruduk; tekrar deneyebilirsin.',
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function signOut() {
    if (signingOut) return;
    setSigningOut(true);
    try {
      await session.logout();
    } catch (reason) {
      setLoadError(reason instanceof Error ? reason.message : 'Güvenli çıkış tamamlanamadı.');
    } finally {
      setSigningOut(false);
    }
  }

  function replaceRequest(updated: ServiceRequest) {
    setRequests((current) => current.map((item) => (item.id === updated.id ? updated : item)));
    setMediaRequest((current) => (current?.id === updated.id ? updated : current));
    setQuotationRequest((current) => (current?.id === updated.id ? updated : current));
    void refreshDashboard();
  }

  if (!session.account || !session.token) return null;

  if (!workspace) {
    return (
      <PageShell centered={false}>
        <ServiceAccountHeader account={session.account} disabled={signingOut} onSignOut={() => void signOut()} />
        <Card>
          <SectionTitle
            eyebrow="TEKLİFOS AI"
            title="Bir işletme alanına katılmalısın"
            description="Bireysel hesabın hazır. Bir işletme yöneticisinin davet bağlantısıyla servis alanına katılabilirsin."
          />
          <Notice>Henüz erişebildiğin bir işletme bulunmuyor.</Notice>
        </Card>
      </PageShell>
    );
  }

  if (loadingData && customers.length === 0 && requests.length === 0) {
    return <FullPageLoader label="Servis alanı hazırlanıyor" />;
  }

  return (
    <PageShell
      centered={false}
      keyboardShouldPersistTaps="handled"
      contentStyle={width < 720 ? styles.compactContent : undefined}>
      <ServiceAccountHeader
        account={session.account}
        disabled={signingOut || submitting}
        onSignOut={() => void signOut()}
      />
      <ServiceWorkspaceSwitcher
        account={session.account}
        activeWorkspaceId={workspace.id}
        disabled={submitting || loadingData}
        onChange={session.selectWorkspace}
      />
      <ServiceWorkspaceHero workspace={workspace} />
      <ServiceNavigation
        activeView={activeView}
        disabled={submitting}
        onChange={(view) => {
          setMediaRequest(null);
          setQuotationRequest(null);
          setActiveView(view);
        }}
      />

      {loadError ? <Notice kind="danger">{loadError}</Notice> : null}

      {activeView === 'dashboard' && mediaRequest ? (
        <ServiceRequestMediaView
          token={session.token}
          workspaceId={workspace.id}
          request={mediaRequest}
          canEdit={workspace.role !== 'viewer'}
          onBack={() => setMediaRequest(null)}
        />
      ) : null}

      {activeView === 'dashboard' && quotationRequest ? (
        <ServiceEstimateQuoteView
          token={session.token}
          actorId={session.account.id}
          workspaceId={workspace.id}
          request={quotationRequest}
          canEdit={workspace.role !== 'viewer'}
          onBack={() => setQuotationRequest(null)}
          onRequestUpdated={replaceRequest}
        />
      ) : null}

      {activeView === 'dashboard' && !mediaRequest && !quotationRequest ? (
        <ServiceDashboard
          customers={customers}
          requests={recentRequests}
          summary={dashboardSummary}
          today={dashboardToday}
          loading={loadingData}
          onRetry={() => void reloadWorkspace()}
          onNewRequest={() => setActiveView('new-request')}
          onOpenMedia={setMediaRequest}
          onOpenQuotation={setQuotationRequest}
        />
      ) : null}

      {activeView === 'new-request' ? (
        <ServiceRequestFormView
          key={formResetKey}
          canEdit={workspace.role !== 'viewer'}
          submitting={submitting}
          error={submitError}
          success={createdRequest}
          onSubmit={submitRequest}
          onOpenMedia={(request) => {
            setQuotationRequest(null);
            setMediaRequest(request);
            setActiveView('dashboard');
          }}
        />
      ) : null}

      {activeView === 'work-orders' ? (
        <ServiceWorkOrdersView
          token={session.token}
          workspaceId={workspace.id}
          requests={requests}
          canEdit={workspace.role !== 'viewer'}
          onRequestUpdated={replaceRequest}
          initialSelectedRequestId={initialRequestId}
          onInitialSelectionConsumed={() => setInitialRequestId(undefined)}
        />
      ) : null}

      {activeView === 'pool' ? (
        <ServicePoolView />
      ) : null}

      {activeView === 'appointments' ? (
        <ServiceAppointmentsView
          token={session.token}
          workspaceId={workspace.id}
          requests={requests}
          onOpenRequest={(request) => {
            setMediaRequest(null);
            setQuotationRequest(request);
            setActiveView('dashboard');
          }}
        />
      ) : null}

      {activeView === 'catalog' ? (
        <ServiceCatalogView
          token={session.token}
          workspaceId={workspace.id}
          isAdmin={workspace.role === 'admin'}
        />
      ) : null}

      {activeView === 'team' ? (
        <ServiceTeamView
          key={workspace.id}
          token={session.token}
          account={session.account}
          workspace={workspace}
          onRefreshAccount={session.refreshAccount}
        />
      ) : null}

      {activeView === 'settings' ? (
        <Card>
          <SectionTitle
            eyebrow="AYARLAR"
            title="Hesap ve işletme bilgileri"
            description="Bu ekran yalnız sunucudan gelen etkin hesap ve işletme kapsamını gösterir."
          />
          <Notice>
            Etkin işletme: {workspace.name} · Rol: {workspace.role} · Plan: {workspace.plan_code}
          </Notice>
          <Notice>
            Hesap: {session.account.display_name} · {session.account.email}
          </Notice>
        </Card>
      ) : null}
    </PageShell>
  );
}

const styles = StyleSheet.create({
  compactContent: { paddingHorizontal: spacing.md, paddingVertical: spacing.lg },
});
