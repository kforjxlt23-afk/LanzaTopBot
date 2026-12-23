"""Integration tests for Alembic metadata wiring on an isolated test database."""

from __future__ import annotations

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.engine import URL

from app.db.base import Base
from app.db.constraints import validate_metadata_identifiers

pytestmark = pytest.mark.integration


def test_base_metadata_contains_phase_2_and_phase_3_tables_and_is_valid() -> None:
    assert set(Base.metadata.tables) == {
        "locations",
        "sources",
        "motorcycle_models",
        "motorcycle_model_images",
        "motorcycle_units",
        "clients",
        "admin_users",
    }
    validate_metadata_identifiers(Base.metadata)


def test_alembic_check_reports_no_pending_changes(
    migrated_database_url: URL,
    make_alembic_config,
) -> None:
    command.check(make_alembic_config(migrated_database_url))


def test_only_migrations_through_phase_3_exist(migrations_dir: str) -> None:
    config = Config()
    config.set_main_option("script_location", migrations_dir)
    script = ScriptDirectory.from_config(config)

    revisions = [revision.revision for revision in script.walk_revisions()]

    assert revisions == ["0003", "0002", "0001"]
    assert script.get_current_head() == "0003"
