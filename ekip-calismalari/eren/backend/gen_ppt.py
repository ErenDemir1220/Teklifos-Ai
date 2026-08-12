import os
from pptx import Presentation
from pptx.util import Inches, Pt

prs = Presentation()

def add_title_slide(title, subtitle):
    slide_layout = prs.slide_layouts[0]
    slide = prs.slides.add_slide(slide_layout)
    slide.shapes.title.text = title
    slide.placeholders[1].text = subtitle

def add_bullet_slide(title, points):
    slide_layout = prs.slide_layouts[1]
    slide = prs.slides.add_slide(slide_layout)
    slide.shapes.title.text = title
    tf = slide.placeholders[1].text_frame
    for point in points:
        p = tf.add_paragraph()
        p.text = point
        p.level = 0
    if len(tf.paragraphs) > len(points):
        p = tf.paragraphs[0]
        p.text = points[0]
        for idx, point in enumerate(points[1:]):
            tf.paragraphs[idx+1].text = point

def add_two_column_slide(title, left_title, left_points, right_title, right_points):
    slide_layout = prs.slide_layouts[3]
    slide = prs.slides.add_slide(slide_layout)
    slide.shapes.title.text = title
    
    left_tf = slide.placeholders[1].text_frame
    left_tf.paragraphs[0].text = left_title
    left_tf.paragraphs[0].font.bold = True
    for pt in left_points:
        p = left_tf.add_paragraph()
        p.text = pt
        p.level = 1

    right_tf = slide.placeholders[2].text_frame
    right_tf.paragraphs[0].text = right_title
    right_tf.paragraphs[0].font.bold = True
    for pt in right_points:
        p = right_tf.add_paragraph()
        p.text = pt
        p.level = 1

add_title_slide("TEKLİFOS AI — 4. Hafta ve Final", "30 Temmuz – 5 Ağustos 2026")

add_bullet_slide("Bu hafta nasıl ilerledim?", [
    "Projeyi 7 aşamalı katı bir planla EsnafOS'tan TEKLİFOS AI MVP'sine çevirdim",
    "Müşteri kabulü, CV arıza analizi, randevu ve iş emri akışını kurdum",
    "Merkezi durum makinesiyle işin (IN_PROGRESS, COMPLETED) takibini sağladım",
    "Gerçek verilerle beslenen TEKLİFOS Dashboard modülünü tamamladım",
    "Backend (149), CV (47), Optimizasyon (30), Entegrasyon (2) ve Frontend (27) testlerini %100 geçirdim",
    "PII maskeleme, Tenant İzolasyonu ve Secret Scan güvenlik denetimlerini temizledim",
    "Mobil ve Web arayüzünü Expo Export ile canlıya çıkmaya hazır hale getirdim",
    "MVP kabul kriterlerinin tamamını (20/20) ve 8 temel senaryoyu başarıyla doğruladım"
])

add_bullet_slide("Haftaya Üç Temel Hedefle Başladım", [
    "01 - RİSKSİZ PIVOT (DÖNÜŞÜM)\\nEski kampanya motorunu kırmadan ve veri kaybı yaşamadan TEKLİFOS teknik servis akışına güvenle geçiş yapmak.",
    "02 - UÇTAN UCA SERVİS SÜRECİ\\nMüşteri kaydı -> Fotoğraf analizi (CV) -> Tahmin -> Teklif -> Randevu -> İş Emri döngüsünü tamamlamak.",
    "03 - GÜVENLİK, TEST VE TESLİMAT\\n%100 Test kapsayıcılığını koruyarak (255 test), güvenlik denetimlerini tamamlayıp projeyi canlıya hazır bir MVP olarak teslim etmek."
])

add_two_column_slide(
    "30 Temmuz – 5 Ağustos: Pivot ve MVP Teslimi",
    "1-4 AŞAMALAR (Domain & CV Entegrasyonu)",
    [
        "TEKLİFOS veritabanı şeması ve migrationları eklendi.",
        "Müşteri ve Talep API'leri tenant izole olarak bağlandı.",
        "Güvenli fotoğraf yükleme ve Ethem'in CV skorlama servisi eklendi.",
        "Katalog eşleşmesi, fiyat/süre tahmini ve risk analizi yapıldı."
    ],
    "5-7 AŞAMALAR (Randevu, Dashboard & Teslim)",
    [
        "Çakışmasız 3 alternatif randevu öneren algoritma yazıldı.",
        "Talep durum makinesi (Workflow) ve iş emri geçmişi eklendi.",
        "Gerçek zamanlı metrik ve ciro gösteren Dashboard geliştirildi.",
        "255 Python/TS testi, lint, build ve secret scan ile MVP donduruldu."
    ]
)

