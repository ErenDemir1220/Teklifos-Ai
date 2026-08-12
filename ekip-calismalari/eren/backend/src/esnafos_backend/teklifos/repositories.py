"""Tenant-scoped database queries for TEKLİFOS core resources."""

from __future__ import annotations

from uuid import UUID

from sqlmodel import Session, select

from .models import Customer, ServiceRequest, TeklifosIdempotencyRecord


def get_customer(
    session: Session, business_id: UUID, customer_id: UUID
) -> Customer | None:
    return session.exec(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.business_id == business_id,
        )
    ).first()


def list_customers(
    session: Session, business_id: UUID, limit: int, offset: int
) -> list[Customer]:
    return list(
        session.exec(
            select(Customer)
            .where(Customer.business_id == business_id)
            .order_by(Customer.created_at.desc(), Customer.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )


def get_service_request(
    session: Session, business_id: UUID, request_id: UUID
) -> ServiceRequest | None:
    return session.exec(
        select(ServiceRequest).where(
            ServiceRequest.id == request_id,
            ServiceRequest.business_id == business_id,
        )
    ).first()


def get_service_request_by_public_token(
    session: Session, business_id: UUID, public_token: UUID
) -> ServiceRequest | None:
    return session.exec(
        select(ServiceRequest).where(
            ServiceRequest.public_token == public_token,
            ServiceRequest.business_id == business_id,
        )
    ).first()


def list_service_requests(
    session: Session,
    business_id: UUID,
    limit: int,
    offset: int,
) -> list[ServiceRequest]:
    return list(
        session.exec(
            select(ServiceRequest)
            .where(ServiceRequest.business_id == business_id)
            .order_by(ServiceRequest.created_at.desc(), ServiceRequest.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )


def get_idempotency_record(
    session: Session,
    business_id: UUID,
    actor_user_id: UUID,
    operation: str,
    key_hash: str,
) -> TeklifosIdempotencyRecord | None:
    return session.exec(
        select(TeklifosIdempotencyRecord).where(
            TeklifosIdempotencyRecord.business_id == business_id,
            TeklifosIdempotencyRecord.actor_user_id == actor_user_id,
            TeklifosIdempotencyRecord.operation == operation,
            TeklifosIdempotencyRecord.idempotency_key_hash == key_hash,
        )
    ).first()
