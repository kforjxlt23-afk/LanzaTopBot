"""Unit tests for the D-088 Phase 6 financial ORM tables."""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Numeric,
    Text,
    Uuid,
)

import app.db.models  # noqa: F401
from app.db.base import Base
from app.db.constraints import validate_metadata_identifiers
from app.domain.statuses import ActorType, PaymentStatus, RefundStatus

PHASE6_TABLES = {
    "request_finance_history",
    "payments",
    "payment_history",
    "payment_refunds",
    "payment_refund_history",
}

EXPECTED_COLUMNS = {
    "request_finance_history": {
        "id",
        "request_id",
        "event_type",
        "old_total_amount",
        "new_total_amount",
        "old_prepayment_required",
        "new_prepayment_required",
        "old_prepayment_amount",
        "new_prepayment_amount",
        "changed_by_admin_id",
        "changed_at",
        "comment",
    },
    "payments": {
        "id",
        "request_id",
        "kind",
        "amount",
        "method",
        "status",
        "comment",
        "created_by_type",
        "created_by_client_id",
        "created_by_admin_id",
        "created_at",
        "updated_at",
        "confirmed_by_admin_id",
        "confirmed_at",
        "voided_by_admin_id",
        "voided_at",
        "void_reason",
    },
    "payment_history": {
        "id",
        "payment_id",
        "event_type",
        "old_status",
        "new_status",
        "old_amount",
        "new_amount",
        "actor_type",
        "actor_client_id",
        "actor_admin_id",
        "reason",
        "created_at",
    },
    "payment_refunds": {
        "id",
        "payment_id",
        "amount",
        "status",
        "reason",
        "created_by_admin_id",
        "created_at",
        "updated_at",
        "completed_by_admin_id",
        "completed_at",
        "cancelled_by_admin_id",
        "cancelled_at",
        "cancel_reason",
    },
    "payment_refund_history": {
        "id",
        "refund_id",
        "event_type",
        "old_status",
        "new_status",
        "amount",
        "changed_by_admin_id",
        "reason",
        "created_at",
    },
}

EXPECTED_INDEXES = {
    "request_finance_history": {
        "ix_request_finance_history_request_id_changed_at": (
            "request_id",
            "changed_at",
        ),
        "ix_request_finance_history_changed_by_admin_id": (
            "changed_by_admin_id",
        ),
    },
    "payments": {
        "ix_payments_request_id": ("request_id",),
        "ix_payments_status": ("status",),
    },
    "payment_history": {
        "ix_payment_history_payment_id_created_at": ("payment_id", "created_at"),
        "ix_payment_history_actor_admin_id": ("actor_admin_id",),
    },
    "payment_refunds": {
        "ix_payment_refunds_payment_id": ("payment_id",),
        "ix_payment_refunds_status": ("status",),
    },
    "payment_refund_history": {
        "ix_payment_refund_history_refund_id_created_at": (
            "refund_id",
            "created_at",
        ),
    },
}

EXPECTED_FOREIGN_KEYS = {
    "request_finance_history": {
        "fk_request_finance_history_request_id_requests": (
            "request_id",
            "requests",
        ),
        "fk_request_finance_history_changed_by_admin_id_admin_users": (
            "changed_by_admin_id",
            "admin_users",
        ),
    },
    "payments": {
        "fk_payments_request_id_requests": ("request_id", "requests"),
        "fk_payments_created_by_client_id_clients": (
            "created_by_client_id",
            "clients",
        ),
        "fk_payments_created_by_admin_id_admin_users": (
            "created_by_admin_id",
            "admin_users",
        ),
        "fk_payments_confirmed_by_admin_id_admin_users": (
            "confirmed_by_admin_id",
            "admin_users",
        ),
        "fk_payments_voided_by_admin_id_admin_users": (
            "voided_by_admin_id",
            "admin_users",
        ),
    },
    "payment_history": {
        "fk_payment_history_payment_id_payments": ("payment_id", "payments"),
        "fk_payment_history_actor_client_id_clients": (
            "actor_client_id",
            "clients",
        ),
        "fk_payment_history_actor_admin_id_admin_users": (
            "actor_admin_id",
            "admin_users",
        ),
    },
    "payment_refunds": {
        "fk_payment_refunds_payment_id_payments": ("payment_id", "payments"),
        "fk_payment_refunds_created_by_admin_id_admin_users": (
            "created_by_admin_id",
            "admin_users",
        ),
        "fk_payment_refunds_completed_by_admin_id_admin_users": (
            "completed_by_admin_id",
            "admin_users",
        ),
        "fk_payment_refunds_cancelled_by_admin_id_admin_users": (
            "cancelled_by_admin_id",
            "admin_users",
        ),
    },
    "payment_refund_history": {
        "fk_payment_refund_history_refund_id_payment_refunds": (
            "refund_id",
            "payment_refunds",
        ),
        "fk_payment_refund_history_changed_by_admin_id_admin_users": (
            "changed_by_admin_id",
            "admin_users",
        ),
    },
}

