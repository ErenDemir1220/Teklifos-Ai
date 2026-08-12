# Skor Hesaplama Yöntemi

Bu belge MVP'deki eğitim gerektirmeyen ve tekrarlanabilir görüntü skorlarını
açıklar. Eşikler ilk değerlendirme veri seti hazırlandığında kalibre edilecektir.
Geçerli algoritma sürümü `heuristic-1.0.0` değeridir ve her analiz yanıtında
`algorithm_version` alanıyla bildirilir.

| Skor | MVP ölçümü |
|---|---|
| `light_score` | Ortalama parlaklığın dengeli aralıkta olması ve siyah/beyaz kırpılma oranının düşük olması |
| `sharpness_score` | Gri görüntüde Laplacian benzeri kenar filtresinin varyansı |
| `background_score` | Görsel kenarlarındaki renklerin standart sapması; daha sade kenarlar daha yüksek puan alır |
| `product_visibility_score` | Kenarlardan tahmin edilen arka plan rengine göre ayrışan ön plan alanı ve kontrastı |
| `framing_score` | Tahmini ön plan kutusunun merkeze uzaklığı ve görsel kenarlarına bırakılan pay |
| `photo_quality_score` | Alt skorların ağırlıklı ortalaması |

Genel kalite ağırlıkları:

- ışık: `%25`
- netlik: `%25`
- arka plan: `%20`
- görünürlük: `%20`
- kadraj: `%10` (`detailed` modunda)

`fast` modunda kadrajın merkez ve kenar payı hesabı hiç çalıştırılmaz; kalan
ağırlıklar kendi toplamlarına göre normalize edilir. `detailed` modu
`framing_score` alanını gerçekten hesaplar.

Şeffaf PNG/WebP pikselleri skorlamadan önce beyaz arka plana kompoze edilir.
Böylece aynı ürünün şeffaf arka planı, RGB dönüşümünde yanlışlıkla siyah zemin
olarak değerlendirilmez.

## Bilinen MVP sınırı

Arka plan, görünürlük ve kadraj ölçümleri ürünün görsel kenarlarından farklı bir
ön plan oluşturduğu varsayımına dayanır. Ürünün arka planla aynı renkte olduğu,
birden fazla ürün bulunduğu veya sahnenin tamamının karmaşık olduğu görsellerde
bu ölçümler zayıflayabilir. Bu nedenle skorlar bir fotoğraf kalite önerisidir;
ürün tanıma sonucu değildir.

İlk kalibrasyon setinde her sorun türü için iyi, orta ve kötü örnekler
etiketlenmelidir. Model tabanlı nesne tespiti ancak bu temel sürüm ölçüldükten ve
yeterli izinli veri toplandıktan sonra eklenmelidir.

Repository'deki on sentetik örnek bağımsız doğruluk kanıtı değildir. Mevcut
etiket/skor çelişkileri `datasets/README.md` ve
`datasets/synthetic-scores.csv` içinde görünür tutulur. Gerçek ürün
fotoğraflarında iki bağımsız değerlendiriciyle ölçüm tamamlanmadan başarı oranı
iddia edilmez.
