# TEKLİFOS AI Geçiş Ana Planı

Tarih: 4 Ağustos 2026

Durum: Planlandı, uygulama başlamadı

Sonraki izin kapısı: **Aşama 0**

Kalıcı ürün gereksinimi: `2026-08-04-teklifos-ai-mvp-gereksinim-sozlesmesi.md`

## 1. Amaç

Bu plan, çalışan EsnafOS AI altyapısını bir haftada sunulabilir ve uçtan uca çalışan **TEKLİFOS AI MVP** ürününe dönüştürmek için hazırlanmıştır.

Başarı tanımı şudur:

1. Servis çalışanı giriş yapar.
2. Müşteri ve cihaz talebi oluşturur.
3. Cihaz fotoğrafını yükler.
4. Sistem fotoğraf kalitesini değerlendirir.
5. Hizmet kataloğundan tahmini fiyat ve süre üretir.
6. Aciliyet ve güvenlik riskini açıklar.
7. Düzenlenebilir teklif mesajı oluşturur.
8. Çakışmayan üç randevu seçeneği önerir.
9. Onaylanan talep iş emrine dönüşür.
10. İş emri `IN_PROGRESS` ve ardından `COMPLETED` yapılır.
11. Gerçek fiyat ve süre kaydedilir.
12. Dashboard güncel iş ve gelir bilgisini gösterir.

Bu akış web ve mobil görünümde aynı backend/veritabanı üzerinden çalışmadan MVP tamamlanmış sayılmaz.

## 2. Değişmez mimari kararlar

Bu kararlar kullanıcı ayrıca değiştirmedikçe bütün aşamalarda geçerlidir:

1. Proje sıfırdan yazılmayacak; çalışan altyapı yeniden kullanılacak.
2. `Product` ve `Campaign` tabloları servis talebine veya teklife dönüştürülmeyecek.
3. Yeni alan modeli eklemeli Alembic migrasyonları ve yeni modüllerle kurulacak.
4. Eski kampanya verisi ve kodu, yeni uçtan uca demo doğrulanana kadar silinmeyecek.
5. Kullanıcıya görünen marka **TEKLİFOS AI** olacak; son haftada repository ve `esnafos_backend` gibi iç paket adları topluca değiştirilmeyecek.
6. Mevcut JWT, parola, e-posta doğrulama, işletme havuzu, ekip rolleri, audit, idempotency, görsel güvenliği, Expo oturumu ve UI primitive'leri korunacak.
7. Mevcut `admin`, `editor`, `viewer` değerleri veritabanında korunacak; arayüzde sırasıyla `Yönetici`, `Servis çalışanı`, `Görüntüleyici` yazacak.
8. Her tenant verisi `business_id` ile sınırlandırılacak. Başka işletmenin kaydı 403/404 ile erişilemez olacak.
9. Otomatik tahmin ile kullanıcının düzenlediği/onayladığı teklif ayrı kaydedilecek. Yeniden analiz kullanıcı kararını ezmeyecek.
10. Para `Decimal/Numeric`, zaman UTC ve timezone-aware saklanacak; arayüz `Europe/Istanbul` gösterecek.
11. Kesin teşhis ve kesin fiyat iddiası kullanılmayacak. Sonuçlar `ön değerlendirme` ve `tahmin` olarak gösterilecek.
12. Yeni özellik yalnızca o aşama için açık kullanıcı onayı geldiyse geliştirilecek.
13. Yeni production bağımlılığı, veri kaybı riski veya plan dışı mimari karar çıkarsa model durup ayrıca izin isteyecek.
14. Model commit veya push yapmayacak; bunlar kullanıcıya ait kalacak.

## 3. Mevcut yapıdan yararlanma haritası

