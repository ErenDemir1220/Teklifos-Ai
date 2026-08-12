import { StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '@/api/client';
import type { ServiceRequest } from '@/api/types';
import { useSession } from '@/auth/session-context';
import { Button, Card, EmptyState, KeyValueRow, StatusBadge } from '@/ui/components';
import { palette, spacing } from '@/ui/theme';

export function CustomerRequestsView({
  requests,
  onRefresh,
}: {
  requests: ServiceRequest[];
  onRefresh: () => void;
}) {
  const session = useSession();

  const handleCancel = async (requestId: string) => {
    if (!session.token) return;
    try {
      await api.cancelCustomerServiceRequest(session.token, requestId);
      onRefresh();
    } catch (e) {
      alert(e instanceof ApiError ? e.message : 'Talep iptal edilemedi.');
    }
  };

  if (requests.length === 0) {
    return (
      <EmptyState
        message="Talebiniz bulunmuyor"
        
      />
    );
  }

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Taleplerim ({requests.length})</Text>
        <Button title="Yenile" onPress={onRefresh} variant="secondary" compact />
      </View>
      <View style={styles.list}>
        {requests.map((request) => {
          const isCancelable = request.status === 'NEW';
          return (
            <Card key={request.id}>
              <View style={styles.cardHeader}>
                <View>
                  <Text style={styles.deviceBrand}>{request.brand}</Text>
                  <Text style={styles.deviceModel}>{request.brand}</Text>
                </View>
                <StatusBadge tone={request.status === 'COMPLETED' ? 'success' : request.status === 'CANCELLED' ? 'warning' : 'neutral'}>{request.status}</StatusBadge>
              </View>
              
              <View style={styles.details}>
                <KeyValueRow label="Sorun" value={request.customer_description} />
                <KeyValueRow label="Oluşturulma" value={new Date(request.created_at).toLocaleString('tr-TR')} />
                {request.pool_status && (
                  <KeyValueRow label="Havuz Durumu" value={request.pool_status} />
                )}
                {request.assignment_mode && (
                  <KeyValueRow label="Atama Modu" value={request.assignment_mode} />
                )}
              </View>

              {isCancelable && (
                <View style={styles.actions}>
                  <Button
                    title="Talebi İptal Et"
                    onPress={() => handleCancel(request.id)}
                    variant="danger"
                    compact
                  />
                </View>
              )}
            </Card>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    padding: spacing.xl,
    gap: spacing.xl,
    maxWidth: 800,
    marginHorizontal: 'auto',
    width: '100%',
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
