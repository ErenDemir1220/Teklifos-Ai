# Ethem'in Yaptıkları

Ethem'in görüntü işleme çalışmaları `computer-vision/` klasöründe tutulacaktır.
Yapay zekâ ile çalışmaya başlamadan önce
`YAPAY-ZEKA-CALISMA-PROMPTU.md` kullanılmalıdır.

Temel sorumluluklar:

- fotoğraf kalite skoru;
- ışık ve netlik analizi;
- kadraj ve arka plan analizi;
- ürün görünürlüğü değerlendirmesi.

Güncel durum:

- `contract_version=1.0` sözleşmesine uygun FastAPI servisi oluşturuldu;
- eğitim gerektirmeyen ışık, netlik, arka plan, görünürlük ve kadraj skorları
  eklendi;
- güvenli görsel alma, Bearer token ve hızlı/detaylı analiz modları eklendi;
- sentetik görsellerle çalışan otomatik testler hazırlandı;
- Eren backend'iyle gerçek HTTP sınırı ve kısa ömürlü imzalı görsel bağlantısı
  üzerinden canlı entegrasyon test edildi;
- izinli gerçek fotoğraflarla bağımsız insan değerlendirmeli kalibrasyon henüz
  tamamlanmadı.
