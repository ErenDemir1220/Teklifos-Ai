"""Immutable product-image version tracking shared by URL and upload flows."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func
from sqlmodel import Session, select

from .config import IMAGE_CHANGES_PER_CREDIT
from .image_storage import PreparedProductImage
from .models import Product, ProductImageVersion


def current_product_image_version(
    session: Session,
    product_id: UUID,
) -> ProductImageVersion | None:
    return session.exec(
        select(ProductImageVersion).where(
            ProductImageVersion.product_id == product_id,
            ProductImageVersion.is_current.is_(True),
        )
    ).first()


def record_product_image_url_version(
    session: Session,
    product: Product,
    actor_user_id: UUID,
) -> ProductImageVersion | None:
    """Switch the current URL version; clearing a URL keeps immutable history."""

    current = current_product_image_version(session, product.id)
    if current is not None and current.storage_locator == product.image_url:
        return current
    if current is not None:
        current.is_current = False
        session.add(current)
    if product.image_url is None:
        return None

    latest_version = int(
        session.exec(
            select(func.coalesce(func.max(ProductImageVersion.version_number), 0)).where(
                ProductImageVersion.product_id == product.id
            )
        ).one()
        or 0
    )
    version_number = latest_version + 1
    change_number = version_number - 1
    credit_due = (
        change_number > 0
        and change_number % IMAGE_CHANGES_PER_CREDIT == 0
    )
    version = ProductImageVersion(
        business_id=product.business_id,
        product_id=product.id,
        created_by_user_id=actor_user_id,
        version_number=version_number,
        change_number=change_number,
        source_type="url",
        storage_locator=product.image_url,
        is_current=True,
        credit_due=credit_due,
    )
    session.add(version)
    session.flush()
    return version


def record_product_image_upload_version(
    session: Session,
    product: Product,
    actor_user_id: UUID,
    image: PreparedProductImage,
    storage_locator: str,
) -> ProductImageVersion:
    """Switch to a normalized locally stored image inside the caller's lock."""

    current = current_product_image_version(session, product.id)
    if current is not None:
        current.is_current = False
        session.add(current)
    latest_version = int(
        session.exec(
            select(func.coalesce(func.max(ProductImageVersion.version_number), 0)).where(
                ProductImageVersion.product_id == product.id
            )
        ).one()
        or 0
    )
    version_number = latest_version + 1
    change_number = version_number - 1
    version = ProductImageVersion(
        business_id=product.business_id,
        product_id=product.id,
        created_by_user_id=actor_user_id,
        version_number=version_number,
        change_number=change_number,
        source_type="upload",
        storage_locator=storage_locator,
        original_filename=image.original_filename,
        content_type=image.content_type,
        file_size_bytes=len(image.content),
        width_pixels=image.width,
        height_pixels=image.height,
        content_sha256=image.content_sha256,
        is_current=True,
        credit_due=(
            change_number > 0
            and change_number % IMAGE_CHANGES_PER_CREDIT == 0
        ),
    )
    session.add(version)
    session.flush()
    return version
