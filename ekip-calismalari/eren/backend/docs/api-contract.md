# İlk REST API Sözleşmesi

Temel adres: `/api/v1`

## Uygulanan uçlar

| Yöntem | Uç | Amaç |
|---|---|---|
| `GET` | `/health` | Servisin çalıştığını doğrular |
| `POST` | `/api/v1/auth/register` | Bireysel hesap veya işletme yöneticisi kaydı oluşturur; gerektiğinde CAPTCHA ister |
| `POST` | `/api/v1/auth/login` | E-posta/şifre ile JWT üretir |
| `POST` | `/api/v1/auth/verification/email/request` | Süreli e-posta doğrulama tokenı üretir |
| `POST` | `/api/v1/auth/verification/email/confirm` | E-posta sahipliğini doğrular |
| `POST` | `/api/v1/auth/verification/phone/request` | Süreli telefon doğrulama kodu üretir |
| `POST` | `/api/v1/auth/verification/phone/confirm` | Telefonu doğrular ve uygun ücretsiz planı etkinleştirir |
| `GET` | `/api/v1/account/me` | Kullanıcıyı ve katıldığı çalışma alanlarını getirir |
| `GET` | `/api/v1/account/usage` | Planı, limitleri ve ortak kullanım sayılarını getirir |
| `GET` | `/api/v1/business/settings` | Seçili işletmenin genel kâr ve otomatik indirim varsayılanlarını getirir |
| `PATCH` | `/api/v1/business/settings` | Genel kampanya varsayılanlarını yalnız yönetici yetkisiyle günceller |
| `GET` | `/api/v1/plans` | Ücretsiz ve premium plan faydalarını listeler |
| `POST` | `/api/v1/products` | Seçili çalışma alanına ürün ekler; `Idempotency-Key` ile ağ tekrarlarında aynı ürünü döndürür |
| `GET` | `/api/v1/products` | İşletmenin ürünlerini listeler |
| `GET` | `/api/v1/products/{id}` | İşletmeye ait tek ürünü getirir |
| `PATCH` | `/api/v1/products/{id}` | Ürün alanlarını günceller |
| `DELETE` | `/api/v1/products/{id}` | Ürünü siler |
| `POST` | `/api/v1/campaigns/recommend` | Kayıtlı üründen ana öneri ve en fazla iki alternatif üretir; istemcinin `Idempotency-Key` başlığı ağ tekrarlarında aynı sonucu döndürür |
| `GET` | `/api/v1/campaigns` | Planın geçmiş süresi içinde kampanya kararlarını listeler |
| `POST` | `/api/v1/campaigns/{id}/selection` | Ana sistem önerisini veya sıralı bir alternatifi kalıcı son karar olarak seçer |
| `POST` | `/api/v1/campaigns/{id}/override` | Yeni kota tüketmeden bilinçli manuel kararı kaydeder; sistem önerisini korur |
| `POST` | `/api/v1/campaigns/{id}/publish` | Uygulanabilir kararı yayınlar; değişmeyen QR ve normal bağlantıyı döndürür |
| `GET` | `/api/v1/campaigns/{id}/publication` | Yayın durumu, link, QR adresi ve kanal metinlerini getirir |
| `POST` | `/api/v1/campaigns/{id}/redemptions` | Zorunlu `Idempotency-Key` ile `redeem` veya `reverse` işlemini güvenli biçimde uygular |
| `GET` | `/api/v1/campaigns/{id}/performance` | Görüntülenme, kullanım, satış ve ciro özetini getirir |
| `PATCH` | `/api/v1/campaigns/{id}/performance` | Gerçek satış adedi, ciro ve performans notunu kaydeder |
| `GET` | `/api/v1/public/coupons/{code}` | Giriş gerektirmeyen müşteri kuponunu getirir |
| `POST` | `/api/v1/public/coupons/{code}/view` | `X-Visitor-ID` ve IP'nin HMAC özetleriyle pencere içinde tekil görüntülenmeyi sayar |
| `GET` | `/api/v1/public/coupons/{code}/qr.png` | Normal kupon bağlantısını içeren PNG QR görselini döndürür |
| `GET` | `/api/v1/team` | Çalışma alanındaki aktif üyeleri listeler |
| `POST` | `/api/v1/team/invitations` | Yönetici adına token ve `/invite/{token}` bağlantısı oluşturur; `Idempotency-Key` ile aynı davet güvenle tekrar alınabilir |
| `GET` | `/api/v1/team/invitations` | Yalnız yönetici için süresi dolmamış bekleyen davetleri, token veya bağlantıyı açmadan listeler |
| `DELETE` | `/api/v1/team/invitations/{id}` | Bekleyen daveti iptal eder ve ilgili bağlantıyı geçersiz hâle getirir |
| `POST` | `/api/v1/team/invitations/accept` | Gövdedeki `token` ile daveti kabul eder; token URL erişim loglarına girmez |
| `PATCH` | `/api/v1/team/members/{user_id}` | Aktif üyeyi düzenleyici veya görüntüleyici rolüne geçirir |
| `DELETE` | `/api/v1/team/members/{user_id}` | Yöneticinin üye erişimini kaldırmasını sağlar |
| `POST` | `/api/v1/team/admin-transfer` | Yöneticiliği başka üyeye devreder |
| `GET` | `/api/v1/activity?limit=50&offset=0` | Plan geçmişi sınırında kalan hareketleri sayfalı getirir |

