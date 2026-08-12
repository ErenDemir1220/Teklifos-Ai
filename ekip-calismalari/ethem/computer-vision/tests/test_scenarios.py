from __future__ import annotations

import unittest

from esnafos_cv.analysis import analyze_image
from esnafos_cv.schemas import AnalysisMode, AnalysisResponse
from PIL import Image, ImageDraw, ImageFilter


def _product_photo(
    *,
    background: tuple[int, int, int] = (245, 245, 245),
    bounds: tuple[int, int, int, int] = (100, 80, 300, 320),
    product_color: tuple[int, int, int] = (40, 60, 120),
) -> Image.Image:
    image = Image.new("RGB", (400, 400), background)
    ImageDraw.Draw(image).rectangle(bounds, fill=product_color)
    return image


def _analyze(image: Image.Image) -> AnalysisResponse:
    try:
        return analyze_image(image, AnalysisMode.DETAILED)
    finally:
        image.close()


class ScenarioAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.good = _analyze(_product_photo())

    def test_dark_photo_is_penalized(self) -> None:
        dark = _analyze(
            _product_photo(
                background=(15, 15, 15),
                bounds=(120, 100, 280, 300),
                product_color=(35, 25, 25),
            )
        )

        self.assertLess(dark.light_score, 30)
        self.assertLess(dark.photo_quality_score, self.good.photo_quality_score)

    def test_overexposed_photo_loses_light_and_visibility_scores(self) -> None:
        overexposed = _analyze(
            _product_photo(
                background=(250, 250, 250),
                product_color=(240, 235, 230),
            )
        )

        self.assertLess(overexposed.light_score, 30)
        self.assertLess(overexposed.product_visibility_score, 30)

    def test_blurred_photo_scores_lower_for_sharpness(self) -> None:
        source = _product_photo()
        blurred_image = source.filter(ImageFilter.GaussianBlur(radius=8))
        source.close()
        blurred = _analyze(blurred_image)

        self.assertLess(blurred.sharpness_score, 65)
        self.assertLess(blurred.sharpness_score, self.good.sharpness_score)

    def test_complex_background_is_detected(self) -> None:
        image = Image.new("RGB", (400, 400), (200, 180, 160))
        draw = ImageDraw.Draw(image)
        colors = (
            (255, 80, 80),
            (80, 255, 80),
            (80, 80, 255),
            (255, 255, 80),
            (255, 80, 255),
            (80, 255, 255),
        )
        for index, color in enumerate(colors):
            x = (index % 3) * 130 + 10
            y = (index // 3) * 200 + 10
            draw.rectangle((x, y, x + 110, y + 170), fill=color)
        draw.rectangle((140, 140, 260, 260), fill=(30, 30, 30))

        complex_background = _analyze(image)

        self.assertLess(complex_background.background_score, 50)
        self.assertLess(
            complex_background.background_score,
            self.good.background_score,
        )

    def test_off_center_product_is_penalized_for_framing(self) -> None:
        bad_framing = _analyze(
            _product_photo(
                background=(240, 240, 240),
                bounds=(0, 0, 80, 100),
                product_color=(30, 50, 120),
            )
        )

        self.assertLess(bad_framing.framing_score, 30)
        self.assertLess(bad_framing.framing_score, self.good.framing_score)


if __name__ == "__main__":
    unittest.main()
