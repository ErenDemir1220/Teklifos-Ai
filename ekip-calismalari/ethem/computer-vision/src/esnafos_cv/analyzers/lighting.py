"""Brightness and exposure scoring."""

from __future__ import annotations

from PIL import Image, ImageStat

from .common import analysis_copy, clamp_score


def light_score(image: Image.Image) -> float:
    grayscale = analysis_copy(image).convert("L")
    histogram = grayscale.histogram()
    total = max(1, sum(histogram))
    mean = ImageStat.Stat(grayscale).mean[0]

    if 90 <= mean <= 190:
        mean_score = 100.0
    elif mean < 90:
        mean_score = mean / 90 * 100
    else:
        mean_score = (255 - mean) / 65 * 100

    clipped_dark = sum(histogram[:13]) / total
    clipped_light = sum(histogram[243:]) / total
    dominant_clipping = max(clipped_dark, clipped_light)
    clipping_penalty = min(60.0, max(0.0, dominant_clipping - 0.70) * 200)
    return clamp_score(mean_score - clipping_penalty)
