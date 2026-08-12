# TEKLİFOS AI — Aşama 1 Sonuç Raporu

Tarih: 4 Ağustos 2026

Sonuç: **GO**

Aşama 1 yalnız domain temeli, `0008_teklifos_core`, işletme çalışma alanları, müşteri/servis talebi/katalog çekirdeği ve müşteri/talep API'leri kapsamında tamamlandı. Fotoğraf, analiz, teklif, katalog CRUD, randevu, iş emri, seed ve frontend dönüşümü eklenmedi. Commit veya push yapılmadı.

## 1. Tamamlanan kabul kriterleri

- Mevcut `UserAccount`, `Business` ve `BusinessMembership` korundu; ikinci kullanıcı tablosu oluşturulmadı.
- `Business` modeline isteğe bağlı telefon, e-posta, adres; 09:00-18:00 çalışma saatleri ve 30 dakikalık varsayılan slot alanları eklendi.
- `Customer`, `ServiceRequest`, `ServiceCatalogItem` ve sınırlı `TeklifosIdempotencyRecord` modelleri eklendi.
- Bütün yeni domain kayıtları `business_id` ile tenant-bound çalışıyor.
- Servis talebi ile müşteri arasındaki işletme eşitliği bileşik yabancı anahtarla DB düzeyinde korunuyor.
- Katalog fiyat/süre aralıkları, cihaz/arıza kodları, talep açıklaması, durum ve çalışma saati sınırları DB check constraint'leriyle korunuyor.
- Talep ilk oluşturulduğunda `NEW` durumunu ve işletme içinde benzersiz `TS-...` takip kodunu alıyor.
- Gereksinim sözleşmesindeki bütün arıza, güvenlik ve tercih alanları kesin isimleriyle ilk migrasyonda yer alıyor.
- Admin/editor okuma ve yazma; viewer salt okuma yetkisine sahip.
- Müşteri ve talep oluşturma işlemlerinde zorunlu, kalıcı ve HMAC özetli `Idempotency-Key` uygulanıyor.
- Aynı anahtar ve gövde ilk yanıtı tekrar oynatıyor; aynı anahtar farklı gövdede `409` döndürüyor.
- Telefon E.164, zorunlu alanlar ve en az 10 karakter açıklama doğrulanıyor.
- Yeni TEKLİFOS route'ları `{error:{code,message,details}}` zarfını kullanıyor; doğrulama hataları ham müşteri girdisini döndürmüyor.
- Audit kayıtlarında müşteri adı, telefon veya e-posta tutulmuyor.
- Genel servis talebi PATCH ucu `status` değiştiremiyor; merkezi durum makinesi Aşama 5'e bırakıldı.

## 2. Migration etkisi

Yeni revision:

- `0008_teklifos_core`
- Parent: `0007_numeric_constraints`
- Revision kimliği 32 karakterden kısa

Yeni tablolar:

- `customers`
- `service_requests`
- `service_catalog_items`
- `teklifos_idempotency_records`

Mevcut tablo silinmedi veya yeniden adlandırılmadı. `Product` ve `Campaign` yapıları değiştirilmedi.

### Gerçek geliştirme DB kopyası kanıtı

Gerçek `esnafos.db` değiştirilmedi ve `0007_numeric_constraints` sürümünde bırakıldı. Aynı dosyanın `.local-notes/migration-tests/stage1-development-copy.db` kopyasında yalnız forward `0007 -> 0008` çalıştırıldı.

Sonuç:

- Kaynak sürüm: `0007_numeric_constraints`
- Kopya sürüm: `0008_teklifos_core`
- 24 legacy tablonun satır sayıları: birebir korundu
- `PRAGMA integrity_check`: `ok`
- Foreign key ihlali: `0`

Atılabilir `stage1-core.db` üzerinde `0008 -> 0007 -> 0008` turu geçti:

- Son sürüm: `0008_teklifos_core`
- `alembic check`: temiz
- Integrity: `ok`
- Foreign key ihlali: `0`
- `_alembic_tmp_*`: yok

## 3. API etkisi

