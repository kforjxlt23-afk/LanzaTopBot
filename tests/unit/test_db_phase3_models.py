"""Unit tests for the two D-087 Phase 3 ORM tables."""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Text,
    UniqueConstraint,
    Uuid,
)

import app.db.models  # noqa: F401
from app.db.base import Base
from app.db.constraints import validate_metadata_identifiers
from app.domain.statuses import AdminRole

PHASE3_TABLES = {"clients", "admin_users"}

EXPECTED_COLUMNS = {
    "clients": {
        "id",
        "telegram_id",
        "username",
        "first_name",
        "last_name",
        "phone",
        "phone_normalized",
        "language_code",
        "created_at",
        "updated_at",
    },
    "admin_users": {
        "id",
        "telegram_id",
        "login",
        "password_hash",
        "role",
        "is_active",
        "created_at",
        "updated_at",
    },
}


def _table(name: str):
    return Base.metadata.tables[name]


def test_phase_3_metadata_has_exactly_twenty_eight_valid_tables() -> None:
    assert set(Base.metadata.tables) == {
        "locations",
        "sources",
        "motorcycle_models",
        "motorcycle_model_images",
        "motorcycle_units",
        "clients",
        "admin_users",
        "request_number_sequences",
        "requests",
        "request_drafts",
        "enduro_details",
        "service_details",
        "request_participants",
        "request_motorcycles",
        "request_price_lines",
        "request_finance",
        "request_status_history",
        "bookings",
        "calendar_entries",
        "motorcycle_reservations",
        "booking_status_history",
        "request_finance_history",
        "payments",
        "payment_history",
        "payment_refunds",
        "payment_refund_history",
        "receipts",
        "receipt_group_history",
    }
    assert len(Base.metadata.tables) == 28
    validate_metadata_identifiers(Base.metadata)


def test_column_sets_are_exact() -> None:
    for table_name, expected in EXPECTED_COLUMNS.items():
        assert set(_table(table_name).columns.keys()) == expected


def test_primary_keys_are_python_generated_uuids() -> None:
    for table_name in PHASE3_TABLES:
        id_column = _table(table_name).c.id
        assert isinstance(id_column.type, Uuid)
        assert id_column.primary_key is True
        assert id_column.nullable is False
        assert id_column.server_default is None
        assert id_column.default is not None


def test_timestamp_columns() -> None:
    for table_name in PHASE3_TABLES:
        table = _table(table_name)
        for column_name in ("created_at", "updated_at"):
            column = table.c[column_name]
            assert isinstance(column.type, DateTime)
            assert column.type.timezone is True
            assert column.nullable is False
            assert column.server_default is not None


def test_clients_columns() -> None:
    table = _table("clients")
    telegram_id = table.c.telegram_id
    assert isinstance(telegram_id.type, BigInteger)
    assert telegram_id.nullable is True
    assert telegram_id.server_default is None

    first_name = table.c.first_name
    assert isinstance(first_name.type, Text)
    assert first_name.nullable is False
    assert first_name.server_default is None

    for name in (
        "username",
        "last_name",
        "phone",
        "phone_normalized",
        "language_code",
    ):
        column = table.c[name]
        assert isinstance(column.type, Text)
        assert column.nullable is True
        assert column.server_default is None


def test_admin_users_columns() -> None:
    table = _table("admin_users")
    telegram_id = table.c.telegram_id
    assert isinstance(telegram_id.type, BigInteger)
    assert telegram_id.nullable is True
    assert telegram_id.server_default is None

    for name in ("login", "password_hash", "role"):
        column = table.c[name]
        assert isinstance(column.type, Text)
        assert column.nullable is False
        assert column.server_default is None

    is_active = table.c.is_active
    assert isinstance(is_active.type, Boolean)
    assert is_active.nullable is False
    assert is_active.server_default is not None


def test_constraint_names() -> None:
    expected = {
        "clients": {
            "pk_clients",
            "uq_clients_telegram_id",
            "uq_clients_phone_normalized",
        },
        "admin_users": {
            "pk_admin_users",
            "uq_admin_users_telegram_id",
            "uq_admin_users_login",
            "ck_admin_users_role",
        },
    }
    for table_name, names in expected.items():
        table = _table(table_name)
        assert {constraint.name for constraint in table.constraints} == names


def test_unique_constraints() -> None:
    clients = _table("clients")
    client_uniques = {
        tuple(column.name for column in constraint.columns)
        for constraint in clients.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    assert client_uniques == {("telegram_id",), ("phone_normalized",)}

    admins = _table("admin_users")
    admin_uniques = {
        tuple(column.name for column in constraint.columns)
        for constraint in admins.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    assert admin_uniques == {("telegram_id",), ("login",)}


def test_role_check_uses_approved_admin_roles() -> None:
    admin_checks = [
        constraint
        for constraint in _table("admin_users").constraints
        if isinstance(constraint, CheckConstraint)
    ]
    assert len(admin_checks) == 1
    check = admin_checks[0]
    assert check.name == "ck_admin_users_role"
    sqltext = str(check.sqltext)
    values = {member.value for member in AdminRole}
    assert values == {"owner", "admin"}
    for value in values:
        assert f"'{value}'" in sqltext
    assert "superadmin" not in sqltext


def test_no_extra_constraints_indexes_or_foreign_keys() -> None:
    clients = _table("clients")
    assert not any(
        isinstance(constraint, CheckConstraint) for constraint in clients.constraints
    )
    for table_name in PHASE3_TABLES:
        table = _table(table_name)
        assert not any(
            isinstance(constraint, ForeignKeyConstraint)
            for constraint in table.constraints
        )
        assert table.foreign_keys == set()
        assert table.indexes == set()
