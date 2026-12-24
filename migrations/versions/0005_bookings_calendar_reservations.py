"""bookings, calendar entries, reservations and booking status history

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bookings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("paid_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("paid_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("confirmed_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "paid_end > paid_start",
            name="ck_bookings_paid_end_after_start",
        ),
        sa.CheckConstraint(
            "status IN ('tentative', 'confirmed', 'cancelled', 'completed')",
            name="ck_bookings_status",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_bookings_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by"],
            ["admin_users.id"],
            name="fk_bookings_confirmed_by_admin_users",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_bookings"),
        sa.UniqueConstraint("request_id", name="uq_bookings_request_id"),
    )

    op.create_table(
        "calendar_entries",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("entry_type", sa.Text(), nullable=False),
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("booking_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("location_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "entry_type IN ('enduro_booking', 'service_visit', "
            "'manual_note', 'manual_unit_block')",
            name="ck_calendar_entries_entry_type",
        ),
        sa.CheckConstraint(
            "status IN ('tentative', 'confirmed', 'cancelled', 'completed')",
            name="ck_calendar_entries_status",
        ),
        sa.CheckConstraint(
            "(entry_type = 'enduro_booking' "
            "AND request_id IS NOT NULL AND booking_id IS NOT NULL) "
            "OR (entry_type = 'service_visit' "
            "AND request_id IS NOT NULL AND booking_id IS NULL) "
            "OR (entry_type IN ('manual_note', 'manual_unit_block') "
            "AND request_id IS NULL AND booking_id IS NULL)",
            name="ck_calendar_entries_type_links",
        ),
        sa.CheckConstraint(
            "(start_at IS NULL AND end_at IS NULL) "
            "OR (start_at IS NOT NULL AND end_at IS NOT NULL)",
            name="ck_calendar_entries_time_bounds_paired",
        ),
        sa.CheckConstraint(
            "start_at IS NULL OR end_at > start_at",
            name="ck_calendar_entries_end_after_start",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_calendar_entries_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
            name="fk_calendar_entries_booking_id_bookings",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name="fk_calendar_entries_location_id_locations",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_calendar_entries"),
        sa.UniqueConstraint("booking_id", name="uq_calendar_entries_booking_id"),
    )

    op.create_table(
        "motorcycle_reservations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("unit_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("period", postgresql.TSTZRANGE(), nullable=False),
        sa.Column("source_type", sa.Text(), nullable=False),
        sa.Column("booking_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("calendar_entry_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_type IN ('enduro_booking', 'manual_block')",
            name="ck_motorcycle_reservations_source_type",
        ),
        sa.CheckConstraint(
            "(source_type = 'enduro_booking' "
            "AND booking_id IS NOT NULL AND calendar_entry_id IS NULL) "
            "OR (source_type = 'manual_block' "
            "AND calendar_entry_id IS NOT NULL AND booking_id IS NULL)",
            name="ck_motorcycle_reservations_source_links",
        ),
        sa.CheckConstraint(
            "NOT isempty(period) "
            "AND lower_inc(period) "
            "AND NOT upper_inc(period)",
            name="ck_motorcycle_reservations_period_nonempty_half_open",
        ),
        postgresql.ExcludeConstraint(
            ("unit_id", "="),
            ("period", "&&"),
            name="ex_motorcycle_reservations_unit_period",
            using="gist",
            where=sa.text("released_at IS NULL"),
        ),
        sa.ForeignKeyConstraint(
            ["unit_id"],
            ["motorcycle_units.id"],
            name="fk_motorcycle_reservations_unit_id_motorcycle_units",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
            name="fk_motorcycle_reservations_booking_id_bookings",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["calendar_entry_id"],
            ["calendar_entries.id"],
            name="fk_motorcycle_reservations_calendar_entry_id_calendar_entries",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_motorcycle_reservations"),
    )

    op.create_table(
        "booking_status_history",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("booking_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("from_status", sa.Text(), nullable=True),
        sa.Column("to_status", sa.Text(), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("changed_by_admin_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "to_status IN ('tentative', 'confirmed', 'cancelled', 'completed')",
            name="ck_booking_status_history_to_status",
        ),
        sa.CheckConstraint(
            "from_status IS NULL OR from_status IN ('tentative', 'confirmed', "
            "'cancelled', 'completed')",
            name="ck_booking_status_history_from_status",
        ),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
            name="fk_booking_status_history_booking_id_bookings",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_admin_id"],
            ["admin_users.id"],
            name="fk_booking_status_history_changed_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_booking_status_history"),
    )

    op.create_index(
        "ix_calendar_entries_request_id",
        "calendar_entries",
        ["request_id"],
    )
    op.create_index(
        "ix_calendar_entries_location_id_start_at",
        "calendar_entries",
        ["location_id", "start_at"],
    )
    op.create_index(
        "ix_motorcycle_reservations_unit_id",
        "motorcycle_reservations",
        ["unit_id"],
    )
    op.create_index(
        "ix_motorcycle_reservations_booking_id",
        "motorcycle_reservations",
        ["booking_id"],
        postgresql_where=sa.text("booking_id IS NOT NULL"),
    )
    op.create_index(
        "ix_motorcycle_reservations_calendar_entry_id",
        "motorcycle_reservations",
        ["calendar_entry_id"],
        postgresql_where=sa.text("calendar_entry_id IS NOT NULL"),
    )
    op.create_index(
        "ix_booking_status_history_booking_id_changed_at",
        "booking_status_history",
        ["booking_id", "changed_at"],
    )
    op.create_index(
        "ix_booking_status_history_changed_by_admin_id",
        "booking_status_history",
        ["changed_by_admin_id"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_booking_status_history_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION 'booking_status_history is append-only'
                USING ERRCODE = 'check_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_booking_status_history_append_only
        BEFORE UPDATE OR DELETE ON booking_status_history
        FOR EACH ROW
        EXECUTE FUNCTION prevent_booking_status_history_mutation()
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_booking_status_history_append_only "
        "ON booking_status_history"
    )
    op.execute(
        "DROP FUNCTION IF EXISTS prevent_booking_status_history_mutation()"
    )

    op.drop_index(
        "ix_booking_status_history_changed_by_admin_id",
        table_name="booking_status_history",
    )
    op.drop_index(
        "ix_booking_status_history_booking_id_changed_at",
        table_name="booking_status_history",
    )
    op.drop_table("booking_status_history")

    op.drop_index(
        "ix_motorcycle_reservations_calendar_entry_id",
        table_name="motorcycle_reservations",
    )
    op.drop_index(
        "ix_motorcycle_reservations_booking_id",
        table_name="motorcycle_reservations",
    )
    op.drop_index(
        "ix_motorcycle_reservations_unit_id",
        table_name="motorcycle_reservations",
    )
    op.drop_table("motorcycle_reservations")

    op.drop_index(
        "ix_calendar_entries_location_id_start_at",
        table_name="calendar_entries",
    )
    op.drop_index(
        "ix_calendar_entries_request_id",
        table_name="calendar_entries",
    )
    op.drop_table("calendar_entries")

    op.drop_table("bookings")
