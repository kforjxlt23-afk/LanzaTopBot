"""Unit tests for D-088 Phase 6 Stage 2 receipts and payment summary models."""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
)

import app.db.models  # noqa: F401
from app.db.base import Base
from app.db.constraints import validate_metadata_identifiers
from app.db.models import RequestPaymentSummary
from app.db.models.request_payment_summary import (
    REQUEST_PAYMENT_SUMMARY_TABLE,
)
from app.domain.statuses import ActorType, PaymentAggregateStatus

STAGE2_TABLES = {"receipts", "receipt_group_history"}

EXPECTED_COLUMNS = {
    "receipts": {
        "id",
        "request_id",
        "payment_id",
        "receipt_group_id",
        "version_no",
        "is_current",
        "replaced_at",
        "storage_key",
        "original_filename",
        "mime_type",
        "size_bytes",
        "upload_source",
        "uploaded_by_type",
        "uploaded_by_client_id",
        "uploaded_by_admin_id",
        "uploaded_at",
    },
    "receipt_group_history": {
        "id",
        "receipt_group_id",
        "request_id",
        "old_payment_id",
        "new_payment_id",
        "changed_at",
    },
}

EXPECTED_VIEW_COLUMNS = [
    "request_id",
    "total_amount",
    "confirmed_amount",
    "awaiting_amount",
    "voided_amount",
    "completed_refund_amount",
    "pending_refund_amount",
    "cancelled_refund_amount",
    "net_paid_amount",
    "remaining_amount",
    "overpaid_amount",
    "available_refund_amount",
    "aggregate_status",
]


def _table(name: str):
    return Base.metadata.tables[name]


def test_stage_2_metadata_has_exactly_twenty_eight_tables_and_no_view_table() -> None:
    assert len(Base.metadata.tables) == 28
    assert STAGE2_TABLES <= set(Base.metadata.tables)
    assert "receipt_groups" not in Base.metadata.tables
    assert "request_payment_summary" not in Base.metadata.tables
    validate_metadata_identifiers(Base.metadata)


def test_stage_2_column_sets_are_exact() -> None:
    for table_name, expected in EXPECTED_COLUMNS.items():
        assert set(_table(table_name).columns.keys()) == expected


def test_stage_2_uuid_primary_keys_are_python_generated() -> None:
    for table_name in STAGE2_TABLES:
        column = _table(table_name).c.id
        assert isinstance(column.type, Uuid)
        assert column.primary_key is True
        assert column.nullable is False
        assert column.server_default is None
        assert column.default is not None


def test_receipts_columns_types_nullability_and_defaults() -> None:
    receipts = _table("receipts")
    expected_uuid = {
        "request_id": False,
        "payment_id": True,
        "receipt_group_id": False,
        "uploaded_by_client_id": True,
        "uploaded_by_admin_id": True,
    }
    for name, nullable in expected_uuid.items():
        assert isinstance(receipts.c[name].type, Uuid)
        assert receipts.c[name].nullable is nullable

    assert isinstance(receipts.c.version_no.type, Integer)
    assert receipts.c.version_no.nullable is False

    assert isinstance(receipts.c.is_current.type, Boolean)
    assert receipts.c.is_current.nullable is False
    assert receipts.c.is_current.server_default is not None
    assert "true" in str(receipts.c.is_current.server_default.arg).lower()

    assert isinstance(receipts.c.replaced_at.type, DateTime)
    assert receipts.c.replaced_at.type.timezone is True
    assert receipts.c.replaced_at.nullable is True

    for name in (
        "storage_key",
        "upload_source",
        "uploaded_by_type",
    ):
        assert isinstance(receipts.c[name].type, Text)
        assert receipts.c[name].nullable is False
    for name in ("original_filename", "mime_type"):
        assert isinstance(receipts.c[name].type, Text)
        assert receipts.c[name].nullable is True

    assert isinstance(receipts.c.size_bytes.type, BigInteger)
    assert receipts.c.size_bytes.nullable is True

    assert isinstance(receipts.c.uploaded_at.type, DateTime)
    assert receipts.c.uploaded_at.type.timezone is True
    assert receipts.c.uploaded_at.nullable is False
    assert receipts.c.uploaded_at.server_default is not None


