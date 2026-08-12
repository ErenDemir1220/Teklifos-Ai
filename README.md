# TeklifOS AI — Akıllı Teknik Servis, Görsel Teşhis ve Otomatik Teklif Platformu

TeklifOS AI; teknik servislerin (elektronik tamir, cihaz bakım, esnaf servisleri vb.) müşteri kabulünden arıza tespitine, bilgisayarlı görme (Computer Vision) destekli cihaz durum analizinden kural tabanlı otomatik fiyat/süre teklifi üretimine, randevu çakışma önlemesinden iş emri durum yönetimine kadar tüm operasyonel süreçlerini dijitalleştiren ve otomatikleştiren full-stack bir servis yönetim ve karar destek platformudur.

Bu proje, EsnafOS AI altyapısı temel alınarak özelleştirilmiş 4 haftalık staj final MVP (Minimum Viable Product) sürümünü içermektedir.

---

## 🛠️ Çözülen Problem ve Sistem Vizyonu

Geleneksel teknik servislerde müşteri kabulü ve teklif süreçleri genellikle manuel, kulaktan dolma fiyatlandırmalara dayalı ve takip edilmesi zor bir yapıdadır:
- Müşteriden arıza ve cihaz durum bilgisi düzenli bir formatla toplanamaz.
- Cihaz görsellerinin kalitesi (ışık, netlik, kadraj) kontrol edilmediği için sonradan oluşan hasar iddiaları yaşanır.
- Tamir fiyatı ve süre tahminleri usta tecrübesine bağlıdır; standart bir katalog veya güvenlik kuralı bulunmaz.
- Randevu takvimleri çakışabilir ve müşteri tamir sürecinin hangi aşamada olduğunu canlı takip edemez.

**TeklifOS AI**, bu süreci uçtan uca dijitalleştirerek müşteriye şeffaf, hızlı ve doğrulanabilir teklifler sunarken, teknik servis yönetimine tam operasyonel kontrol sağlar.

---

## 🌟 Ana Modüller ve Özellikler

### 1. Akıllı 3 Adımlı Müşteri Kabul Akışı (`customer-new-request-view.tsx`)
- **Adım 1 - İletişim & Konum**: Müşteri adı, telefon numarası, il ve ilçe bilgileri alınır.
- **Adım 2 - Cihaz & Arıza Tespiti**: Cihaz türü, markası, modeli, detaylı arıza açıklaması ve cihaz durum fotoğrafları yüklenir.
- **Adım 3 - Ön İzleme & Doğrulama**: Girilen tüm veriler kontrol edilerek otomatik teklif motoruna iletilir.

### 2. Bilgisayarlı Görme (CV) Kalite Analiz Servisi (`esnafos_cv`)
- Yüklenen cihaz fotoğrafları OpenCV ve Pillow kütüphaneleri kullanılarak anlık analiz edilir:
  - **Netlik / Bulanıklık Analizi**: Laplacian varyansı hesabı ile fotoğrafın odak doğruluğu skorlanır.
  - **Aydınlatma & Kadraj Analizi**: Parlaklık, aşırı pozlama ve cihazın kadraj içindeki oranı skorlanır.
- Düşük kaliteli görseller tespit edildiğinde kullanıcıya otomatik olarak daha net bir fotoğraf yüklemesi uyarısı verilir.

### 3. Otomatik Katalog Eşleştirme & Güvenlik Kural Motoru
- Arıza tanımları veritabanındaki standart hizmet kataloğu ile eşleştirilerek baz fiyat ve tahmini tamir süresi hesaplanır.
- **Güvenlik Uyarısı Mekanizması**: "Sıvı teması", "batarya şişmesi", "anakarada kısa devre" gibi yüksek riskli durumlar metin ve görsel kurallarla tespit edilir; kullanıcıya bataryanın patlama riski veya cihazın açılmaması uyarısı gösterilir.

### 4. Akıllı Randevu Slot Optimizasyonu
- İşletmenin mevcut takvim yükü ve diğer servis randevuları analiz edilerek müşteriye **çakışmasız 3 alternatif randevu zamanı** (örn: Bugün 14:00, Yarın 10:30, Yarın 16:00) önerilir.

### 5. Merkezi İş Emri Durum Makinesi (`service_workflow.py`)
- Oluşturulan iş emri deterministik bir durum makinesi üzerinden izlenir:
  - `REQUESTED`: Müşteri talebi oluşturuldu.
  - `ESTIMATED`: Otomatik teklif ve süre üretildi.
  - `ACCEPTED`: Müşteri teklifi ve randevu slotunu onayladı.
  - `IN_PROGRESS`: Cihaz teknisyen masasında tamir ediliyor.
  - `WAITING_FOR_PART`: Yedek parça tedariki bekleniyor.
  - `COMPLETED`: Tamir tamamlandı, cihaz teslimata hazır.
  - `CANCELLED`: İş emri iptal edildi.

---

## 🏗️ Sistem Mimarisi

