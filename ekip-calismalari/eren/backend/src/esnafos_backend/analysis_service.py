"""Validated adapters for the separately owned ML and CV services.

The backend never trusts provider JSON directly. Each response is size bounded,
decoded as JSON, and validated against the same Pydantic models used by the
campaign engine contract. Provider failure produces an explicit preview state;
it never fabricates a production recommendation.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from time import perf_counter
from typing import Any, cast
from uuid import uuid4

from pydantic import ValidationError

from .analysis_payloads import (
    cv_request_payload as _cv_request_payload,
)
from .analysis_payloads import (
    cv_subject_request_payload,
    ml_request_payload,
)
from .analysis_provider_client import (
    AnalysisProviderError,
)
from .analysis_provider_client import (
    post_json as _post_json,
)
from .config import (
    ANALYSIS_MODE,
    CV_SERVICE_TOKEN,
    CV_SERVICE_URL,
    ML_SERVICE_TOKEN,
    ML_SERVICE_URL,
)
from .models import Business, Product
from .schemas import (
    AnalysisMode,
    CampaignImageAnalysisInput,
    CampaignMLPredictionInput,
    CampaignRecommendationCreate,
    CVProviderImageAnalysis,
)

CV_ENABLED_ANALYSIS_MODES = frozenset({"cv_only", "providers"})


@dataclass(frozen=True)
class CampaignAnalysisResolution:
    image_analysis: CampaignImageAnalysisInput | None
    ml_prediction: CampaignMLPredictionInput | None
    sources: dict[str, str]
    model_versions: dict[str, str] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()
    provider_latency_ms: int = 0


@dataclass(frozen=True)
class ProductImageAnalysisResolution:
    image_analysis: CampaignImageAnalysisInput | None
    source: str
    model_versions: dict[str, str] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()
    provider_latency_ms: int = 0


def live_analysis_will_run(
    payload: CampaignRecommendationCreate,
    product: Product,
    image_url: str | None = None,
) -> bool:
    """Return whether this request can reach the configured CV provider."""

    return (
        not payload.demo_mode
        and ANALYSIS_MODE in CV_ENABLED_ANALYSIS_MODES
        and bool(image_url)
    )


def live_product_analysis_will_run(
    product: Product,
    image_url: str | None = None,
) -> bool:
    return ANALYSIS_MODE in CV_ENABLED_ANALYSIS_MODES and bool(image_url)


def _validated_provider_result(
    *,
    url: str,
    token: str,
    request_payload: dict[str, Any],
    schema: (
        type[CVProviderImageAnalysis | CampaignMLPredictionInput]
    ),
) -> CVProviderImageAnalysis | CampaignMLPredictionInput:
    try:
        return schema.model_validate(
            _post_json(url=url, token=token, payload=request_payload)
        )
    except ValidationError as exc:
        raise AnalysisProviderError(
            "Analiz servisi ortak çıktı sözleşmesine uymadı."
        ) from exc


def _validate_detailed_cv_result(
    result: CampaignImageAnalysisInput,
    analysis_mode: AnalysisMode,
) -> CampaignImageAnalysisInput:
    if analysis_mode is AnalysisMode.DETAILED and result.framing_score is None:
        raise AnalysisProviderError(
            "Ayrıntılı analiz servisi kadraj skorunu döndürmedi."
        )
    return result


def resolve_product_image_analysis(
    product: Product,
    analysis_mode: AnalysisMode,
    image_url: str | None = None,
    demo_mode: bool = False,
) -> ProductImageAnalysisResolution:
    """Run CV for a product; detailed mode requests and validates extra work."""

    return resolve_cv_image_analysis(
        subject_id=str(product.id),
        name=product.name,
        category=product.category,
        analysis_mode=analysis_mode,
        image_url=image_url,
        demo_mode=demo_mode,
    )


def resolve_cv_image_analysis(
    *,
    subject_id: str,
    name: str,
    category: str,
    analysis_mode: AnalysisMode,
    image_url: str | None,
    demo_mode: bool = False,
) -> ProductImageAnalysisResolution:
    """Run the shared CV contract for any validated image-bearing subject."""

    if demo_mode:
        return ProductImageAnalysisResolution(
            image_analysis=CampaignImageAnalysisInput(
                photo_quality_score=78,
                light_score=75,
                sharpness_score=80,
                background_score=85,
                product_visibility_score=90,
                framing_score=82,
            ),
            source="preview",
            warnings=(
                "Bu sonuç gerçek görüntü sağlayıcısı yerine ön izleme verisiyle oluşturuldu.",
            ),
        )

    started = perf_counter()
    if ANALYSIS_MODE not in CV_ENABLED_ANALYSIS_MODES:
        return ProductImageAnalysisResolution(
            image_analysis=None,
            source="disabled",
            warnings=(
                "Gerçek görüntü servisi yapılandırılmadığı için sonuç üretilmedi.",
            ),
        )
    if image_url is None:
        return ProductImageAnalysisResolution(
            image_analysis=None,
            source="missing_product_image",
            warnings=(
                "Analiz için güvenli biçimde yüklenmiş ürün görseli bulunamadı.",
            ),
        )
    try:
        provider_result = cast(
            CVProviderImageAnalysis,
            _validated_provider_result(
                url=CV_SERVICE_URL,
                token=CV_SERVICE_TOKEN,
                request_payload=cv_subject_request_payload(
                    subject_id=subject_id,
                    name=name,
                    category=category,
                    request_id=str(uuid4()),
                    analysis_mode=analysis_mode,
                    image_url=image_url,
                ),
                schema=CVProviderImageAnalysis,
            ),
        )
        image_analysis = _validate_detailed_cv_result(
            CampaignImageAnalysisInput.model_validate(
                provider_result.model_dump(exclude={"algorithm_version"})
            ),
            analysis_mode,
        )
    except AnalysisProviderError as exc:
        return ProductImageAnalysisResolution(
            image_analysis=None,
            source="provider_failed",
            warnings=(str(exc) + " Tekrar deneyin veya görseli manuel inceleyin.",),
            provider_latency_ms=max(0, int((perf_counter() - started) * 1000)),
        )
    return ProductImageAnalysisResolution(
        image_analysis=image_analysis,
        source="provider",
        model_versions={"cv": provider_result.algorithm_version},
        provider_latency_ms=max(0, int((perf_counter() - started) * 1000)),
    )


def resolve_campaign_analyses(
    payload: CampaignRecommendationCreate,
    product: Product,
    business: Business,
    image_url: str | None = None,
) -> CampaignAnalysisResolution:
    """Resolve demo inputs or call live CV then ML providers in that order."""

    started = perf_counter()
    result = _resolve_campaign_analyses(payload, product, business, image_url)
    return replace(
        result,
        provider_latency_ms=max(0, int((perf_counter() - started) * 1000)),
    )


def _resolve_campaign_analyses(
    payload: CampaignRecommendationCreate,
    product: Product,
    business: Business,
    image_url: str | None,
) -> CampaignAnalysisResolution:
    if payload.demo_mode:
        return CampaignAnalysisResolution(
            image_analysis=payload.image_analysis,
            ml_prediction=payload.ml_prediction,
            sources={
                "image_analysis": "demo" if payload.image_analysis else "missing",
                "ml_prediction": "demo" if payload.ml_prediction else "missing",
            },
        )

    if ANALYSIS_MODE not in CV_ENABLED_ANALYSIS_MODES:
        return CampaignAnalysisResolution(
            image_analysis=None,
            ml_prediction=None,
            sources={
                "image_analysis": "disabled",
                "ml_prediction": "disabled",
            },
            warnings=(
                "Gerçek ML/CV servisleri yapılandırılmadığı için sonuç yalnızca ön izlemedir.",
            ),
        )

    if image_url is None:
        return CampaignAnalysisResolution(
            image_analysis=None,
            ml_prediction=None,
            sources={
                "image_analysis": "missing_product_image",
                "ml_prediction": "blocked_by_image_analysis",
            },
            warnings=(
                (
                    "Güvenli biçimde yüklenmiş ürün görseli bulunmadığı için görüntü "
                    "ve makine öğrenmesi analizi çalıştırılamadı."
                ),
            ),
        )

    request_id = str(uuid4())
    try:
        provider_result = cast(
            CVProviderImageAnalysis,
            _validated_provider_result(
                url=CV_SERVICE_URL,
                token=CV_SERVICE_TOKEN,
                request_payload=_cv_request_payload(
                    product,
                    request_id=request_id,
                    analysis_mode=payload.analysis_mode,
                    image_url=image_url,
                ),
                schema=CVProviderImageAnalysis,
            ),
        )
        image_analysis = _validate_detailed_cv_result(
            CampaignImageAnalysisInput.model_validate(
                provider_result.model_dump(exclude={"algorithm_version"})
            ),
            payload.analysis_mode,
        )
    except AnalysisProviderError as exc:
        return CampaignAnalysisResolution(
            image_analysis=None,
            ml_prediction=None,
            sources={
                "image_analysis": "provider_failed",
                "ml_prediction": "blocked_by_image_analysis",
            },
            warnings=(str(exc) + " Sonuç yalnızca ön izlemedir.",),
        )

    if ANALYSIS_MODE == "cv_only":
        return CampaignAnalysisResolution(
            image_analysis=image_analysis,
            ml_prediction=None,
            sources={
                "image_analysis": "provider",
                "ml_prediction": "disabled",
            },
            model_versions={"cv": provider_result.algorithm_version},
            warnings=(
                (
                    "Makine öğrenmesi servisi bu MVP aşamasında devre dışıdır; "
                    "görüntü analizi kaydedilir ancak kampanya yalnızca ön izlemedir."
                ),
            ),
        )

    try:
        ml_prediction = _validated_provider_result(
            url=ML_SERVICE_URL,
            token=ML_SERVICE_TOKEN,
            request_payload=ml_request_payload(
                payload,
                product,
                business,
                image_analysis,
                request_id=request_id,
            ),
            schema=CampaignMLPredictionInput,
        )
    except AnalysisProviderError as exc:
        return CampaignAnalysisResolution(
            image_analysis=image_analysis,
            ml_prediction=None,
            sources={
                "image_analysis": "provider",
                "ml_prediction": "provider_failed",
            },
            model_versions={"cv": provider_result.algorithm_version},
            warnings=(str(exc) + " Sonuç yalnızca ön izlemedir.",),
        )

    return CampaignAnalysisResolution(
        image_analysis=image_analysis,
        ml_prediction=ml_prediction,
        sources={
            "image_analysis": "provider",
            "ml_prediction": "provider",
        },
        model_versions={"cv": provider_result.algorithm_version},
    )
