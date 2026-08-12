"""Deduplicate privacy-preserving public coupon views.

Revision ID: 0003_public_coupon_view_dedup
Revises: 0002_campaign_publication
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_public_coupon_view_dedup"
down_revision = "0002_campaign_publication"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "public_coupon_views",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("source_hash", sa.String(length=64), nullable=False),
        sa.Column("visitor_hash", sa.String(length=64), nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "campaign_id",
            "visitor_hash",
            "window_started_at",
            name="uq_public_coupon_view_campaign_visitor_window",
        ),
    )
    op.create_index(
        "ix_public_coupon_views_campaign_id",
        "public_coupon_views",
        ["campaign_id"],
    )
    op.create_index(
        "ix_public_coupon_views_source_hash",
        "public_coupon_views",
        ["source_hash"],
    )
    op.create_index(
        "ix_public_coupon_views_visitor_hash",
        "public_coupon_views",
        ["visitor_hash"],
    )
    op.create_index(
        "ix_public_coupon_views_window_started_at",
        "public_coupon_views",
        ["window_started_at"],
    )
    op.create_index(
        "ix_public_coupon_views_campaign_source_window",
        "public_coupon_views",
        ["campaign_id", "source_hash", "window_started_at"],
    )

    op.create_table(
        "campaign_redemption_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("idempotency_key_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "action IN ('redeem', 'reverse')",
            name="ck_campaign_redemption_request_action",
        ),
        sa.ForeignKeyConstraint(["business_id"], ["businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id",
            "actor_user_id",
            "campaign_id",
            "action",
            "idempotency_key_hash",
            name="uq_campaign_redemption_request_scope_key",
        ),
    )
    for column in ("business_id", "actor_user_id", "campaign_id"):
        op.create_index(
            f"ix_campaign_redemption_requests_{column}",
            "campaign_redemption_requests",
            [column],
        )


def downgrade() -> None:
    op.drop_table("campaign_redemption_requests")
    op.drop_table("public_coupon_views")
