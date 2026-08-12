# Merkezi Uygulama Mimarisi Kararı

## Karar

EsnafOS AI, merkezi olarak yönetilen çevrim içi bir servis olacaktır. Mobil ve
web uygulamaları aynı backend API'sini, kullanıcı hesabını ve veritabanını
kullanacaktır. İşletme sahibi bir cihazda başladığı işleme diğer cihazda devam
edebilecektir.

```text
Web uygulaması  ─┐
                 ├─> Kimlik doğrulama ─> Backend API ─> Veritabanı
Mobil uygulama ──┘                         │
                                           ├─> Optimizasyon
                                           ├─> Makine öğrenmesi
                                           ├─> Görüntü işleme
                                           └─> Görsel/QR depolama
```

## MVP sınırları

- Sunum senaryosu tek bir işletme sahibi hesabıyla gösterilebilir; sistem
  birden fazla bağımsız işletme kaydını destekleyecektir.
- Uygulama herkese açık kayıt kabul edecektir; yeni hesap ücretsiz planla
  başlayacaktır.
- Ürünler, kampanyalar, analiz sonuçları ve kullanıcı kararları merkezi olarak
  saklanacaktır.
- Mobil ve web tarafında iş kuralları tekrarlanmayacak; kararlar backend
  üzerinden üretilecektir.
- İnternet bağlantısı olmadan veri değiştirme desteklenmeyecektir. Bağlantı
  kesildiğinde kullanıcıya anlaşılır bir hata gösterilecektir.
- Teknoloji ve bulut sağlayıcısı, ihtiyaçlar değerlendirildikten sonra ayrıca
  seçilecektir. Bu belge belirli bir sağlayıcıya bağımlılık oluşturmaz.

## Üyelik ve gelir modeli

EsnafOS AI freemium olarak tasarlanacaktır:

- herkes hesap ve kendi işletme alanını oluşturabilir;
- ücretsiz kullanıcı temel ürün ve kampanya akışını deneyebilir;
- kullanım hakları ve dönemsel limitler backend tarafından uygulanır;
- premium kullanıcı daha yüksek limitlere ve ilave analiz/raporlama
  faydalarına erişir;
- istemcinin gönderdiği plan bilgisine güvenilmez; yetki ve kalan kullanım
  hakkı merkezi backend üzerinden hesaplanır;
- limit tüketimleri daha sonra denetlenebilmesi için kullanım olayı olarak
  kaydedilir.

Onaylanan plan limitleri aşağıdadır; limitler kullanıcı başına değil işletme
çalışma alanına ortak uygulanır.

| Hak | Ücretsiz | Premium |
|---|---:|---:|
| Ürün | 10 | 100 |
| Aylık kampanya önerisi | 8 | 200 |
| Aylık görsel analizi | 3 | 100 |
| Aktif QR kampanyası | 1 | 20 |
| Yönetici dahil ekip üyesi | 2 | 10 |
| Geçmiş | 30 gün | Sınırsız |

## Ekip çalışma alanı

Her işletme, ürünlerin ve kampanyaların ortak görüldüğü bir çalışma alanıdır.

- çalışma alanının tek bir yöneticisi bulunur;
- yönetici ekip üyelerini davet eder, erişimlerini açar veya kaldırır;
- yönetici davet sırasında üyeyi `editor` veya `viewer` olarak yetkilendirir;
- yetkili üyeler aynı ürün, analiz, kampanya ve performans havuzunu görür;
- kullanım limitleri ekip üyeleri arasında paylaşılır;
- her önemli değişiklik, işlemi yapan kullanıcıyla birlikte hareket geçmişine
  kaydedilir;
- yöneticilik başka bir kullanıcıya devredilebilir fakat aynı anda yalnızca
  bir yönetici bulunur.

Ücretsiz planda yönetici dahil en fazla `2`, premium planda en fazla `10` ekip
üyesi bulunur. Bir kullanıcı birden fazla işletme çalışma alanına katılabilir;
istemci aktif çalışma alanını seçerek işlem yapar.

## Kayıt türü ve boş kaynakları önleme

