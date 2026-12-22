"""Identifier validation and CHECK helpers for the D-087 schema.

All object names must be deterministic, safe SQL identifiers within the
PostgreSQL limit of 63 bytes. The validator inspects final names after the
naming convention has been applied, so a silent rename or truncation fails
before any DDL is emitted.
"""

from __future__ import annotations

import re
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKeyConstraint,
    Index,
    MetaData,
    PrimaryKeyConstraint,
    Table,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint

MAX_IDENTIFIER_BYTES = 63

_IDENTIFIER_RE = re.compile(r"^[a-z_][a-z0-9_]*$")
_CODE_RE = re.compile(r"^[a-z0-9_]+$")


def ensure_identifier(name: str) -> str:
    """Validate a plain SQL identifier and the PostgreSQL 63-byte limit."""
    if not isinstance(name, str) or not name:
        raise ValueError("identifier must be a non-empty string")
    if len(name.encode("utf-8")) > MAX_IDENTIFIER_BYTES:
        raise ValueError(
            f"identifier {name!r} exceeds the PostgreSQL limit of "
            f"{MAX_IDENTIFIER_BYTES} bytes"
        )
    if not _IDENTIFIER_RE.fullmatch(name):
        raise ValueError(f"identifier {name!r} is not a safe SQL identifier")
    return name


def check_name(table: str, rule: str) -> str:
    """Build and validate the full ``ck_<table>_<rule>`` identifier."""
    ensure_identifier(table)
    ensure_identifier(rule)
    if rule.startswith("ck_"):
        raise ValueError("CHECK rule must not repeat the ck_ prefix")
    return ensure_identifier(f"ck_{table}_{rule}")


def exclude_name(table: str, rule: str) -> str:
    """Build and validate the full ``ex_<table>_<rule>`` identifier."""
    ensure_identifier(table)
    ensure_identifier(rule)
    if rule.startswith("ex_"):
        raise ValueError("EXCLUDE rule must not repeat the ex_ prefix")
    return ensure_identifier(f"ex_{table}_{rule}")


def check_in(
    column: str,
    enum_cls: type[StrEnum],
    *,
    table: str,
    rule: str,
    name: str | None = None,
) -> CheckConstraint:
    """Build ``column IN (...)`` with a validated name and no SQL injection.

    ``column`` is restricted to a plain SQL identifier. ``name``, when passed,
    must be the complete ``ck_<table>_<rule>`` name; it is never prefixed again.
    """
    ensure_identifier(column)
    if not (isinstance(enum_cls, type) and issubclass(enum_cls, StrEnum)):
        raise TypeError("enum_cls must be a StrEnum subclass")

    expected = check_name(table, rule)
    if name is not None and name != expected:
        raise ValueError(f"CHECK name must be {expected!r}, got {name!r}")

    values: list[str] = []
    for member in enum_cls:
        if not isinstance(member.value, str) or not _CODE_RE.fullmatch(member.value):
            raise ValueError(f"unsafe enum value {member.value!r}")
        values.append(f"'{member.value}'")

    return CheckConstraint(
        f"{column} IN ({', '.join(values)})",
        name=expected,
    )


def validate_metadata_identifiers(metadata: MetaData) -> None:
    """Fail fast on unsafe, too long or non-deterministic object names.

    Checks final names of tables, columns, PK, FK, UNIQUE, indexes, CHECK and
    EXCLUDE constraints. Auto-generated names must match the naming convention
    exactly; explicit CHECK/EXCLUDE names must follow ``ck_<table>_<rule>`` /
    ``ex_<table>_<rule>``.
    """
    index_names: set[str] = set()

    for table in metadata.tables.values():
        ensure_identifier(table.name)
        for column in table.columns:
            ensure_identifier(column.name)

        constraint_names: set[str] = set()
        _check_primary_key(table, constraint_names)

        for constraint in table.constraints:
            if isinstance(constraint, PrimaryKeyConstraint):
                continue
            if isinstance(constraint, ForeignKeyConstraint):
                _check_foreign_key(table, constraint, constraint_names)
            elif isinstance(constraint, ExcludeConstraint):
                _check_exclude(table, constraint, constraint_names)
            elif isinstance(constraint, UniqueConstraint):
                _check_unique(table, constraint, constraint_names)
            elif isinstance(constraint, CheckConstraint):
                _check_check(table, constraint, constraint_names)

        for index in table.indexes:
            _check_index(table, index, index_names)


def _expect_name(
    actual: str | None,
    expected: str,
    kind: str,
    table: Table,
) -> None:
    if actual != expected:
        raise ValueError(
            f"{kind} on table {table.name!r} must be named {expected!r}, "
            f"got {actual!r}"
        )


def _remember(seen: set[str], name: str, kind: str, table: Table) -> None:
    if name in seen:
        raise ValueError(f"duplicate {kind} name {name!r} on table {table.name!r}")
    seen.add(name)


