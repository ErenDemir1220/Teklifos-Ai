# Kural Tabanlı Kampanya Motoru

Bu belge, sistemin bir ana kampanya önerisi ve en fazla iki alternatif üretirken
uyguladığı açıklanabilir kuralları kaydeder.

## Karar sırası

1. Girdi doğrulanır. Kritik ürün veya ayar hatası varsa motor çalışmaz.
2. Görüntü, ML ya da tarih-saat-kanal adayları eksikse yalnızca uygulanamayan
   ön izleme döndürülür.
3. Yüzde ve sabit TL indirim adayları oluşturulur.
4. Otomatik indirim sınırını veya kâr hedefini ihlal eden sistem adayları elenir.
5. Kalan indirimler ML tarih-saat-kanal adaylarıyla eşleştirilir ve puanlanır.
6. En yüksek puan ana öneri olur. Farklı satış fiyatı üreten sonraki iki seçenek
   alternatif olarak sıralanır.
7. Kullanıcı manuel indirim girerse sistem önerisi korunur; geçerli manuel karar
   `final_decision` alanına yazılır.

## Aday indirimler

- Yüzde adayları `0`, `5`, `10` gibi beşli adımlarla otomatik sınıra kadar
  üretilir. Sınır beşin katı değilse sınırın tam sayı kısmı da adaydır.
- Sabit TL adayları `5`, `10`, `20`, `25`, `50`, `75`, `100`, `150`, `200`
  tutarlarından ürün fiyatına ve otomatik yüzde sınırına uyan değerlerdir.
- Otomatik sınırın ürün fiyatındaki tam TL karşılığı ayrıca değerlendirilir.
- Ekonomik sonucu aynı olan seçenekler alternatiflerde tekrar gösterilmez.

## Puanlama

Toplam puan `0–100` aralığına sınırlandırılır:

```text
toplam =
  %55 kullanıcı amaç puanı
  + %30 tarih/saat/kanal başarı puanı
  + %10 görsel kalite ortalaması
  + %5 genel ML kampanya başarı puanı
  + en fazla 3 puan ML–kullanıcı amacı uyum bonusu
```

Kullanıcı amaçları listedeki öncelik sırasına göre ağırlıklandırılır. Örneğin üç
amaçta ağırlıklar `3`, `2`, `1` olur. ML amaç önerisi kullanıcının sırasını
değiştirmez; yalnızca birinci amaçla aynıysa küçük bir destek puanı verir.

| Amaç | Amaç puanının yorumu |
|---|---|
| Kârı artırma | Birim kârı en fazla koruyan düşük indirimler öne çıkar. |
| Stok eritme | İndirim yoğunluğu ve ML stok riski birlikte değerlendirilir. |
| Satışı artırma | İndirim yoğunluğu ile tarih/kanal başarı olasılığı birleşir. |
| Dengeli | Kâr koruma, indirim çekiciliği ve başarı olasılığı dengelenir. |

## Sonuç durumları

- `recommended`: ana öneri uygulanabilir; varsa iki alternatif gösterilir.
- `preview`: AI blokları eksiktir; karar uygulanamaz ve alternatif üretilmez.
- `not_recommended`: stok yoktur veya hiçbir otomatik aday güvenli değildir.
- Kullanıcı override'ı ekonomik sınırı aşabilir ancak negatif/geçersiz fiyat
  gibi temel veri hatalarını aşamaz.

## Lego örneği

`199 TL` fiyat, `90 TL` maliyet, `48` stok ve `%30` otomatik sınırla:

| Sıra | İndirim | Yeni fiyat | Birim kâr | Karar puanı |
|---:|---:|---:|---:|---:|
| Ana | `%30` | `139,30 TL` | `49,30 TL` | `79,72` |
| 2 | `50 TL` (`%25,13`) | `149,00 TL` | `59,00 TL` | `77,11` |
| 3 | `%25` (`49,75 TL`) | `149,25 TL` | `59,25 TL` | `77,04` |

Ana seçenek daha yüksek indirimle birinci sıradaki stok eritme amacını daha güçlü
destekler. Alternatifler ise daha fazla birim kâr bırakır.
