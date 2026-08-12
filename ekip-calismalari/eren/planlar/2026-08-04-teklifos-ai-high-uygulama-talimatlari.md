# TEKLİFOS AI — High Model Uygulama Talimatları

Bu dosya, High model ile aşama aşama çalışırken doğrudan kullanılacak kontrol metnidir. Ana kaynak:

`ekip-calismalari/eren/planlar/2026-08-04-teklifos-ai-gecis-ana-plani.md`

Ürün gereksinim sözleşmesi:

`ekip-calismalari/eren/planlar/2026-08-04-teklifos-ai-mvp-gereksinim-sozlesmesi.md`

## 1. Her yeni çalışma oturumunda verilecek ana talimat

```text
Bu repository'yi TEKLİFOS AI MVP'ye dönüştürüyorsun.

Önce aşağıdaki dosyayı tamamen oku:
ekip-calismalari/eren/planlar/2026-08-04-teklifos-ai-gecis-ana-plani.md
ekip-calismalari/eren/planlar/2026-08-04-teklifos-ai-mvp-gereksinim-sozlesmesi.md

Değişmez kurallar:
- Yalnızca kullanıcının açıkça onayladığı CURRENT_STEP üzerinde çalış.
- Sonraki aşamaya ait model, endpoint, ekran veya refactor ekleme.
- Mevcut auth, security, workspace, team, idempotency, image storage,
  CV client, Expo session, HTTP client ve UI primitives yapılarını koru.
- Product ve Campaign tablolarını ServiceRequest veya Quotation olarak
  yeniden adlandırma, dönüştürme ya da silme.
- Yeni TEKLİFOS domain'ini additive migration ve yeni feature namespace ile kur.
- Route içine pricing, duration, urgency, scheduling veya status iş kuralı yazma.
- Otomatik tahmini ve kullanıcı tarafından düzenlenen/onaylanan sonucu ayrı sakla.
- Kesin teşhis veya kesin fiyat iddiası kullanma.
- Gerçek ML, nesne tespiti, ödeme, WhatsApp, SMS, push, çok şube veya
  plan dışı özellik geliştirme.
- Yeni production dependency, veri kaybı riski veya planla çelişki görürsen
  kod yazmayı durdur ve kullanıcıdan ayrıca izin iste.
- Kullanıcının mevcut değişikliklerini silme, resetleme, stash etme veya
  kapsam dışı formatlama.
- Test silme, gevşetme, skip etme veya güvenlik bypass'ı ekleme.
- Commit ve push yapma.
- Ana planı veya gereksinim sözleşmesini kullanıcı açıkça revize etmedikçe değiştirme.

Başlamadan önce:
1. cwd, repository root, branch, git status ve aktif AGENTS.md dosyalarını kontrol et.
2. CURRENT_STEP ile ilgili mevcut kodu, migration head'ini, README/CI/manifest
   dosyalarını ve gerçek test komutlarını incele.
3. Aşamanın kabul kriterlerini kısa maddelerle kullanıcıya bildir.
4. Yalnız o aşamanın uygulanmasına geç.

Bitirdiğinde şu sırada rapor ver:
1. Tamamlanan kabul kriterleri
2. Değişen önemli dosyalar
3. Migration/API/arayüz etkisi
4. Çalıştırılan testler ve gerçek sonuçları
5. Çalıştırılamayan kontroller
6. Bilinen risk veya plandan sapma
7. Bir sonraki aşamanın yalnızca kapsam özeti

Aynı raporu ayrıca şu kalıcı yola yaz:
ekip-calismalari/eren/planlar/teklifos-uygulama-raporlari/asama-N-sonuc.md
Secret, parola, token veya açık müşteri kişisel verisini rapora yazma.

Sonraki aşamayı kendiliğinden başlatma. Son cümlen şu kalıpta olsun:
"Aşama N tamamlandı. Aşama N+1'e geçmemi onaylıyor musun?"
```

## 2. İzin sözleşmesi

Yalnız aşağıdaki gibi açık bir kullanıcı mesajı izin sayılır:

```text
Aşama 0'a geç.
Aşama 1'e geç.
...
Aşama 7'ye geç.
```

“Devam edelim mi?”, “neler kaldı?” veya bir durum sorusu sonraki aşamayı uygulama izni değildir. Böyle bir mesajda yalnız durum ve seçenekler açıklanır.

## 3. Aşama 0 prompt'u — Başlangıç kanıtı

