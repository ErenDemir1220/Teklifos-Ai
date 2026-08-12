"""Deterministic catalog matching and price rules for TEKLIFOS."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .models import ServiceCatalogItem, ServiceRequest


@dataclass(frozen=True)
class CatalogMatch:
    item: ServiceCatalogItem | None
    level: str
    reason: str


@dataclass(frozen=True)
class PricingResult:
    minimum_price: Decimal | None
    maximum_price: Decimal | None
    requires_manual_review: bool
    reason: str


def _normalized(value: str | None) -> str | None:
    return value.strip().casefold() if value and value.strip() else None


def match_catalog_item(
    request: ServiceRequest,
    items: list[ServiceCatalogItem],
) -> CatalogMatch:
    candidates = [
        item
        for item in items
        if item.is_active and item.fault_category == request.fault_category
    ]
    request_brand = _normalized(request.brand)
    request_model = _normalized(request.model)

    matchers = (
        (
            "model",
            lambda item: (
                item.device_type == request.device_type
                and _normalized(item.brand) == request_brand
                and _normalized(item.model) == request_model
                and request_brand is not None
                and request_model is not None
            ),
            "Cihaz modeli ve arıza kategorisi katalogla eşleşti.",
        ),
        (
            "brand",
            lambda item: (
                item.device_type == request.device_type
                and _normalized(item.brand) == request_brand
                and item.model is None
                and request_brand is not None
            ),
            "Cihaz markası ve arıza kategorisi katalogla eşleşti.",
        ),
        (
            "device",
            lambda item: (
                item.device_type == request.device_type
                and item.brand is None
                and item.model is None
            ),
            "Cihaz türü ve arıza kategorisi katalogla eşleşti.",
        ),
        (
            "fault",
            lambda item: (
                item.device_type is None
                and item.brand is None
                and item.model is None
            ),
            "Genel arıza kategorisi katalogla eşleşti.",
        ),
    )
    for level, predicate, reason in matchers:
        matched = next((item for item in candidates if predicate(item)), None)
        if matched is not None:
            return CatalogMatch(matched, level, reason)
    return CatalogMatch(
        None,
        "none",
        "Bu cihaz ve arıza için katalog eşleşmesi bulunamadı.",
    )


def estimate_price(
    request: ServiceRequest,
    match: CatalogMatch,
) -> PricingResult:
    if request.liquid_contact or request.fault_category == "LIQUID_CONTACT":
        return PricingResult(
            None,
            None,
            True,
            "Sıvı temasında cihaz açılmadan kesin fiyat verilemez.",
        )
    if match.item is None:
        return PricingResult(
            None,
            None,
            True,
            "Katalog eşleşmesi olmadığı için fiyat manuel belirlenmelidir.",
        )
    return PricingResult(
        match.item.minimum_price,
        match.item.maximum_price,
        False,
        f"Fiyat aralığı '{match.item.service_name}' katalog kaydından alındı.",
    )
