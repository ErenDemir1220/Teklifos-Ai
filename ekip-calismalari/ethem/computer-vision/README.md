# EsnafOS AI — Görüntü İşleme Servisi

Bu paket ürün fotoğraflarından açıklanabilir kalite skorları üretir ve Eren'in
backend'iyle `contract_version=1.0` HTTP sözleşmesi üzerinden haberleşir.

İlk MVP, model eğitimi gerektirmeyen görüntü işleme ölçümleri kullanır:

- ışık ve pozlama;
- netlik/bulanıklık;
- arka plan sadeliği;
- ürün görünürlüğü;
- kadraj;
- ağırlıklı genel fotoğraf kalitesi.

## Kurulum

Python 3.10 veya üzeri gerekir.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
```

En az 32 karakterlik gerçek bir anahtar üretip yerel ortam dosyanıza ekleyin.
`.env` dosyası repository'ye gönderilmez.

```dotenv
ESNAFOS_CV_BEARER_TOKEN=yerel-ozel-anahtar
ESNAFOS_CV_ALLOWED_IMAGE_HOSTS=
ESNAFOS_CV_ALLOWED_IMAGE_ORIGINS=http://127.0.0.1:8000,http://localhost:8000
ESNAFOS_CV_ALLOWED_IMAGE_PATH_PREFIXES=/api/v1/provider-images/
ESNAFOS_CV_IMAGE_TIMEOUT_SECONDS=5
ESNAFOS_CV_MAX_IMAGE_BYTES=10485760
ESNAFOS_CV_MAX_IMAGE_PIXELS=20000000
ESNAFOS_CV_MIN_IMAGE_WIDTH=64
ESNAFOS_CV_MIN_IMAGE_HEIGHT=64
ESNAFOS_CV_MAX_IMAGE_ASPECT_RATIO=10
ESNAFOS_CV_MAX_CONCURRENT_ANALYSES=4
```

Servisi çalıştırmak için:

```powershell
uvicorn esnafos_cv.api:app `
  --host 127.0.0.1 `
  --port 8090 `
  --env-file .env
```

`uvicorn` `.env` dosyasını kendiliğinden okumaz; bu nedenle `--env-file .env`
seçeneği zorunlu olarak gösterilmiştir.

Backend ayarındaki `ESNAFOS_CV_SERVICE_TOKEN` ile servisteki
`ESNAFOS_CV_BEARER_TOKEN` aynı gizli değeri taşımalıdır:

```dotenv
ESNAFOS_ANALYSIS_MODE=providers
ESNAFOS_CV_SERVICE_URL=http://127.0.0.1:8090/analyze
ESNAFOS_CV_SERVICE_TOKEN=yerel-ozel-anahtar
```

## API

- `GET /health`: servis ve yapılandırma durumu
- `POST /analyze`: güvenli backend bağlantısından görseli alıp kalite skorlarını
  üretir

`fast` modunda kadraj hesaplanmaz ve `framing_score` değeri `null` döner.
Merkez/kadraj iş yükü gerçekten atlanır. `detailed` modunda kadraj hesaplanır.
Diğer beş skor iki modda da zorunludur. Her başarılı yanıtta
`algorithm_version=heuristic-1.0.0` bulunur.

Servis tam scheme + host + port eşleşmesini
`ESNAFOS_CV_ALLOWED_IMAGE_ORIGINS`, endpoint yolunu ise
`ESNAFOS_CV_ALLOWED_IMAGE_PATH_PREFIXES` ile sınırlar. Yönlendirmeleri izlemez;
byte, piksel, minimum çözünürlük ve en-boy oranı sınırlarını uygular. Kullanıcı
tarafından verilen rastgele internet adresleri doğrudan işlenmez.

`ESNAFOS_CV_ALLOWED_IMAGE_HOSTS`, mevcut yerel entegrasyon constructor ve demo
betiği için geriye uyumlu tutulmuştur; portu sınırlandırmadığı için yeni production
kurulumunda kullanılmamalıdır.

CV servisinin piksel üst sınırı bilinçli olarak `20.000.000` değeridir. Backend
yükleme sınırındaki `ESNAFOS_MAX_IMAGE_PIXELS` bu değerden büyük olmamalıdır;
aksi durumda backend'in kabul ettiği bir görsel CV tarafından reddedilir.
Şeffaf PNG/WebP görseller skorlamadan önce beyaz zemine kompoze edilir.

## Test

```powershell
python -m unittest discover -s tests -v
python -m compileall -q src tests datasets
```

Senaryo testleri karanlık, aşırı pozlanmış, bulanık, karmaşık arka planlı ve
kötü kadrajlı sentetik örneklerin beklenen yönde puanlandığını otomatik olarak
doğrular. Repository'de kullanıcı fotoğrafı veya kişisel veri tutulmaz.

Eren backend ile gerçek HTTP sınırı üzerinden çalışan ortak entegrasyon testi,
iki paket aynı ortamda kurulduktan sonra repository kökünden çalıştırılır:

```powershell
python -m unittest discover `
  -s ekip-calismalari/eren/integration/tests `
  -p "test_*.py" -v
```

Backend'in yüklediği görseli kısa ömürlü HMAC imzalı adres üzerinden gerçekten
indiren canlı akış testi de repository kökünden çalıştırılır:

```powershell
python -m unittest discover `
  -s ekip-calismalari/eren/integration/live-tests `
  -p "test_*.py" -v
```

Sentetik regresyon örnekleri ile insan etiketli kalibrasyon verisi ayrı tutulur.
Bilinen sentetik skor çelişkileri ve ölçüm komutları
[`datasets/README.md`](datasets/README.md) içinde açıklanmıştır.