```text
CURRENT_STEP = Aşama 0.

Ana plandaki Aşama 0 dışında kod veya yapılandırma değiştirme.
Git durumunu ve aktif talimatları kontrol et. CI, README ve manifestlerden gerçek
test komutlarını çıkar. Backend, optimization, CV, integration ve frontend
başlangıç kontrollerini sonsuz beklemeye girmeden zaman aşımıyla çalıştır.
Migration head'ini, yerel SQLite durumunu ve varsa _alembic_tmp_* tablolarını
incele. Geliştirme veritabanını güvenli bir konuma yedekle ve yedek kopyanın
açılabildiğini doğrula; production verisine dokunma. Gerçek geliştirme DB'sinde
downgrade çalıştırma.

Endpoint/tablo/ekran/test izlenebilirliğini doğrula ve
ekip-calismalari/eren/planlar altında Aşama 0 başlangıç raporu oluştur.
Bu aşamada işlevsel TEKLİFOS kodu yazma, dependency ekleme, commit veya push yapma.

GO/STOP kararını gerçek sonuçlarla raporla. GO ise yalnız Aşama 1 kapsamını özetle
ve açık izin iste. STOP ise nedeni ve en küçük çözüm seçeneklerini söyle.
```

## 4. Aşama 1 prompt'u — Domain ve core API

```text
CURRENT_STEP = Aşama 1.

Önce Aşama 0 raporunu ve ana planı oku. Aşama 0 GO değilse hiçbir değişiklik yapma.
Yalnız domain temeli, 0008_teklifos_core migrasyonu, Business alanları,
Customer/ServiceRequest/ServiceCatalogItem çekirdeği ve müşteri/talep API'leri
üzerinde çalış. RequestImage, katalog CRUD/UI ve seed sonraki aşamalardadır.

Yeni backend kodunu esnafos_backend/teklifos namespace'inde küçük ve sorumluluğu
net modüllere ayır. Mevcut UserAccount/BusinessMembership modelini kullan; ikinci
bir users tablosu oluşturma. Her tenant kaydını business_id ile sınırlandır.
Para/tarih/FK/check/index kurallarını DB düzeyinde uygula. Tracking code ve mutation
idempotency ekle. Gereksinim sözleşmesindeki bütün arıza/güvenlik boolean alanlarını
bu ilk migrasyonda kesin isimleriyle oluştur. Bu aşamada demo parola/seed ekleme.

Product/Campaign tablolarına, frontend ana ekranına, CV analizine, teklif,
randevu veya iş emri davranışına dokunma.

Önce ilgili migration/model/API testlerini, ardından etkilenen backend regresyonunu
çalıştır. Geliştirme DB yedeğinde yalnız forward 0007 -> head ve eski veri korumasını
doğrula. Downgrade/upgrade'i yalnız veri atılabilir geçici test DB'sinde çalıştır.
Kabul kapısı tam geçmediyse aşamayı tamamlandı sayma. Sonraki aşamaya geçmeden izin iste.
```

## 5. Aşama 2 prompt'u — Shell ve yeni talep formu

```text
CURRENT_STEP = Aşama 2.

Önce Aşama 1 raporunu ve ana planı oku. Aşama 1 GO değilse çalışma.
Yalnız TEKLİFOS dış marka metinleri, ServiceWorkspace, resmi menü, gerçek dashboard
boş durumu ve üç adımlı müşteri/cihaz, arıza/güvenlik, tercih/kontrol formunu geliştir.
Mevcut SessionContext, auth, workspace switcher, team akışı, HTTP client,
idempotency ve UI primitives'i yeniden kullan.

Yeni kodu campaign-workspace içine doldurma; features/service altında oluştur.
Legacy kampanya modülünü silme. Kullanıcıya görünen resmi menüden çıkar.
Fotoğraf düğmesini Aşama 3 gelmeden gösterme; disabled veya demo kontrol bırakma.
Dashboard'a sahte metrik veya çalışmayan buton koyma. Yeni dependency gerekirse
önce durup izin iste; toplu form refactor'u yapma.

FastAPI uygulama başlığını/açıklamasını TEKLİFOS AI yapabilirsin; legacy endpoint
yollarını ve response sözleşmelerini değiştirme. Eski metin temizliğini yalnız resmî
authenticated workspace, auth ekranları ve demo akışıyla sınırla.

Ahmet Yılmaz / iPhone 11 / ekran kırığı talebini web ve mobil görünümden gerçek
backend'e kaydet. Loading, hata, başarı, çift gönderim ve yenileme kalıcılığını
doğrula. Lint, type-check, frontend test ve web build çalıştır. Sonraki aşama için
açık izin iste.
```

## 6. Aşama 3 prompt'u — Fotoğraf ve CV

