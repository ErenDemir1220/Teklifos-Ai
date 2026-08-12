# Web ve Mobil Kampanya Önerisi Akışı

Web ve mobil uygulama aynı API sonucunu ve aynı kararları gösterecektir. Arayüz
iş kuralı hesaplamaz; yalnızca backend/optimizasyon sonucunu açıklar.

## Kullanıcı akışı

1. **Ürün seçimi**
   - Kullanıcı kayıtlı ürünlerden birini seçer.
   - Fiyat, alış maliyeti ve stok özetini kontrol eder.
2. **Amaç ve ayar seçimi**
   - Bir veya daha fazla kampanya amacı seçilir ve sıralanır.
   - Ürüne özel kâr/indirim ayarı seçilmezse genel işletme ayarı kullanılır.
3. **Analiz özeti**
   - Görsel kalite, stok riski ve kampanya başarı tahmini gösterilir.
   - Eksik AI verisinde ekran açıkça `Ön izleme — uygulanamaz` durumuna geçer.
4. **Kampanya sonuçları**
   - Ana öneri büyük kartta gösterilir.
   - Altında ikinci ve üçüncü sıradaki alternatifler yer alır.
5. **Kullanıcı kararı**
   - Kullanıcı ana öneriyi veya bir alternatifi seçebilir.
   - İsterse yüzde ya da sabit TL biçiminde manuel indirim girebilir.
   - Sistem sınırı aşılıyorsa onay öncesinde güçlü uyarı gösterilir.
6. **Son onay ve yayın**
   - Sistem önerisi ile kullanıcının son kararı ayrı kaydedilir.
   - Ön izleme sonuçlarında uygulama/onay düğmesi etkinleştirilmez.
   - Uygulanabilir karar yayınlandığında QR görseli ve normal bağlantı aynı
     anonim kupon sayfasına yönlenir.
7. **Kullanım ve performans**
   - Kupon sayfası görüntülenmesi otomatik sayılır.
   - Kasada kullanım admin veya düzenleyici tarafından işaretlenir; hatalı son
     kayıt geri alınabilir.
   - Gerçek satış adedi, kampanya cirosu ve not entegrasyon gelene kadar manuel
     kaydedilir.
   - Instagram, WhatsApp ve web metinleri paylaşılabilir şablon olarak üretilir.

## Sonuç kartında zorunlu alanlar

- indirim: hem yüzde hem TL karşılığı;
- yeni satış fiyatı;
- birim brüt kâr ve maliyet üzerinden kâr yüzdesi;
- karar puanı ve tahmini ek ciro;
- başlangıç, bitiş, paylaşım zamanı ve kanal;
- kararın nedenleri;
- uyarılar ve kararın `system` veya `user_override` kaynağı.

## Ana öneri ve alternatif davranışı

- Ana öneri varsayılan olarak seçili gelir.
- Alternatifler farklı satış fiyatları üretir; aynı ekonomik sonuç tekrarlanmaz.
- Alternatif seçildiğinde özet alanları o seçeneğin değerleriyle güncellenir.
- Manuel indirim seçildiğinde karşılığı anlık olarak yüzde ve TL biçiminde
  gösterilir; nihai doğrulamayı yine backend yapar.
- Kullanıcı kararını değiştirince sistemin özgün önerisi ekrandan kaybolmaz.

## Ekran durumları

| Durum | Arayüz davranışı |
|---|---|
| `recommended` | Ana öneri ve mevcut alternatifler gösterilir; kullanıcı seçim yapabilir. |
| `preview` | Eksik AI alanları ve uyarılar gösterilir; kampanya uygulanamaz. |
| `not_recommended` | Engelleyen neden açıklanır; kullanıcı ürün/ayar bilgisine geri yönlendirilir. |
| Bağlantı hatası | Girilen seçimler korunur ve yeniden deneme sunulur. |
| `scheduled` | Kupon görüntülenir, kullanım başlangıç zamanına kadar kapalıdır. |
| `active` | Kupon görüntülenir ve kasada kullanım kaydı açılır. |
| `ended` | Bağlantı geçmiş için açılır; yeni kullanım kaydı engellenir. |
