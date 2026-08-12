# EsnafOS AI

EsnafOS AI; küçük işletmelerin ürün, fiyat, maliyet, stok, görsel analiz ve
satış tahminlerini birlikte değerlendirerek açıklanabilir kampanya kararları
üretmesini hedefleyen web ve mobil karar destek sistemidir.

## Projenin amacı

İşletme sahibinin sezgisel kampanya kararını ölçülebilir bir akışa dönüştürmek:

1. Kayıtlı ürün seçilir.
2. Görüntü işleme ve makine öğrenmesi çıktıları alınır.
3. Kullanıcının sıraladığı amaçlar ve işletme ayarları uygulanır.
4. Sistem bir ana kampanya ve en fazla iki alternatif üretir.
5. Kullanıcı öneriyi seçebilir veya uyarıyla manuel override yapabilir.
6. Aynı sonuç web ve mobil uygulamada görüntülenir.

Staj süresi dört haftadır. Hedef, dördüncü haftanın sonunda tek ürün üzerinden
çalışan ve bilgisayarda gösterilebilen full-stack bir demo oluşturmaktır.

## Hedef kullanıcı

Uygulama müşteriler için değil, işletme sahibi ve onun yetkilendirdiği ekip için
tasarlanır. Bir işletme havuzunda tek `admin`, birden fazla `editor` ve `viewer`
bulunabilir. Aynı kullanıcı birden fazla işletme havuzuna katılabilir.

## Ekip ve sorumluluklar

| Kişi | Sorumluluk | Klasör |
|---|---|---|
| Eren | Optimizasyon, entegrasyon, backend, web ve mobil | `ekip-calismalari/eren/` |
| Beyza | Satış potansiyeli, stok riski ve kampanya başarı tahmini | `ekip-calismalari/beyza/machine-learning/` |
| Ethem | Işık, netlik, kadraj, arka plan ve ürün görünürlüğü analizi | `ekip-calismalari/ethem/computer-vision/` |

## Sistem akışı

```text
Web uygulaması ─┐
                ├─> Merkezi FastAPI backend ─> PostgreSQL / SQLite
Mobil uygulama ─┘              │
                               ├─> Görüntü işleme çıktısı
                               ├─> ML satış ve stok tahmini
                               └─> Kural tabanlı kampanya motoru
                                         │
                                         ├─> Ana öneri
                                         ├─> İki alternatif
                                         └─> Karar açıklaması
```

Evrimsel optimizasyon daha sonraki geliştirme aşamasıdır. İlk çalışan MVP,
açıklanabilir kural tabanlı motorla doğrulanmaktadır.

## Onaylanan ürün kararları

- Kâr hedefi alış/üretim maliyeti üzerinden hesaplanır.
- Kâr hedefi `-50` ile `+100` arasındadır; başlangıç değeri `0`dır.
- Ürüne özel ayar yoksa genel işletme ayarı kullanılır.
- Otomatik indirim üst sınırı varsayılan `%30`dur ve ayarlardan değiştirilebilir.
- İndirim yüzde veya sabit TL olarak tanımlanabilir; iki karşılık da gösterilir.
- Sistem sınırları aşmaz. Kullanıcı bilinçli override yaparsa uyarıyla devam eder.
- Kullanıcının sıraladığı amaçlar ana kararı belirler; ML bu seçimi silmez.
- Eksik AI çıktısında sonuç yalnızca uygulanamayan ön izlemedir.
- Web ve mobil aynı hesap, backend ve işletme verisini kullanır.

## Üyelik ve kullanım modeli

Herkes kayıt olabilir. İşletme kaydı çalışma alanı oluşturur; bireysel kayıt boş
işletme kaynağı oluşturmaz. E-posta ve işletme telefonu doğrulanmadan ücretsiz
yapay zekâ hakları kullanılamaz.

| Hak | Ücretsiz | Premium |
|---|---:|---:|
| Ürün | 10 | 100 |
| Aylık kampanya önerisi | 8 | 200 |
| Aylık görsel analizi | 3 | 100 |
| Aktif QR kampanyası | 1 | 20 |
| Ekip üyesi | 2 | 10 |
| Geçmiş | 30 gün | Sınırsız |

## Dört haftalık staj planı

| Hafta | Odak | Güncel durum |
|---|---|---|
| 1 | Gereksinimler, görev ayrımı, klasör/paket yapısı, veri sözleşmeleri, doğrulama ve güvenli backend temeli | Tamamlandı |
| 2 | Kural tabanlı kampanya motoru, kampanya API'si ve ilk web/mobil ekranları | Motor, API ve ortak web/mobil kampanya akışı tamamlandı |
| 3 | Web/mobil temel akışı, QR ve kampanya metni, ML/CV entegrasyonu | Web/mobil, QR, link, metin ve performans akışı tamamlandı; canlı ML/CV adaptörü ve güvenli ön izleme davranışı hazır |
| 4 | Gerçek CV entegrasyonu, hata düzeltme, dokümantasyon ve final demo | Devam ediyor; ML servisi MVP sonrasına ertelendi |