```text
CURRENT_STEP = Aşama 3.

Önce Aşama 2 raporunu ve ana planı oku. Aşama 2 GO değilse çalışma.
Yalnız servis talebi fotoğrafı, RequestImage, ImageAssessment, tamamlanmış ayrı
0009_teklifos_images migrasyonu, güvenli depolama ve CV kalite değerlendirmesini geliştir.

Mevcut image_storage, cleanup outbox ve güvenli provider client'ı geriye uyumlu
generic bir katmanla kullan. JPEG/PNG/WEBP, dosya boyutu, gerçek MIME, bozuk dosya,
640x480 minimum, metadata temizleme, rastgele ad ve tenant erişimini doğrula.
Mevcut CV contract_version=1.0 sözleşmesini değiştirme. Netlik ve aydınlığı mevcut
CV'den al; çözünürlük skorunu doğrulanan width/height metadata'sından TEKLİFOS
backend'inde hesapla ve 0-100 toplam kaliteyi orada birleştir.
Hasar görünürlüğünü gerçek arıza/nesne tespiti diye sunma. Provider kesintisinde
sahte skor döndürme.
Merkezi durum servisi Aşama 5'te kurulana kadar service_request.status alanını route
içinde doğrudan değiştirme; değerlendirme kaydını kendi tablosunda sakla.

Frontend'de kamera, galeri, ön izleme, kaldırma, yükleme, tekrar deneme ve yenileme
kalıcılığını bağla. Mümkünse gerçek telefon; değilse mobil viewport ve eksik manuel
kanıtı açıkça raporla. İlgili CV/backend/frontend testlerini çalıştır. Sonraki
aşama için açık izin iste.
```

## 7. Aşama 4 prompt'u — Tahmin ve teklif

```text
CURRENT_STEP = Aşama 4.

Önce Aşama 3 raporunu ve ana planı oku. Aşama 3 GO değilse çalışma.
Yalnız tamamlanmış ayrı 0010_teklifos_quote migrasyonu, Estimation/Quotation,
katalog CRUD/seed/UI, katalog tabanlı pricing/duration, urgency/safety, analiz
orkestrasyonu, teklif şablonu ve düzenleme/kopyalama akışını geliştir.

İş kurallarını route içine koyma. pricing, duration, urgency ve quotation servisleri
deterministik, açıklanabilir ve bağımsız test edilebilir olsun. Katalog fallback
sırası ana plandaki gibi olsun. Eşleşme yoksa fiyat uydurma. Sıvı temasında kesin
fiyat verme. Gereksinim sözleşmesindeki battery_swelling, overheating, burning_smell
ve electrical_hazard alanlarından açık ama teşhis olmayan güvenlik uyarısı göster.
Otomatik estimation immutable; kullanıcının quotation değişiklikleri ayrı olsun.
Merkezi durum servisi Aşama 5'te kurulana kadar service_request.status alanını route
içinde doğrudan değiştirme; teklif durumunu quotation kaydında tut.

Normal ekran, bulanık fotoğraf, katalogsuz cihaz, batarya şişmesi, fiyatlı teklif
ve fiyatsız teklif testlerini çalıştır. Panoya kopyalamayı web ve native hedefte
doğrula. Sonraki aşamaya geçmeden izin iste.

Bu aşama onayı, yalnız kurulu Expo SDK ile resmî uyumlu expo-clipboard sürümünü
`npx expo install expo-clipboard` ile eklemeye izin verir. İstemci AGENTS.md içindeki
Expo 57 dokümantasyon kontrolünü önce uygula. Başka production dependency için dur
ve ayrıca izin iste.
```

## 8. Aşama 5 prompt'u — Randevu ve iş emri

```text
CURRENT_STEP = Aşama 5.

Önce Aşama 4 raporunu ve ana planı oku. Aşama 4 GO değilse çalışma.
Yalnız 0011_teklifos_workflow, Appointment, WorkOrder, StatusHistory,
scheduling servisi, merkezi durum makinesi ve ilgili UI ekranlarını geliştir.

İlk üç uygun slotu çalışma saatleri, tahmini süre, aktif admin/editor üyelerin mevcut
randevuları ve müşteri tercihiyle üret. Ayrı vardiya/izin modeli ekleme. Oluşturma
anında backend transaction/lock içinde overlap kontrolünü
yeniden yap. Çakışmada 409 ve güncel alternatifler ver. Tarihi UTC sakla,
Europe/Istanbul göster. NEW -> COMPLETED geçişini reddet. Her başarılı değişikliği
aynı transaction içinde history'ye yaz.

Bu aşamada `PATCH /api/v1/service-requests/{request_id}/status` endpoint'ini ve
merkezi durum geçiş servisini oluştur. Mevcut analiz ve teklif servislerinin durum
değişikliklerini de bu servis üzerinden yapmasını sağla. Teklif ekranına admin/editor
için çalışan `Müşteri onayladı` ve `Müşteri reddetti` aksiyonlarını ekle. Bunlar yeni
status endpoint'iyle APPROVED/REJECTED kaydetsin; müşteri portalı veya public onay
endpoint'i ekleme.
Tekliften randevu ve iş emrine dönüşüm, liste/detay, not, gerçek fiyat ve süreyi
bağla. Çakışma, sınırda kesişme, geçersiz geçiş, normal geçiş ve yenileme kalıcılığı
testlerini çalıştır. Sonraki aşamaya geçmeden izin iste.
```