Kayıt ekranı kullanıcıya `individual` veya `business` seçimi sunar:

- `individual`: yalnızca kullanıcı hesabı oluşturulur. İşletme, abonelik ve
  boş veri havuzu oluşturulmaz. Kullanıcı daha sonra davet kabul edebilir veya
  kendi işletmesini oluşturabilir.
- `business`: kullanıcı hesabı, işletme çalışma alanı, ücretsiz abonelik ve
  `admin` üyeliği tek işlem içinde oluşturulur.

Kayıt seçimi kullanıcıyı kalıcı olarak sınırlamaz; kaynakların ne zaman
oluşturulacağını belirleyen ilk kurulum tercihidir.

İşletme kaydında işletme adı, sektör, şehir ve E.164 biçiminde telefon numarası
zorunludur. Ücretsiz yapay zekâ hakları başlangıçta kapalıdır:

1. kullanıcı e-postasını doğrular;
2. işletme yöneticisi telefonunu doğrular;
3. doğrulanmış telefon daha önce ücretsiz işletme hakkı almamışsa abonelik
   `pending_verification` durumundan `active` durumuna geçer;
4. telefonun açık değeri denetim kaydına yazılmaz; ücretsiz hak talebi gizli
   anahtarla üretilmiş hash üzerinden tekilleştirilir. Bu kalıcı kimlik anahtarı
   JWT imzalama anahtarından ayrıdır ve JWT anahtarı döndürülürken değiştirilmez.

E-posta ve telefon kodları tek kullanımlı, süreli ve kullanıcı başına saatte en
fazla üç istekle sınırlıdır. Ekip üyesi yeni ücretsiz kota üretmez ve e-postasını
doğrulamadan davet kabul edemez.

Kayıt çiftliği riskini azaltmak için SMTP e-posta doğrulaması, Netgsm OTP,
Cloudflare Turnstile, IP/cihaz bazlı hız sınırı ve yapılandırılabilir geçici
e-posta alan adı filtresi birlikte kullanılır. IP ve cihaz sinyalleri açık halde
değil, HMAC özeti olarak tutulur. Cihaz kimliği değiştirilebilir olduğundan tek
başına güvenilir kimlik sayılmaz; telefon doğrulaması ve ücretsiz hak talebiyle
birlikte değerlendirilir.

## Ekip rolleri

| Rol | Yetki |
|---|---|
| `admin` | Ekip, plan, ayarlar ve tüm işletme verileri; aynı anda tek kişi |
| `editor` | Ortak ürün ve kampanyaları görme, ekleme ve düzenleme |
| `viewer` | Ortak ürün, analiz, kampanya ve sonuçları yalnızca görüntüleme |

## Teknoloji yönü

| Katman | Seçim | Gerekçe |
|---|---|---|
| Backend API | FastAPI | Optimizasyon modülüyle aynı Python ekosistemi ve otomatik OpenAPI dokümantasyonu |
| Veri erişimi | SQLModel / SQLAlchemy | Aynı modellerle doğrulama ve ilişkisel veritabanı erişimi |
| Geliştirme veritabanı | SQLite | Hesap veya sunucu gerektirmeden yerel test |
| Çevrim içi veritabanı | PostgreSQL | Merkezi servis, ilişkisel veri ve ileride satır seviyesinde işletme ayrımı |
| Kimlik doğrulama | E-posta/şifre ve JWT | Web ile mobilin aynı oturumu güvenli biçimde kullanabilmesi |
| Web ve mobil istemci | Expo Router / React Native | İşletme sahibine aynı akışı Android, iOS ve web üzerinde sunabilme |

Bulut sağlayıcısı henüz seçilmemiştir. Uygulama `DATABASE_URL` benzeri ortam
ayarlarıyla sağlayıcıdan bağımsız tutulacaktır.

## Sonraki kararlar

1. PostgreSQL ve ürün görselleri için çevrim içi sağlayıcı.
2. MVP'de premium geçişinin yönetici onayıyla mı, gerçek ödemeyle mi olacağı.
3. Hizmet kesintisi, veri dışa aktarma ve hesap kapatma davranışları.
