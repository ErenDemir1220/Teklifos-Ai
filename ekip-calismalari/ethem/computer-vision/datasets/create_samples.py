"""
Kalibrasyon veri seti icin sentetik ornek gorseller olusturur.
Bu gorseller gercek urun fotograflari yerine gecmez,
sadece skorlama altyapisini test etmek icin kullanilir.
"""

import argparse
import csv
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageDraw, ImageFilter

from esnafos_cv.analysis import analyze_image
from esnafos_cv.schemas import AnalysisMode


SAMPLES_DIR = Path(__file__).resolve().parent.parent / "datasets" / "samples"
SYNTHETIC_SCORES_FILE = (
    Path(__file__).resolve().parent.parent
    / "datasets"
    / "synthetic-scores.csv"
)

LABEL_FIELDS = [
    "image_id", "category", "source",
    "light", "sharpness", "background", "visibility", "framing", "overall",
    "reviewer",
    "algorithm_version",
    "cv_light_score", "cv_sharpness_score", "cv_background_score",
    "cv_visibility_score", "cv_framing_score", "cv_quality_score",
    "notes",
]


def _save(img, name, category, source, labels, rows):
    filepath = SAMPLES_DIR / f"{name}.png"
    try:
        img.save(filepath, "PNG")
        result = analyze_image(img, AnalysisMode.DETAILED)
    finally:
        img.close()

    row = {
        "image_id": name,
        "category": category,
        "source": source,
        **labels,
        "reviewer": "auto-synthetic",
        "algorithm_version": result.algorithm_version,
        "cv_light_score": result.light_score,
        "cv_sharpness_score": result.sharpness_score,
        "cv_background_score": result.background_score,
        "cv_visibility_score": result.product_visibility_score,
        "cv_framing_score": result.framing_score,
        "cv_quality_score": result.photo_quality_score,
        "notes": "",
    }
    rows.append(row)
    print(f"  [+] {name}.png -> quality={result.photo_quality_score}")


