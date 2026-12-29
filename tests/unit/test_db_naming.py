"""Unit tests for naming convention, identifier limits and CHECK helpers."""

from __future__ import annotations

from enum import StrEnum

import pytest
from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    PrimaryKeyConstraint,
    String,
    Table,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint, TSTZRANGE
from sqlalchemy.exc import InvalidRequestError

import app.db.models  # noqa: F401
from app.db.base import NAMING_CONVENTION, Base
from app.db.constraints import (
    MAX_IDENTIFIER_BYTES,
    check_in,
    check_name,
    ensure_identifier,
    exclude_name,
    validate_metadata_identifiers,
)
from app.domain.statuses import RequestStatus


def _valid_metadata() -> MetaData:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    Table(
        "parents",
        metadata,
        Column("id", Integer, primary_key=True),
    )

    Table(
        "children",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("parent_id", Integer),
        Column("code", String),
        Column("status", String),
        Column("a", String),
        Column("b", String),
        ForeignKeyConstraint(["parent_id"], ["parents.id"]),
        UniqueConstraint("a", "b"),
        check_in("status", RequestStatus, table="children", rule="status"),
        Index(
            "uq_children_partial_code",
            "code",
            unique=True,
            postgresql_where=text("code IS NOT NULL"),
        ),
    )

    Table(
        "items",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("created_at", DateTime(timezone=True)),
        Index(None, "created_at"),
    )

    Table(
        "reservations",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("unit_id", Integer),
        Column("period", TSTZRANGE()),
        Column("released_at", DateTime(timezone=True)),
        ExcludeConstraint(
            ("unit_id", "="),
            ("period", "&&"),
            name=exclude_name("reservations", "unit_period"),
            where=text("released_at IS NULL"),
        ),
    )

    return metadata


def test_naming_convention_has_expected_templates() -> None:
    assert NAMING_CONVENTION == {
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }


def test_valid_metadata_passes_validation() -> None:
    metadata = _valid_metadata()

    validate_metadata_identifiers(metadata)

    children = metadata.tables["children"]
    names = {constraint.name for constraint in children.constraints}
    assert names == {
        "pk_children",
        "fk_children_parent_id_parents",
        "uq_children_a_b",
        "ck_children_status",
    }
    assert {index.name for index in children.indexes} == {"uq_children_partial_code"}
    assert {index.name for index in metadata.tables["items"].indexes} == {
        "ix_items_created_at"
    }
    reservations = metadata.tables["reservations"]
    assert {c.name for c in reservations.constraints} == {
        "pk_reservations",
        "ex_reservations_unit_period",
    }


def test_empty_metadata_passes_validation() -> None:
    validate_metadata_identifiers(MetaData())


def test_base_metadata_contains_all_registered_phase_tables() -> None:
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
    assert "request_payment_summary" not in Base.metadata.tables
    validate_metadata_identifiers(Base.metadata)


def test_check_name_builds_full_name_without_double_prefix() -> None:
    assert check_name("requests", "status") == "ck_requests_status"


def test_check_name_rejects_repeated_prefix() -> None:
    with pytest.raises(ValueError, match="must not repeat the ck_ prefix"):
        check_name("requests", "ck_status")


@pytest.mark.parametrize("table", ["", "Requests", "two words", "requests;drop"])
def test_check_name_rejects_unsafe_table(table: str) -> None:
    with pytest.raises(ValueError):
        check_name(table, "status")


def test_exclude_name_builds_full_name_without_double_prefix() -> None:
    assert (
        exclude_name("motorcycle_reservations", "unit_period")
        == "ex_motorcycle_reservations_unit_period"
    )


def test_exclude_name_rejects_repeated_prefix() -> None:
    with pytest.raises(ValueError, match="must not repeat the ex_ prefix"):
        exclude_name("motorcycle_reservations", "ex_unit_period")


@pytest.mark.parametrize("name", ["", "has space", 'quoted"', "semi;", "UPPER", "1abc", "a.b", "a-b", "a\n"])
def test_ensure_identifier_rejects_unsafe_names(name: str) -> None:
    with pytest.raises(ValueError):
        ensure_identifier(name)


@pytest.mark.parametrize("name", [None, 123])
def test_ensure_identifier_rejects_non_strings(name: object) -> None:
    with pytest.raises(ValueError):
        ensure_identifier(name)  # type: ignore[arg-type]


def test_ensure_identifier_accepts_63_bytes() -> None:
    name = "a" * MAX_IDENTIFIER_BYTES

    assert ensure_identifier(name) == name


def test_ensure_identifier_rejects_64_bytes() -> None:
    name = "a" * (MAX_IDENTIFIER_BYTES + 1)

    with pytest.raises(ValueError, match="63 bytes"):
        ensure_identifier(name)


def test_ensure_identifier_counts_bytes_not_characters() -> None:
    # 32 Cyrillic characters = 64 bytes in UTF-8.
    name = "я" * 32

    with pytest.raises(ValueError, match="63 bytes"):
        ensure_identifier(name)


def test_check_in_builds_constraint_with_full_name() -> None:
    constraint = check_in(
        "status",
        RequestStatus,
        table="requests",
        rule="status",
        name="ck_requests_status",
    )

    assert constraint.name == "ck_requests_status"
    assert constraint.sqltext.text == (
        "status IN ('new', 'pending_confirmation', 'confirmed', "
        "'rejected', 'cancelled')"
    )


