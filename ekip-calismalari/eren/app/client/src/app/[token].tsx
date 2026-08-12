import { useEffect } from 'react';
import { Platform } from 'react-native';
import { router, useLocalSearchParams } from 'expo-router';
import * as SecureStore from 'expo-secure-store';

import { useSession } from '@/auth/session-context';
import { FullPageLoader } from '@/ui/components';

export default function TokenResolutionScreen() {
  const { token } = useLocalSearchParams<{ token: string }>();
  const { account, initializing } = useSession();

  useEffect(() => {
    if (initializing) return;

    if (!token) {
      router.replace('/');
      return;
    }

    if (account) {
      router.replace(`/?view=work-orders&public_token=${token}`);
      return;
    }

    if (Platform.OS !== 'web') {
      const pendingData = {
        type: 'qr-tracking',
        token,
        createdAt: new Date().toISOString(),
      };
      
      Promise.resolve().then(async () => {
        try {
          await SecureStore.setItemAsync('pending_deep_link', JSON.stringify(pendingData));
        } catch (e) {
          // Ignore
        } finally {
          router.replace('/');
        }
      });
    } else {
      router.replace('/');
    }
  }, [account, initializing, token]);

  return <FullPageLoader label="Bağlantı çözümleniyor" />;
}
