"""enforce Phase 5 cross-table link consistency

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-30
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0010"
down_revision: str | Sequence[str] | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        DECLARE
            v_booking_request_mismatches bigint;
            v_manual_block_entry_mismatches bigint;
        BEGIN
            SELECT count(*)
            INTO v_booking_request_mismatches
            FROM calendar_entries AS ce
            JOIN bookings AS b ON b.id = ce.booking_id
            WHERE ce.entry_type = 'enduro_booking'
              AND ce.request_id IS DISTINCT FROM b.request_id;

            SELECT count(*)
            INTO v_manual_block_entry_mismatches
            FROM motorcycle_reservations AS mr
            JOIN calendar_entries AS ce ON ce.id = mr.calendar_entry_id
            WHERE mr.source_type = 'manual_block'
              AND ce.entry_type IS DISTINCT FROM 'manual_unit_block';

            IF v_booking_request_mismatches > 0
               OR v_manual_block_entry_mismatches > 0
            THEN
                RAISE EXCEPTION
                    'C-01 preflight failed: '
                    'calendar_entries/booking request mismatches: %; '
                    'manual_block reservations referencing '
                    'non-manual_unit_block entries: %',
                    v_booking_request_mismatches,
                    v_manual_block_entry_mismatches
                    USING ERRCODE = 'check_violation';
            END IF;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_calendar_entry_cross_links()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        DECLARE
            v_booking_request_id uuid;
        BEGIN
            IF NEW.entry_type = 'enduro_booking' THEN
                SELECT b.request_id
                INTO v_booking_request_id
                FROM bookings AS b
                WHERE b.id = NEW.booking_id;

                IF NOT FOUND THEN
                    RETURN NULL;
                END IF;

                IF v_booking_request_id IS DISTINCT FROM NEW.request_id THEN
                    RAISE EXCEPTION
                        'calendar_entries.enduro_booking must match '
                        'bookings.request_id'
                        USING ERRCODE = 'check_violation';
                END IF;
            END IF;

            IF NEW.entry_type IS DISTINCT FROM 'manual_unit_block'
               AND EXISTS (
                   SELECT 1
                   FROM motorcycle_reservations AS mr
                   WHERE mr.calendar_entry_id = NEW.id
                     AND mr.source_type = 'manual_block'
               )
            THEN
                RAISE EXCEPTION
                    'calendar_entries.manual_unit_block is referenced '
                    'by manual_block reservations'
                    USING ERRCODE = 'check_violation';
            END IF;

            RETURN NULL;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_booking_calendar_links()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        BEGIN
            IF EXISTS (
                SELECT 1
                FROM calendar_entries AS ce
                WHERE ce.booking_id = NEW.id
                  AND ce.entry_type = 'enduro_booking'
                  AND ce.request_id IS DISTINCT FROM NEW.request_id
            )
            THEN
                RAISE EXCEPTION
                    'bookings.request_id must match linked '
                    'calendar_entries.request_id'
                    USING ERRCODE = 'check_violation';
            END IF;

            RETURN NULL;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_reservation_source_links()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        DECLARE
            v_entry_type text;
        BEGIN
            IF NEW.source_type = 'manual_block' THEN
                SELECT ce.entry_type
                INTO v_entry_type
                FROM calendar_entries AS ce
                WHERE ce.id = NEW.calendar_entry_id;

                IF NOT FOUND THEN
                    RETURN NULL;
                END IF;

                IF v_entry_type IS DISTINCT FROM 'manual_unit_block' THEN
                    RAISE EXCEPTION
                        'manual_block reservation requires a '
                        'manual_unit_block calendar_entry'
                        USING ERRCODE = 'check_violation';
                END IF;
            END IF;

            RETURN NULL;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_calendar_entries_cross_links
        AFTER INSERT OR UPDATE OF entry_type, request_id, booking_id
        ON calendar_entries
        FOR EACH ROW
        EXECUTE FUNCTION enforce_calendar_entry_cross_links()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_bookings_calendar_links
        AFTER UPDATE OF request_id ON bookings
        FOR EACH ROW
        EXECUTE FUNCTION enforce_booking_calendar_links()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_motorcycle_reservations_source_links
        AFTER INSERT OR UPDATE OF source_type, booking_id, calendar_entry_id
        ON motorcycle_reservations
        FOR EACH ROW
        EXECUTE FUNCTION enforce_reservation_source_links()
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_motorcycle_reservations_source_links "
        "ON motorcycle_reservations"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_bookings_calendar_links ON bookings"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_calendar_entries_cross_links "
        "ON calendar_entries"
    )
    op.execute("DROP FUNCTION IF EXISTS enforce_reservation_source_links()")
    op.execute("DROP FUNCTION IF EXISTS enforce_booking_calendar_links()")
    op.execute("DROP FUNCTION IF EXISTS enforce_calendar_entry_cross_links()")
