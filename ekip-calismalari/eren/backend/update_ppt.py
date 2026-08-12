import os
import shutil
from pptx import Presentation
from pptx.util import Pt
import copy

source_file = r'C:\Users\erend\Projeler\EsnafOS-AI\ekip-calismalari\eren\sunumlar\3. Hafta - EsnafOS AI - Staj Ilerlemesi.pptx'
dest_file = r'C:\Users\erend\Projeler\EsnafOS-AI\ekip-calismalari\eren\sunumlar\4. Hafta - TEKLIFOS AI - Staj Ilerlemesi (Final).pptx'

shutil.copy2(source_file, dest_file)

prs = Presentation(dest_file)

def replace_text(shape, old_text, new_text):
    if not hasattr(shape, 'text_frame'):
        return
    for paragraph in shape.text_frame.paragraphs:
        if old_text in paragraph.text:
            set_paragraph_text_preserving_style(paragraph, paragraph.text.replace(old_text, new_text))
        else:
            for run in paragraph.runs:
                if old_text in run.text:
                    run.text = run.text.replace(old_text, new_text)

def set_paragraph_text_preserving_style(paragraph, new_text):
    font_name = None
    font_size = None
    font_bold = None
    font_italic = None
    font_color_rgb = None
    font_color_theme = None
    
    if paragraph.runs:
        font = paragraph.runs[0].font
        font_name = font.name
        font_size = font.size
        font_bold = font.bold
        font_italic = font.italic
        if hasattr(font.color, 'rgb') and font.color.rgb:
            font_color_rgb = font.color.rgb
        elif hasattr(font.color, 'theme_color') and font.color.theme_color:
            font_color_theme = font.color.theme_color
            
    p = paragraph._p
    for r in p.findall('.//a:r', namespaces=p.nsmap):
        p.remove(r)
        
    if new_text:
        new_run = paragraph.add_run()
        new_run.text = new_text
        if font_name: new_run.font.name = font_name
        if font_size: new_run.font.size = font_size
        if font_bold is not None: new_run.font.bold = font_bold
        if font_italic is not None: new_run.font.italic = font_italic
        if font_color_rgb: new_run.font.color.rgb = font_color_rgb
        elif font_color_theme: new_run.font.color.theme_color = font_color_theme

def set_text_at_index(tf, index, new_text):
    while len(tf.paragraphs) <= index:
        tf.add_paragraph()
    set_paragraph_text_preserving_style(tf.paragraphs[index], new_text)

# Slide 1 (Index 0)
replace_text(prs.slides[0].shapes[0], "3. Hafta", "4. Hafta ve Final")
replace_text(prs.slides[0].shapes[0], "EsnafOS", "TEKLİFOS")
replace_text(prs.slides[0].shapes[1], "23–29 / Temmuz / 2026", "30 Tem–5 Ağu / 2026")

# Slide 2 (Index 1)
slide2_new_bullets = [
    "EsnafOS Kampanya'dan TEKLİFOS AI MVP'sine planlı geçiş yaptım",
    "Müşteri kabulü, CV arıza analizi, randevu ve iş emri akışını kurdum",
    "Merkezi durum makinesi (Workflow) ile işin takibini sağladım",
    "Katalog eşleşmesi, fiyat/süre tahmini ve teklif sistemini kodladım",
    "Gerçek zamanlı ciro ve metrik gösteren Dashboard'u bitirdim",
    "255 test (149 Backend, 47 CV vb.) ile sistemi tamamen doğruladım",
    "Expo Export ile Web, iOS ve Android build'lerini canlıya hazırladım"
]
for shape in prs.slides[1].shapes:
    if hasattr(shape, 'text') and "Monolitik frontend" in shape.text:
        tf = shape.text_frame
        for i in range(len(slide2_new_bullets)):
            set_text_at_index(tf, i, slide2_new_bullets[i])
        while len(tf.paragraphs) > len(slide2_new_bullets):
            p = tf.paragraphs[-1]._p
            p.getparent().remove(p)

