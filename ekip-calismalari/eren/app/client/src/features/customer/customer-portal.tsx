import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '@/api/client';
import type { ServiceRequest } from '@/api/types';
import { useSession } from '@/auth/session-context';
import { ServiceAccountHeader } from '@/features/service/service-workspace-shell';
import { FullPageLoader, Notice, PageShell, SegmentedControl } from '@/ui/components';
import { palette, spacing } from '@/ui/theme';

import { CustomerRequestsView } from './customer-requests-view';
import { CustomerNewRequestView } from './customer-new-request-view';
import { CustomerProfileView } from './customer-profile-view';

type CustomerView = 'requests' | 'new-request' | 'profile';

export function CustomerPortal() {
  const session = useSession();
  const [activeView, setActiveView] = useState<CustomerView>('requests');
  const [requests, setRequests] = useState<ServiceRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const fetchRequests = useCallback(async () => {
    if (!session.token) return;
    try {
      setLoadError(null);
      const data = await api.customerServiceRequests(session.token);
      setRequests(data);
    } catch (e) {
      setLoadError(e instanceof ApiError ? e.message : 'Talepler yüklenemedi.');
    }
  }, [session.token]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void fetchRequests().finally(() => setLoading(false));
  }, [fetchRequests]);

  if (!session.account) return null;

  return (
    <PageShell >
      <ServiceAccountHeader
        account={session.account}
        disabled={false}
        onSignOut={() => void session.logout()}
      />

      <View style={styles.hero}>
        <View style={styles.heroCopy}>
          <Text style={styles.eyebrow}>MÜŞTERİ PORTALI</Text>
          <Text style={styles.title}>Hoş Geldin, {session.account.customerProfile?.full_name || session.account.display_name}</Text>
          <Text style={styles.description}>
            Arıza kayıtlarınızı yönetebilir, yeni servis talepleri oluşturabilir ve işletmelerin size ulaşmasını sağlayabilirsiniz.
          </Text>
        </View>
      </View>

      <View style={styles.nav}>
        <SegmentedControl<CustomerView>
          options={[
            { value: 'requests', label: 'Taleplerim' },
            { value: 'new-request', label: 'Yeni Talep Oluştur' },
            { value: 'profile', label: 'Profilim' },
          ]}
          value={activeView}
          onChange={setActiveView}
          disabled={false}
        />
      </View>

      {loadError && (
        <Notice kind="danger">
          {loadError}
        </Notice>
      )}

      {loading ? (
        <FullPageLoader label="Müşteri bilgileri yükleniyor..." />
      ) : (
        <>
          {activeView === 'requests' && (
            <CustomerRequestsView
              requests={requests}
              onRefresh={fetchRequests}
            />
          )}
          {activeView === 'new-request' && (
            <CustomerNewRequestView
              onCreated={() => {
                setActiveView('requests');
                void fetchRequests();
              }}
            />
          )}
          {activeView === 'profile' && (
            <CustomerProfileView />
          )}
        </>
      )}
    </PageShell>
  );
}

const styles = StyleSheet.create({
  hero: {
    padding: spacing.xl,
    backgroundColor: palette.surface,
    borderBottomWidth: 1,
    borderBottomColor: palette.line,
  },
  heroCopy: {
    maxWidth: 600,
    gap: spacing.sm,
  },
  eyebrow: {
    fontSize: 12,
    fontWeight: '700',
    color: palette.primary,
    letterSpacing: 1,
  },
  title: {
    fontSize: 24,
    fontWeight: '600',
    color: palette.ink,
  },
  description: {
    fontSize: 15,
    lineHeight: 22,
    color: palette.inkMuted,
  },
  nav: {
    paddingHorizontal: spacing.xl,
    paddingVertical: spacing.md,
    backgroundColor: palette.surface,
    borderBottomWidth: 1,
    borderBottomColor: palette.line,
    marginBottom: spacing.xl,
  },
});