add_two_column_slide(
    "Bu Hafta Beş Risk Grubuyla Karşılaştım",
    "Karşılaştığım Durumlar",
    [
        "Son hafta projenin tamamen şekil değiştirmesi kod kırılma riski yarattı.",
        "Eski tabloların silinmesi veri kaybı ve geriye dönük uyumsuzluk getirebilirdi.",
        "Teknisyen randevularında saat çakışmaları mükerrer iş oluşturabilirdi.",
        "Yapay zeka analizlerinin donması veya katalogsuz cihazlar akışı tıkayabilirdi.",
        "Farklı işletmelerin müşteri verilerinin birbirine karışma riski vardı."
    ],
    "Olası Etkiler",
    [
        "MVP canlıya çıkamadan eski çalışan sistem de bozulabilirdi.",
        "Demo esnasında çakışan randevular veya veri ihlalleri yaşanabilirdi.",
        "Katalog dışı cihazlarda sistem 500 hatası verip kilitlenebilirdi."
    ]
)

add_two_column_slide(
    "Sorunları İzole Mimari ve Durum Makineleriyle Çözdüm",
    "MİMARİ VE VERİ",
    [
        "Eski kampanya (legacy) kodunu silmek yerine gizleyerek Regression riskini sıfırladım.",
        "Tüm yeni routerlara context.business_id zorunluluğu getirerek Tenant izolasyonunu kesinleştirdim."
    ],
    "AKIL VE GÜVENLİK",
    [
        "Randevularda çakışma (409) tespit edildiğinde alternatif boş slotlar öneren algoritma yazdım.",
        "Katalogsuz ve problemli fotoğraflarda 'Manual Review' akışını devreye sokarak sistemi korudum.",
        "Tam 255 adet otomatik test ile tüm senaryoları kanıtladım."
    ]
)

add_bullet_slide("Haftayı (ve Stajı) Üç Somut Çıktı Grubuyla Kapattım", [
    "01 - ÇALIŞAN UÇTAN UCA MVP\\nMüşteri kaydından işin tamamlanmasına ve ciroya yansımasına kadar tüm akışı kapsayan çalışan TEKLİFOS AI uygulaması.",
    "02 - %100 TEST VE GÜVENLİK\\n149 Backend, 47 CV, 30 Optimization, 2 Integration, 27 Frontend Testi + Sıfır Güvenlik İhlali (Bandit/Pip Check temiz).",
    "03 - KUSURSUZ DEMO ORTAMI\\nKurulum talimatları güncellenmiş README, örnek verileri saniyeler içinde kuran güvenli seed scripti ve asama-7-sonuc.md raporu."
])

add_bullet_slide("Mevcut Durum: TEKLİFOS AI MVP Canlıda", [
    "Dört haftalık stajın sonuna geldik. Projeyi bir fikir ve dağınık gereksinimler bütünü olarak devraldık, bugün ise çalışan, güvenli ve test edilmiş bir SaaS ürününe dönüştürdük.",
    "",
    "Tamamlananlar:",
    "✓ Modüler React/Expo istemcisi ve FastAPI backend",
    "✓ Gerçek zamanlı CV (Bilgisayarlı Görü) arıza analiz entegrasyonu",
    "✓ İş emri, randevu, teklif ve fiyat katalog yönetimi",
    "✓ Bütünleşik güvenlik (Role-based access, tenant isolation, PII masking)",
    "✓ 20/20 Kabul kriteri ve 8 zorunlu senaryonun tamamının doğrulanması"
])

add_title_slide("Stajı Başarıyla Tamamladık", "Teşekkürler!\\n\\nEren - EsnafOS / TEKLİFOS AI")

output_path = r'C:\Users\erend\Projeler\EsnafOS-AI\ekip-calismalari\eren\sunumlar\4. Hafta - TEKLIFOS AI - Staj Ilerlemesi (Final).pptx'
prs.save(output_path)
print(f'Successfully generated {output_path}')