EXPECTED_CONSTRAINTS = {
    "request_finance_history": {
        "pk_request_finance_history",
        "ck_request_finance_history_event_type_not_empty",
        "fk_request_finance_history_request_id_requests",
        "fk_request_finance_history_changed_by_admin_id_admin_users",
    },
    "payments": {
        "pk_payments",
        "ck_payments_amount_positive",
        "ck_payments_status",
        "ck_payments_created_by_type",
        "ck_payments_created_by_links",
        "ck_payments_status_fields",
        "fk_payments_request_id_requests",
        "fk_payments_created_by_client_id_clients",
        "fk_payments_created_by_admin_id_admin_users",
        "fk_payments_confirmed_by_admin_id_admin_users",
        "fk_payments_voided_by_admin_id_admin_users",
    },
    "payment_history": {
        "pk_payment_history",
        "ck_payment_history_event_type_not_empty",
        "ck_payment_history_old_status",
        "ck_payment_history_new_status",
        "ck_payment_history_actor_type",
        "ck_payment_history_actor_links",
        "ck_payment_history_created_event",
        "ck_payment_history_amount_change_event",
        "ck_payment_history_confirmed_event",
        "ck_payment_history_voided_event",
        "ck_payment_history_amount_pair",
        "ck_payment_history_void_reason",
        "fk_payment_history_payment_id_payments",
        "fk_payment_history_actor_client_id_clients",
        "fk_payment_history_actor_admin_id_admin_users",
    },
    "payment_refunds": {
        "pk_payment_refunds",
        "ck_payment_refunds_amount_positive",
        "ck_payment_refunds_status",
        "ck_payment_refunds_status_fields",
        "fk_payment_refunds_payment_id_payments",
        "fk_payment_refunds_created_by_admin_id_admin_users",
        "fk_payment_refunds_completed_by_admin_id_admin_users",
        "fk_payment_refunds_cancelled_by_admin_id_admin_users",
    },
    "payment_refund_history": {
        "pk_payment_refund_history",
        "ck_payment_refund_history_event_type_not_empty",
        "ck_payment_refund_history_old_status",
        "ck_payment_refund_history_new_status",
        "ck_payment_refund_history_created_event",
        "ck_payment_refund_history_completed_event",
        "ck_payment_refund_history_cancelled_event",
        "fk_payment_refund_history_refund_id_payment_refunds",
        "fk_payment_refund_history_changed_by_admin_id_admin_users",
    },
}


def _table(name: str):
    return Base.metadata.tables[name]


def test_phase_6_metadata_has_exactly_twenty_eight_tables_and_stage_2_tables() -> None:
    assert len(Base.metadata.tables) == 28
    assert PHASE6_TABLES <= set(Base.metadata.tables)
    assert {"receipts", "receipt_group_history"} <= set(Base.metadata.tables)
    assert "request_payment_summary" not in Base.metadata.tables
    validate_metadata_identifiers(Base.metadata)


def test_phase_6_column_sets_are_exact() -> None:
    for table_name, expected in EXPECTED_COLUMNS.items():
        assert set(_table(table_name).columns.keys()) == expected


def test_phase_6_uuid_primary_keys_are_python_generated() -> None:
    for table_name in PHASE6_TABLES:
        column = _table(table_name).c.id
        assert isinstance(column.type, Uuid)
        assert column.primary_key is True
        assert column.nullable is False
        assert column.server_default is None
        assert column.default is not None


