# EsnafOS AI Backend

Bu klasör web ve mobil uygulamanın ortak kullandığı merkezi API'yi içerir.
Backend şu anda çalışan ve test edilen merkezi temel aşamasındadır:

- sağlık kontrolü;
- herkese açık bireysel veya işletme kaydı;
- Argon2 parola hashleme ve JWT ile giriş;
- tek kullanımlık e-posta/telefon doğrulaması ve istek sınırı;
- SMTP e-posta, Netgsm OTP ve yerel geliştirme teslimat adaptörleri;
- Cloudflare Turnstile ile risk tabanlı kayıt doğrulaması;
- ham IP/cihaz verisi saklamayan, engellenen istekleri saatlik tekilleştiren ve
  sinyalleri 30 gün sonra temizleyen kayıt hız sınırı;
- doğrulanmış telefon başına tek ücretsiz işletme hakkı;
- kullanıcının birden fazla işletme çalışma alanına katılabilmesi;
- ücretsiz ve premium plan limitlerinin merkezi tanımı;
- `admin`, `editor` ve `viewer` rollerine sahip ekip davet akışı;
- token açığa çıkarmayan bekleyen davet listesi ve yönetici kontrollü davet iptali;
- üye rolünü değiştirme, erişimi kaldırma, yöneticilik devri ve hareket geçmişi;
- çalışma alanına ortak kullanım sayacı;
- her ürünü `business_id` ile bir işletmeye bağlama;
- yönetici kontrollü genel kâr hedefi ve otomatik indirim sınırı ayarları;
- ürün ekleme, listeleme, görüntüleme, güncelleme ve silme;
- ürün görselini değişmez sürümlerle izleme ve üçüncü değişikliği gelecekteki
  ortak analiz hakkı politikası için işaretleme;
- ürün ekranında hızlı veya gerçek ek özellik isteyen ayrıntılı görsel analiz;
- analiz denemesi, kaynak, gecikme, hata ve ücretsiz/ücretli politika gerekçesini
  kalıcı kullanım defterinde saklama;
- model geliştirme kullanımını hizmetten ayrı, varsayılan kapalı, açık onaylı ve
  geri alınabilir izin olaylarıyla yönetme;
- kayıtlı üründen bir ana kampanya önerisi ve iki alternatif üretme;
- doğrulanmış CV çıktısını ML isteğine bağlayan yapılandırılabilir canlı analiz adaptörleri;
- servis kapalı/hatalı olduğunda sahte sonuç üretmeyen güvenli ön izleme davranışı;
- hazır kampanya kararını, alternatifleri ve kullanıcı override'ını saklama;
- plan süresine göre kampanya geçmişini listeleme;
- sistem önerisini silmeden ve yeni kota tüketmeden sonradan manuel override;
- ana sistem önerisini, bir alternatifi veya kayıtlı kullanıcı override'ını
  kalıcı son karar olarak seçme;
- onaylanan kampanyayı değişmeyen bir QR ve normal bağlantıyla yayınlama;
- anonim kupon sayfası, otomatik görüntülenme ve yetkili kasada kullanım sayacı;
- HMAC özetli tekil görüntülenme, kaynak hız sınırı ve idempotent kasa işlemi;
- manuel gerçekleşen satış, ciro ve performans notu kaydı;
- kampanya kanalına göre Instagram, WhatsApp ve web paylaşım metinleri;
- kampanya önerisi kotasını işletme havuzunda eşzamanlı isteklerde koruma;
- MVP'de ücretsiz kampanya analizini yine de kullanım defterine yazma ve ortam
  ayarlarıyla ileride ürün analizleriyle aynı kota havuzuna bağlayabilme;
- ürün oluşturma, ürün analizi, kampanya önerisi ve ekip davetini ağ tekrarlarında aynı sonucu döndüren kalıcı idempotency anahtarlarıyla koruma;
- işletme toplam görsel depolaması, ürün başına sürüm ve saatlik yükleme sınırları;
- yalnız güncel olmayan ve hiçbir analiz kaydınca referanslanmayan görsel
  sürümlerini güvenli biçimde temizleme;
- commit sonrası görsel silmelerini başarısızlıkta tekrar denenebilir kalıcı outbox kaydında tutma;
- SQLite ile yerel geliştirme, ortam değişkeniyle PostgreSQL'e geçiş.