| Mevcut EsnafOS parçası | Karar | TEKLİFOS karşılığı |
| --- | --- | --- |
| `UserAccount`, `Business`, `BusinessMembership` | Koru | Hesap, işletme izolasyonu ve ekip |
| Auth, JWT, doğrulama, abuse/security kontrolleri | Koru | Giriş, kayıt ve güvenli oturum |
| `ActivityLog`, audit ve idempotency | Koru/genişlet | Talep, teklif, randevu ve durum hareketleri |
| `workspace_transactions.py` | Koru/genişlet | Randevu çakışmasının atomik kontrolü |
| `image_storage.py` ve cleanup outbox | Ortaklaştır | Servis talebi fotoğrafları |
| Güvenli analiz sağlayıcı istemcisi | Koru | CV servisine kontrollü istek |
| Ethem CV servisindeki netlik/ışık/kalite | Genişlet | Fotoğraf yeterliliği ve çözünürlük skoru |
| Expo Router, `SessionContext`, HTTP client | Koru | TEKLİFOS oturum ve API temeli |
| Kamera/galeri ve görsel doğrulama deseni | Alana uyarla | Talep fotoğrafı seçme/yükleme |
| Ortak Button/Card/Field/Notice/PageShell bileşenleri | Koru | Yeni responsive ekranlar |
| Workspace shell ve işletme seçici | Alana uyarla | TEKLİFOS ana navigasyonu |
| `Product` / `Campaign` / kupon / kampanya motoru | Yeniden kullanma | Final doğrulamasına kadar legacy olarak tut |

## 4. Hedef kod yerleşimi

Yeni backend alanı mevcut paketin yanında, sorumlulukları bölünmüş biçimde açılmalıdır:

```text
backend/src/esnafos_backend/teklifos/
  enums.py
  models.py
  errors.py
  schemas/
    customers.py
    service_requests.py
    catalog.py
    workflow.py
    dashboard.py
  repositories/
    customers.py
    service_requests.py
    catalog.py
    workflow.py
  services/
    tracking.py
    status_transitions.py
    image_assessment.py
    pricing.py
    duration.py
    urgency.py
    quotation.py
    scheduling.py
  routers/
    customers.py
    service_requests.py
    catalog.py
    quotations.py
    appointments.py
    work_orders.py
    dashboard.py
```

Yeni frontend alanı eski kampanya çalışma alanının içine eklenmemelidir:

```text
app/client/src/features/service/
  service-workspace.tsx
  service-navigation.tsx
  dashboard/
  customers/
  requests/
  analysis/
  quotations/
  appointments/
  work-orders/
  catalog/
```

API ve tipler iş alanına göre küçük dosyalara ayrılmalıdır. Bir dosya büyüdüğünde yalnızca sorumluluk sınırı açıksa bölünmelidir; sırf katman sayısını artırmak için wrapper oluşturulmamalıdır.

## 5. Yeni veri modeli

Mevcut kullanıcı ve üyelik modeli korunur. Şu yeni tenant-bound tablolar eklenir:

- `customers`
- `service_requests`
- `request_images`
- `image_assessments`
- `service_catalog_items`
- `estimations`
- `quotations`
- `appointments`
- `work_orders`
- `status_history`
- gerekli mutation'lar için sınırlı `idempotency_records`

`businesses` tablosuna telefon, e-posta, adres, çalışma başlangıç/bitiş saati ve varsayılan slot süresi eklenir.

Veri bütünlüğü kuralları:

- `minimum_price <= maximum_price`
- `minimum_duration_minutes <= maximum_duration_minutes`
- fiyatlar negatif olamaz
- randevu bitişi başlangıçtan sonra olmalıdır
- `tracking_code` işletme içinde benzersiz olmalıdır
- `quotation_number` işletme içinde benzersiz olmalıdır
- alt kayıtların işletmesi üst kayıtla tutarlı olmalıdır
- silme davranışları açıkça tanımlanmalı; müşteri silme geçmiş iş kayıtlarını sessizce silmemelidir
- telefon/e-posta gibi kişisel veriler audit ayrıntısına veya düz loglara yazılmamalıdır

Migrasyonlar küçük ve geri alınabilir tutulur:

1. `0008_teklifos_core`: işletme alanları, müşteri, talep ve katalog
2. `0009_teklifos_images`: talep görselleri ve fotoğraf değerlendirmeleri
3. `0010_teklifos_quote`: otomatik tahminler ve kullanıcı teklifleri
4. `0011_teklifos_workflow`: randevu, iş emri, durum geçmişi ve gerekli indeksler

