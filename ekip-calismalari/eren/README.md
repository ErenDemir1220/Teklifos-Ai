# TEKLİFOS AI MVP (Eski adıyla EsnafOS AI)

Eren'in sorumluluk alanları bu klasörde toplanır:

- `optimization/`: kampanya karar değişkenleri, doğrulama ve finansal kısıtlar;
- `integration/`: ortak JSON sözleşmeleri ve entegrasyon örnekleri;
- `backend/`: merkezi API, veritabanı, işletme veri ayrımı ve TEKLİFOS AI servis akışı;
- `app/`: mobil uygulama, web uygulaması ve ikisinin ortak akışı (TEKLİFOS Dashboard ve formlar).

## MVP Durumu (Aşama 7 Tamamlandı)

Proje, 1 haftalık geçiş planına uygun olarak **TEKLİFOS AI MVP**'sine dönüştürülmüştür. Bu MVP, bir teknik servisin müşteri kabulünden iş teslimine kadar olan sürecini dijitalleştirir:
- Müşteri, cihaz ve arıza bilgisi 3 adımlı formla alınır.
- Fotoğraf yüklenip Ethem'in CV servisi tarafından kalite, netlik ve aydınlık açılarından değerlendirilir.
- Katalog üzerinden otomatik fiyat ve süre tahmini üretilir; sıvı teması, batarya şişmesi gibi durumlar kural tabanlı olarak tespit edilip güvenlik uyarısı verilir.
- Düzenlenebilir servis teklifi müşteriye sunulur.
- Çakışmasız randevu (3 alternatif slot) önerilir ve iş emri oluşturulur.
- Merkezi durum makinesiyle işin (IN_PROGRESS, WAITING_FOR_PART, COMPLETED) takibi yapılır.
- Tüm bu süreçler gerçek verilerle Dashboard üzerinden raporlanır.

Mevcut EsnafOS kampanya motoru arka planda güvenli biçimde korunmaktadır ancak son kullanıcı ara yüzünden gizlenmiştir.

## Kurulum ve Çalıştırma

### Backend (API)
```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
python -m pip install -e "..\optimization[test]"
fastapi dev src/esnafos_backend/main.py
```

### Frontend (Web / Mobil)
```powershell
cd app/client
npm install
npm run web
```

### CV Servisi Entegrasyon Demosu
```powershell
.\integration\start-cv-demo.ps1
```

## Bilinen Sınırlamalar
- MVP aşamasında gerçek ML algoritması ve nesne tespiti yerine kural tabanlı arıza tahmini ve katalog eşleştirmesi kullanılmaktadır. ML modülü daha sonra eklenecektir.
- Müşteri WhatsApp/SMS mesajlaşma entegrasyonları henüz mevcut değildir.
- Gerçek iOS/Android buildleri Expo üzerinden Export edilmiştir fakat cihaz bazlı testler manuel yapılmalıdır.

## Haftalık Çıktılar ve Raporlar
- [Hafta 1 çalışma özeti](haftalik-raporlar/hafta-01.md)
- [Hafta 1 staj ilerleme sunumu](sunumlar/1.%20Hafta%20-%20EsnafOS%20AI%20-%20Staj%20Ilerlemesi.pptx)
- [TEKLİFOS AI Geçiş Ana Planı](planlar/2026-08-04-teklifos-ai-gecis-ana-plani.md)
- [Aşama Raporları](planlar/teklifos-uygulama-raporlari/)
