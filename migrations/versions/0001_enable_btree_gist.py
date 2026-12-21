"""enable btree_gist extension

Revision ID: 0001
Revises:
Create Date: 2026-12-21
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Install btree_gist before any exclusion constraint depends on it.

    ``IF NOT EXISTS`` keeps the migration idempotent: the extension may already
    be installed on an existing PostgreSQL cluster.
    """
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")


def downgrade() -> None:
    """Intentionally keep btree_gist installed.

    The extension is cluster-wide and may have existed before this revision
    ran, so it is not possible to tell whether this migration created it.
    Dropping it here could break objects outside this migration's ownership
    and other databases on the same cluster. The extension is therefore left in
    place; removing it is an explicit administrative action.
    """
    pass