def test_check_in_generates_name_when_not_passed() -> None:
    constraint = check_in("status", RequestStatus, table="requests", rule="status")

    assert constraint.name == "ck_requests_status"


@pytest.mark.parametrize(
    "name",
    [
        "status",
        "ck_requests_other",
        "ck_requests_ck_requests_status",
        "ck_children_status",
        "CK_REQUESTS_STATUS",
    ],
)
def test_check_in_rejects_wrong_name(name: str) -> None:
    with pytest.raises(ValueError, match="CHECK name must be"):
        check_in(
            "status",
            RequestStatus,
            table="requests",
            rule="status",
            name=name,
        )


@pytest.mark.parametrize(
    "column",
    [
        "",
        "status; DROP TABLE requests",
        "status, id",
        "status)",
        "status--",
        '"status"',
        "requests.status",
        "status OR 1=1",
    ],
)
def test_check_in_rejects_unsafe_column(column: str) -> None:
    with pytest.raises(ValueError):
        check_in(column, RequestStatus, table="requests", rule="status")


def test_check_in_rejects_non_strenum() -> None:
    with pytest.raises(TypeError, match="StrEnum"):
        check_in("status", str, table="requests", rule="status")  # type: ignore[arg-type]


def test_check_in_rejects_unsafe_enum_value() -> None:
    class UnsafeEnum(StrEnum):
        BAD = "x'); DROP TABLE requests; --"

    with pytest.raises(ValueError, match="unsafe enum value"):
        check_in("status", UnsafeEnum, table="requests", rule="status")


def test_check_constraint_requires_explicit_name_under_convention() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)

    with pytest.raises(
        InvalidRequestError,
        match="requires that constraint is explicitly named",
    ):
        Table(
            "t",
            metadata,
            Column("x", Integer),
            CheckConstraint("x > 0"),
        )


def test_validator_rejects_wrong_check_table_prefix() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "t",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("x", Integer),
        CheckConstraint("x > 0", name="ck_other_x"),
    )

    with pytest.raises(ValueError, match="must be named ck_t_"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_double_check_prefix() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "t",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("x", Integer),
        CheckConstraint("x > 0", name="ck_t_ck_x"),
    )

    with pytest.raises(ValueError, match="repeats the ck_ prefix"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_wrong_exclude_prefix() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "t",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("unit_id", Integer),
        Column("period", TSTZRANGE()),
        ExcludeConstraint(
            ("unit_id", "="),
            ("period", "&&"),
            name="ex_other_unit_period",
        ),
    )

    with pytest.raises(ValueError, match="must be named ex_t_"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_wrong_primary_key_name() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "t",
        metadata,
        Column("id", Integer),
        PrimaryKeyConstraint("id", name="wrong"),
    )

    with pytest.raises(ValueError, match="PRIMARY KEY"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_wrong_foreign_key_name() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table("parents", metadata, Column("id", Integer, primary_key=True))
    Table(
        "children",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("parent_id", Integer),
        ForeignKeyConstraint(["parent_id"], ["parents.id"], name="wrong"),
    )

    with pytest.raises(ValueError, match="FOREIGN KEY"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_composite_foreign_key() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "parents",
        metadata,
        Column("x", Integer),
        Column("y", Integer),
    )
    Table(
        "children",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("a", Integer),
        Column("b", Integer),
        ForeignKeyConstraint(["a", "b"], ["parents.x", "parents.y"]),
    )

    with pytest.raises(ValueError, match="composite foreign keys"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_wrong_unique_name() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "t",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("a", Integer),
        Column("b", Integer),
        UniqueConstraint("a", "b", name="wrong"),
    )

    with pytest.raises(ValueError, match="UNIQUE constraint"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_wrong_index_name() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "t",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("x", Integer),
        Index("ix_wrong", "x"),
    )

    with pytest.raises(ValueError, match="index"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_unique_index_without_partial_predicate() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "t",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("x", Integer),
        Index("uq_t_x_rule", "x", unique=True),
    )

    with pytest.raises(ValueError, match="postgresql_where predicate"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_unique_index_with_ix_name() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "t",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("x", Integer),
        Index(
            "ix_t_x",
            "x",
            unique=True,
            postgresql_where=text("x IS NOT NULL"),
        ),
    )

    with pytest.raises(ValueError, match="unique index"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_expression_index() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    table = Table(
        "t",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("x", String),
    )
    Index("ix_t_lower_x", func.lower(table.c.x))

    with pytest.raises(ValueError, match="expression indexes"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_too_long_generated_name() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "t" * 61,
        metadata,
        Column("id", Integer, primary_key=True),
    )

    with pytest.raises(ValueError, match="63 bytes"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_duplicate_constraint_names_on_table() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "t",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("x", Integer),
        CheckConstraint("x > 0", name="ck_t_x"),
        CheckConstraint("x < 10", name="ck_t_x"),
    )

    with pytest.raises(ValueError, match="duplicate constraint name"):
        validate_metadata_identifiers(metadata)


def test_validator_rejects_duplicate_index_names() -> None:
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    Table(
        "t",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("a", Integer),
        Column("b", Integer),
        Index(
            "uq_t_partial",
            "a",
            unique=True,
            postgresql_where=text("a IS NOT NULL"),
        ),
        Index(
            "uq_t_partial",
            "b",
            unique=True,
            postgresql_where=text("b IS NOT NULL"),
        ),
    )

    with pytest.raises(ValueError, match="duplicate index name"):
        validate_metadata_identifiers(metadata)
