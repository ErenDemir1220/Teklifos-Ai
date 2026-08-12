"""Strict request and response models for contract version 1.0."""

from __future__ import annotations

from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from .version import ALGORITHM_VERSION

BASE_FEATURES = frozenset(
    {
        "photo_quality_score",
        "light_score",
        "sharpness_score",
        "background_score",
        "product_visibility_score",
    }
)
FRAMING_FEATURE = "framing_score"
SUPPORTED_FEATURES = BASE_FEATURES | {FRAMING_FEATURE}


class AnalysisMode(str, Enum):
    FAST = "fast"
    DETAILED = "detailed"


class ProductImageInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=200)
    image_url: HttpUrl


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: Literal["1.0"]
    request_id: UUID
    analysis_mode: AnalysisMode
    requested_features: list[str] = Field(min_length=1, max_length=6)
    product: ProductImageInput

    @model_validator(mode="after")
    def validate_requested_features(self) -> AnalysisRequest:
        requested = set(self.requested_features)
        unknown = requested - SUPPORTED_FEATURES
        if unknown:
            raise ValueError(
                "Desteklenmeyen analiz alanları: " + ", ".join(sorted(unknown))
            )
        missing = BASE_FEATURES - requested
        if missing:
            raise ValueError(
                "Zorunlu analiz alanları eksik: " + ", ".join(sorted(missing))
            )
        if len(requested) != len(self.requested_features):
            raise ValueError("requested_features tekrarlanan alan içeremez.")
        if (
            self.analysis_mode is AnalysisMode.DETAILED
            and FRAMING_FEATURE not in requested
        ):
            raise ValueError("Ayrıntılı analiz framing_score istemelidir.")
        if (
            self.analysis_mode is AnalysisMode.FAST
            and FRAMING_FEATURE in requested
        ):
            raise ValueError("Hızlı analiz framing_score istememelidir.")
        return self


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    algorithm_version: str = ALGORITHM_VERSION
    photo_quality_score: float = Field(ge=0, le=100)
    light_score: float = Field(ge=0, le=100)
    sharpness_score: float = Field(ge=0, le=100)
    background_score: float = Field(ge=0, le=100)
    product_visibility_score: float = Field(ge=0, le=100)
    framing_score: float | None = Field(default=None, ge=0, le=100)


class HealthResponse(BaseModel):
    status: Literal["ok", "configuration_required"]
    contract_version: Literal["1.0"] = "1.0"
