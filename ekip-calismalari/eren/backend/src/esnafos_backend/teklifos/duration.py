"""Catalog-based service duration calculation."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil

from .models import ServiceCatalogItem


@dataclass(frozen=True)
class DurationResult:
    minimum_minutes: int | None
    maximum_minutes: int | None
    reason: str


def _round_up_five(value: float) -> int:
    return int(ceil(value / 5) * 5)


def estimate_duration(
    item: ServiceCatalogItem | None,
    *,
    difficulty_score: int,
    safety_level: str,
) -> DurationResult:
    if item is None:
        return DurationResult(
            None,
            None,
            "Katalog eşleşmesi olmadığı için süre manuel belirlenmelidir.",
        )
    multiplier = 1.0
    factors: list[str] = []
    if difficulty_score >= 70:
        multiplier += 0.30
        factors.append("yüksek zorluk")
    elif difficulty_score >= 40:
        multiplier += 0.10
        factors.append("orta zorluk")
    if safety_level == "critical":
        multiplier += 0.15
        factors.append("kritik güvenlik prosedürü")
    return DurationResult(
        _round_up_five(item.minimum_duration_minutes * multiplier),
        _round_up_five(item.maximum_duration_minutes * multiplier),
        (
            f"Süre katalog kaydına {', '.join(factors)} etkisi eklenerek hesaplandı."
            if factors
            else "Süre doğrudan katalog kaydından alındı."
        ),
    )