Revision kimlikleri 32 karakterden kısa olmalıdır. Mevcut tablolar silinmez veya yeniden adlandırılmaz.

## 6. Durum makinesi

Ana akış:

```text
NEW
  -> ANALYZED
  -> QUOTATION_CREATED
  -> WAITING_CUSTOMER_APPROVAL
  -> APPROVED
  -> APPOINTMENT_SCHEDULED
  -> IN_PROGRESS
  -> WAITING_FOR_PART
  -> IN_PROGRESS
  -> COMPLETED
```

`REJECTED` ve `CANCELLED` izin verilen aşamalardan terminal duruma geçebilir. İzin verilen bütün geçişler merkezi bir tablo/serviste tanımlanır. Route veya frontend kendi başına yeni geçiş kuralı üretemez. Her başarılı geçiş aynı transaction içinde `status_history` kaydı oluşturur. `NEW -> COMPLETED` reddedilir.

## 7. API sınırı

Mevcut `/api/v1` prefix'i korunur. TEKLİFOS MVP endpoint grupları:

- `/api/v1/customers`
- `/api/v1/service-requests`
- `/api/v1/service-requests/{request_id}/images`
- `/api/v1/service-requests/{request_id}/analyze`
- `/api/v1/service-requests/{request_id}/quotations`
- `/api/v1/quotations/{quotation_id}`
- `/api/v1/appointments` ve `/api/v1/appointments/suggestions`
- `/api/v1/work-orders`
- `/api/v1/service-catalog`
- `/api/v1/dashboard/*`

Mevcut auth uçları ve `/api/v1/account/me` korunur; sürümsüz `/auth/me` alias'ı eklenmez. Yeni TEKLİFOS route'larındaki hatalar tek yapıda döner:

```json
{
  "error": {
    "code": "STABLE_MACHINE_CODE",
    "message": "Kullanıcının anlayacağı Türkçe mesaj",
    "details": {}
  }
}
```

Randevu çakışması ve geçersiz durum geçişi `409` olmalıdır. Form doğrulama, yetki, bulunamayan kayıt ve dış servis hataları birbirinden ayrılmalıdır. Legacy endpointlerin mevcut hata sözleşmesi global handler ile değiştirilmez.

## 8. MVP kapsam kilidi

### Bu hafta mutlaka tamamlanacaklar

- Giriş ve işletme izolasyonu
- Dashboard
- Müşteri ve servis talebi
- Fotoğraf yükleme ve kalıcı görüntüleme
- Gerçek temel fotoğraf kalite ölçümü
- Katalog tabanlı fiyat ve süre tahmini
- Aciliyet ve güvenlik kuralları
- Düzenlenebilir/kopyalanabilir teklif
- Üç çakışmasız randevu önerisi ve randevu kaydı
- İş emri, durum geçmişi, gerçek fiyat ve süre
- Takip kodu
- Seed/demo verileri
- Responsive web ve mobil arayüz
- Migrasyon, test, README ve demo senaryosu

### Bu hafta kesinlikle yapılmayacaklar

- Gerçek ML eğitimi veya nesne tespiti
- Kesin arıza teşhisi
- LLM zorunluluğu
- Ödeme/abonelik entegrasyonu
- WhatsApp, SMS veya push gönderimi
- Müşteri uygulaması veya müşteri portalı
- Çok şube, marketplace, harita/saha takibi
- Gelişmiş stok, muhasebe veya e-fatura
- Genetik algoritma
- App Store/Play Store yayını
- Repository veya iç paket adlarının toplu değişimi
- Mevcut test çatısının topluca başka framework'e geçirilmesi
- Legacy kampanya tablolarının erken silinmesi
- Çekirdek tamamlanmadan herkese açık takip sayfası

## 9. Onay kapılı uygulama aşamaları

### Aşama 0 — Başlangıç kanıtı ve kapsam kilidi (2–3 saat)

Amaç: Kod değiştirmeden güvenli başlangıç durumunu kaydetmek.

Yapılacaklar:

- Git durumu, aktif talimatlar, gerçek runtime ve test komutları belirlenir.
- Backend, optimizasyon, CV, entegrasyon ve frontend başlangıç kontrolleri çalıştırılır.
- Yerel veritabanının migrasyon sürümü ve boş `_alembic_tmp_*` kalıntıları incelenir.
- Mevcut veritabanının güvenli geliştirme yedeği alınır ve yedek kopyanın açılabildiği doğrulanır.
- Endpoint, tablo, ekran ve test izlenebilirlik listesi kesinleştirilir.
- Sonuç `Aşama 0 Başlangıç Raporu` olarak yazılır.

GO:

- Çalışma ağacı ve kullanıcı değişiklikleri biliniyor.
- Başlangıç test sonuçları gerçek çıktılarla kayıtlı.
- Veri kaybetmeyen eklemeli migrasyon yaklaşımı uygulanabilir.

STOP:

- Kullanıcı değişikliğiyle plan dosyaları çakışıyor.
- Veritabanı/yedek doğrulanamıyor.
- Başlangıç kırıkları kök nedeni belirlenemeden yeni kod gerektiriyor.

Bitince yalnız Aşama 1 için izin istenir.

### Aşama 1 — Domain temeli, migrasyon ve müşteri/talep API'si (1. gün)

Amaç: TEKLİFOS'un güvenli ve tenant-aware veri temelini kurmak.

Yapılacaklar:

- `0008_teklifos_core` migrasyonu ve çekirdek modeller eklenir.
- İşletme iletişim/çalışma alanları eklenir.
- Müşteri, servis talebi, takip kodu ve katalog modeli oluşturulur.
- Müşteri/talep schema, repository, service ve router'ları eklenir; katalog CRUD/UI Aşama 4'e bırakılır.
- Arıza/güvenlik girdileri gereksinim sözleşmesindeki kesin isim ve tiplerle ilk migrasyonda yer alır.
- Admin yazma; editor gerekli operasyon; viewer salt okuma yetkisi netleştirilir.
- Tekrarlı oluşturma için idempotency uygulanır.
- Bu aşamada demo parola veya kapsamlı seed eklenmez.

Kabul kapısı:

- Geliştirme DB kopyasında yalnız `0007 -> head` ileri geçişi eski veriyi korur.
- Downgrade/upgrade yalnız veri atılabilir geçici test DB'sinde geçer; gerçek geliştirme DB'si downgrade edilmez.
- Bir işletme başka işletmenin müşterisini/talebini göremez; katalog tenant kısıtı model testinde doğrulanır.
- Zorunlu alan, telefon ve en az 10 karakter açıklama doğrulanır.
- Aynı idempotency anahtarı çift talep üretmez.
- Mevcut testler kırılmaz; yeni API testleri geçer.

Bitince yalnız Aşama 2 için izin istenir.

### Aşama 2 — TEKLİFOS shell, dashboard temeli ve yeni talep formu (2. gün)

Amaç: Kullanıcının girişten gerçek bir servis talebi kaydına ulaşmasını sağlamak.

Yapılacaklar:

- Kullanıcıya görünen marka ve auth metinleri TEKLİFOS AI yapılır.
- FastAPI uygulama başlığı/açıklaması TEKLİFOS AI yapılır; legacy endpoint yolları ve response sözleşmeleri değiştirilmez.
- Yeni `features/service` alanı ve `ServiceWorkspace` oluşturulur.
- Menü: Dashboard, Yeni Talep, İş Emirleri, Randevular, Hizmet Kataloğu, Ekip, Ayarlar.
- Üç adımlı form kurulur: müşteri/cihaz, arıza/güvenlik, tercih/kontrol.
- Fotoğraf kontrolü Aşama 3'te aynı akışa eklenecektir; bu aşamada çalışmayan veya disabled fotoğraf düğmesi gösterilmez.
- Dashboard yalnız gerçek API verisi veya açık EmptyState gösterir; sahte metrik göstermez.
- Mevcut auth, işletme seçici ve ekip davranışları korunur.
- Legacy kampanya kodu silinmeden resmi menüden çıkarılır.

Kabul kapısı:

