import { useState, useEffect, useCallback } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '@/api/client';
import type { ServiceRequest } from '@/api/types';
import { useSession } from '@/auth/session-context';
import { Button, Card, EmptyState, KeyValueRow, Notice } from '@/ui/components';
import { palette, spacing } from '@/ui/theme';

export function ServicePoolView() {
  const session = useSession();
  const [requests, setRequests] = useState<ServiceRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [claimingId, setClaimingId] = useState<string | null>(null);

  const fetchPool = useCallback(async () => {
    if (!session.token || !session.workspaceId) return;
    try {
      setLoading(true);
      setError(null);
      const data = await api.poolRequests(session.token, session.workspaceId);
      setRequests(data);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Havuz talepleri yüklenemedi.');
    } finally {
      setLoading(false);
    }
  }, [session.token, session.workspaceId]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void fetchPool();
  }, [fetchPool]);

  const handleClaim = async (requestId: string) => {
    if (!session.token || !session.workspaceId) return;
    try {
      setClaimingId(requestId);
      setError(null);
      await api.claimPoolRequest(session.token, session.workspaceId, requestId);
      // Başarılı olduğunda yeniden yükle (ya da ServiceWorkspace üzerinden iş emirlerine yönlendirilebilir)
      await fetchPool();
      alert('Talep başarıyla alındı ve İş Emirlerine eklendi.');
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        setError('Bu talep başka bir işletme tarafından alınmış.');
        await fetchPool();
      } else {
        setError(e instanceof ApiError ? e.message : 'Talep alınırken bir hata oluştu.');
      }
    } finally {
      setClaimingId(null);
    }
  };

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Ortak Arıza Havuzu</Text>
        <Button title="Yenile" onPress={fetchPool} variant="secondary" disabled={loading} compact />
      </View>

      {error && (
        <Notice kind="danger">
          {error}
        </Notice>
      )}

      {loading && requests.length === 0 ? (
        <Text style={styles.loadingText}>Havuz yükleniyor...</Text>
      ) : requests.length === 0 ? (
        <EmptyState
          message="Havuzda talep yok"
          
        />
      ) : (
        <View style={styles.list}>
          {requests.map((request) => (
            <Card key={request.id}>
              <View style={styles.cardHeader}>
                <View>
                  <Text style={styles.deviceBrand}>{request.brand}</Text>
                  <Text style={styles.deviceModel}>{request.brand}</Text>
                </View>
                <Text style={styles.cityBadge}>{(request as any).city}</Text>
              </View>

              <View style={styles.details}>
                <KeyValueRow label="Sorun" value={request.customer_description} />
                <KeyValueRow label="Oluşturulma" value={new Date(request.created_at).toLocaleString('tr-TR')} />
                {/* Müşteri verileri (telefon, vs) maskelenmiş olmalı, backend göndermiyor */}
              </View>

              <View style={styles.actions}>
                <Button
                  title={claimingId === request.id ? 'Alınıyor...' : 'Talebi Al'}
                  onPress={() => handleClaim(request.id)}
                  disabled={claimingId !== null}
                  variant="primary"
                  compact
                />
              </View>
            </Card>
          ))}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    gap: spacing.xl,
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  title: {
    fontSize: 20,
    fontWeight: '600',
    color: palette.ink,
  },
  loadingText: {
    color: palette.inkMuted,
  },
  list: {
    gap: spacing.lg,
  },
  cardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    marginBottom: spacing.md,
  },
  deviceBrand: {
    fontSize: 16,
    fontWeight: '600',
    color: palette.ink,
  },
  deviceModel: {
    fontSize: 14,
    color: palette.inkMuted,
    marginTop: 2,
  },
  cityBadge: {
    backgroundColor: palette.primary,
    color: palette.surface,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 4,
    fontSize: 12,
    fontWeight: '600',
    overflow: 'hidden',
  },
  details: {
    backgroundColor: palette.surfaceStrong,
    padding: spacing.md,
    borderRadius: 8,
    gap: spacing.sm,
    marginBottom: spacing.md,
  },
  actions: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
    paddingTop: spacing.md,
    borderTopWidth: 1,
    borderTopColor: palette.line,
  },
});