Premium geçiş/ödeme ve gerçek davet e-postası henüz uygulanmamıştır. Ürün ve
ekip uçları geçerli JWT ile aktif çalışma alanı üyeliği gerektirir.

Doğrulama teslimatı yerel ortamda `development` modundadır; test kodu API
yanıtında görünür. Canlı ortamda `providers` modu SMTP ve Netgsm OTP kullanır ve
kod API yanıtına eklenmez. Kayıt koruması `risk` modunda eşik aşılınca,
`always` modunda her kayıtta Turnstile doğrulaması ister.

## Kurulum

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
python -m pip install -e "..\optimization[test]"
```

Gerçek dağıtımdan önce birbirinden farklı, güçlü ve gizli
`ESNAFOS_JWT_SECRET_KEY` ile `ESNAFOS_IDENTITY_HMAC_KEY` ortam değişkenleri
tanımlanmalıdır. İkinci anahtar doğrulanmış telefon ve ücretsiz hak özetlerinin
kalıcı kimliğidir; JWT anahtarı döndürülürken değiştirilmemeli, yedeklenmeli ve
depo ya da loglara yazılmamalıdır. Örnek dosyadaki `replace-with-...` değerleri
ve kaynak koddaki varsayılanlar yalnızca yerel geliştirme içindir; production
kontrolü bunları açıkça reddeder.

Tüm ortam seçenekleri [.env.example](./.env.example) dosyasında listelenir.
Canlı doğrulama için SMTP hesabı, Netgsm API alt kullanıcısı ve OTP paketi ile
Cloudflare Turnstile site/secret anahtarları gerekir. Web veya mobil istemci
kararlı, rastgele üretilmiş kurulum kimliğini `X-Device-ID` başlığında gönderir;
bu değer tek başına kimlik kanıtı sayılmaz.

Giriş koruması geniş saldırıları IP başına, daha sıkı eşiği ise hesap ve kaynak
IP birleşimi başına uygular. Böylece yalnızca bir e-posta adresini bilen saldırgan
farklı ağdaki gerçek kullanıcıyı hesap genelinde kilitleyemez. Production'da bu
uygulama içi sınırlara ek olarak CDN/WAF hız sınırı da kullanılmalıdır.
Proxy istemci IP başlıkları kullanılacaksa `ESNAFOS_TRUST_PROXY_HEADERS=true`
ile birlikte doğrudan bağlanan proxy IP/CIDR değerleri
`ESNAFOS_TRUSTED_PROXY_IPS` içinde zorunlu olarak tanımlanmalıdır. Uygulama
`X-Forwarded-For` zincirini sağdan sola doğrular; aradaki tüm güvenilir proxy
adresleri allowlist içinde olmalı ve son proxy başlığa gözlemlediği istemciyi
eklemeli veya başlığı güvenli biçimde yeniden yazmalıdır. Genel proxylerden
geçebilecek sahte değerleri kabul etmemek için `CF-Connecting-IP` kullanılmaz.

Production ortamında `ESNAFOS_APP_ENVIRONMENT=production` seçilmelidir. Uygulama;
iki bağımsız güçlü anahtar, HTTPS doğrulama adresi, sınırlı CORS origin listesi,
gerçek SMTP/Netgsm teslimatı ve Turnstile yapılandırması eksikse güvenli biçimde
başlamayı reddeder. Production `ESNAFOS_DATABASE_URL` değeri, dağıtık kota
kilitlerinin bütün API örneklerinde çalışması için
`postgresql+psycopg://...` biçiminde PostgreSQL bağlantısı olmak zorundadır;
SQLite yalnızca yerel geliştirme/test içindir.

Yalnız gerçek CV bağlantısı `ESNAFOS_ANALYSIS_MODE=cv_only` ile açılır. Bu
modda ürün görsel analizi CV sağlayıcısından alınır; kampanya akışı ML sonucu
olmadığı için açıkça uygulanamayan ön izleme olarak kalır.

