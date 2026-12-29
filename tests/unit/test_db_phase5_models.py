"""Unit tests for the four D-087 Phase 5 ORM tables."""

from __future__ import annotations

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint, TSTZRANGE

import app.db.models  # noqa: F401
from app.db.base import Base
from app.db.constraints import validate_metadata_identifiers
from app.domain.statuses import BookingStatus, CalendarEntryType
from app.domain import transitions

PHASE5_TABLES = {
    "bookings",
    "calendar_entries",
    "motorcycle_reservations",
    "booking_status_history",
}

EXPECTED_COLUMNS = {
    "bookings": {
        "id",
        "request_id",
        "paid_start",
        "paid_end",
        "status",
        "confirmed_by",
        "confirmed_at",
        "created_at",
        "updated_at",
    },
    "calendar_entries": {
        "id",
        "entry_type",
        "request_id",
        "booking_id",
        "location_id",
        "start_at",
        "end_at",
        "status",
        "created_at",
        "updated_at",
    },
    "motorcycle_reservations": {
        "id",
        "unit_id",
        "period",
        "source_type",
        "booking_id",
        "calendar_entry_id",
        "released_at",
        "created_at",
    },
    "booking_status_history": {
        "id",
        "booking_id",
        "from_status",
        "to_status",
        "changed_at",
        "changed_by_admin_id",
        "comment",
    },
}

EXPECTED_INDEXES = {
    "bookings": {},
    "calendar_entries": {
        "ix_calendar_entries_request_id": ("request_id",),
        "ix_calendar_entries_location_id_start_at": ("location_id", "start_at"),
    },
    "motorcycle_reservations": {
        "ix_motorcycle_reservations_unit_id": ("unit_id",),
        "ix_motorcycle_reservations_booking_id": ("booking_id",),
        "ix_motorcycle_reservations_calendar_entry_id": ("calendar_entry_id",),
    },
    "booking_status_history": {
        "ix_booking_status_history_booking_id_changed_at": (
            "booking_id",
            "changed_at",
        ),
        "ix_booking_status_history_changed_by_admin_id": (
            "changed_by_admin_id",
        ),
    },
}

EXPECTED_FOREIGN_KEYS = {
    "bookings": {
        "fk_bookings_request_id_requests": ("request_id", "requests"),
        "fk_bookings_confirmed_by_admin_users": ("confirmed_by", "admin_users"),
    },
    "calendar_entries": {
        "fk_calendar_entries_request_id_requests": ("request_id", "requests"),
        "fk_calendar_entries_booking_id_bookings": ("booking_id", "bookings"),
        "fk_calendar_entries_location_id_locations": ("location_id", "locations"),
    },
    "motorcycle_reservations": {
        "fk_motorcycle_reservations_unit_id_motorcycle_units": (
            "unit_id",
            "motorcycle_units",
        ),
        "fk_motorcycle_reservations_booking_id_bookings": (
            "booking_id",
            "bookings",
        ),
        "fk_motorcycle_reservations_calendar_entry_id_calendar_entries": (
            "calendar_entry_id",
            "calendar_entries",
        ),
    },
    "booking_status_history": {
        "fk_booking_status_history_booking_id_bookings": (
            "booking_id",
            "bookings",
        ),
        "fk_booking_status_history_changed_by_admin_id_admin_users": (
            "changed_by_admin_id",
            "admin_users",
        ),
    },
}


def _table(name: str):
    return Base.metadata.tables[name]


def test_metadata_has_exactly_twenty_eight_valid_tables() -> None:
    assert len(Base.metadata.tables) == 28
    assert PHASE5_TABLES <= set(Base.metadata.tables)
    validate_metadata_identifiers(Base.metadata)


def test_phase_5_column_sets_are_exact() -> None:
    for table_name, expected in EXPECTED_COLUMNS.items():
        assert set(_table(table_name).columns.keys()) == expected


def test_uuid_primary_keys_are_python_generated() -> None:
    for table_name in PHASE5_TABLES:
        column = _table(table_name).c.id
        assert isinstance(column.type, Uuid)
        assert column.primary_key is True
        assert column.nullable is False
        assert column.server_default is None
        assert column.default is not None


def test_timestamp_columns_are_timezone_aware() -> None:
    for table_name in ("bookings", "calendar_entries"):
        for name in ("created_at", "updated_at"):
            column = _table(table_name).c[name]
            assert isinstance(column.type, DateTime)
            assert column.type.timezone is True
            assert column.nullable is False
            assert column.server_default is not None
        assert _table(table_name).c.updated_at.onupdate is not None

    created_at = _table("motorcycle_reservations").c.created_at
    assert isinstance(created_at.type, DateTime)
    assert created_at.type.timezone is True
    assert created_at.nullable is False
    assert created_at.server_default is not None

    changed_at = _table("booking_status_history").c.changed_at
    assert isinstance(changed_at.type, DateTime)
    assert changed_at.type.timezone is True
    assert changed_at.nullable is False
    assert changed_at.server_default is not None
    assert changed_at.onupdate is None