def test_receipt_group_history_columns_types_nullability_and_defaults() -> None:
    history = _table("receipt_group_history")
    for name, nullable in (
        ("receipt_group_id", False),
        ("request_id", False),
        ("old_payment_id", True),
        ("new_payment_id", False),
    ):
        assert isinstance(history.c[name].type, Uuid)
        assert history.c[name].nullable is nullable

    assert isinstance(history.c.changed_at.type, DateTime)
    assert history.c.changed_at.type.timezone is True
    assert history.c.changed_at.nullable is False
    assert history.c.changed_at.server_default is not None


def test_receipts_check_constraints_match_d088() -> None:
    receipts = _table("receipts")
    checks = {
        constraint.name: str(constraint.sqltext)
        for constraint in receipts.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert set(checks) == {
        "ck_receipts_version_no_positive",
        "ck_receipts_uploaded_by_type",
        "ck_receipts_uploaded_by_links",
    }
    assert "version_no > 0" in checks["ck_receipts_version_no_positive"]
    for value in ActorType:
        assert f"'{value.value}'" in checks["ck_receipts_uploaded_by_type"]
    links = checks["ck_receipts_uploaded_by_links"]
    assert "uploaded_by_client_id" in links
    assert "uploaded_by_admin_id" in links
    assert "uploaded_by_type = 'client'" in links
    assert "uploaded_by_type = 'admin'" in links

    # upload_source is deliberately free TEXT without an enum/CHECK.
    assert not any("upload_source" in sql for sql in checks.values())


def test_receipt_group_history_check_constraint_matches_d088() -> None:
    history = _table("receipt_group_history")
    checks = {
        constraint.name: str(constraint.sqltext)
        for constraint in history.constraints
        if isinstance(constraint, CheckConstraint)
    }
    assert checks == {
        "ck_receipt_group_history_payment_diff": (
            "old_payment_id IS DISTINCT FROM new_payment_id"
        )
    }


def test_receipts_uniques_and_indexes_match_d088() -> None:
    receipts = _table("receipts")
    uniques = {
        constraint.name: tuple(column.name for column in constraint.columns)
        for constraint in receipts.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    assert uniques == {
        "uq_receipts_storage_key": ("storage_key",),
        "uq_receipts_receipt_group_id_version_no": (
            "receipt_group_id",
            "version_no",
        ),
    }

    indexes = {index.name: index for index in receipts.indexes}
    assert set(indexes) == {
        "ix_receipts_request_id",
        "ix_receipts_payment_id",
        "ix_receipts_receipt_group_id",
        "uq_receipts_current_per_group",
    }
    assert "uq_receipts_current_per_payment" not in indexes
    for name, columns in (
        ("ix_receipts_request_id", ("request_id",)),
        ("ix_receipts_payment_id", ("payment_id",)),
        ("ix_receipts_receipt_group_id", ("receipt_group_id",)),
    ):
        index = indexes[name]
        assert isinstance(index, Index)
        assert tuple(column.name for column in index.columns) == columns
        assert index.unique is False

    current = indexes["uq_receipts_current_per_group"]
    assert isinstance(current, Index)
    assert tuple(column.name for column in current.columns) == ("receipt_group_id",)
    assert current.unique is True
    assert str(current.dialect_options["postgresql"]["where"]) == "is_current"


def test_receipt_group_history_index_matches_d088() -> None:
    indexes = {
        index.name: tuple(column.name for column in index.columns)
        for index in _table("receipt_group_history").indexes
    }
    assert indexes == {
        "ix_receipt_group_history_receipt_group_id_changed_at": (
            "receipt_group_id",
            "changed_at",
        )
    }


def test_stage_2_foreign_keys_reference_existing_tables_with_no_action() -> None:
    expected = {
        "receipts": {
            "fk_receipts_request_id_requests": ("request_id", "requests"),
            "fk_receipts_payment_id_payments": ("payment_id", "payments"),
            "fk_receipts_uploaded_by_client_id_clients": (
                "uploaded_by_client_id",
                "clients",
            ),
            "fk_receipts_uploaded_by_admin_id_admin_users": (
                "uploaded_by_admin_id",
                "admin_users",
            ),
        },
        "receipt_group_history": {
            "fk_receipt_group_history_request_id_requests": (
                "request_id",
                "requests",
            ),
            "fk_receipt_group_history_old_payment_id_payments": (
                "old_payment_id",
                "payments",
            ),
            "fk_receipt_group_history_new_payment_id_payments": (
                "new_payment_id",
                "payments",
            ),
        },
    }
    for table_name, expected_fks in expected.items():
        actual = {}
        for constraint in _table(table_name).constraints:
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
            for name, (column, referred) in expected_fks.items()
        }


def test_stage_2_constraint_names_are_exact() -> None:
    assert {c.name for c in _table("receipts").constraints} == {
        "pk_receipts",
        "ck_receipts_version_no_positive",
        "ck_receipts_uploaded_by_type",
        "ck_receipts_uploaded_by_links",
        "uq_receipts_storage_key",
        "uq_receipts_receipt_group_id_version_no",
        "fk_receipts_request_id_requests",
        "fk_receipts_payment_id_payments",
        "fk_receipts_uploaded_by_client_id_clients",
        "fk_receipts_uploaded_by_admin_id_admin_users",
    }
    assert {c.name for c in _table("receipt_group_history").constraints} == {
        "pk_receipt_group_history",
        "ck_receipt_group_history_payment_diff",
        "fk_receipt_group_history_request_id_requests",
        "fk_receipt_group_history_old_payment_id_payments",
        "fk_receipt_group_history_new_payment_id_payments",
    }


def test_payment_summary_view_mapping_is_read_only_and_outside_base_metadata() -> None:
    assert REQUEST_PAYMENT_SUMMARY_TABLE.name == "request_payment_summary"
    assert REQUEST_PAYMENT_SUMMARY_TABLE.metadata is not Base.metadata
    assert RequestPaymentSummary.__table__ is REQUEST_PAYMENT_SUMMARY_TABLE
    assert [column.name for column in REQUEST_PAYMENT_SUMMARY_TABLE.columns] == (
        EXPECTED_VIEW_COLUMNS
    )
    assert "request_payment_summary" not in Base.metadata.tables

    table = REQUEST_PAYMENT_SUMMARY_TABLE
    assert table.c.request_id.primary_key is True
    assert isinstance(table.c.request_id.type, Uuid)
    assert table.c.request_id.nullable is False

    nullable_money = {
        "total_amount",
        "remaining_amount",
        "overpaid_amount",
    }
    non_null_money = {
        "confirmed_amount",
        "awaiting_amount",
        "voided_amount",
        "completed_refund_amount",
        "pending_refund_amount",
        "cancelled_refund_amount",
        "net_paid_amount",
        "available_refund_amount",
    }
    for name in nullable_money | non_null_money:
        column = table.c[name]
        assert isinstance(column.type, Numeric)
        assert (column.type.precision, column.type.scale) == (12, 2)
        assert column.type.asdecimal is True
        assert column.nullable is (name in nullable_money)

    assert isinstance(table.c.aggregate_status.type, Text)
    assert table.c.aggregate_status.nullable is True
    for value in PaymentAggregateStatus:
        assert value.value in {
            "unpaid",
            "partially_paid",
            "paid",
            "overpaid",
        }
