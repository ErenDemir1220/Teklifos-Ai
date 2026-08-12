"""Add public coupon publication and performance counters.

Revision ID: 0002_campaign_publication
Revises: 0001_initial_schema
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002_campaign_publication"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("campaigns") as batch:
        batch.add_column(sa.Column("public_code", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("published_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("qr_view_count", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("redemption_count", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("sold_quantity", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("realized_revenue", sa.Numeric(14, 2), nullable=False, server_default="0"))
        batch.add_column(sa.Column("performance_notes", sa.String(length=2000), nullable=True))
        batch.create_index("ix_campaigns_public_code", ["public_code"], unique=True)


def downgrade() -> None:
    with op.batch_alter_table("campaigns") as batch:
        batch.drop_index("ix_campaigns_public_code")
        for column in (
            "performance_notes",
            "realized_revenue",
            "sold_quantity",
            "redemption_count",
            "qr_view_count",
            "published_at",
            "public_code",
        ):
            batch.drop_column(column)
