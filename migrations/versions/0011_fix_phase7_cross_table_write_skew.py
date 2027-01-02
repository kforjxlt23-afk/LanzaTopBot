"""serialize Phase 7 cross-table invariant checks

Revision ID: 0011
Revises: 0010
Create Date: 2027-01-01

The AFTER triggers introduced in 0010 perform only snapshot reads.  Under
READ COMMITTED two concurrent transactions can therefore each validate its
own change against the old state and commit a combination that violates the
cross-table invariant (write skew).

This migration serializes the affected invariant checks with
transaction-scoped advisory locks keyed by the stable parent row:

* booking key (namespace 1337011) for bookings.update(request_id) and
  calendar_entries changes that reference a booking;
* calendar_entry key (namespace 1337012) for calendar_entries type changes
  and manual_block motorcycle_reservations changes that reference an entry.

Lock ordering is fixed: a booking key is always acquired before a
calendar_entry key.  Single-key paths use only their own key, so no trigger
path can form a lock cycle.  A hash collision only serializes unrelated rows
additionally; it never removes the serialization of a real conflict.

After waiting for a lock the trigger executes a new SPI SELECT in a VOLATILE
trigger function.  In PostgreSQL READ COMMITTED each new command/SPI query
takes a fresh snapshot, so the check observes changes committed by the
transaction that just released the lock.  This is what turns the lock into a
complete check-and-act serialization rather than a stale-snapshot check.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | Sequence[str] | None = "0010"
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
                    'STAGE4-WS-01 preflight failed: '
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
        CREATE OR REPLACE FUNCTION lock_booking_cross_links(p_booking_id uuid)
        RETURNS void
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        BEGIN
            PERFORM pg_advisory_xact_lock(
                1337011,
                hashtext(p_booking_id::text)
            );
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION lock_calendar_entry_cross_links(
            p_calendar_entry_id uuid
        )
        RETURNS void
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        BEGIN
            PERFORM pg_advisory_xact_lock(
                1337012,
                hashtext(p_calendar_entry_id::text)
            );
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
            -- Fixed order: booking key first, calendar_entry key second.
            IF NEW.booking_id IS NOT NULL THEN
                PERFORM lock_booking_cross_links(NEW.booking_id);
            END IF;
            PERFORM lock_calendar_entry_cross_links(NEW.id);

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
            PERFORM lock_booking_cross_links(NEW.id);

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
            IF NEW.source_type = 'manual_block'
               AND NEW.calendar_entry_id IS NOT NULL
            THEN
                PERFORM lock_calendar_entry_cross_links(NEW.calendar_entry_id);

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


def downgrade() -> None:
    # Restore the exact 0010 function bodies; the 0010 triggers themselves
    # were never dropped and must stay in place.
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
        "DROP FUNCTION IF EXISTS lock_calendar_entry_cross_links(uuid)"
    )
    op.execute("DROP FUNCTION IF EXISTS lock_booking_cross_links(uuid)")
