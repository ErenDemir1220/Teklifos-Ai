import { useState, useEffect } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '@/api/client';
import type { ActiveBusiness, CustomerServiceRequestPayload } from '@/api/types';
import { useSession } from '@/auth/session-context';
import { Button, Card, Field, SegmentedControl, Notice } from '@/ui/components';
import { palette, spacing } from '@/ui/theme';

export function CustomerNewRequestView({
  onCreated,
}: {
  onCreated: () => void;
}) {
  const session = useSession();
  const [deviceBrand, setDeviceBrand] = useState('');
  const [deviceModel, setDeviceModel] = useState('');
  const [problem, setProblem] = useState('');
  const [assignmentMode, setAssignmentMode] = useState<'POOL' | 'DIRECT'>('POOL');
  const [selectedBusiness, setSelectedBusiness] = useState<string | null>(null);
  const [businesses, setBusinesses] = useState<ActiveBusiness[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (session.token && assignmentMode === 'DIRECT' && businesses.length === 0) {
      void api.activeBusinesses(session.token).then(setBusinesses).catch(() => undefined);
    }
  }, [session.token, assignmentMode, businesses.length]);

  const handleSubmit = async () => {
    if (!session.token) return;
    if (!deviceBrand || !deviceModel || !problem) {
      setError('Lütfen zorunlu alanları doldurun.');
      return;
    }
    if (assignmentMode === 'DIRECT' && !selectedBusiness) {
      setError('Lütfen bir işletme seçin.');
      return;
    }

    try {
      setSubmitting(true);
      setError(null);
      const payload: CustomerServiceRequestPayload = {
        device_brand: deviceBrand,
        device_model: deviceModel,
        problem_description: problem,
        assignment_mode: assignmentMode,
        requested_business_id: assignmentMode === 'DIRECT' ? selectedBusiness : null,
      };
      await api.createCustomerServiceRequest(session.token, payload);
      onCreated();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Talep oluşturulamadı.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <View style={styles.container}>
      <Card>
        <Text style={styles.title}>Yeni Arıza / Servis Talebi</Text>
        
        {error && (
          <Notice kind="danger">
            {error}
          </Notice>
        )}

        <View style={styles.form}>
          <Field
            label="Cihaz Markası"
            value={deviceBrand}
            onChangeText={setDeviceBrand}
            placeholder="Örn: Apple, Samsung, Beko"
            editable={!submitting}
          />
          <Field
            label="Cihaz Modeli"
            value={deviceModel}
            onChangeText={setDeviceModel}
            placeholder="Örn: iPhone 13, Çamaşır Makinesi"
            editable={!submitting}
          />
          <Field
            label="Sorun Açıklaması"
            value={problem}
            onChangeText={setProblem}
            placeholder="Cihazınızdaki sorunu kısaca anlatın..."
            editable={!submitting}
            multiline
            numberOfLines={4}
          />

          <View style={styles.modeSection}>
            <Text style={styles.label}>Atama Seçeneği</Text>
            <SegmentedControl<'POOL' | 'DIRECT'>
              options={[
                { value: 'POOL', label: 'Havuz (Tüm İşletmeler)' },
                { value: 'DIRECT', label: 'Doğrudan İşletme Seç' },
              ]}
              value={assignmentMode}
              onChange={setAssignmentMode}
              disabled={submitting}
            />
          </View>

          {assignmentMode === 'DIRECT' && (
            <View style={styles.businessSection}>
              <Text style={styles.label}>İşletme Seçin</Text>
              {businesses.length === 0 ? (
                <Text style={styles.emptyText}>Aktif işletme bulunamadı.</Text>
              ) : (
                <View style={styles.businessList}>
                  {businesses.map((b) => (
                    <Button
                      key={b.id}
                      title={`${b.name} (${b.city})`}
                      onPress={() => setSelectedBusiness(b.id)}
                      variant={selectedBusiness === b.id ? 'primary' : 'secondary'}
                      disabled={submitting}
                      compact
                    />
                  ))}
                </View>
              )}
            </View>
          )}

          <Button
            title="Talebi Oluştur"
            onPress={handleSubmit}
            disabled={submitting}
            variant="primary"
          />
        </View>
      </Card>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    padding: spacing.xl,
    maxWidth: 600,
    marginHorizontal: 'auto',
    width: '100%',
  },
  title: {
    fontSize: 20,
    fontWeight: '600',
    color: palette.ink,
    marginBottom: spacing.xl,
  },
  form: {
    gap: spacing.lg,
  },
  modeSection: {
    gap: spacing.sm,
    marginTop: spacing.md,
  },
  label: {
    fontSize: 14,
    fontWeight: '500',
    color: palette.ink,
  },
  businessSection: {
    gap: spacing.sm,
    backgroundColor: palette.surfaceStrong,
    padding: spacing.md,
    borderRadius: 8,
  },
  businessList: {
    gap: spacing.sm,
    flexDirection: 'row',
    flexWrap: 'wrap',
  },
  emptyText: {
    fontSize: 14,
    color: palette.inkMuted,
  },
});
