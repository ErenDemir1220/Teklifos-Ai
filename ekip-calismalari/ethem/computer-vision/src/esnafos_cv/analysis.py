"""Orchestration of deterministic product image analyzers."""

from __future__ import annotations

from collections.abc import Collection

from PIL import Image

from .analyzers import composition_scores, light_score, sharpness_score
from .analyzers.common import clamp_score
from .schemas import (
    BASE_FEATURES,
    FRAMING_FEATURE,
    SUPPORTED_FEATURES,
    AnalysisMode,
    AnalysisResponse,
)


def analyze_image(
    image: Image.Image,
    analysis_mode: AnalysisMode,
    requested_features: Collection[str] | None = None,
) -> AnalysisResponse:
    requested = (
        set(requested_features)
        if requested_features is not None
        else (
            set(SUPPORTED_FEATURES)
            if analysis_mode is AnalysisMode.DETAILED
            else set(BASE_FEATURES)
        )
    )
    if not BASE_FEATURES.issubset(requested):
        raise ValueError("Zorunlu görüntü analiz alanları eksik.")
    if requested - SUPPORTED_FEATURES:
        raise ValueError("Desteklenmeyen görüntü analiz alanı istendi.")
    include_framing = FRAMING_FEATURE in requested
    if include_framing != (analysis_mode is AnalysisMode.DETAILED):
        raise ValueError("Analiz modu ile istenen kadraj alanı uyuşmuyor.")

    lighting = light_score(image)
    sharpness = sharpness_score(image)
    composition = composition_scores(
        image,
        include_framing=include_framing,
    )
    framing = composition.framing

    weighted_values = [
        (lighting, 0.25),
        (sharpness, 0.25),
        (composition.background, 0.20),
        (composition.visibility, 0.20),
    ]
    if framing is None:
        weight_total = sum(weight for _, weight in weighted_values)
    else:
        weighted_values.append((framing, 0.10))
        weight_total = 1.0
    quality = clamp_score(
        sum(value * weight for value, weight in weighted_values) / weight_total
    )

    return AnalysisResponse(
        photo_quality_score=quality,
        light_score=lighting,
        sharpness_score=sharpness,
        background_score=composition.background,
        product_visibility_score=composition.visibility,
        framing_score=framing,
    )
