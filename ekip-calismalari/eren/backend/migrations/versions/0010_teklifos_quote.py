"""Add TEKLIFOS estimations and editable quotations.

Revision ID: 0010_teklifos_quote
Revises: 0009_teklifos_images
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0010_teklifos_quote"
down_revision = "0009_teklifos_images"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("image_assessments") as batch:
        batch.create_unique_constraint(
            "uq_image_assessment_id_business", ["id", "business_id"]
        )

    with op.batch_alter_table("service_catalog_items") as batch:
        batch.alter_column(
            "device_type",
            existing_type=sa.String(length=30),
            nullable=True,
        )

    op.create_table(
        "estimations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("service_request_id", sa.Uuid(), nullable=False),
        sa.Column("catalog_item_id", sa.Uuid(), nullable=True),
        sa.Column("photo_assessment_id", sa.Uuid(), nullable=True),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("rule_version", sa.String(length=20), nullable=False),
        sa.Column("catalog_match_level", sa.String(length=20), nullable=False),
        sa.Column("minimum_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("maximum_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("minimum_duration_minutes", sa.Integer(), nullable=True),
        sa.Column("maximum_duration_minutes", sa.Integer(), nullable=True),
        sa.Column("urgency_score", sa.Integer(), nullable=False),
        sa.Column("urgency_level", sa.String(length=20), nullable=False),
        sa.Column("safety_score", sa.Integer(), nullable=False),
        sa.Column("safety_level", sa.String(length=20), nullable=False),
        sa.Column("difficulty_score", sa.Integer(), nullable=False),
        sa.Column("difficulty_level", sa.String(length=20), nullable=False),
        sa.Column("confidence_score", sa.Integer(), nullable=False),
        sa.Column("requires_manual_review", sa.Boolean(), nullable=False),
        sa.Column("photo_sufficient", sa.Boolean(), nullable=True),
        sa.Column("reasons", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "catalog_match_level IN ('model', 'brand', 'device', 'fault', 'none')",
            name="ck_estimation_match_level",
        ),
        sa.CheckConstraint(
            "urgency_level IN ('normal', 'high', 'critical')",
            name="ck_estimation_urgency_level",
        ),
        sa.CheckConstraint(
            "safety_level IN ('low', 'medium', 'high', 'critical')",
            name="ck_estimation_safety_level",
        ),
        sa.CheckConstraint(
            "difficulty_level IN ('low', 'medium', 'high')",
            name="ck_estimation_difficulty_level",
        ),
        sa.CheckConstraint(
            "urgency_score BETWEEN 0 AND 100 AND safety_score BETWEEN 0 AND 100 "
            "AND difficulty_score BETWEEN 0 AND 100 "
            "AND confidence_score BETWEEN 0 AND 100",
            name="ck_estimation_scores",
        ),
        sa.CheckConstraint(
            "(minimum_price IS NULL AND maximum_price IS NULL) OR "
            "(minimum_price >= 0 AND maximum_price >= minimum_price)",
            name="ck_estimation_price_range",
        ),
        sa.CheckConstraint(
            "(minimum_duration_minutes IS NULL AND maximum_duration_minutes IS NULL) "
            "OR (minimum_duration_minutes > 0 "
            "AND maximum_duration_minutes >= minimum_duration_minutes)",
            name="ck_estimation_duration_range",
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["user_accounts.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_estimation_request_business",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["catalog_item_id", "business_id"],
            ["service_catalog_items.id", "service_catalog_items.business_id"],
            name="fk_estimation_catalog_business",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["photo_assessment_id", "business_id"],
            ["image_assessments.id", "image_assessments.business_id"],
            name="fk_estimation_assessment_business",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "business_id", name="uq_estimation_id_business"),
    )
    for column in (
        "business_id",
        "service_request_id",
        "catalog_item_id",
        "photo_assessment_id",
        "requested_by_user_id",
        "created_at",
    ):
        op.create_index(f"ix_estimations_{column}", "estimations", [column])
    op.create_index(
        "ix_estimations_request_created",
        "estimations",
        ["service_request_id", "created_at"],
    )

    op.create_table(
        "quotations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("service_request_id", sa.Uuid(), nullable=False),
        sa.Column("estimation_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("quotation_number", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("quoted_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("quoted_duration_minutes", sa.Integer(), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'waiting_customer', 'approved', 'rejected')",
            name="ck_quotation_status",
        ),
        sa.CheckConstraint(
            "quoted_price IS NULL OR quoted_price >= 0",
            name="ck_quotation_price",
        ),
        sa.CheckConstraint(
            "quoted_duration_minutes IS NULL OR quoted_duration_minutes > 0",
            name="ck_quotation_duration",
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["user_accounts.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["user_accounts.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_quotation_request_business",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["estimation_id", "business_id"],
            ["estimations.id", "estimations.business_id"],
            name="fk_quotation_estimation_business",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "business_id", name="uq_quotation_id_business"),
        sa.UniqueConstraint(
            "business_id",
            "quotation_number",
            name="uq_quotation_business_number",
        ),
        sa.UniqueConstraint("estimation_id", name="uq_quotation_estimation"),
    )
    for column in (
        "business_id",
        "service_request_id",
        "estimation_id",
        "created_by_user_id",
        "updated_by_user_id",
        "created_at",
    ):
        op.create_index(f"ix_quotations_{column}", "quotations", [column])
    op.create_index(
        "ix_quotations_request_created",
        "quotations",
        ["service_request_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_quotations_request_created", table_name="quotations")
    for column in reversed(
        (
            "business_id",
            "service_request_id",
            "estimation_id",
            "created_by_user_id",
            "updated_by_user_id",
            "created_at",
        )
    ):
        op.drop_index(f"ix_quotations_{column}", table_name="quotations")
    op.drop_table("quotations")

    op.drop_index("ix_estimations_request_created", table_name="estimations")
    for column in reversed(
        (
            "business_id",
            "service_request_id",
            "catalog_item_id",
            "photo_assessment_id",
            "requested_by_user_id",
            "created_at",
        )
    ):
        op.drop_index(f"ix_estimations_{column}", table_name="estimations")
    op.drop_table("estimations")

    op.execute(sa.text("DELETE FROM service_catalog_items WHERE device_type IS NULL"))
    with op.batch_alter_table("service_catalog_items") as batch:
        batch.alter_column(
            "device_type",
            existing_type=sa.String(length=30),
            nullable=False,
        )

    with op.batch_alter_table("image_assessments") as batch:
        batch.drop_constraint(
            "uq_image_assessment_id_business", type_="unique"
        )