Ürün ve kampanya uçları JWT gerektirir. Kullanıcının tek çalışma alanı varsa otomatik
seçilir; birden fazlaysa `X-Business-ID` başlığı zorunludur.

Kampanya ayarları `isteğe özel değer → ürüne özel değer → işletme geneli`
önceliğiyle çözülür. Genel işletme ayarlarını tüm üyeler okuyabilir; havuzdaki
tüm yeni kampanya kararlarını etkilediği için yalnızca yönetici değiştirebilir.
Ürün ayarları temizlendiğinde karar tekrar genel işletme değerlerine düşer.

Kampanya önerisi için kullanıcının e-postası ve işletme yöneticisinin telefonu
doğrulanmış, aboneliğin de aktif olması gerekir. İstek ürün fiyatı veya maliyeti
almaz; yalnızca `product_id` gönderilir ve finansal veriler seçili işletmenin
kayıtlı ürününden okunur. Hazır karar aylık kampanya kotasını tüketir. Eksik AI
çıktısıyla dönen uygulanamaz `preview` sonucu kotayı tüketmez ve kampanya olarak
kaydedilmez.

Görüntü ve ML entegrasyon alanları tipli ve boyut sınırlıdır; en fazla 20 zaman
adayı kabul edilir. İstemcinin bu alanları doğrudan göndermesine yalnızca açıkça
etiketlenmiş `demo_mode=true` isteğinde izin verilir; demo modu production
ortamında tamamen reddedilir. Normal istekte backend kayıtlı ürün görselini CV
servisine, doğrulanmış CV sonucunu da ürün ve kampanya tercihleriyle ML servisine
gönderir. Servis kapalıysa, erişilemiyorsa veya sözleşme dışı yanıt verirse sahte
veri üretilmez; uygulanamaz `preview` döner ve kalıcı kampanya oluşmaz. Canlı
HTTP sınırı `integration/provider-contracts.md` belgesinde tanımlıdır. Hazır bir demo kararı
görsel analiz verisi içeriyorsa hem kampanya önerisi hem görsel analiz kotasını
tüketir. Tüm HTTP istek gövdeleri ayrıca `ESNAFOS_MAX_REQUEST_BODY_BYTES`
sınırına tabidir.

Yanıt sözleşmesi:

- `system_recommendation`: sistemin ana önerisi;
- `alternative_recommendations`: farklı satış fiyatı üreten sıralı iki seçenek;
- `main_recommendation_metrics`: sonradan alternatif veya override seçilse bile
  ana öneriye ait özgün skor ve tahmini ek ciro;
- `final_decision`: kullanıcı override etmediyse ana öneri, ettiyse manuel karar;
- `demo_mode`: sonucun kontrollü sunum verisinden üretildiğini gösteren etiket;
- `analysis_sources`: CV ve ML girdilerinin canlı servis, demo veya güvenli ön
  izleme durumlarından hangisinden geldiğini gösterir;
- `warnings`: kâr sınırı, eksik veri ve override uyarıları.

Lego girdi ve çıktı örnekleri `integration/sample-json` klasöründedir.

Hazır kampanya yanıtı kalıcı kaydın `campaign_id` değerini de içerir. Ön izleme
kalıcı olmadığı için bu alanı içermez. Geçmiş yanıtında yeniden hesaplama için
saklanan dahili motor girdileri istemciye gönderilmez.

Yayınlama yalnızca `admin` veya `editor` rolünde ve `can_apply=true` olan son
kararda yapılır. Aynı kampanyayı yeniden yayınlamak aynı kodu döndürür ve ikinci
aktif QR hakkı tüketmez. Aktif ve planlanmış kampanyalar birlikte plan limitine
dahildir. Ücretsiz planda sınır 1, premium planda 20'dir. Anonim uçlar yalnızca
tahmin için gerekli olmayan kupon alanlarını açar; ürün maliyeti, kullanıcı veya
işletme iç verileri yayınlanmaz.