- Kayıt, giriş, çıkış ve işletme değiştirme çalışır.
- `Ahmet Yılmaz / iPhone 11 / ekran kırığı` talebi web ve mobil görünümden oluşturulur.
- Form gönderiminde loading, hata ve başarı durumu vardır; çift tıklama çift kayıt oluşturmaz.
- Resmî TEKLİFOS authenticated workspace, auth ekranları ve demo akışında kampanya/kupon/stok veya sunuma özel metin kalmaz; doğrudan erişilebilen legacy özellikler bu aşamada dönüştürülmez.
- Lint, type-check, frontend test ve web build geçer.

Bitince yalnız Aşama 3 için izin istenir.

### Aşama 3 — Güvenli fotoğraf ve CV kalite değerlendirmesi (3. gün)

Amaç: Talep fotoğrafını güvenli biçimde saklayıp gerçek kalite ölçümleri üretmek.

Yapılacaklar:

- `RequestImage` ve `ImageAssessment`, tamamlanmış ayrı `0009_teklifos_images` migrasyonuyla eklenir.
- Mevcut depolama/metadata temizleme/güvenli yol kontrolleri generic wrapper ile yeniden kullanılır.
- JPEG, PNG, WEBP; dosya boyutu; bozuk dosya; en az 640x480 kontrolleri uygulanır.
- Mevcut CV `contract_version=1.0` netlik ve aydınlık ölçümleri için aynen korunur.
- Çözünürlük skoru, doğrulanmış width/height metadata'sından TEKLİFOS backend'inde hesaplanır; legacy CV sözleşmesine alan eklenmez.
- Hasar görünürlüğü kesin tespit olarak sunulmaz; kullanıcı işareti ve fotoğraf yeterliliğiyle açıklanır.
- Kamera, galeri, ön izleme, kaldırma ve tekrar yükleme akışı bağlanır.
- Sağlayıcı kesintisi sahte skor üretmez; tekrar deneme veya manuel inceleme sunar.
- Merkezi durum servisi Aşama 5'te kurulacağı için bu aşamada request status route içinde doğrudan değiştirilmez.

Kabul kapısı:

- Fotoğraf yüklenir, yenilemeden sonra görünür ve başka işletmeden erişilemez.
- Küçük, bulanık, karanlık, bozuk, aşırı büyük veya yanlış MIME dosyaları beklenen biçimde ele alınır.
- Yeterli fotoğraf için 0–100 kalite bileşenleri kalıcı kaydedilir.
- Telefon/kamera ve galeri akışı en az bir gerçek cihazda manuel doğrulanır veya doğrulanamadığı açıkça raporlanır.
- CV, backend ve frontend ilgili testleri geçer.

Bitince yalnız Aşama 4 için izin istenir.

### Aşama 4 — Kural tabanlı analiz, fiyat, süre ve teklif (4. gün)

Amaç: Kullanıcıya açıklanabilir ön değerlendirme ve düzenlenebilir teklif üretmek.

Yapılacaklar:

- `Estimation` ve `Quotation`, ayrı `0010_teklifos_quote` migrasyonuyla eklenir.
- Hizmet kataloğu CRUD API'si, admin ekranı ve seed kayıtları bu aşamada tamamlanır.
- Fiyat eşleşmesi: model+arıza, marka+arıza, cihaz türü+arıza, yalnız arıza.
- Eşleşme yoksa fiyat uydurulmaz; manuel inceleme işaretlenir.
- Süre, aciliyet, güvenlik, zorluk ve güven skoru ayrı servislerde hesaplanır.
- Aşama 1/2'de tanımlanan `battery_swelling`, `overheating`, `burning_smell` ve `electrical_hazard` girdileri için açık güvenlik uyarısı verilir.
- Sıvı temasında kesin fiyat verilmez.
- Teklif şablonu fiyatsız, yetersiz fotoğraflı, riskli ve randevusuz durumlara uyarlanır.
- Kullanıcı teklif metnini/fiyatını/süresini düzenler; otomatik tahmin immutable kalır.
- Web/native panoya kopyalama gerçek cihaz API'siyle çalışır.
- Aşama 4 onayı, yalnız kurulu Expo SDK ile resmî olarak uyumlu `expo-clipboard` paketinin `npx expo install expo-clipboard` ile eklenmesine de izin verir; başka production dependency ayrıca onay ister.
- Merkezi durum servisi Aşama 5'te kurulacağı için bu aşamada request status route içinde doğrudan değiştirilmez.