```text
[ React Native / Expo İstemcisi ] (Web, iOS, Android)
                │
                │ REST API (JSON)
                ▼
    [ FastAPI Backend API ]
                │
                ├──> [ Auth & User Session Router ]
                ├──> [ Customer Portal Router ] (Müşteri Formu & Randevu)
                ├──> [ Service Workflow Router ] (İş Emri Durum Makinesi)
                │
                ├──> [ Computer Vision Engine (esnafos_cv) ]
                │      ├──> Netlik & Bulanıklık Analizi (Laplacian Variance)
                │      └──> Işık, Kadraj & Parlaklık Skorlama
                │
                ├──> [ Optimization & Rule Engine (eren_optimization) ]
                │      ├──> Katalog Fiyat & Süre Tahmini
                │      └──> Güvenlik & Risk Uyarısı Kuralları
                │
                └──> [ SQLAlchemy ORM & SQLite / PostgreSQL ]
```

---

## 🛠️ Teknoloji Yığını

### Backend
- **Dil & Framework**: Python 3.10+, FastAPI
- **ORM & Veritabanı**: SQLAlchemy, Alembic Migrasyonları, SQLite (Geliştirme) / PostgreSQL (Üretim)
- **Veri Doğrulama**: Pydantic v2
- **Görüntü İşleme**: OpenCV (`opencv-python`), Pillow, NumPy

### Frontend & Mobil İstemci
- **Framework**: React Native, Expo SDK (Web, iOS ve Android uyumlu)
- **Dil**: TypeScript (Strict Mode)
- **Arayüz & Stil**: React Native Paper, TailwindCSS / NativeWind
- **Durum Yönetimi & API**: React Hooks, Fetch Client

---

## 📁 Detaylı Proje Yapısı

```text
TeklifOS-AI/
└── ekip-calismalari/
    ├── eren/
    │   ├── backend/                           # FastAPI API Servisi
    │   │   ├── migrations/                    # Alembic veritabanı migrasyon versiyonları
    │   │   ├── src/esnafos_backend/
    │   │   │   ├── main.py                    # API ana giriş noktası
    │   │   │   ├── routers/                   # Auth, ürün ve temel servis rotaları
    │   │   │   ├── teklifos/                  # TeklifOS servis, model, schema ve bildirimleri
    │   │   │   │   ├── models.py              # Müşteri, Cihaz, Teklif ve İş Emri ORM modelleri
    │   │   │   │   ├── schemas.py             # Pydantic girdi/çıktı sözleşmeleri
    │   │   │   │   ├── services.py            # Servis mantığı ve kataloğu eşleştirme
    │   │   │   │   ├── status_service.py      # Durum makinesi geçiş kuralları
    │   │   │   │   └── routers/               # Service requests, workflow, customer portal
    │   │   │   └── db.py                      # Veritabanı bağlantı yönetimi
    │   │   └── tests/                         # Backend ve API testleri
    │   ├── app/client/                        # React Native Expo Web/Mobil İstemci
    │   │   ├── src/
    │   │   │   ├── api/                       # API istemci servisleri ve türleri
    │   │   │   ├── app/                       # Expo Router / Sayfa rotaları
    │   │   │   ├── auth/                      # Oturum ve kimlik doğrulama bağlamı
    │   │   │   ├── features/
    │   │   │   │   ├── customer/              # Müşteri kabul formu ve servis durum takip ekranları
    │   │   │   │   └── service/               # Teknisyen dashboard, iş emirleri ve teklif onay ekranı
    │   │   │   └── ui/                        # Kart, buton, badge gibi ortak bileşenler
    │   │   └── package.json
    │   ├── optimization/                      # Kural tabanlı karar motoru paketi (eren_optimization)
    │   │   ├── src/eren_optimization/
    │   │   │   ├── engine.py                  # Teklif ve finansal skorlama motoru
    │   │   │   ├── constraints.py             # Sınır kısıtları ve finansal doğrulama
    │   │   │   └── models.py                  # Karar değişkenleri modelleri
    │   │   └── tests/
    │   ├── integration/                       # Entegrasyon testleri ve demo betikleri
    │   │   ├── live-tests/                    # Canlı CV entegrasyon testleri
    │   │   └── start-cv-demo.ps1              # Tek komutla CV entegrasyon başlatma betiği
    │   ├── planlar/                           # Aşama sonuç raporları (Aşama 0 - 7)
    │   └── sunumlar/                          # Haftalık staj sunumları (.pptx)
    ├── ethem/
    │   └── computer-vision/                   # Görüntü işleme paketi (esnafos_cv)
    │       ├── src/esnafos_cv/
    │       │   ├── analysis.py                # Ana görsel analiz orkestratörü
    │       │   ├── analyzers/                 # Netlik, ışık ve kadraj analiz modülleri
    │       │   └── api.py                     # CV REST API uçları
    │       └── tests/
    └── beyza/
        └── machine-learning/                  # ML tahmin adaptörleri
```

---

## 🚀 Yerel Kurulum ve Çalıştırma Rehberi

