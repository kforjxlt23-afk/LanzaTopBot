"""Integration tests for the D-087 Phase 3 migration and PostgreSQL constraints."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

PHASE2_TABLES = {
    "locations",
    "sources",
    "motorcycle_models",
    "motorcycle_model_images",
    "motorcycle_units",
}

PHASE3_TABLES = {"clients", "admin_users"}

PHASE4_TABLES = {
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
}

PHASE5_TABLES = {
    "bookings",
    "calendar_entries",
    "motorcycle_reservations",
    "booking_status_history",
}

PHASE6_TABLES = {
    "request_finance_history",
    "payments",
    "payment_history",
    "payment_refunds",
    "payment_refund_history",
    "receipts",
    "receipt_group_history",
}


def _fetchall(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> list[tuple]:
    async def fetch() -> list[tuple]:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                result = await connection.execute(text(statement), params or {})
                return [tuple(row) for row in result]
        finally:
            await engine.dispose()

    return asyncio.run(fetch())


def _execute(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> None:
    async def run() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                await connection.execute(text(statement), params or {})
        finally:
            await engine.dispose()

    asyncio.run(run())


def _expect_integrity_error(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> IntegrityError:
    async def run() -> IntegrityError:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            try:
                async with engine.begin() as connection:
                    await connection.execute(text(statement), params or {})
            except IntegrityError as exc:
                return exc
        finally:
            await engine.dispose()
        raise AssertionError(f"Expected IntegrityError for: {statement}")

    return asyncio.run(run())


def _text(value: object) -> str:
    if isinstance(value, bytes):
        return value.decode()
    return str(value)


def test_phase_3_tables_columns_and_defaults(migrated_database_url: URL) -> None:
    tables = {
        row[0]
        for row in _fetchall(
            migrated_database_url,
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'",
        )
    }
    assert tables == (
        PHASE2_TABLES
        | PHASE3_TABLES
        | PHASE4_TABLES
        | PHASE5_TABLES
        | PHASE6_TABLES
        | {"alembic_version"}
    )

    columns = _fetchall(
        migrated_database_url,
        """
        SELECT table_name, column_name, data_type, is_nullable, column_default
        FROM information_schema.columns
        WHERE table_schema = 'public'
        """,
    )
    by_table: dict[str, dict[str, tuple]] = {}
    for row in columns:
        if row[0] in PHASE3_TABLES:
            by_table.setdefault(row[0], {})[row[1]] = row

    assert set(by_table["clients"]) == {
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
    }
    assert set(by_table["admin_users"]) == {
        "id",
        "telegram_id",
        "login",
        "password_hash",
        "role",
        "is_active",
        "created_at",
        "updated_at",
    }

    expected_clients = {
        "id": ("uuid", "NO"),
        "telegram_id": ("bigint", "YES"),
        "username": ("text", "YES"),
        "first_name": ("text", "NO"),
        "last_name": ("text", "YES"),
        "phone": ("text", "YES"),
        "phone_normalized": ("text", "YES"),
        "language_code": ("text", "YES"),
        "created_at": ("timestamp with time zone", "NO"),
        "updated_at": ("timestamp with time zone", "NO"),
    }
    for name, (data_type, nullable) in expected_clients.items():
        column = by_table["clients"][name]
        assert column[2] == data_type
        assert column[3] == nullable

    expected_admins = {
        "id": ("uuid", "NO"),
        "telegram_id": ("bigint", "YES"),
        "login": ("text", "NO"),
        "password_hash": ("text", "NO"),
        "role": ("text", "NO"),
        "is_active": ("boolean", "NO"),
        "created_at": ("timestamp with time zone", "NO"),
        "updated_at": ("timestamp with time zone", "NO"),
    }
    for name, (data_type, nullable) in expected_admins.items():
        column = by_table["admin_users"][name]
        assert column[2] == data_type
        assert column[3] == nullable

    for table_name in PHASE3_TABLES:
        assert by_table[table_name]["id"][4] is None
        for timestamp_name in ("created_at", "updated_at"):
            default = by_table[table_name][timestamp_name][4]
            assert default is not None
            assert "now()" in default.lower()

    for name in (
        "telegram_id",
        "username",
        "last_name",
        "phone",
        "phone_normalized",
        "language_code",
    ):
        assert by_table["clients"][name][4] is None
    assert by_table["clients"]["first_name"][4] is None

    for name in ("telegram_id", "login", "password_hash", "role"):
        assert by_table["admin_users"][name][4] is None
    is_active_default = by_table["admin_users"]["is_active"][4]
    assert is_active_default is not None
    assert "true" in is_active_default.lower()


def test_phase_3_constraints_and_indexes(migrated_database_url: URL) -> None:
    constraints = _fetchall(
        migrated_database_url,
        """
        SELECT conrelid::regclass::text, conname, contype,
               pg_get_constraintdef(oid)
        FROM pg_constraint
        WHERE connamespace = 'public'::regnamespace
        """,
    )
    by_table: dict[str, dict[str, tuple[str, str | None]]] = {}
    for table, name, kind, definition in constraints:
        if table in PHASE3_TABLES:
            by_table.setdefault(table, {})[name] = (_text(kind), definition)

    assert set(by_table["clients"]) == {
        "pk_clients",
        "uq_clients_telegram_id",
        "uq_clients_phone_normalized",
    }
    assert set(by_table["admin_users"]) == {
        "pk_admin_users",
        "uq_admin_users_telegram_id",
        "uq_admin_users_login",
        "ck_admin_users_role",
    }

    assert {kind for kind, _ in by_table["clients"].values()} == {"p", "u"}
    assert {kind for kind, _ in by_table["admin_users"].values()} == {"p", "u", "c"}
    for table in PHASE3_TABLES:
        assert all(kind != "f" for kind, _ in by_table[table].values())

    role_definition = by_table["admin_users"]["ck_admin_users_role"][1]
    assert role_definition is not None
    assert "owner" in role_definition
    assert "admin" in role_definition
    assert "superadmin" not in role_definition

    indexes = {
        (row[0], row[1]): row[2]
        for row in _fetchall(
            migrated_database_url,
            """
            SELECT tablename, indexname, indexdef
            FROM pg_indexes
            WHERE schemaname = 'public'
            """,
        )
        if row[0] in PHASE3_TABLES
    }
    assert set(indexes) == {
        ("clients", "pk_clients"),
        ("clients", "uq_clients_telegram_id"),
        ("clients", "uq_clients_phone_normalized"),
        ("admin_users", "pk_admin_users"),
        ("admin_users", "uq_admin_users_telegram_id"),
        ("admin_users", "uq_admin_users_login"),
    }
    for index_definition in indexes.values():
        assert "UNIQUE INDEX" in index_definition


def test_phase_3_migration_creates_no_seed_rows(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")

    clients_count = _fetchall(fresh_database_url, "SELECT count(*) FROM clients")[0][0]
    admins_count = _fetchall(
        fresh_database_url,
        "SELECT count(*) FROM admin_users",
    )[0][0]

    assert clients_count == 0
    assert admins_count == 0


def test_clients_nullable_unique_and_required_fields(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    first_id = uuid.uuid4()
    second_id = uuid.uuid4()
    _execute(
        url,
        "INSERT INTO clients (id, first_name) VALUES (:id, 'First')",
        {"id": first_id},
    )
    _execute(
        url,
        "INSERT INTO clients (id, first_name) VALUES (:id, 'Second')",
        {"id": second_id},
    )

    # Both optional identifiers can be NULL on several rows.
    rows = _fetchall(
        url,
        """
        SELECT telegram_id, phone_normalized
        FROM clients
        ORDER BY first_name
        """,
    )
    assert rows == [(None, None), (None, None)]

    _execute(
        url,
        "UPDATE clients SET telegram_id = :telegram_id WHERE id = :id",
        {"telegram_id": 100001, "id": first_id},
    )
    _execute(
        url,
        "UPDATE clients SET phone_normalized = :phone WHERE id = :id",
        {"phone": "+79990000001", "id": second_id},
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO clients (id, first_name, telegram_id)
        VALUES (:id, 'Duplicate Telegram', :telegram_id)
        """,
        {"id": uuid.uuid4(), "telegram_id": 100001},
    )
    assert "uq_clients_telegram_id" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO clients (id, first_name, phone_normalized)
        VALUES (:id, 'Duplicate Phone', :phone)
        """,
        {"id": uuid.uuid4(), "phone": "+79990000001"},
    )
    assert "uq_clients_phone_normalized" in str(exc)

    exc = _expect_integrity_error(
        url,
        "INSERT INTO clients (id) VALUES (:id)",
        {"id": uuid.uuid4()},
    )
    assert exc is not None


def test_admin_users_constraints_and_required_fields(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    owner_id = uuid.uuid4()
    admin_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO admin_users (id, login, password_hash, role)
        VALUES (:id, 'owner', 'hash-owner', 'owner')
        """,
        {"id": owner_id},
    )
    _execute(
        url,
        """
        INSERT INTO admin_users (id, login, password_hash, role)
        VALUES (:id, 'admin', 'hash-admin', 'admin')
        """,
        {"id": admin_id},
    )

    owner_row = _fetchall(
        url,
        """
        SELECT role, is_active, created_at IS NOT NULL, updated_at IS NOT NULL
        FROM admin_users
        WHERE id = :id
        """,
        {"id": owner_id},
    )[0]
    assert owner_row == ("owner", True, True, True)
    roles = _fetchall(
        url,
        "SELECT role FROM admin_users ORDER BY login",
    )
    assert roles == [("admin",), ("owner",)]

    # Both rows have NULL telegram_id, which is allowed for a nullable UNIQUE.
    null_telegram_count = _fetchall(
        url,
        "SELECT count(*) FROM admin_users WHERE telegram_id IS NULL",
    )[0][0]
    assert null_telegram_count == 2

    _execute(
        url,
        "UPDATE admin_users SET telegram_id = :telegram_id WHERE id = :id",
        {"telegram_id": 200001, "id": owner_id},
    )
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO admin_users (id, login, password_hash, role, telegram_id)
        VALUES (:id, 'other', 'hash', 'admin', :telegram_id)
        """,
        {"id": uuid.uuid4(), "telegram_id": 200001},
    )
    assert "uq_admin_users_telegram_id" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO admin_users (id, login, password_hash, role)
        VALUES (:id, 'admin', 'hash', 'admin')
        """,
        {"id": uuid.uuid4()},
    )
    assert "uq_admin_users_login" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO admin_users (id, login, password_hash, role)
        VALUES (:id, 'bad-role', 'hash', 'superadmin')
        """,
        {"id": uuid.uuid4()},
    )
    assert "ck_admin_users_role" in str(exc)

    for statement in (
        """
        INSERT INTO admin_users (id, password_hash, role)
        VALUES (:id, 'hash', 'admin')
        """,
        """
        INSERT INTO admin_users (id, login, role)
        VALUES (:id, 'missing-hash', 'admin')
        """,
        """
        INSERT INTO admin_users (id, login, password_hash)
        VALUES (:id, 'missing-role', 'hash')
        """,
        """
        INSERT INTO admin_users (id, login, password_hash, role)
        VALUES (:id, 'null-role', 'hash', NULL)
        """,
    ):
        exc = _expect_integrity_error(url, statement, {"id": uuid.uuid4()})
        assert exc is not None
