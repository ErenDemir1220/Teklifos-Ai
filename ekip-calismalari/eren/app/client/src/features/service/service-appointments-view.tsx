import { useCallback, useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '@/api/client';
import type { Appointment, ServiceRequest } from '@/api/types';
import { Button, Card, EmptyState, Notice, SectionTitle, StatusBadge } from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';

import { formatIstanbulDateTime } from './service-workflow';

const appointmentLabels = {
  scheduled: 'Planlandı',
  cancelled: 'İptal edildi',
  completed: 'Tamamlandı',
} as const;

export function ServiceAppointmentsView({
  token,
  workspaceId,
  requests,
  onOpenRequest,
}: {
  token: string;
  workspaceId: string;
  requests: ServiceRequest[];
  onOpenRequest(request: ServiceRequest): void;
}) {
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const requestsById = new Map(requests.map((item) => [item.id, item]));

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setAppointments(await api.appointments(token, workspaceId));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Randevular alınamadı.');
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

  return (
    <Card>
      <View style={styles.headingRow}>
        <SectionTitle
          eyebrow="RANDEVULAR"
          title="Servis takvimi"
          description="Saatler Türkiye saatiyle gösterilir; listede yalnızca sunucuda kayıtlı randevular bulunur."
        />
        <Button title={loading ? 'Yenileniyor…' : 'Yenile'} onPress={() => void load()} disabled={loading} variant="ghost" compact />
      </View>
      {error ? <Notice kind="danger">{error}</Notice> : null}
      {!loading && appointments.length === 0 ? (
        <EmptyState message="Henüz kesinleştirilmiş bir randevu bulunmuyor." />
      ) : null}
      <View style={styles.list}>
        {appointments.map((appointment) => {
          const request = requestsById.get(appointment.service_request_id);
          return (
            <View key={appointment.id} style={styles.row}>
              <View style={styles.copy}>
                <Text style={styles.title}>{formatIstanbulDateTime(appointment.starts_at)}</Text>
                <Text style={styles.detail}>
                  {appointment.assigned_user_name} · {request?.tracking_code ?? 'Servis talebi'}
                </Text>
                <Text style={styles.detail}>
                  Bitiş: {formatIstanbulDateTime(appointment.ends_at)}
                </Text>
              </View>
              <View style={styles.actions}>
                <StatusBadge tone={appointment.status === 'cancelled' ? 'danger' : appointment.status === 'completed' ? 'success' : 'info'}>
                  {appointmentLabels[appointment.status]}
                </StatusBadge>
                {request ? (
                  <Button title="Talebi aç" onPress={() => onOpenRequest(request)} variant="ghost" compact />
                ) : null}
              </View>
            </View>
          );
        })}
      </View>
    </Card>
  );
}

const styles = StyleSheet.create({
  headingRow: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: spacing.lg },
  list: { gap: spacing.md },
  row: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: spacing.md, padding: spacing.lg, borderWidth: 1, borderColor: palette.line, borderRadius: radius.md, backgroundColor: palette.surface },
  copy: { flex: 1, minWidth: 220, gap: spacing.xs },
  actions: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm },
  title: { color: palette.ink, fontSize: 15, fontWeight: '900' },
  detail: { color: palette.inkMuted, fontSize: 13, lineHeight: 18 },
});
