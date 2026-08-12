# Hafta 2 — Veri Akışı ve Karar Sınırları

Bu belge, Eren'in Hafta 2 kapsamındaki ürün kararlarını kaydeder. Doğrulama ve
finansal kısıtların üzerine ilk açıklanabilir kural motoru eklenmiştir.

## Veri akışı

1. İşletme sahibi sistemde kayıtlı bir ürünü seçer.
2. Ürün bilgileri görüntü işleme ve makine öğrenmesi çıktılarıyla birleştirilir.
3. Kullanıcı bir veya daha fazla kampanya amacı seçip önem sırasını belirler.
4. Ürüne özel kâr/indirim ayarı seçilmediyse genel işletme ayarı kullanılır.
5. Girdi doğrulanır. Kritik ürün hataları işlemi durdurur; eksik AI çıktıları
   yalnızca uygulanamayan bir ön izlemeye izin verir.
6. Kısıt denetimi, yüzde ve sabit TL indirim adaylarının fiyat ve kâr etkisini
   hesaplar; sistem sınırlarını ihlal eden adayları eler.
7. Kural motoru kalan seçenekleri puanlar, bir ana öneri ve farklı satış fiyatı
   üreten en fazla iki alternatif seçer.

## Onaylanan kararlar

| Konu | Hafta 2 kararı |
|---|---|
| Kampanya amaçları | Kârı artırma, stok eritme, satışı artırma ve dengeli amaçları çoklu seçilebilir; kullanıcı bunları önceliklendirir. |
| ML amaç önerisi | ML ayrı bir amaç ve güven skoru önerebilir; bu öneri kullanıcının önceliklerini silmez. |
| Kâr hedefi | Alış/üretim maliyeti üzerinden yüzde olarak hesaplanır; aralık `-50` ile `+100`, başlangıç `0`dır. |
| Ayar önceliği | Ürüne özel değer varsa o, yoksa genel işletme ayarı kullanılır. |
| Otomatik indirim sınırı | Genel varsayılan `%30`dur; genel ayardan ve ürün bazında değiştirilebilir. |
| İndirim türü | Tam sayı yüzde veya sabit TL tutarı olabilir; sonuçta iki karşılığı da gösterilir. |
| Kullanıcı kararı | Sistem kendi önerisinde ayarlara uyar. Kullanıcı geçersiz kılarsa uyarı gösterilir fakat geçerli bir fiyat indirimi engellenmez. |
| Maliyet kapsamı | MVP'de yalnızca ürünün alış/üretim maliyeti kullanılır. |
| Eksik AI modülü | Sonuç yalnızca ön izlemedir ve gerçek kampanya olarak uygulanamaz. |
| Zaman ve kanal | ML, MVP'de sentetik/genel tarih-saat-kanal adaylarını skorlar; optimizasyon modülü bunlardan seçim yapar. İşletme saati veya konum kısıtı uygulanmaz. |
| Mobil ve web | Tek işletme sahibi aynı özelliklere ve aynı verilere iki arayüzden erişir. |
| Öneri sayısı | Sistem bir ana öneri ve ekonomik sonucu farklı en fazla iki alternatif gösterir. |

## Sorumluluk sınırı

- Makine öğrenmesi satış potansiyeli, stok riski ve kampanya başarı olasılığı
  gibi tahminleri üretir. Ayrıca sentetik/genel tarih, saat ve kanal adaylarını
  skorlayabilir ve ayrı bir kampanya amacı önerebilir.
- Eren'in optimizasyon modülü kullanıcı amaçlarını, ayarları ve tahminleri
  birlikte değerlendirerek indirim, zaman ve kanal kararını seçer.
- QR etkileşimi sistemden ölçülebilir. Gerçek satış entegrasyonu yoksa satış
  veya kupon kullanımı işletme sahibi tarafından girilir; ciro, kâr ve dönüşüm
  daha sonra sistem tarafından hesaplanır.

## Sözleşmeler

- Girdi: `../../integration/api-contracts/campaign-input.schema.json`
- Çıktı: `../../integration/api-contracts/campaign-output.schema.json`
- Örnek: `../../integration/sample-json/lego-set-demo.json`

Çıktı sözleşmesi sistem önerisini, iki sıralı alternatifi ve kullanıcının son
kararını ayrı alanlarda tutar. Bu, kullanıcı geçersiz kılmalarının ve hangi
alternatifin seçildiğinin daha sonra ölçülmesini sağlar.