QR ve normal bağlantı aynı `/coupon/{code}` web sayfasına gider. QR okunamadığı
durumda bağlantı doğrudan kopyalanıp paylaşılabilir. Kupon `scheduled`, `active`
ve `ended` durumlarını hesaplanan kampanya tarihlerine göre döndürür. Yalnızca
`active` kupon için kasada kullanım artırılabilir; geri alma sayacı sıfırın altına
indiremez. Satış ve ciro MVP'de manuel girilir, her değişiklik hareket kaydına
yazılır.

Kupon görüntüleme olayları ham IP veya ziyaretçi kimliği saklamaz. Aynı kampanya,
ziyaretçi ve zaman penceresi veritabanı benzersizlik kuralıyla bir kez sayılır;
aynı IP özetinden kimlik döndürme saldırıları ayrıca pencere başına kaynak limiti
ve `429 Retry-After` ile sınırlandırılır. QR PNG çıktısı API sürecinde önbelleğe
alınır. Kasadaki kullanım değişikliklerinde aynı `Idempotency-Key` tekrar
gönderilirse sayaç ve hareket kaydı ikinci kez artırılmaz.

Ürün oluşturma, kampanya önerisi ve ekip daveti istemcileri her mantıksal işlem için en az 16
karakterlik bir `Idempotency-Key` gönderir. Yanıt alınamazsa aynı anahtar tekrar
kullanılır; başarılı veya kesin bir `4xx` yanıttan sonra anahtar temizlenir.
Backend aynı anahtarın farklı bir istek gövdesiyle kullanılmasını `409` ile
reddeder. Ürün oluşturma anahtarı işletme ve kullanıcıyla kapsamlanır; ilk istek
`201`, güvenli tekrar saklanan ilk yanıtla `200` döner. Erişim tokenı yenilense,
ürün güncellense veya ürün silinse bile aynı istek yeniden ürün oluşturmaz ve ürün
limiti ikinci kez tüketilmez.

Aktif ekip üyesinin rolünü yalnız yönetici değiştirebilir. Yönetici hesabı rol
güncelleme veya üye çıkarma uçlarıyla düşürülemez; bunun için doğrulanmış ve
aktif işletmede açık yöneticilik devri kullanılır. Aynı rolün tekrar yazılması
ikinci hareket kaydı oluşturmaz.

Bekleyen davet listesi, davet tokenını ve tam bağlantıyı hiçbir zaman dönmez;
bunlar yalnız yeni davetin oluşturulduğu yanıtta paylaşım amacıyla görünür.
İptal edilen davet kabul edilemez ve artık ekip kapasitesini tüketmez. Listeleme
ve iptal işlemleri yalnız doğrulanmış aktif işletme yöneticisine açıktır.

## Sonraki uçlar

| Yöntem | Uç | Amaç |
|---|---|---|
| `POST` | `/api/v1/businesses` | Bireysel kullanıcının daha sonra işletme kurmasını sağlar |

Davet e-postası gönderimi henüz bağlı değildir. MVP geliştirme ortamında davet
tokenı API yanıtında döner; e-posta servisi eklendiğinde aynı token bağlantı
olarak gönderilecektir.

Doğrulama uçları geliştirme modunda kodu yanıtta döndürür. `providers` modunda
e-posta bağlantısı SMTP ile, telefon kodu Netgsm OTP ile gönderilir ve kod
yanıtta dönmez.

Kayıt isteği isteğe bağlı `X-Device-ID` başlığı ve `captcha_token` alanını kabul
eder. `risk` modunda IP veya cihaz eşiği aşıldığında token yoksa `428` ve
`CAPTCHA_REQUIRED` kodu döner; istemci Turnstile bileşenini gösterip yeni bir
tokenla tekrar dener. Kesin hız sınırı aşıldığında `429` döner. Ham IP ve cihaz
kimliği saklanmaz. Geçici e-posta alan adları `422` ile reddedilir.

`ESNAFOS_TRUST_PROXY_HEADERS=true` yalnızca doğrudan bağlanan ters proxy
adresleri `ESNAFOS_TRUSTED_PROXY_IPS` içinde IP veya CIDR olarak tanımlandığında
kullanılabilir. Allowlist dışındaki bağlantıların `X-Forwarded-For` başlığı yok
sayılır. Güvenilir bir bağlantıda zincir sağdan sola çözülür ve ilk güvenilmeyen
adres istemci kabul edilir; böylece istemcinin başa eklediği sahte değer kaynak
IP'nin yerini alamaz. Her ara proxy allowlist içinde olmalı ve standart ekleme
veya güvenli yeniden yazma davranışı göstermelidir. `CF-Connecting-IP`, genel bir
yük dengeleyiciden istemci tarafından aynen geçirilebileceği için kabul edilmez.
