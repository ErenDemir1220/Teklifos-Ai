# EsnafOS AI ortak web ve mobil istemcisi

Bu Expo Router uygulaması Android, iOS ve web üzerinde aynı ekranları ve aynı
FastAPI backend'ini kullanır. Kampanya iş kuralları istemcide tekrarlanmaz.

## Uygulanan akış

- işletme yöneticisini doğrudan kampanya stüdyosuna götüren ürün odaklı ana ekran;
- bireysel veya işletme hesabı kaydı ve giriş;
- Cloudflare Turnstile ile kayıt güvenlik doğrulaması ve kalıcı cihaz kimliği;
- birden fazla işletme çalışma alanı arasında geçiş;
- e-posta ve işletme telefonu doğrulaması;
- plan kullanım sayaçları;
- backend plan tanımlarından canlı ücretsiz/premium karşılaştırması ve açıkça etiketli ödeme yol haritası;
- ürün ekleme, listeleme, seçme, düzenleme ve yönetici onaylı silme;
- genel işletme kâr/indirim ayarları ve ürüne özel ayar önceliği;
- sıralı kampanya amaçları;
- kampanyaya özel `-50 / +100` kâr hedefi kaydırıcısı;
- ayarlanabilir otomatik indirim üst sınırı;
- açıkça etiketlenmiş demo ML/CV verisi veya uygulanamayan ön izleme;
- ana öneri, iki alternatif, karar gerekçeleri ve zaman/kanal bilgisi;
- sonradan yüzde veya sabit TL manuel override;
- sistem önerisini koruyan kampanya geçmişi;
- ortak ekip listesini görüntüleme ve admin için düzenleyici/görüntüleyici daveti;
- bekleyen davetleri bağlantıyı açmadan listeleme ve onayla iptal etme;
- aktif üyenin rolünü değiştirme, iki aşamalı erişim kaldırma ve yöneticilik devri;
- ürün ve ekip değişikliklerini aktör ve zaman bilgisiyle gösteren işletme hareket günlüğü;
- tam davet bağlantısını paylaşma ve giriş sonrasında daveti uygulama içinden kabul etme;
- tek işlemle kampanya yayınlama, QR görseli ve normal yedek bağlantı;
- giriş gerektirmeyen müşteri kupon sayfası;
- otomatik kupon görüntülenmesi, yetkili kasada kullanım sayacı;
- manuel satış/ciro/not kaydı ve hazır Instagram, WhatsApp, web metinleri.

Ekip panelindeki rol, erişim kaldırma ve yöneticilik devri işlemleri yalnız
aktif işletme yöneticisine gösterilir. Yönetici devri geri alınamaz bir yetki
değişikliği olduğu için açık onay adımıyla uygulanır.
Bekleyen davetlerde ham token gösterilmez; tam bağlantı yalnız yeni davet
oluşturulduğu anda paylaşım alanında görünür. İptal edilen bağlantı yeniden
kullanılamaz.

## Yerel çalıştırma

Önce backend'i `http://127.0.0.1:8000` üzerinde başlatın. Sonra:

```powershell
cd ekip-calismalari\eren\app\client
npm.cmd install
npm.cmd run web
```

Android emülatörü varsayılan olarak `http://10.0.2.2:8000` adresini kullanır.
Fiziksel telefonda `.env.local` oluşturup bilgisayarın yerel ağ adresini yazın:

```text
EXPO_PUBLIC_API_URL=http://192.168.1.10:8000
EXPO_PUBLIC_API_TIMEOUT_MS=15000
EXPO_PUBLIC_ANALYSIS_TIMEOUT_MS=45000
EXPO_PUBLIC_UPLOAD_TIMEOUT_MS=120000
EXPO_PUBLIC_WEB_URL=http://192.168.1.10:8081
EXPO_PUBLIC_TURNSTILE_SITE_KEY=turnstile-site-key
EXPO_PUBLIC_TURNSTILE_ACTION=register
EXPO_PUBLIC_TURNSTILE_ORIGIN=https://uygulama.example.com
EXPO_PUBLIC_ENABLE_DEMO_ANALYSIS=false
EXPO_PUBLIC_SHOW_FEATURE_SHOWCASE=false
```

Aynı fiziksel telefon demosunda backend `.env` ayarları da erişilebilir
adresleri göstermelidir:

```text
ESNAFOS_PUBLIC_WEB_URL=http://192.168.1.10:8081
ESNAFOS_PUBLIC_API_URL=http://192.168.1.10:8000
```

Production paketinde `EXPO_PUBLIC_API_URL` zorunludur ve yalnız `https://`
adresi kabul edilir. Yerel `http://` adresleri sadece Expo geliştirme
paketlerinde kullanılabilir.

Web üretimi Expo Router'ın `single` SPA çıktısını kullanır. Barındırma servisi
`/coupon/*`, `/invite/*` ve `/verify-email` isteklerini `index.html` dosyasına
yönlendirmelidir; böylece doğrudan açılan dinamik bağlantılar çalışır.

Native uygulamada HTTPS davet ve doğrulama bağlantılarının doğrudan uygulamaya
açılması için üretim alan adı belli olduğunda iOS Associated Domains, Android
App Links ve alan adı ilişkilendirme dosyaları ayrıca yapılandırılmalıdır. Bu
ayar yapılana kadar aynı bağlantılar mobil tarayıcıdaki web uygulamasında güvenle
çalışır.

Native paket kimlikleri iOS ve Android için `com.esnafos.ai` olarak
yapılandırılmıştır. İç sistem durumu vitrini yalnız geliştirme paketinde
`EXPO_PUBLIC_SHOW_FEATURE_SHOWCASE=true` verilirse görünür.

`EXPO_PUBLIC_` değerleri istemci paketinde görünür; bu alana parola veya gizli
anahtar konulmamalıdır.

Normal API çağrıları, ardışık CV/ML analizi ve mobil görsel yüklemesi farklı süre
bütçeleri kullanır. Ağ timeout'undan sonra aynı kullanıcı niyeti 30 dakika
boyunca aynı `Idempotency-Key` ile uzlaştırılır. Analiz ve kampanya işlemleri
ürün/görsel sürümüyle bağlandığı için değişen kaynak üzerinde eski sonuç
oynatılmaz.

## Doğrulama

```powershell
npm.cmd run lint -- --max-warnings=0
npm.cmd run typecheck
npm.cmd run build:web
```

Web oturumu sekme ömrü boyunca `sessionStorage` içinde, native oturumu
`expo-secure-store` ile Android Keystore/iOS Keychain üzerinde saklanır.

## Bağımlılık güvenliği

29 Temmuz 2026 tarihinde `npm audit --omit=dev --audit-level=moderate`
kontrolü bilinen açık bildirmeden tamamlandı. Expo uyumluluğu ayrıca
`npx expo install --check` ile CI içinde doğrulanır.