Gerçek ML/CV zinciri `ESNAFOS_ANALYSIS_MODE=providers` ile açılır. CV ve ML
servislerinin tam adresleri ile ayrı Bearer tokenları `.env.example` içindeki
değişkenlerle verilir; production adresleri HTTPS olmak zorundadır. Backend önce
CV yanıtını ortak sözleşmeye göre doğrular, ardından aynı istek kimliği ve CV
çıktısıyla ML servisini çağırır. Herhangi bir servis hatasında sonuç yalnızca ön
izleme olur; aynı ürün görselinin önceki başarılı sonucu varsa güvenli önbellek
olarak kullanılabilir. `detailed` istek yalnız aynı mod ve güncel sözleşme
sürümündeki cache kaydını kullanır. `fast` modu temel skorları, `detailed` modu
ek olarak kadraj skorunu gerçekten ister ve eksikse ayrıntılı sonucu kabul etmez.
CV sağlayıcısının `algorithm_version` değeri analiz audit kaydında saklanır.
Analizler MVP'de ücretsizdir. `ESNAFOS_IMAGE_ANALYSIS_QUOTA_ENFORCED` ve
`ESNAFOS_CAMPAIGN_ANALYSIS_USES_IMAGE_QUOTA` anahtarları gelecekte aynı
`image_analysis` kota havuzunu etkinleştirmek için hazırdır. Ayrıntılı istek/yanıt
biçimi `../integration/provider-contracts.md` belgesindedir.

Model geliştirme izni `GET/POST /api/v1/privacy/model-training-consent` üzerinden
yönetilir. Varsayılan değer `false` kabul edilir; izin verirken bilgilendirme
metninin açıkça onaylandığını belirten `acknowledged=true` ile ekranda gösterilen
güncel `policy_version` ve `notice_sha256` değerleri zorunludur. Her verme
ve geri alma kararı politika sürümü, kapsam, metin özeti, zaman ve yöneticiyle
append-only olay olarak saklanır. Bu izin uygulamanın normal analiz hizmetini
kullanmak için zorunlu değildir.

Ürün oluştururken istemci her mantıksal işlem için en az 16 karakterlik bir
`Idempotency-Key` gönderir. İlk oluşturma `201`, aynı kullanıcı ve işletmede aynı
gövdeyle yapılan tekrar ise saklanan ilk yanıtı `200` ile döndürür; aynı anahtar
farklı bir gövdeyle tekrar kullanılırsa API `409` döndürür. Tekrar kaydı ürün
satırından ayrı tutulduğu için ürün sonradan güncellense veya silinse bile gecikmiş
istek ürünü yeniden oluşturmaz. Anahtar erişim tokenına bağlı olmadığı için yeniden
giriş sonrasında gerçekleştirilen güvenli ağ tekrarlarında da korunur.

JSON gövdeleri varsayılan olarak 256 KiB ile sınırlıdır. Kupon görüntülenmeleri
varsayılan 30 dakikalık pencerede ziyaretçi başına tekilleştirilir ve aynı HMAC'li
ağ kaynağı için 100 yeni ziyaretçiyle sınırlandırılır. Bu değerler sırasıyla
`ESNAFOS_MAX_REQUEST_BODY_BYTES`, `ESNAFOS_PUBLIC_COUPON_VIEW_WINDOW_MINUTES` ve
`ESNAFOS_PUBLIC_COUPON_VIEW_SOURCE_LIMIT` ile değiştirilebilir.

Ürün görselleri `POST /api/v1/products/{id}/image` ile yüklenir. Yükleme isteği
ve dosya boyutu ayrı sınırlandırılır; gerçek dosya biçimi JPEG, PNG veya WebP
olarak doğrulanır, piksel bombaları ve hareketli dosyalar reddedilir. Kabul edilen
görsel EXIF yönü uygulanarak yeniden kodlanır, metadata temizlenir ve işletme/ürün
altında atomik biçimde saklanır. Uygulama görseli kimlik doğrulamalı
`/image-content?v=<görsel-sürüm-id>` ucundan; harici analiz sağlayıcısı ise kısa
ömürlü HMAC imzalı adres üzerinden okur. Harici katalog URL'leri provider'a
iletilmez. Plan depolama ve yükleme sınırları workspace kilidi altında denetlenir.
Backend, istemci ve CV servisi aynı 20 milyon piksel, en az 64×64 piksel ve
en fazla 10:1 en-boy oranı sınırlarını uygular.
Sürüm sınırı dolmadan önce yönetici
`POST /api/v1/products/{id}/images/prune` çağrısıyla yalnız güncel olmayan ve
analiz audit kaydınca kullanılmayan sürümleri temizleyebilir. Referanslı sürümler
ML/audit bütünlüğü için korunur; yerel dosya silme kalıcı outbox üzerinden
tekrar denenir.