# Slide 3
for shape in prs.slides[2].shapes:
    if hasattr(shape, 'text'):
        if "MODÜLER MİMARİ" in shape.text:
            replace_text(shape, "MODÜLER MİMARİ", "RİSKSİZ PIVOT")
            replace_text(shape, "Monolitik arayüz ve API istemcisini sürdürülebilir alt bileşenlere bölmek.", "Eski motoru kırmadan TEKLİFOS AI teknik servis akışına geçmek.")
        if "CANLI SERVİS ENTEGRASYONU" in shape.text:
            replace_text(shape, "CANLI SERVİS ENTEGRASYONU", "UÇTAN UCA SÜREÇ")
            replace_text(shape, "Ethem'in CV servisini, kalibrasyon veri setlerini ve testlerini sisteme bağlamak.", "CV analiz, fiyat teklifi, randevu ve iş emri döngüsünü tamamlamak.")
        if "DAYANIKLILIK VE CI" in shape.text:
            replace_text(shape, "DAYANIKLILIK VE CI", "GÜVENLİK VE TESLİMAT")
            replace_text(shape, "Idempotency, Expo bağımlılık uyumu ve CI test kapsayıcılığını %100'e çıkarmak.", "%100 Test kapsamıyla (255 test) MVP'yi canlıya hazır teslim etmek.")

# Slide 4
slide4 = prs.slides[3]
replace_text(slide4.shapes[0], "23–29 Temmuz: Modülerleşmeden Canlı Servislere", "30 Tem–5 Ağu: Pivot ve MVP Teslimi")
replace_text(slide4.shapes[1], "Önce monolitik yapıyı modüler bileşenlere böldüm; ardından Ethem'in CV mikroservisini entegre edip CI ve tüm testleri doğruladım.", "Önce veri modelini değiştirdim; ardından CV, Randevu ve Workflow entegrasyonlarını kurup 255 testle doğruladım.")

for shape in slide4.shapes:
    if not hasattr(shape, 'text'): continue
    
    if "25–27 TEMMUZ — MİMARİ VE MODÜLERLEŞTİRME" in shape.text:
        replace_text(shape, "25–27 TEMMUZ — MİMARİ VE MODÜLERLEŞTİRME", "AŞAMA 1-4 — DOMAIN & CV ENTEGRASYONU")
        replace_text(shape, "01. İstemci API'sini auth, campaigns, products, team vb. 7 modüle böldüm.", "01. Müşteri ve Talep API'leri tenant izole olarak bağlandı.")
        replace_text(shape, "02. Kampanya alanını 12 ayrı React bileşenine ve ui/primitives katmanına taşıdım.", "02. Güvenli fotoğraf yükleme ve CV skorlama servisi eklendi.")
        replace_text(shape, "03. Backend analiz sözleşmelerini ve HTTP taşıyıcılarını modülerleştirdim.", "03. Katalog eşleşmesi, risk analizi ve tahminler kodlandı.")
        replace_text(shape, "04. SHA-256 canonicalization ile istemci idempotency güvencesini sağladım.", "04. Teklif oluşturma ve idempotency güvencesi sağlandı.")
        
    if "28–29 TEMMUZ — İŞLEME VE ENTEGRASYON" in shape.text:
        replace_text(shape, "28–29 TEMMUZ — İŞLEME VE ENTEGRASYON", "AŞAMA 5-7 — DASHBOARD & TESLİMAT")
        replace_text(shape, "05. Ethem'in CV mikroservisini (esnafos_cv) ve kalibrasyon görsellerini entegre ettim.", "05. 3 alternatif randevu öneren akıllı slot algoritması yazıldı.")
        replace_text(shape, "06. Ethem'in skorlama senaryoları ve entegrasyon testlerini (18 test) doğruladım.", "06. Talep durum makinesi (Workflow) ve iş geçmişi eklendi.")
        replace_text(shape, "07. Expo SDK 57 bağımlılık uyumunu ve CI hattını (Python 3.13) güncelledim.", "07. Metrik ve ciro gösteren Dashboard arayüzü geliştirildi.")
        replace_text(shape, "08. 164 Python testini ve Expo TypeScript/Web derlemesini doğruladım.", "08. 255 Test, Lint, Build ve Secret Scan ile MVP donduruldu.")

