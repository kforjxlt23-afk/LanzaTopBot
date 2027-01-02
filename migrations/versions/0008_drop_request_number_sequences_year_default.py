"""drop implicit year sequence from request_number_sequences

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-29
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE request_number_sequences "
        "ALTER COLUMN year DROP DEFAULT"
    )
    op.execute("DROP SEQUENCE request_number_sequences_year_seq")


def downgrade() -> None:
    op.execute(
        """
        CREATE SEQUENCE request_number_sequences_year_seq
            AS smallint
            START WITH 1
            INCREMENT BY 1
            MINVALUE 1
            MAXVALUE 32767
            CACHE 1
            NO CYCLE
        """
    )
    op.execute(
        "ALTER SEQUENCE request_number_sequences_year_seq "
        "OWNED BY request_number_sequences.year"
    )
    op.execute(
        """
        ALTER TABLE request_number_sequences
        ALTER COLUMN year
        SET DEFAULT nextval(
            'request_number_sequences_year_seq'::regclass
        )
        """
    )
