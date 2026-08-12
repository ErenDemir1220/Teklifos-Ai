import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { api, ApiError } from '@/api/client';
import type { CustomerProfileUpdate } from '@/api/types';
import { useSession } from '@/auth/session-context';
import { Button, Card, Field, Notice } from '@/ui/components';
import { palette, spacing } from '@/ui/theme';

export function CustomerProfileView() {
  const session = useSession();
  const profile = session.account?.customerProfile;
  
  const [fullName, setFullName] = useState(profile?.full_name || '');
  const [phone, setPhone] = useState(profile?.phone || '');
  const [city, setCity] = useState(profile?.city || '');
  const [district, setDistrict] = useState(profile?.district || '');
  
  const [submitting, setSubmitting] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleUpdate = async () => {
    if (!session.token) return;
    try {
      setSubmitting(true);
      setError(null);
      setSuccess(false);
      
      const payload: CustomerProfileUpdate = {
        full_name: fullName,
        phone: phone || null,
        city,
        district,
      };
      
      const updated = await api.updateCustomerProfile(session.token, payload);
      
      if (session.account) {
        // eslint-disable-next-line react-hooks/immutability
        session.account.customerProfile = updated;
      }
      setSuccess(true);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Profil güncellenemedi.');
    } finally {
      setSubmitting(false);
    }
  };

  if (!profile) return null;

  return (
    <View style={styles.container}>
      <Card>
        <Text style={styles.title}>Profil Bilgileri</Text>
        
        {success && (
          <Notice kind="success">
            Profiliniz başarıyla güncellendi.
          </Notice>
        )}

        {error && (
          <Notice kind="danger">
            {error}
          </Notice>
        )}

        <View style={styles.form}>
          <Field
            label="Ad Soyad"
            value={fullName}
            onChangeText={setFullName}
            editable={!submitting}
          />
          <Field
            label="Telefon Numarası"
            value={phone}
            onChangeText={setPhone}
            editable={!submitting}
            placeholder="555..."
            keyboardType="phone-pad"
          />
          <Field
            label="İl"
            value={city}
            onChangeText={setCity}
            editable={!submitting}
          />
          <Field
            label="İlçe"
            value={district}
            onChangeText={setDistrict}
            editable={!submitting}
          />

          <Button
            title="Kaydet"
            onPress={handleUpdate}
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
});
