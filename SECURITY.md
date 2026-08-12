# Güvenlik Politikası

## Secret yönetimi

- Parola, erişim anahtarı, token, özel anahtar ve gerçek `.env` değerleri
  repository'ye eklenmez.
- Yerel geliştirme değerleri yalnız Git tarafından yok sayılan `.env`
  dosyalarında tutulur. `.env.example` dosyalarında yalnız açıkça geçersiz
  örnek değerler bulunur.
- Test erişim anahtarları kaynak koduna sabit yazılmaz; test sırasında güvenli
  rastgele üreticiden oluşturulur.
- Konuşma dökümleri, demo hesapları ve kişisel notlar `.local-notes/` altında
  tutulur ve Git'e eklenmez.

Bir secret Git geçmişine girdiyse dosyayı sonraki committe silmek yeterli
değildir. Önce ilgili değer sağlayıcı tarafında geçersiz kılınmalı veya
değiştirilmeli, ardından repository sahipleriyle koordineli biçimde geçmiş
temizliği değerlendirilmelidir. Geçmiş yeniden yazımı ve force-push ayrı onay
gerektirir.

## Otomatik kontrol

Current-tree kontrolü repository kökünden çalıştırılır:

```powershell
python .\scripts\check_secrets.py
```

Bu kontrol yalnız açık kaynak kodundaki olası sabit değerleri yakalar. GitHub
secret scanning veya geçmişi tarayan özel araçların yerine geçmez.

## Güvenlik bildirimi

Bir güvenlik sorunu fark edildiğinde hassas değer veya kullanıcı verisi issue,
sunum, ekran görüntüsü ya da sohbet içine kopyalanmamalıdır. Dosya yolu, etki ve
yeniden üretim koşulu repository sahibiyle özel kanaldan paylaşılmalıdır.
