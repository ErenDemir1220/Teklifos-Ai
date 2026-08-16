# TEKLİFOS Core, Fotoğraf, Teklif ve Operasyon API'si

Bu belge Aşama 1-6'da eklenen tenant-bound müşteri, servis talebi, fotoğraf kalite, hizmet kataloğu, analiz, teklif, randevu, iş emri ve dashboard API'sini tanımlar. Bütün yollar mevcut `/api/v1` prefix'ini, Bearer oturumunu ve aktif işletme için `X-Business-ID` başlığını kullanır.

## Yetki

- `admin`: okuma ve yazma
- `editor`: okuma ve yazma
- `viewer`: yalnız okuma

Başka işletmeye ait müşteri veya talep kimliği varlığını açığa çıkarmamak için `404` döner.

## Idempotency

`POST /api/v1/customers`, `POST /api/v1/service-requests`, talep analiz etme ve teklif oluşturma isteklerinde 16-128 karakterlik `Idempotency-Key` zorunludur. İzin verilen karakterler harf, rakam, nokta, alt çizgi, iki nokta ve tire işaretidir.

- İlk başarılı oluşturma: `201`
- Aynı kullanıcı, işletme, anahtar ve gövdeyle tekrar: `200` ve ilk yanıt
- Aynı anahtar farklı gövdeyle tekrar: `409 IDEMPOTENCY_KEY_CONFLICT`

Anahtarın kendisi veritabanında saklanmaz; kalıcı HMAC özeti tutulur.

## Müşteri uçları

- `POST /api/v1/customers`
- `GET /api/v1/customers?limit=50&offset=0`
- `GET /api/v1/customers/{customer_id}`
- `PATCH /api/v1/customers/{customer_id}`

Oluşturma alanları:

```json
{
  "full_name": "Demo Customer",
  "phone": "+905551112233",
  "email": "demo.customer@example.com",
  "notes": "İsteğe bağlı not"
}
```

Telefon E.164 biçiminde olmalıdır. `full_name` ve `phone` güncellemede `null` yapılamaz. Müşteri fiziksel silme ucu Aşama 1 kapsamında yoktur.

## Servis talebi uçları

- `POST /api/v1/service-requests`
- `GET /api/v1/service-requests?limit=50&offset=0`
- `GET /api/v1/service-requests/{request_id}`
- `PATCH /api/v1/service-requests/{request_id}`

Oluşturma örneği:

```json
{
  "customer_id": "00000000-0000-0000-0000-000000000000",
  "device_type": "SMARTPHONE",
  "brand": "Apple",
  "model": "iPhone 11",
  "serial_number": null,
  "fault_category": "SCREEN_DAMAGE",
  "customer_description": "Ekran düştükten sonra görüntü vermiyor.",
  "device_operational": true,
  "touchscreen_operational": false,
  "charging_operational": true,
  "data_loss_risk": false,
  "liquid_contact": false,
  "battery_swelling": false,
  "overheating": false,
  "burning_smell": false,
  "electrical_hazard": false,
  "damage_visible_by_user": true,
  "preferred_date": "2026-08-06",
  "preferred_time": "14:30:00",
  "urgent_requested": false
}
```

Yeni talep `NEW` durumuyla ve işletme içinde benzersiz `TS-...` takip koduyla oluşturulur. Genel PATCH ucu `status` veya `customer_id` kabul etmez. Durum değişiklikleri yalnız merkezi durum ucundan yapılır.

## Hata zarfı

