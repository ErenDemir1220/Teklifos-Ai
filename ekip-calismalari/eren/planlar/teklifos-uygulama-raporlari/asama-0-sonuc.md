# TEKLİFOS AI — Aşama 0 Sonuç Raporu

Tarih: 4 Ağustos 2026

Sonuç: **GO**

Aşama 0 başlangıç envanteri, yedekleme, bağımlılık düzeltmeleri ve doğrulama kapıları tamamlandı. Aşama 1'e geçişi engelleyen Expo uyumluluğu, npm güvenlik uyarısı ve CV kurulum tutarsızlığı giderildi. Bu aşamada TEKLİFOS işlevsel/domain kodu yazılmadı; commit veya push yapılmadı.

## 1. Başlangıç ve çalışma ortamı

- Repository: `C:\Users\erend\Projeler\EsnafOS-AI`
- Branch: `main`
- Başlangıç Git durumu: yalnız `ekip-calismalari/eren/planlar/` altındaki yeni plan dosyaları untracked
- Backend Python: `3.12.13`
- pip: `26.1.2`
- Node.js: `22.16.0`
- npm: `10.9.2`
- İstemci: Expo SDK 57

PowerShell execution policy nedeniyle npm komutlarında `npm.cmd` ve `npx.cmd` kullanıldı. Bu durum repository koduyla ilgili bir hata değildir.

## 2. Başlangıçta bulunan ve giderilen engeller

### 2.1 Expo SDK 57 paket uyumsuzlukları

Expo'nun resmi `expo install --check` denetiminin bildirdiği paketler `expo install --fix` ile SDK 57'nin beklediği sürümlere getirildi. Önemli nihai sürümler:

| Paket | Nihai sürüm |
| --- | --- |
| `@expo/ui` | `57.0.8` |
| `expo` | `57.0.9` |
| `expo-constants` | `57.0.8` |
| `expo-image-picker` | `57.0.7` |
| `expo-router` | `57.0.9` |
| `expo-system-ui` | `57.0.2` |
| `react-native` | `0.86.2` |
| `react-native-gesture-handler` | `3.1.0` |
| `react-native-reanimated` | `4.5.1` |
| `react-native-worklets` | `0.10.1` |
| `eslint-config-expo` | `57.0.1` |

Son kontrol: `npx expo install --check` → `Dependencies are up to date`.

### 2.2 npm güvenlik uyarısı

Başlangıçta `expo -> @expo/fingerprint -> minimatch -> brace-expansion@5.0.8` zincirinde high seviye `GHSA-rgw5-rvv9-x895` bulgusu vardı. Dry-run ile kapsam incelendikten sonra yalnız transitif güvenlik yamaları uygulandı:

- `brace-expansion` 1.x kayıtları: `1.1.18`
- `brace-expansion` 5.x kaydı: `5.0.9`

Son kontroller:

- `npm ci`: PASS
- `npm audit --omit=dev --audit-level=moderate`: PASS, 0 zafiyet

### 2.3 CV temiz kurulum tutarsızlığı

`ekip-calismalari/ethem/computer-vision/pyproject.toml` içindeki hatalı `httpx2>=2.0,<3.0` test extra tanımı `httpx>=0.28,<1.0` olarak düzeltildi. `esnafos-cv` backend Python 3.12 sanal ortamına editable kuruldu.

CV, entegrasyon ve canlı akış testleri artık geçici `PYTHONPATH` eklenmeden çalışıyor.

## 3. Davranış testleri

| Katman | Sonuç |
| --- | ---: |
| Backend | 129/129 PASS |
| Optimizasyon ve sözleşmeler | 30/30 PASS |
| CV | 47/47 PASS |
| Backend-CV HTTP entegrasyonu | 2/2 PASS |
| Canlı imzalı görsel akışı | 1/1 PASS |
| Python toplamı | 209/209 PASS |
| İstemci mantık testleri | 16/16 PASS |

## 4. Kalite, güvenlik ve paketleme kontrolleri

### Python

- `pip check`: PASS
- `compileall`: PASS
- Ruff: PASS
- Bandit `-ll`: PASS, orta/yüksek bulgu yok
- `pip-audit --skip-editable`: PASS, bilinen zafiyet yok
- Current-tree secret scan: PASS
- PowerShell demo betiği parser kontrolü: PASS, 0 hata

