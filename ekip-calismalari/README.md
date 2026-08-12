# Ekip Çalışmaları

Bu klasör, üç ekip üyesinin kaynak dosyalarının birbirine karışmaması için
kişilere göre ayrılmıştır.

| Kişi | Çalışma klasörü | Sorumluluk |
|---|---|---|
| Eren | `eren/` | Optimizasyon, entegrasyon, mobil uygulama ve web uygulaması |
| Beyza | `beyza/` | Makine öğrenmesi ve satış/stok tahminleri |
| Ethem | `ethem/` | Görüntü işleme ve fotoğraf kalite analizi |

Her kişi kendi kaynak kodunu kendi klasöründe geliştirir. Modüller arası ortak
JSON sözleşmelerini Eren'in `integration/` klasörü tutar; Beyza ve Ethem bu
sözleşmelere uygun çıktı üretir.