def test_bookings_columns_types_and_nullability() -> None:
    table = _table("bookings")
    assert isinstance(table.c.request_id.type, Uuid)
    assert table.c.request_id.nullable is False
    for name in ("paid_start", "paid_end"):
        assert isinstance(table.c[name].type, DateTime)
        assert table.c[name].type.timezone is True
        assert table.c[name].nullable is False
    assert isinstance(table.c.status.type, Text)
    assert table.c.status.nullable is False
    assert isinstance(table.c.confirmed_by.type, Uuid)
    assert table.c.confirmed_by.nullable is True
    assert isinstance(table.c.confirmed_at.type, DateTime)
    assert table.c.confirmed_at.type.timezone is True
    assert table.c.confirmed_at.nullable is True


def test_bookings_constraints() -> None:
    table = _table("bookings")
    checks = {
        c.name: str(c.sqltext)
        for c in table.constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {
        "ck_bookings_paid_end_after_start",
        "ck_bookings_status",
    }
    assert "paid_end > paid_start" in checks[
        "ck_bookings_paid_end_after_start"
    ]
    for value in BookingStatus:
        assert f"'{value.value}'" in checks["ck_bookings_status"]

    unique = {
        c.name: tuple(column.name for column in c.columns)
        for c in table.constraints
        if isinstance(c, UniqueConstraint)
    }
    assert unique == {"uq_bookings_request_id": ("request_id",)}


def test_calendar_entries_columns_types_and_nullability() -> None:
    table = _table("calendar_entries")
    assert isinstance(table.c.entry_type.type, Text)
    assert table.c.entry_type.nullable is False
    for name in ("request_id", "booking_id"):
        assert isinstance(table.c[name].type, Uuid)
        assert table.c[name].nullable is True
    assert isinstance(table.c.location_id.type, Uuid)
    assert table.c.location_id.nullable is False
    for name in ("start_at", "end_at"):
        assert isinstance(table.c[name].type, DateTime)
        assert table.c[name].type.timezone is True
        assert table.c[name].nullable is True
    assert isinstance(table.c.status.type, Text)
    assert table.c.status.nullable is False


def test_calendar_entries_constraints() -> None:
    table = _table("calendar_entries")
    checks = {
        c.name: str(c.sqltext)
        for c in table.constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {
        "ck_calendar_entries_entry_type",
        "ck_calendar_entries_status",
        "ck_calendar_entries_type_links",
        "ck_calendar_entries_time_bounds_paired",
        "ck_calendar_entries_end_after_start",
    }
    for value in CalendarEntryType:
        assert f"'{value.value}'" in checks[
            "ck_calendar_entries_entry_type"
        ]
    for value in BookingStatus:
        assert f"'{value.value}'" in checks["ck_calendar_entries_status"]

    links = checks["ck_calendar_entries_type_links"]
    assert "enduro_booking" in links
    assert "request_id IS NOT NULL" in links
    assert "booking_id IS NOT NULL" in links
    assert "service_visit" in links
    assert "booking_id IS NULL" in links
    assert "manual_note" in links
    assert "manual_unit_block" in links
    assert "start_at IS NULL AND end_at IS NULL" in checks[
        "ck_calendar_entries_time_bounds_paired"
    ]
    assert "start_at IS NOT NULL AND end_at IS NOT NULL" in checks[
        "ck_calendar_entries_time_bounds_paired"
    ]
    assert "end_at > start_at" in checks[
        "ck_calendar_entries_end_after_start"
    ]

    unique = {
        c.name: tuple(column.name for column in c.columns)
        for c in table.constraints
        if isinstance(c, UniqueConstraint)
    }
    assert unique == {"uq_calendar_entries_booking_id": ("booking_id",)}


def test_motorcycle_reservations_columns_types_and_nullability() -> None:
    table = _table("motorcycle_reservations")
    assert isinstance(table.c.unit_id.type, Uuid)
    assert table.c.unit_id.nullable is False
    assert isinstance(table.c.period.type, TSTZRANGE)
    assert table.c.period.nullable is False
    assert isinstance(table.c.source_type.type, Text)
    assert table.c.source_type.nullable is False
    for name in ("booking_id", "calendar_entry_id"):
        assert isinstance(table.c[name].type, Uuid)
        assert table.c[name].nullable is True
    assert isinstance(table.c.released_at.type, DateTime)
    assert table.c.released_at.type.timezone is True
    assert table.c.released_at.nullable is True


def test_motorcycle_reservations_constraints_and_exclude() -> None:
    table = _table("motorcycle_reservations")
    checks = {
        c.name: str(c.sqltext)
        for c in table.constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {
        "ck_motorcycle_reservations_source_type",
        "ck_motorcycle_reservations_source_links",
        "ck_motorcycle_reservations_period_nonempty_half_open",
    }
    assert "enduro_booking" in checks[
        "ck_motorcycle_reservations_source_type"
    ]
    assert "manual_block" in checks[
        "ck_motorcycle_reservations_source_type"
    ]
    links = checks["ck_motorcycle_reservations_source_links"]
    assert "enduro_booking" in links
    assert "booking_id IS NOT NULL" in links
    assert "calendar_entry_id IS NULL" in links
    assert "manual_block" in links
    assert "calendar_entry_id IS NOT NULL" in links
    assert "booking_id IS NULL" in links
    period = checks["ck_motorcycle_reservations_period_nonempty_half_open"]
    assert "NOT isempty(period)" in period
    assert "lower_inc(period)" in period
    assert "NOT upper_inc(period)" in period

    excludes = [
        c for c in table.constraints if isinstance(c, ExcludeConstraint)
    ]
    assert len(excludes) == 1
    exclude = excludes[0]
    assert exclude.name == "ex_motorcycle_reservations_unit_period"
    assert exclude.using == "gist"
    assert str(exclude.where) == "released_at IS NULL"
    rendered = [
        (str(exclude._render_exprs[index][0]), exclude._render_exprs[index][2])
        for index in range(len(exclude._render_exprs))
    ]
    assert rendered == [
        ("motorcycle_reservations.unit_id", "="),
        ("motorcycle_reservations.period", "&&"),
    ]


def test_booking_status_history_columns_and_constraints() -> None:
    table = _table("booking_status_history")
    assert isinstance(table.c.booking_id.type, Uuid)
    assert table.c.booking_id.nullable is False
    assert isinstance(table.c.from_status.type, Text)
    assert table.c.from_status.nullable is True
    assert isinstance(table.c.to_status.type, Text)
    assert table.c.to_status.nullable is False
    assert isinstance(table.c.changed_by_admin_id.type, Uuid)
    assert table.c.changed_by_admin_id.nullable is True
    assert isinstance(table.c.comment.type, Text)
    assert table.c.comment.nullable is True

    checks = {
        c.name: str(c.sqltext)
        for c in table.constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {
        "ck_booking_status_history_from_status",
        "ck_booking_status_history_to_status",
    }
    for value in BookingStatus:
        assert f"'{value.value}'" in checks[
            "ck_booking_status_history_to_status"
        ]
        assert f"'{value.value}'" in checks[
            "ck_booking_status_history_from_status"
        ]
    assert "from_status IS NULL" in checks[
        "ck_booking_status_history_from_status"
    ]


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


def test_expected_indexes_are_explicit_and_not_duplicated() -> None:
    for table_name, expected in EXPECTED_INDEXES.items():
        table = _table(table_name)
        actual = {
            index.name: tuple(column.name for column in index.columns)
            for index in table.indexes
        }
        assert actual == expected
        assert all(isinstance(index, Index) for index in table.indexes)

    reservations = _table("motorcycle_reservations")
    partial = {
        index.name: str(index.dialect_options["postgresql"]["where"])
        for index in reservations.indexes
        if index.dialect_options["postgresql"].get("where") is not None
    }
    assert partial == {
        "ix_motorcycle_reservations_booking_id": "booking_id IS NOT NULL",
        "ix_motorcycle_reservations_calendar_entry_id": (
            "calendar_entry_id IS NOT NULL"
        ),
    }

    assert not any(
        index.name == "ix_bookings_request_id"
        for index in _table("bookings").indexes
    )
    assert not any(
        index.name == "ix_calendar_entries_booking_id"
        for index in _table("calendar_entries").indexes
    )


def test_required_constraint_names_are_present() -> None:
    expected = {
        "bookings": {
            "pk_bookings",
            "uq_bookings_request_id",
            "fk_bookings_request_id_requests",
            "fk_bookings_confirmed_by_admin_users",
            "ck_bookings_paid_end_after_start",
            "ck_bookings_status",
        },
        "calendar_entries": {
            "pk_calendar_entries",
            "uq_calendar_entries_booking_id",
            "fk_calendar_entries_request_id_requests",
            "fk_calendar_entries_booking_id_bookings",
            "fk_calendar_entries_location_id_locations",
            "ck_calendar_entries_entry_type",
            "ck_calendar_entries_status",
            "ck_calendar_entries_type_links",
            "ck_calendar_entries_time_bounds_paired",
            "ck_calendar_entries_end_after_start",
        },
        "motorcycle_reservations": {
            "pk_motorcycle_reservations",
            "fk_motorcycle_reservations_unit_id_motorcycle_units",
            "fk_motorcycle_reservations_booking_id_bookings",
            "fk_motorcycle_reservations_calendar_entry_id_calendar_entries",
            "ck_motorcycle_reservations_source_type",
            "ck_motorcycle_reservations_source_links",
            "ck_motorcycle_reservations_period_nonempty_half_open",
            "ex_motorcycle_reservations_unit_period",
        },
        "booking_status_history": {
            "pk_booking_status_history",
            "fk_booking_status_history_booking_id_bookings",
            "fk_booking_status_history_changed_by_admin_id_admin_users",
            "ck_booking_status_history_from_status",
            "ck_booking_status_history_to_status",
        },
    }
    for table_name, names in expected.items():
        assert {c.name for c in _table(table_name).constraints} == names


def test_no_booking_status_transition_matrix_is_added() -> None:
    assert not hasattr(transitions, "BOOKING_STATUS_TRANSITIONS")
