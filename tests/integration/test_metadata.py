"""Integration tests for Alembic metadata wiring on an isolated test database."""

from __future__ import annotations

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.engine import URL

import app.db.models  # noqa: F401
from app.db.base import Base
from app.db.constraints import validate_metadata_identifiers

pytestmark = pytest.mark.integration


def test_base_metadata_contains_all_registered_tables_and_is_valid() -> None:
    assert set(Base.metadata.tables) == {
        "locations",
        "sources",
        "motorcycle_models",
        "motorcycle_model_images",
        "motorcycle_units",
        "clients",
        "admin_users",
        "request_number_sequences",
        "requests",
        "request_drafts",
        "enduro_details",
        "service_details",
        "request_participants",
        "request_motorcycles",
        "request_price_lines",
        "request_finance",
        "request_status_history",
        "bookings",
        "calendar_entries",
        "motorcycle_reservations",
        "booking_status_history",
        "request_finance_history",
        "payments",
        "payment_history",
        "payment_refunds",
        "payment_refund_history",
        "receipts",
        "receipt_group_history",
    }
    assert len(Base.metadata.tables) == 28
    assert "request_payment_summary" not in Base.metadata.tables
    validate_metadata_identifiers(Base.metadata)


def test_alembic_check_reports_no_pending_changes(
    migrated_database_url: URL,
    make_alembic_config,
) -> None:
    command.check(make_alembic_config(migrated_database_url))


def test_only_expected_migrations_exist(migrations_dir: str) -> None:
    config = Config()
    config.set_main_option("script_location", migrations_dir)
    script = ScriptDirectory.from_config(config)

    revisions = [revision.revision for revision in script.walk_revisions()]

    assert revisions == [
        "0011",
        "0010",
        "0009",
        "0008",
        "0007",
        "0006",
        "0005",
        "0004",
        "0003",
        "0002",
        "0001",
    ]
    assert script.get_current_head() == "0011"
