import { useEffect, useId } from 'react';
import { StyleSheet, View } from 'react-native';

import type { TurnstileChallengeProps } from './turnstile-challenge.types';

interface TurnstileApi {
  render(
    container: HTMLElement,
    options: {
      sitekey: string;
      action: string;
      theme: 'auto';
      size: 'flexible';
      callback(token: string): void;
      'error-callback'(code: string): boolean;
      'expired-callback'(): void;
      'timeout-callback'(): void;
    },
  ): string;
  remove(widgetId: string): void;
}

declare global {
  interface Window {
    turnstile?: TurnstileApi;
  }
}

const SCRIPT_ID = 'esnafos-turnstile-script';
let scriptPromise: Promise<TurnstileApi> | null = null;

function loadTurnstile(): Promise<TurnstileApi> {
  if (window.turnstile) return Promise.resolve(window.turnstile);
  if (scriptPromise) return scriptPromise;

  scriptPromise = new Promise<TurnstileApi>((resolve, reject) => {
    const existing = document.getElementById(SCRIPT_ID) as HTMLScriptElement | null;
    existing?.remove();

    const script = document.createElement('script');
    script.id = SCRIPT_ID;
    script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
    script.async = true;
    script.defer = true;
    script.addEventListener(
      'load',
      () => {
        if (window.turnstile) resolve(window.turnstile);
        else {
          script.remove();
          reject(new Error('Turnstile yüklenemedi.'));
        }
      },
      { once: true },
    );
    script.addEventListener(
      'error',
      () => {
        script.remove();
        reject(new Error('Turnstile yüklenemedi.'));
      },
      { once: true },
    );
    document.head.appendChild(script);
  }).catch((reason) => {
    scriptPromise = null;
    throw reason;
  });
  return scriptPromise;
}

export function TurnstileChallenge({
  siteKey,
  action,
  resetKey,
  onTokenChange,
  onError,
}: TurnstileChallengeProps) {
  const rawId = useId();
  const containerId = `turnstile-${rawId.replace(/[^a-zA-Z0-9_-]/g, '')}`;

  useEffect(() => {
    let disposed = false;
    let api: TurnstileApi | null = null;
    let widgetId: string | null = null;
    onTokenChange(null);
    onError(null);

    void loadTurnstile()
      .then((loadedApi) => {
        if (disposed) return;
        const container = document.getElementById(containerId);
        if (!container) throw new Error('Güvenlik doğrulama alanı bulunamadı.');
        api = loadedApi;
        widgetId = loadedApi.render(container, {
          sitekey: siteKey,
          action,
          theme: 'auto',
          size: 'flexible',
          callback: (token) => {
            onError(null);
            onTokenChange(token);
          },
          'error-callback': () => {
            onTokenChange(null);
            onError('Güvenlik doğrulaması yüklenemedi. Lütfen tekrar dene.');
            return true;
          },
          'expired-callback': () => {
            onTokenChange(null);
            onError('Güvenlik doğrulamasının süresi doldu. Lütfen yeniden tamamla.');
          },
          'timeout-callback': () => {
            onTokenChange(null);
            onError('Güvenlik doğrulaması zaman aşımına uğradı. Lütfen yeniden dene.');
          },
        });
      })
      .catch(() => {
        if (!disposed) onError('Güvenlik doğrulama servisine ulaşılamadı.');
      });

    return () => {
      disposed = true;
      onTokenChange(null);
      if (api && widgetId) api.remove(widgetId);
    };
  }, [action, containerId, onError, onTokenChange, resetKey, siteKey]);

  return <View nativeID={containerId} style={styles.container} />;
}

const styles = StyleSheet.create({
  container: {
    minHeight: 70,
    width: '100%',
    overflow: 'hidden',
  },
});