## Güncel proje durumu

| Bileşen | Durum |
|---|---|
| Kişi bazlı repo yapısı | Tamamlandı |
| Girdi ve çıktı JSON sözleşmeleri | Tamamlandı |
| Finansal doğrulama ve kullanıcı override kuralları | Tamamlandı |
| Ana öneri + iki alternatif üreten kampanya motoru | Tamamlandı |
| Kayıt, giriş, doğrulama ve kötüye kullanım koruması | Tamamlandı |
| İşletme havuzu, ekip rolleri ve plan limitleri | Backend tamamlandı; istemcide ekip listesi ve rol seçmeli davet hazır |
| Ürün CRUD ve işletme veri izolasyonu | Tamamlandı |
| Kampanya önerisi API'si, kota ve veritabanı kaydı | Tamamlandı |
| Web ve mobil kayıt, ürün seçimi, güvenli görsel yükleme/analiz ve kampanya akışı | Ortak Expo uygulamasında tamamlandı |
| Kampanya geçmişi ve sonradan manuel override | Backend ve istemcide tamamlandı |
| Gerçek görüntü işleme bağlantısı | İmzalı backend görselini gerçek CV servisinin indirdiği akış test edildi; tek komutluk yerel demo hazır |
| Gerçek ML bağlantısı | Backend adaptörü ve sözleşmesi hazır; servis geliştirmesi MVP sonrasına ertelendi |
| QR, normal link, kampanya metni ve performans ekranı | Backend ve ortak web/mobil istemcide tamamlandı |

## Lego demo senaryosu

Girdi:

- Fiyat: `199 TL`
- Alış maliyeti: `90 TL`
- Stok: `48`
- Birinci amaç: stok eritme
- Otomatik indirim sınırı: `%30`
- Sentetik demo başarı girdisi: `%72` — gerçek ML tahmini değildir

Kural motorunun güncel sonucu:

| Sıra | İndirim | Yeni fiyat | Birim brüt kâr | Puan |
|---:|---:|---:|---:|---:|
| Ana | `%30` | `139,30 TL` | `49,30 TL` | `79,72` |
| 2 | `50 TL` (`%25,13`) | `149,00 TL` | `59,00 TL` | `77,11` |
| 3 | `%25` (`49,75 TL`) | `149,25 TL` | `59,25 TL` | `77,04` |

Ana öneri stok eritme amacını daha güçlü destekler. Alternatifler daha fazla
birim kâr bırakır. Sistem önerisi ve kullanıcının son kararı ayrı saklanır.

Örnek dosyalar:

- Girdi: `ekip-calismalari/eren/integration/sample-json/lego-set-demo.json`
- Çıktı: `ekip-calismalari/eren/integration/sample-json/lego-set-recommendation.json`
- Motor açıklaması: `ekip-calismalari/eren/optimization/docs/rule-based-engine.md`

Örnek JSON içindeki ML alanları ve tarihler yalnız tekrarlanabilir demo
girdisidir; eğitilmiş model çıktısı veya canlı yayın takvimi olarak
kullanılmaz.

## Repo yapısı

```text
EsnafOS-AI/
├── Dökümanlar/
├── ekip-calismalari/
│   ├── eren/
│   │   ├── optimization/
│   │   ├── integration/
│   │   ├── backend/
│   │   ├── app/
│   │   ├── gunlukler/
│   │   ├── haftalik-raporlar/
│   │   └── sunumlar/
│   ├── beyza/machine-learning/
│   └── ethem/computer-vision/
└── .github/workflows/quality.yml
```

## Yerel kurulum ve test

```powershell
cd ekip-calismalari\eren\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e "..\optimization[test]"
python -m pip install -e ".[test]"
python -m pip install -e "..\..\ethem\computer-vision[test]"
python -m unittest discover -s tests -v

cd ..\optimization
python -m unittest discover -s tests -v

cd ..\..\..
python -m unittest discover `
  -s ekip-calismalari\eren\integration\tests `
  -p "test_*.py" -v
python -m unittest discover `
  -s ekip-calismalari\eren\integration\live-tests `
  -p "test_*.py" -v
```

Bu kurulum backend, optimizasyon ve CV paketlerini aynı test ortamına yükler;
ortak entegrasyon testlerinde ayrıca `PYTHONPATH` ayarı gerekmez. CV için ayrı
bir `.venv` varsa demo betiği onu, yoksa backend ortamındaki kurulu CV paketini
kullanır.

