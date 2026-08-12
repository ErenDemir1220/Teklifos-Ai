"""Add TEKLIFOS appointments, work orders, and status history.

Revision ID: 0011_teklifos_workflow
Revises: 0010_teklifos_quote
"""

from __future__ import annotations

from uuid import uuid4

import sqlalchemy as sa
from alembic import context, op

revision = "0011_teklifos_workflow"
down_revision = "0010_teklifos_quote"
branch_labels = None
depends_on = None


def _create_appointments() -> None:
    op.create_table(
        "appointments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("service_request_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('scheduled', 'cancelled', 'completed')",
            name="ck_appointment_status",
        ),
        sa.CheckConstraint("ends_at > starts_at", name="ck_appointment_time_range"),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_appointment_request_business",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["business_id", "assigned_user_id"],
            ["business_memberships.business_id", "business_memberships.user_id"],
            name="fk_appointment_membership",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "business_id", name="uq_appointment_id_business"),
    )
    for column in (
        "business_id",
        "service_request_id",
        "assigned_user_id",
        "created_by_user_id",
        "starts_at",
        "ends_at",
    ):
        op.create_index(f"ix_appointments_{column}", "appointments", [column])
    op.create_index(
        "ix_appointments_assignee_range",
        "appointments",
        ["business_id", "assigned_user_id", "starts_at", "ends_at"],
    )
    op.create_index(
        "uq_appointments_active_request",
        "appointments",
        ["service_request_id"],
        unique=True,
        sqlite_where=sa.text("status = 'scheduled'"),
        postgresql_where=sa.text("status = 'scheduled'"),
    )


