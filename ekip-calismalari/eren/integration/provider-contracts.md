# ML/CV Servis Entegrasyon Sözleşmesi

Bu belge Beyza'nın makine öğrenmesi ve Ethem'in görüntü işleme servislerinin
Eren'in backend'iyle konuşacağı HTTP sınırını tanımlar. Kaynak kod sahipliği
değişmez; backend yalnızca burada açıklanan doğrulanmış JSON çıktıları kullanır.

## Ortak taşıma kuralları

- Her servis, ortam değişkeninde verilen tam adrese `POST` isteği kabul eder.
- İstek ve yanıt `application/json` olur.
- Production adresleri HTTPS olmak zorundadır.
- Production'da her servis ayrı Bearer token doğrular.
- Provider adresleri redirect döndüremez; backend yönlendirmeyi takip etmez ve
  Bearer tokenı ikinci bir hedefe taşımaz.
- CV servisine yalnız backend'in doğrulayıp yeniden kodladığı yükleme için
  üretilmiş kısa ömürlü HMAC imzalı adres gönderilir. Harici katalog URL'si bu
  güven sınırına geçirilmez.
- Yanıt gövdesi varsayılan olarak en fazla 64 KiB olabilir.
- Bilinmeyen alanlar, sınır dışı değerler ve geçersiz tarihler reddedilir.
- Servis hatası veya sözleşme ihlalinde backend sahte değer üretmez; sonuç
  uygulanamaz `preview` olarak döner ve kampanya kaydedilmez.

## Görüntü işleme isteği

```json
{
  "contract_version": "1.0",
  "request_id": "c7bc88ce-a3da-47bc-94ce-76046880a1df",
  "analysis_mode": "detailed",
  "requested_features": [
    "photo_quality_score",
    "light_score",
    "sharpness_score",
    "background_score",
    "product_visibility_score",
    "framing_score"
  ],
  "product": {
    "id": "25177f24-49f0-4859-9c74-b5f482b828e9",
    "name": "Lego Seti",
    "category": "Oyuncak / Yapı Seti",
    "image_url": "https://api.example.com/api/v1/provider-images/9b...?expires=...&signature=..."
  }
}
```

Görüntü işleme yanıtı doğrudan aşağıdaki nesne olur:

```json
{
  "algorithm_version": "heuristic-1.0.0",
  "photo_quality_score": 78,
  "light_score": 75,
  "sharpness_score": 80,
  "background_score": 85,
  "product_visibility_score": 90,
  "framing_score": 82
}
```

`algorithm_version` zorunludur; sonucu üreten CV algoritmasının değişmez sürümüdür ve
backend tarafından analiz audit kaydında saklanır. Tüm skorlar `0-100`
arasındadır. `fast` isteğinde `framing_score` gönderilmeyebilir
veya `null` olabilir. `detailed` isteği bu ek alanı gerçekten hesaplatır;
`framing_score` yoksa backend ayrıntılı sonucu kabul etmez. Diğer alanlar her iki
modda da zorunludur.

## Makine öğrenmesi isteği

CV yanıtı doğrulandıktan sonra aynı `request_id` ile ML servisi çağrılır:

```json
{
  "contract_version": "1.0",
  "request_id": "c7bc88ce-a3da-47bc-94ce-76046880a1df",
  "analysis_mode": "detailed",
  "product": {
    "id": "25177f24-49f0-4859-9c74-b5f482b828e9",
    "name": "Lego Seti",
    "category": "Oyuncak / Yapı Seti",
    "price": 199.0,
    "cost": 90.0,
    "stock": 48
  },
  "business_settings": {
    "default_profit_target_percentage": 0.0,
    "max_automatic_discount_percentage": 30.0
  },
  "campaign_request": {
    "profit_target_percentage": null,
    "max_automatic_discount_percentage": null,
    "goals": [{"goal": "clear_stock", "priority": 1}],
    "manual_discount": null
  },
  "image_analysis": {
    "photo_quality_score": 78.0,
    "light_score": 75.0,
    "sharpness_score": 80.0,
    "background_score": 85.0,
    "product_visibility_score": 90.0,
    "framing_score": 82.0
  }
}
```

ML yanıtı doğrudan aşağıdaki nesne olur:

```json
{
  "sales_potential": "Orta-Yüksek",
  "stock_risk": "Yüksek",
  "campaign_success_probability": 0.72,
  "baseline_expected_sales": 5,
  "campaign_expected_sales": 12,
  "suggested_goal": "clear_stock",
  "suggested_goal_confidence": 0.81,
  "campaign_candidates": [
    {
      "campaign_start": "2026-07-22T12:00:00+03:00",
      "campaign_end": "2026-07-24T20:00:00+03:00",
      "share_time": "2026-07-22T11:00:00+03:00",
      "platform": "instagram",
      "predicted_success_probability": 0.72,
      "expected_sales": 12
    }
  ]
}
```

Olasılıklar `0-1`, satış tahminleri `0-1.000.000` arasındadır. En fazla 20
aday gönderilebilir. Tüm tarihler saat dilimi içermeli ve her adayda
`share_time <= campaign_start < campaign_end` sırası korunmalıdır.
`suggested_goal` ve güven skoru ya birlikte gönderilir ya da ikisi de boş olur.
Kullanıcının seçtiği amaçlar yetkilidir; ML amaç önerisi bunların yerine geçmez.

## Backend ortam ayarları

```dotenv
ESNAFOS_ANALYSIS_MODE=providers
ESNAFOS_ANALYSIS_TIMEOUT_SECONDS=10
ESNAFOS_ANALYSIS_MAX_RESPONSE_BYTES=65536
ESNAFOS_CV_SERVICE_URL=https://cv.example.com/analyze
ESNAFOS_CV_SERVICE_TOKEN=...
ESNAFOS_ML_SERVICE_URL=https://ml.example.com/predict
ESNAFOS_ML_SERVICE_TOKEN=...
ESNAFOS_IMAGE_CHANGES_PER_CREDIT=3
ESNAFOS_IMAGE_ANALYSIS_QUOTA_ENFORCED=false
ESNAFOS_CAMPAIGN_ANALYSIS_USES_IMAGE_QUOTA=false
```

Yerel geliştirmede `ESNAFOS_ANALYSIS_MODE=disabled` gerçek servis çağrısını
tamamen kapatır. Eski sunum verileri yalnız development/test ortamında açıkça
`demo_mode=true` ile kullanılabilir ve production tarafından reddedilir.
