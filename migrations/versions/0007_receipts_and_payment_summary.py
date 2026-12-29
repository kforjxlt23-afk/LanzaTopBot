"""receipts, receipt group history and request payment summary view

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-28
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "receipts",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("payment_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("receipt_group_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column(
            "is_current",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "replaced_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("original_filename", sa.Text(), nullable=True),
        sa.Column("mime_type", sa.Text(), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("upload_source", sa.Text(), nullable=False),
        sa.Column("uploaded_by_type", sa.Text(), nullable=False),
        sa.Column(
            "uploaded_by_client_id",
            sa.Uuid(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "uploaded_by_admin_id",
            sa.Uuid(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "version_no > 0",
            name="ck_receipts_version_no_positive",
        ),
        sa.CheckConstraint(
            "uploaded_by_type IN ('client', 'admin')",
            name="ck_receipts_uploaded_by_type",
        ),
        sa.CheckConstraint(
            "(uploaded_by_type = 'client' "
            "AND uploaded_by_client_id IS NOT NULL "
            "AND uploaded_by_admin_id IS NULL) "
            "OR (uploaded_by_type = 'admin' "
            "AND uploaded_by_admin_id IS NOT NULL "
            "AND uploaded_by_client_id IS NULL)",
            name="ck_receipts_uploaded_by_links",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_receipts_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"],
            ["payments.id"],
            name="fk_receipts_payment_id_payments",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_client_id"],
            ["clients.id"],
            name="fk_receipts_uploaded_by_client_id_clients",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by_admin_id"],
            ["admin_users.id"],
            name="fk_receipts_uploaded_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_receipts"),
        sa.UniqueConstraint(
            "storage_key",
            name="uq_receipts_storage_key",
        ),
        sa.UniqueConstraint(
            "receipt_group_id",
            "version_no",
            name="uq_receipts_receipt_group_id_version_no",
        ),
    )
    op.create_index("ix_receipts_request_id", "receipts", ["request_id"])
    op.create_index("ix_receipts_payment_id", "receipts", ["payment_id"])
    op.create_index(
        "ix_receipts_receipt_group_id",
        "receipts",
        ["receipt_group_id"],
    )
    op.create_index(
        "uq_receipts_current_per_group",
        "receipts",
        ["receipt_group_id"],
        unique=True,
        postgresql_where=sa.text("is_current"),
    )

    op.create_table(
        "receipt_group_history",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("receipt_group_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("old_payment_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("new_payment_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "old_payment_id IS DISTINCT FROM new_payment_id",
            name="ck_receipt_group_history_payment_diff",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_receipt_group_history_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["old_payment_id"],
            ["payments.id"],
            name="fk_receipt_group_history_old_payment_id_payments",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["new_payment_id"],
            ["payments.id"],
            name="fk_receipt_group_history_new_payment_id_payments",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_receipt_group_history"),
    )
    op.create_index(
        "ix_receipt_group_history_receipt_group_id_changed_at",
        "receipt_group_history",
        ["receipt_group_id", "changed_at"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_receipts_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        DECLARE
            v_payment_request_id uuid;
            v_payment_status text;
            v_group_request_id uuid;
            v_group_payment_id uuid;
            v_max_version integer;
        BEGIN
            IF TG_OP = 'UPDATE' THEN
                IF pg_trigger_depth() > 1 THEN
                    IF OLD.is_current IS NOT TRUE
                        OR NEW.is_current IS DISTINCT FROM false
                        OR OLD.replaced_at IS NOT NULL
                        OR NEW.replaced_at IS NULL
                        OR NEW.id IS DISTINCT FROM OLD.id
                        OR NEW.request_id IS DISTINCT FROM OLD.request_id
                        OR NEW.payment_id IS DISTINCT FROM OLD.payment_id
                        OR NEW.receipt_group_id IS DISTINCT FROM OLD.receipt_group_id
                        OR NEW.version_no IS DISTINCT FROM OLD.version_no
                        OR NEW.storage_key IS DISTINCT FROM OLD.storage_key
                        OR NEW.original_filename IS DISTINCT FROM OLD.original_filename
                        OR NEW.mime_type IS DISTINCT FROM OLD.mime_type
                        OR NEW.size_bytes IS DISTINCT FROM OLD.size_bytes
                        OR NEW.upload_source IS DISTINCT FROM OLD.upload_source
                        OR NEW.uploaded_by_type IS DISTINCT FROM OLD.uploaded_by_type
                        OR NEW.uploaded_by_client_id IS DISTINCT FROM OLD.uploaded_by_client_id
                        OR NEW.uploaded_by_admin_id IS DISTINCT FROM OLD.uploaded_by_admin_id
                        OR NEW.uploaded_at IS DISTINCT FROM OLD.uploaded_at
                    THEN
                        RAISE EXCEPTION
                            'only the internal receipt version replacement update is allowed'
                            USING ERRCODE = 'check_violation';
                    END IF;
                    RETURN NEW;
                END IF;

                IF OLD.payment_id IS NOT NULL OR NEW.payment_id IS NULL THEN
                    RAISE EXCEPTION
                        'receipt direct UPDATE is only allowed for NULL -> payment_id binding'
                        USING ERRCODE = 'check_violation';
                END IF;

                IF NEW.id IS DISTINCT FROM OLD.id
                    OR NEW.request_id IS DISTINCT FROM OLD.request_id
                    OR NEW.receipt_group_id IS DISTINCT FROM OLD.receipt_group_id
                    OR NEW.version_no IS DISTINCT FROM OLD.version_no
                    OR NEW.is_current IS DISTINCT FROM OLD.is_current
                    OR NEW.replaced_at IS DISTINCT FROM OLD.replaced_at
                    OR NEW.storage_key IS DISTINCT FROM OLD.storage_key
                    OR NEW.original_filename IS DISTINCT FROM OLD.original_filename
                    OR NEW.mime_type IS DISTINCT FROM OLD.mime_type
                    OR NEW.size_bytes IS DISTINCT FROM OLD.size_bytes
                    OR NEW.upload_source IS DISTINCT FROM OLD.upload_source
                    OR NEW.uploaded_by_type IS DISTINCT FROM OLD.uploaded_by_type
                    OR NEW.uploaded_by_client_id IS DISTINCT FROM OLD.uploaded_by_client_id
                    OR NEW.uploaded_by_admin_id IS DISTINCT FROM OLD.uploaded_by_admin_id
                    OR NEW.uploaded_at IS DISTINCT FROM OLD.uploaded_at
                THEN
                    RAISE EXCEPTION
                        'receipt fields are immutable except binding payment_id'
                        USING ERRCODE = 'check_violation';
                END IF;

                PERFORM pg_advisory_xact_lock(
                    1337007,
                    hashtext(NEW.receipt_group_id::text)
                );

                SELECT p.request_id, p.status
                INTO v_payment_request_id, v_payment_status
                FROM payments p
                WHERE p.id = NEW.payment_id
                FOR SHARE;

                IF NOT FOUND THEN
                    RAISE EXCEPTION 'payment % does not exist', NEW.payment_id
                        USING ERRCODE = 'foreign_key_violation';
                END IF;

                IF v_payment_status = 'voided' THEN
                    RAISE EXCEPTION
                        'cannot bind a receipt group to a voided payment'
                        USING ERRCODE = 'check_violation';
                END IF;

                IF v_payment_request_id IS DISTINCT FROM NEW.request_id THEN
                    RAISE EXCEPTION
                        'receipt payment must belong to the same request'
                        USING ERRCODE = 'check_violation';
                END IF;

                RETURN NEW;
            END IF;

            PERFORM pg_advisory_xact_lock(
                1337007,
                hashtext(NEW.receipt_group_id::text)
            );

            IF NEW.is_current IS DISTINCT FROM true OR NEW.replaced_at IS NOT NULL THEN
                RAISE EXCEPTION
                    'new receipt version must be current and not replaced'
                    USING ERRCODE = 'check_violation';
            END IF;

            IF NEW.payment_id IS NOT NULL THEN
                SELECT p.request_id, p.status
                INTO v_payment_request_id, v_payment_status
                FROM payments p
                WHERE p.id = NEW.payment_id
                FOR SHARE;

                IF NOT FOUND THEN
                    RAISE EXCEPTION 'payment % does not exist', NEW.payment_id
                        USING ERRCODE = 'foreign_key_violation';
                END IF;

                IF v_payment_status = 'voided' THEN
                    RAISE EXCEPTION
                        'cannot add receipts to a voided payment'
                        USING ERRCODE = 'check_violation';
                END IF;

                IF v_payment_request_id IS DISTINCT FROM NEW.request_id THEN
                    RAISE EXCEPTION
                        'receipt payment must belong to the same request'
                        USING ERRCODE = 'check_violation';
                END IF;
            END IF;

            SELECT r.request_id, r.payment_id
            INTO v_group_request_id, v_group_payment_id
            FROM receipts r
            WHERE r.receipt_group_id = NEW.receipt_group_id
            ORDER BY r.version_no DESC
            LIMIT 1;

            IF FOUND THEN
                IF EXISTS (
                    SELECT 1
                    FROM receipts r
                    WHERE r.receipt_group_id = NEW.receipt_group_id
                      AND (
                          r.request_id IS DISTINCT FROM v_group_request_id
                          OR r.payment_id IS DISTINCT FROM v_group_payment_id
                      )
                ) THEN
                    RAISE EXCEPTION
                        'receipt group versions must share request_id and payment_id'
                        USING ERRCODE = 'check_violation';
                END IF;

                IF NEW.request_id IS DISTINCT FROM v_group_request_id THEN
                    RAISE EXCEPTION
                        'receipt version must belong to the same request as its group'
                        USING ERRCODE = 'check_violation';
                END IF;

                IF NEW.payment_id IS DISTINCT FROM v_group_payment_id THEN
                    RAISE EXCEPTION
                        'receipt version payment_id must match its receipt group'
                        USING ERRCODE = 'check_violation';
                END IF;

                SELECT COALESCE(max(r.version_no), 0)
                INTO v_max_version
                FROM receipts r
                WHERE r.receipt_group_id = NEW.receipt_group_id;

                IF NEW.version_no <= v_max_version THEN
                    RAISE EXCEPTION
                        'receipt version_no must be greater than existing versions in the group'
                        USING ERRCODE = 'unique_violation';
                END IF;

                UPDATE receipts
                SET is_current = false,
                    replaced_at = now()
                WHERE receipt_group_id = NEW.receipt_group_id
                  AND is_current;
            END IF;

            RETURN NEW;
        END;
        $$
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION check_receipt_group_consistency()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        DECLARE
            v_request_id uuid;
            v_payment_id uuid;
            v_group_payment_request_id uuid;
            v_history_count bigint;
        BEGIN
            SELECT r.request_id, r.payment_id
            INTO v_request_id, v_payment_id
            FROM receipts r
            WHERE r.receipt_group_id = NEW.receipt_group_id
            ORDER BY r.version_no DESC
            LIMIT 1;

            IF NOT FOUND THEN
                RAISE EXCEPTION
                    'receipt group % has no versions',
                    NEW.receipt_group_id
                    USING ERRCODE = 'check_violation';
            END IF;

            IF EXISTS (
                SELECT 1
                FROM receipts r
                WHERE r.receipt_group_id = NEW.receipt_group_id
                  AND (
                      r.request_id IS DISTINCT FROM v_request_id
                      OR r.payment_id IS DISTINCT FROM v_payment_id
                  )
            ) THEN
                RAISE EXCEPTION
                    'all receipt versions in a group must share request_id and payment_id'
                    USING ERRCODE = 'check_violation';
            END IF;

            IF v_payment_id IS NOT NULL THEN
                SELECT p.request_id
                INTO v_group_payment_request_id
                FROM payments p
                WHERE p.id = v_payment_id;

                IF NOT FOUND THEN
                    RAISE EXCEPTION 'payment % does not exist', v_payment_id
                        USING ERRCODE = 'foreign_key_violation';
                END IF;

                IF v_group_payment_request_id IS DISTINCT FROM v_request_id THEN
                    RAISE EXCEPTION
                        'receipt payment must belong to the same request'
                        USING ERRCODE = 'check_violation';
                END IF;
            END IF;

            SELECT count(*)
            INTO v_history_count
            FROM receipt_group_history h
            WHERE h.receipt_group_id = NEW.receipt_group_id;

            IF v_payment_id IS NULL THEN
                IF v_history_count > 0 THEN
                    RAISE EXCEPTION
                        'receipt group history is only allowed for a bound receipt group'
                        USING ERRCODE = 'check_violation';
                END IF;
            ELSE
                IF v_history_count > 1 THEN
                    RAISE EXCEPTION
                        'receipt group % has more than one history record',
                        NEW.receipt_group_id
                        USING ERRCODE = 'check_violation';
                END IF;

                IF v_history_count = 1 AND NOT EXISTS (
                    SELECT 1
                    FROM receipt_group_history h
                    WHERE h.receipt_group_id = NEW.receipt_group_id
                      AND h.request_id = v_request_id
                      AND h.old_payment_id IS NULL
                      AND h.new_payment_id = v_payment_id
                ) THEN
                    RAISE EXCEPTION
                        'receipt group history does not match the bound receipt group'
                        USING ERRCODE = 'check_violation';
                END IF;

                IF TG_OP = 'UPDATE'
                    AND OLD.payment_id IS NULL
                    AND NEW.payment_id IS NOT NULL
                    AND v_history_count <> 1
                THEN
                    RAISE EXCEPTION
                        'binding a receipt group requires exactly one receipt_group_history record'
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
        CREATE OR REPLACE FUNCTION enforce_receipt_group_history_insert()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        DECLARE
            v_payment_request_id uuid;
            v_payment_status text;
        BEGIN
            PERFORM pg_advisory_xact_lock(
                1337007,
                hashtext(NEW.receipt_group_id::text)
            );

            IF NEW.old_payment_id IS NOT NULL THEN
                RAISE EXCEPTION
                    'only receipt group binding from NULL is supported'
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT p.request_id, p.status
            INTO v_payment_request_id, v_payment_status
            FROM payments p
            WHERE p.id = NEW.new_payment_id
            FOR SHARE;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'payment % does not exist', NEW.new_payment_id
                    USING ERRCODE = 'foreign_key_violation';
            END IF;

            IF v_payment_request_id IS DISTINCT FROM NEW.request_id THEN
                RAISE EXCEPTION
                    'receipt group history payment must belong to the same request'
                    USING ERRCODE = 'check_violation';
            END IF;

            IF v_payment_status = 'voided' THEN
                RAISE EXCEPTION
                    'cannot bind a receipt group to a voided payment'
                    USING ERRCODE = 'check_violation';
            END IF;

            IF EXISTS (
                SELECT 1
                FROM receipt_group_history h
                WHERE h.receipt_group_id = NEW.receipt_group_id
            ) THEN
                RAISE EXCEPTION
                    'receipt_group_history already exists for receipt group %',
                    NEW.receipt_group_id
                    USING ERRCODE = 'unique_violation';
            END IF;

            RETURN NEW;
        END;
        $$
        """
    )

    op.execute(
        """
        -- Known limitation: there is no receipt_groups table, so a group is
        -- only a logical UUID on receipts. The schema cannot distinguish a
        -- genuine late NULL -> payment_id binding from a manually inserted
        -- history row for a group uploaded already bound to a payment.
        CREATE OR REPLACE FUNCTION validate_receipt_group_history()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        DECLARE
            v_request_id uuid;
            v_payment_id uuid;
            v_payment_request_id uuid;
            v_history_count bigint;
        BEGIN
            IF NEW.old_payment_id IS NOT NULL THEN
                RAISE EXCEPTION
                    'only receipt group binding from NULL is supported'
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT p.request_id
            INTO v_payment_request_id
            FROM payments p
            WHERE p.id = NEW.new_payment_id;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'payment % does not exist', NEW.new_payment_id
                    USING ERRCODE = 'foreign_key_violation';
            END IF;

            IF v_payment_request_id IS DISTINCT FROM NEW.request_id THEN
                RAISE EXCEPTION
                    'receipt group history payment must belong to the same request'
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT r.request_id, r.payment_id
            INTO v_request_id, v_payment_id
            FROM receipts r
            WHERE r.receipt_group_id = NEW.receipt_group_id
            ORDER BY r.version_no DESC
            LIMIT 1;

            IF NOT FOUND THEN
                RAISE EXCEPTION
                    'receipt group % has no versions',
                    NEW.receipt_group_id
                    USING ERRCODE = 'check_violation';
            END IF;

            IF v_request_id IS DISTINCT FROM NEW.request_id
                OR v_payment_id IS DISTINCT FROM NEW.new_payment_id
            THEN
                RAISE EXCEPTION
                    'receipt group history does not match the bound receipt group'
                    USING ERRCODE = 'check_violation';
            END IF;

            IF EXISTS (
                SELECT 1
                FROM receipts r
                WHERE r.receipt_group_id = NEW.receipt_group_id
                  AND (
                      r.request_id IS DISTINCT FROM NEW.request_id
                      OR r.payment_id IS DISTINCT FROM NEW.new_payment_id
                  )
            ) THEN
                RAISE EXCEPTION
                    'all receipt versions in a group must be bound to the same payment'
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT count(*)
            INTO v_history_count
            FROM receipt_group_history h
            WHERE h.receipt_group_id = NEW.receipt_group_id;

            IF v_history_count <> 1 THEN
                RAISE EXCEPTION
                    'receipt group % must have exactly one history record',
                    NEW.receipt_group_id
                    USING ERRCODE = 'check_violation';
            END IF;

            RETURN NULL;
        END;
        $$
        """
    )

    op.execute(
        """
        CREATE TRIGGER trg_receipts_mutation
        BEFORE INSERT OR UPDATE ON receipts
        FOR EACH ROW
        EXECUTE FUNCTION enforce_receipts_mutation()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_receipts_delete_guard
        BEFORE DELETE ON receipts
        FOR EACH ROW
        EXECUTE FUNCTION prevent_financial_delete()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_receipts_truncate_guard
        BEFORE TRUNCATE ON receipts
        FOR EACH STATEMENT
        EXECUTE FUNCTION prevent_financial_truncate()
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER trg_receipts_binding_consistency
        AFTER INSERT OR UPDATE OF payment_id ON receipts
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW
        EXECUTE FUNCTION check_receipt_group_consistency()
        """
    )

    op.execute(
        """
        CREATE TRIGGER trg_receipt_group_history_validate_insert
        BEFORE INSERT ON receipt_group_history
        FOR EACH ROW
        EXECUTE FUNCTION enforce_receipt_group_history_insert()
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER trg_receipt_group_history_binding_consistency
        AFTER INSERT ON receipt_group_history
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW
        EXECUTE FUNCTION validate_receipt_group_history()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_receipt_group_history_append_only
        BEFORE UPDATE OR DELETE ON receipt_group_history
        FOR EACH ROW
        EXECUTE FUNCTION prevent_financial_history_mutation()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_receipt_group_history_truncate_guard
        BEFORE TRUNCATE ON receipt_group_history
        FOR EACH STATEMENT
        EXECUTE FUNCTION prevent_financial_truncate()
        """
    )

    op.execute(
        """
        CREATE VIEW request_payment_summary AS
        WITH payment_totals AS (
            SELECT
                p.request_id,
                COALESCE(SUM(p.amount) FILTER (
                    WHERE p.status = 'confirmed'
                ), 0)::numeric(12, 2) AS confirmed_amount,
                COALESCE(SUM(p.amount) FILTER (
                    WHERE p.status = 'awaiting_verification'
                ), 0)::numeric(12, 2) AS awaiting_amount,
                COALESCE(SUM(p.amount) FILTER (
                    WHERE p.status = 'voided'
                ), 0)::numeric(12, 2) AS voided_amount
            FROM payments p
            GROUP BY p.request_id
        ),
        refund_totals AS (
            SELECT
                p.request_id,
                COALESCE(SUM(r.amount) FILTER (
                    WHERE r.status = 'completed'
                ), 0)::numeric(12, 2) AS completed_refund_amount,
                COALESCE(SUM(r.amount) FILTER (
                    WHERE r.status = 'pending'
                ), 0)::numeric(12, 2) AS pending_refund_amount,
                COALESCE(SUM(r.amount) FILTER (
                    WHERE r.status = 'cancelled'
                ), 0)::numeric(12, 2) AS cancelled_refund_amount
            FROM payment_refunds r
            JOIN payments p ON p.id = r.payment_id
            GROUP BY p.request_id
        ),
        base AS (
            SELECT
                req.id AS request_id,
                req.total_amount,
                COALESCE(pt.confirmed_amount, 0)::numeric(12, 2)
                    AS confirmed_amount,
                COALESCE(pt.awaiting_amount, 0)::numeric(12, 2)
                    AS awaiting_amount,
                COALESCE(pt.voided_amount, 0)::numeric(12, 2)
                    AS voided_amount,
                COALESCE(rt.completed_refund_amount, 0)::numeric(12, 2)
                    AS completed_refund_amount,
                COALESCE(rt.pending_refund_amount, 0)::numeric(12, 2)
                    AS pending_refund_amount,
                COALESCE(rt.cancelled_refund_amount, 0)::numeric(12, 2)
                    AS cancelled_refund_amount
            FROM requests req
            LEFT JOIN payment_totals pt ON pt.request_id = req.id
            LEFT JOIN refund_totals rt ON rt.request_id = req.id
        ),
        calculated AS (
            SELECT
                base.*,
                (confirmed_amount - completed_refund_amount)::numeric(12, 2)
                    AS net_paid_amount,
                (confirmed_amount - completed_refund_amount
                    - pending_refund_amount)::numeric(12, 2)
                    AS available_refund_amount
            FROM base
        )
        SELECT
            request_id,
            total_amount,
            confirmed_amount,
            awaiting_amount,
            voided_amount,
            completed_refund_amount,
            pending_refund_amount,
            cancelled_refund_amount,
            net_paid_amount,
            CASE
                WHEN total_amount IS NULL THEN NULL::numeric(12, 2)
                ELSE GREATEST(total_amount - net_paid_amount, 0)::numeric(12, 2)
            END AS remaining_amount,
            CASE
                WHEN total_amount IS NULL THEN NULL::numeric(12, 2)
                ELSE GREATEST(net_paid_amount - total_amount, 0)::numeric(12, 2)
            END AS overpaid_amount,
            available_refund_amount,
            CASE
                WHEN total_amount IS NULL THEN NULL::text
                WHEN net_paid_amount = 0 THEN
                    CASE
                        WHEN total_amount = 0 THEN 'paid'::text
                        ELSE 'unpaid'::text
                    END
                WHEN total_amount = 0 THEN 'overpaid'::text
                WHEN net_paid_amount < total_amount THEN 'partially_paid'::text
                WHEN net_paid_amount = total_amount THEN 'paid'::text
                ELSE 'overpaid'::text
            END AS aggregate_status
        FROM calculated
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        DECLARE
            v_receipts bigint;
            v_receipt_group_history bigint;
        BEGIN
            LOCK TABLE receipts, receipt_group_history IN ACCESS EXCLUSIVE MODE;

            SELECT count(*) INTO v_receipts FROM receipts;
            IF v_receipts > 0 THEN
                RAISE EXCEPTION
                    'cannot downgrade 0007: receipts is not empty'
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT count(*) INTO v_receipt_group_history
            FROM receipt_group_history;
            IF v_receipt_group_history > 0 THEN
                RAISE EXCEPTION
                    'cannot downgrade 0007: receipt_group_history is not empty'
                    USING ERRCODE = 'check_violation';
            END IF;
        END;
        $$
        """
    )

    op.execute("DROP VIEW IF EXISTS request_payment_summary")

    op.execute(
        "DROP TRIGGER IF EXISTS trg_receipt_group_history_truncate_guard "
        "ON receipt_group_history"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_receipt_group_history_append_only "
        "ON receipt_group_history"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_receipt_group_history_binding_consistency "
        "ON receipt_group_history"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_receipt_group_history_validate_insert "
        "ON receipt_group_history"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_receipts_binding_consistency ON receipts"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_receipts_truncate_guard ON receipts"
    )
    op.execute("DROP TRIGGER IF EXISTS trg_receipts_delete_guard ON receipts")
    op.execute("DROP TRIGGER IF EXISTS trg_receipts_mutation ON receipts")

    op.execute("DROP FUNCTION IF EXISTS validate_receipt_group_history()")
    op.execute(
        "DROP FUNCTION IF EXISTS enforce_receipt_group_history_insert()"
    )
    op.execute("DROP FUNCTION IF EXISTS check_receipt_group_consistency()")
    op.execute("DROP FUNCTION IF EXISTS enforce_receipts_mutation()")

    op.drop_index(
        "ix_receipt_group_history_receipt_group_id_changed_at",
        table_name="receipt_group_history",
    )
    op.drop_table("receipt_group_history")

    op.drop_index("uq_receipts_current_per_group", table_name="receipts")
    op.drop_index("ix_receipts_receipt_group_id", table_name="receipts")
    op.drop_index("ix_receipts_payment_id", table_name="receipts")
    op.drop_index("ix_receipts_request_id", table_name="receipts")
    op.drop_table("receipts")
