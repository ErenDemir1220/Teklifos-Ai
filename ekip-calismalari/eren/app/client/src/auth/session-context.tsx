import {
  createContext,
  PropsWithChildren,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';

import { api, ApiError, setUnauthorizedHandler } from '@/api/client';
import type { Account, RegistrationPayload } from '@/api/types';
import {
  clearToken,
  clearWorkspaceId,
  readToken,
  readWorkspaceId,
  writeToken,
  writeWorkspaceId,
} from './storage';

interface SessionValue {
  token: string | null;
  account: Account | null;
  workspaceId: string | null;
  initializing: boolean;
  initializationError: string | null;
  sessionNotice: string | null;
  login(email: string, password: string): Promise<void>;
  register(payload: RegistrationPayload): Promise<void>;
  logout(): Promise<void>;
  selectWorkspace(id: string): void;
  refreshAccount(): Promise<Account | null>;
  retryInitialization(): void;
}

const SessionContext = createContext<SessionValue | null>(null);

function defaultWorkspace(account: Account, preferredId?: string | null): string | null {
  if (preferredId && account.workspaces.some((workspace) => workspace.id === preferredId)) {
    return preferredId;
  }
  return account.workspaces[0]?.id ?? null;
}

export function SessionProvider({ children }: PropsWithChildren) {
  const [token, setToken] = useState<string | null>(null);
  const [account, setAccount] = useState<Account | null>(null);
  const [workspaceId, setWorkspaceId] = useState<string | null>(null);
  const [initializing, setInitializing] = useState(true);
  const [initializationError, setInitializationError] = useState<string | null>(null);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);
  const [initializationAttempt, setInitializationAttempt] = useState(0);
  const tokenRef = useRef<string | null>(null);
  const sessionGenerationRef = useRef(0);
  const storageQueueRef = useRef<Promise<void>>(Promise.resolve());

  const mutateTokenStorage = useCallback((operation: () => Promise<void>) => {
    const pending = storageQueueRef.current.catch(() => undefined).then(operation);
    storageQueueRef.current = pending.catch(() => undefined);
    return pending;
  }, []);

  const clearSessionState = useCallback(() => {
    tokenRef.current = null;
    setToken(null);
    setAccount(null);
    setWorkspaceId(null);
  }, []);

  const clearStoredSession = useCallback(async () => {
    let lastFailure: unknown;
    for (let attempt = 0; attempt < 3; attempt += 1) {
      try {
        await mutateTokenStorage(async () => {
          await Promise.all([clearToken(), clearWorkspaceId()]);
        });
        return;
      } catch (reason) {
        lastFailure = reason;
      }
    }
    throw new Error(
      'Güvenli çıkış tamamlanamadı. Cihazdaki oturum anahtarı silinemedi; lütfen tekrar dene.',
      { cause: lastFailure },
    );
  }, [mutateTokenStorage]);

  const logout = useCallback(async () => {
    const logoutToken = tokenRef.current;
    const generation = sessionGenerationRef.current + 1;
    sessionGenerationRef.current = generation;
    await clearStoredSession();
    if (
      generation === sessionGenerationRef.current &&
      tokenRef.current === logoutToken
    ) {
      clearSessionState();
    }
    setSessionNotice(null);
  }, [clearSessionState, clearStoredSession]);

  const forceLogout = useCallback(
    async (failedToken?: string) => {
      if (failedToken && tokenRef.current !== failedToken) return;
      sessionGenerationRef.current += 1;
      clearSessionState();
      await clearStoredSession().catch(() => undefined);
    },
    [clearSessionState, clearStoredSession],
  );

  useEffect(
    () =>
      setUnauthorizedHandler((failedToken) => {
        if (tokenRef.current === failedToken) {
          setSessionNotice('Oturum süren doldu. Güvenliğin için yeniden giriş yapmalısın.');
          void forceLogout(failedToken);
        }
      }),
    [forceLogout],
  );

  useEffect(() => {
    let active = true;
    const generation = sessionGenerationRef.current;
    void (async () => {
      try {
        const storedToken = await readToken();
        if (!storedToken || generation !== sessionGenerationRef.current) return;
        const [currentAccount, storedWorkspaceId] = await Promise.all([
          api.account(storedToken),
          readWorkspaceId().catch(() => null),
        ]);
        if (!active || generation !== sessionGenerationRef.current) return;
        
        try {
          currentAccount.customerProfile = await api.customerProfile(storedToken);
          currentAccount.is_customer = true;
        } catch {
          currentAccount.is_customer = false;
        }

        const nextWorkspaceId = defaultWorkspace(currentAccount, storedWorkspaceId);
        tokenRef.current = storedToken;
        setToken(storedToken);
        setAccount(currentAccount);
        setWorkspaceId(nextWorkspaceId);
        if (nextWorkspaceId) {
          await mutateTokenStorage(() => writeWorkspaceId(nextWorkspaceId)).catch(() => undefined);
        }
      } catch (reason) {
        if (
          reason instanceof ApiError &&
          reason.status === 401 &&
          generation === sessionGenerationRef.current
        ) {
          setSessionNotice('Oturum süren doldu. Güvenliğin için yeniden giriş yapmalısın.');
          await clearStoredSession().catch(() => undefined);
        } else if (generation === sessionGenerationRef.current) {
          setInitializationError(
            reason instanceof ApiError
              ? reason.message
              : 'Kayıtlı oturum sunucudan doğrulanamadı.',
          );
        }
      } finally {
        if (active) setInitializing(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [clearStoredSession, initializationAttempt, mutateTokenStorage]);

  const applyAuthResponse = useCallback(async (nextToken: string, nextAccount: Account) => {
    const generation = sessionGenerationRef.current + 1;
    sessionGenerationRef.current = generation;
    await mutateTokenStorage(async () => {
      if (generation === sessionGenerationRef.current) await writeToken(nextToken);
    }).catch(() => undefined);
    if (generation !== sessionGenerationRef.current) return;
    
    try {
      nextAccount.customerProfile = await api.customerProfile(nextToken);
      nextAccount.is_customer = true;
    } catch {
      nextAccount.is_customer = false;
    }

    // Depolama kapalı olsa bile sunucunun başarılı kayıt/giriş yanıtını başarısız
    // göstermeyiz. Oturum bu uygulama ömrü boyunca bellekte çalışmaya devam eder.
    tokenRef.current = nextToken;
    setToken(nextToken);
    setAccount(nextAccount);
    const nextWorkspaceId = defaultWorkspace(nextAccount);
    setWorkspaceId(nextWorkspaceId);
    setInitializationError(null);
    setSessionNotice(null);
    if (nextWorkspaceId) {
      await mutateTokenStorage(() => writeWorkspaceId(nextWorkspaceId)).catch(() => undefined);
    }
  }, [mutateTokenStorage]);

  const login = useCallback(
    async (email: string, password: string) => {
      const response = await api.login(email, password);
      await applyAuthResponse(response.access_token, response.account);
    },
    [applyAuthResponse],
  );

  const register = useCallback(
    async (payload: RegistrationPayload) => {
      const response = await api.register(payload);
      await applyAuthResponse(response.access_token, response.account);
    },
    [applyAuthResponse],
  );

  const refreshAccount = useCallback(async () => {
    if (!token) return null;
    const requestToken = token;
    const generation = sessionGenerationRef.current;
    try {
      const freshAccount = await api.account(requestToken);
      if (
        generation !== sessionGenerationRef.current ||
        tokenRef.current !== requestToken
      ) {
        return null;
      }
      
      try {
        freshAccount.customerProfile = await api.customerProfile(requestToken);
        freshAccount.is_customer = true;
      } catch {
        freshAccount.is_customer = false;
      }

      setAccount(freshAccount);
      const nextWorkspaceId = defaultWorkspace(freshAccount, workspaceId);
      setWorkspaceId(nextWorkspaceId);
      if (nextWorkspaceId) {
        await mutateTokenStorage(() => writeWorkspaceId(nextWorkspaceId)).catch(() => undefined);
      }
      return freshAccount;
    } catch (reason) {
      if (
        reason instanceof ApiError &&
        reason.status === 401 &&
        generation === sessionGenerationRef.current &&
        tokenRef.current === requestToken
      ) {
        await forceLogout(requestToken);
      }
      throw reason;
    }
  }, [forceLogout, mutateTokenStorage, token, workspaceId]);

  const selectWorkspace = useCallback(
    (id: string) => {
      if (account?.workspaces.some((workspace) => workspace.id === id)) {
        setWorkspaceId(id);
        void mutateTokenStorage(() => writeWorkspaceId(id)).catch(() => undefined);
      }
    },
    [account, mutateTokenStorage],
  );

  const retryInitialization = useCallback(() => {
    setInitializing(true);
    setInitializationError(null);
    setInitializationAttempt((current) => current + 1);
  }, []);

  const value = useMemo<SessionValue>(
    () => ({
      token,
      account,
      workspaceId,
      initializing,
      initializationError,
      sessionNotice,
      login,
      register,
      logout,
      selectWorkspace,
      refreshAccount,
      retryInitialization,
    }),
    [
      account,
      initializationError,
      initializing,
      login,
      logout,
      refreshAccount,
      register,
      retryInitialization,
      selectWorkspace,
      sessionNotice,
      token,
      workspaceId,
    ],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const session = useContext(SessionContext);
  if (!session) throw new Error('useSession, SessionProvider içinde kullanılmalıdır.');
  return session;
}
