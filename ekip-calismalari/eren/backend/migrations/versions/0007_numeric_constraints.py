"""Add database-level bounds for financial, quota, and counter fields.

Revision ID: 0007_numeric_constraints
Revises: 0006_analysis_lifecycle
"""

from __future__ import annotations

from alembic import op

revision = "0007_numeric_constraints"
down_revision = "0006_analysis_lifecycle"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("businesses") as batch:
        batch.create_check_constraint(
            "ck_business_profit_target_range",
            "default_profit_target_percentage BETWEEN -50 AND 100",
        )
        batch.create_check_constraint(
            "ck_business_max_discount_range",
            "max_automatic_discount_percentage BETWEEN 0 AND 100",
        )

    with op.batch_alter_table("plan_definitions") as batch:
        batch.create_check_constraint(
            "ck_plan_limits_valid",
            "product_limit >= 0 "
            "AND monthly_campaign_recommendation_limit >= 0 "
            "AND monthly_image_analysis_limit >= 0 "
            "AND product_image_storage_limit_bytes >= 0 "
            "AND product_image_version_limit >= 1 "
            "AND hourly_product_image_upload_limit >= 1 "
            "AND active_qr_campaign_limit >= 0 "
            "AND team_member_limit >= 1 "
            "AND (history_days IS NULL OR history_days >= 1)",
        )

    with op.batch_alter_table("products") as batch:
        batch.create_check_constraint(
            "ck_product_financial_quantity_bounds",
            "price > 0 AND cost >= 0 AND stock BETWEEN 0 AND 1000000",
        )
        batch.create_check_constraint(
            "ck_product_profit_target_range",
            "profit_target_percentage IS NULL "
            "OR profit_target_percentage BETWEEN -50 AND 100",
        )
        batch.create_check_constraint(
            "ck_product_max_discount_range",
            "max_automatic_discount_percentage IS NULL "
            "OR max_automatic_discount_percentage BETWEEN 0 AND 100",
        )

    with op.batch_alter_table("campaigns") as batch:
        batch.create_check_constraint(
            "ck_campaign_discount_nonnegative",
            "discount_value IS NULL OR discount_value >= 0",
        )
        batch.create_check_constraint(
            "ck_campaign_price_nonnegative",
            "discounted_price IS NULL OR discounted_price >= 0",
        )
        batch.create_check_constraint(
            "ck_campaign_metrics_nonnegative",
            "qr_view_count >= 0 AND redemption_count >= 0 "
            "AND sold_quantity >= 0 AND realized_revenue >= 0",
        )


def downgrade() -> None:
    with op.batch_alter_table("campaigns") as batch:
        batch.drop_constraint(
            "ck_campaign_metrics_nonnegative",
            type_="check",
        )
        batch.drop_constraint(
            "ck_campaign_price_nonnegative",
            type_="check",
        )
        batch.drop_constraint(
            "ck_campaign_discount_nonnegative",
            type_="check",
        )

    with op.batch_alter_table("products") as batch:
        batch.drop_constraint(
            "ck_product_max_discount_range",
            type_="check",
        )
        batch.drop_constraint(
            "ck_product_profit_target_range",
            type_="check",
        )
        batch.drop_constraint(
            "ck_product_financial_quantity_bounds",
            type_="check",
        )

    with op.batch_alter_table("plan_definitions") as batch:
        batch.drop_constraint("ck_plan_limits_valid", type_="check")

    with op.batch_alter_table("businesses") as batch:
        batch.drop_constraint(
            "ck_business_max_discount_range",
            type_="check",
        )
        batch.drop_constraint(
            "ck_business_profit_target_range",
            type_="check",
        )
