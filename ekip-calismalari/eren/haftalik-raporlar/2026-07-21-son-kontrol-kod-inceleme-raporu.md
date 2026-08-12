# Son Kontrolden Sonraki Kod İnceleme Raporu

Tarih: 21 Temmuz 2026  
İnceleme sahibi: Eren tarafı  
Referans commit: `ada23a8` (`origin/main` ile aynı durum)  
İncelenen kapsam: Referans commit sonrasındaki çalışma ağacı değişiklikleri  
İnceleme türü: Kod değiştirmeden; güvenlik, doğruluk, veri bütünlüğü, istemci,
migrasyon ve test denetimi

## 1. Kısa sonuç

Kod derleniyor ve mevcut otomatik kontrollerin tamamı geçiyor. Buna rağmen
testlerin henüz kapsamadığı doğrulanmış davranış sorunları var. Bu nedenle mevcut
değişiklikler için “hatasız ve production'a hazır” sonucu verilemez.

- P0, yani şu anda doğrulanmış kritik veri sızıntısı veya yetki atlama bulunmadı.
- Public kullanıma veya gerçek ML/CV sağlayıcılarına geçmeden önce çözülmesi gereken
  3 adet P1 engel bulundu.
- Migrasyon, analiz tutarlılığı, dış servis maliyeti ve hata yönetimiyle ilgili
  10 adet P2 sorun bulundu.
- Kayıt doğruluğu ve sürdürülebilirlikle ilgili P3 iyileştirmeler belirlendi.
- Mevcut işletme/rol izolasyonu, dosya türü doğrulaması, imzalı görsel erişimi ve
  sağlayıcı yanıt sözleşmesi genel olarak doğru kurulmuş.

Önerilen karar: Bu sürüm yerel demo geliştirmesine devam etmek için uygundur;
fakat P1 maddeleri çözülmeden public kayıt + gerçek provider modu açılmamalıdır.
P2 maddeleri de `0006` migrasyonu production verisine uygulanmadan önce
tamamlanmalıdır.

## 2. Son kontrolden sonra yapılanlar

Referans commit sonrasında 24 izlenen dosyada değişiklik ve 7 yeni kaynak/migrasyon
dosyası bulunuyordu. Başlıca eklenen parçalar şunlardır:

- JPEG, PNG ve WebP ürün görseli yükleme, doğrulama, yeniden kodlama ve yerel
  saklama akışı;
- değişmez ürün görsel sürümleri ve her üçüncü değişiklikte gelecekte kullanılacak
  analiz hakkı politikası;
- yetkili uygulama içi görsel sunumu ve CV servisi için kısa ömürlü HMAC imzalı
  görsel adresi;
- hızlı/detaylı ürün analizi, provider/cache/preview davranışı;
- `analysis_runs`, `analysis_usage_ledger` ve kampanya-analiz bağlantısı;
- kalıcı ve sayfalı ürün analiz geçmişi;
- varsayılan kapalı, açık onaylı ve geri alınabilir model geliştirme izni;
- Expo web/mobil uygulamasında galeri, kamera, görsel ön izleme, analiz modu,
  analiz sonucu/geçmişi ve izin ekranı;
- `0006_analysis_lifecycle` Alembic migrasyonu ve ilgili dokümantasyon.

## 3. Çalıştırılan doğrulamalar

| Kontrol | Sonuç |
|---|---|
| Backend unittest | 101/101 geçti |
| Optimizasyon ve sözleşme testleri | 30/30 geçti |
| Python toplamı | 131/131 geçti |
| Python 3.12 `compileall` | Geçti |
| `pip check` | Bozuk bağımlılık yok |
| Bandit, 7.201 satır backend kodu | Orta/yüksek bulgu yok |
| `pip-audit --skip-editable` | Bilinen açık yok |
| Expo lint | Geçti |
| TypeScript `tsc --noEmit` | Geçti |
| `expo install --check` | SDK 57 bağımlılıkları uyumlu |
| `npm audit --omit=dev --audit-level=moderate` | 0 açık |
| Expo web production export | Geçti |
| Android Hermes export | Geçti |
| iOS Hermes export | Geçti |
| SQLite Alembic `upgrade -> check -> downgrade -> upgrade` | Geçti |
| `git diff --check` | Boşluk hatası yok; yalnız normal CRLF uyarıları var |
| Mojibake/bozuk Türkçe karakter taraması | Eren kaynaklarında eşleşme yok |
| Yaygın özel anahtar/token deseni taraması | Eşleşme yok |

İlk yerel Android/iOS Hermes denemesi Windows sandbox çalıştırma iznine takıldı.
Aynı komutlar normal çalıştırma izniyle tekrarlandığında iki paket de başarıyla
üretildi; bu proje kodu hatası değildir.

Bu turda doğrulanamayanlar:

- `0006` migrasyonunun gerçek PostgreSQL 16 üzerinde upgrade/downgrade çalışması;
- henüz mevcut olmayan gerçek Beyza/Ethem ML ve CV servisleriyle uçtan uca akış;
- fiziksel Android/iOS cihazında kamera/galeri izinleri ve yavaş ağ senaryosu;
- çok sunuculu deployment ve harici nesne depolama davranışı.

GitHub CI, push sonrasında PostgreSQL 16, Python 3.10/3.12, güvenlik taramaları ve
tüm Expo exportlarını yeniden çalıştırmalıdır. CI yeşil olmadan migrasyon merge
edilmemelidir.

## 4. Önem derecesi

- **P0:** Aktif veri sızıntısı, yetki atlama veya geri döndürülemez ağır kayıp.
- **P1:** Public kullanım, production migrasyonu veya provider açılışından önce
  mutlaka çözülmesi gereken engel.
- **P2:** Demo akışını her zaman durdurmaz; fakat doğruluk, maliyet, kayıt veya
  güvenilirlik sorunu oluşturur. Production öncesi çözülmelidir.
- **P3:** Bugünkü MVP'yi durdurmayan fakat veri kalitesini veya bakımı iyileştiren
  iş.

## 5. Doğrulanmış bulgular

### F-01 — P1 — İzin eski politikadan yeni politikaya otomatik taşınıyor

Kanıt:

- `backend/src/esnafos_backend/routers/privacy.py:28-35,73-86`
- `backend/src/esnafos_backend/privacy_service.py:45-50`
- `backend/src/esnafos_backend/schemas.py:407-418`
- `app/client/src/api/client.ts:429-437`

`_consent_read`, son olay eski bir politika için verilmiş olsa bile yalnız kararın
`granted` olmasına bakıyor; yanıtı ise daima güncel politika, metin ve kapsamlarla
üretiyor. `training_consent_is_granted` da sürüm, metin özeti ve kapsam eşitliğini
kontrol etmiyor. İstemci POST ederken kullanıcının okuduğu `policy_version` veya
metin özetini göndermiyor.

Hedefli kontrolde `eski-surum` olayına rağmen API okuması `granted=true`, güncel
`2026-07-21-v1` ve güncel kapsamları döndürdü. Ayrıca GET ile POST arasındaki bir
deploy, kullanıcının görmediği yeni metne onay olayı yazabilir.

Etkisi: Şu an yalnız v1 bulunduğu için günlük demo hemen bozulmaz. İlk politika
veya kapsam güncellemesinde hukuki onayın anlamı bozulur. İkincil model geliştirme
verisi kullanılmadan önce çözülmesi zorunludur.

Gerekli yön:

- GET yanıtında sürümle birlikte `notice_sha256` veya imzalı bir izin belirteci
  dönülmeli.
- POST, kullanıcının okuduğu beklenen sürüm/özeti taşımak zorunda olmalı; güncel
  değer değişmişse `409 CONSENT_POLICY_CHANGED` dönmeli.
- Geçerli izin yalnız son olay `granted` ve sürüm + metin özeti + kapsamlar güncel
  politika ile aynıysa true olmalı.
- Politika değişince izin varsayılan kapalı/yenileme gerekli görünmeli.
- Sürüm yükseltme ve GET–POST deploy yarışı test edilmeli.

### F-02 — P1 — İşletme başına toplam görsel depolama sınırı yok

Kanıt:

- `backend/src/esnafos_backend/request_limits.py:26-73`
- `backend/src/esnafos_backend/routers/products.py:327-399,688-716`
- `backend/src/esnafos_backend/product_image_service.py:82-117`

Sekiz MB dosya ve yaklaşık dokuz MB istek sınırı yalnız tek isteği koruyor. Bir
işletmenin toplam byte miktarı, ürün başına sürüm sayısı veya dakikalık upload
sayısı sınırlandırılmıyor. Tekilleştirme yalnız o anda güncel olan aynı SHA-256
içeriğini engelliyor. Farklı iki görsel sırayla yüklenerek sınırsız dosya ve DB
satırı üretilebilir; eski sürümler ürün silinene kadar tutuluyor.

Etkisi: Public self-registration hedefinde düşük bariyerli, kimliği doğrulanmış
bir admin/editor yerel diski ve veritabanını doldurabilir. Decode/store işlemi
workspace kilidinden önce olduğu için paralel istekler I/O baskısını da büyütür.

Gerekli yön:

- Doğrulanmış hesap/aktif workspace şartı upload ucunda açıkça uygulanmalı.
- Plan bazlı toplam byte, ürün başına saklanan sürüm ve kullanıcı/workspace rate
  limiti tanımlanmalı.