def _write_rows(
    output_file: Path,
    rows: list[dict[str, object]],
) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(
            "w",
            newline="",
            encoding="utf-8",
            dir=output_file.parent,
            prefix=output_file.name + ".",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            writer = csv.DictWriter(temporary, fieldnames=LABEL_FIELDS)
            writer.writeheader()
            writer.writerows(rows)
            temporary_path = Path(temporary.name)
        temporary_path.replace(output_file)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def create_samples(*, overwrite: bool = False):
    if SYNTHETIC_SCORES_FILE.exists() and not overwrite:
        raise FileExistsError(
            f"{SYNTHETIC_SCORES_FILE} zaten var. "
            "Sentetik çıktıyı bilinçli yenilemek için --overwrite kullanın."
        )
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    rows = []

    # 1. Iyi urun - beyaz arka plan, ortada koyu nesne
    img = Image.new("RGB", (400, 400), (245, 245, 245))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((100, 80, 300, 320), radius=15, fill=(40, 60, 120))
    _save(img, "good_product_01", "Genel", "sentetik",
          {"light": "good", "sharpness": "sharp", "background": "clean",
           "visibility": "clear", "framing": "good", "overall": "good"}, rows)

    # 2. Karanlik gorsel
    img = Image.new("RGB", (400, 400), (15, 15, 15))
    ImageDraw.Draw(img).rectangle((120, 100, 280, 300), fill=(35, 25, 25))
    _save(img, "dark_01", "Genel", "sentetik",
          {"light": "bad", "sharpness": "blurred", "background": "clean",
           "visibility": "unclear", "framing": "bad", "overall": "bad"}, rows)

    # 3. Asiri pozlama
    img = Image.new("RGB", (400, 400), (250, 250, 250))
    ImageDraw.Draw(img).rectangle((100, 80, 300, 320), fill=(240, 235, 230))
    _save(img, "overexposed_01", "Genel", "sentetik",
          {"light": "bad", "sharpness": "sharp", "background": "clean",
           "visibility": "unclear", "framing": "medium", "overall": "bad"}, rows)

    # 4. Bulanik gorsel
    base = Image.new("RGB", (400, 400), (245, 245, 245))
    ImageDraw.Draw(base).rounded_rectangle((100, 80, 300, 320), radius=15, fill=(40, 60, 120))
    img = base.filter(ImageFilter.GaussianBlur(radius=8))
    base.close()
    _save(img, "blurry_01", "Genel", "sentetik",
          {"light": "good", "sharpness": "blurred", "background": "clean",
           "visibility": "clear", "framing": "good", "overall": "medium"}, rows)

    # 5. Karmasik arka plan
    img = Image.new("RGB", (400, 400), (200, 180, 160))
    draw = ImageDraw.Draw(img)
    colors = [(255,80,80),(80,255,80),(80,80,255),(255,255,80),(255,80,255),(80,255,255)]
    for i, c in enumerate(colors):
        x, y = (i % 3) * 130 + 10, (i // 3) * 200 + 10
        draw.rectangle((x, y, x+110, y+170), fill=c)
    draw.rectangle((140, 140, 260, 260), fill=(30, 30, 30))
    _save(img, "complex_bg_01", "Genel", "sentetik",
          {"light": "good", "sharpness": "sharp", "background": "complex",
           "visibility": "clear", "framing": "good", "overall": "medium"}, rows)

    # 6. Kotu kadraj - urun kosede
    img = Image.new("RGB", (400, 400), (240, 240, 240))
    ImageDraw.Draw(img).rectangle((0, 0, 80, 100), fill=(30, 50, 120))
    _save(img, "bad_framing_01", "Genel", "sentetik",
          {"light": "medium", "sharpness": "sharp", "background": "clean",
           "visibility": "partial", "framing": "bad", "overall": "bad"}, rows)

    # 7. Orta kalite - hafif karanlik, orta kontrast
    img = Image.new("RGB", (400, 400), (160, 160, 165))
    draw = ImageDraw.Draw(img)
    draw.rectangle((110, 90, 290, 310), fill=(90, 70, 60))
    _save(img, "medium_quality_01", "Genel", "sentetik",
          {"light": "medium", "sharpness": "sharp", "background": "medium",
           "visibility": "partial", "framing": "good", "overall": "medium"}, rows)

    # 8. Cok kucuk urun - gorunurluk dusuk
    img = Image.new("RGB", (400, 400), (230, 230, 230))
    ImageDraw.Draw(img).rectangle((185, 185, 215, 215), fill=(50, 50, 80))
    _save(img, "tiny_product_01", "Genel", "sentetik",
          {"light": "good", "sharpness": "sharp", "background": "clean",
           "visibility": "unclear", "framing": "medium", "overall": "medium"}, rows)

    # 9. Buyuk urun - neredeyse tum kareyi kapliyor
    img = Image.new("RGB", (400, 400), (245, 245, 245))
    ImageDraw.Draw(img).rectangle((10, 10, 390, 390), fill=(60, 40, 100))
    _save(img, "oversized_product_01", "Genel", "sentetik",
          {"light": "good", "sharpness": "sharp", "background": "clean",
           "visibility": "clear", "framing": "bad", "overall": "medium"}, rows)

    # 10. Iyi isik, iyi kadraj, farkli renk urun
    img = Image.new("RGB", (400, 400), (250, 248, 240))
    draw = ImageDraw.Draw(img)
    draw.ellipse((120, 100, 280, 300), fill=(200, 50, 30))
    _save(img, "good_product_02", "Genel", "sentetik",
          {"light": "good", "sharpness": "sharp", "background": "clean",
           "visibility": "clear", "framing": "good", "overall": "good"}, rows)

    _write_rows(SYNTHETIC_SCORES_FILE, rows)

    print(f"\n  {len(rows)} gorsel ve etiket olusturuldu.")
    print(f"  Gorseller: {SAMPLES_DIR}")
    print(f"  Sentetik skorlar: {SYNTHETIC_SCORES_FILE}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Sentetik CV regresyon örneklerini üretir."
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Var olan sentetik skor dosyasını bilinçli olarak yeniler.",
    )
    arguments = parser.parse_args()
    print("Kalibrasyon veri seti olusturuluyor...\n")
    create_samples(overwrite=arguments.overwrite)
    print("\nTamamlandi.")