Kabul kapısı:

- Normal ekran değişimi fiyat, süre ve açıklama üretir.
- Katalogsuz cihaz otomatik fiyat üretmez.
- Batarya şişmesi yüksek güvenlik riski verir.
- Bulanık fotoğraf yeni fotoğraf ister.
- Teklif mesajı doğru alanlarla üretilir; fiyat yokken fiyat cümlesi yoktur.
- Kullanıcı düzenlemesi yeniden analizde ezilmez.
- Aynı analiz isteği idempotent çalışır.

Bitince yalnız Aşama 5 için izin istenir.

### Aşama 5 — Çakışmasız randevu, iş emri ve durum geçmişi (5. gün)

Amaç: Tekliften operasyonel iş takibine geçmek.

Yapılacaklar:

- `0011_teklifos_workflow` ile randevu, iş emri ve durum geçmişi eklenir.
- Çalışma saatleri, tahmini süre, aktif admin/editor üyelerin mevcut randevuları ve müşteri tercihine göre ilk üç slot üretilir; ayrı vardiya/izin modeli eklenmez.
- Randevu yaratılırken backend transaction içinde yeniden çakışma kontrolü yapar.
- Çakışmada `409` ve güncel alternatifler döner.
- `PATCH /api/v1/service-requests/{request_id}/status` endpoint'i ve merkezi durum geçiş servisi bu aşamada oluşturulur; analiz ve teklif servisleri de durum değişikliklerini bu servis üzerinden yapacak biçimde bağlanır.
- Teklif ekranındaki `Müşteri onayladı` ve `Müşteri reddetti` aksiyonları admin/editor tarafından kullanılır; yeni status endpoint'i `APPROVED`/`REJECTED` kaydeder.
- Onaylı talep randevu/iş emri akışına bağlanır.
- İş emri liste/detay, atanmış teknisyen, not, gerçekleşen fiyat ve süre bağlanır.
- Merkezi durum makinesi ve geçmiş kaydı uygulanır.

Kabul kapısı:

- Aynı teknisyen için kesişen iki randevu oluşmaz.
- En uygun üç slot, çalışma saatleri ve Europe/Istanbul gösterimi doğrudur.
- `NEW -> COMPLETED` reddedilir.
- Normal akış ve `WAITING_FOR_PART` dönüşü çalışır.
- Her durum değişikliği kaybolmadan geçmişte görünür.
- Yenileme sonrası randevu ve iş emri backend'den geri gelir.

Bitince yalnız Aşama 6 için izin istenir.

### Aşama 6 — Dashboard, seed ve uçtan uca demo (6. gün)

Amaç: Bütün zorunlu parçaları tek, resmî ve kesintisiz ürün akışında birleştirmek.

Yapılacaklar:

- Dashboard gerçek sayılar, son talepler, yaklaşan randevular ve gerçekleşen gelirle bağlanır.
- Seed: Demo Teknik Servis, güvenli env tabanlı doğrulanmış admin ve hizmet kataloğu.
- Üç demo senaryosu hazırlanır: normal iPhone 11, batarya şişmesi, katalogsuz cihaz.
- Ana demo girişten tamamlanan iş ve güncellenen dashboard'a kadar çalıştırılır.
- Web masaüstü ve mobil görünümde loading/error/empty durumları düzeltilir.
- Eski metin temizliği yalnız resmî TEKLİFOS authenticated workspace'i, auth ekranları ve demo akışı için tamamlanır; doğrudan erişilebilen legacy özellikler bu hafta dönüştürülmez.
- Legacy backend route'ları, OpenAPI şeması ve sözleşmeleri bu aşamada değiştirilmez; yalnız frontend resmi menüsünde gösterilmez.

Kabul kapısı:

- Beş dakikadan kısa golden path iki kez arka arkaya geçer.
- Telefon ve bilgisayar aynı kayıtları gösterir.
- Tamamlanan iş dashboard sayılarını ve geliri günceller.
- Batarya ve katalogsuz edge-case kayıtları hızla gösterilebilir.
- Tarayıcı konsolunda ve backend loglarında açıklanmamış hata yoktur.

Bitince yalnız Aşama 7 için izin istenir.

### Aşama 7 — Özellik dondurma, sertleştirme ve teslim (7. gün)

Amaç: Yeni özellik eklemeden MVP'yi doğrulamak ve teslim edilebilir hâle getirmek.

Yapılacaklar:

- Bütün backend, optimizasyon, CV, entegrasyon ve frontend kontrolleri çalıştırılır.
- PostgreSQL migration/check ve mümkünse Android/iOS build doğrulanır.
- Tenant izolasyonu, rol yetkisi, upload güvenliği, PII log maskelemesi ve secret taraması incelenir.
- Sekiz temel senaryo otomatik ve/veya açık manuel kanıtla doğrulanır.
- README, mimari, API, env örneği, kurulum, demo ve bilinen sınırlamalar güncellenir.
- Temiz kurulum denenir; sunum ekran görüntüleri ve kısa demo akışı hazırlanır.
- Legacy kod ancak Aşama 7 sonrasında ayrı kullanıcı onayıyla ele alınır; bu aşamada silinmez, unmount edilmez veya OpenAPI'den gizlenmez.

Kabul kapısı:

- Kritik testlerin tümü yeşildir veya ortam nedeniyle çalışmayan kontrol açıkça yazılıdır.
- Ana demo iki kez art arda başarılıdır.
- README üzerinden kurulum yapılabilir.
- Secret, demo parolası, kişisel veri, debug kodu veya geçici dosya repoda yoktur.
- Aşağıdaki 20 kabul kriterinin her biri için gerçek kanıt vardır.

## 10. Yedi günlük takvim

| Gün | Ana çıktı | İzin kapısı |
| --- | --- | --- |
| Başlangıç sabahı | Aşama 0 baseline/yedek/izlenebilirlik | Aşama 1 izni |
| 1 | Domain + core migration + müşteri/talep API | Aşama 2 izni |
| 2 | TEKLİFOS shell + talep formu | Aşama 3 izni |
| 3 | Fotoğraf + CV kalite | Aşama 4 izni |
| 4 | Tahmin + teklif | Aşama 5 izni |
| 5 | Randevu + iş emri | Aşama 6 izni |
| 6 | Dashboard + seed + uçtan uca demo | Aşama 7 izni |
| 7 | Özellik dondurma + tam doğrulama + teslim | Final kabul |

Bir aşama kapısı geçmezse takvim adına sonraki aşamaya atlanmaz. Önce o aşama düzeltilir veya kullanıcıyla kapsam azaltılır.

## 11. MVP kabul izlenebilirliği

| # | Kabul kriteri | Ana aşama | Beklenen kanıt |
| --- | --- | --- | --- |
| 1 | Kullanıcı giriş yapabiliyor | 0, 2 | Auth testi + manuel giriş |
| 2 | Müşteri oluşturabiliyor | 1, 2 | API testi + ekran kaydı |
| 3 | Müşteriye talep ekleyebiliyor | 1, 2 | Tenant/API testi + ekran |
| 4 | Fotoğraf yükleyebiliyor | 3 | Upload testi + gerçek cihaz |
| 5 | Kalite skoru üretiliyor | 3 | CV birim testi + kalıcı sonuç |
| 6 | Katalogdan fiyat aralığı bulunuyor | 4 | Eşleşme/fallback testleri |
| 7 | Süre tahmini üretiliyor | 4 | Katalog/rule testleri |
| 8 | Aciliyet ve güvenlik gösteriliyor | 4 | Batarya/normal senaryoları |
| 9 | Teklif mesajı oluşuyor | 4 | Şablon testleri |
| 10 | Mesaj düzenlenip kopyalanıyor | 4 | State testi + web/native manuel |
| 11 | Çakışmasız saat öneriliyor | 5 | Slot/overlap testleri |
| 12 | Randevu oluşturuluyor | 5 | API + UI kalıcılık testi |
| 13 | Talep iş emrine dönüşüyor | 5 | Workflow entegrasyon testi |
| 14 | İş durumu güncelleniyor | 5 | State machine/history testi |
| 15 | Dashboard güncel sayıları gösteriyor | 6 | API hesap + UI karşılaştırma |
| 16 | Demo baştan sona tamamlanıyor | 6, 7 | İki ardışık golden-path koşusu |
| 17 | Hatalı formlar açık gösteriliyor | 2–5 | Negatif API/UI testleri |
| 18 | Backend testleri geçiyor | Her aşama, 7 | CI ile aynı komut çıktısı |
| 19 | Mobil ekran kullanılabiliyor | 2–7 | Telefon veya hedef viewport kontrolü |
| 20 | README ile kuruluyor | 7 | Temiz kurulum provası |

