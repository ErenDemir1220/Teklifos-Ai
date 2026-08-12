"""Add tenant-bound TEKLİFOS request images and CV assessments.

Revision ID: 0009_teklifos_images
Revises: 0008_teklifos_core
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009_teklifos_images"
down_revision = "0008_teklifos_core"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "request_images",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("service_request_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("storage_locator", sa.String(length=2048), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("width_pixels", sa.Integer(), nullable=False),
        sa.Column("height_pixels", sa.Integer(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("storage_deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "version_number >= 1", name="ck_request_image_version_positive"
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
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_request_image_request_business",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "id", "business_id", name="uq_request_image_id_business"
        ),
        sa.UniqueConstraint(
            "service_request_id",
            "version_number",
            name="uq_request_image_version_number",
        ),
    )
    op.create_index("ix_request_images_business_id", "request_images", ["business_id"])
    op.create_index(
        "ix_request_images_service_request_id",
        "request_images",
        ["service_request_id"],
    )
    op.create_index(
        "ix_request_images_created_by_user_id",
        "request_images",
        ["created_by_user_id"],
    )
    op.create_index(
        "ix_request_images_created_at", "request_images", ["created_at"]
    )
    op.create_index(
        "uq_request_images_current",
        "request_images",
        ["service_request_id"],
        unique=True,
        sqlite_where=sa.text("is_current = 1"),
        postgresql_where=sa.text("is_current"),
    )

    op.create_table(
        "image_assessments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("service_request_id", sa.Uuid(), nullable=False),
        sa.Column("request_image_id", sa.Uuid(), nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("analysis_mode", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("contract_version", sa.String(length=20), nullable=False),
        sa.Column("algorithm_version", sa.String(length=100), nullable=True),
        sa.Column("light_score", sa.Float(), nullable=True),
        sa.Column("sharpness_score", sa.Float(), nullable=True),
        sa.Column("resolution_score", sa.Float(), nullable=True),
        sa.Column("total_quality_score", sa.Float(), nullable=True),
        sa.Column("photo_sufficient", sa.Boolean(), nullable=True),
        sa.Column("damage_visibility_summary", sa.Text(), nullable=False),
        sa.Column("provider_latency_ms", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=50), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "analysis_mode IN ('fast', 'detailed')",
            name="ck_image_assessment_mode",
        ),
        sa.CheckConstraint(
            "status IN ('completed', 'failed')",
            name="ck_image_assessment_status",
        ),
        sa.CheckConstraint(
            "provider_latency_ms >= 0",
            name="ck_image_assessment_latency_nonnegative",
        ),
        sa.CheckConstraint(
            "light_score IS NULL OR light_score BETWEEN 0 AND 100",
            name="ck_image_assessment_light_score",
        ),
        sa.CheckConstraint(
            "sharpness_score IS NULL OR sharpness_score BETWEEN 0 AND 100",
            name="ck_image_assessment_sharpness_score",
        ),
        sa.CheckConstraint(
            "resolution_score IS NULL OR resolution_score BETWEEN 0 AND 100",
            name="ck_image_assessment_resolution_score",
        ),
        sa.CheckConstraint(
            "total_quality_score IS NULL OR total_quality_score BETWEEN 0 AND 100",
            name="ck_image_assessment_total_score",
        ),
        sa.CheckConstraint(
            "(status = 'completed' AND light_score IS NOT NULL "
            "AND sharpness_score IS NOT NULL AND resolution_score IS NOT NULL "
            "AND total_quality_score IS NOT NULL) OR "
            "(status = 'failed' AND light_score IS NULL "
            "AND sharpness_score IS NULL AND resolution_score IS NULL "
            "AND total_quality_score IS NULL)",
            name="ck_image_assessment_score_state",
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
            name="fk_image_assessment_request_business",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["request_image_id", "business_id"],
            ["request_images.id", "request_images.business_id"],
            name="fk_image_assessment_image_business",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_image_assessments_business_id", "image_assessments", ["business_id"]
    )
    op.create_index(
        "ix_image_assessments_service_request_id",
        "image_assessments",
        ["service_request_id"],
    )
    op.create_index(
        "ix_image_assessments_request_image_id",
        "image_assessments",
        ["request_image_id"],
    )
    op.create_index(
        "ix_image_assessments_requested_by_user_id",
        "image_assessments",
        ["requested_by_user_id"],
    )
    op.create_index(
        "ix_image_assessments_created_at", "image_assessments", ["created_at"]
    )
    op.create_index(
        "ix_image_assessments_request_created",
        "image_assessments",
        ["service_request_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_image_assessments_request_created", table_name="image_assessments"
    )
    op.drop_index("ix_image_assessments_created_at", table_name="image_assessments")
    op.drop_index(
        "ix_image_assessments_requested_by_user_id", table_name="image_assessments"
    )
    op.drop_index(
        "ix_image_assessments_request_image_id", table_name="image_assessments"
    )
    op.drop_index(
        "ix_image_assessments_service_request_id", table_name="image_assessments"
    )
    op.drop_index("ix_image_assessments_business_id", table_name="image_assessments")
    op.drop_table("image_assessments")

    op.drop_index("uq_request_images_current", table_name="request_images")
    op.drop_index("ix_request_images_created_at", table_name="request_images")
    op.drop_index(
        "ix_request_images_created_by_user_id", table_name="request_images"
    )
    op.drop_index(
        "ix_request_images_service_request_id", table_name="request_images"
    )
    op.drop_index("ix_request_images_business_id", table_name="request_images")
    op.drop_table("request_images")
