# TEKLİFOS AI

TEKLİFOS AI, teknik servislerin müşteri kabulünden arıza tespiti, cihaz durum analizi, otomatik fiyat/süre teklifi ve randevu takibine kadar olan tüm servis süreçlerini yöneten karar destek platformudur.

Proje, EsnafOS AI altyapısı üzerine inşa edilmiş 4 haftalık staj final MVP'sidir.

## Sistem Özellikleri

- **Müşteri Kabul Formu**: 3 adımlı müşteri, cihaz ve arıza bilgisi toplama akışı.
- **Görsel Kalite Analizi (CV)**: Yüklenen cihaz fotoğraflarının netlik, ışık, kadraj ve aydınlatma açılarına göre skorlanması.
- **Otomatik Katalog ve Güvenlik Kuralları**: Arıza türüne göre katalog fiyatı ve süre tahmini üretilmesi. Sıvı teması, batarya şişmesi gibi durumlar kural motoruyla tespit edilerek güvenlik uyarısı verilir.
- **Randevu Takvim Optimizasyonu**: Müşteriye çakışmasız 3 alternatif randevu dilimi sunulması ve iş emri oluşturulması.
- **İş Emri Durum Takibi**: `IN_PROGRESS`, `WAITING_FOR_PART` ve `COMPLETED` adımlarını izleyen merkezi durum makinesi.

## Proje Yapısı

```
TeklifOS-AI/
└── ekip-calismalari/
    ├── eren/
    │   ├── backend/          # FastAPI REST API, SQLAlchemy modelleri ve Alembic migrasyonları
    │   ├── app/client/       # React Native / Expo Web ve Mobil istemci uygulaması
    │   ├── optimization/     # Kural tabanlı teklif ve finansal karar motoru
    │   ├── integration/      # JSON sözleşmeleri ve CV entegrasyon testleri
    │   ├── planlar/          # Aşama raporları ve mimari belgeler
    │   └── sunumlar/         # Haftalık ilerleme sunumları
    ├── ethem/
    │   └── computer-vision/  # Görsel netlik ve kadraj analiz paketi (esnafos_cv)
    └── beyza/
        └── machine-learning/ # ML tahmin adaptörleri
```

## Kurulum ve Çalıştırma

### 1. Backend Servisi

```powershell
cd ekip-calismalari\eren\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
python -m pip install -e "..\optimization[test]"
fastapi dev src/esnafos_backend/main.py
```

Backend varsayılan olarak `http://127.0.0.1:8000` adresinde başlar. Swagger dokümanı `http://127.0.0.1:8000/docs` altındadır.

### 2. Web / Mobil İstemci (Expo)

```powershell
cd ekip-calismalari\eren\app\client
npm install
npm run web
```

### 3. Görsel Analiz (CV) Demosu

Görüntü işleme servisiyle canlı entegrasyon testini çalıştırmak için:

```powershell
.\ekip-calismalari\eren\integration\start-cv-demo.ps1
```

## Testler

Projedeki backend, optimizasyon, CV ve istemci mantık testleri:

```powershell
# Backend testleri
cd ekip-calismalari\eren\backend
python -m unittest discover -s tests -v

# Optimizasyon motoru testleri
cd ..\optimization
python -m unittest discover -s tests -v

# Entegrasyon testleri
cd ..\..\..
python -m unittest discover -s ekip-calismalari\eren\integration\tests -p "test_*.py" -v
```

Toplam 209 Python testi ve 16 Expo istemci testi tamamıyla geçmektedir.
