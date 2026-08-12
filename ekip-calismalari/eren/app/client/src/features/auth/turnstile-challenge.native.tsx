import { useMemo } from 'react';
import { StyleSheet, View } from 'react-native';
import { WebView, type WebViewMessageEvent } from 'react-native-webview';

import type { TurnstileChallengeProps } from './turnstile-challenge.types';

function turnstileHtml(siteKey: string, action: string): string {
  const safeSiteKey = JSON.stringify(siteKey);
  const safeAction = JSON.stringify(action);
  return `<!doctype html>
<html lang="tr">
  <head>
    <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1" />
    <style>
      html, body { margin: 0; padding: 0; min-height: 68px; background: transparent; }
      body { display: flex; align-items: center; justify-content: center; }
      #challenge { width: 100%; }
    </style>
    <script src="https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit" defer></script>
  </head>
  <body>
    <div id="challenge"></div>
    <script>
      function send(type, value) {
        window.ReactNativeWebView.postMessage(JSON.stringify({ type: type, value: value || null }));
      }
      window.onload = function () {
        if (!window.turnstile) { send('error', 'load'); return; }
        window.turnstile.render('#challenge', {
          sitekey: ${safeSiteKey},
          action: ${safeAction},
          theme: 'auto',
          size: 'flexible',
          callback: function (token) { send('token', token); },
          'error-callback': function (code) { send('error', code); return true; },
          'expired-callback': function () { send('expired'); },
          'timeout-callback': function () { send('timeout'); }
        });
      };
    </script>
  </body>
</html>`;
}

function safeOrigin(origin: string): string {
  try {
    const parsed = new URL(origin);
    if (parsed.protocol === 'https:' || parsed.protocol === 'http:') return parsed.origin;
  } catch {
    // Geçersiz değer aşağıdaki güvenli varsayılana düşer.
  }
  return 'https://localhost';
}

export function TurnstileChallenge({
  siteKey,
  action,
  origin,
  resetKey,
  onTokenChange,
  onError,
}: TurnstileChallengeProps) {
  const source = useMemo(
    () => ({ html: turnstileHtml(siteKey, action), baseUrl: safeOrigin(origin) }),
    [action, origin, siteKey],
  );

  function handleMessage(event: WebViewMessageEvent) {
    try {
      const message = JSON.parse(event.nativeEvent.data) as { type?: unknown; value?: unknown };
      if (message.type === 'token' && typeof message.value === 'string') {
        const token = message.value.trim();
        if (token.length >= 10 && token.length <= 2048) {
          onError(null);
          onTokenChange(token);
          return;
        }
      }
      onTokenChange(null);
      if (message.type === 'expired') {
        onError('Güvenlik doğrulamasının süresi doldu. Lütfen yeniden tamamla.');
      } else if (message.type === 'timeout') {
        onError('Güvenlik doğrulaması zaman aşımına uğradı. Lütfen yeniden dene.');
      } else {
        onError('Güvenlik doğrulaması yüklenemedi. Lütfen tekrar dene.');
      }
    } catch {
      onTokenChange(null);
      onError('Güvenlik doğrulamasından geçersiz yanıt alındı.');
    }
  }

  return (
    <View style={styles.container}>
      <WebView
        key={resetKey}
        source={source}
        originWhitelist={['https://*', 'http://*']}
        onMessage={handleMessage}
        onError={() => {
          onTokenChange(null);
          onError('Güvenlik doğrulama servisine ulaşılamadı.');
        }}
        javaScriptEnabled
        thirdPartyCookiesEnabled
        setSupportMultipleWindows={false}
        scrollEnabled={false}
        style={styles.webview}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    height: 78,
    width: '100%',
    overflow: 'hidden',
  },
  webview: {
    flex: 1,
    backgroundColor: 'transparent',
  },
});
