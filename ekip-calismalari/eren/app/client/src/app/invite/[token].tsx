import { useCallback, useState } from 'react';
import { useLocalSearchParams, useRouter } from 'expo-router';

import { api, ApiError } from '@/api/client';
import type { VerificationDispatch } from '@/api/types';
import { useSession } from '@/auth/session-context';
import { AuthScreen } from '@/features/auth/auth-screen';
import { SessionRecoveryScreen } from '@/features/auth/session-recovery-screen';
import {
  Button,
  Card,
  FormSection,
  FullPageLoader,
  Notice,
  PageShell,
  PublicHeader,
  SectionTitle,
  VerificationPanel,
} from '@/ui/components';
import { mutationOutcomeIsUncertain } from '@/utils/api-errors';
import { firstParameter } from '@/utils/route-params';

export default function InvitationScreen() {
  const params = useLocalSearchParams<{ token?: string | string[] }>();
  const inviteToken = firstParameter(params.token);
  const router = useRouter();
  const {
    account,
    token: sessionToken,
    initializationError,
    initializing,
    refreshAccount,
    retryInitialization,
  } = useSession();
  const [accepting, setAccepting] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refreshWarning, setRefreshWarning] = useState<string | null>(null);
  const [verificationDispatch, setVerificationDispatch] = useState<VerificationDispatch | null>(null);
  const [verificationCode, setVerificationCode] = useState('');
  const [verificationBusy, setVerificationBusy] = useState(false);
  const [verificationConfirmed, setVerificationConfirmed] = useState(false);

  const accept = useCallback(async () => {
    if (
      !sessionToken ||
      !account?.email_verified ||
      inviteToken.length < 32 ||
      inviteToken.length > 256
    ) {
      return;
    }
    setAccepting(true);
    setError(null);
    setRefreshWarning(null);
    try {
      await api.acceptInvitation(sessionToken, inviteToken);
      setAccepted(true);
      try {
        await refreshAccount();
      } catch (reason) {
        if (!(reason instanceof ApiError && reason.status === 401)) {
          setRefreshWarning(
            'Davet kabul edildi ancak işletme listesi yenilenemedi. Bağlantı geldiğinde tekrar yenileyebilirsin.',
          );
        }
      }
    } catch (reason) {
      if (mutationOutcomeIsUncertain(reason)) {
        try {
          // Backend aynı davet tokenını idempotent olarak tekrar oynatır. Böylece
          // eşzamanlı başka bir işletme üyeliğini yanlışlıkla bu davetin sonucu
          // sanmadan, doğrudan aynı davetin sonucunu uzlaştırırız.
          await api.acceptInvitation(sessionToken, inviteToken);
          setAccepted(true);
          setRefreshWarning(
            'Davet kabul edildi; ilk yanıt bağlantı sorunu nedeniyle alınamamış olabilir.',
          );
          await refreshAccount().catch(() => undefined);
          return;
        } catch {
          // Asıl davet hatasını aşağıda göster.
        }
      }
      setError(reason instanceof ApiError ? reason.message : 'Davet kabul edilemedi.');
    } finally {
      setAccepting(false);
    }
  }, [account, inviteToken, refreshAccount, sessionToken]);

  async function requestEmailVerification() {
    if (!sessionToken) return;
    setVerificationBusy(true);
    setError(null);
    try {
      const dispatch = await api.requestVerification(sessionToken, null, 'email');
      setVerificationDispatch(dispatch);
      if (dispatch.development_secret) setVerificationCode(dispatch.development_secret);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Doğrulama e-postası gönderilemedi.');
    } finally {
      setVerificationBusy(false);
    }
  }

  async function confirmDevelopmentCode() {
    if (!sessionToken || verificationCode.trim().length < 6) return;
    setVerificationBusy(true);
    setError(null);
    try {
      await api.confirmVerification(sessionToken, null, 'email', verificationCode.trim());
      setVerificationConfirmed(true);
      try {
        await refreshAccount();
      } catch (reason) {
        if (!(reason instanceof ApiError && reason.status === 401)) {
          setRefreshWarning(
            'E-posta doğrulandı ancak hesap bilgileri yenilenemedi. Durumu yeniden yenileyebilirsin.',
          );
        }
      }
    } catch (reason) {
      if (mutationOutcomeIsUncertain(reason)) {
        try {
          const freshAccount = await refreshAccount();
          if (freshAccount?.email_verified) {
            setVerificationConfirmed(true);
            setRefreshWarning(
              'E-posta doğrulandı; ilk yanıt bağlantı sorunu nedeniyle alınamamış olabilir.',
            );
            return;
          }
        } catch {
          // Asıl doğrulama hatasını aşağıda göster.
        }
      }
      setError(reason instanceof ApiError ? reason.message : 'E-posta doğrulanamadı.');
    } finally {
      setVerificationBusy(false);
    }
  }

  async function refreshVerificationStatus() {
    setVerificationBusy(true);
    setError(null);
    try {
      await refreshAccount();
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : 'Hesap bilgileri yenilenemedi.');
    } finally {
      setVerificationBusy(false);
    }
  }

  if (initializing) {
    return <FullPageLoader label="Ekip daveti hazırlanıyor" />;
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
        contextMessage="Ekip davetini kabul etmek için davetin gönderildiği e-posta hesabıyla giriş yap."
      />
    );
  }

  const tokenIsValid = inviteToken.length >= 32 && inviteToken.length <= 256;

  return (
    <PageShell maxWidth={620} keyboardShouldPersistTaps="handled">
      <PublicHeader />
      <Card>
        <SectionTitle
          eyebrow="EKİP DAVETİ"
          title="İşletme havuzuna katıl"
          description={`Davet ${account.email} hesabı için kontrol edilecek. Davet e-postası farklıysa doğru hesapla giriş yapmalısın.`}
        />

        {!tokenIsValid ? <Notice kind="danger">Davet bağlantısı eksik veya geçersiz.</Notice> : null}

        {!account.email_verified && tokenIsValid ? (
          <FormSection>
            <Notice>
              Daveti kabul etmeden önce e-posta adresini doğrulamalısın. Gönderilen bağlantıyı
              açtıktan sonra bu davet bağlantısına geri dön.
            </Notice>
            {verificationDispatch && !verificationDispatch.development_secret ? (
              <Notice kind="success">{verificationDispatch.message}</Notice>
            ) : null}
            {verificationConfirmed ? (
              <Notice kind="success">E-posta doğrulandı; ekip daveti hazırlanıyor.</Notice>
            ) : null}
            <Button
              title="Doğrulama e-postası gönder"
              onPress={() => void requestEmailVerification()}
              loading={verificationBusy}
            />
            {verificationDispatch?.development_secret ? (
              <VerificationPanel
                label="Geliştirme doğrulama kodu"
                message={verificationDispatch.message}
                code={verificationCode}
                onCodeChange={setVerificationCode}
                onConfirm={() => void confirmDevelopmentCode()}
                loading={verificationBusy}
                disabled={verificationBusy}
                hint="Geliştirme modunda kod otomatik yerleştirildi."
              />
            ) : null}
            <Button
              title="Doğrulama durumunu yenile"
              variant="ghost"
              loading={verificationBusy}
              onPress={() => void refreshVerificationStatus()}
            />
          </FormSection>
        ) : null}

        {accepting ? <Notice>Davet kontrol ediliyor…</Notice> : null}
        {accepted ? <Notice kind="success">Davet kabul edildi; işletme havuzuna katıldın.</Notice> : null}
        {error ? <Notice kind="danger">{error}</Notice> : null}
        {refreshWarning ? <Notice>{refreshWarning}</Notice> : null}

        {!accepted && account.email_verified && tokenIsValid ? (
          <>
            <Notice>
              Daveti kabul ettiğinde bu işletmenin müşteri ve servis kayıtlarına davette belirtilen
              rolle erişeceksin.
            </Notice>
            <Button
              title={error ? 'Daveti kabul etmeyi tekrar dene' : 'Daveti kabul et'}
              onPress={() => void accept()}
              loading={accepting}
            />
          </>
        ) : null}
        <Button
          title="Ana ekrana dön"
          variant={accepted ? 'primary' : 'ghost'}
          onPress={() => router.replace('/')}
        />
      </Card>
    </PageShell>
  );
}