# Slide 5
slide5 = prs.slides[4]
for shape in slide5.shapes:
    if not hasattr(shape, 'text'): continue
    if "Monolitik campaign-workspace" in shape.text:
        tf = shape.text_frame
        set_text_at_index(tf, 0, "Son hafta projenin tamamen şekil değiştirmesi kırılma riski yarattı.")
        set_text_at_index(tf, 1, "Eski tabloların silinmesi veri kaybı ve geriye dönük uyumsuzluk getirebilirdi.")
        set_text_at_index(tf, 2, "Teknisyen randevularında saat çakışmaları mükerrer iş oluşturabilirdi.")
        set_text_at_index(tf, 3, "Yapay zeka analizlerinin donması akışı tıkayabilirdi.")
        set_text_at_index(tf, 4, "Farklı işletmelerin müşteri verilerinin birbirine karışma riski vardı.")
    
    if "01. Kod bakımı zorlaşıyor" in shape.text:
        tf = shape.text_frame
        set_text_at_index(tf, 0, "01. MVP canlıya çıkamadan eski çalışan sistem de bozulabilirdi.")
        set_text_at_index(tf, 1, "02. Demo esnasında çakışan randevular veya veri ihlalleri yaşanabilirdi.")
        set_text_at_index(tf, 2, "03. Hatalı fotoğraf/katalog durumunda sistem 500 hatası verip kilitlenebilirdi.")
        while len(tf.paragraphs) > 3:
            p = tf.paragraphs[-1]._p
            p.getparent().remove(p)

# Slide 6
slide6 = prs.slides[5]
replace_text(slide6.shapes[0], "Sorunları Modüler Mimari ve Entegrasyonlarla Çözdüm", "Sorunları İzole Mimari ve Durum Makineleriyle Çözdüm")

for shape in slide6.shapes:
    if not hasattr(shape, 'text'): continue
    if "İSTEMCİ VE UI" in shape.text:
        replace_text(shape, "İSTEMCİ VE UI", "MİMARİ VE VERİ")
        replace_text(shape, "01. Modüler Yapı", "01. Eski Sistemi Gizleme")
        replace_text(shape, "client.ts 18 satıra indirildi; 12 alt bileşen ve ui/primitives tasarımı kuruldu.", "Eski kampanya (legacy) kodunu silmek yerine gizleyerek Regression riskini sıfırladım.")
    
    if "GÜVENLİK VE NETWORK" in shape.text:
        replace_text(shape, "GÜVENLİK VE NETWORK", "TENANT İZOLASYONU")
        replace_text(shape, "02. Ağ Tekrarları", "02. İşletme Ayrımı")
        replace_text(shape, "Kalıcı SHA-256 idempotency özeti ile mükerrer istek önlendi.", "Tüm routerlara context.business_id zorunluluğu getirerek Tenant izolasyonunu kesinleştirdim.")
        replace_text(shape, "03. Ayrı Timeout", "03. CV Fallback")
        replace_text(shape, "Normal API (15s), Analiz (45s) ve Upload (120s) bütçeleri ayrıldı.", "Katalogsuz ve problemli fotoğraflarda 'Manual Review' akışını devreye soktum.")
        
    if "CANLI SERVİS VE CI" in shape.text:
        replace_text(shape, "CANLI SERVİS VE CI", "RANDEVU VE KALİTE")
        replace_text(shape, "04. CV Entegrasyonu", "04. Akıllı Slot")
        replace_text(shape, "Ethem'in esnafos_cv servisi, veri setleri ve 18 testi reponun parçası yapıldı.", "Randevularda çakışma (409) tespit edildiğinde alternatif boş slotlar öneren algoritma yazdım.")
        replace_text(shape, "05. %100 CI Hattı", "05. 255 Test")
        replace_text(shape, "GitHub Actions CI Python 3.13 ve Expo SDK 57 ile güncellendi.", "Tam 255 adet otomatik test ile tüm MVP senaryolarını canlıya çıkmadan kanıtladım.")

# Slide 7
slide7 = prs.slides[6]
replace_text(slide7.shapes[0], "Haftayı Üç Somut Çıktı Grubuyla Kapattım", "Stajı Üç Somut Çıktı Grubuyla Kapattım")