- Kota rezervasyonu transaction ve workspace kilidi içinde atomik yapılmalı.
- Eski, referanssız dosyalar için saklama süresi; orphan tarayıcı ve silme kuyruğu
  oluşturulmalı.
- Paralel uploadların kotayı aşamadığını doğrulayan test eklenmeli.

### F-03 — P1 — Harici `image_url` gerçek CV servisi için SSRF sınırı oluşturuyor

Kanıt:

- `backend/src/esnafos_backend/schemas.py:285,297-305,318,330-338`
- `backend/src/esnafos_backend/image_storage.py:222-224`
- `backend/src/esnafos_backend/analysis_service.py:149-176`

Harici görsel adresi yalnız trim ve uzunluk kontrolünden geçiyor; sonra CV
payloadına aynen ekleniyor. CV servisi sözleşme gereği bu URL'yi indirirse bir
editor localhost, RFC1918, `169.254.169.254`, IPv6 özel adresi, redirect veya DNS
rebinding ile CV ağından blind SSRF denemesi yapabilir.

Etkisi: CV servisi henüz bu repoda olmadığı ve varsayılan mod `disabled` olduğu
için bugün çalışan bir exploit doğrulanmadı. Bu, `providers` modu açılmadan önce
çözülmesi gereken bir entegrasyon güvenlik kapısıdır.

Tercih edilen yön: Provider'a yalnız backend'in doğrulayıp yeniden kodladığı
yüklemeler için üretilen kısa ömürlü storage URL'si verilmeli. Harici URL desteği
kalacaksa indirme katmanında HTTPS-only, tüm non-global IP'lerin reddi, DNS/IP
pinning, redirect kapatma veya her hopta tekrar doğrulama, egress firewall ve
byte/MIME/decode sınırı birlikte uygulanmalı. Yalnız `HttpUrl` tipi kullanmak SSRF
koruması değildir.

### F-04 — P2 — `0006` mevcut ürün görsellerini başlangıç sürümüne taşımıyor

Kanıt:

- `backend/migrations/versions/0006_analysis_lifecycle.py:19-97`
- `backend/src/esnafos_backend/product_image_service.py:43-56`

`0005` veritabanında `products.image_url` dolu ürünler için migrasyon başlangıç
`ProductImageVersion` satırı üretmiyor. Hedefli upgrade senaryosunda migrasyon
sonrası sürüm sayısı sıfır kaldı; analiz yapılmadan ilk görsel değiştirildiğinde
yeni görsel `v1/change0` oldu ve eski URL kayboldu.

Etkisi: Üçüncü değişiklik hakkı bir adım kayar ve mevcut görsel geçmişi eksik
başlar.

Gerekli yön: `0006` içinde mevcut `image_url` değerleri `version=1/change=0`
olarak backfill edilmeli. Migrasyon kaydında sahte bir kullanıcı üretmek yerine
nullable/sistem aktörü veya açık bir `migration` kaynağı tasarlanmalı. `0005`
fixture'ından head'e gerçek veri taşıyan regresyon testi eklenmeli.

### F-05 — P2 — Detaylı analiz, hızlı analiz önbelleğini detaylı sonuç sayıyor

Kanıt:

- `backend/src/esnafos_backend/analysis_lifecycle.py:44-64`
- `backend/src/esnafos_backend/routers/products.py:562-575`
- `backend/src/esnafos_backend/routers/campaigns.py:516-540`
- Canlı detaylı doğrulama kuralı: `analysis_service.py:179-187`

`latest_cached_image_analysis` analiz modunu dikkate almıyor. `framing_score=None`
olan başarılı bir fast sonuçtan sonra detailed provider çağrısı başarısız olursa
API `analysis_mode=detailed`, `source=cached`, `framing_score=null` ile 200
döndürüyor. Hedefli API senaryosunda tekrarlandı.

Gerekli yön: Açık bir cache uyumluluk matrisi kurulmalı. Detailed istek yalnız
detailed ve güncel sözleşmeye uygun sonucu kullanmalı; detailed sonuç fast için
kullanılacaksa bu karar ayrıca test edilmeli.

### F-06 — P2 — Stale diye reddedilen provider çağrısı denetim kaydına girmiyor

Kanıt:

- `backend/src/esnafos_backend/routers/products.py:519-557,584`
- `backend/src/esnafos_backend/routers/campaigns.py:480-511,589`

Provider çalışırken görsel veya ilgili girdi değişirse ikinci kilitte 409 dönüyor;
fakat gerçekten yapılmış dış çağrı, gecikmesi, hatası ve maliyeti için
`AnalysisRun`/ledger yazılmıyor. Hedefli yarış senaryosunda 409 sonrası run sayısı
sıfır kaldı.

Etkisi: Kullanıcının “her şeyi kaydet, daha sonra modeli geliştireyim” hedefinde
ölçüm kaybı oluşur.