Güncel doğrulama sonucu:

- Backend: `129/129`
- Optimizasyon ve JSON sözleşmeleri: `30/30`
- Görüntü işleme: `47/47`
- Eren backend ↔ Ethem CV entegrasyonu: `2/2`
- Canlı imzalı görsel akışı: `1/1`
- Python toplamı: `209/209`
- Expo istemci mantığı: `16/16`
- Expo lint, TypeScript ve web üretim derlemesi: başarılı
- Android/iOS Hermes paketleme adımları CI içinde tanımlı
- `compileall`: başarılı
- `pip check`: bağımlılık sorunu yok

CI, Python 3.10, 3.12 ve 3.13 üzerinde SQLite/PostgreSQL migrasyon kontrolüyle
backend, optimizasyon, CV ve ortak entegrasyon testlerini çalıştırır.

## Uygulanan temel API uçları

- `/api/v1/auth/*`: kayıt, giriş ve doğrulama
- `/api/v1/products`: işletmeye bağlı ürün CRUD
- `/api/v1/products/{id}/image`: doğrulanan, metadata'sı temizlenen ürün görseli yükleme
- `/api/v1/products/{id}/image-content`: yalnız yetkili işletme üyelerine görsel sunma
- `/api/v1/products/{id}/images`: değişmez ürün görsel sürümleri
- `/api/v1/products/{id}/analysis`: hızlı/detaylı görsel analiz ve kayıt
- `/api/v1/products/{id}/analyses`: yetkili ve sayfalı kalıcı ürün analiz geçmişi
- `/api/v1/team/*`: davet, roller, erişim ve yönetici devri
- `/api/v1/account/usage`: plan ve ortak kullanım sayacı
- `/api/v1/privacy/model-training-consent`: açık model geliştirme izni ve geri alma
- `/api/v1/campaigns/recommend`: ana öneri, alternatifler, kota ve kayıt
- `/api/v1/campaigns`: plan süresine göre kampanya geçmişi
- `/api/v1/campaigns/{id}/override`: kotasız sonradan manuel karar
- `/api/v1/campaigns/{id}/publish`: QR, normal link ve kanal metinleri
- `/api/v1/campaigns/{id}/redemptions`: kasada kullanım ve geri alma
- `/api/v1/campaigns/{id}/performance`: satış, ciro ve performans notu
- `/api/v1/public/coupons/{code}`: anonim müşteri kuponu ve QR görseli

Kampanya API'si ürün fiyatı ve maliyetini istemciden kabul etmez; `product_id`
ile işletmenin kayıtlı ürününü kullanır. Başka işletmenin ürünü seçilemez.

## Kalan MVP işleri

1. Web ve fiziksel mobil cihazda gerçek CV analizini doğrulamak
2. İzinli gerçek ürün görselleriyle CV skorlarını hızlıca kalibre etmek
3. ML yerine açıkça etiketlenmiş demo girdileriyle uçtan uca Lego demosunu tamamlamak
4. Son hata düzeltmeleri ve final dokümantasyonunu tamamlamak

Gerçek ML servisi, premium ödeme/abonelik ve gerçek davet e-postası MVP
sonrasındaki geliştirme aşamasına bırakılmıştır.

Son hafta boyunca backend `ESNAFOS_ANALYSIS_MODE=cv_only` ile çalıştırılır.
Bu mod gerçek ürün görseli skorlarını kaydeder; ML gerektiren kampanya sonucu
ise bilinçli olarak uygulanamayan ön izleme durumunda kalır.

Yerel CV-only demo repository kökünden tek komutla başlatılır:

```powershell
.\ekip-calismalari\eren\integration\start-cv-demo.ps1
```

Telefon testi için bilgisayarın LAN IPv4 adresi açıkça verilir:

```powershell
.\ekip-calismalari\eren\integration\start-cv-demo.ps1 `
  -BackendBindHost 0.0.0.0 `
  -PublicApiHost 192.168.1.25
```

Betik hem bilgisayar hem telefon için kullanılacak web adresini ekrana yazar.
Secret yönetimi ve repository güvenlik kuralları için `SECURITY.md` dosyasına
bakın. Kişisel konuşma dökümleri ve demo hesap notları yalnız Git tarafından
yok sayılan `.local-notes/` altında tutulmalıdır.

## Git çalışma kuralı

- Her kişi kendi klasörü ve branch'i üzerinde çalışır.
- Doğrudan `main` branch'ine gönderim yapılmaz.
- Her görev test ve kısa açıklamayla ayrı commit/PR olarak hazırlanır.
- Kullanıcıya ait alakasız dosyalar commit'e eklenmez.

Bu proje akademik çalışma, staj MVP'si ve prototip geliştirme amacıyla
hazırlanmaktadır.
