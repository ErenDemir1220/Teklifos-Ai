# -*- coding: utf-8 -*-
import os
from pptx import Presentation

file_path = r'C:\Users\erend\Projeler\EsnafOS-AI\ekip-calismalari\eren\sunumlar\4. Hafta - TEKLIFOS AI - Staj Ilerlemesi (Final).pptx'
prs = Presentation(file_path)

def force_replace_title(slide, old_text, new_text):
    if hasattr(slide.shapes, 'title') and slide.shapes.title:
        if old_text in slide.shapes.title.text:
            slide.shapes.title.text = new_text

def force_replace_anywhere(slide, replacements):
    for shape in slide.shapes:
        if not hasattr(shape, 'text_frame'): continue
        full_text = shape.text
        for old_txt, new_txt in replacements.items():
            if old_txt in full_text:
                for p in shape.text_frame.paragraphs:
                    # sometimes text is split across runs, replacing in p.text is safer for structure
                    # but pptx p.text setter clears runs. It's ok for these specific subtitle texts
                    if old_txt in p.text:
                        p.text = p.text.replace(old_txt, new_txt)
                    else:
                        for r in p.runs:
                            if old_txt in r.text:
                                r.text = r.text.replace(old_txt, new_txt)

# Slide 6
force_replace_title(prs.slides[5], "Sorunları Modüler Mimari ve Entegrasyonlarla Çözdüm", "Sorunları İzole Mimari ve Durum Makineleriyle Çözdüm")

# Slide 9
force_replace_title(prs.slides[8], "Mevcut Durum: Modüler Mimari ve Entegre Servisler Hazır", "Mevcut Durum: TEKLİFOS AI MVP Canlıda")
force_replace_anywhere(prs.slides[8], {
    "Temiz, modüler frontend/backend mimarisi; entegre CV mikroservisi ve full-stack demo ortamı hazır.": "Proje dağınık gereksinimlerden, test edilmiş ve çalışan bir SaaS ürününe dönüştürüldü.",
    "Gerçek ML servisi (Beyza) bağlandığında tam uçtan uca akış tamamlanmış olacak.": "Müşteri kabul, CV analiz, teklif ve iş emirleri hazır durumda."
})

# Slide 10
force_replace_title(prs.slides[9], "Üçüncü Haftayı Tamamladım; Sırada Final Demo ve Production", "Stajı Başarıyla Tamamladık; Teşekkürler!")
force_replace_anywhere(prs.slides[9], {
    "Stajın 3. haftasında modüler mimari kuruldu, CV mikroservisi entegre edildi ve 164 test doğrulandı.": "Dört haftalık serüvenin sonunda TEKLİFOS AI MVP'si canlıya hazır hale geldi.",
    "Sıradaki hedef, Beyza'nın ML servisini bağlayıp Lego demosu ile stajı tamamlamak.": "Tüm ekibe ve destekleyenlere teşekkür ederim. — Eren",
    "Bundan Sonra": "Gelecek Planları",
    "04. Hafta — Beyza ML Entegrasyonu": "Makine Öğrenmesi (ML) Entegrasyonu",
    "ML modelinin canlı endpoint bağlantısının tamamlanması.": "Gerçek model ile kural tabanlı tahmin yerine yapay zeka çıkarımı.",
    "04. Hafta — Lego Demo Provası": "Fiziksel Cihaz Testleri",
    "Gerçek ürün, CV/ML skorları, kampanya önerisi ve QR akışının demosu.": "Geliştirilen uygulamanın sahada teknisyenler tarafından denenmesi.",
    "04. Hafta — Final Dokümantasyon": "Production Dağıtımı",
    "Staj final raporu, production kontrolleri ve bitiş sunumu.": "PostgreSQL migration ve canlı ortam (production) yapılandırması."
})

prs.save(file_path)
print("Patch applied successfully.")