def test_phase_6_timestamp_columns() -> None:
    for table_name, names in (
        ("request_finance_history", ("changed_at",)),
        ("payments", ("created_at", "updated_at")),
        ("payment_history", ("created_at",)),
        ("payment_refunds", ("created_at", "updated_at")),
        ("payment_refund_history", ("created_at",)),
    ):
        for name in names:
            column = _table(table_name).c[name]
            assert isinstance(column.type, DateTime)
            assert column.type.timezone is True
            assert column.nullable is False
            assert column.server_default is not None

    assert _table("payments").c.updated_at.onupdate is not None
    assert _table("payment_refunds").c.updated_at.onupdate is not None
    for table_name, name in (
        ("request_finance_history", "changed_at"),
        ("payment_history", "created_at"),
        ("payment_refund_history", "created_at"),
    ):
        assert _table(table_name).c[name].onupdate is None


def test_money_and_status_columns_match_d088() -> None:
    for table_name, name in (
        ("request_finance_history", "old_total_amount"),
        ("request_finance_history", "new_total_amount"),
        ("request_finance_history", "old_prepayment_amount"),
        ("request_finance_history", "new_prepayment_amount"),
        ("payments", "amount"),
        ("payment_history", "old_amount"),
        ("payment_history", "new_amount"),
        ("payment_refunds", "amount"),
        ("payment_refund_history", "amount"),
    ):
        column = _table(table_name).c[name]
        assert isinstance(column.type, Numeric)
        assert (column.type.precision, column.type.scale) == (12, 2)
        assert column.type.asdecimal is True

    assert _table("payments").c.amount.nullable is False
    assert _table("payment_refunds").c.amount.nullable is False
    assert _table("payment_history").c.old_amount.nullable is True
    assert _table("payment_history").c.new_amount.nullable is True
    assert _table("payment_refund_history").c.amount.nullable is True
    for name in ("old_total_amount", "new_total_amount"):
        assert _table("request_finance_history").c[name].nullable is True
    for name in (
        "old_prepayment_required",
        "new_prepayment_required",
    ):
        column = _table("request_finance_history").c[name]
        assert isinstance(column.type, Boolean)
        assert column.nullable is True

    assert _table("payments").c.status.nullable is False
    assert _table("payment_refunds").c.status.nullable is False
    assert _table("payment_history").c.event_type.nullable is False
    assert _table("payment_refund_history").c.event_type.nullable is False
    assert _table("request_finance_history").c.event_type.nullable is False


def test_financial_status_and_actor_checks_use_approved_values() -> None:
    payment_checks = {
        c.name: str(c.sqltext)
        for c in _table("payments").constraints
        if isinstance(c, CheckConstraint)
    }
    for value in PaymentStatus:
        assert f"'{value.value}'" in payment_checks["ck_payments_status"]
    for value in ActorType:
        assert f"'{value.value}'" in payment_checks["ck_payments_created_by_type"]
    assert "amount > 0" in payment_checks["ck_payments_amount_positive"]
    status_fields = payment_checks["ck_payments_status_fields"]
    assert "void_reason" in status_fields
    assert "length(btrim(void_reason)) > 0" in status_fields

    refund_checks = {
        c.name: str(c.sqltext)
        for c in _table("payment_refunds").constraints
        if isinstance(c, CheckConstraint)
    }
    for value in RefundStatus:
        assert f"'{value.value}'" in refund_checks["ck_payment_refunds_status"]
    assert "amount > 0" in refund_checks["ck_payment_refunds_amount_positive"]
    refund_fields = refund_checks["ck_payment_refunds_status_fields"]
    assert "cancel_reason" in refund_fields
    assert "length(btrim(cancel_reason)) > 0" in refund_fields


