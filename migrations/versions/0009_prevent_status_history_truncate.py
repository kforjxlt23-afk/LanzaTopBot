"""prevent TRUNCATE of status history tables

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-30
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_status_history_truncate()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        BEGIN
            RAISE EXCEPTION '% cannot be truncated', TG_TABLE_NAME
                USING ERRCODE = 'check_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_request_status_history_truncate_guard
        BEFORE TRUNCATE ON request_status_history
        FOR EACH STATEMENT
        EXECUTE FUNCTION prevent_status_history_truncate()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_booking_status_history_truncate_guard
        BEFORE TRUNCATE ON booking_status_history
        FOR EACH STATEMENT
        EXECUTE FUNCTION prevent_status_history_truncate()
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_request_status_history_truncate_guard "
        "ON request_status_history"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_booking_status_history_truncate_guard "
        "ON booking_status_history"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_status_history_truncate()")
