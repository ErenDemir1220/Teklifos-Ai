# Değerlendirme Veri Seti

Bu klasör model eğitimi için değil, açıklanabilir CV skorlarını kalibre etmek ve
ölçmek için kullanılır. Sentetik regresyon örnekleri ile bağımsız insan
değerlendirmesi aynı veri olarak değerlendirilmez.

## Dosya ayrımı

- `samples/`: algoritmanın sınır davranışlarını tekrar üretmek için oluşturulan
  sentetik görseller;
- `synthetic-scores.csv`: bu sentetik görsellerin senaryo etiketi ve mevcut
  algoritma skorları;
- `labels.csv`: yalnız bağımsız insan değerlendirmeleri için boş şablon;
- `calibration-images/`: izinli yerel kalibrasyon görselleri. İçerik Git
  tarafından bilinçli olarak yok sayılır;
- `evaluate_calibration.py`: insan etiketleriyle skor bantlarını karşılaştıran
  ölçüm aracı.

`create_samples.py`, `labels.csv` dosyasını hiçbir zaman yazmaz. Var olan
sentetik çıktıyı yenilemek de açık `--overwrite` seçimi gerektirir:

```powershell
python datasets/create_samples.py --overwrite
```

## İnsan değerlendirmesi

Başlangıç hedefi farklı ürün kategorilerinden 50–100 izinli görseldir. Her
görsel en az iki kişi tarafından birbirinden bağımsız değerlendirilmelidir:

| Alan | Etiketler |
|---|---|
| Işık | `good`, `medium`, `bad` |
| Netlik | `sharp`, `partly_blurred`, `blurred` |
| Arka plan | `clean`, `medium`, `complex` |
| Görünürlük | `clear`, `partial`, `unclear` |
| Kadraj | `good`, `medium`, `bad` |
| Genel kalite | `good`, `medium`, `bad` |

Etiket tablosunun kolonları:

```text
image_id,category,source,light,sharpness,background,visibility,framing,overall,reviewer,notes
```

Görseller `calibration-images/` altında `image_id` adıyla JPEG, PNG veya WebP
olarak tutulur. Ölçüm şu komutla çalıştırılır:

```powershell
python datasets/evaluate_calibration.py `
  --images datasets/calibration-images
```

Araç başlangıç karşılaştırması için `0–39=bad`, `40–69=medium`,
`70–100=good` bantlarını kullanır; alanlara özel nihai eşikler değildir.
Alan bazında kesin sınıf uyumu, ortalama sınıf hatası ve en az iki değerlendirici
varsa değerlendiriciler arası basit uyum raporlanır.

## Mevcut sentetik sonuçların sınırı

On sentetik örnek yalnız regresyon ve hata keşfi içindir; doğruluk veri seti
değildir. `synthetic-scores.csv` mevcut eşiklerin kalibrasyona ihtiyaç duyduğunu
açıkça gösterir. Örneğin:

- `good_product_02` ışık açısından `good` tasarlanmış olsa da `20.38` alır;
- `medium_quality_01` genel kalite etiketi `medium` iken skor `89.67` olur;
- `oversized_product_01` kadraj etiketi `bad` iken kadraj skoru `79.59` olur.

Bu çelişkiler gizlenmez ve testlerin başarısızlığı olarak yapay biçimde
değiştirilmez. Gerçek ve bağımsız etiketler gelmeden gerçek dünya doğruluğu
iddia edilmez.

## Veri güvenliği

- Kullanıcı görselleri açık model geliştirme izni olmadan bu klasöre alınmaz.
- E-posta, telefon, kullanıcı adı ve işletme kimliği etiket dosyasına yazılmaz.
- Görselde kişi, adres, plaka veya başka hassas veri varsa örnek kullanılmaz.
- Veri setinin kaynağı, kullanım hakkı ve değerlendiren kişi kodu kayıt altına
  alınır.
- Gerçek kullanıcı görselleri Git repository’sine eklenmez.
- Büyük veri dosyaları normal kaynak kod repository’sinde tutulmaz.
