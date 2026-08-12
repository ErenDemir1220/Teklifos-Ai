"""Background, foreground visibility, and framing heuristics."""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

from PIL import Image

from .common import analysis_copy, clamp_score


@dataclass(frozen=True)
class CompositionScores:
    background: float
    visibility: float
    framing: float | None


def _border_pixels(image: Image.Image) -> list[tuple[int, int, int]]:
    width, height = image.size
    pixels = image.load()
    border_width = max(1, min(width, height) // 20)
    result: list[tuple[int, int, int]] = []
    for y in range(height):
        for x in range(width):
            if (
                x < border_width
                or x >= width - border_width
                or y < border_width
                or y >= height - border_width
            ):
                result.append(pixels[x, y])
    return result


def _channel_statistics(
    pixels: list[tuple[int, int, int]],
) -> tuple[tuple[float, float, float], float]:
    count = max(1, len(pixels))
    means = tuple(sum(pixel[index] for pixel in pixels) / count for index in range(3))
    variance = sum(
        sum((pixel[index] - means[index]) ** 2 for index in range(3))
        for pixel in pixels
    ) / (count * 3)
    return means, sqrt(variance)


def _framing_score(
    foreground: list[tuple[int, int, float]],
    width: int,
    height: int,
) -> float:
    xs = [item[0] for item in foreground]
    ys = [item[1] for item in foreground]
    left, right = min(xs), max(xs)
    top, bottom = min(ys), max(ys)
    center_x = (left + right) / 2
    center_y = (top + bottom) / 2
    horizontal_offset = abs(center_x - (width - 1) / 2) / max(1, width / 2)
    vertical_offset = abs(center_y - (height - 1) / 2) / max(1, height / 2)
    center_score = 100.0 - (horizontal_offset + vertical_offset) * 50

    minimum_margin = min(left, top, width - 1 - right, height - 1 - bottom)
    margin_ratio = minimum_margin / max(1, min(width, height))
    margin_score = min(100.0, margin_ratio / 0.08 * 100)
    return clamp_score(center_score * 0.75 + margin_score * 0.25)


def composition_scores(
    image: Image.Image,
    *,
    include_framing: bool = True,
) -> CompositionScores:
    prepared = analysis_copy(image, max_side=256)
    width, height = prepared.size
    border = _border_pixels(prepared)
    background_color, border_deviation = _channel_statistics(border)
    background = clamp_score(100.0 - border_deviation * 1.75)

    threshold = max(30.0, border_deviation * 1.8)
    foreground: list[tuple[int, int, float]] = []
    for y in range(height):
        for x in range(width):
            red, green, blue = prepared.getpixel((x, y))
            distance = sqrt(
                (red - background_color[0]) ** 2
                + (green - background_color[1]) ** 2
                + (blue - background_color[2]) ** 2
            )
            if distance > threshold:
                foreground.append((x, y, distance))

    area_ratio = len(foreground) / max(1, width * height)
    if not foreground:
        return CompositionScores(
            background,
            0.0,
            0.0 if include_framing else None,
        )

    average_contrast = sum(item[2] for item in foreground) / len(foreground)
    if area_ratio < 0.15:
        area_score = area_ratio / 0.15 * 70
    elif area_ratio <= 0.80:
        area_score = 100.0
    else:
        area_score = max(0.0, (1.0 - area_ratio) / 0.20 * 100)
    contrast_score = min(100.0, average_contrast / 90.0 * 100)
    visibility = clamp_score(area_score * 0.7 + contrast_score * 0.3)
    framing = (
        _framing_score(foreground, width, height)
        if include_framing
        else None
    )
    return CompositionScores(background, visibility, framing)