def test_history_event_checks_encode_the_d088_matrix() -> None:
    finance_checks = {
        c.name: str(c.sqltext)
        for c in _table("request_finance_history").constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(finance_checks) == {
        "ck_request_finance_history_event_type_not_empty"
    }
    assert "length(btrim(event_type)) > 0" in finance_checks[
        "ck_request_finance_history_event_type_not_empty"
    ]

    payment_checks = {
        c.name: str(c.sqltext)
        for c in _table("payment_history").constraints
        if isinstance(c, CheckConstraint)
    }
    assert "length(btrim(event_type)) > 0" in payment_checks[
        "ck_payment_history_event_type_not_empty"
    ]
    assert "payment_created" in payment_checks[
        "ck_payment_history_created_event"
    ]
    assert "new_status = 'awaiting_verification'" in payment_checks[
        "ck_payment_history_created_event"
    ]
    assert "payment_amount_changed" in payment_checks[
        "ck_payment_history_amount_change_event"
    ]
    assert "actor_type = 'admin'" in payment_checks[
        "ck_payment_history_amount_change_event"
    ]
    assert "payment_confirmed" in payment_checks[
        "ck_payment_history_confirmed_event"
    ]
    assert "new_status = 'confirmed'" in payment_checks[
        "ck_payment_history_confirmed_event"
    ]
    assert "payment_voided" in payment_checks[
        "ck_payment_history_voided_event"
    ]
    assert "new_status = 'voided'" in payment_checks[
        "ck_payment_history_voided_event"
    ]
    assert "reason IS NOT NULL" in payment_checks[
        "ck_payment_history_voided_event"
    ]

    refund_checks = {
        c.name: str(c.sqltext)
        for c in _table("payment_refund_history").constraints
        if isinstance(c, CheckConstraint)
    }
    assert "length(btrim(event_type)) > 0" in refund_checks[
        "ck_payment_refund_history_event_type_not_empty"
    ]
    assert "refund_created" in refund_checks[
        "ck_payment_refund_history_created_event"
    ]
    assert "new_status = 'pending'" in refund_checks[
        "ck_payment_refund_history_created_event"
    ]
    assert "refund_completed" in refund_checks[
        "ck_payment_refund_history_completed_event"
    ]
    assert "old_status = 'pending'" in refund_checks[
        "ck_payment_refund_history_completed_event"
    ]
    assert "refund_cancelled" in refund_checks[
        "ck_payment_refund_history_cancelled_event"
    ]
    assert "new_status = 'cancelled'" in refund_checks[
        "ck_payment_refund_history_cancelled_event"
    ]
    assert "reason IS NOT NULL" in refund_checks[
        "ck_payment_refund_history_cancelled_event"
    ]

    # event_type is free-form TEXT with a non-empty check, not a closed set.
    for table_name in PHASE6_TABLES:
        if "event_type" not in _table(table_name).c:
            continue
        checks = [
            str(c.sqltext)
            for c in _table(table_name).constraints
            if isinstance(c, CheckConstraint)
        ]
        assert not any("event_type IN" in sql for sql in checks)


def test_financial_history_check_constraints_are_not_nullable_on_actor_fields() -> None:
    history = _table("request_finance_history")
    assert history.c.changed_by_admin_id.nullable is False
    assert history.c.request_id.nullable is False
    assert _table("payment_refund_history").c.changed_by_admin_id.nullable is False
    assert _table("payment_refund_history").c.refund_id.nullable is False
    assert _table("payment_history").c.payment_id.nullable is False


def test_foreign_keys_reference_existing_tables_with_no_action() -> None:
    for table_name, expected in EXPECTED_FOREIGN_KEYS.items():
        table = _table(table_name)
        actual = {}
        for constraint in table.constraints:
            if not isinstance(constraint, ForeignKeyConstraint):
                continue
            column = constraint.columns[0]
            element = constraint.elements[0]
            actual[constraint.name] = (
                column.name,
                element.column.table.name,
                constraint.ondelete,
            )
        assert actual == {
            name: (column, referred, "NO ACTION")
            for name, (column, referred) in expected.items()
        }


def test_phase_6_indexes_are_explicit_and_exact() -> None:
    for table_name, expected in EXPECTED_INDEXES.items():
        table = _table(table_name)
        actual = {
            index.name: tuple(column.name for column in index.columns)
            for index in table.indexes
        }
        assert actual == expected
        assert all(isinstance(index, Index) for index in table.indexes)


def test_required_constraint_names_are_present() -> None:
    for table_name, names in EXPECTED_CONSTRAINTS.items():
        assert {c.name for c in _table(table_name).constraints} == names


def test_phase_6_unused_text_columns_have_expected_types() -> None:
    for table_name, names in (
        ("payments", ("kind", "method", "comment", "void_reason")),
        ("payment_history", ("event_type", "reason")),
        ("payment_refunds", ("reason", "cancel_reason")),
        ("request_finance_history", ("event_type", "comment")),
        ("payment_refund_history", ("event_type", "reason")),
    ):
        for name in names:
            assert isinstance(_table(table_name).c[name].type, Text)
