"""Add durable idempotency records for product creation.

Revision ID: 0005_product_requests
Revises: 0004_campaign_recommendation_idempotency
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005_product_requests"
down_revision = "0004_campaign_recommendation_idempotency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "product_creation_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key_hash", sa.String(length=64), nullable=False),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("response_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id",
            "actor_user_id",
            "idempotency_key_hash",
            name="uq_product_creation_request_scope_key",
        ),
    )
    op.create_index(
        "ix_product_creation_requests_business_id",
        "product_creation_requests",
        ["business_id"],
    )
    op.create_index(
        "ix_product_creation_requests_actor_user_id",
        "product_creation_requests",
        ["actor_user_id"],
    )
    op.create_index(
        "ix_product_creation_requests_product_id",
        "product_creation_requests",
        ["product_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_product_creation_requests_product_id",
        table_name="product_creation_requests",
    )
    op.drop_index(
        "ix_product_creation_requests_actor_user_id",
        table_name="product_creation_requests",
    )
    op.drop_index(
        "ix_product_creation_requests_business_id",
        table_name="product_creation_requests",
    )
    op.drop_table("product_creation_requests")