def _create_work_orders() -> None:
    op.create_table(
        "work_orders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("service_request_id", sa.Uuid(), nullable=False),
        sa.Column("assigned_user_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("actual_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("actual_duration_minutes", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "priority IN ('normal', 'urgent')",
            name="ck_work_order_priority",
        ),
        sa.CheckConstraint(
            "status IN ('APPROVED', 'APPOINTMENT_SCHEDULED', 'IN_PROGRESS', "
            "'WAITING_FOR_PART', 'COMPLETED', 'CANCELLED')",
            name="ck_work_order_status",
        ),
        sa.CheckConstraint(
            "actual_price IS NULL OR actual_price >= 0",
            name="ck_work_order_actual_price",
        ),
        sa.CheckConstraint(
            "actual_duration_minutes IS NULL OR actual_duration_minutes > 0",
            name="ck_work_order_actual_duration",
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_work_order_request_business",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["business_id", "assigned_user_id"],
            ["business_memberships.business_id", "business_memberships.user_id"],
            name="fk_work_order_membership",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "business_id", name="uq_work_order_id_business"),
        sa.UniqueConstraint(
            "service_request_id", name="uq_work_order_service_request"
        ),
    )
    for column in (
        "business_id",
        "service_request_id",
        "assigned_user_id",
        "created_by_user_id",
        "updated_by_user_id",
        "created_at",
    ):
        op.create_index(f"ix_work_orders_{column}", "work_orders", [column])
    op.create_index(
        "ix_work_orders_business_status",
        "work_orders",
        ["business_id", "status", "created_at"],
    )


def _create_status_history() -> None:
    statuses = (
        "'NEW', 'ANALYZED', 'QUOTATION_CREATED', "
        "'WAITING_CUSTOMER_APPROVAL', 'APPROVED', 'APPOINTMENT_SCHEDULED', "
        "'IN_PROGRESS', 'WAITING_FOR_PART', 'COMPLETED', 'REJECTED', 'CANCELLED'"
    )
    op.create_table(
        "status_history",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("business_id", sa.Uuid(), nullable=False),
        sa.Column("service_request_id", sa.Uuid(), nullable=False),
        sa.Column("previous_status", sa.String(length=40), nullable=True),
        sa.Column("new_status", sa.String(length=40), nullable=False),
        sa.Column("changed_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"previous_status IS NULL OR previous_status IN ({statuses})",
            name="ck_status_history_previous",
        ),
        sa.CheckConstraint(
            f"new_status IN ({statuses})", name="ck_status_history_new"
        ),
        sa.ForeignKeyConstraint(
            ["business_id"], ["businesses.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_user_id"], ["user_accounts.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["service_request_id", "business_id"],
            ["service_requests.id", "service_requests.business_id"],
            name="fk_status_history_request_business",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in (
        "business_id",
        "service_request_id",
        "changed_by_user_id",
        "created_at",
    ):
        op.create_index(f"ix_status_history_{column}", "status_history", [column])
    op.create_index(
        "ix_status_history_request_created",
        "status_history",
        ["service_request_id", "created_at"],
    )


def _backfill_stage_four_statuses() -> None:
    if context.is_offline_mode():
        return

    connection = op.get_bind()
    metadata = sa.MetaData()
    requests = sa.Table("service_requests", metadata, autoload_with=connection)
    estimations = sa.Table("estimations", metadata, autoload_with=connection)
    quotations = sa.Table("quotations", metadata, autoload_with=connection)
    history = sa.Table("status_history", metadata, autoload_with=connection)

    def history_id() -> object:
        value = uuid4()
        return value.hex if connection.dialect.name == "sqlite" else value

    for request in connection.execute(
        sa.select(
            requests.c.id,
            requests.c.business_id,
            requests.c.status,
        ).where(requests.c.status.in_(["NEW", "ANALYZED"]))
    ).mappings():
        current = request["status"]
        estimation = connection.execute(
            sa.select(
                estimations.c.requested_by_user_id,
                estimations.c.created_at,
            )
            .where(estimations.c.service_request_id == request["id"])
            .order_by(estimations.c.created_at, estimations.c.id)
            .limit(1)
        ).mappings().first()
        quotation = connection.execute(
            sa.select(
                quotations.c.created_by_user_id,
                quotations.c.created_at,
            )
            .where(quotations.c.service_request_id == request["id"])
            .order_by(quotations.c.created_at, quotations.c.id)
            .limit(1)
        ).mappings().first()

        if current == "NEW" and estimation is not None:
            connection.execute(
                history.insert().values(
                    id=history_id(),
                    business_id=request["business_id"],
                    service_request_id=request["id"],
                    previous_status="NEW",
                    new_status="ANALYZED",
                    changed_by_user_id=estimation["requested_by_user_id"],
                    note="Aşama 4 analiz kaydı migration sırasında durum geçmişine alındı.",
                    created_at=estimation["created_at"],
                )
            )
            current = "ANALYZED"

        if current == "ANALYZED" and quotation is not None:
            connection.execute(
                history.insert().values(
                    id=history_id(),
                    business_id=request["business_id"],
                    service_request_id=request["id"],
                    previous_status="ANALYZED",
                    new_status="QUOTATION_CREATED",
                    changed_by_user_id=quotation["created_by_user_id"],
                    note="Aşama 4 teklif kaydı migration sırasında durum geçmişine alındı.",
                    created_at=quotation["created_at"],
                )
            )
            current = "QUOTATION_CREATED"

        if current != request["status"]:
            connection.execute(
                requests.update()
                .where(requests.c.id == request["id"])
                .values(status=current)
            )


def upgrade() -> None:
    _create_appointments()
    _create_work_orders()
    _create_status_history()
    _backfill_stage_four_statuses()


def downgrade() -> None:
    op.drop_index("ix_status_history_request_created", table_name="status_history")
    for column in reversed(
        ("business_id", "service_request_id", "changed_by_user_id", "created_at")
    ):
        op.drop_index(f"ix_status_history_{column}", table_name="status_history")
    op.drop_table("status_history")

    op.drop_index("ix_work_orders_business_status", table_name="work_orders")
    for column in reversed(
        (
            "business_id",
            "service_request_id",
            "assigned_user_id",
            "created_by_user_id",
            "updated_by_user_id",
            "created_at",
        )
    ):
        op.drop_index(f"ix_work_orders_{column}", table_name="work_orders")
    op.drop_table("work_orders")

    op.drop_index("uq_appointments_active_request", table_name="appointments")
    op.drop_index("ix_appointments_assignee_range", table_name="appointments")
    for column in reversed(
        (
            "business_id",
            "service_request_id",
            "assigned_user_id",
            "created_by_user_id",
            "starts_at",
            "ends_at",
        )
    ):
        op.drop_index(f"ix_appointments_{column}", table_name="appointments")
    op.drop_table("appointments")
