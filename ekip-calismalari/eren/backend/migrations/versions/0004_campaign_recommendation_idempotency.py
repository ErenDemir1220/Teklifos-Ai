"""Add durable idempotency keys for campaign recommendations.

Revision ID: 0004_campaign_recommendation_idempotency
Revises: 0003_public_coupon_view_dedup
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_campaign_recommendation_idempotency"
down_revision = "0003_public_coupon_view_dedup"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        # Alembic creates ``alembic_version.version_num`` as VARCHAR(32),
        # while this already-published revision identifier is longer.  Widen
        # the column before Alembic writes this revision after ``upgrade``
        # returns.  The change is intentionally not reversed: downgrade runs
        # while the long current revision is still stored in the table.
        op.alter_column(
            "alembic_version",
            "version_num",
            existing_type=sa.String(length=32),
            type_=sa.String(length=64),
            existing_nullable=False,
        )
    with op.batch_alter_table("campaigns") as batch:
        batch.add_column(
            sa.Column(
                "recommendation_request_key_hash",
                sa.String(length=64),
                nullable=True,
            )
        )
        batch.create_index(
            "ix_campaigns_recommendation_request_key_hash",
            ["recommendation_request_key_hash"],
            unique=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("campaigns") as batch:
        batch.drop_index("ix_campaigns_recommendation_request_key_hash")
        batch.drop_column("recommendation_request_key_hash")
