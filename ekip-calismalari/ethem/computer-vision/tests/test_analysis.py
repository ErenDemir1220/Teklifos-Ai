from __future__ import annotations

import unittest
from unittest.mock import patch

from esnafos_cv.analysis import analyze_image
from esnafos_cv.analyzers import composition as composition_module
from esnafos_cv.analyzers.lighting import light_score
from esnafos_cv.analyzers.sharpness import sharpness_score
from esnafos_cv.schemas import AnalysisMode
from PIL import Image, ImageDraw, ImageFilter


def checkerboard(size: int = 160) -> Image.Image:
    image = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(image)
    block = 10
    for y in range(0, size, block):
        for x in range(0, size, block):
            if (x // block + y // block) % 2 == 0:
                draw.rectangle((x, y, x + block - 1, y + block - 1), fill="black")
    return image


class AnalysisTests(unittest.TestCase):
    def test_balanced_light_scores_higher_than_dark_image(self):
        balanced = Image.new("RGB", (100, 100), (140, 140, 140))
        dark = Image.new("RGB", (100, 100), (8, 8, 8))

        self.assertGreater(light_score(balanced), light_score(dark))

    def test_white_product_background_is_not_treated_as_overexposure(self):
        image = Image.new("RGB", (160, 160), "white")
        ImageDraw.Draw(image).rectangle((40, 35, 120, 125), fill="navy")

        self.assertGreaterEqual(light_score(image), 80)

    def test_sharp_image_scores_higher_than_blurred_copy(self):
        sharp = checkerboard()
        blurred = sharp.filter(ImageFilter.GaussianBlur(radius=5))

        self.assertGreater(sharpness_score(sharp), sharpness_score(blurred))

    def test_fast_analysis_omits_framing_score(self):
        image = checkerboard()
        result = analyze_image(image, AnalysisMode.FAST)

        self.assertIsNone(result.framing_score)
        for field_name, value in result.model_dump(
            exclude={"algorithm_version", "framing_score"}
        ).items():
            self.assertGreaterEqual(value, 0, field_name)
            self.assertLessEqual(value, 100, field_name)

    def test_detailed_analysis_includes_framing_score(self):
        image = Image.new("RGB", (160, 160), "white")
        ImageDraw.Draw(image).rectangle((40, 35, 120, 125), fill="navy")

        result = analyze_image(image, AnalysisMode.DETAILED)

        self.assertIsNotNone(result.framing_score)
        self.assertGreater(result.product_visibility_score, 0)

    def test_fast_analysis_does_not_execute_framing_calculation(self):
        image = checkerboard()
        with patch.object(
            composition_module,
            "_framing_score",
            side_effect=AssertionError("fast mode must skip framing"),
        ) as framing:
            result = analyze_image(image, AnalysisMode.FAST)

        framing.assert_not_called()
        self.assertIsNone(result.framing_score)

    def test_detailed_analysis_executes_requested_framing_calculation(self):
        image = Image.new("RGB", (160, 160), "white")
        ImageDraw.Draw(image).rectangle((40, 35, 120, 125), fill="navy")
        with patch.object(
            composition_module,
            "_framing_score",
            return_value=42.0,
        ) as framing:
            result = analyze_image(
                image,
                AnalysisMode.DETAILED,
                {
                    "photo_quality_score",
                    "light_score",
                    "sharpness_score",
                    "background_score",
                    "product_visibility_score",
                    "framing_score",
                },
            )

        framing.assert_called_once()
        self.assertEqual(42.0, result.framing_score)


if __name__ == "__main__":
    unittest.main()
