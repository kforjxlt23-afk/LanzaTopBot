"""requests, drafts, participants, finance, numbering and status history

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "request_number_sequences",
        sa.Column("year", sa.SmallInteger(), nullable=False),
        sa.Column(
            "last_value",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "last_value BETWEEN 1 AND 999999",
            name="ck_request_number_sequences_last_value_range",
        ),
        sa.PrimaryKeyConstraint("year", name="pk_request_number_sequences"),
    )

    op.create_table(
        "requests",
        sa.Column("public_no", sa.Text(), nullable=False),
        sa.Column("direction", sa.Text(), nullable=False),
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("client_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("location_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("contact_name", sa.Text(), nullable=True),
        sa.Column("contact_phone", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("admin_comment", sa.Text(), nullable=True),
        sa.Column("created_by_admin_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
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
            "public_no ~ '^[0-9]{4}-[0-9]{6}$'",
            name="ck_requests_public_no_format",
        ),
        sa.CheckConstraint(
            "direction IN ('enduro', 'service')",
            name="ck_requests_direction",
        ),
        sa.CheckConstraint(
            "status IN ('new', 'pending_confirmation', 'confirmed', "
            "'rejected', 'cancelled')",
            name="ck_requests_status",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name="fk_requests_source_id_sources",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["client_id"],
            ["clients.id"],
            name="fk_requests_client_id_clients",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name="fk_requests_location_id_locations",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_admin_id"],
            ["admin_users.id"],
            name="fk_requests_created_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_requests"),
        sa.UniqueConstraint("public_no", name="uq_requests_public_no"),
    )
    op.create_index("ix_requests_source_id", "requests", ["source_id"])
    op.create_index("ix_requests_client_id", "requests", ["client_id"])
    op.create_index("ix_requests_location_id", "requests", ["location_id"])
    op.create_index(
        "ix_requests_created_by_admin_id",
        "requests",
        ["created_by_admin_id"],
    )
    op.create_index("ix_requests_status", "requests", ["status"])
    op.create_index("ix_requests_created_at", "requests", ["created_at"])

    op.create_table(
        "request_drafts",
        sa.Column("client_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("direction", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_request_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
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
            "direction IN ('enduro', 'service')",
            name="ck_request_drafts_direction",
        ),
        sa.CheckConstraint(
            "expires_at > created_at",
            name="ck_request_drafts_expires_after_created",
        ),
        sa.ForeignKeyConstraint(
            ["client_id"],
            ["clients.id"],
            name="fk_request_drafts_client_id_clients",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["submitted_request_id"],
            ["requests.id"],
            name="fk_request_drafts_submitted_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_request_drafts"),
        sa.UniqueConstraint(
            "submitted_request_id",
            name="uq_request_drafts_submitted_request_id",
        ),
    )
    op.create_index("ix_request_drafts_client_id", "request_drafts", ["client_id"])
    op.create_index("ix_request_drafts_expires_at", "request_drafts", ["expires_at"])

    op.create_table(
        "enduro_details",
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("format", sa.Text(), nullable=True),
        sa.Column("experience", sa.Text(), nullable=True),
        sa.Column("track_type", sa.Text(), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paid_hours", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "paid_hours BETWEEN 1 AND 7",
            name="ck_enduro_details_paid_hours_range",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_enduro_details_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("request_id", name="pk_enduro_details"),
    )

    op.create_table(
        "service_details",
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_service_details_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("request_id", name="pk_service_details"),
    )

    op.create_table(
        "request_participants",
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("bike_source", sa.Text(), nullable=False),
        sa.Column("motorcycle_model_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("boot_size", sa.Text(), nullable=True),
        sa.Column("helmet_size", sa.Text(), nullable=True),
        sa.Column("jersey_size", sa.Text(), nullable=True),
        sa.Column("pants_size", sa.Text(), nullable=True),
        sa.Column("glove_size", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.CheckConstraint(
            "bike_source IN ('company', 'own')",
            name="ck_request_participants_bike_source",
        ),
        sa.CheckConstraint(
            "bike_source <> 'company' OR motorcycle_model_id IS NOT NULL",
            name="ck_request_participants_company_requires_model",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_request_participants_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["motorcycle_model_id"],
            ["motorcycle_models.id"],
            name="fk_request_participants_motorcycle_model_id_motorcycle_models",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_request_participants"),
        sa.UniqueConstraint(
            "request_id",
            "seq",
            name="uq_request_participants_request_id_seq",
        ),
    )
    op.create_index(
        "ix_request_participants_motorcycle_model_id",
        "request_participants",
        ["motorcycle_model_id"],
    )

    op.create_table(
        "request_motorcycles",
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("model_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("hours", sa.Integer(), nullable=False),
        sa.Column("unit_price_snapshot", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "weekend_applied",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column("line_total", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.CheckConstraint(
            "quantity > 0",
            name="ck_request_motorcycles_quantity_positive",
        ),
        sa.CheckConstraint(
            "hours > 0",
            name="ck_request_motorcycles_hours_positive",
        ),
        sa.CheckConstraint(
            "unit_price_snapshot >= 0",
            name="ck_request_motorcycles_unit_price_snapshot_non_negative",
        ),
        sa.CheckConstraint(
            "line_total >= 0",
            name="ck_request_motorcycles_line_total_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_request_motorcycles_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["motorcycle_models.id"],
            name="fk_request_motorcycles_model_id_motorcycle_models",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_request_motorcycles"),
        sa.UniqueConstraint(
            "request_id",
            "model_id",
            name="uq_request_motorcycles_request_id_model_id",
        ),
    )
    op.create_index(
        "ix_request_motorcycles_model_id",
        "request_motorcycles",
        ["model_id"],
    )

    op.create_table(
        "request_price_lines",
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("line_type", sa.Text(), nullable=False),
        sa.Column("model_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("quantity", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("hours", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "sort_order",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.CheckConstraint(
            "quantity > 0",
            name="ck_request_price_lines_quantity_positive",
        ),
        sa.CheckConstraint(
            "hours IS NULL OR hours > 0",
            name="ck_request_price_lines_hours_positive",
        ),
        sa.CheckConstraint(
            "unit_price >= 0",
            name="ck_request_price_lines_unit_price_non_negative",
        ),
        sa.CheckConstraint(
            "amount >= 0",
            name="ck_request_price_lines_amount_non_negative",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_request_price_lines_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["motorcycle_models.id"],
            name="fk_request_price_lines_model_id_motorcycle_models",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_request_price_lines"),
    )
    op.create_index(
        "ix_request_price_lines_request_id",
        "request_price_lines",
        ["request_id"],
    )
    op.create_index(
        "ix_request_price_lines_model_id",
        "request_price_lines",
        ["model_id"],
    )

    op.create_table(
        "request_finance",
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "total_amount",
            sa.Numeric(precision=12, scale=2),
            nullable=False,
        ),
        sa.Column(
            "prepayment_required",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column(
            "prepayment_amount",
            sa.Numeric(precision=12, scale=2),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "total_amount >= 0",
            name="ck_request_finance_total_amount_non_negative",
        ),
        sa.CheckConstraint(
            "prepayment_amount >= 0 AND prepayment_amount <= total_amount",
            name="ck_request_finance_prepayment_range",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_request_finance_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("request_id", name="pk_request_finance"),
    )

    op.create_table(
        "request_status_history",
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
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
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.CheckConstraint(
            "to_status IN ('new', 'pending_confirmation', 'confirmed', "
            "'rejected', 'cancelled')",
            name="ck_request_status_history_to_status",
        ),
        sa.CheckConstraint(
            "from_status IS NULL OR from_status IN ('new', "
            "'pending_confirmation', 'confirmed', 'rejected', 'cancelled')",
            name="ck_request_status_history_from_status",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_request_status_history_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_admin_id"],
            ["admin_users.id"],
            name="fk_request_status_history_changed_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_request_status_history"),
    )
    op.create_index(
        "ix_request_status_history_request_id_changed_at",
        "request_status_history",
        ["request_id", "changed_at"],
    )
    op.create_index(
        "ix_request_status_history_changed_by_admin_id",
        "request_status_history",
        ["changed_by_admin_id"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_requests_public_no_update()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            IF NEW.public_no IS DISTINCT FROM OLD.public_no THEN
                RAISE EXCEPTION 'requests.public_no is immutable'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_requests_public_no_immutable
        BEFORE UPDATE ON requests
        FOR EACH ROW
        EXECUTE FUNCTION prevent_requests_public_no_update()
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_request_status_history_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION 'request_status_history is append-only'
                USING ERRCODE = 'check_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_request_status_history_append_only
        BEFORE UPDATE OR DELETE ON request_status_history
        FOR EACH ROW
        EXECUTE FUNCTION prevent_request_status_history_mutation()
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION request_participants_before_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        DECLARE
            v_direction text;
            v_count integer;
        BEGIN
            IF TG_OP = 'INSERT' THEN
                SELECT r.direction INTO v_direction
                FROM requests r
                WHERE r.id = NEW.request_id
                FOR UPDATE;

                IF NOT FOUND THEN
                    RETURN NEW;
                END IF;

                IF v_direction = 'enduro' THEN
                    SELECT count(*) INTO v_count
                    FROM request_participants
                    WHERE request_id = NEW.request_id;

                    IF v_count >= 10 THEN
                        RAISE EXCEPTION
                            'enduro request % cannot have more than 10 participants',
                            NEW.request_id
                            USING ERRCODE = 'check_violation';
                    END IF;
                END IF;

                RETURN NEW;
            ELSIF TG_OP = 'UPDATE' THEN
                PERFORM 1
                FROM requests
                WHERE id IN (OLD.request_id, NEW.request_id)
                ORDER BY id
                FOR UPDATE;

                IF NEW.request_id IS DISTINCT FROM OLD.request_id THEN
                    SELECT r.direction INTO v_direction
                    FROM requests r
                    WHERE r.id = NEW.request_id;

                    IF FOUND AND v_direction = 'enduro' THEN
                        SELECT count(*) INTO v_count
                        FROM request_participants
                        WHERE request_id = NEW.request_id;

                        IF v_count >= 10 THEN
                            RAISE EXCEPTION
                                'enduro request % cannot have more than 10 participants',
                                NEW.request_id
                                USING ERRCODE = 'check_violation';
                        END IF;
                    END IF;
                END IF;

                RETURN NEW;
            ELSIF TG_OP = 'DELETE' THEN
                PERFORM 1
                FROM requests
                WHERE id = OLD.request_id
                FOR UPDATE;
                RETURN OLD;
            END IF;

            RETURN NULL;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_request_participants_lock_and_limit
        BEFORE INSERT OR UPDATE OR DELETE ON request_participants
        FOR EACH ROW
        EXECUTE FUNCTION request_participants_before_mutation()
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION check_request_participants_count()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        DECLARE
            v_ids uuid[];
            v_request_id uuid;
            v_direction text;
            v_count integer;
        BEGIN
            IF TG_TABLE_NAME = 'requests' THEN
                v_ids := ARRAY[NEW.id];
            ELSIF TG_OP = 'DELETE' THEN
                v_ids := ARRAY[OLD.request_id];
            ELSIF TG_OP = 'UPDATE'
                AND OLD.request_id IS DISTINCT FROM NEW.request_id THEN
                v_ids := ARRAY[OLD.request_id, NEW.request_id];
            ELSE
                v_ids := ARRAY[NEW.request_id];
            END IF;

            FOREACH v_request_id IN ARRAY v_ids LOOP
                SELECT r.direction INTO v_direction
                FROM requests r
                WHERE r.id = v_request_id;

                IF FOUND AND v_direction = 'enduro' THEN
                    SELECT count(*) INTO v_count
                    FROM request_participants p
                    WHERE p.request_id = v_request_id;

                    IF v_count < 1 OR v_count > 10 THEN
                        RAISE EXCEPTION
                            'enduro request % must have between 1 and 10 participants (has %)',
                            v_request_id, v_count
                            USING ERRCODE = 'check_violation';
                    END IF;
                END IF;
            END LOOP;

            RETURN NULL;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER trg_requests_enduro_participants_count
        AFTER INSERT OR UPDATE ON requests
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW
        EXECUTE FUNCTION check_request_participants_count()
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER trg_request_participants_enduro_count
        AFTER INSERT OR UPDATE OR DELETE ON request_participants
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW
        EXECUTE FUNCTION check_request_participants_count()
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_request_participants_enduro_count "
        "ON request_participants"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_requests_enduro_participants_count "
        "ON requests"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_request_participants_lock_and_limit "
        "ON request_participants"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_request_status_history_append_only "
        "ON request_status_history"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_requests_public_no_immutable ON requests"
    )
    op.execute("DROP FUNCTION IF EXISTS check_request_participants_count()")
    op.execute("DROP FUNCTION IF EXISTS request_participants_before_mutation()")
    op.execute("DROP FUNCTION IF EXISTS prevent_request_status_history_mutation()")
    op.execute("DROP FUNCTION IF EXISTS prevent_requests_public_no_update()")

    op.drop_index(
        "ix_request_status_history_changed_by_admin_id",
        table_name="request_status_history",
    )
    op.drop_index(
        "ix_request_status_history_request_id_changed_at",
        table_name="request_status_history",
    )
    op.drop_table("request_status_history")
    op.drop_table("request_finance")
    op.drop_index("ix_request_price_lines_model_id", table_name="request_price_lines")
    op.drop_index("ix_request_price_lines_request_id", table_name="request_price_lines")
    op.drop_table("request_price_lines")
    op.drop_index(
        "ix_request_motorcycles_model_id",
        table_name="request_motorcycles",
    )
    op.drop_table("request_motorcycles")
    op.drop_index(
        "ix_request_participants_motorcycle_model_id",
        table_name="request_participants",
    )
    op.drop_table("request_participants")
    op.drop_table("service_details")
    op.drop_table("enduro_details")
    op.drop_index("ix_request_drafts_expires_at", table_name="request_drafts")
    op.drop_index("ix_request_drafts_client_id", table_name="request_drafts")
    op.drop_table("request_drafts")
    op.drop_index("ix_requests_created_at", table_name="requests")
    op.drop_index("ix_requests_status", table_name="requests")
    op.drop_index("ix_requests_created_by_admin_id", table_name="requests")
    op.drop_index("ix_requests_location_id", table_name="requests")
    op.drop_index("ix_requests_client_id", table_name="requests")
    op.drop_index("ix_requests_source_id", table_name="requests")
    op.drop_table("requests")
    op.drop_table("request_number_sequences")