### Gereksinimler
- Python 3.10 veya üzeri
- Node.js v18 veya üzeri
- Git

### 1. Backend Servisinin Kurulumu ve Çalıştırılması

```powershell
# Backend klasörüne gidin
cd ekip-calismalari\eren\backend

# Sanal ortam (venv) oluşturun
python -m venv .venv

# Sanal ortamı aktifleştirin (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Bağımlılıkları ve yerel paketleri yükleyin
python -m pip install -e ".[test]"
python -m pip install -e "..\optimization[test]"
python -m pip install -e "..\..\ethem\computer-vision[test]"

# FastAPI geliştirme sunucusunu başlatın
fastapi dev src/esnafos_backend/main.py
```

Backend varsayılan olarak `http://127.0.0.1:8000` portunda çalışmaya başlayacaktır.
- **Swagger UI API Dokümantasyonu**: `http://127.0.0.1:8000/docs`
- **ReDoc Dokümantasyonu**: `http://127.0.0.1:8000/redoc`

### 2. Frontend / Mobil İstemcinin Kurulumu ve Çalıştırılması

```powershell
# İstemci klasörüne gidin
cd ekip-calismalari\eren\app\client

# npm bağımlılıklarını yükleyin
npm install

# Web uygulamasını başlatın
npm run web
```

Uygulama taranarak `http://localhost:8081` adresinde açılacaktır. Mobil cihazınızda (iOS/Android) Expo Go uygulaması ile QR kodu okutarak canlı mobil testi de yapabilirsiniz.

### 3. Görüntü İşleme Entegrasyon Demosunu Başlatma

Backend ve Görüntü İşleme (CV) servisini tek bir PowerShell betiği ile canlı entegrasyon modunda çalıştırmak için:

```powershell
.\ekip-calismalari\eren\integration\start-cv-demo.ps1
```

Mobil cihazınızdan LAN üzerinden bağlanmak isterseniz:

```powershell
.\ekip-calismalari\eren\integration\start-cv-demo.ps1 -BackendBindHost 0.0.0.0 -PublicApiHost <BILGISAYAR_LOCAL_IP>
```

---

## 🧪 Test Kapsamı ve Doğrulama

Sistemdeki tüm servisler, API rotaları, optimizasyon kuralları ve görüntü işleme modülleri otomatik test paketleri ile doğrulanmaktadır.

### Testleri Çalıştırma Komutları

```powershell
# 1. Backend API & Veritabanı Testleri (129 Test)
cd ekip-calismalari\eren\backend
python -m unittest discover -s tests -v

# 2. Optimizasyon Motoru Testleri (30 Test)
cd ..\optimization
python -m unittest discover -s tests -v

# 3. Görüntü İşleme (CV) Testleri (47 Test)
cd ..\..\ethem\computer-vision
python -m unittest discover -s tests -v

# 4. Uçtan Uca Entegrasyon Testleri (3 Test)
cd ..\..\eren\integration
python -m unittest discover -s tests -p "test_*.py" -v
python -m unittest discover -s live-tests -p "test_*.py" -v
```

### Güncel Test Sonuçları
- **Backend API & Migrasyon Testleri**: `129 / 129` Başarılı
- **Optimizasyon & Sözleşme Testleri**: `30 / 30` Başarılı
- **Görüntü İşleme (CV) Testleri**: `47 / 47` Başarılı
- **Backend ↔ CV Entegrasyon Testleri**: `3 / 3` Başarılı
- **Expo İstemci Mantık Testleri**: `16 / 16` Başarılı
- **Toplam Test Başarısı**: **`225 / 225` (%100 Geçti)**

---

## 🔑 Temel API Rotaları

| Yöntem | Rota | Açıklama |
|---|---|---|
| `POST` | `/api/v1/auth/register` | İşletme / Teknisyen kaydı |
| `POST` | `/api/v1/auth/login` | Oturum açma ve JWT token alımı |
| `POST` | `/api/v1/teklifos/customer/requests` | Müşteri tarafından 3 adımlı servis talebi oluşturma |
| `GET` | `/api/v1/teklifos/customer/requests/{id}` | Servis talebi detayları ve otomatik teklif |
| `POST` | `/api/v1/teklifos/customer/requests/{id}/accept` | Müşterinin teklifi ve randevu slotunu onaylaması |
| `GET` | `/api/v1/teklifos/service/work-orders` | Teknisyen için iş emirleri listesi ve durum filtresi |
| `PATCH` | `/api/v1/teklifos/service/work-orders/{id}/status` | İş emri durum güncellemesi (`IN_PROGRESS`, `COMPLETED` vb.) |
| `POST` | `/api/v1/products/{id}/analysis` | Cihaz görseli için anlık netlik ve kalite analizi |

---

## 📄 Lisans ve Telif

Bu proje akademik çalışma, staj MVP'si ve prototip geliştirme amacıyla hazırlanmıştır. **MIT** Lisansı altında açık kaynak olarak sunulmaktadır.
