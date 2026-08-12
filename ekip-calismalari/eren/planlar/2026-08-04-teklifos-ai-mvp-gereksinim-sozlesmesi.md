# TEKLİFOS AI MVP Gereksinim Sözleşmesi

Tarih: 4 Ağustos 2026

Kaynak: Kullanıcının sağladığı `TEKLİFOS AI — Küçük Teknik Servisler İçin Yapay Zekâ Destekli Teklif, Randevu ve İş Planlama Uygulaması` metninin repository içindeki kalıcı, uygulanabilir özeti.

Bu dosya ürün davranışının kaynak sözleşmesidir. Uygulama sırasında öncelik sırası:

1. Kullanıcının en son açık talimatı
2. Bu gereksinim sözleşmesi
3. `2026-08-04-teklifos-ai-gecis-ana-plani.md`
4. Repository'nin mevcut mimari ve kod stili

Çelişki görülürse model varsayım yapıp kapsamı büyütmez; durur ve kullanıcıdan karar ister.

## 1. Ürün ve hedef kullanıcı

TEKLİFOS AI, küçük telefon/bilgisayar teknik servislerinin müşteri talebini almasını, cihaz fotoğrafını ön değerlendirmesini, katalog tabanlı fiyat/süre tahmini hazırlamasını, teklif ve randevu oluşturmasını ve işi tamamlanana kadar takip etmesini sağlayan işletme içi web/mobil uygulamadır.

MVP işletme yöneticisi ve servis çalışanı içindir. Son müşteri uygulamaya giriş yapmaz. İlk demo tek işletme ve tek doğrulanmış yönetici hesabıyla çalışabilir; mevcut çoklu işletme/üyelik altyapısı korunur.

## 2. Roller ve yetkiler

Mevcut rol değerleri korunur:

| Saklanan rol | Arayüz etiketi | MVP yetkisi |
| --- | --- | --- |
| `admin` | Yönetici | İşletme ayarı, katalog yazma, bütün talepler/randevular/iş emirleri, analiz ve teklif düzenleme |
| `editor` | Servis çalışanı | Müşteri/talep/fotoğraf/teklif oluşturma, kendi işlerini görme, izin verilen iş durumlarını güncelleme |
| `viewer` | Görüntüleyici | Salt okuma; mutasyon yapamaz |

Her sorgu ve mutasyon etkin `business_id` kapsamında çalışır.

## 3. Resmî navigasyon ve ekranlar

Ana menü:

1. Dashboard
2. Yeni Talep
3. İş Emirleri
4. Randevular
5. Hizmet Kataloğu
6. Ekip
7. Ayarlar

Analiz ve teklif, ayrı ana menü maddesi değil seçili talebin doğal adımlarıdır.

### 3.1 Giriş

- E-posta
- Şifre
- Giriş yap
- Mevcut kayıt, doğrulama ve parola kurtarma davranışları korunur

### 3.2 Dashboard

- Bugünkü toplam randevu
- Bekleyen talepler
- Teklif gönderilen talepler
- Devam eden işler
- Tamamlanan işler
- Bugünün gerçekleşen geliri; gerçekleşen değer yoksa açık biçimde tahmini gelir
- Son eklenen müşteri talepleri
- Yaklaşan randevular
- Birincil `Yeni Talep Oluştur` aksiyonu

Gerçek veri yoksa sahte sayı yerine açıklayıcı boş durum gösterilir.

### 3.3 Yeni müşteri talebi

Müşteri alanları:

- `full_name`: zorunlu
- `phone`: zorunlu
- `email`: isteğe bağlı
- `notes`: isteğe bağlı

Cihaz alanları:

- `device_type`: zorunlu (`SMARTPHONE`, `LAPTOP` ve kontrollü genişletilebilir değerler)
- `brand`
- `model`
- `serial_number`: isteğe bağlı

Arıza ve güvenlik alanları:

- `fault_category`: zorunlu
- `customer_description`: en az 10 karakter
- `device_operational`: boolean
- `touchscreen_operational`: nullable boolean
- `charging_operational`: nullable boolean
- `data_loss_risk`: boolean
- `liquid_contact`: boolean
- `battery_swelling`: boolean
- `overheating`: boolean
- `burning_smell`: boolean
- `electrical_hazard`: boolean; kıvılcım/elektrik riski beyanını kapsar
- `damage_visible_by_user`: nullable boolean

Randevu tercihi:

- `preferred_date`: isteğe bağlı
- `preferred_time`: isteğe bağlı
- `urgent_requested`: boolean

Fotoğraf:

- Galeriden seç
- Kamera ile çek
- Ön izleme
- Kaldır
- Tekrar yükle

Fotoğraf önerilir fakat talep kaydı için zorunlu değildir. Fotoğraf yoksa/yetersizse analiz açıkça manuel inceleme ister.

