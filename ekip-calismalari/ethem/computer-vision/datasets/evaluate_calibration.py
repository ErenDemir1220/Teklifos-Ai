"""Evaluate CV score bands against independently reviewed product photos."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from pathlib import Path

from esnafos_cv.analysis import analyze_image
from esnafos_cv.image_fetcher import decode_image
from esnafos_cv.schemas import AnalysisMode


LABEL_ORDER = {
    "light": {"bad": 0, "medium": 1, "good": 2},
    "sharpness": {"blurred": 0, "partly_blurred": 1, "sharp": 2},
    "background": {"complex": 0, "medium": 1, "clean": 2},
    "visibility": {"unclear": 0, "partial": 1, "clear": 2},
    "framing": {"bad": 0, "medium": 1, "good": 2},
    "overall": {"bad": 0, "medium": 1, "good": 2},
}
SCORE_ATTRIBUTES = {
    "light": "light_score",
    "sharpness": "sharpness_score",
    "background": "background_score",
    "visibility": "product_visibility_score",
    "framing": "framing_score",
    "overall": "photo_quality_score",
}
SUPPORTED_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")


def score_band(score: float) -> int:
    if score < 40:
        return 0
    if score < 70:
        return 1
    return 2


def _find_image(image_directory: Path, image_id: str) -> Path:
    image_root = image_directory.resolve()
    direct = image_directory / image_id
    candidates = (direct,) + tuple(
        image_directory / f"{image_id}{extension}"
        for extension in SUPPORTED_EXTENSIONS
    )
    for candidate in candidates:
        resolved_candidate = candidate.resolve()
        if (
            resolved_candidate.is_relative_to(image_root)
            and resolved_candidate.is_file()
        ):
            return resolved_candidate
    raise FileNotFoundError(f"Görsel bulunamadı: {image_id}")


def evaluate(labels_file: Path, image_directory: Path) -> int:
    with labels_file.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        print("İnsan değerlendirmesi bulunmuyor; kalibrasyon sonucu üretilmedi.")
        return 0

    totals: dict[str, int] = defaultdict(int)
    exact: dict[str, int] = defaultdict(int)
    ordinal_error: dict[str, int] = defaultdict(int)
    reviewer_labels: dict[tuple[str, str], list[int]] = defaultdict(list)
    analyzed: dict[str, object] = {}
    seen_reviews: set[tuple[str, str]] = set()

    for row_number, row in enumerate(rows, start=2):
        image_id = (row.get("image_id") or "").strip()
        reviewer = (row.get("reviewer") or "").strip()
        if not image_id or not reviewer:
            raise ValueError(
                f"labels.csv satır {row_number}: image_id ve reviewer zorunludur."
            )
        review_key = (image_id, reviewer)
        if review_key in seen_reviews:
            raise ValueError(
                f"labels.csv satır {row_number}: aynı değerlendiricinin "
                "aynı görsel için tekrarlanan kaydı var."
            )
        seen_reviews.add(review_key)
        if image_id not in analyzed:
            image_path = _find_image(image_directory, image_id)
            image = decode_image(
                image_path.read_bytes(),
                max_pixels=20_000_000,
            )
            try:
                analyzed[image_id] = analyze_image(
                    image,
                    AnalysisMode.DETAILED,
                )
            finally:
                image.close()
        result = analyzed[image_id]

        for field_name, label_mapping in LABEL_ORDER.items():
            label = (row.get(field_name) or "").strip().lower()
            if label not in label_mapping:
                raise ValueError(
                    f"labels.csv satır {row_number}: "
                    f"{field_name} etiketi geçersiz."
                )
            expected = label_mapping[label]
            raw_score = getattr(result, SCORE_ATTRIBUTES[field_name])
            if raw_score is None:
                raise ValueError(f"{field_name} skoru üretilemedi.")
            predicted = score_band(float(raw_score))
            totals[field_name] += 1
            exact[field_name] += int(predicted == expected)
            ordinal_error[field_name] += abs(predicted - expected)
            reviewer_labels[(image_id, field_name)].append(expected)

    print("Alan,Kesin_Uyum,Ortalama_Sinif_Hatasi")
    for field_name in LABEL_ORDER:
        count = totals[field_name]
        print(
            f"{field_name},"
            f"{exact[field_name] / count:.3f},"
            f"{ordinal_error[field_name] / count:.3f}"
        )

    comparable_pairs = 0
    matching_pairs = 0
    for labels in reviewer_labels.values():
        for left_index in range(len(labels)):
            for right_index in range(left_index + 1, len(labels)):
                comparable_pairs += 1
                matching_pairs += int(labels[left_index] == labels[right_index])
    if comparable_pairs:
        print(
            "reviewer_agreement,"
            f"{matching_pairs / comparable_pairs:.3f},"
            f"pairs={comparable_pairs}"
        )
    else:
        print("reviewer_agreement,hesaplanamadi,en_az_iki_degerlendirici_gerekli")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="İnsan etiketleri ile CV skor bantlarını karşılaştırır."
    )
    parser.add_argument(
        "--labels",
        type=Path,
        default=Path(__file__).resolve().parent / "labels.csv",
    )
    parser.add_argument(
        "--images",
        type=Path,
        required=True,
        help="İzinli kalibrasyon görsellerinin yerel dizini.",
    )
    arguments = parser.parse_args()
    raise SystemExit(evaluate(arguments.labels, arguments.images))