Gerekli yön: Eski snapshot ile yapılan deneme `stale_input_discarded` gibi açık
bir son durumla, `charged_quantity=0`, provider latency ve kaynak bilgisiyle
kaydedilmeli; istemci yine 409 alabilir.

### F-07 — P2 — Kampanya kotası doluyken pahalı provider çağrısı yapılabiliyor

Kanıt:

- `backend/src/esnafos_backend/routers/campaigns.py:466-490,575-629`

Kampanya analizi MVP'de ücretsiz olduğunda ön kontrol, kampanya kotasını dış CV/ML
çağrılarından önce her durumda durdurmuyor. Provider ve motor çalıştıktan sonra
403 oluşabilir. Eşzamanlı istekler de aynı boş hakkı görüp gereksiz dış çağrı
yapabilir.

Gerekli yön: Kampanya önerisi hakkı, görsel analizinin ücretli/ücretsiz olmasından
bağımsız biçimde provider I/O'dan önce kontrol edilmeli ve gerekirse atomik rezerve
edilmeli. Kota dolu senaryoda provider çağrı sayısının sıfır kaldığı test edilmeli.

### F-08 — P2 — Ürün analizi snapshot'ı CV'ye gönderilen ad/kategoriyi kapsamıyor

Kanıt:

- `backend/src/esnafos_backend/analysis_service.py:170-175`
- `backend/src/esnafos_backend/routers/products.py:519,547-550,592-596`

CV payloadında ürün adı ve kategori var; fakat güncellik kontrolü yalnız
`image_url` ve görsel sürüm kimliğine bakıyor. Yavaş analiz sırasında başka editor
adı veya kategoriyi değiştirirse eski metadata ile üretilen sonuç güncel ürüne
200 ile bağlanıyor. Audit snapshot da provider'a giden adı/kategoriyi saklamıyor.

Gerekli yön: Provider'a gönderilen kanonik input; id, ad, kategori, görsel sürümü,
URL, mod ve contract sürümüyle birlikte snapshotlanmalı ve dönüşte aynı bütünlük
anahtarı tekrar doğrulanmalı.

### F-09 — P2 — Provider redirect'i Bearer tokenını başka hedefe taşıyabilir

Kanıt:

- `backend/src/esnafos_backend/analysis_service.py:80-101`

Standart `urllib` 301/302/303 yönlendirmesinde `Authorization` başlığını yeni
Request'e kopyalıyor. Başlangıç provider adresinin production'da HTTPS olması,
farklı hosta veya HTTPS'ten HTTP'ye redirect zincirini tek başına korumuyor.

Gerekli yön: Analiz adaptörü redirect'i varsayılan olarak reddetmeli. Redirect
zorunluysa yalnız aynı origin + HTTPS kabul edilmeli ve cross-origin isteğe
Authorization hiçbir zaman taşınmamalı. İkinci hedefin token görmediği otomatik
test eklenmeli.

### F-10 — P2 — Dosya temizleme hatası, commit edilmiş silmeyi 500 gösteriyor

Kanıt:

- `backend/src/esnafos_backend/routers/products.py:713-716`
- `backend/src/esnafos_backend/image_storage.py:201-206`

Ürün ve görsel DB kayıtları commit edildikten sonra dosyalar siliniyor.
`PermissionError/OSError` yakalanmıyor. Dosya silinemezse API 500 verir; oysa ürün
DB'den silinmiştir. Tekrar istek 404 olur ve locator DB'den kalktığı için orphan
dosya normal akışla bulunamaz.

Gerekli yön: Commit sonrası dosya işi güvenilir outbox/cleanup kuyruğuna yazılmalı;
başarısız silme loglanıp tekrar denenmeli. Commit edilmiş başarılı API semantiği
500'e çevrilmemeli. PermissionError ve kısmi çoklu silme test edilmeli.

### F-11 — P2 — Analiz süresi, istemci timeout'u ve tekrar güvenliği uyumsuz

Kanıt:

- `app/client/src/api/client.ts:70-73,372-407`
- `backend/src/esnafos_backend/config.py:150-158`
- `backend/src/esnafos_backend/analysis_service.py:305-337`

İstemci varsayılan olarak tüm istekleri 15 saniyede kesiyor. Kampanya analizi CV
ve ML çağrılarını sırayla yapıyor; her biri varsayılan 10 saniyeye kadar
bekleyebilir. Detaylı akış bu nedenle normal sınırlar içinde çalışırken istemcide
timeout görünebilir. Sekiz MB upload da yavaş mobil ağda 15 saniyeyi aşabilir.
Kampanya önerisinde kalıcı idempotency var; ürün analizi POST'unda yok. Timeout
sonrası ürün analizini tekrarlamak provider maliyetini ve audit satırını çoğaltır;
kullanıcı hakkı ikinci kez düşmese bile kayıt/kost bozulur.