Yalnız yeni TEKLİFOS route'larında hata biçimi:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Gönderilen alanları kontrol edin.",
    "details": {
      "fields": []
    }
  }
}
```

Doğrulama ayrıntıları alan adı, hata mesajı ve türüyle sınırlıdır; müşteri alanının ham değeri hata yanıtına veya audit kaydına eklenmez.

## Talep fotoğrafı ve kalite uçları

- `GET /api/v1/service-requests/{request_id}/images`
- `POST /api/v1/service-requests/{request_id}/images`
- `GET /api/v1/service-requests/{request_id}/images/{image_id}/content`
- `DELETE /api/v1/service-requests/{request_id}/images/current`
- `POST /api/v1/service-requests/{request_id}/images/{image_id}/assessments`
- `GET /api/v1/service-requests/{request_id}/image-assessments`

Yükleme yalnızca JPEG, PNG veya WEBP kabul eder. Dosyanın gerçek biçimi MIME beyanıyla eşleşmeli, görüntü bozuk olmamalı ve en az `640×480` piksel olmalıdır. Backend dosyayı yeniden kodlayarak metadata'yı temizler, rastgele bir depolama adı üretir ve işletme/talep sınırlarını uygular.

Kalite değerlendirmesi CV sözleşmesi `1.0` ile netlik ve ışık ölçümlerini alır; çözünürlük puanını backend hesaplar. Toplam puan şu formülle üretilir:

`netlik × %40 + ışık × %30 + çözünürlük × %30`

Sonuç kesin hasar tespiti değildir. Kullanıcının hasar görünürlüğü beyanı korunur ve yalnızca fotoğrafın teknik yeterliliği açıklanır. CV sağlayıcısı çalışmazsa kayıt `failed` olur; uygulama sahte veya varsayılan kalite puanı üretmez. Fotoğraf değerlendirmesi servis talebinin durumunu değiştirmez.

Fotoğraf yükleme, silme ve değerlendirme `admin` ile `editor` rollerine açıktır. `viewer` rolü yalnızca fotoğraf ve değerlendirme geçmişini okuyabilir. Sağlayıcının fotoğrafa erişimi kısa ömürlü, kaynak türüne bağlı imzalı bağlantıyla sınırlıdır.

## Hizmet kataloğu

- `GET /api/v1/service-catalog`
- `POST /api/v1/service-catalog`
- `POST /api/v1/service-catalog/seed-defaults`
- `GET /api/v1/service-catalog/{item_id}`
- `PATCH /api/v1/service-catalog/{item_id}`
- `DELETE /api/v1/service-catalog/{item_id}`

Katalog kayıtları cihaz türü, marka, model ve arıza kategorisi kapsamında fiyat ve süre aralığı tutar. Cihaz türü boş bırakıldığında kural tüm desteklenen cihazlarda aynı arıza kategorisine uygulanabilir. Aynı işletmede aynı kapsam ikinci kez oluşturulamaz.

Katalog okuma bütün aktif üyelere açıktır. Oluşturma, başlangıç kayıtlarını ekleme, güncelleme ve pasifleştirme yalnız `admin` rolündedir. `DELETE` fiziksel silme yapmaz; kaydı pasifleştirir ve önceki analiz bağlantılarını korur.

## Kural tabanlı analiz

- `POST /api/v1/service-requests/{request_id}/analyze`
- `GET /api/v1/service-requests/{request_id}/estimations`

Katalog eşleşme sırası `model → marka → cihaz türü → arıza kategorisi` şeklindedir. Eşleşme yoksa fiyat veya süre uydurulmaz; alanlar `null` olur ve manuel inceleme gerekir. Sıvı teması eşleşen bir katalog kaydı bulunsa bile kesin fiyat üretmez.

Analiz; fiyat, süre, aciliyet, güvenlik, zorluk ve güven puanlarını birbirinden ayrı, sürümlü ve açıklanabilir kurallarla oluşturur. Batarya şişmesi, aşırı ısınma, yanık kokusu ve elektrik riski açık güvenlik uyarıları üretir. Teknik olarak yetersiz fotoğraf yeni fotoğraf talebine ve manuel incelemeye yol açar. Analiz kaydı değişmezdir. İlk başarılı analiz talebi `NEW` durumundan `ANALYZED` durumuna geçirir; sonraki analizler iş akışı durumunu geriye almaz.

## Düzenlenebilir teklifler

- `POST /api/v1/service-requests/{request_id}/quotations`
- `GET /api/v1/service-requests/{request_id}/quotations`
- `GET /api/v1/quotations/{quotation_id}`
- `PATCH /api/v1/quotations/{quotation_id}`

Teklif taslağı yalnız aynı talebe ait bir analizden oluşturulabilir. Fiyat, süre ve müşteri mesajı kullanıcı tarafından düzenlenebilir; bağlı analiz kaydı değiştirilmez. Analizde fiyat yoksa teklif mesajı kesin fiyat cümlesi içermez. Fotoğraf yetersizliği, güvenlik riski ve randevu bulunmaması mesajda bağlama uygun biçimde açıklanır.

Teklif oluşturma `admin` ve `editor` rollerine açıktır; `viewer` yalnız okuyabilir. Aynı analiz için tek teklif taslağı bulunur ve idempotent tekrar ilk kaydı döndürür.

## Merkezi durum akışı

- `PATCH /api/v1/service-requests/{request_id}/status`
- `GET /api/v1/service-requests/{request_id}/status-history`

Normal akış `NEW → ANALYZED → QUOTATION_CREATED → WAITING_CUSTOMER_APPROVAL → APPROVED → APPOINTMENT_SCHEDULED → IN_PROGRESS → COMPLETED` şeklindedir. İş emri `IN_PROGRESS → WAITING_FOR_PART → IN_PROGRESS` döngüsünü destekler. Geçersiz atlamalar `409 INVALID_STATUS_TRANSITION` döndürür. Her başarılı geçiş aynı transaction içinde değişmez durum geçmişi ve PII içermeyen audit kaydı oluşturur.

Müşteri onayı işletme sahibi veya düzenleyicinin arayüzde kaydettiği bir karardır; halka açık müşteri portalı veya token ile onay Aşama 5 kapsamına dahil değildir.

## Randevu uçları

- `POST /api/v1/appointments/suggestions`
- `POST /api/v1/appointments`
- `GET /api/v1/appointments`
- `GET /api/v1/appointments/{appointment_id}`

Öneriler işletmenin çalışma saatlerini, teklif/analiz süresini, aktif `admin` ve `editor` üyelerini, mevcut randevuları ve müşterinin tarih-saat tercihini kullanır. İlk üç uygun seçenek döndürülür. Zamanlar UTC saklanır; istemci `Europe/Istanbul` saat diliminde gösterir. Aynı teknisyenin kesişen randevusu transaction içinde tekrar kontrol edilir; çakışma `409 APPOINTMENT_CONFLICT` ve güncel alternatifleri döndürür. Bir randevunun bitişiyle diğerinin başlangıcının eşit olması çakışma sayılmaz.

## İş emri uçları

- `POST /api/v1/work-orders`
- `GET /api/v1/work-orders`
- `GET /api/v1/work-orders/{work_order_id}`
- `PATCH /api/v1/work-orders/{work_order_id}`

Randevu oluşturulurken iş emri otomatik açılır. Atanan çalışan aktif `admin` veya `editor` olmalıdır. Gerçekleşen fiyat, süre ve servis notları sonradan kaydedilebilir. Bir işin `COMPLETED` yapılabilmesi için gerçekleşen fiyat ve süre zorunludur. Randevu ve iş emri kayıtları tenant sınırıyla korunur; başka işletmeye ait kimlikler `404` döndürür.

## Dashboard uçları

- `GET /api/v1/dashboard/summary`
- `GET /api/v1/dashboard/today?limit=5`
- `GET /api/v1/dashboard/recent-requests?limit=5`

Özet; bugünkü randevu, bekleyen talep, gönderilmiş teklif, devam eden iş ve tamamlanan iş sayılarını gerçek işletme kayıtlarından hesaplar. Gelir öncelikle bugün tamamlanan iş emirlerindeki `actual_price` toplamıdır. Bugün gerçekleşen gelir yoksa planlı randevuların en son tekliflerinden hesaplanan değer açıkça `estimated` olarak döner; ikisi de yoksa değer `none` olur. Bütün sorgular aktif `business_id` ile sınırlandırılır ve `viewer` dahil işletmenin etkin üyeleri tarafından okunabilir.

## Yerel demo seed

Demo hesabının parolası kaynak kodda veya çıktı içinde tutulmaz. PowerShell oturumunda önce `TEKLIFOS_DEMO_PASSWORD`, isteğe bağlı olarak `TEKLIFOS_DEMO_EMAIL` tanımlanır; ardından:

```powershell
python scripts/seed_teklifos_demo.py
```

Seed işlemi `Demo Teknik Servis` çalışma alanını, varsayılan hizmet kataloğunu ve üç senaryoyu hazırlar: iPhone 11 ekran hasarı, batarya şişmesi ve katalog eşleşmesi olmayan arıza. Aynı e-posta ve parolayla tekrar çalıştırıldığında yeni müşteri veya talep üretmez. Mevcut demo e-postası farklı parolaya sahipse hesap parolası değiştirilmeden işlem güvenli biçimde durur.

## Bu aşamada bulunmayan uçlar

Halka açık müşteri onay portalı, vardiya/izin yönetimi ve dış takvim entegrasyonu bu aşamanın kapsamında değildir.