Eklenen uçlar:

- `POST/GET /api/v1/customers`
- `GET/PATCH /api/v1/customers/{customer_id}`
- `POST/GET /api/v1/service-requests`
- `GET/PATCH /api/v1/service-requests/{request_id}`

OpenAPI içinde dört yol grubu doğrulandı. Kullanım sözleşmesi `backend/docs/teklifos-core-api.md` dosyasına yazıldı.

## 4. Kod yerleşimi

Yeni backend domain'i `esnafos_backend/teklifos` altında sorumluluklarına ayrıldı:

- `domain.py`: sabit API/domain kodları
- `models.py`: tenant-bound SQLModel tabloları
- `schemas.py`: request/response doğrulaması
- `repositories.py`: işletme filtreli sorgular
- `services.py`: transaction, rol, idempotency ve audit akışları
- `errors.py`: yalnız TEKLİFOS route'larına ait hata zarfı
- `routers/customers.py`: müşteri HTTP uçları
- `routers/service_requests.py`: servis talebi HTTP uçları

## 5. Test ve kalite sonuçları

| Kontrol | Sonuç |
| --- | ---: |
| Backend tam regresyon | 135/135 PASS |
| Optimizasyon | 30/30 PASS |
| CV | 47/47 PASS |
| Backend-CV entegrasyon | 2/2 PASS |
| Canlı imzalı görsel akışı | 1/1 PASS |
| Toplam Python davranış testi | 215/215 PASS |
| Migration regression | Tam backend sayısına dahil, 3/3 PASS |
| `pip check` | PASS |
| `compileall` | PASS |
| Ruff, CI kapsamı + yeni migration/env | PASS |
| Bandit `-ll` | PASS, orta/yüksek bulgu yok |
| Current-tree secret scan | PASS |
| `git diff --check` | PASS |

Yeni testler şu davranışları kapsıyor:

- müşteri/talep create, read, list ve update
- tenant izolasyonu ve tenant dışı müşteri-talep FK reddi
- admin/editor/viewer yetkileri
- idempotent tekrar ve anahtar çakışması
- E.164 telefon ve açıklama uzunluğu
- cihaz-arıza uyumluluğu
- durum alanının genel PATCH ile değiştirilememesi
- katalog fiyat/süre DB sınırları
- PII içermeyen audit ayrıntısı
- legacy veri koruyan migration forward ve disposable roundtrip

## 6. Çalıştırılamayan kontrol

Yerel PostgreSQL servisi ve Docker bulunmadığı için canlı PostgreSQL migration/API testi bu makinede çalıştırılamadı. Mevcut migration testinin PostgreSQL offline SQL üretimi `0008` dahil başarıyla geçti; canlı PostgreSQL 16 doğrulaması CI kapısında kalıyor.

Frontend değiştirilmediği için Aşama 1 kapsamında frontend build veya görsel QA tekrar çalıştırılmadı. Aşama 0'daki Expo uyumluluk düzeltmeleri çalışma ağacında korunuyor.

## 7. Kalan risk ve sınırlar

- Gerçek geliştirme DB bilinçli olarak `0007` sürümünde bırakıldı; uygulama Aşama 2'de başlatıldığında normal startup migrasyonu `0008`i uygular.
- Katalog modeli mevcut fakat CRUD ve seed yok; bunlar Aşama 4 kapsamıdır.
- Talep fotoğrafı, analiz, teklif, randevu, iş emri, durum geçmişi ve dashboard henüz yoktur.
- `tracking_code` yalnız işletme içi kullanıcılar içindir; public takip sayfası oluşturulmadı.

## 8. Aşama 2 kapsamı

Aşama 2 yalnız TEKLİFOS marka/shell dönüşümü, resmi menü, gerçek boş dashboard ve mevcut müşteri/talep API'sine bağlı üç adımlı responsive talep formunu kapsar. Fotoğraf kontrolü veya sonraki aşama özellikleri eklenmez.

Aşama 1 sonucu **GO**. Aşama 2 yalnız açık kullanıcı onayıyla başlatılmalıdır.