Gerekli yön: Upload ve analiz için ayrı timeout bütçeleri kullanılmalı veya uzun
analiz `202 + job_id + polling` biçimine taşınmalı. Ürün analizi için de kalıcı
`Idempotency-Key` eklenmeli. “Sunucu commit etti, istemci yanıtı alamadı, aynı
anahtarla tekrarlandı” testi olmalı.

### F-12 — P2 — İsteğe bağlı verinin hatası ana ekranı durduruyor; detay hatası gizleniyor

Kanıt:

- `app/client/src/features/campaign/campaign-workspace.tsx:270-317`
- `app/client/src/features/campaign/campaign-workspace.tsx:344-360`

Workspace yüklemesi ürün, kullanım, kampanya, ekip, ayar ve isteğe bağlı izin
durumunu tek `Promise.all` içine koyuyor. Yalnız privacy ucu geçici hata verirse
çekirdek işletme verilerinin tamamı hydrate edilmiyor. Ürün görsel sürümü ile
analiz geçmişi de tek `Promise.all` içinde; birisi hata verince ikisi birden
atılıyor ve `.catch(() => undefined)` nedeniyle kullanıcı hata/retry görmüyor.

Gerekli yön: Çekirdek veriler ve ikincil kartlar ayrı yüklenmeli. Kısmi başarı
korunmalı; başarısız bölüm açık durum ve tekrar düğmesi göstermeli. İki API'den
yalnız birinin başarısız olduğu istemci testleri eklenmeli.

### F-13 — P2 — Ekrandaki görsel sürümü ile sunulan içerik ayrışabilir

Kanıt:

- İstemci: `campaign-workspace.tsx:1923-1934`
- Backend: `routers/products.py:405-426`
- Analiz geçmişi ekranı: `campaign-workspace.tsx:1976-2027`

İstemci ön izleme URL'sine `?v=<image_version_id>` ekliyor; backend bu parametreyi
almıyor ve daima veritabanındaki current sürümü döndürüyor. İki editor eşzamanlı
upload yaptığında ekrandaki sürüm rozeti ilk yanıtı, dosya içeriği ikinci/current
görseli gösterebilir. Ayrıca geçmiş analizde `image_version_id` mevcutken kart ve
sonuç ekranı bunu göstermiyor; yeni görsel yüklendikten sonra eski analiz güncel
görsele ait sanılabilir.

Gerekli yön: İçerik ucu açık sürüm kimliğiyle çalışmalı
(`/products/{product}/images/{version}/content`) veya istenen sürümün current
olduğunu zorunlu doğrulamalı. Analiz kartı sürüm numarasını ve “güncel/eski görsel”
durumunu göstermeli; güncel sonuç ile tüm geçmiş ayrı bölümlenmelidir.

### F-14 — P3 — EXIF dönüşünden sonra ölçüler yeniden hesaplanmıyor

Kanıt:

- `backend/src/esnafos_backend/image_storage.py:106,112,155-156`

Genişlik/yükseklik `ImageOps.exif_transpose` öncesinde okunuyor. Orientation=6
olan 64x48 JPEG hedefli testte normalize dosya 48x64 olurken metadata 64x48
kaldı. Ölçüler transpose/convert sonrasındaki görselden alınmalı; orientation 6
ve 8 testi eklenmeli.

### F-15 — P3 — Analiz geçmişi uyarı listesini kayıplı saklıyor

Kanıt:

- `backend/src/esnafos_backend/analysis_lifecycle.py:174`
- `backend/src/esnafos_backend/routers/products.py:473`

Birden fazla uyarı boşlukla tek stringe birleştiriliyor ve 500 karakterde
kesiliyor. Geçmiş ucu bunu tek elemanlı liste yapıyor. Böylece ilk POST yanıtı ile
aynı run'ın geçmiş yanıtı farklı oluyor. Uyarılar JSON listesi olarak ayrı alanda
saklanmalı ve tam round-trip testi yapılmalı.

### F-16 — P3 — `contract_version` yazılıyor fakat okurken kullanılmıyor

Kanıt:

- `backend/src/esnafos_backend/models.py:469`
- `backend/src/esnafos_backend/analysis_lifecycle.py:44-64`
- `backend/src/esnafos_backend/routers/products.py:469`

Kalıcı JSON üzerinde sürüm alanı bulunmasına rağmen cache ve history güncel
Pydantic şemasını doğrudan eski satıra uyguluyor. Gelecekte zorunlu alan eklenirse
tek eski kayıt history uçunu 500'e düşürebilir veya cache'i kullanılamaz yapabilir.
Bu bugün veri şeması değişmediği için aktif hata değildir.

Gerekli yön: Contract sürümüne göre decoder/upcaster kullanılmalı; desteklenmeyen
eski satır tüm listeyi bozmak yerine açık `unsupported_contract` durumuyla
döndürülmelidir.

