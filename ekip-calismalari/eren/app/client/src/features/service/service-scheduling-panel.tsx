import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '@/api/client';
import type { Appointment, AppointmentSuggestion } from '@/api/types';
import { ActionRow, Button, Notice, SectionTitle } from '@/ui/components';
import { palette, radius, spacing } from '@/ui/theme';

import { formatIstanbulDateTime } from './service-workflow';

export function ServiceSchedulingPanel({
  token,
  workspaceId,
  requestId,
  canEdit,
  onScheduled,
}: {
  token: string;
  workspaceId: string;
  requestId: string;
  canEdit: boolean;
  onScheduled(appointment: Appointment): void;
}) {
  const [suggestions, setSuggestions] = useState<AppointmentSuggestion[]>([]);
  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadSuggestions() {
    if (loading) return;
    setLoading(true);
    setError(null);
    try {
      setSuggestions(await api.appointmentSuggestions(token, workspaceId, requestId));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Randevu önerileri alınamadı.');
    } finally {
      setLoading(false);
    }
  }

  async function schedule(suggestion: AppointmentSuggestion) {
    if (!canEdit || creating) return;
    setCreating(suggestion.starts_at);
    setError(null);
    try {
      const appointment = await api.createAppointment(
        token,
        workspaceId,
        requestId,
        suggestion,
      );
      onScheduled(appointment);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Randevu kaydedilemedi.');
      await loadSuggestions();
    } finally {
      setCreating(null);
    }
  }

  return (
    <View style={styles.stack}>
      <SectionTitle
        eyebrow="RANDEVU"
        title="Uygun servis saatini seç"
        description="İlk üç seçenek işletme saatleri, tahmini işlem süresi ve teknisyen takvimi birlikte değerlendirilerek üretilir."
      />
      {error ? <Notice kind="danger">{error}</Notice> : null}
      <ActionRow>
        <Button
          title={loading ? 'Saatler aranıyor…' : suggestions.length ? 'Önerileri yenile' : '3 uygun saat öner'}
          onPress={() => void loadSuggestions()}
          disabled={loading || Boolean(creating)}
          variant="secondary"
        />
      </ActionRow>
      {suggestions.map((suggestion) => (
        <View key={`${suggestion.assigned_user_id}-${suggestion.starts_at}`} style={styles.slot}>
          <View style={styles.slotCopy}>
            <Text style={styles.slotTitle}>{formatIstanbulDateTime(suggestion.starts_at)}</Text>
            <Text style={styles.slotDetail}>
              {suggestion.assigned_user_name} · {suggestion.duration_minutes} dakika
            </Text>
          </View>
          <Button
            title={creating === suggestion.starts_at ? 'Kaydediliyor…' : 'Bu saati seç'}
            onPress={() => void schedule(suggestion)}
            disabled={!canEdit || Boolean(creating)}
            compact
          />
        </View>
      ))}
      {!canEdit ? <Notice>Görüntüleyici rolü randevu oluşturamaz.</Notice> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  stack: { gap: spacing.md },
  slot: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.md,
    padding: spacing.lg,
    borderWidth: 1,
    borderColor: palette.line,
    borderRadius: radius.md,
    backgroundColor: palette.surface,
  },
  slotCopy: { flex: 1, minWidth: 220, gap: spacing.xs },
  slotTitle: { color: palette.ink, fontSize: 15, fontWeight: '900' },
  slotDetail: { color: palette.inkMuted, fontSize: 13 },
});
