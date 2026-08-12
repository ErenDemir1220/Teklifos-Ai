import { useSession } from '@/auth/session-context';
import { AuthScreen } from '@/features/auth/auth-screen';
import { SessionRecoveryScreen } from '@/features/auth/session-recovery-screen';
import { ServiceWorkspace } from '@/features/service/service-workspace';
import { CustomerPortal } from '@/features/customer/customer-portal';
import { FullPageLoader } from '@/ui/components';
export default function HomeScreen() {
  const {
    account,
    initializationError,
    initializing,
    retryInitialization,
    sessionNotice,
  } = useSession();

  if (initializing) {
    return <FullPageLoader label="Oturum hazırlanıyor" />;
  }

  if (initializationError) {
    return (
      <SessionRecoveryScreen
        message={initializationError}
        onRetry={retryInitialization}
      />
    );
  }

  if (account) {
    if (account.is_customer) {
      return <CustomerPortal />;
    }
    return <ServiceWorkspace />;
  }
  
  return <AuthScreen contextMessage={sessionNotice ?? undefined} />;
}
