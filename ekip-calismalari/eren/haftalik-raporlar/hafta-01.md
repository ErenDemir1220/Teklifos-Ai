# Hafta 1 Çalışma Özeti

**Tarih:** 13–16 Temmuz 2026  
**Sorumlu:** Eren Demir  
**Proje:** EsnafOS AI

## Haftanın hedefi

İlk haftada tamamlanmış bir ürün sunmak yerine; ekip çalışmalarının birbirine
karışmadığı, web ve mobil uygulamanın kullanabileceği merkezi ve test edilebilir
bir proje temeli kurmak hedeflendi.

## Tamamlanan çalışmalar

### Proje ve ekip düzeni

- Eren, Beyza ve Ethem için ayrı çalışma klasörleri oluşturuldu.
- Ortak dokümanlar ekip klasörlerinin dışında toplandı.
- Eren'in sorumlulukları `backend`, `optimization`, `integration` ve `app`
  başlıkları altında ayrıldı.
- Web ve mobil uygulamanın aynı backend ve aynı işletme verisini kullanması
  yönünde mimari karar kaydedildi.

### Veri sözleşmesi ve optimizasyon temeli

- Kampanya girdisi ve çıktısı için JSON şemaları hazırlandı.
- Lego ürünü üzerinden örnek entegrasyon verisi oluşturuldu.
- Ürün fiyatı, alış maliyeti, stok ve kampanya amaçları için veri modelleri
  tanımlandı.
- Kâr hedefi maliyet üzerinden `-50` ile `+100` aralığında tanımlandı.
- İndirimlerin tam sayı yüzde veya sabit TL olarak girilebilmesi sağlandı.
- Ürüne özel ayar yoksa genel işletme ayarının kullanılması kuralı eklendi.
- Otomatik indirimin genel varsayılan üst sınırı `%30` olarak belirlendi.
- Eksik yapay zekâ çıktısında sonucun yalnızca uygulanamaz ön izleme olması
  kuralı tanımlandı.

### Backend temeli

- Kullanıcı kaydı, giriş, e-posta ve telefon doğrulama akışları oluşturuldu.
- Bireysel ve işletme hesabı ayrımı eklendi.
- İşletme havuzu ile admin, düzenleyici ve görüntüleyici rolleri tanımlandı.
- Ücretsiz planda 2, premium planda 10 kişilik ekip sınırı eklendi.
- Ürün, plan, ekip ve davet API'leri oluşturuldu.
- İşletmelerin verilerinin birbirinden ayrılması için yetkilendirme kontrolleri
  eklendi.
- Alembic veritabanı migrasyonu ve GitHub Actions kalite akışı hazırlandı.

## Karşılaştığım sorunlar ve çözümleri

| Karşılaştığım durum | Uyguladığım çözüm | Sonuç |
|---|---|---|
| Türkçe karakterli kaynaklarda bozulma oluşması | Kaynaklar UTF-8 ve PDF kopyaları üzerinden yeniden doğrulandı. | Gereksinimler okunabilir ve tutarlı hâle geldi. |
| Üç kişinin dosya ve sorumluluklarının karışma riski | Eren, Beyza ve Ethem için ayrı çalışma alanları; Eren için de `backend`, `optimization`, `integration` ve `app` modülleri oluşturuldu. | Görev sahipliği ve entegrasyon sınırları görünür oldu. |
| Kâr, indirim, kullanıcı override ve eksik yapay zekâ çıktısının nasıl davranacağının belirsiz olması | Kâr hedefi maliyet bazında `-50/+100`, indirim yüzde veya sabit TL, otomatik üst sınır `%30`, override uyarılı ve eksik yapay zekâ çıktısı yalnızca ön izleme olacak şekilde tanımlandı. | Kampanya motorunun uygulayacağı karar kuralları test edilebilir hâle geldi. |
| Ücretsiz hakların yeni hesaplarla tekrar kullanılabilmesi ve ekip yetkilerinin belirsiz olması | E-posta/telefon doğrulaması, kötüye kullanım kontrolleri, plan limitleri ve admin–düzenleyici–görüntüleyici rolleri eklendi. | Ücretsiz kullanım ve işletme havuzu için bağlayıcı kurallar oluştu. |
| Kod incelemesinde veri izolasyonu ve eşzamanlı işlem risklerinin görülmesi | İşletme bazlı erişim kontrolleri ve yarış durumu testleri genişletildi; bulunan hatalar düzeltilerek testler tekrar çalıştırıldı. | Yanlış işletme verisine veya kotasına işlem yapılması engellendi. |

## Doğrulama kanıtları

| Kontrol | Sonuç |
|---|---:|
| Backend testleri | 46 / 46 başarılı |
| Optimizasyon ve veri sözleşmesi testleri | 21 / 21 başarılı |
| Toplam | **67 / 67 başarılı** |
| Migrasyon yükseltme–düşürme–yükseltme | Başarılı |
| Karakter kodlaması ve LaTeX yapısı | Temiz |

İlgili Git commit'i: `f54a37d8606a22a40a593146c99b221b379f1d9d`

## Projenin şu anki durumu

### Tamamlanan temel

- Kişi bazlı proje yapısı ve web–mobil ortak backend kararı hazırdır.
- Veri sözleşmeleri, veri modelleri, doğrulama ve finansal kısıtlar test edilmiştir.
- Kimlik, işletme havuzu, ekip, ürün, migrasyon ve CI temeli çalışmaktadır.
- Toplam `67/67` otomatik test başarılıdır.

### Kısmen hazır olanlar

- SMTP, SMS ve CAPTCHA adaptörleri kodlanmıştır; gerçek servis anahtarlarıyla
  canlı doğrulama yapılacaktır.
- Web ve mobil uygulamanın ortak mimarisi tanımlıdır; kullanılabilir arayüzler
  henüz geliştirilmemiştir.

### Henüz geliştirilmeyenler

- Kural tabanlı kampanya motoru ve kampanya önerisi API'si
- Gerçek makine öğrenmesi ve görüntü işleme entegrasyonu
- QR kupon, kampanya metni ve performans ekranı

## Dört haftalık staj içindeki konum

| Hafta | Odak | Durum |
|---|---|---|
| 1 | Analiz, görev ayrımı, veri sözleşmeleri, karar kuralları ve güvenli teknik temel | Tamamlandı |
| 2 | Kural tabanlı kampanya motoru, kampanya API'si ve ilk web/mobil ekranları | Sırada |
| 3 | Web/mobil temel akışı, QR ve kampanya metni, ML/CV ön izleme bağlantısı | Planlandı |
| 4 | Uçtan uca entegrasyon, test ve hata düzeltme, dokümantasyon ve final demo | Planlandı |

## Sonraki hafta

- Kural tabanlı kampanya adayları üretilecek.
- Kullanıcı amaçları ve öncelikleri karar akışına bağlanacak.
- İndirim ve kâr etkisi kullanıcıya açıklanacak.
- Lego senaryosu girdiden kampanya ön izlemesine kadar çalıştırılacak.
- Kampanya önerisi API'si ile ilk web ve mobil ekranları başlatılacak.
- İlk entegrasyon testleri genişletilecek.

## Sunum dosyası

[`1. Hafta - EsnafOS AI - Staj Ilerlemesi.pptx`](../sunumlar/1.%20Hafta%20-%20EsnafOS%20AI%20-%20Staj%20Ilerlemesi.pptx)