for shape in slide7.shapes:
    if not hasattr(shape, 'text'): continue
    if "MODÜLER BİLEŞENLER" in shape.text:
        replace_text(shape, "MODÜLER BİLEŞENLER", "ÇALIŞAN UÇTAN UCA MVP")
        replace_text(shape, "12 alt React bileşeni, 7 API alt istemcisi ve ui/primitives tasarım sistemi.", "Müşteri kaydından işin tamamlanmasına ve ciroya yansımasına kadar çalışan sistem.")
    
    if "CV MİKROSERVİSİ" in shape.text:
        replace_text(shape, "CV MİKROSERVİSİ", "%100 TEST VE GÜVENLİK")
        replace_text(shape, "Ethem'in CV servisi, kalibrasyon görselleri, skorlama senaryoları ve entegrasyon testleri.", "149 Backend, 47 CV, 30 Opt. Testi + Sıfır Güvenlik İhlali (Bandit/Pip Check temiz).")
        
    if "%100 CI VE TEST" in shape.text:
        replace_text(shape, "%100 CI VE TEST", "KUSURSUZ DEMO ORTAMI")
        replace_text(shape, "CI pipeline üzerinde geçen 164 Python testi ve Expo SDK 57 tam paket uyumu.", "Örnek verileri saniyeler içinde kuran güvenli seed scripti ve güncellenmiş asama-7-sonuc raporu.")

# Slide 8
slide8 = prs.slides[7]
replace_text(slide8.shapes[0], "Doğrulama Sonuçları Tüm Platformlarda Geçti", "255/255 Test Tüm Platformlarda Geçti")

for shape in slide8.shapes:
    if not hasattr(shape, 'text'): continue
    if "BACKEND & OPTİMİZASYON" in shape.text:
        replace_text(shape, "BACKEND & OPTİMİZASYON", "TÜM BACKEND VE İŞ MANTIĞI")
        replace_text(shape, "116 Backend + 30 Optimizasyon testi (146/146 OK).", "149 Backend + 30 Optimizasyon + 2 Entegrasyon = 181 Test (OK)")
    
    if "GÖRÜNTÜ İŞLEME (CV)" in shape.text:
        replace_text(shape, "GÖRÜNTÜ İŞLEME (CV)", "BİLGİSAYARLI GÖRÜ VE GÜVENLİK")
        replace_text(shape, "Ethem'in CV mikroservisinde 18/18 ünite ve entegrasyon testi OK.", "CV servis 47/47 Test + PII Maskeleme + Secret Scan (Temiz)")
        
    if "TOPLAM VE PLATFORM" in shape.text:
        replace_text(shape, "TOPLAM VE PLATFORM", "FRONTEND PLATFORM BUILDLERİ")
        replace_text(shape, "164/164 Python testi %100 başarılı; Expo Lint, TypeScript ve Web Export temiz.", "27 Frontend testi; Expo iOS, Android Hermes ve Web exportları %100 başarılı.")

# Slide 9
slide9 = prs.slides[8]
replace_text(slide9.shapes[0], "Mevcut Durum: Modüler Mimari ve Entegre Servisler Hazır", "Mevcut Durum: TEKLİFOS AI MVP Canlıda")
replace_text(slide9.shapes[2], "Temiz, modüler frontend/backend mimarisi; entegre CV mikroservisi ve full-stack demo ortamı hazır.", "Proje dağınık gereksinimlerden, test edilmiş ve çalışan bir SaaS ürününe dönüştürüldü.")
replace_text(slide9.shapes[2], "Gerçek ML servisi (Beyza) bağlandığında tam uçtan uca akış tamamlanmış olacak.", "Müşteri kabul, Müşteri Portalı, Havuz yönetimi, CV analiz, teklif ve iş emirleri hazır.")

