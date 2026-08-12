from pptx import Presentation

file_path = r'C:\Users\erend\Projeler\EsnafOS-AI\ekip-calismalari\eren\sunumlar\4. Hafta - TEKLIFOS AI - Staj Ilerlemesi (Final).pptx'
prs = Presentation(file_path)

for i, slide in enumerate(prs.slides):
    print(f'\\n--- Slide {i+1} ---')
    for shape in slide.shapes:
        if hasattr(shape, 'text'):
            print(shape.text)
