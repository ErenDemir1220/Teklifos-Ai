import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocalSearchParams, useRouter } from 'expo-router';

import { api, ApiError } from '@/api/client';
import { useSession } from '@/auth/session-context';
import { AuthScreen } from '@/features/auth/auth-screen';
import { SessionRecoveryScreen } from '@/features/auth/session-recovery-screen';
import {
  Button,
  Card,
  FullPageLoader,
  Notice,
  PageShell,
  PublicHeader,
  SectionTitle,
} from '@/ui/components';
import { mutationOutcomeIsUncertain } from '@/utils/api-errors';
import { firstParameter } from '@/utils/route-params';

export default function VerifyEmailScreen() {
  const params = useLocalSearchParams<{ token?: string | string[] }>();
  const verificationToken = firstParameter(params.token);
  const router = useRouter();
  const {
    account,
    token: sessionToken,
    initializationError,
    initializing,
    refreshAccount,
    retryInitialization,
  } = useSession();
  const attemptedKey = useRef<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [completed, setCompleted] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refreshWarning, setRefreshWarning] = useState<string | null>(null);

  const confirm = useCallback(async () => {
    if (!sessionToken || !account || verificationToken.length < 6 || verificationToken.length > 128) {
      return;
    }
    if (account.email_verified) {
      setCompleted(true);
      return;
    }

    setSubmitting(true);
    setError(null);
    setRefreshWarning(null);
    try {
      await api.confirmVerification(sessionToken, null, 'email', verificationToken);
      setCompleted(true);
      try {
        await refreshAccount();
      } catch (reason) {
        if (!(reason instanceof ApiError && reason.status === 401)) {
          setRefreshWarning(
            'E-posta doğrulandı ancak hesap bilgileri yenilenemedi. Ana ekranda tekrar deneyebilirsin.',
          );
        }
      }
    } catch (reason) {
      if (mutationOutcomeIsUncertain(reason)) {
        try {
          const freshAccount = await refreshAccount();
          if (freshAccount?.email_verified) {
            setCompleted(true);
            setRefreshWarning(
              'Doğrulama tamamlandı; ilk yanıt bağlantı sorunu nedeniyle alınamamış olabilir.',
            );
            return;
          }
        } catch {
          // Asıl doğrulama hatasını aşağıda göster.
        }
      }
      setError(reason instanceof ApiError ? reason.message : 'E-posta doğrulanamadı.');
    } finally {
      setSubmitting(false);
    }
  }, [account, refreshAccount, sessionToken, verificationToken]);

  useEffect(() => {
    if (!sessionToken || !account || completed) return;
    const key = `${account.id}:${verificationToken}`;
    if (attemptedKey.current === key) return;
    attemptedKey.current = key;
    void confirm();
  }, [account, completed, confirm, sessionToken, verificationToken]);

  if (initializing) {
    return <FullPageLoader label="Doğrulama bağlantısı hazırlanıyor" />;
  }

  if (initializationError) {
    return (
      <SessionRecoveryScreen
        message={initializationError}
        onRetry={retryInitialization}
      />
    );
  }

  if (!account || !sessionToken) {
    return (
      <AuthScreen
        initialMode="login"
        contextMessage="E-posta doğrulama bağlantısını tamamlamak için önce bu e-postaya ait hesabınla giriş yap."
      />
    );
  }

  const tokenIsValid = verificationToken.length >= 6 && verificationToken.length <= 128;

  return (
    <PageShell maxWidth={620}>
      <PublicHeader />
      <Card>
        <SectionTitle
          eyebrow="HESAP GÜVENLİĞİ"
          title="E-posta doğrulama"
          description={`${account.email} hesabının doğrulama işlemi güvenli bağlantı üzerinden tamamlanacak.`}
        />
        {!tokenIsValid ? (
          <Notice kind="danger">Doğrulama bağlantısı eksik veya geçersiz.</Notice>
        ) : null}
        {submitting ? <Notice>Doğrulama kontrol ediliyor…</Notice> : null}
        {completed ? (
          <Notice kind="success">E-posta adresin başarıyla doğrulandı.</Notice>
        ) : null}
        {error ? <Notice kind="danger">{error}</Notice> : null}
        {refreshWarning ? <Notice>{refreshWarning}</Notice> : null}
        {error && tokenIsValid ? (
          <Button title="Tekrar dene" onPress={() => void confirm()} loading={submitting} />
        ) : null}
        <Button
          title="Ana ekrana dön"
          variant={completed ? 'primary' : 'ghost'}
          onPress={() => router.replace('/')}
        />
      </Card>
    </PageShell>
  );
}
