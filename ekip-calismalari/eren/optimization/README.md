# Eren Optimizasyon Modülü

Bu paket, EsnafOS AI'ın kampanya kararlarını değerlendirecek ortak iş
kurallarını içerir. Aynı kurallar ileride mobil ve web uygulaması tarafından
ortak API üzerinden kullanılacaktır.

## Tamamlanan kapsam

### Hafta 1 — Temel yapı

- Python paket yapısı;
- ürün, görüntü analizi, ML tahmini ve kampanya çıktı modelleri;
- ilk JSON girdi/çıktı sözleşmeleri;
- mobil ve web uygulaması için boş klasör iskeletleri.

### Hafta 2 — Doğrulama ve karar sınırları

- zorunlu ürün, işletme ayarı ve kampanya tercihi doğrulaması;
- çoklu ve öncelik sıralı kampanya amaçları;
- kullanıcı amaçlarından ayrı ML amaç önerisi ve güven skoru;
- sentetik/genel tarih-saat-kanal adaylarının ML skorları için girdi modeli;
- maliyet üzerinden `-50` ile `+100` arasında kâr hedefi;
- genel ayar ve ürün bazlı ayar önceliği;
- varsayılan `%30` otomatik indirim üst sınırı;
- yüzdelik ve sabit TL indirimin birbirine çevrilerek değerlendirilmesi;
- sistem kararı ile kullanıcı geçersiz kılmasının ayrılması;
- AI çıktısı eksikse uygulanamayan ön izleme modu.

### Hafta 2 — İlk kural tabanlı kampanya motoru

- kullanıcı amaçlarını öncelik sırasıyla puanlama;
- yüzde ve sabit TL indirim adayları üretme;
- bir ana öneri ve farklı satış fiyatı üreten en fazla iki alternatif;
- ML tarih, saat ve kanal adaylarını başarı olasılığıyla değerlendirme;
- sistem önerisi ile kullanıcının manuel kararını ayrı tutma;
- Lego örneğini girdiden şema uyumlu öneri çıktısına kadar çalıştırma.
- motoru kullanan doğrulamalı ve kota kontrollü backend kampanya uç noktası.

Ayrıntılı karar kaydı için [Hafta 2 tasarım notuna](docs/week-02-decisions.md)
ve [kural motoru belgesine](docs/rule-based-engine.md) bakılabilir.

## Kurulum ve test

Paket klasöründe test bağımlılıklarıyla birlikte geliştirme kurulumu:

```powershell
python -m pip install -e ".[test]"
python -m unittest discover -s tests -v
```

Test paketi, Python iş kurallarıyla birlikte Draft 2020-12 girdi ve çıktı JSON
şemalarını da doğrular. Parasal alanlar backend ile aynı biçimde toplam 12
basamak ve en fazla iki ondalık basamakla sınırlıdır.

## Bilinçli olarak henüz yok

- kullanılabilir web ve mobil ekranlar;
- gerçek ML ve görüntü işleme servis bağlantıları;
- QR kupon, kampanya metni ve performans takibi;
- evrimsel optimizasyon ve algoritma karşılaştırması.

## Dört haftalık staj içindeki yön

1. Hafta: proje temeli, sözleşmeler, doğrulama ve güvenli backend.
2. Hafta: kampanya motoru, backend uç noktası ve ilk web/mobil ekranları.
3. Hafta: web/mobil temel akış, QR/metin ve ML/CV ön izleme entegrasyonu.
4. Hafta: uçtan uca test, hata düzeltme, dokümantasyon ve final demo.
