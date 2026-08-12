"""Edge-strength based sharpness scoring."""

from __future__ import annotations

from math import exp

from PIL import Image, ImageFilter, ImageStat

from .common import analysis_copy, clamp_score

LAPLACIAN_KERNEL = ImageFilter.Kernel(
    size=(3, 3),
    kernel=(-1, -1, -1, -1, 8, -1, -1, -1, -1),
    scale=1,
)


def sharpness_score(image: Image.Image) -> float:
    grayscale = analysis_copy(image).convert("L")
    response = grayscale.filter(LAPLACIAN_KERNEL)
    variance = ImageStat.Stat(response).var[0]
    score = 100.0 * (1.0 - exp(-variance / 650.0))
    return clamp_score(score)