def _column_names(columns) -> list[str]:
    names: list[str] = []
    for column in columns:
        if not isinstance(column, Column):
            raise ValueError("expression columns are not used in D-087 constraints")
        names.append(column.name)
    if not names:
        raise ValueError("constraint has no columns")
    return names


def _check_primary_key(table: Table, names: set[str]) -> None:
    primary_key = table.primary_key
    if not primary_key.columns:
        return
    expected = f"pk_{table.name}"
    ensure_identifier(expected)
    _expect_name(primary_key.name, expected, "PRIMARY KEY", table)
    _remember(names, expected, "constraint", table)


def _check_foreign_key(
    table: Table,
    constraint: ForeignKeyConstraint,
    names: set[str],
) -> None:
    columns = _column_names(constraint.columns)
    if len(columns) != 1:
        raise ValueError(
            f"composite foreign keys are not used in D-087 (table {table.name!r})"
        )
    referred_table = constraint.referred_table
    expected = f"fk_{table.name}_{columns[0]}_{referred_table.name}"
    ensure_identifier(expected)
    _expect_name(constraint.name, expected, "FOREIGN KEY", table)
    _remember(names, expected, "constraint", table)


def _check_unique(
    table: Table,
    constraint: UniqueConstraint,
    names: set[str],
) -> None:
    columns = _column_names(constraint.columns)
    expected = f"uq_{table.name}_{'_'.join(columns)}"
    ensure_identifier(expected)
    _expect_name(constraint.name, expected, "UNIQUE constraint", table)
    _remember(names, expected, "constraint", table)


def _check_check(
    table: Table,
    constraint: CheckConstraint,
    names: set[str],
) -> None:
    name = ensure_identifier(constraint.name)  # type: ignore[arg-type]
    prefix = f"ck_{table.name}_"
    if not name.startswith(prefix):
        raise ValueError(
            f"CHECK constraint on table {table.name!r} must be named "
            f"{prefix}<rule>, got {name!r}"
        )
    if name.startswith(f"{prefix}ck_"):
        raise ValueError(f"CHECK constraint name {name!r} repeats the ck_ prefix")
    rule = name[len(prefix):]
    if not rule or not _IDENTIFIER_RE.fullmatch(rule):
        raise ValueError(f"CHECK constraint name {name!r} has an invalid rule part")
    _remember(names, name, "constraint", table)


def _check_exclude(
    table: Table,
    constraint: ExcludeConstraint,
    names: set[str],
) -> None:
    name = ensure_identifier(constraint.name)  # type: ignore[arg-type]
    prefix = f"ex_{table.name}_"
    if not name.startswith(prefix):
        raise ValueError(
            f"EXCLUDE constraint on table {table.name!r} must be named "
            f"{prefix}<rule>, got {name!r}"
        )
    if name.startswith(f"{prefix}ex_"):
        raise ValueError(f"EXCLUDE constraint name {name!r} repeats the ex_ prefix")
    rule = name[len(prefix):]
    if not rule or not _IDENTIFIER_RE.fullmatch(rule):
        raise ValueError(f"EXCLUDE constraint name {name!r} has an invalid rule part")
    _remember(names, name, "constraint", table)


def _expression_names(expressions) -> list[str]:
    names: list[str] = []
    for expression in expressions:
        if not isinstance(expression, Column):
            raise ValueError("expression indexes are not used in D-087")
        names.append(expression.name)
    if not names:
        raise ValueError("index has no columns")
    return names


def _check_index(table: Table, index: Index, index_names: set[str]) -> None:
    if index.name is None:
        raise ValueError(f"index on table {table.name!r} must have an explicit name")
    name = ensure_identifier(index.name)
    columns = _expression_names(index.expressions)

    if index.unique:
        prefix = f"uq_{table.name}_"
        if not name.startswith(prefix):
            raise ValueError(
                f"unique index on table {table.name!r} must be named "
                f"{prefix}<rule>, got {name!r}"
            )
        if name.startswith(f"{prefix}uq_"):
            raise ValueError(f"index name {name!r} repeats the uq_ prefix")
        rule = name[len(prefix):]
        if not rule or not _IDENTIFIER_RE.fullmatch(rule):
            raise ValueError(f"index name {name!r} has an invalid rule part")
        if index.dialect_options["postgresql"].get("where") is None:
            raise ValueError(
                f"partial unique index {name!r} on table {table.name!r} "
                f"must define a postgresql_where predicate"
            )
    else:
        expected = f"ix_{table.name}_{'_'.join(columns)}"
        ensure_identifier(expected)
        _expect_name(name, expected, "index", table)

    if name in index_names:
        raise ValueError(f"duplicate index name {name!r} in metadata")
    index_names.add(name)
