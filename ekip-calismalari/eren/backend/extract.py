from pptx import Presentation
import sys
import os

files = [
    r'C:\Users\erend\Projeler\EsnafOS-AI\ekip-calismalari\eren\sunumlar\1. Hafta - EsnafOS AI - Staj Ilerlemesi.pptx',
    r'C:\Users\erend\Projeler\EsnafOS-AI\ekip-calismalari\eren\sunumlar\2. Hafta - EsnafOS AI - Staj Ilerlemesi.pptx',
    r'C:\Users\erend\Projeler\EsnafOS-AI\ekip-calismalari\eren\sunumlar\3. Hafta - EsnafOS AI - Staj Ilerlemesi.pptx'
]

with open('sunum_icerikleri.txt', 'w', encoding='utf-8') as f:
    for file_path in files:
        f.write(f'\\n--- Extracting {os.path.basename(file_path)} ---\\n')
        try:
            prs = Presentation(file_path)
            for i, slide in enumerate(prs.slides):
                f.write(f'Slide {i+1}:\\n')
                for shape in slide.shapes:
                    if hasattr(shape, 'text'):
                        f.write(shape.text + '\\n')
        except Exception as e:
            f.write(f'Error: {e}\\n')