## Veri saklama politikası

- Ham IP ve cihaz değerleri hiç saklanmaz. HMAC'li kayıt/giriş kötüye kullanım
  sinyalleri 30 gün sonra uygulama başlangıcında otomatik temizlenir; art arda
  engellenen kayıt istekleri aynı sinyal için saatlik tek audit satırında
  birleştirilir.
- Kampanya, analiz, kullanım defteri, aktivite ve açık model geliştirme onayı
  kayıtları MVP'de işletme çalışma alanının yaşam süresi boyunca saklanır.
  Bunlar açıklanabilirlik ve kullanıcı kararının kanıtıdır; otomatik silinmez.
- Idempotency kayıtları gecikmiş mobil/ağ tekrarlarının yan etkiyi ikinci kez
  üretmesini engellediği için bağlı iş kaydıyla birlikte tutulur. Ürün oluşturma
  tekrar kaydı, ürün silinse bile aynı isteğin ürünü yeniden oluşturmaması için
  korunur.
- Tekilleştirilmiş kupon görüntülenme kayıtları kampanyayla birlikte saklanır.
  Canlıya çıkmadan önce KVKK/hukuki değerlendirmeye göre çalışma alanı silme,
  dışa aktarma ve süreli anonimleştirme politikası ayrıca belirlenmelidir.

Ürün ekranından başlatılan analizlerin kalıcı geçmişi
`GET /api/v1/products/{id}/analyses` ucundan sayfalı olarak okunur. İşletme
kapsamı zorunludur; başka işletmenin ürün kimliği 404 döndürür. Yanıtta analiz
modu, güvenli kaynak, doğrulanmış skorlar, uyarı, kullanılan hak ve görsel sürüm
bağlantısı bulunur. Kampanya sırasında otomatik oluşturulan analizler bu listede
yer almaz ve kampanya denetim kaydında tutulmaya devam eder.

QR içine yazılacak müşteri adresi `ESNAFOS_PUBLIC_WEB_URL`, QR görselinin
istemci tarafından yükleneceği API adresi ise `ESNAFOS_PUBLIC_API_URL` ile
belirlenir. Fiziksel telefon demosunda `localhost` yerine bilgisayarın aynı ağda
erişilebilen IP adresi kullanılmalıdır. Canlı ortamda iki adres de HTTPS olmak
zorundadır.

## Veritabanı migrasyonu

Şema Alembic tarafından yönetilir. Uygulama başlangıçta migrasyonları otomatik
uygular; dağıtım hattında ayrıca açıkça şu komut çalıştırılabilir:

```powershell
alembic upgrade head
```

Eski `create_all` sürümüyle oluşturulmuş ve `alembic_version` tablosu olmayan
bir veritabanı otomatik damgalanmaz. Veri kaybını önlemek için önce yedek alınmalı
ve kontrollü bir başlangıç migrasyonu yapılmalıdır. Yalnızca geçici yerel demo
verisi söz konusuysa yeni, boş bir SQLite dosyasıyla başlanabilir.

## Çalıştırma

```powershell
fastapi dev src/esnafos_backend/main.py
```

- API: `http://127.0.0.1:8000`
- Etkileşimli dokümantasyon: `http://127.0.0.1:8000/docs`
- Liveness kontrolü: `http://127.0.0.1:8000/health`
- Veritabanı, görsel depolama ve analiz sağlayıcısı yapılandırması readiness kontrolü: `http://127.0.0.1:8000/ready`

## Test

```powershell
python -m unittest discover -s tests -v
```

Kampanya router'ı optimizasyon paketini kullanır. Yerel geliştirmede backend ve
optimizasyon paketleri aynı sanal ortama kurulmalıdır. CI iki paketi de editable
olarak kurar.

Veri modeli ve API planı `docs/` klasöründe açıklanır.