## 6. Doğru kurulmuş ve korunması gereken kısımlar

- Workspace/tenant filtreleri ve rol kontrollerinde doğrulanmış çapraz işletme
  veri sızıntısı bulunmadı.
- Kritik yazma işlemlerinde rol, workspace kilidi içinde tekrar kontrol ediliyor.
- Yükleme gerçek dosya biçimi, boyut, piksel sayısı ve animasyon açısından
  doğrulanıyor; kabul edilen görsel yeniden kodlanıp metadata temizleniyor.
- Storage locator ve SHA-256 istemciye sızdırılmıyor.
- Provider görsel adresi kısa ömürlü ve HMAC imzalı; görsel yanıtlarında
  `Cache-Control: private, no-store` ve `nosniff` var.
- Provider JSON yanıtı byte sınırından ve katı Pydantic sözleşmesinden geçiyor;
  hatalı çıktı production sonucu gibi kullanılmıyor.
- Provider I/O sırasında uzun DB transactionı açık tutulmuyor ve görsel değişimi
  dönüşte kontrol ediliyor.
- Kampanya önerisi, ürün oluşturma, davet ve kupon işlemlerinde ağ tekrarına karşı
  kalıcı idempotency altyapısı bulunuyor.
- Değişen Eren kaynaklarında bozuk Türkçe karakter veya bariz özel anahtar/token
  deseni bulunmadı.

## 7. Kod hatası olmayan fakat production öncesi eksik kalanlar

1. Gerçek ML/CV servisleri henüz yok. Mevcut adapter ve sözleşmeler hazırlanmış
   olsa da gerçek servis cevabı, kimlik doğrulaması, maliyet, latency ve hata
   davranışı uçtan uca doğrulanmış değildir.
2. Görsel storage yerel disktir. Tek süreçli yerel demo için uygundur; çok sunuculu
   production'da S3/R2/MinIO benzeri ortak nesne depolama, şifreleme, yedekleme,
   yaşam döngüsü ve orphan temizleme gerekir.
3. İstemci tarafında otomatik test dosyası yok. Lint/typecheck/export derleme
   hatalarını yakalar; `Promise.all`, yarış, izin sürümü, timeout ve eski sürüm
   gösterimi gibi davranışları yakalamaz.
4. `campaign-workspace.tsx` 2.880 satırdır. Workspace yükleme, ürün/görsel,
   kampanya, ekip, izin ve yayınlama akışları ayrı hook/bölümlere ayrılmalıdır.
5. Backend geçmiş ucu sayfalı olsa da istemci yalnız son 10 kaydı alıp en fazla 5
   geçmiş kartı gösteriyor. “Daha fazla yükle” akışı daha sonra eklenmelidir.

## 8. Önerilen düzeltme sırası

1. **İzin sözleşmesi:** F-01.
2. **Public upload güvenliği:** F-02; provider açılacaksa aynı sprintte F-03 ve
   F-09.
3. **Migrasyon güvenliği:** F-04 ve gerçek PostgreSQL CI turu.
4. **Analiz doğruluğu ve kayıt:** F-05, F-06, F-07, F-08.
5. **Ağ/işlem güvenilirliği:** F-10 ve F-11.
6. **İstemci tutarlılığı:** F-12 ve F-13.
7. **Veri kalitesi:** F-14, F-15, F-16.
8. Son olarak gerçek servislerle entegrasyon testi ve fiziksel cihaz smoke testi.

Her madde ayrı küçük commit olabilir. Kullanıcı commit/push işlemini kendisi
yapacaktır.

## 9. Düşük maliyetli modelle aynı inceleme nasıl yapılır?

### 9.1 Kapsamı sabitle

Her incelemeye bir baseline commit ver. “Bütün projeyi oku” demek yerine yalnız o
committen sonraki dosyaları incelet:

```powershell
git rev-parse HEAD
git status --short
git diff --name-status <BASELINE>
git diff --stat <BASELINE>
git diff --check <BASELINE>
```

Bu raporda baseline `ada23a8` idi. Yeni düzeltmeler commit edilince sonraki
incelemenin baseline'ı o yeni commit olmalıdır.

### 9.2 Büyük metinleri modele verme

Şunları inceleme bağlamına koyma:

- `New Metin Belgesi.txt` sohbet arşivi;
- PDF ve sunumlar;
- `node_modules`, `.venv`, `.expo`, `dist`;
- değişmediyse `package-lock.json`ın tamamı;
- değişmeyen ekip arkadaşlarının klasörleri.

Önce dosya listesini ver; model yalnız riskli akışların diffini açsın:

