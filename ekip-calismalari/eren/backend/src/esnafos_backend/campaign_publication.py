"""Shared helpers for public campaign links, texts, and coupon payloads."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from .config import PUBLIC_API_URL, PUBLIC_WEB_URL
from .models import Business, Campaign, Product
from .schemas import (
    CampaignPerformanceRead,
    CampaignPublicationRead,
    CampaignTexts,
    PublicCouponRead,
)

ISTANBUL_TIMEZONE = ZoneInfo("Europe/Istanbul")


def _decision(campaign: Campaign) -> dict[str, Any]:
    decision = campaign.decision_details.get("final_decision")
    if not isinstance(decision, dict):
        raise TypeError("Kampanyanın uygulanabilir son kararı bulunamadı.")
    return decision


def _datetime(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


def public_link(code: str) -> str:
    return f"{PUBLIC_WEB_URL}/coupon/{code}"


def qr_image_url(code: str) -> str:
    return f"{PUBLIC_API_URL}/api/v1/public/coupons/{code}/qr.png"


def effective_publication_status(campaign: Campaign, now: datetime | None = None) -> str:
    if not campaign.public_code:
        return "draft"
    now = now or datetime.now(timezone.utc)
    decision = _decision(campaign)
    start = _datetime(decision.get("campaign_start"))
    end = _datetime(decision.get("campaign_end"))
    if end is not None and now >= end:
        return "ended"
    if start is not None and now < start:
        return "scheduled"
    return "active"


def _discount_label(decision: dict[str, Any]) -> str:
    discount = decision["discount"]
    if discount["discount_type"] == "percentage":
        return f"%{Decimal(str(discount['percentage'])):g} indirim"
    return f"{Decimal(str(discount['amount'])):.2f} TL indirim"


def campaign_texts(campaign: Campaign, product: Product, business: Business) -> CampaignTexts:
    if not campaign.public_code:
        raise ValueError("Kampanya henüz yayınlanmadı.")
    decision = _decision(campaign)
    link = public_link(campaign.public_code)
    discount = _discount_label(decision)
    new_price = Decimal(str(decision["discounted_price"]))
    end = _datetime(decision.get("campaign_end"))
    end_text = (
        end.astimezone(ISTANBUL_TIMEZONE).strftime("%d.%m.%Y %H:%M")
        if end
        else "stoklarla sınırlı"
    )
    return CampaignTexts(
        instagram=(
            f"🎉 {product.name} için {discount}! Yeni fiyat {new_price:.2f} TL. "
            f"Kampanya bitişi: {end_text}. Detay ve kupon: {link} #EsnafOSAI"
        ),
        whatsapp=(
            f"{business.name}: {product.name} şimdi {new_price:.2f} TL ({discount}). "
            f"Kuponu görüntülemek için bağlantıyı aç: {link}"
        ),
        web=(
            f"{product.name} kampanyası — {discount}. Kampanyalı fiyat "
            f"{new_price:.2f} TL. Kupon ve ayrıntılar: {link}"
        ),
    )


def publication_read(
    campaign: Campaign, product: Product, business: Business
) -> CampaignPublicationRead:
    if not campaign.public_code or not campaign.published_at:
        raise ValueError("Kampanya henüz yayınlanmadı.")
    return CampaignPublicationRead(
        campaign_id=campaign.id,
        status=effective_publication_status(campaign),
        public_code=campaign.public_code,
        public_link=public_link(campaign.public_code),
        qr_image_url=qr_image_url(campaign.public_code),
        texts=campaign_texts(campaign, product, business),
        published_at=campaign.published_at,
        qr_view_count=campaign.qr_view_count,
        redemption_count=campaign.redemption_count,
    )


def public_coupon_read(
    campaign: Campaign, product: Product, business: Business
) -> PublicCouponRead:
    if not campaign.public_code:
        raise ValueError("Kampanya henüz yayınlanmadı.")
    decision = _decision(campaign)
    discount = decision["discount"]
    status = effective_publication_status(campaign)
    discounted_price = Decimal(str(decision["discounted_price"]))
    discount_amount = Decimal(str(discount["amount"]))
    return PublicCouponRead(
        public_code=campaign.public_code,
        business_name=business.name,
        product_name=product.name,
        status=status,
        is_redeemable=status == "active",
        discount_type=discount["discount_type"],
        discount_value=Decimal(str(discount["value"])),
        discount_amount=discount_amount,
        discount_percentage=Decimal(str(discount["percentage"])),
        original_price=discounted_price + discount_amount,
        discounted_price=discounted_price,
        campaign_start=_datetime(decision.get("campaign_start")),
        campaign_end=_datetime(decision.get("campaign_end")),
        public_link=public_link(campaign.public_code),
        qr_image_url=qr_image_url(campaign.public_code),
    )


def performance_read(campaign: Campaign) -> CampaignPerformanceRead:
    estimated = campaign.decision_details.get("estimated_additional_revenue")
    return CampaignPerformanceRead(
        campaign_id=campaign.id,
        qr_view_count=campaign.qr_view_count,
        redemption_count=campaign.redemption_count,
        sold_quantity=campaign.sold_quantity,
        realized_revenue=campaign.realized_revenue,
        estimated_additional_revenue=(
            Decimal(str(estimated)) if estimated is not None else None
        ),
        performance_notes=campaign.performance_notes,
        updated_at=campaign.updated_at,
    )
