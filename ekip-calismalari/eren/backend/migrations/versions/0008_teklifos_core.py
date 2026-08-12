"""Add TEKLİFOS customer, service-request, and catalog core.

Revision ID: 0008_teklifos_core
Revises: 0007_numeric_constraints
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import context, op

revision = "0008_teklifos_core"
down_revision = "0007_numeric_constraints"
branch_labels = None
depends_on = None


DEVICE_TYPES = "'SMARTPHONE', 'LAPTOP'"
FAULT_CATEGORIES = (
    "'SCREEN_DAMAGE', 'TOUCHSCREEN_FAILURE', 'BATTERY_ISSUE', "
    "'CHARGING_PORT_OR_ADAPTER', 'CAMERA_ISSUE', "
    "'SPEAKER_OR_MICROPHONE', 'LIQUID_CONTACT', 'SOFTWARE_ISSUE', "
    "'DEVICE_NOT_POWERING_ON', 'OVERHEATING', 'SLOW_PERFORMANCE', "
    "'DISK_FAILURE', 'RAM_ISSUE', 'KEYBOARD_OR_TOUCHPAD', "
    "'SOFTWARE_INSTALLATION', 'OTHER'"
)
REQUEST_STATUSES = (
    "'NEW', 'ANALYZED', 'QUOTATION_CREATED', "
    "'WAITING_CUSTOMER_APPROVAL', 'APPROVED', 'APPOINTMENT_SCHEDULED', "
    "'IN_PROGRESS', 'WAITING_FOR_PART', 'COMPLETED', 'REJECTED', "
    "'CANCELLED'"
)


def upgrade() -> None:
    existing_business_columns = (
        set()
        if context.is_offline_mode()
        else {
            column["name"]
            for column in sa.inspect(op.get_bind()).get_columns("businesses")
        }
    )
    business_columns = (
        sa.Column("phone_number", sa.String(length=16), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column(
            "working_start_time",
            sa.Time(),
            nullable=False,
            server_default=sa.text("'09:00:00'"),
        ),
        sa.Column(
            "working_end_time",
            sa.Time(),
            nullable=False,
            server_default=sa.text("'18:00:00'"),
        ),
        sa.Column(
            "default_slot_minutes",
            sa.Integer(),
            nullable=False,
            server_default="30",
        ),
    )
    for column in business_columns:
        if column.name not in existing_business_columns:
            op.add_column("businesses", column)
    with op.batch_alter_table("businesses") as batch:
        batch.create_check_constraint(
            "ck_business_working_hours",
            "working_start_time < working_end_time",
        )
        batch.create_check_constraint(
            "ck_business_default_slot_minutes",
            "default_slot_minutes BETWEEN 5 AND 480",
        )

    op.create_table(
        "customers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("phone", sa.String(length=16), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "business_id", name="uq_customer_id_business"),
    )
    op.create_index("ix_customers_business_id", "customers", ["business_id"])
    op.create_index(
        "ix_customers_business_created",
        "customers",
        ["business_id", "created_at"],
    )

    op.create_table(
        "service_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("tracking_code", sa.String(length=32), nullable=False),
        sa.Column("device_type", sa.String(length=30), nullable=False),
        sa.Column("brand", sa.String(length=100), nullable=True),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column("serial_number", sa.String(length=160), nullable=True),
        sa.Column("fault_category", sa.String(length=50), nullable=False),
        sa.Column("customer_description", sa.Text(), nullable=False),
        sa.Column("device_operational", sa.Boolean(), nullable=False),
        sa.Column("touchscreen_operational", sa.Boolean(), nullable=True),
        sa.Column("charging_operational", sa.Boolean(), nullable=True),
        sa.Column("data_loss_risk", sa.Boolean(), nullable=False),
        sa.Column("liquid_contact", sa.Boolean(), nullable=False),
        sa.Column("battery_swelling", sa.Boolean(), nullable=False),
        sa.Column("overheating", sa.Boolean(), nullable=False),
        sa.Column("burning_smell", sa.Boolean(), nullable=False),
        sa.Column("electrical_hazard", sa.Boolean(), nullable=False),
        sa.Column("damage_visible_by_user", sa.Boolean(), nullable=True),
        sa.Column("preferred_date", sa.Date(), nullable=True),
        sa.Column("preferred_time", sa.Time(), nullable=True),
        sa.Column("urgent_requested", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"device_type IN ({DEVICE_TYPES})",
            name="ck_service_request_device_type",
        ),
        sa.CheckConstraint(
            f"fault_category IN ({FAULT_CATEGORIES})",
            name="ck_service_request_fault_category",
        ),
        sa.CheckConstraint(
            f"status IN ({REQUEST_STATUSES})",
            name="ck_service_request_status",
        ),
        sa.CheckConstraint(
            "length(customer_description) >= 10",
            name="ck_service_request_description_length",
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["customer_id", "business_id"],
            ["customers.id", "customers.business_id"],
            name="fk_service_request_customer_business",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "id", "business_id", name="uq_service_request_id_business"
        ),
        sa.UniqueConstraint(
            "business_id",
            "tracking_code",
            name="uq_service_request_business_tracking",
        ),
    )
    op.create_index(
        "ix_service_requests_business_id", "service_requests", ["business_id"]
    )
    op.create_index(
        "ix_service_requests_customer_id", "service_requests", ["customer_id"]
    )
    op.create_index(
        "ix_service_requests_business_status",
        "service_requests",
        ["business_id", "status", "created_at"],
    )

    op.create_table(
        "service_catalog_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("device_type", sa.String(length=30), nullable=False),
        sa.Column("brand", sa.String(length=100), nullable=True),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column("fault_category", sa.String(length=50), nullable=False),
        sa.Column("service_name", sa.String(length=180), nullable=False),
        sa.Column("minimum_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("maximum_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("minimum_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("maximum_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("required_part", sa.String(length=180), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"device_type IN ({DEVICE_TYPES})",
            name="ck_service_catalog_device_type",
        ),
        sa.CheckConstraint(
            f"fault_category IN ({FAULT_CATEGORIES})",
            name="ck_service_catalog_fault_category",
        ),
        sa.CheckConstraint(
            "minimum_price >= 0 AND maximum_price >= minimum_price",
            name="ck_service_catalog_price_range",
        ),
        sa.CheckConstraint(
            "minimum_duration_minutes > 0 "
            "AND maximum_duration_minutes >= minimum_duration_minutes",
            name="ck_service_catalog_duration_range",
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "id", "business_id", name="uq_service_catalog_item_id_business"
        ),
    )
    op.create_index(
        "ix_service_catalog_items_business_id",
        "service_catalog_items",
        ["business_id"],
    )
    op.create_index(
        "ix_service_catalog_match",
        "service_catalog_items",
        ["business_id", "device_type", "fault_category", "is_active"],
    )

    op.create_table(
        "teklifos_idempotency_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=False),
        sa.Column("operation", sa.String(length=50), nullable=False),
        sa.Column("idempotency_key_hash", sa.String(length=64), nullable=False),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=50), nullable=False),
        sa.Column("resource_id", sa.Uuid(), nullable=False),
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
            "operation",
            "idempotency_key_hash",
            name="uq_teklifos_idempotency_scope_key",
        ),
    )
    op.create_index(
        "ix_teklifos_idempotency_records_business_id",
        "teklifos_idempotency_records",
        ["business_id"],
    )
    op.create_index(
        "ix_teklifos_idempotency_records_actor_user_id",
        "teklifos_idempotency_records",
        ["actor_user_id"],
    )
    op.create_index(
        "ix_teklifos_idempotency_records_resource_id",
        "teklifos_idempotency_records",
        ["resource_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_teklifos_idempotency_records_resource_id",
        table_name="teklifos_idempotency_records",
    )
    op.drop_index(
        "ix_teklifos_idempotency_records_actor_user_id",
        table_name="teklifos_idempotency_records",
    )
    op.drop_index(
        "ix_teklifos_idempotency_records_business_id",
        table_name="teklifos_idempotency_records",
    )
    op.drop_table("teklifos_idempotency_records")

    op.drop_index("ix_service_catalog_match", table_name="service_catalog_items")
    op.drop_index(
        "ix_service_catalog_items_business_id", table_name="service_catalog_items"
    )
    op.drop_table("service_catalog_items")

    op.drop_index(
        "ix_service_requests_business_status", table_name="service_requests"
    )
    op.drop_index(
        "ix_service_requests_customer_id", table_name="service_requests"
    )
    op.drop_index(
        "ix_service_requests_business_id", table_name="service_requests"
    )
    op.drop_table("service_requests")

    op.drop_index("ix_customers_business_created", table_name="customers")
    op.drop_index("ix_customers_business_id", table_name="customers")
    op.drop_table("customers")

    with op.batch_alter_table("businesses") as batch:
        batch.drop_constraint("ck_business_default_slot_minutes", type_="check")
        batch.drop_constraint("ck_business_working_hours", type_="check")
        batch.drop_column("default_slot_minutes")
        batch.drop_column("working_end_time")
        batch.drop_column("working_start_time")
        batch.drop_column("address")
        batch.drop_column("email")
        batch.drop_column("phone_number")