```powershell
git diff <BASELINE> -- ekip-calismalari/eren/backend/src
git diff <BASELINE> -- ekip-calismalari/eren/backend/migrations
git diff <BASELINE> -- ekip-calismalari/eren/app/client/src
git diff <BASELINE> -- ekip-calismalari/eren/backend/tests
```

### 9.3 İncelemeyi dosya değil akış bazında yaptır

Düşük model her turda yalnız bir akışı incelesin:

1. **Yetki akışı:** request -> auth/workspace -> rol -> sorgu filtresi.
2. **Görsel akışı:** upload -> doğrulama -> storage -> DB sürümü -> sunum -> silme.
3. **Analiz akışı:** snapshot -> provider -> dönüş doğrulama -> kota -> audit.
4. **İzin akışı:** gösterilen metin -> onay POST -> version/hash -> revoke -> veri
   tüketicisi.
5. **Migrasyon akışı:** eski şema/veri -> upgrade -> model eşitliği -> downgrade.
6. **İstemci akışı:** loading -> success -> partial failure -> timeout/retry ->
   workspace/ürün değişimi.

Bu yöntem aynı kodu her ajan turunda tekrar okumayı önler.

### 9.4 Önce mekanik kontrolleri çalıştır

Model yorum yapmadan önce aşağıdaki komutların yalnız özet çıktısını kullanmalı:

```powershell
# Backend
cd ekip-calismalari\eren\backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m compileall -q src tests
.\.venv\Scripts\python.exe -m bandit -r src -ll
.\.venv\Scripts\python.exe -m pip_audit --skip-editable

# Optimizasyon
cd ..
.\backend\.venv\Scripts\python.exe -m unittest discover -s optimization\tests -p "test_*.py"

# Web/mobil istemci
cd app\client
npm.cmd run lint
npm.cmd run typecheck
npx.cmd expo install --check
npm.cmd audit --omit=dev --audit-level=moderate
npm.cmd run build:web
npx.cmd expo export --platform android --output-dir .expo/review-android
npx.cmd expo export --platform ios --output-dir .expo/review-ios
```

SQLite migrasyon turu geçici bir dosyada çalıştırılabilir:

```powershell
cd ekip-calismalari\eren\backend
$env:ESNAFOS_DATABASE_URL='sqlite:///./.review-migration.db'
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m alembic downgrade base
.\.venv\Scripts\python.exe -m alembic upgrade head
Remove-Item -LiteralPath .review-migration.db -Force
```

PostgreSQL sonucu yerel SQLite sonucu yerine geçmez; GitHub CI'daki PostgreSQL 16
job'ı ayrıca yeşil olmalıdır.

### 9.5 Düşük model için zorunlu risk kontrol listesi

Model her değişen uç için aşağıdaki sorulara kısa cevap vermeli:

- Yetki hem endpoint başında hem kritik commit öncesi güncel mi?
- Her sorguda `business_id`/tenant filtresi var mı?
- Tek istek sınırının yanında toplam kota ve rate limiti var mı?
- Ağ timeout'undan sonra aynı istek güvenle tekrar edilebilir mi?
- Dış servis çağrısından önce ücret/kota/izin kontrolü yapılıyor mu?
- Dış URL, redirect, DNS ve özel IP güvenlik sınırı oluşturuyor mu?
- Provider'a giden input tamamen snapshotlanıp dönüşte doğrulanıyor mu?
- Başarısız ve stale dış çağrı da audit kaydına giriyor mu?
- DB commit ile dosya/harici sistem değişikliği ayrışırsa nasıl toparlanıyor?
- Kalıcı JSON okunurken `contract_version` gerçekten kullanılıyor mu?
- Kullanıcının gördüğü izin metni POST sırasında aynı sürüm mü?
- `Promise.all` içindeki bir yardımcı uç bütün ekranı gereksiz yere bozuyor mu?
- Eski DB verisi migrasyonda backfill ediliyor mu?
- Mobil yavaş ağ, iptal, tekrar ve seçim değişimi test edilmiş mi?

### 9.6 Her bulgu için kanıt formatı

Düşük modelden şu beş alan olmadan bulgu kabul etme:

1. Önem: P0/P1/P2/P3.
2. Dosya ve kesin satır.
3. Tetikleme senaryosu.
4. Kullanıcı/veri/güvenlik etkisi.
5. Düzeltmeyi ispatlayacak regresyon testi.

“Bence riskli olabilir” tek başına bulgu sayılmamalı. Çalışmayan gerçek servis gibi
bilinen eksikler de aktif kod hatası diye yazılmamalı; “entegrasyon engeli” olarak
ayrılmalıdır.

## 10. Düşük modele verilecek hazır istem

