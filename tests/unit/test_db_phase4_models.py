"""Unit tests for the ten D-087 Phase 4 ORM tables."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.schema import CreateTable

import app.db.models  # noqa: F401
from app.db.base import Base
from app.db.constraints import validate_metadata_identifiers
from app.domain.money import as_decimal
from app.domain.statuses import BikeSource, RequestDirection, RequestStatus
from app.domain.transitions import REQUEST_STATUS_TRANSITIONS, can_transition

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

EXPECTED_COLUMNS = {
    "request_number_sequences": {"year", "last_value"},
    "requests": {
        "id",
        "public_no",
        "direction",
        "source_id",
        "client_id",
        "location_id",
        "contact_name",
        "contact_phone",
        "status",
        "total_amount",
        "admin_comment",
        "created_by_admin_id",
        "created_at",
        "updated_at",
    },
    "request_drafts": {
        "id",
        "client_id",
        "direction",
        "payload",
        "created_at",
        "updated_at",
        "expires_at",
        "submitted_request_id",
        "deactivated_at",
    },
    "enduro_details": {
        "request_id",
        "format",
        "experience",
        "track_type",
        "start_at",
        "paid_hours",
    },
    "service_details": {"request_id", "description"},
    "request_participants": {
        "id",
        "request_id",
        "seq",
        "bike_source",
        "motorcycle_model_id",
        "boot_size",
        "helmet_size",
        "jersey_size",
        "pants_size",
        "glove_size",
    },
    "request_motorcycles": {
        "id",
        "request_id",
        "model_id",
        "quantity",
        "hours",
        "unit_price_snapshot",
        "weekend_applied",
        "line_total",
    },
    "request_price_lines": {
        "id",
        "request_id",
        "line_type",
        "model_id",
        "description",
        "quantity",
        "hours",
        "unit_price",
        "amount",
        "sort_order",
    },
    "request_finance": {
        "request_id",
        "prepayment_required",
        "prepayment_amount",
        "updated_at",
    },
    "request_status_history": {
        "id",
        "request_id",
        "from_status",
        "to_status",
        "changed_at",
        "changed_by_admin_id",
        "comment",
    },
}

UUID_PK_TABLES = {
    "requests",
    "request_drafts",
    "request_participants",
    "request_motorcycles",
    "request_price_lines",
    "request_status_history",
}

REQUEST_ID_PK_TABLES = {
    "enduro_details",
    "service_details",
    "request_finance",
}

EXPECTED_INDEXES = {
    "requests": {
        "ix_requests_source_id": ("source_id",),
        "ix_requests_client_id": ("client_id",),
        "ix_requests_location_id": ("location_id",),
        "ix_requests_created_by_admin_id": ("created_by_admin_id",),
        "ix_requests_status": ("status",),
        "ix_requests_created_at": ("created_at",),
    },
    "request_drafts": {
        "ix_request_drafts_client_id": ("client_id",),
        "ix_request_drafts_expires_at": ("expires_at",),
    },
    "request_participants": {
        "ix_request_participants_motorcycle_model_id": ("motorcycle_model_id",),
    },
    "request_motorcycles": {
        "ix_request_motorcycles_model_id": ("model_id",),
    },
    "request_price_lines": {
        "ix_request_price_lines_request_id": ("request_id",),
        "ix_request_price_lines_model_id": ("model_id",),
    },
    "request_status_history": {
        "ix_request_status_history_request_id_changed_at": (
            "request_id",
            "changed_at",
        ),
        "ix_request_status_history_changed_by_admin_id": (
            "changed_by_admin_id",
        ),
    },
}

EXPECTED_FOREIGN_KEYS = {
    "requests": {
        "fk_requests_source_id_sources": ("source_id", "sources"),
        "fk_requests_client_id_clients": ("client_id", "clients"),
        "fk_requests_location_id_locations": ("location_id", "locations"),
        "fk_requests_created_by_admin_id_admin_users": (
            "created_by_admin_id",
            "admin_users",
        ),
    },
    "request_drafts": {
        "fk_request_drafts_client_id_clients": ("client_id", "clients"),
        "fk_request_drafts_submitted_request_id_requests": (
            "submitted_request_id",
            "requests",
        ),
    },
    "enduro_details": {
        "fk_enduro_details_request_id_requests": ("request_id", "requests"),
    },
    "service_details": {
        "fk_service_details_request_id_requests": ("request_id", "requests"),
    },
    "request_participants": {
        "fk_request_participants_request_id_requests": ("request_id", "requests"),
        "fk_request_participants_motorcycle_model_id_motorcycle_models": (
            "motorcycle_model_id",
            "motorcycle_models",
        ),
    },
    "request_motorcycles": {
        "fk_request_motorcycles_request_id_requests": ("request_id", "requests"),
        "fk_request_motorcycles_model_id_motorcycle_models": (
            "model_id",
            "motorcycle_models",
        ),
    },
    "request_price_lines": {
        "fk_request_price_lines_request_id_requests": ("request_id", "requests"),
        "fk_request_price_lines_model_id_motorcycle_models": (
            "model_id",
            "motorcycle_models",
        ),
    },
    "request_finance": {
        "fk_request_finance_request_id_requests": ("request_id", "requests"),
    },
    "request_status_history": {
        "fk_request_status_history_request_id_requests": ("request_id", "requests"),
        "fk_request_status_history_changed_by_admin_id_admin_users": (
            "changed_by_admin_id",
            "admin_users",
        ),
    },
}


def _table(name: str):
    return Base.metadata.tables[name]


def test_metadata_has_exactly_twenty_eight_valid_tables() -> None:
    assert set(Base.metadata.tables) == PHASE4_TABLES | {
        "locations",
        "sources",
        "motorcycle_models",
        "motorcycle_model_images",
        "motorcycle_units",
        "clients",
        "admin_users",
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


def test_phase_4_column_sets_are_exact() -> None:
    for table_name, expected in EXPECTED_COLUMNS.items():
        assert set(_table(table_name).columns.keys()) == expected


def test_uuid_primary_keys_are_python_generated() -> None:
    for table_name in UUID_PK_TABLES:
        column = _table(table_name).c.id
        assert isinstance(column.type, Uuid)
        assert column.primary_key is True
        assert column.nullable is False
        assert column.server_default is None
        assert column.default is not None


def test_request_id_primary_keys_are_foreign_keys() -> None:
    for table_name in REQUEST_ID_PK_TABLES:
        column = _table(table_name).c.request_id
        assert isinstance(column.type, Uuid)
        assert column.primary_key is True
        assert column.nullable is False
        assert column.server_default is None
        assert column.default is None


def test_sequence_primary_key_is_smallint_year() -> None:
    table = _table("request_number_sequences")
    year = table.c.year
    assert isinstance(year.type, SmallInteger)
    assert year.primary_key is True
    assert year.autoincrement is False
    assert year.nullable is False
    assert year.default is None
    assert year.server_default is None
    assert "id" not in table.c
    last_value = table.c.last_value
    assert isinstance(last_value.type, Integer)
    assert last_value.nullable is False
    assert last_value.server_default is not None


def test_sequence_year_ddl_is_not_serial() -> None:
    ddl = str(
        CreateTable(_table("request_number_sequences")).compile(
            dialect=postgresql.dialect()
        )
    ).upper()

    assert "YEAR SMALLINT NOT NULL" in ddl
    assert "SERIAL" not in ddl


def test_timestamp_columns_are_timezone_aware() -> None:
    for table_name in ("requests", "request_drafts"):
        table = _table(table_name)
        for name in ("created_at", "updated_at"):
            column = table.c[name]
            assert isinstance(column.type, DateTime)
            assert column.type.timezone is True
            assert column.nullable is False
            assert column.server_default is not None
        assert column.onupdate is not None

    finance_updated_at = _table("request_finance").c.updated_at
    assert isinstance(finance_updated_at.type, DateTime)
    assert finance_updated_at.type.timezone is True
    assert finance_updated_at.nullable is False
    assert finance_updated_at.server_default is not None
    assert finance_updated_at.onupdate is not None

    changed_at = _table("request_status_history").c.changed_at
    assert isinstance(changed_at.type, DateTime)
    assert changed_at.type.timezone is True
    assert changed_at.nullable is False
    assert changed_at.server_default is not None
    assert changed_at.onupdate is None

    for table_name, name in (
        ("request_drafts", "expires_at"),
        ("request_drafts", "deactivated_at"),
        ("enduro_details", "start_at"),
    ):
        column = _table(table_name).c[name]
        assert isinstance(column.type, DateTime)
        assert column.type.timezone is True
        assert column.nullable is (name != "expires_at")


def test_requests_columns_types_nullability_and_fks() -> None:
    table = _table("requests")
    assert isinstance(table.c.public_no.type, Text)
    assert table.c.public_no.nullable is False
    assert isinstance(table.c.direction.type, Text)
    assert table.c.direction.nullable is False
    for name in ("source_id", "client_id", "location_id"):
        assert isinstance(table.c[name].type, Uuid)
        assert table.c[name].nullable is False
    assert table.c.created_by_admin_id.nullable is True
    assert table.c.created_by_admin_id.type.__class__ is Uuid
    for name in ("contact_name", "contact_phone", "admin_comment"):
        assert isinstance(table.c[name].type, Text)
        assert table.c[name].nullable is True
    assert isinstance(table.c.status.type, Text)
    assert table.c.status.nullable is False
    total_amount = table.c.total_amount
    assert isinstance(total_amount.type, Numeric)
    assert total_amount.type.precision == 12
    assert total_amount.type.scale == 2
    assert total_amount.type.asdecimal is True
    assert total_amount.nullable is True


def test_request_number_sequences_check() -> None:
    checks = {
        c.name: str(c.sqltext)
        for c in _table("request_number_sequences").constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {"ck_request_number_sequences_last_value_range"}
    assert "1" in checks["ck_request_number_sequences_last_value_range"]
    assert "999999" in checks["ck_request_number_sequences_last_value_range"]


def test_requests_checks_encodings_and_regex() -> None:
    checks = {
        c.name: str(c.sqltext)
        for c in _table("requests").constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {
        "ck_requests_public_no_format",
        "ck_requests_direction",
        "ck_requests_status",
        "ck_requests_total_amount_non_negative",
    }
    assert "public_no" in checks["ck_requests_public_no_format"]
    assert "9" in checks["ck_requests_public_no_format"]
    assert "6" in checks["ck_requests_public_no_format"]
    for value in RequestDirection:
        assert f"'{value.value}'" in checks["ck_requests_direction"]
    for value in RequestStatus:
        assert f"'{value.value}'" in checks["ck_requests_status"]
    assert "completed" not in checks["ck_requests_status"]
    assert "total_amount IS NULL" in checks["ck_requests_total_amount_non_negative"]
    assert "total_amount >= 0" in checks["ck_requests_total_amount_non_negative"]


def test_request_drafts_columns_and_constraints() -> None:
    table = _table("request_drafts")
    assert isinstance(table.c.client_id.type, Uuid)
    assert table.c.client_id.nullable is True
    assert isinstance(table.c.direction.type, Text)
    assert table.c.direction.nullable is False
    assert isinstance(table.c.payload.type, JSONB)
    assert table.c.payload.nullable is True
    assert table.c.expires_at.nullable is False
    assert isinstance(table.c.submitted_request_id.type, Uuid)
    assert table.c.submitted_request_id.nullable is True
    assert isinstance(table.c.deactivated_at.type, DateTime)
    assert table.c.deactivated_at.nullable is True

    checks = {
        c.name: str(c.sqltext)
        for c in table.constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {
        "ck_request_drafts_direction",
        "ck_request_drafts_expires_after_created",
    }
    assert "expires_at > created_at" in checks[
        "ck_request_drafts_expires_after_created"
    ]
    assert "enduro" in checks["ck_request_drafts_direction"]
    assert "service" in checks["ck_request_drafts_direction"]

    uniques = {
        tuple(col.name for col in c.columns)
        for c in table.constraints
        if isinstance(c, UniqueConstraint)
    }
    assert uniques == {("submitted_request_id",)}


def test_enduro_details_columns_and_constraints() -> None:
    table = _table("enduro_details")
    assert set(table.c.keys()) == EXPECTED_COLUMNS["enduro_details"]
    assert "participants_count" not in table.c
    for name in ("format", "experience", "track_type"):
        assert isinstance(table.c[name].type, Text)
        assert table.c[name].nullable is True
    assert isinstance(table.c.start_at.type, DateTime)
    assert table.c.start_at.nullable is True
    assert isinstance(table.c.paid_hours.type, Integer)
    assert table.c.paid_hours.nullable is False
    checks = {
        c.name: str(c.sqltext)
        for c in table.constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {"ck_enduro_details_paid_hours_range"}
    assert "1" in checks["ck_enduro_details_paid_hours_range"]
    assert "7" in checks["ck_enduro_details_paid_hours_range"]


def test_service_details_columns() -> None:
    table = _table("service_details")
    assert isinstance(table.c.description.type, Text)
    assert table.c.description.nullable is False


def test_request_participants_columns_constraints_and_indexes() -> None:
    table = _table("request_participants")
    assert isinstance(table.c.seq.type, Integer)
    assert table.c.seq.nullable is False
    assert isinstance(table.c.bike_source.type, Text)
    assert table.c.bike_source.nullable is False
    assert isinstance(table.c.motorcycle_model_id.type, Uuid)
    assert table.c.motorcycle_model_id.nullable is True
    for name in (
        "boot_size",
        "helmet_size",
        "jersey_size",
        "pants_size",
        "glove_size",
    ):
        assert isinstance(table.c[name].type, Text)
        assert table.c[name].nullable is True

    checks = {
        c.name: str(c.sqltext)
        for c in table.constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {
        "ck_request_participants_bike_source",
        "ck_request_participants_company_requires_model",
    }
    for value in BikeSource:
        assert f"'{value.value}'" in checks["ck_request_participants_bike_source"]
    company_check = checks["ck_request_participants_company_requires_model"]
    assert "company" in company_check
    assert "motorcycle_model_id IS NOT NULL" in company_check

    uniques = {
        tuple(col.name for col in c.columns)
        for c in table.constraints
        if isinstance(c, UniqueConstraint)
    }
    assert uniques == {("request_id", "seq")}
    assert set(EXPECTED_INDEXES["request_participants"]) == {
        idx.name for idx in table.indexes
    }


def test_request_motorcycles_columns_constraints_and_indexes() -> None:
    table = _table("request_motorcycles")
    assert isinstance(table.c.quantity.type, Integer)
    assert table.c.quantity.nullable is False
    assert isinstance(table.c.hours.type, Integer)
    assert table.c.hours.nullable is False
    for name in ("unit_price_snapshot", "line_total"):
        column = table.c[name]
        assert isinstance(column.type, Numeric)
        assert column.type.precision == 12
        assert column.type.scale == 2
        assert column.type.asdecimal is True
        assert column.nullable is False
    assert isinstance(table.c.weekend_applied.type, Boolean)
    assert table.c.weekend_applied.nullable is False
    assert table.c.weekend_applied.server_default is not None

    checks = {
        c.name: str(c.sqltext)
        for c in table.constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {
        "ck_request_motorcycles_quantity_positive",
        "ck_request_motorcycles_hours_positive",
        "ck_request_motorcycles_unit_price_snapshot_non_negative",
        "ck_request_motorcycles_line_total_non_negative",
    }
    uniques = {
        tuple(col.name for col in c.columns)
        for c in table.constraints
        if isinstance(c, UniqueConstraint)
    }
    assert uniques == {("request_id", "model_id")}
    assert {
        idx.name: tuple(col.name for col in idx.columns)
        for idx in table.indexes
    } == EXPECTED_INDEXES["request_motorcycles"]


def test_request_price_lines_columns_types_and_checks() -> None:
    table = _table("request_price_lines")
    assert isinstance(table.c.line_type.type, Text)
    assert table.c.line_type.nullable is False
    assert isinstance(table.c.model_id.type, Uuid)
    assert table.c.model_id.nullable is True
    assert isinstance(table.c.description.type, Text)
    assert table.c.description.nullable is True
    quantity = table.c.quantity
    hours = table.c.hours
    for column in (quantity, hours):
        assert isinstance(column.type, Numeric)
        assert column.type.precision == 12
        assert column.type.scale == 2
        assert column.type.asdecimal is True
    assert quantity.nullable is False
    assert hours.nullable is True
    for name in ("unit_price", "amount"):
        column = table.c[name]
        assert isinstance(column.type, Numeric)
        assert column.type.precision == 12
        assert column.type.scale == 2
        assert column.type.asdecimal is True
        assert column.nullable is False
    assert isinstance(table.c.sort_order.type, Integer)
    assert table.c.sort_order.nullable is False
    assert table.c.sort_order.server_default is not None

    checks = {
        c.name: str(c.sqltext)
        for c in table.constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {
        "ck_request_price_lines_quantity_positive",
        "ck_request_price_lines_hours_positive",
        "ck_request_price_lines_unit_price_non_negative",
        "ck_request_price_lines_amount_non_negative",
    }
    assert "hours IS NULL OR hours > 0" in checks[
        "ck_request_price_lines_hours_positive"
    ]
    assert not any("line_type" in sql for sql in checks.values())
    assert not any(
        isinstance(c, UniqueConstraint) for c in table.constraints
    )
    assert {
        idx.name: tuple(col.name for col in idx.columns)
        for idx in table.indexes
    } == EXPECTED_INDEXES["request_price_lines"]


def test_request_finance_columns_and_constraints() -> None:
    table = _table("request_finance")
    assert "total_amount" not in table.c
    column = table.c.prepayment_amount
    assert isinstance(column.type, Numeric)
    assert column.type.precision == 12
    assert column.type.scale == 2
    assert column.type.asdecimal is True
    assert column.nullable is False
    assert column.server_default is not None
    assert isinstance(table.c.prepayment_required.type, Boolean)
    assert table.c.prepayment_required.nullable is False
    assert table.c.prepayment_required.server_default is not None
    assert "payment_status" not in table.c
    assert set(table.c.keys()) == EXPECTED_COLUMNS["request_finance"]

    checks = {
        c.name: str(c.sqltext)
        for c in table.constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(checks) == {"ck_request_finance_prepayment_amount_non_negative"}
    assert "prepayment_amount >= 0" in checks[
        "ck_request_finance_prepayment_amount_non_negative"
    ]


def test_request_status_history_columns_and_checks() -> None:
    table = _table("request_status_history")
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
        "ck_request_status_history_from_status",
        "ck_request_status_history_to_status",
    }
    for value in RequestStatus:
        assert f"'{value.value}'" in checks[
            "ck_request_status_history_to_status"
        ]
        assert f"'{value.value}'" in checks[
            "ck_request_status_history_from_status"
        ]
    assert "from_status IS NULL" in checks[
        "ck_request_status_history_from_status"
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
        assert {
            name: (column, referred, ondelete)
            for name, (column, referred, ondelete) in actual.items()
        } == {
            name: (column, referred, "NO ACTION")
            for name, (column, referred) in expected.items()
        }


def test_expected_indexes_are_explicit_and_not_duplicated() -> None:
    for table_name, expected in EXPECTED_INDEXES.items():
        table = _table(table_name)
        actual = {
            idx.name: tuple(column.name for column in idx.columns)
            for idx in table.indexes
        }
        assert actual == expected
        assert all(isinstance(idx, Index) for idx in table.indexes)

    # Unique (request_id, seq) and (request_id, model_id) already cover
    # lookups by request_id, so duplicate request_id-only indexes are omitted.
    assert not any(
        "ix_request_participants_request_id" == idx.name
        for idx in _table("request_participants").indexes
    )
    assert not any(
        "ix_request_motorcycles_request_id" == idx.name
        for idx in _table("request_motorcycles").indexes
    )


def test_required_constraint_names_are_present() -> None:
    expected = {
        "request_number_sequences": {
            "pk_request_number_sequences",
            "ck_request_number_sequences_last_value_range",
        },
        "requests": {
            "pk_requests",
            "uq_requests_public_no",
            "ck_requests_public_no_format",
            "ck_requests_direction",
            "ck_requests_status",
            "ck_requests_total_amount_non_negative",
            "fk_requests_source_id_sources",
            "fk_requests_client_id_clients",
            "fk_requests_location_id_locations",
            "fk_requests_created_by_admin_id_admin_users",
        },
        "request_drafts": {
            "pk_request_drafts",
            "uq_request_drafts_submitted_request_id",
            "ck_request_drafts_direction",
            "ck_request_drafts_expires_after_created",
            "fk_request_drafts_client_id_clients",
            "fk_request_drafts_submitted_request_id_requests",
        },
        "enduro_details": {
            "pk_enduro_details",
            "ck_enduro_details_paid_hours_range",
            "fk_enduro_details_request_id_requests",
        },
        "service_details": {
            "pk_service_details",
            "fk_service_details_request_id_requests",
        },
        "request_participants": {
            "pk_request_participants",
            "uq_request_participants_request_id_seq",
            "ck_request_participants_bike_source",
            "ck_request_participants_company_requires_model",
            "fk_request_participants_request_id_requests",
            "fk_request_participants_motorcycle_model_id_motorcycle_models",
        },
        "request_motorcycles": {
            "pk_request_motorcycles",
            "uq_request_motorcycles_request_id_model_id",
            "ck_request_motorcycles_quantity_positive",
            "ck_request_motorcycles_hours_positive",
            "ck_request_motorcycles_unit_price_snapshot_non_negative",
            "ck_request_motorcycles_line_total_non_negative",
            "fk_request_motorcycles_request_id_requests",
            "fk_request_motorcycles_model_id_motorcycle_models",
        },
        "request_price_lines": {
            "pk_request_price_lines",
            "ck_request_price_lines_quantity_positive",
            "ck_request_price_lines_hours_positive",
            "ck_request_price_lines_unit_price_non_negative",
            "ck_request_price_lines_amount_non_negative",
            "fk_request_price_lines_request_id_requests",
            "fk_request_price_lines_model_id_motorcycle_models",
        },
        "request_finance": {
            "pk_request_finance",
            "ck_request_finance_prepayment_amount_non_negative",
            "fk_request_finance_request_id_requests",
        },
        "request_status_history": {
            "pk_request_status_history",
            "ck_request_status_history_from_status",
            "ck_request_status_history_to_status",
            "fk_request_status_history_request_id_requests",
            "fk_request_status_history_changed_by_admin_id_admin_users",
        },
    }
    for table_name, names in expected.items():
        assert {c.name for c in _table(table_name).constraints} == names


def test_money_helpers_use_decimal_not_float() -> None:
    assert as_decimal("10.50") == Decimal("10.50")
    for value in (10.5, True):
        try:
            as_decimal(value)  # type: ignore[arg-type]
        except TypeError:
            pass
        else:
            raise AssertionError(f"{value!r} must be rejected")


def test_status_matrix_remains_the_single_domain_source() -> None:
    assert can_transition(RequestStatus.NEW, RequestStatus.PENDING_CONFIRMATION)
    assert not can_transition(RequestStatus.NEW, RequestStatus.CONFIRMED)
    assert can_transition(RequestStatus.PENDING_CONFIRMATION, RequestStatus.CONFIRMED)
    assert can_transition(RequestStatus.CONFIRMED, RequestStatus.CANCELLED)
    assert REQUEST_STATUS_TRANSITIONS[RequestStatus.REJECTED] == frozenset()
    assert REQUEST_STATUS_TRANSITIONS[RequestStatus.CANCELLED] == frozenset()