### Frontend

- Temiz `npm ci`: PASS
- Expo SDK uyumluluk kontrolü: PASS
- Production dependency audit: PASS, 0 zafiyet
- ESLint `--max-warnings=0`: PASS
- TypeScript `tsc --noEmit`: PASS
- İstemci testleri: 16/16 PASS
- xcode UUID uyumluluk kontrolü: PASS
- Web production export: PASS
- Android Hermes export: PASS
- iOS Hermes export: PASS

Node testlerinde `type: module` bulunmadığına dair performans uyarısı devam ediyor. Test davranışını veya paketlemeyi bozmadığı ve `type: module` eklemek mevcut CommonJS araç zincirini etkileyebileceği için Aşama 0 kapsamında değiştirilmedi.

## 5. Veritabanı ve migration kanıtı

Geliştirme veritabanı:

- Dosya: `ekip-calismalari/eren/backend/esnafos.db`
- Boyut: `1,110,016` bayt
- Alembic current/head: `0007_numeric_constraints`
- `PRAGMA integrity_check`: `ok`
- Foreign key ihlali: `0`
- Tablo sayısı: `25`
- `_alembic_tmp_*` tablosu: yok
- `alembic check`: yeni migration işlemi yok

Gerçek geliştirme DB'sinde downgrade çalıştırılmadı. Git tarafından yok sayılan disposable SQLite DB üzerinde şu zincir başarıyla tamamlandı:

1. boş DB → `head`
2. `alembic check`
3. `head` → `base`
4. `base` → `head`
5. integrity, head ve geçici tablo kontrolü

Yerel PostgreSQL servisi bulunmadığı ve Docker kurulu olmadığı için PostgreSQL migration testi bu makinede çalıştırılamadı. CI yapılandırmasında PostgreSQL 16 ve Python 3.10/3.12/3.13 matrisi bulunuyor. Bu kalan doğrulama production öncesi CI kapısıdır; Aşama 1 yerel geliştirmesini engellemez.

## 6. Doğrulanmış yedek

- Yedek: `C:\Users\erend\Projeler\EsnafOS-AI\.local-notes\backups\teklifos-stage0\esnafos-pre-teklifos-20260804-092534.db`
- Boyut: `1,110,016` bayt
- SHA-256: `BD239C498BF61A3E192E2664027AF40FC83A82ED506152D0D95F4731776CC16A`
- Integrity: `ok`
- Foreign key ihlali: `0`
- Alembic: `0007_numeric_constraints`

Yedek `.local-notes/` altında olduğu için Git'e eklenmez.

## 7. TEKLİFOS geçiş sınırı

| Alan | Karar |
| --- | --- |
| Auth, hesap, işletme, üyelik ve roller | Koru |
| Tenant izolasyonu | Yeni tablolarda zorunlu kullan |
| Audit ve idempotency | Yeni mutasyonlara genişlet |
| Güvenli görsel depolama | Generic altyapı olarak koru |
| CV `contract_version=1.0` | Sözleşmeyi koru |
| Expo oturumu, HTTP client ve ortak UI | Koru |
| Mevcut kampanya çalışma alanı | Aşama 2'de TEKLİFOS servis çalışma alanıyla değiştir |
| Legacy Product/Campaign | Migration kararına göre dönüştür veya resmi menüden gizle |
| TEKLİFOS domain/API/UI | Aşama 1-6 içinde eklemeli geliştir |

## 8. Değişiklik kapsamı

Bu Aşama 0 düzeltmesinde yalnız şu tracked dosyalar değişti:

- `ekip-calismalari/eren/app/client/package.json`
- `ekip-calismalari/eren/app/client/package-lock.json`
- `ekip-calismalari/ethem/computer-vision/pyproject.toml`

Plan ve raporlar `ekip-calismalari/eren/planlar/` altında yeni dosyalardır. Uygulama/domain kaynak kodu değiştirilmedi. Commit veya push yapılmadı.

## 9. Karar

Tüm yerel Aşama 0 kapıları yeşildir. Sonuç **GO** olarak güncellenmiştir. Aşama 1 ancak kullanıcı onayıyla başlatılmalıdır.
