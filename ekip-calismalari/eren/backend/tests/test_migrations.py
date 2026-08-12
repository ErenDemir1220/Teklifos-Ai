"""Regression tests for Alembic migration ordering and portability."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

BACKEND_ROOT = Path(__file__).resolve().parents[1]
LONG_REVISION = "0004_campaign_recommendation_idempotency"


class MigrationRegressionTests(unittest.TestCase):
    def test_workflow_migration_backfills_existing_analysis_and_quote(self) -> None:
        with tempfile.TemporaryDirectory(
            ignore_cleanup_errors=True
        ) as temporary_directory:
            database_path = Path(temporary_directory) / "workflow-backfill.db"
            env = os.environ.copy()
            env["ESNAFOS_DATABASE_URL"] = "sqlite:///" + database_path.as_posix()
            env["PYTHONIOENCODING"] = "utf-8"

            before = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "0010_teklifos_quote"],
                cwd=BACKEND_ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                timeout=30,
            )
            self.assertEqual(0, before.returncode, before.stderr)

            user_id = uuid4().hex
            business_id = uuid4().hex
            membership_id = uuid4().hex
            customer_id = uuid4().hex
            request_id = uuid4().hex
            estimation_id = uuid4().hex
            quotation_id = uuid4().hex
            now = "2026-08-04 09:00:00+00:00"
            with sqlite3.connect(database_path) as connection:
                connection.execute(
                    "INSERT INTO user_accounts (id, email, display_name, password_hash, is_active, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (user_id, "workflow@example.test", "Workflow Owner", "unused", 1, now, now),
                )
                connection.execute(
                    "INSERT INTO businesses (id, name, sector, city, admin_user_id, default_profit_target_percentage, max_automatic_discount_percentage, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (business_id, "Workflow Business", "Service", "Ankara", user_id, 0, 30, now, now),
                )
                connection.execute(
                    "INSERT INTO business_memberships (id, business_id, user_id, role, is_active, joined_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (membership_id, business_id, user_id, "admin", 1, now),
                )
                connection.execute(
                    "INSERT INTO customers (id, business_id, full_name, phone, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (customer_id, business_id, "Migration Customer", "+905551112233", now, now),
                )
                connection.execute(
                    """
                    INSERT INTO service_requests (
                        id, business_id, customer_id, tracking_code, device_type,
                        fault_category, customer_description, device_operational,
                        data_loss_risk, liquid_contact, battery_swelling, overheating,
                        burning_smell, electrical_hazard, urgent_requested, status,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        request_id, business_id, customer_id, "TS-MIGRATION", "SMARTPHONE",
                        "SCREEN_DAMAGE", "Existing stage four request", 1, 0, 0, 0, 0,
                        0, 0, 0, "NEW", now, now,
                    ),
                )
                connection.execute(
                    """
                    INSERT INTO estimations (
                        id, business_id, service_request_id, requested_by_user_id,
                        rule_version, catalog_match_level, urgency_score, urgency_level,
                        safety_score, safety_level, difficulty_score, difficulty_level,
                        confidence_score, requires_manual_review, reasons, warnings, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        estimation_id, business_id, request_id, user_id, "1.0", "none",
                        0, "normal", 0, "low", 0, "low", 20, 1, "[]", "[]", now,
                    ),
                )
                connection.execute(
                    """
                    INSERT INTO quotations (
                        id, business_id, service_request_id, estimation_id,
                        created_by_user_id, updated_by_user_id, quotation_number,
                        status, message, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        quotation_id, business_id, request_id, estimation_id, user_id,
                        user_id, "TKL-MIGRATION", "draft", "Existing quotation", now, now,
                    ),
                )

            upgraded = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=BACKEND_ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                timeout=30,
            )
            self.assertEqual(0, upgraded.returncode, upgraded.stderr)
            with sqlite3.connect(database_path) as connection:
                self.assertEqual(
                    ("QUOTATION_CREATED",),
                    connection.execute(
                        "SELECT status FROM service_requests WHERE id = ?", (request_id,)
                    ).fetchone(),
                )
                history = connection.execute(
                    "SELECT id, previous_status, new_status FROM status_history WHERE service_request_id = ? ORDER BY created_at, new_status",
                    (request_id,),
                ).fetchall()
            self.assertEqual(2, len(history))
            self.assertTrue(all(len(row[0]) == 32 for row in history))
            self.assertEqual(
                {("NEW", "ANALYZED"), ("ANALYZED", "QUOTATION_CREATED")},
                {(row[1], row[2]) for row in history},
            )

    def test_teklifos_core_resumes_after_business_columns_already_exist(self) -> None:
        with tempfile.TemporaryDirectory(
            ignore_cleanup_errors=True
        ) as temporary_directory:
            database_path = Path(temporary_directory) / "partial-teklifos-core.db"
            env = os.environ.copy()
            env["ESNAFOS_DATABASE_URL"] = "sqlite:///" + database_path.as_posix()
            env["PYTHONIOENCODING"] = "utf-8"

            before = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "0007_numeric_constraints"],
                cwd=BACKEND_ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                timeout=30,
            )
            self.assertEqual(0, before.returncode, before.stderr)

            with sqlite3.connect(database_path) as connection:
                connection.executescript(
                    """
                    ALTER TABLE businesses ADD COLUMN phone_number VARCHAR(16);
                    ALTER TABLE businesses ADD COLUMN email VARCHAR(320);
                    ALTER TABLE businesses ADD COLUMN address VARCHAR(500);
                    ALTER TABLE businesses ADD COLUMN working_start_time TIME NOT NULL DEFAULT '09:00:00';
                    ALTER TABLE businesses ADD COLUMN working_end_time TIME NOT NULL DEFAULT '18:00:00';
                    ALTER TABLE businesses ADD COLUMN default_slot_minutes INTEGER NOT NULL DEFAULT 30;
                    CREATE TABLE _alembic_tmp_interrupted (id INTEGER);
                    """
                )

            upgraded = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=BACKEND_ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                timeout=30,
            )
            self.assertEqual(0, upgraded.returncode, upgraded.stderr)

            with sqlite3.connect(database_path) as connection:
                self.assertEqual(
                    ("05033d31c62f",),
                    connection.execute(
                        "SELECT version_num FROM alembic_version"
                    ).fetchone(),
                )
                self.assertEqual(
                    1,
                    connection.execute(
                        "SELECT COUNT(*) FROM sqlite_master "
                        "WHERE type = 'table' AND name = 'service_requests'"
                    ).fetchone()[0],
                )
                self.assertEqual(
                    "ok",
                    connection.execute("PRAGMA integrity_check").fetchone()[0],
                )
                self.assertEqual(
                    0,
                    connection.execute(
                        "SELECT COUNT(*) FROM sqlite_master "
                        "WHERE type = 'table' "
                        "AND name = '_alembic_tmp_interrupted'"
                    ).fetchone()[0],
                )

    def test_postgresql_version_column_is_widened_before_long_revision(self) -> None:
        env = os.environ.copy()
        env["ESNAFOS_DATABASE_URL"] = (
            "postgresql+psycopg://offline@localhost/esnafos_sql"
        )
        env["PYTHONIOENCODING"] = "utf-8"
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
            cwd=BACKEND_ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            timeout=30,
        )

        self.assertEqual(0, result.returncode, result.stderr)
        self.assertGreater(len(LONG_REVISION), 32)
        normalized_sql = " ".join(result.stdout.split())
        widen_statement = (
            "ALTER TABLE alembic_version ALTER COLUMN version_num "
            "TYPE VARCHAR(64);"
        )
        revision_update = (
            "UPDATE alembic_version SET "
            f"version_num='{LONG_REVISION}'"
        )
        widen_position = normalized_sql.find(widen_statement)
        update_position = normalized_sql.find(revision_update)

        self.assertGreaterEqual(widen_position, 0, normalized_sql)
        self.assertGreaterEqual(update_position, 0, normalized_sql)
        self.assertLess(widen_position, update_position)

    def test_existing_product_image_is_backfilled_as_current_version(self) -> None:
        # Alembic/SQLite may retain a short-lived Windows file handle after the
        # subprocess exits; cleanup failure must not hide migration assertions.
        with tempfile.TemporaryDirectory(
            ignore_cleanup_errors=True
        ) as temporary_directory:
            database_path = Path(temporary_directory) / "migration.db"
            env = os.environ.copy()
            env["ESNAFOS_DATABASE_URL"] = "sqlite:///" + database_path.as_posix()
            env["PYTHONIOENCODING"] = "utf-8"

            before = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "0005_product_requests"],
                cwd=BACKEND_ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                timeout=30,
            )
            self.assertEqual(0, before.returncode, before.stderr)

            user_id = uuid4().hex
            business_id = uuid4().hex
            product_id = uuid4().hex
            now = "2026-07-21 09:00:00+00:00"
            image_url = "https://images.example.test/existing-product.jpg"
            with sqlite3.connect(database_path) as connection:
                connection.execute(
                    """
                    INSERT INTO user_accounts (
                        id, email, display_name, password_hash, is_active,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        "existing@example.test",
                        "Existing Owner",
                        "unused-test-hash",
                        1,
                        now,
                        now,
                    ),
                )
                connection.execute(
                    """
                    INSERT INTO businesses (
                        id, name, sector, city, admin_user_id,
                        default_profit_target_percentage,
                        max_automatic_discount_percentage, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        business_id,
                        "Existing Business",
                        "Retail",
                        "Ankara",
                        user_id,
                        0,
                        30,
                        now,
                        now,
                    ),
                )
                connection.execute(
                    """
                    INSERT INTO products (
                        id, business_id, name, category, price, cost, stock,
                        image_url, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        product_id,
                        business_id,
                        "Existing Product",
                        "Test",
                        100,
                        50,
                        3,
                        image_url,
                        now,
                        now,
                    ),
                )

            after = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=BACKEND_ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                timeout=30,
            )
            self.assertEqual(0, after.returncode, after.stderr)

            with sqlite3.connect(database_path) as connection:
                row = connection.execute(
                    """
                    SELECT id, product_id, created_by_user_id, version_number,
                           change_number, source_type, storage_locator,
                           is_current, credit_due
                    FROM product_image_versions
                    WHERE product_id = ?
                    """,
                    (product_id,),
                ).fetchone()

            self.assertEqual(
                (
                    product_id,
                    product_id,
                    None,
                    1,
                    0,
                    "url",
                    image_url,
                    1,
                    0,
                ),
                row,
            )

    def test_teklifos_core_roundtrip_preserves_legacy_rows(self) -> None:
        with tempfile.TemporaryDirectory(
            ignore_cleanup_errors=True
        ) as temporary_directory:
            database_path = Path(temporary_directory) / "teklifos-core.db"
            env = os.environ.copy()
            env["ESNAFOS_DATABASE_URL"] = "sqlite:///" + database_path.as_posix()
            env["PYTHONIOENCODING"] = "utf-8"

            before = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "0007_numeric_constraints"],
                cwd=BACKEND_ROOT,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
                timeout=30,
            )
            self.assertEqual(0, before.returncode, before.stderr)

            user_id = uuid4().hex
            business_id = uuid4().hex
            product_id = uuid4().hex
            now = "2026-08-04 09:00:00+00:00"
            with sqlite3.connect(database_path) as connection:
                connection.execute(
                    """
                    INSERT INTO user_accounts (
                        id, email, display_name, password_hash, is_active,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        "legacy@example.test",
                        "Legacy Owner",
                        "unused-test-hash",
                        1,
                        now,
                        now,
                    ),
                )
                connection.execute(
                    """
                    INSERT INTO businesses (
                        id, name, sector, city, admin_user_id,
                        default_profit_target_percentage,
                        max_automatic_discount_percentage, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        business_id,
                        "Legacy Business",
                        "Retail",
                        "Ankara",
                        user_id,
                        0,
                        30,
                        now,
                        now,
                    ),
                )
                connection.execute(
                    """
                    INSERT INTO products (
                        id, business_id, name, category, price, cost, stock,
                        image_url, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        product_id,
                        business_id,
                        "Legacy Product",
                        "Test",
                        100,
                        50,
                        3,
                        None,
                        now,
                        now,
                    ),
                )

            def run_alembic(*arguments: str) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [sys.executable, "-m", "alembic", *arguments],
                    cwd=BACKEND_ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    check=False,
                    timeout=30,
                )

            upgraded = run_alembic("upgrade", "head")
            self.assertEqual(0, upgraded.returncode, upgraded.stderr)
            with sqlite3.connect(database_path) as connection:
                business = connection.execute(
                    """
                    SELECT name, working_start_time, working_end_time,
                           default_slot_minutes
                    FROM businesses WHERE id = ?
                    """,
                    (business_id,),
                ).fetchone()
                product = connection.execute(
                    "SELECT name FROM products WHERE id = ?", (product_id,)
                ).fetchone()
                tables = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    )
                }
            self.assertEqual(("Legacy Business", "09:00:00", "18:00:00", 30), business)
            self.assertEqual(("Legacy Product",), product)
            self.assertTrue(
                {
                    "customers",
                    "service_requests",
                    "service_catalog_items",
                    "teklifos_idempotency_records",
                    "request_images",
                    "image_assessments",
                    "estimations",
                    "quotations",
                    "appointments",
                    "work_orders",
                    "status_history",
                }.issubset(tables)
            )

            downgraded = run_alembic("downgrade", "0007_numeric_constraints")
            self.assertEqual(0, downgraded.returncode, downgraded.stderr)
            reupgraded = run_alembic("upgrade", "head")
            self.assertEqual(0, reupgraded.returncode, reupgraded.stderr)
            with sqlite3.connect(database_path) as connection:
                self.assertEqual(
                    ("Legacy Business",),
                    connection.execute(
                        "SELECT name FROM businesses WHERE id = ?", (business_id,)
                    ).fetchone(),
                )
                self.assertEqual(
                    ("Legacy Product",),
                    connection.execute(
                        "SELECT name FROM products WHERE id = ?", (product_id,)
                    ).fetchone(),
                )


if __name__ == "__main__":
    unittest.main()
