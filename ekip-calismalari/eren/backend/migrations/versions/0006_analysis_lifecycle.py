"""Add product image, analysis audit, usage, campaign link, and consent tables.

Revision ID: 0006_analysis_lifecycle
Revises: 0005_product_requests
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006_analysis_lifecycle"
down_revision = "0005_product_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "plan_definitions",
        sa.Column(
            "product_image_storage_limit_bytes",
            sa.BigInteger(),
            nullable=False,
            server_default=str(100 * 1024 * 1024),
        ),
    )
    op.add_column(
        "plan_definitions",
        sa.Column(
            "product_image_version_limit",
            sa.Integer(),
            nullable=False,
            server_default="30",
        ),
    )
    op.add_column(
        "plan_definitions",
        sa.Column(
            "hourly_product_image_upload_limit",
            sa.Integer(),
            nullable=False,
            server_default="20",
        ),
    )
    op.create_table(
        "product_image_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("change_number", sa.Integer(), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=False),
        sa.Column("storage_locator", sa.String(length=2048), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("content_type", sa.String(length=100), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True),
        sa.Column("width_pixels", sa.Integer(), nullable=True),
        sa.Column("height_pixels", sa.Integer(), nullable=True),
        sa.Column("content_sha256", sa.String(length=64), nullable=True),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("credit_due", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "version_number >= 1", name="ck_product_image_version_positive"
        ),
        sa.CheckConstraint(
            "change_number >= 0", name="ck_product_image_change_nonnegative"
        ),
        sa.CheckConstraint(
            "source_type IN ('url', 'upload')",
            name="ck_product_image_source_type",
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["product_id", "business_id"],
            ["products.id", "products.business_id"],
            name="fk_product_image_product_business",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "product_id",
            "version_number",
            name="uq_product_image_version_number",
        ),
    )
    op.create_index(
        "ix_product_image_versions_business_id",
        "product_image_versions",
        ["business_id"],
    )
    op.create_index(
        "ix_product_image_versions_product_id",
        "product_image_versions",
        ["product_id"],
    )
    op.create_index(
        "ix_product_image_versions_created_by_user_id",
        "product_image_versions",
        ["created_by_user_id"],
    )
    op.create_index(
        "ix_product_image_versions_created_at",
        "product_image_versions",
        ["created_at"],
    )
    op.create_index(
        "uq_product_image_versions_current",
        "product_image_versions",
        ["product_id"],
        unique=True,
        sqlite_where=sa.text("is_current = 1"),
        postgresql_where=sa.text("is_current"),
    )

    # Existing products predate immutable image versions. Preserve every
    # catalog image as version 1 so analysis and history endpoints keep seeing
    # the image after this migration. There is no trustworthy historical actor,
    # therefore created_by_user_id intentionally remains NULL for backfilled rows.
    products = sa.table(
        "products",
        sa.column("id", sa.Uuid()),
        sa.column("business_id", sa.Uuid()),
        sa.column("image_url", sa.String(length=2048)),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    image_versions = sa.table(
        "product_image_versions",
        sa.column("id", sa.Uuid()),
        sa.column("business_id", sa.Uuid()),
        sa.column("product_id", sa.Uuid()),
        sa.column("created_by_user_id", sa.Uuid()),
        sa.column("version_number", sa.Integer()),
        sa.column("change_number", sa.Integer()),
        sa.column("source_type", sa.String(length=20)),
        sa.column("storage_locator", sa.String(length=2048)),
        sa.column("is_current", sa.Boolean()),
        sa.column("credit_due", sa.Boolean()),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    op.execute(
        image_versions.insert().from_select(
            [
                "id",
                "business_id",
                "product_id",
                "created_by_user_id",
                "version_number",
                "change_number",
                "source_type",
                "storage_locator",
                "is_current",
                "credit_due",
                "created_at",
            ],
            sa.select(
                products.c.id,
                products.c.business_id,
                products.c.id,
                sa.null(),
                sa.literal(1),
                sa.literal(0),
                sa.literal("url"),
                products.c.image_url,
                sa.true(),
                sa.false(),
                products.c.created_at,
            ).where(products.c.image_url.is_not(None)),
        )
    )

    op.create_table(
        "file_cleanup_tasks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("storage_locator", sa.String(length=2048), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'completed')",
            name="ck_file_cleanup_task_status",
        ),
        sa.CheckConstraint(
            "attempts >= 0",
            name="ck_file_cleanup_task_attempts",
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("business_id", "status", "created_at"):
        op.create_index(
            f"ix_file_cleanup_tasks_{column}",
            "file_cleanup_tasks",
            [column],
        )

    op.create_table(
        "analysis_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("product_image_version_id", sa.Uuid(), nullable=True),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("trigger_source", sa.String(length=20), nullable=False),
        sa.Column("analysis_mode", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("contract_version", sa.String(length=20), nullable=False),
        sa.Column("input_snapshot", sa.JSON(), nullable=False),
        sa.Column("image_analysis", sa.JSON(), nullable=True),
        sa.Column("ml_prediction", sa.JSON(), nullable=True),
        sa.Column("analysis_sources", sa.JSON(), nullable=False),
        sa.Column("model_versions", sa.JSON(), nullable=False),
        sa.Column("provider_latency_ms", sa.Integer(), nullable=True),
        sa.Column("error_code", sa.String(length=80), nullable=True),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column(
            "warnings",
            sa.JSON(),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "trigger_source IN ('product', 'campaign')",
            name="ck_analysis_run_trigger_source",
        ),
        sa.CheckConstraint(
            "analysis_mode IN ('fast', 'detailed')",
            name="ck_analysis_run_mode",
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'cv_running', 'ml_running', 'completed', 'failed')",
            name="ck_analysis_run_status",
        ),
        sa.CheckConstraint(
            "provider_latency_ms IS NULL OR provider_latency_ms >= 0",
            name="ck_analysis_run_latency_nonnegative",
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["product_id", "business_id"],
            ["products.id", "products.business_id"],
            name="fk_analysis_run_product_business",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["product_image_version_id"],
            ["product_image_versions.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "business_id", name="uq_analysis_run_id_business"),
    )
    for column in (
        "business_id",
        "product_id",
        "product_image_version_id",
        "requested_by_user_id",
        "status",
        "started_at",
        "created_at",
    ):
        op.create_index(f"ix_analysis_runs_{column}", "analysis_runs", [column])

    op.create_table(
        "product_analysis_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key_hash", sa.String(length=64), nullable=False),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("analysis_run_id", sa.Uuid(), nullable=True),
        sa.Column("response_snapshot", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'completed')",
            name="ck_product_analysis_request_status",
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["product_id"], ["products.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["analysis_run_id"], ["analysis_runs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id",
            "actor_user_id",
            "product_id",
            "idempotency_key_hash",
            name="uq_product_analysis_request_scope_key",
        ),
    )
    for column in (
        "business_id",
        "actor_user_id",
        "product_id",
        "status",
        "analysis_run_id",
        "created_at",
    ):
        op.create_index(
            f"ix_product_analysis_requests_{column}",
            "product_analysis_requests",
            [column],
        )

    op.create_table(
        "analysis_usage_ledger",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("analysis_run_id", sa.Uuid(), nullable=False),
        sa.Column("product_image_version_id", sa.Uuid(), nullable=True),
        sa.Column("metric", sa.String(length=40), nullable=False),
        sa.Column("charged_quantity", sa.Integer(), nullable=False),
        sa.Column("policy_code", sa.String(length=80), nullable=False),
        sa.Column("reason", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "charged_quantity >= 0 AND charged_quantity <= 100",
            name="ck_analysis_usage_quantity",
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["analysis_run_id", "business_id"],
            ["analysis_runs.id", "analysis_runs.business_id"],
            name="fk_analysis_usage_run_business",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["product_image_version_id"],
            ["product_image_versions.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("analysis_run_id", name="uq_analysis_usage_run"),
    )
    for column in (
        "business_id",
        "analysis_run_id",
        "product_image_version_id",
        "created_at",
    ):
        op.create_index(
            f"ix_analysis_usage_ledger_{column}",
            "analysis_usage_ledger",
            [column],
        )

    op.create_table(
        "campaign_analysis_links",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("campaign_id", sa.Uuid(), nullable=False),
        sa.Column("analysis_run_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["analysis_run_id"], ["analysis_runs.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaigns.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", name="uq_campaign_analysis_campaign"),
    )
    op.create_index(
        "ix_campaign_analysis_links_campaign_id",
        "campaign_analysis_links",
        ["campaign_id"],
    )
    op.create_index(
        "ix_campaign_analysis_links_analysis_run_id",
        "campaign_analysis_links",
        ["analysis_run_id"],
    )

    op.create_table(
        "model_training_consent_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(length=20), nullable=False),
        sa.Column("policy_version", sa.String(length=40), nullable=False),
        sa.Column("notice_sha256", sa.String(length=64), nullable=False),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "decision IN ('granted', 'revoked')",
            name="ck_model_training_consent_decision",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("business_id", "actor_user_id", "decision", "created_at"):
        op.create_index(
            f"ix_model_training_consent_events_{column}",
            "model_training_consent_events",
            [column],
        )


def downgrade() -> None:
    for column in ("created_at", "decision", "actor_user_id", "business_id"):
        op.drop_index(
            f"ix_model_training_consent_events_{column}",
            table_name="model_training_consent_events",
        )
    op.drop_table("model_training_consent_events")

    op.drop_index(
        "ix_campaign_analysis_links_analysis_run_id",
        table_name="campaign_analysis_links",
    )
    op.drop_index(
        "ix_campaign_analysis_links_campaign_id",
        table_name="campaign_analysis_links",
    )
    op.drop_table("campaign_analysis_links")

    for column in (
        "created_at",
        "product_image_version_id",
        "analysis_run_id",
        "business_id",
    ):
        op.drop_index(
            f"ix_analysis_usage_ledger_{column}",
            table_name="analysis_usage_ledger",
        )
    op.drop_table("analysis_usage_ledger")

    for column in (
        "created_at",
        "analysis_run_id",
        "status",
        "product_id",
        "actor_user_id",
        "business_id",
    ):
        op.drop_index(
            f"ix_product_analysis_requests_{column}",
            table_name="product_analysis_requests",
        )
    op.drop_table("product_analysis_requests")

    for column in (
        "created_at",
        "started_at",
        "status",
        "requested_by_user_id",
        "product_image_version_id",
        "product_id",
        "business_id",
    ):
        op.drop_index(f"ix_analysis_runs_{column}", table_name="analysis_runs")
    op.drop_table("analysis_runs")

    for column in ("created_at", "status", "business_id"):
        op.drop_index(
            f"ix_file_cleanup_tasks_{column}",
            table_name="file_cleanup_tasks",
        )
    op.drop_table("file_cleanup_tasks")

    op.drop_index(
        "uq_product_image_versions_current",
        table_name="product_image_versions",
    )
    for column in (
        "created_at",
        "created_by_user_id",
        "product_id",
        "business_id",
    ):
        op.drop_index(
            f"ix_product_image_versions_{column}",
            table_name="product_image_versions",
        )
    op.drop_table("product_image_versions")

    op.drop_column("plan_definitions", "hourly_product_image_upload_limit")
    op.drop_column("plan_definitions", "product_image_version_limit")
    op.drop_column("plan_definitions", "product_image_storage_limit_bytes")