Form birkaç görünür adıma ayrılır. Gönderim sırasında loading gösterilir; hata alanla ilişkilendirilir ve çift gönderim çift kayıt üretmez.

### 3.4 Analiz ve ön değerlendirme

Gösterilecekler:

- Fotoğraf kalite, netlik, aydınlık ve çözünürlük skorları
- Hasar görünürlüğü: `LOW`, `MEDIUM`, `HIGH` veya `UNKNOWN`
- Fotoğraf yeterli/yetersiz
- Tahmini fiyat aralığı veya manuel inceleme
- Tahmini süre aralığı veya manuel inceleme
- Aciliyet, güvenlik riski, zorluk, güven skoru
- Sistem açıklaması ve uyarılar
- `Sonuçları düzenle`, `Teklif oluştur`, `Talebi kaydet` aksiyonları

Sonuç kesin teşhis değildir. `Tahmini`, `ön değerlendirme` ve `teknisyen onayı gerekir` ifadeleri görünür olmalıdır.

### 3.5 Teklif

- Hizmet başlığı
- Tahmini fiyat alt/üst sınırı
- Tahmini süre veya süre aralığı
- Geçerlilik tarihi
- Açıklama
- Garanti bilgisi
- Müşteri mesajı
- Randevu önerisi

Kullanıcı bütün teklif alanlarını değiştirebilir. Aksiyonlar:

- Teklif mesajını kopyala
- Teklifi kaydet
- `Müşteri onayladı`
- `Müşteri reddetti`
- Randevu oluştur

Müşteri portalı olmadığı için onay/reddetme aksiyonu giriş yapmış admin/editor tarafından, müşteriyle yapılan dış görüşmenin sonucu olarak kaydedilir. Bu aksiyon Aşama 5'te oluşturulacak `PATCH /api/v1/service-requests/{request_id}/status` endpoint'ini ve merkezi durum servisini kullanır; ayrı müşteri portalı veya yeni public endpoint oluşturulmaz.

### 3.6 Randevular

- Seçilen gün, mevcut işler, tahmini süreler, boş aralıklar
- Sistem tarafından önerilen ilk üç saat
- Kullanıcının manuel seçebileceği saat
- Atanmış aktif admin/editor

MVP'de ayrı vardiya/izin tablosu yoktur. Teknisyen uygunluğu, işletmenin çalışma saatleri ve o kullanıcıya ait mevcut randevular üzerinden hesaplanır.

### 3.7 İş emirleri

Liste filtreleri ve kart bilgileri:

- Bekleyen, teklif gönderildi, müşteri onayı bekleniyor, randevulu, işlemde, parça bekleniyor, tamamlandı, iptal
- Takip kodu, müşteri, cihaz, arıza, randevu, tahmini fiyat, durum, öncelik

Detay:

- Müşteri/cihaz/fotoğraf/açıklama
- Analiz, teklif ve randevu
- Teknisyen ve notları
- Gerçek fiyat ve süre
- Durum geçmişi

### 3.8 Hizmet kataloğu

Admin listeleyebilir, ekleyebilir, düzenleyebilir ve `is_active` ile pasifleştirebilir. MVP'de fiziksel silme zorunlu değildir.

Alanlar:

- cihaz türü, marka, model, arıza kategorisi
- hizmet adı
- minimum/maksimum fiyat
- minimum/maksimum süre
- gerekli parça
- aktif/pasif

## 4. Arıza kategorileri

Telefon:

- Ekran kırığı
- Dokunmatik arızası
- Batarya sorunu
- Şarj soketi sorunu
- Kamera sorunu
- Hoparlör veya mikrofon sorunu
- Sıvı teması
- Yazılım sorunu
- Cihaz açılmıyor
- Diğer

Bilgisayar:

- Ekran sorunu
- Batarya sorunu
- Şarj adaptörü veya soketi
- Isınma
- Yavaşlama
- Disk arızası
- RAM sorunu
- Klavye veya touchpad sorunu
- Yazılım kurulumu
- Cihaz açılmıyor
- Diğer

API sabit enum kodları kullanır; kullanıcı arayüzü Türkçe etiket gösterir.

## 5. Veri modeli sözleşmesi

Mevcut `UserAccount`, `Business` ve `BusinessMembership` korunur; ikinci bir `users` tablosu oluşturulmaz.

Yeni varlıkların temel alanları:

- `customers`: business, ad, telefon, e-posta, notlar, timestamps
- `service_requests`: business/customer, cihaz, bütün arıza-güvenlik alanları, tercih, durum, takip kodu, timestamps
- `request_images`: business/request, güvenli storage key, özgün/güvenli ad, MIME, boyut, genişlik, yükseklik, timestamp
- `image_assessments`: business/request/image, dört skor, görünürlük, yeterlilik, açıklama, timestamp
- `service_catalog_items`: business, eşleşme alanları, hizmet, Decimal fiyat aralıkları, süre aralıkları, parça, aktiflik, timestamps
- `estimations`: business/request, otomatik fiyat/süre, aciliyet, güvenlik, zorluk, confidence, açıklama, manual review, timestamp
- `quotations`: business/request/estimation, numara, kullanıcının fiyat/süre/metin/garanti/geçerlilik değerleri, durum, timestamps
- `appointments`: business/request/assigned membership veya user, timezone-aware başlangıç/bitiş, durum, not, timestamps
- `work_orders`: business/request/assigned user, öncelik, durum, not, Decimal gerçekleşen fiyat, gerçekleşen süre, başlangıç/bitiş, timestamps
- `status_history`: business/request, önceki/yeni durum, değiştiren kullanıcı, PII içermeyen not, timestamp

Otomatik `estimations` geçmişi değiştirilmez. Kullanıcının kararı `quotations` ve iş emrinin gerçekleşen alanlarında ayrı tutulur.

## 6. Durum sözleşmesi

Ana durumlar:

`NEW -> ANALYZED -> QUOTATION_CREATED -> WAITING_CUSTOMER_APPROVAL -> APPROVED -> APPOINTMENT_SCHEDULED -> IN_PROGRESS -> WAITING_FOR_PART -> IN_PROGRESS -> COMPLETED`

Alternatif terminal durumlar: `REJECTED`, `CANCELLED`.

Geçişler merkezi backend servisiyle doğrulanır. `NEW -> COMPLETED` yasaktır. Her başarılı geçiş aynı transaction içinde geçmişe yazılır.

## 7. Fotoğraf değerlendirme kuralları

- Minimum önerilen çözünürlük 640x480
- Netlik mevcut CV yönteminden
- Aydınlık mevcut CV yönteminden
- Çözünürlük skoru yükleme sırasında doğrulanan width/height değerlerinden TEKLİFOS backend'inde hesaplanır
- Mevcut CV `contract_version=1.0` bu MVP için değiştirilmez
- Toplam kalite: netlik %40, aydınlık %30, çözünürlük %30; eşikler yapılandırılabilir
- Hasar görünürlüğü gerçek nesne tespiti değildir; kullanıcı beyanı ve fotoğraf yeterliliğinden açıklanabilir heuristic üretir
- Yetersiz fotoğrafta yeni fotoğraf önerilir ve kesin tahmin verilmez

## 8. Fiyat, süre, aciliyet ve güvenlik

Katalog eşleşme sırası:

1. model + arıza
2. marka + arıza
3. cihaz türü + arıza
4. yalnız arıza

Eşleşme yoksa fiyat uydurulmaz. Acil işlem katalog fiyatını yapılandırılabilir biçimde %10 artırabilir. Sıvı teması kesin fiyatı engeller. Cihaz/model eksikliği, cihazın açılmaması ve yetersiz fotoğraf güven skorunu düşürür veya aralığı genişletir.

Süre katalogdan gelir. Sıvı teması, bilinmeyen model, bilinmeyen parça stoku, açılmayan cihaz veya veri kurtarma ihtiyacı manuel inceleme gerektirebilir.

Yüksek güvenlik girdileri:

- batarya şişmesi
- yanık kokusu
- aşırı ısınma
- kıvılcım/elektrik riski
- sıvı temasından sonra cihazın çalıştırılması

Uyarı teşhis dili kullanmadan cihazı kullanmama/şarja takmama ve fiziksel inceleme önerir.

## 9. Randevu kuralları

- İşletme çalışma saatlerini ve aktif admin/editor üyelerini al
- Mevcut randevularla tahmini süre kadar boş aralıkları hesapla
- Müşteri tercihi, güvenlik, aciliyet, iş süresi, günlük doluluk ve bekleme süresine göre sırala
- İlk üç sonucu göster
- Oluşturma anında backend transaction/lock içinde overlap'i tekrar kontrol et
- Çakışmada `409` ve yeni alternatifler döndür
- Zamanı UTC sakla, Europe/Istanbul göster

## 10. Teklif mesajı kuralları

Mesaj müşteri adı, ön değerlendirme, tahmini fiyat/süre, kesinlik uyarısı, varsa randevu ve takip kodunu içerir.

- Fiyat yoksa fiyat cümlesini kaldır
- Fotoğraf yetersizse yeni fotoğraf iste
- Sıvı temasında fiziksel inceleme gerektiğini yaz
- Güvenlik riski varsa belirgin uyarı ekle
- Randevu seçilmediyse saat cümlesini kaldır
- Kullanıcının düzenlemesine izin ver

Gerçek WhatsApp/SMS gönderimi yapılmaz; metin panoya kopyalanır.