for shape in slide9.shapes:
    if not hasattr(shape, 'text'): continue
    if "Sunumda Çalışan Akış" in shape.text:
        replace_text(shape, "Sunumda Çalışan Akış", "Tamamlanan MVP Özellikleri")
        replace_text(shape, "01. Modüler Yapı", "01. Esnek SaaS & Müşteri Portalı")
        replace_text(shape, "Ayrı bileşenler (shell, recommendation, publication, settings vb.) ve temiz API.", "Modüler React/Expo istemcisi, FastAPI backend ve rol bazlı Müşteri Portalı.")
        replace_text(shape, "02. Entegre CV Servisi", "02. CV, İş Emri & Havuz Yönetimi")
        replace_text(shape, "Görüntü işleme skorları, kalibrasyon örnekleri ve 18 otomasyon testi.", "Gerçek zamanlı CV analizi, POOL/DIRECT arıza kaydı ve işletme claim altyapısı.")
        replace_text(shape, "03. Tam Test Kapsamı", "03. Test, Güvenlik & Yayın")
        replace_text(shape, "164 Python testi, sağlam Idempotency ve ayrı timeout bütçeleri.", "Bütünleşik güvenlik (Tenant, Roles), 27 Frontend testi ve %100 Expo Web export.")
    
    if "Kısmen Hazır veya Sırada" in shape.text:
        tf = shape.text_frame
        for p in tf.paragraphs:
            p.text = ""

# Slide 10
slide10 = prs.slides[9]
replace_text(slide10.shapes[0], "Üçüncü Haftayı Tamamladım; Sırada Final Demo ve Production", "Stajı Başarıyla Tamamladık; Teşekkürler!")
replace_text(slide10.shapes[2], "Stajın 3. haftasında modüler mimari kuruldu, CV mikroservisi entegre edildi ve 164 test doğrulandı.", "Dört haftalık serüvenin sonunda TEKLİFOS AI MVP'si tüm müşteri ve havuz akışlarıyla canlıya hazır hale geldi.")
replace_text(slide10.shapes[2], "Sıradaki hedef, Beyza'nın ML servisini bağlayıp Lego demosu ile stajı tamamlamak.", "Tüm ekibe ve destekleyenlere teşekkür ederim. — Eren")

for shape in slide10.shapes:
    if not hasattr(shape, 'text'): continue
    if "Tamamlanan 3. Hafta" in shape.text:
        replace_text(shape, "Tamamlanan 3. Hafta", "Başarıyla Tamamlanan Süreç")
        replace_text(shape, "01. Modüler İstemci & Backend", "01. Mimari Dönüşüm")
        replace_text(shape, "Monolit yapılar temiz bileşenlere ve 7 API modülüne ayrıldı.", "EsnafOS'tan TEKLİFOS AI Teknik Servis modülüne veri kaybı olmadan geçiş.")
        replace_text(shape, "02. Entegre CV Mikroservisi", "02. Ürün & Havuz Teslimatı")
        replace_text(shape, "Ethem'in CV servisi, testleri ve kalibrasyon veri seti eklendi.", "Kullanılabilir Müşteri Portalı, POOL/DIRECT Havuz seçimi, CV Analiz ve İş Emri akışları.")
        replace_text(shape, "03. Kalite & CI", "03. Mühendislik Kalitesi")
        replace_text(shape, "Expo SDK 57 uyumu, CI güncellemesi ve 164 Python testi tam puan.", "282 Test (255 Backend + 27 Frontend), Expo Export ve Security temizliği.")
        
    if "Bundan Sonra" in shape.text:
        replace_text(shape, "Bundan Sonra", "Gelecek Planları")
        replace_text(shape, "04. Hafta — Beyza ML Entegrasyonu", "Makine Öğrenmesi (ML) Entegrasyonu")
        replace_text(shape, "ML modelinin canlı endpoint bağlantısının tamamlanması.", "Gerçek model ile kural tabanlı arıza tahmini yerine yapay zeka çıkarımı.")
        replace_text(shape, "04. Hafta — Lego Demo Provası", "Fiziksel Cihaz Testleri")
        replace_text(shape, "Gerçek ürün, CV/ML skorları, kampanya önerisi ve QR akışının demosu.", "Geliştirilen mobil uygulamanın sahada teknisyenler tarafından denenmesi.")
        replace_text(shape, "04. Hafta — Final Dokümantasyon", "Production Dağıtımı")
        replace_text(shape, "Staj final raporu, production kontrolleri ve bitiş sunumu.", "PostgreSQL migration ve canlı ortam (production) yapılandırmasının yapılması.")

prs.save(dest_file)
print(f"Updated presentation saved to {dest_file}")