```text
EsnafOS-AI reposunda yalnız Eren klasörünü ve yalnız <BASELINE_COMMIT>
sonrasındaki değişiklikleri incele. Kod değiştirme, commit veya push yapma.

Önce git status, git diff --name-status, git diff --stat ve git diff --check ile
kapsamı çıkar. AGENTS.md varsa oku. Sohbet arşivini, PDF'leri, node_modules,
.venv, .expo, dist ve değişmeyen ekip klasörlerini okuma.

Mekanik kontrolleri çalıştır: backend unittest, optimization unittest, pip check,
compileall, Bandit, pip-audit; istemcide lint, typecheck, expo install --check,
npm audit, web/Android/iOS export; migrasyonda geçici SQLite üzerinde
upgrade-check-downgrade-upgrade. PostgreSQL çalışmadıysa bunu açıkça belirt ve
başarılı varsayma.

Sonra akışları ayrı ayrı incele:
1) auth/workspace/rol,
2) görsel upload-storage-version-delete,
3) analiz snapshot-provider-kota-audit-cache,
4) model geliştirme izni version/hash/revoke,
5) 0006 eski veri backfill ve downgrade,
6) istemci partial failure-timeout-idempotency-yarış.

Her bulguyu P0-P3 ile, dosya:satır, somut tetik, etki ve gerekli regresyon testiyle
yaz. Koşullu riski doğrulanmış açık gibi sunma. Geçen testleri bulgu listesine
karıştırma. Önce bulgular, sonra geçen kontroller, sonra doğrulanamayanlar ve en
son önerilen düzeltme sırası gelsin. Yanıtı 2.500 kelimenin altında tut.
```

## 11. Sonraki incelemenin kabul ölçütü

Bu rapordaki düzeltmelerden sonra düşük model veya CI şu sonuçları kanıtlamalıdır:

- P1 bulgularının her biri için yeni regresyon testi vardır ve geçer.
- `0005` gerçek veri fixture'ı `0006`ya kayıpsız yükselir.
- Detailed istek fast-only cache'i detailed diye döndürmez.
- Kota doluyken provider çağrı sayısı sıfırdır.
- Stale provider denemesi audit kaydında görünür.
- Ürün analizi timeout sonrası aynı idempotency anahtarıyla tek run/provider işi
  üretir.
- İzin policy rollover ve GET–POST yarışı güvenli biçimde reddedilir.
- Bir yardımcı istemci ucu bozulduğunda çekirdek workspace kullanılabilir kalır.
- PostgreSQL CI, 145 Python testi, Expo lint/typecheck ve üç platform exportu
  birlikte yeşildir.

## 12. Düzeltme uygulama sonucu — 21 Temmuz 2026

Bu rapordaki F-01–F-16 maddeleri kod ve regresyon testleriyle ele alındı:

- İzin verme işlemi ekranda gösterilen güncel politika sürümü ve metin SHA-256
  özetiyle bağlandı; politika değişince eski izin geçerli sayılmıyor.
- Doğrulanmış hesap şartı ile işletme depolama, ürün sürümü ve saatlik upload
  limitleri eklendi. Provider yalnız backend yüklemesine ait imzalı adresi alıyor.
- `0006`, eski `products.image_url` kayıtlarını değişmez görsel sürümü olarak
  backfill ediyor; actor bilinmediği için bu satırlarda alan bilinçli biçimde null.
- Detailed cache uyumu, stale provider audit'i, provider öncesi kampanya kota
  rezervasyonu, kanonik ürün snapshot'ı ve redirect reddi uygulandı.
- Dosya silme kalıcı outbox üzerinden tekrar deneniyor. Ürün analizi kalıcı
  `Idempotency-Key` ile ağ timeout'u sonrasında aynı sonucu oynatıyor.
- İstemci çekirdek ve ikincil yüklemeleri ayırıyor; bölüm bazlı hata/tekrar
  gösteriyor. Upload ve analiz ayrı timeout kullanıyor, geçmiş kartlarında görsel
  sürümü ile güncel/eski durumu görünüyor.
- EXIF sonrası gerçek ölçüler kaydediliyor; uyarılar JSON listesi olarak kayıpsız
  saklanıyor; desteklenmeyen kalıcı analiz sözleşmesi history uçunu bozmuyor.

Yerel doğrulama sonucu: backend `115/115`, optimizasyon `30/30` olmak üzere
`145/145` Python testi; `pip check`, Bandit, Expo lint, TypeScript, web, Android
ve iOS production exportu geçti. SQLite migrasyonu
`upgrade -> downgrade 0005 -> upgrade` çevrimini geçti. PostgreSQL offline SQL ve
uzun Alembic revision testi geçti; gerçek PostgreSQL servisli CI turu bu yerel
ortamda çalıştırılmadı ve push sonrası CI'da ayrıca doğrulanmalıdır. Bu turdaki
`npm audit` ağ/sandbox audit endpoint erişimi nedeniyle yenilenemedi; bağımlılık
dosyalarında bu düzeltme sırasında yeni paket eklenmedi.
