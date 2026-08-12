"""Anonymous coupon detail, view tracking, and QR image endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from io import BytesIO
from typing import Annotated

import qrcode
from fastapi import APIRouter, Header, HTTPException, Path, Request, Response
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from ..abuse_service import request_remote_ip
from ..campaign_publication import public_coupon_read, public_link
from ..config import (
    PUBLIC_COUPON_VIEW_SOURCE_LIMIT,
    PUBLIC_COUPON_VIEW_WINDOW_MINUTES,
)
from ..dependencies import SessionDep
from ..models import Business, Campaign, Product, PublicCouponView
from ..schemas import PublicCouponRead, PublicCouponViewRead
from ..security import hash_abuse_signal, serialized_quota

router = APIRouter(prefix="/api/v1/public/coupons", tags=["public coupons"])
PublicCode = Annotated[str, Path(min_length=16, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")]
VisitorId = Annotated[str | None, Header(alias="X-Visitor-ID", max_length=200)]


def _entities(code: str, session: SessionDep) -> tuple[Campaign, Product, Business]:
    campaign = session.exec(
        select(Campaign).where(Campaign.public_code == code)
    ).first()
    if campaign is None:
        raise HTTPException(status_code=404, detail="Kupon bulunamadı.")
    product = session.exec(
        select(Product).where(
            Product.id == campaign.product_id,
            Product.business_id == campaign.business_id,
        )
    ).first()
    business = session.get(Business, campaign.business_id)
    if product is None or business is None:
        raise HTTPException(status_code=404, detail="Kupon bulunamadı.")
    return campaign, product, business


@router.get("/{code}", response_model=PublicCouponRead)
def read_public_coupon(code: PublicCode, session: SessionDep) -> PublicCouponRead:
    campaign, product, business = _entities(code, session)
    return public_coupon_read(campaign, product, business)


@router.post("/{code}/view", response_model=PublicCouponViewRead)
def count_public_coupon_view(
    code: PublicCode,
    session: SessionDep,
    request: Request,
    visitor_id: VisitorId = None,
) -> PublicCouponViewRead:
    campaign, _, _ = _entities(code, session)
    current_time = datetime.now(timezone.utc)
    window_seconds = PUBLIC_COUPON_VIEW_WINDOW_MINUTES * 60
    window_started_at = datetime.fromtimestamp(
        (int(current_time.timestamp()) // window_seconds) * window_seconds,
        tz=timezone.utc,
    )

    normalized_visitor_id = visitor_id.strip() if visitor_id else ""
    if not normalized_visitor_id:
        normalized_visitor_id = (
            "missing:" + request.headers.get("user-agent", "unknown")[:200]
        )
    # Hash the two signals separately before combining them. Only the final
    # HMAC is stored; raw visitor IDs, IP addresses, and user agents never enter
    # the database or response.
    ip_hash = hash_abuse_signal("coupon-view-ip", request_remote_ip(request))
    visitor_id_hash = hash_abuse_signal(
        "coupon-view-visitor-id", normalized_visitor_id
    )
    visitor_hash = hash_abuse_signal(
        "coupon-view-combined", f"{ip_hash}:{visitor_id_hash}"
    )
    campaign_id = campaign.id
    lock_signal = (
        f"coupon-view:{campaign_id}:{ip_hash}:{window_started_at.isoformat()}"
    )
    with serialized_quota(session, lock_signal):
        if session.get_bind().dialect.name == "sqlite":
            session.rollback()

        duplicate = session.exec(
            select(PublicCouponView.id).where(
                PublicCouponView.campaign_id == campaign_id,
                PublicCouponView.visitor_hash == visitor_hash,
                PublicCouponView.window_started_at == window_started_at,
            )
        ).first()
        if duplicate is not None:
            return PublicCouponViewRead(counted=False)

        source_count = int(
            session.exec(
                select(func.count()).select_from(PublicCouponView).where(
                PublicCouponView.campaign_id == campaign_id,
                PublicCouponView.source_hash == ip_hash,
                PublicCouponView.window_started_at == window_started_at,
                )
            ).one()
            or 0
        )
        if source_count >= PUBLIC_COUPON_VIEW_SOURCE_LIMIT:
            window_end = window_started_at + timedelta(
                minutes=PUBLIC_COUPON_VIEW_WINDOW_MINUTES
            )
            retry_after = max(
                1, int((window_end - datetime.now(timezone.utc)).total_seconds())
            )
            raise HTTPException(
                status_code=429,
                detail="Bu ağ kaynağı için kupon görüntüleme sınırı doldu.",
                headers={"Retry-After": str(retry_after)},
            )

        view = PublicCouponView(
            campaign_id=campaign_id,
            source_hash=ip_hash,
            visitor_hash=visitor_hash,
            window_started_at=window_started_at,
            created_at=current_time,
        )
        session.add(view)
        try:
            session.flush()
            result = session.exec(
                update(Campaign)
                .where(Campaign.id == campaign_id, Campaign.public_code == code)
                .values(qr_view_count=Campaign.qr_view_count + 1)
            )
            if result.rowcount != 1:
                session.rollback()
                raise HTTPException(status_code=404, detail="Kupon bulunamadı.")
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            duplicate = session.exec(
                select(PublicCouponView.id).where(
                    PublicCouponView.campaign_id == campaign_id,
                    PublicCouponView.visitor_hash == visitor_hash,
                    PublicCouponView.window_started_at == window_started_at,
                )
            ).first()
            if duplicate is None:
                raise HTTPException(
                    status_code=503,
                    detail="Kupon görüntülenmesi güvenli biçimde kaydedilemedi.",
                ) from exc
            return PublicCouponViewRead(counted=False)
    return PublicCouponViewRead(counted=True)


@lru_cache(maxsize=512)
def _render_qr_png(code: str) -> bytes:
    """Render an immutable campaign QR once per API process."""

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(public_link(code))
    qr.make(fit=True)
    image = qr.make_image(fill_color="#155E49", back_color="white")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


@router.get("/{code}/qr.png", response_class=Response)
def read_public_coupon_qr(code: PublicCode, session: SessionDep) -> Response:
    campaign, _, _ = _entities(code, session)
    return Response(
        content=_render_qr_png(campaign.public_code),
        media_type="image/png",
        headers={
            "Cache-Control": "public, max-age=86400, immutable",
            "Content-Disposition": f'inline; filename="esnafos-{code}.png"',
        },
    )
