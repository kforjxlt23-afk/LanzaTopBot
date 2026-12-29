"""financial core: request total, payments, refunds, history and guards

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-25
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "requests",
        sa.Column(
            "total_amount",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
    )
    op.execute(
        """
        UPDATE requests AS r
        SET total_amount = rf.total_amount
        FROM request_finance AS rf
        WHERE rf.request_id = r.id
        """
    )
    # Flush the deferred constraint trigger fired by the backfill before
    # altering "requests"; otherwise PostgreSQL reports pending trigger events.
    op.execute(
        "SET CONSTRAINTS trg_requests_enduro_participants_count IMMEDIATE"
    )
    op.execute(
        "SET CONSTRAINTS trg_requests_enduro_participants_count DEFERRED"
    )
    op.create_check_constraint(
        "ck_requests_total_amount_non_negative",
        "requests",
        "total_amount IS NULL OR total_amount >= 0",
    )

    op.drop_constraint(
        "ck_request_finance_prepayment_range",
        "request_finance",
        type_="check",
    )
    op.drop_constraint(
        "ck_request_finance_total_amount_non_negative",
        "request_finance",
        type_="check",
    )
    op.drop_column("request_finance", "total_amount")
    op.create_check_constraint(
        "ck_request_finance_prepayment_amount_non_negative",
        "request_finance",
        "prepayment_amount >= 0",
    )

    op.create_table(
        "request_finance_history",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column(
            "old_total_amount",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
        sa.Column(
            "new_total_amount",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
        sa.Column("old_prepayment_required", sa.Boolean(), nullable=True),
        sa.Column("new_prepayment_required", sa.Boolean(), nullable=True),
        sa.Column(
            "old_prepayment_amount",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
        sa.Column(
            "new_prepayment_amount",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
        sa.Column("changed_by_admin_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "length(btrim(event_type)) > 0",
            name="ck_request_finance_history_event_type_not_empty",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_request_finance_history_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_admin_id"],
            ["admin_users.id"],
            name="fk_request_finance_history_changed_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_request_finance_history"),
    )
    op.create_index(
        "ix_request_finance_history_request_id_changed_at",
        "request_finance_history",
        ["request_id", "changed_at"],
    )
    op.create_index(
        "ix_request_finance_history_changed_by_admin_id",
        "request_finance_history",
        ["changed_by_admin_id"],
    )

    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("request_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("kind", sa.Text(), nullable=True),
        sa.Column(
            "amount",
            sa.Numeric(precision=12, scale=2),
            nullable=False,
        ),
        sa.Column("method", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_by_type", sa.Text(), nullable=False),
        sa.Column("created_by_client_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_by_admin_id", sa.Uuid(as_uuid=True), nullable=True),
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
        sa.Column("confirmed_by_admin_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column(
            "confirmed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column("voided_by_admin_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("void_reason", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "amount > 0",
            name="ck_payments_amount_positive",
        ),
        sa.CheckConstraint(
            "status IN ('awaiting_verification', 'confirmed', 'voided')",
            name="ck_payments_status",
        ),
        sa.CheckConstraint(
            "created_by_type IN ('client', 'admin')",
            name="ck_payments_created_by_type",
        ),
        sa.CheckConstraint(
            "(created_by_type = 'client' "
            "AND created_by_client_id IS NOT NULL "
            "AND created_by_admin_id IS NULL) "
            "OR (created_by_type = 'admin' "
            "AND created_by_admin_id IS NOT NULL "
            "AND created_by_client_id IS NULL)",
            name="ck_payments_created_by_links",
        ),
        sa.CheckConstraint(
            "(status = 'awaiting_verification' "
            "AND confirmed_by_admin_id IS NULL "
            "AND confirmed_at IS NULL "
            "AND voided_by_admin_id IS NULL "
            "AND voided_at IS NULL "
            "AND void_reason IS NULL) "
            "OR (status = 'confirmed' "
            "AND confirmed_by_admin_id IS NOT NULL "
            "AND confirmed_at IS NOT NULL "
            "AND voided_by_admin_id IS NULL "
            "AND voided_at IS NULL "
            "AND void_reason IS NULL) "
            "OR (status = 'voided' "
            "AND confirmed_by_admin_id IS NULL "
            "AND confirmed_at IS NULL "
            "AND voided_by_admin_id IS NOT NULL "
            "AND voided_at IS NOT NULL "
            "AND void_reason IS NOT NULL "
            "AND length(btrim(void_reason)) > 0)",
            name="ck_payments_status_fields",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["requests.id"],
            name="fk_payments_request_id_requests",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_client_id"],
            ["clients.id"],
            name="fk_payments_created_by_client_id_clients",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_admin_id"],
            ["admin_users.id"],
            name="fk_payments_created_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by_admin_id"],
            ["admin_users.id"],
            name="fk_payments_confirmed_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["voided_by_admin_id"],
            ["admin_users.id"],
            name="fk_payments_voided_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_payments"),
    )
    op.create_index("ix_payments_request_id", "payments", ["request_id"])
    op.create_index("ix_payments_status", "payments", ["status"])

    op.create_table(
        "payment_history",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("payment_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("old_status", sa.Text(), nullable=True),
        sa.Column("new_status", sa.Text(), nullable=True),
        sa.Column(
            "old_amount",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
        sa.Column(
            "new_amount",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
        sa.Column("actor_type", sa.Text(), nullable=True),
        sa.Column("actor_client_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("actor_admin_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(btrim(event_type)) > 0",
            name="ck_payment_history_event_type_not_empty",
        ),
        sa.CheckConstraint(
            "old_status IS NULL OR old_status IN "
            "('awaiting_verification', 'confirmed', 'voided')",
            name="ck_payment_history_old_status",
        ),
        sa.CheckConstraint(
            "new_status IS NULL OR new_status IN "
            "('awaiting_verification', 'confirmed', 'voided')",
            name="ck_payment_history_new_status",
        ),
        sa.CheckConstraint(
            "actor_type IS NULL OR actor_type IN ('client', 'admin')",
            name="ck_payment_history_actor_type",
        ),
        sa.CheckConstraint(
            "(actor_type IS NULL "
            "AND actor_client_id IS NULL "
            "AND actor_admin_id IS NULL) "
            "OR (actor_type = 'client' "
            "AND actor_client_id IS NOT NULL "
            "AND actor_admin_id IS NULL) "
            "OR (actor_type = 'admin' "
            "AND actor_admin_id IS NOT NULL "
            "AND actor_client_id IS NULL)",
            name="ck_payment_history_actor_links",
        ),
        sa.CheckConstraint(
            "event_type <> 'payment_created' OR ("
            "old_status IS NULL "
            "AND new_status = 'awaiting_verification' "
            "AND old_amount IS NULL "
            "AND new_amount IS NOT NULL "
            "AND actor_type IS NOT NULL)",
            name="ck_payment_history_created_event",
        ),
        sa.CheckConstraint(
            "event_type <> 'payment_amount_changed' OR ("
            "old_status = 'awaiting_verification' "
            "AND new_status = 'awaiting_verification' "
            "AND old_amount IS NOT NULL "
            "AND new_amount IS NOT NULL "
            "AND actor_type = 'admin')",
            name="ck_payment_history_amount_change_event",
        ),
        sa.CheckConstraint(
            "event_type <> 'payment_confirmed' OR ("
            "old_status = 'awaiting_verification' "
            "AND new_status = 'confirmed' "
            "AND old_amount IS NULL "
            "AND new_amount IS NULL "
            "AND actor_type = 'admin')",
            name="ck_payment_history_confirmed_event",
        ),
        sa.CheckConstraint(
            "event_type <> 'payment_voided' OR ("
            "old_status = 'awaiting_verification' "
            "AND new_status = 'voided' "
            "AND old_amount IS NULL "
            "AND new_amount IS NULL "
            "AND actor_type = 'admin' "
            "AND reason IS NOT NULL "
            "AND length(btrim(reason)) > 0)",
            name="ck_payment_history_voided_event",
        ),
        sa.CheckConstraint(
            "event_type <> 'payment_amount_changed' OR ("
            "old_amount IS NOT NULL AND new_amount IS NOT NULL)",
            name="ck_payment_history_amount_pair",
        ),
        sa.CheckConstraint(
            "event_type <> 'payment_voided' OR ("
            "reason IS NOT NULL AND length(btrim(reason)) > 0)",
            name="ck_payment_history_void_reason",
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"],
            ["payments.id"],
            name="fk_payment_history_payment_id_payments",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["actor_client_id"],
            ["clients.id"],
            name="fk_payment_history_actor_client_id_clients",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["actor_admin_id"],
            ["admin_users.id"],
            name="fk_payment_history_actor_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_payment_history"),
    )
    op.create_index(
        "ix_payment_history_payment_id_created_at",
        "payment_history",
        ["payment_id", "created_at"],
    )
    op.create_index(
        "ix_payment_history_actor_admin_id",
        "payment_history",
        ["actor_admin_id"],
    )

    op.create_table(
        "payment_refunds",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("payment_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "amount",
            sa.Numeric(precision=12, scale=2),
            nullable=False,
        ),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_by_admin_id", sa.Uuid(as_uuid=True), nullable=False),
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
        sa.Column("completed_by_admin_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by_admin_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "amount > 0",
            name="ck_payment_refunds_amount_positive",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'completed', 'cancelled')",
            name="ck_payment_refunds_status",
        ),
        sa.CheckConstraint(
            "(status = 'pending' "
            "AND completed_by_admin_id IS NULL "
            "AND completed_at IS NULL "
            "AND cancelled_by_admin_id IS NULL "
            "AND cancelled_at IS NULL "
            "AND cancel_reason IS NULL) "
            "OR (status = 'completed' "
            "AND completed_by_admin_id IS NOT NULL "
            "AND completed_at IS NOT NULL "
            "AND cancelled_by_admin_id IS NULL "
            "AND cancelled_at IS NULL "
            "AND cancel_reason IS NULL) "
            "OR (status = 'cancelled' "
            "AND completed_by_admin_id IS NULL "
            "AND completed_at IS NULL "
            "AND cancelled_by_admin_id IS NOT NULL "
            "AND cancelled_at IS NOT NULL "
            "AND cancel_reason IS NOT NULL "
            "AND length(btrim(cancel_reason)) > 0)",
            name="ck_payment_refunds_status_fields",
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"],
            ["payments.id"],
            name="fk_payment_refunds_payment_id_payments",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_admin_id"],
            ["admin_users.id"],
            name="fk_payment_refunds_created_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["completed_by_admin_id"],
            ["admin_users.id"],
            name="fk_payment_refunds_completed_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["cancelled_by_admin_id"],
            ["admin_users.id"],
            name="fk_payment_refunds_cancelled_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_payment_refunds"),
    )
    op.create_index(
        "ix_payment_refunds_payment_id",
        "payment_refunds",
        ["payment_id"],
    )
    op.create_index(
        "ix_payment_refunds_status",
        "payment_refunds",
        ["status"],
    )

    op.create_table(
        "payment_refund_history",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("refund_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("old_status", sa.Text(), nullable=True),
        sa.Column("new_status", sa.Text(), nullable=True),
        sa.Column(
            "amount",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
        sa.Column("changed_by_admin_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(btrim(event_type)) > 0",
            name="ck_payment_refund_history_event_type_not_empty",
        ),
        sa.CheckConstraint(
            "old_status IS NULL OR old_status IN "
            "('pending', 'completed', 'cancelled')",
            name="ck_payment_refund_history_old_status",
        ),
        sa.CheckConstraint(
            "new_status IS NULL OR new_status IN "
            "('pending', 'completed', 'cancelled')",
            name="ck_payment_refund_history_new_status",
        ),
        sa.CheckConstraint(
            "event_type <> 'refund_created' OR ("
            "old_status IS NULL "
            "AND new_status = 'pending' "
            "AND amount IS NOT NULL)",
            name="ck_payment_refund_history_created_event",
        ),
        sa.CheckConstraint(
            "event_type <> 'refund_completed' OR ("
            "old_status = 'pending' AND new_status = 'completed')",
            name="ck_payment_refund_history_completed_event",
        ),
        sa.CheckConstraint(
            "event_type <> 'refund_cancelled' OR ("
            "old_status = 'pending' "
            "AND new_status = 'cancelled' "
            "AND reason IS NOT NULL "
            "AND length(btrim(reason)) > 0)",
            name="ck_payment_refund_history_cancelled_event",
        ),
        sa.ForeignKeyConstraint(
            ["refund_id"],
            ["payment_refunds.id"],
            name="fk_payment_refund_history_refund_id_payment_refunds",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_admin_id"],
            ["admin_users.id"],
            name="fk_payment_refund_history_changed_by_admin_id_admin_users",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_payment_refund_history"),
    )
    op.create_index(
        "ix_payment_refund_history_refund_id_created_at",
        "payment_refund_history",
        ["refund_id", "created_at"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_financial_history_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only', TG_TABLE_NAME
                USING ERRCODE = 'check_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_financial_delete()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        BEGIN
            RAISE EXCEPTION '% rows cannot be deleted', TG_TABLE_NAME
                USING ERRCODE = 'check_violation';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_financial_truncate()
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
        CREATE OR REPLACE FUNCTION enforce_request_finance_conditions()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        DECLARE
            v_total_amount numeric(12, 2);
        BEGIN
            IF TG_OP = 'UPDATE'
                AND NEW.request_id IS DISTINCT FROM OLD.request_id
            THEN
                RAISE EXCEPTION 'request_finance.request_id is immutable'
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT r.total_amount INTO v_total_amount
            FROM requests r
            WHERE r.id = NEW.request_id
            FOR UPDATE;

            IF FOUND THEN
                IF v_total_amount IS NULL AND NEW.prepayment_amount > 0 THEN
                    RAISE EXCEPTION
                        'prepayment_amount must be 0 when total_amount is NULL'
                        USING ERRCODE = 'check_violation';
                END IF;

                IF v_total_amount IS NOT NULL
                    AND NEW.prepayment_amount > v_total_amount
                THEN
                    RAISE EXCEPTION
                        'prepayment_amount cannot exceed requests.total_amount'
                        USING ERRCODE = 'check_violation';
                END IF;
            END IF;

            RETURN NEW;
        END;
        $$
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_requests_total_amount_conditions()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        DECLARE
            v_prepayment_amount numeric(12, 2);
        BEGIN
            IF NEW.total_amount IS NOT DISTINCT FROM OLD.total_amount THEN
                RETURN NEW;
            END IF;

            SELECT rf.prepayment_amount INTO v_prepayment_amount
            FROM request_finance rf
            WHERE rf.request_id = NEW.id
            FOR UPDATE;

            IF FOUND THEN
                IF NEW.total_amount IS NULL AND v_prepayment_amount > 0 THEN
                    RAISE EXCEPTION
                        'prepayment_amount must be 0 when total_amount is NULL'
                        USING ERRCODE = 'check_violation';
                END IF;

                IF NEW.total_amount IS NOT NULL
                    AND v_prepayment_amount > NEW.total_amount
                THEN
                    RAISE EXCEPTION
                        'prepayment_amount cannot exceed requests.total_amount'
                        USING ERRCODE = 'check_violation';
                END IF;
            END IF;

            RETURN NEW;
        END;
        $$
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_payments_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.status <> 'awaiting_verification' THEN
                    RAISE EXCEPTION
                        'new payment must start in awaiting_verification'
                        USING ERRCODE = 'check_violation';
                END IF;
                RETURN NEW;
            END IF;

            IF OLD.status IN ('confirmed', 'voided') THEN
                RAISE EXCEPTION 'confirmed or voided payment is immutable'
                    USING ERRCODE = 'check_violation';
            END IF;

            IF NEW.id IS DISTINCT FROM OLD.id
                OR NEW.request_id IS DISTINCT FROM OLD.request_id
                OR NEW.kind IS DISTINCT FROM OLD.kind
                OR NEW.method IS DISTINCT FROM OLD.method
                OR NEW.comment IS DISTINCT FROM OLD.comment
                OR NEW.created_by_type IS DISTINCT FROM OLD.created_by_type
                OR NEW.created_by_client_id IS DISTINCT FROM OLD.created_by_client_id
                OR NEW.created_by_admin_id IS DISTINCT FROM OLD.created_by_admin_id
                OR NEW.created_at IS DISTINCT FROM OLD.created_at
            THEN
                RAISE EXCEPTION
                    'payment identity and creation audit fields are immutable'
                    USING ERRCODE = 'check_violation';
            END IF;

            IF NEW.status IS DISTINCT FROM OLD.status THEN
                IF OLD.status <> 'awaiting_verification'
                    OR NEW.status NOT IN ('confirmed', 'voided')
                THEN
                    RAISE EXCEPTION
                        'invalid payment status transition: % -> %',
                        OLD.status, NEW.status
                        USING ERRCODE = 'check_violation';
                END IF;

                IF NEW.amount IS DISTINCT FROM OLD.amount THEN
                    RAISE EXCEPTION
                        'payment amount cannot change during status transition'
                        USING ERRCODE = 'check_violation';
                END IF;
            ELSE
                IF NEW.confirmed_by_admin_id IS DISTINCT FROM OLD.confirmed_by_admin_id
                    OR NEW.confirmed_at IS DISTINCT FROM OLD.confirmed_at
                    OR NEW.voided_by_admin_id IS DISTINCT FROM OLD.voided_by_admin_id
                    OR NEW.voided_at IS DISTINCT FROM OLD.voided_at
                    OR NEW.void_reason IS DISTINCT FROM OLD.void_reason
                THEN
                    RAISE EXCEPTION
                        'payment finalization fields require a status transition'
                        USING ERRCODE = 'check_violation';
                END IF;
            END IF;

            RETURN NEW;
        END;
        $$
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_payment_refunds_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        VOLATILE
        AS $$
        DECLARE
            v_payment_status text;
            v_payment_amount numeric(12, 2);
            v_refunded numeric(12, 2);
        BEGIN
            SELECT p.status, p.amount
            INTO v_payment_status, v_payment_amount
            FROM payments p
            WHERE p.id = NEW.payment_id
            FOR UPDATE;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'payment % does not exist', NEW.payment_id
                    USING ERRCODE = 'foreign_key_violation';
            END IF;

            IF TG_OP = 'INSERT' THEN
                IF NEW.status <> 'pending' THEN
                    RAISE EXCEPTION
                        'new payment refund must start in pending'
                        USING ERRCODE = 'check_violation';
                END IF;
            ELSE
                IF OLD.status IN ('completed', 'cancelled') THEN
                    RAISE EXCEPTION
                        'completed or cancelled payment refund is immutable'
                        USING ERRCODE = 'check_violation';
                END IF;

                IF NEW.id IS DISTINCT FROM OLD.id
                    OR NEW.payment_id IS DISTINCT FROM OLD.payment_id
                    OR NEW.amount IS DISTINCT FROM OLD.amount
                    OR NEW.reason IS DISTINCT FROM OLD.reason
                    OR NEW.created_by_admin_id IS DISTINCT FROM OLD.created_by_admin_id
                    OR NEW.created_at IS DISTINCT FROM OLD.created_at
                THEN
                    RAISE EXCEPTION
                        'payment_refund identity, amount, creator and created_at are immutable'
                        USING ERRCODE = 'check_violation';
                END IF;

                IF NEW.status IS DISTINCT FROM OLD.status THEN
                    IF OLD.status <> 'pending'
                        OR NEW.status NOT IN ('completed', 'cancelled')
                    THEN
                        RAISE EXCEPTION
                            'invalid payment refund status transition: % -> %',
                            OLD.status, NEW.status
                            USING ERRCODE = 'check_violation';
                    END IF;
                ELSE
                    IF NEW.completed_by_admin_id IS DISTINCT FROM OLD.completed_by_admin_id
                        OR NEW.completed_at IS DISTINCT FROM OLD.completed_at
                        OR NEW.cancelled_by_admin_id IS DISTINCT FROM OLD.cancelled_by_admin_id
                        OR NEW.cancelled_at IS DISTINCT FROM OLD.cancelled_at
                        OR NEW.cancel_reason IS DISTINCT FROM OLD.cancel_reason
                    THEN
                        RAISE EXCEPTION
                            'payment_refund finalization fields require a status transition'
                            USING ERRCODE = 'check_violation';
                    END IF;
                END IF;
            END IF;

            IF v_payment_status <> 'confirmed' THEN
                RAISE EXCEPTION
                    'payment refunds require a confirmed payment'
                    USING ERRCODE = 'check_violation';
            END IF;

            IF NEW.status IN ('pending', 'completed') THEN
                IF TG_OP = 'UPDATE' THEN
                    SELECT COALESCE(SUM(r.amount), 0) INTO v_refunded
                    FROM payment_refunds r
                    WHERE r.payment_id = NEW.payment_id
                      AND r.status IN ('pending', 'completed')
                      AND r.id IS DISTINCT FROM OLD.id;
                ELSE
                    SELECT COALESCE(SUM(r.amount), 0) INTO v_refunded
                    FROM payment_refunds r
                    WHERE r.payment_id = NEW.payment_id
                      AND r.status IN ('pending', 'completed');
                END IF;

                IF v_refunded + NEW.amount > v_payment_amount THEN
                    RAISE EXCEPTION
                        'total pending and completed refunds exceed payment amount'
                        USING ERRCODE = 'check_violation';
                END IF;
            END IF;

            RETURN NEW;
        END;
        $$
        """
    )

    op.execute(
        """
        CREATE TRIGGER trg_request_finance_conditions
        BEFORE INSERT OR UPDATE ON request_finance
        FOR EACH ROW
        EXECUTE FUNCTION enforce_request_finance_conditions()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_request_finance_delete_guard
        BEFORE DELETE ON request_finance
        FOR EACH ROW
        EXECUTE FUNCTION prevent_financial_delete()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_requests_total_amount_guard
        BEFORE UPDATE OF total_amount ON requests
        FOR EACH ROW
        EXECUTE FUNCTION enforce_requests_total_amount_conditions()
        """
    )

    op.execute(
        """
        CREATE TRIGGER trg_payments_mutation
        BEFORE INSERT OR UPDATE ON payments
        FOR EACH ROW
        EXECUTE FUNCTION enforce_payments_mutation()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_payments_delete_guard
        BEFORE DELETE ON payments
        FOR EACH ROW
        EXECUTE FUNCTION prevent_financial_delete()
        """
    )

    op.execute(
        """
        CREATE TRIGGER trg_payment_refunds_mutation
        BEFORE INSERT OR UPDATE ON payment_refunds
        FOR EACH ROW
        EXECUTE FUNCTION enforce_payment_refunds_mutation()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_payment_refunds_delete_guard
        BEFORE DELETE ON payment_refunds
        FOR EACH ROW
        EXECUTE FUNCTION prevent_financial_delete()
        """
    )

    for table_name in (
        "request_finance_history",
        "payment_history",
        "payment_refund_history",
    ):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table_name}_append_only
            BEFORE UPDATE OR DELETE ON {table_name}
            FOR EACH ROW
            EXECUTE FUNCTION prevent_financial_history_mutation()
            """
        )

    for table_name in (
        "request_finance",
        "request_finance_history",
        "payments",
        "payment_history",
        "payment_refunds",
        "payment_refund_history",
    ):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table_name}_truncate_guard
            BEFORE TRUNCATE ON {table_name}
            FOR EACH STATEMENT
            EXECUTE FUNCTION prevent_financial_truncate()
            """
        )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        DECLARE
            v_null_total bigint;
            v_missing_finance bigint;
            v_request_finance_history bigint;
            v_payments bigint;
            v_payment_history bigint;
            v_payment_refunds bigint;
            v_payment_refund_history bigint;
        BEGIN
            LOCK TABLE
                requests,
                request_finance,
                request_finance_history,
                payments,
                payment_history,
                payment_refunds,
                payment_refund_history
            IN ACCESS EXCLUSIVE MODE;

            SELECT count(*) INTO v_null_total
            FROM requests
            WHERE total_amount IS NULL;
            IF v_null_total > 0 THEN
                RAISE EXCEPTION
                    'cannot downgrade 0006: % request(s) have total_amount IS NULL',
                    v_null_total
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT count(*) INTO v_missing_finance
            FROM requests r
            WHERE r.total_amount IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1 FROM request_finance rf WHERE rf.request_id = r.id
              );
            IF v_missing_finance > 0 THEN
                RAISE EXCEPTION
                    'cannot downgrade 0006: % request(s) have total_amount without request_finance',
                    v_missing_finance
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT count(*) INTO v_request_finance_history
            FROM request_finance_history;
            IF v_request_finance_history > 0 THEN
                RAISE EXCEPTION
                    'cannot downgrade 0006: request_finance_history is not empty'
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT count(*) INTO v_payments FROM payments;
            IF v_payments > 0 THEN
                RAISE EXCEPTION
                    'cannot downgrade 0006: payments is not empty'
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT count(*) INTO v_payment_history FROM payment_history;
            IF v_payment_history > 0 THEN
                RAISE EXCEPTION
                    'cannot downgrade 0006: payment_history is not empty'
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT count(*) INTO v_payment_refunds FROM payment_refunds;
            IF v_payment_refunds > 0 THEN
                RAISE EXCEPTION
                    'cannot downgrade 0006: payment_refunds is not empty'
                    USING ERRCODE = 'check_violation';
            END IF;

            SELECT count(*) INTO v_payment_refund_history
            FROM payment_refund_history;
            IF v_payment_refund_history > 0 THEN
                RAISE EXCEPTION
                    'cannot downgrade 0006: payment_refund_history is not empty'
                    USING ERRCODE = 'check_violation';
            END IF;
        END;
        $$
        """
    )

    for table_name in (
        "request_finance",
        "request_finance_history",
        "payments",
        "payment_history",
        "payment_refunds",
        "payment_refund_history",
    ):
        op.execute(
            f"DROP TRIGGER IF EXISTS trg_{table_name}_truncate_guard "
            f"ON {table_name}"
        )

    for table_name in (
        "request_finance_history",
        "payment_history",
        "payment_refund_history",
    ):
        op.execute(
            f"DROP TRIGGER IF EXISTS trg_{table_name}_append_only "
            f"ON {table_name}"
        )

    op.execute(
        "DROP TRIGGER IF EXISTS trg_payment_refunds_delete_guard "
        "ON payment_refunds"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_payment_refunds_mutation "
        "ON payment_refunds"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_payments_delete_guard ON payments"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_payments_mutation ON payments"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_requests_total_amount_guard ON requests"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_request_finance_delete_guard "
        "ON request_finance"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_request_finance_conditions "
        "ON request_finance"
    )

    op.execute(
        "DROP FUNCTION IF EXISTS enforce_payment_refunds_mutation()"
    )
    op.execute("DROP FUNCTION IF EXISTS enforce_payments_mutation()")
    op.execute(
        "DROP FUNCTION IF EXISTS enforce_requests_total_amount_conditions()"
    )
    op.execute(
        "DROP FUNCTION IF EXISTS enforce_request_finance_conditions()"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_financial_truncate()")
    op.execute("DROP FUNCTION IF EXISTS prevent_financial_delete()")
    op.execute(
        "DROP FUNCTION IF EXISTS prevent_financial_history_mutation()"
    )

    op.drop_index(
        "ix_payment_refund_history_refund_id_created_at",
        table_name="payment_refund_history",
    )
    op.drop_table("payment_refund_history")
    op.drop_index(
        "ix_payment_refunds_status",
        table_name="payment_refunds",
    )
    op.drop_index(
        "ix_payment_refunds_payment_id",
        table_name="payment_refunds",
    )
    op.drop_table("payment_refunds")
    op.drop_index(
        "ix_payment_history_actor_admin_id",
        table_name="payment_history",
    )
    op.drop_index(
        "ix_payment_history_payment_id_created_at",
        table_name="payment_history",
    )
    op.drop_table("payment_history")
    op.drop_index("ix_payments_status", table_name="payments")
    op.drop_index("ix_payments_request_id", table_name="payments")
    op.drop_table("payments")
    op.drop_index(
        "ix_request_finance_history_changed_by_admin_id",
        table_name="request_finance_history",
    )
    op.drop_index(
        "ix_request_finance_history_request_id_changed_at",
        table_name="request_finance_history",
    )
    op.drop_table("request_finance_history")

    op.drop_constraint(
        "ck_request_finance_prepayment_amount_non_negative",
        "request_finance",
        type_="check",
    )
    op.add_column(
        "request_finance",
        sa.Column(
            "total_amount",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
    )
    op.execute(
        """
        UPDATE request_finance AS rf
        SET total_amount = r.total_amount
        FROM requests AS r
        WHERE r.id = rf.request_id
        """
    )
    op.alter_column(
        "request_finance",
        "total_amount",
        existing_type=sa.Numeric(precision=12, scale=2),
        nullable=False,
    )
    op.create_check_constraint(
        "ck_request_finance_total_amount_non_negative",
        "request_finance",
        "total_amount >= 0",
    )
    op.create_check_constraint(
        "ck_request_finance_prepayment_range",
        "request_finance",
        "prepayment_amount >= 0 AND prepayment_amount <= total_amount",
    )

    op.drop_constraint(
        "ck_requests_total_amount_non_negative",
        "requests",
        type_="check",
    )
    op.drop_column("requests", "total_amount")
