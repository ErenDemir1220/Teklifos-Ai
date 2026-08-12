"""Shared helpers for deterministic image scoring."""

from __future__ import annotations

from PIL import Image


def clamp_score(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 2)


def analysis_copy(image: Image.Image, max_side: int = 512) -> Image.Image:
    prepared = image.convert("RGB")
    prepared.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return prepared