## 11. API sözleşmesi

Mevcut prefix `/api/v1` korunur. Mevcut hesap endpoint'i `/api/v1/account/me` kullanılmaya devam eder; sürümsüz `/auth/me` alias'ı eklenmez.

Yeni gruplar:

- `POST/GET /api/v1/customers`
- `GET/PATCH /api/v1/customers/{customer_id}`
- `POST/GET /api/v1/service-requests`
- `GET/PATCH /api/v1/service-requests/{request_id}`
- `PATCH /api/v1/service-requests/{request_id}/status`
- `POST /api/v1/service-requests/{request_id}/images`
- `DELETE /api/v1/service-requests/{request_id}/images/{image_id}`
- `POST /api/v1/service-requests/{request_id}/analyze`
- `GET /api/v1/service-requests/{request_id}/analysis`
- `POST/GET /api/v1/service-requests/{request_id}/quotations`
- `PATCH /api/v1/quotations/{quotation_id}`
- `GET /api/v1/appointments/suggestions`
- `POST/GET/PATCH/DELETE /api/v1/appointments`
- `POST/GET/PATCH /api/v1/work-orders`
- `PATCH /api/v1/work-orders/{work_order_id}/status`
- `POST/GET/PATCH /api/v1/service-catalog`
- `GET /api/v1/dashboard/summary`
- `GET /api/v1/dashboard/today`
- `GET /api/v1/dashboard/recent-requests`

Ortak `{error:{code,message,details}}` zarfı yalnız yeni TEKLİFOS route'larında zorunludur. Legacy endpointlerin hata sözleşmesi bu hafta global handler ile değiştirilmez.

## 12. Seed sözleşmesi

- İşletme: Demo Teknik Servis, 09:00–18:00, 30 dakika slot
- Doğrulanmış admin: e-posta yapılandırılabilir; parola yalnız environment variable
- Katalog: iPhone 11 ekran ve batarya; genel telefon şarj soketi/yazılım; laptop yazılım/batarya/fan; genel sıvı teması incelemesi
- iPhone 11 ekran: 1.200–1.600 TL, 45–60 dakika, ekran modülü
- Edge-case kayıtları: batarya şişmesi ve katalogsuz cihaz

Seed idempotent olmalıdır.

## 13. Güvenlik ve kullanıcı deneyimi

- Parola düz metin saklanmaz
- Secret/environment değeri kaynak koda yazılmaz
- JPEG/PNG/WEBP dışı yükleme reddedilir; boyut yapılandırılabilir
- Görsel metadata temizlenir, ad tahmin edilemez, yol traversal engellenir
- Müşteri telefonu ve hassas alanlar log/audit ayrıntısında açık yazılmaz
- DB ayrıntısı kullanıcı hata mesajına sızmaz
- Bütün mutasyonlar rol ve tenant kontrolü yapar
- Teknik olmayan kullanıcının anlayacağı sade, resmî arayüz kullanılır
- Loading, error, success ve empty durumları bulunur
- Çalışmayan veya yalnız sunum için konmuş düğme bulunmaz
- Kullanıcı otomatik fiyat, süre ve mesajı düzenleyebilir

## 14. MVP dışı kapsam

Gerçek ML/nesne tespiti, LLM zorunluluğu, ödeme, WhatsApp/SMS/push, müşteri uygulaması/portalı, marketplace, harita/saha takibi, çok şube, gelişmiş stok, muhasebe/e-fatura, genetik algoritma ve mağaza yayını bu MVP'de yoktur.

Mevcut abonelik altyapısı korunabilir fakat TEKLİFOS ödeme akışına dönüştürülmez.

## 15. Kabul ve test sözleşmesi

MVP'nin 20 zorunlu kabul kriteri:

1. Giriş
2. Müşteri oluşturma
3. Müşteriye bağlı talep
4. Fotoğraf yükleme
5. Kalite skoru
6. Katalog fiyat aralığı
7. Süre tahmini
8. Aciliyet/güvenlik
9. Teklif mesajı
10. Düzenleme/kopyalama
11. Çakışmasız öneriler
12. Randevu oluşturma
13. İş emrine dönüşüm
14. İş durumu güncelleme
15. Güncel dashboard
16. Baştan sona demo
17. Açık form hataları
18. Başarılı backend testleri
19. Kullanılabilir mobil ekran
20. README ile kurulum

Zorunlu davranış senaryoları:

1. Normal iPhone 11 ekran değişimi
2. Bulanık fotoğraf
3. Katalogsuz cihaz
4. Batarya şişmesi
5. Randevu çakışması
6. Geçersiz durum geçişi
7. Fiyatlı teklif mesajı
8. Fiyatsız teklif mesajı

Doğrulanmayan kriter tamamlandı olarak raporlanmaz.