## 12. Sekiz zorunlu davranış testi

1. iPhone 11 ekran kırığı: fiyat, süre ve randevu önerisi oluşur.
2. Bulanık fotoğraf: yeni fotoğraf istenir.
3. Katalogsuz cihaz: fiyat uydurulmaz, manuel inceleme istenir.
4. Batarya şişmesi: yüksek güvenlik riski ve kullanım uyarısı gösterilir.
5. Aynı teknisyen/saat: `409` ve alternatif saatler döner.
6. `NEW -> COMPLETED`: reddedilir.
7. Fiyatlı teklif: bütün uygun alanları yerleştirir.
8. Fiyatsız teklif: kesin fiyat cümlesi içermez.

## 13. Her aşamada zorunlu çalışma protokolü

1. Önce Git durumu, aktif `AGENTS.md`, bu plan ve ilgili mevcut kod okunur.
2. Yalnızca açıkça onaylanan aşamanın dosyaları değiştirilir.
3. Mevcut kullanıcı değişiklikleri silinmez, stash edilmez veya topluca formatlanmaz.
4. En küçük ilgili test önce çalıştırılır; ortak alan değiştiyse regresyon kapsamı genişletilir.
5. Başarısız test incelenmeden aynı komut tekrar tekrar çalıştırılmaz.
6. Test silinmez, gevşetilmez, skip edilmez; mock veya bypass ile sahte başarı üretilmez.
7. Her aşama sonunda `git diff --check` ve `git status --short` incelenir.
8. Model değişiklikleri, testleri, çalıştırılamayan kontrolleri ve riskleri raporlar.
9. Model commit/push yapmaz.
10. Sonraki aşamanın kapsamını yalnız özetler, uygulamaz ve kullanıcıdan izin ister.
11. Her aşamanın gerçek sonucu `planlar/teklifos-uygulama-raporlari/asama-N-sonuc.md` dosyasına yazılır; sonraki oturum bu raporu okumadan başlamaz.
12. Ana plan ve gereksinim sözleşmesi kullanıcı açıkça revizyon istemedikçe uygulama sırasında değiştirilmez.

## 14. Demo veri ve gösterim planı

Ana canlı senaryo:

- İşletme: Demo Teknik Servis
- Müşteri: Ahmet Yılmaz
- Cihaz: Apple iPhone 11
- Arıza: Ekran kırığı
- Beklenen tahmin: katalog seed değerine bağlı fiyat aralığı ve 45–60 dakika
- Beklenen risk: düşük güvenlik, orta aciliyet
- Sonuç: teklif, randevu, iş emri, 1.450 TL gerçek fiyat, 55 dakika gerçek süre

Batarya şişmesi ve katalog bulunamayan cihaz, canlı demoda zaman kaybetmemek için ayrıca seed edilen edge-case kayıtları olmalıdır. Demo parolası repoya yazılmaz; environment variable üzerinden sağlanır.

## 15. Plan değiştirme kuralı

Bu dosya uygulamanın tek ana çizgisidir. High model planla çelişen bir gereksinim, yeni dependency, veri kaybı veya kapsam büyümesi görürse:

1. kodu o noktada durdurur,
2. çelişkiyi ve en küçük seçenekleri açıklar,
3. kullanıcıdan açık karar ister,
4. karar gelmeden sonraki aşamaya geçmez.
