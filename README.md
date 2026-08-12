# 🛠️ TEKLİFOS AI — Yapay Zekâ Destekli Teknik Servis & Teklif Platformu

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)
![React Native](https://img.shields.io/badge/React%20Native-Expo-61DAFB?logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5.0-3178C6?logo=typescript&logoColor=white)
![Build Status](https://img.shields.io/badge/Tests-209%2F209%20Passing-brightgreen?logo=pytest&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-purple)

> **TEKLİFOS AI**, teknik servislerin müşteri kabulünden arıza tespitine, bilgisayarlı görme (CV) destekli cihaz durum analizinden kural tabanlı otomatik fiyat/süre teklifi üretimine ve randevu takibine kadar tüm servis süreçlerini dijitalleştiren uçtan uca karar destek sistemidir.

---

## 🌟 Öne Çıkan Özellikler

- 📱 **3 Adımlı Akıllı Müşteri Kayıt Akışı**: Müşteri, cihaz ve arıza bilgisi adım adım güvenli formla alınır.
- 📷 **Görüntü İşleme (CV) Kalite Analizi**: Cihaz fotoğrafları netlik, ışık, kadraj ve aydınlatma seviyelerine göre otomatik analiz edilir ve skorlanır.
- 💡 **Katalog Eşleştirme & Otomatik Teklif**: Arıza türleri katalogla eşleştirilerek tahmini tamir ücreti ve süresi üretilir. Sıvı teması, batarya şişmesi gibi durumlar kural tabanlı tespit edilerek güvenlik uyarısı verilir.
- 📅 **Akıllı Randevu Slot Optimizasyonu**: Müşteriye çakışmasız 3 alternatif randevu zamanı sunulur ve iş emri oluşturulur.
- 🔄 **Merkezi İş Emri Durum Makinesi**: İş emirlerinin süreçleri (`IN_PROGRESS`, `WAITING_FOR_PART`, `COMPLETED`) canlı takip edilir.
- 📊 **Gerçek Zamanlı Dashboard & Raporlama**: İşletme sahipleri ve teknisyenler için detaylı servis performans göstergeleri.

---

## 🏗️ Mimari ve Sistem Akışı

```text
  [ İstemci (Web / iOS / Android) ]
                 │ (Expo / React Native)
                 ▼
     [ Merkezi FastAPI Backend ]
                 │ (Python 3.10+ / SQLAlchemy)
                 ├──────────────────────────────┐
                 ▼                              ▼
  [ CV Görsel Analiz Servisi ]     [ Kural Tabanlı Teklif Motoru ]
   (Işık, Netlik, Kadraj)           (Katalog, Fiyat, Süre, Güvenlik)
                 │                              │
                 └──────────────┬───────────────┘
                                ▼
                   [ PostgreSQL / SQLite DB ]
                                │
                                ▼
               [ Teklif & Randevu İş Emri Takibi ]
```

---

## 🛠️ Teknoloji Yığını

| Katman | Teknolojiler |
|---|---|
| **Backend** | Python 3.10+, FastAPI, SQLAlchemy, SQLite / PostgreSQL, Pydantic, Alembic |
| **Frontend & Mobile** | React Native, Expo, TypeScript, TailwindCSS / React Native Paper |
| **Görüntü İşleme (CV)** | OpenCV, Pillow, NumPy (Işık, kadraj ve netlik analizi) |
| **Test & Kalite** | Python `unittest`, Expo CLI, TypeScript strict type checking |

---

## 🚀 Kurulum ve Çalıştırma

### 1. Backend Servisini Başlatma

```powershell
cd ekip-calismalari\eren\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
python -m pip install -e "..\optimization[test]"
fastapi dev src/esnafos_backend/main.py
```

API varsayılan olarak `http://127.0.0.1:8000` adresinde çalışır. Swagger dokümantasyonuna `http://127.0.0.1:8000/docs` adresinden erişebilirsiniz.

### 2. Frontend / Mobil İstemciyi Başlatma

```powershell
cd ekip-calismalari\eren\app\client
npm install
npm run web
```

### 3. Görüntü İşleme Entegrasyon Demosu

Görsel analiz servisini ve canlı entegrasyonu tek komutla test etmek için:

```powershell
.\ekip-calismalari\eren\integration\start-cv-demo.ps1
```

---

## 🧪 Test Kapsamı ve Doğrulama

Tüm modüller kapsamlı bir şekilde birim ve entegrasyon testlerinden geçirilmiştir:

- **Backend API Testleri**: `129/129` ✅
- **Optimizasyon & Sözleşme Testleri**: `30/30` ✅
- **Görüntü İşleme (CV) Testleri**: `47/47` ✅
- **Backend ↔ CV Entegrasyon Testleri**: `3/3` ✅
- **Expo İstemci Mantık Testleri**: `16/16` ✅
- **Toplam Test Başarısı**: `209/209` (%100 Yeşil)

---

## 📁 Proje Klasör Yapısı

```text
TeklifOS-AI/
├── ekip-calismalari/
│   ├── eren/
│   │   ├── backend/          # FastAPI API servisi, modeller, veritabanı migrasyonları
│   │   ├── app/client/       # React Native Expo Web/Mobil uygulaması
│   │   ├── optimization/     # Kural tabanlı teklif ve finansal motor
│   │   ├── integration/      # JSON sözleşmeleri, CV entegrasyon testleri
│   │   ├── planlar/          # Aşama raporları ve mimari tasarım belgeleri
│   │   └── sunumlar/         # İlerleme sunumları ve belgeler
│   ├── ethem/
│   │   └── computer-vision/  # Görsel netlik, aydınlatma ve kadraj analizi
│   └── beyza/
│       └── machine-learning/ # ML tahmin adaptörleri
└── .github/workflows/        # CI/CD kalitasyon süreçleri
```

---

## 📄 Lisans

Bu proje **MIT** lisansı altında lisanslanmıştır.