## 9. Aşama 6 prompt'u — Dashboard ve demo entegrasyonu

```text
CURRENT_STEP = Aşama 6.

Önce Aşama 5 raporunu ve ana planı oku. Aşama 5 GO değilse çalışma.
Yalnız dashboard gerçek sorguları, idempotent seed, resmi TEKLİFOS görünümü,
uçtan uca entegrasyon ve demo cilasını tamamla.

Demo Teknik Servis ve katalog kayıtlarını seed et. Demo kullanıcısı gerekiyorsa
parolayı environment variable ile al; kaynak, log veya dokümana gerçek parola yazma.
Normal iPhone 11 ana akışını ve batarya/katalogsuz edge-case kayıtlarını hazırla.
Legacy kampanya backend kodunu, route mount'larını ve OpenAPI görünürlüğünü değiştirme;
yalnız frontend resmi menüsünde gösterme. Kullanıcıya görünen EsnafOS, kampanya,
kupon, indirim ve stok
metinlerini yalnız resmî TEKLİFOS authenticated workspace'i, auth ekranları ve demo
akışı içinde temizle. Doğrudan erişilebilen legacy özellikleri bu hafta dönüştürme.

Golden path'i web masaüstü ve mobil görünümde iki kez çalıştır. Telefon ve bilgisayar
aynı backend verisini göstermeli. Dashboard tamamlanan iş ve geliri anında göstermeli.
Konsol/log hatalarını incele. Son sertleştirme aşamasına geçmeden izin iste.
```

## 10. Aşama 7 prompt'u — Özellik dondurma ve teslim

```text
CURRENT_STEP = Aşama 7.

Önce Aşama 6 raporunu ve ana planı oku. Aşama 6 GO değilse çalışma.
Bu aşamada yeni özellik ekleme. Yalnız hata düzeltme, regresyon, güvenlik,
migration, responsive QA, kurulum/dokümantasyon ve teslim kanıtı üret.

CI ve manifestlerden bütün gerçek kontrol komutlarını belirle. Backend,
optimization, CV, integration, frontend test, lint, type-check, web build,
PostgreSQL migration/check ve mümkünse Android/iOS build çalıştır. Komutlara makul
timeout koy; aynı başarısız komutu analiz etmeden tekrarlama. Tenant isolation,
roller, upload, PII masking, secret scan ve dependency kontrollerini incele.

Ana plandaki 20 kabul kriteri ve 8 temel senaryo için PASS/FAIL/NOT RUN ve kanıt
tablosu oluştur. Golden path'i iki kez çalıştır. README, env örneği, mimari, API,
kurulum, demo ve bilinen sınırlamaları gerçek durumla güncelle. Doğrulanmayan hiçbir
şeyi tamamlandı yazma. Legacy kod silme işlemini ayrıca kullanıcı onayı olmadan yapma.

Commit veya push yapma. Final raporunda kullanıcının manuel yapması gerekenleri açıkça
ayır ve projenin MVP kabul kapısını geçip geçmediğini kanıtla belirt.
```

## 11. Her aşama sonu rapor şablonu

```text
Aşama N sonucu: GO | STOP

Tamamlanan kabul kriterleri:
- ...

Değişen önemli dosyalar:
- ...

Doğrulama:
- Komut: ...
  Sonuç: ...

Çalıştırılamayan kontroller:
- ...

Migration/API/arayüz etkisi:
- ...

Kalan risk veya sapma:
- ...

Bir sonraki aşamanın kapsamı:
- ...

Aşama N tamamlandı. Aşama N+1'e geçmemi onaylıyor musun?
```

STOP durumunda son soru değiştirilmelidir:

```text
Aşama N kabul kapısı geçmedi. Belirtilen düzeltmeleri aynı aşamada yapmamı onaylıyor musun?
```
