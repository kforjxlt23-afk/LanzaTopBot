"""Unit tests for the approved integrity rules registry (Phase 1)."""

from __future__ import annotations

from app.db.constraints import ensure_identifier, exclude_name
from app.db.integrity import (
    APPEND_ONLY_TABLES,
    BIKE_SOURCE_RULE,
    CONDITIONALLY_MUTABLE_COLUMNS,
    IMMUTABLE_COLUMNS,
    INTERNAL_TRIGGER_COLUMNS,
    PARTICIPANT_LIMIT,
    PARTIAL_UNIQUE_RULES,
    PROTECTED_FROM_DELETE_TABLES,
    RESERVATION_EXCLUSION,
    ROW_FROZEN_AFTER_STATUS,
)


def test_append_only_tables_match_documentation() -> None:
    assert APPEND_ONLY_TABLES == (
        "request_status_history",
        "booking_status_history",
        "request_finance_history",
        "payment_history",
        "payment_refund_history",
        "receipt_group_history",
    )


def test_immutable_columns_match_documentation() -> None:
    assert IMMUTABLE_COLUMNS == {
        "requests": ("public_no",),
        "request_finance": ("request_id",),
        "payments": (
            "request_id",
            "kind",
            "method",
            "comment",
            "created_by_type",
            "created_by_client_id",
            "created_by_admin_id",
            "created_at",
        ),
        "payment_refunds": (
            "payment_id",
            "amount",
            "reason",
            "created_by_admin_id",
            "created_at",
        ),
        "receipts": (
            "request_id",
            "receipt_group_id",
            "version_no",
            "storage_key",
            "original_filename",
            "mime_type",
            "size_bytes",
            "upload_source",
            "uploaded_by_type",
            "uploaded_by_client_id",
            "uploaded_by_admin_id",
            "uploaded_at",
        ),
    }


def test_conditionally_mutable_columns_match_documentation() -> None:
    assert CONDITIONALLY_MUTABLE_COLUMNS == {
        "payments": (
            "amount",
            "status",
            "confirmed_by_admin_id",
            "confirmed_at",
            "voided_by_admin_id",
            "voided_at",
            "void_reason",
        ),
        "payment_refunds": (
            "status",
            "completed_by_admin_id",
            "completed_at",
            "cancelled_by_admin_id",
            "cancelled_at",
            "cancel_reason",
        ),
        "receipts": ("payment_id",),
    }


def test_internal_trigger_columns_match_documentation() -> None:
    assert INTERNAL_TRIGGER_COLUMNS == {
        "receipts": ("is_current", "replaced_at"),
    }


def test_row_frozen_after_status_matches_documentation() -> None:
    assert ROW_FROZEN_AFTER_STATUS == {
        "payments": ("confirmed", "voided"),
        "payment_refunds": ("completed", "cancelled"),
    }


def test_registry_column_categories_are_disjoint() -> None:
    tables = (
        set(IMMUTABLE_COLUMNS)
        | set(CONDITIONALLY_MUTABLE_COLUMNS)
        | set(INTERNAL_TRIGGER_COLUMNS)
    )
    for table in tables:
        immutable = set(IMMUTABLE_COLUMNS.get(table, ()))
        conditional = set(CONDITIONALLY_MUTABLE_COLUMNS.get(table, ()))
        internal = set(INTERNAL_TRIGGER_COLUMNS.get(table, ()))

        assert immutable.isdisjoint(conditional)
        assert immutable.isdisjoint(internal)
        assert conditional.isdisjoint(internal)

        for columns in (
            IMMUTABLE_COLUMNS.get(table, ()),
            CONDITIONALLY_MUTABLE_COLUMNS.get(table, ()),
            INTERNAL_TRIGGER_COLUMNS.get(table, ()),
        ):
            assert len(columns) == len(set(columns))


def test_registry_excludes_surrogate_id() -> None:
    for registry in (
        IMMUTABLE_COLUMNS,
        CONDITIONALLY_MUTABLE_COLUMNS,
        INTERNAL_TRIGGER_COLUMNS,
    ):
        for columns in registry.values():
            assert "id" not in columns

    assert "request_id" in IMMUTABLE_COLUMNS["request_finance"]


def test_registry_tables_and_columns_are_known() -> None:
    assert set(IMMUTABLE_COLUMNS) == {
        "requests",
        "request_finance",
        "payments",
        "payment_refunds",
        "receipts",
    }
    assert set(CONDITIONALLY_MUTABLE_COLUMNS) == {
        "payments",
        "payment_refunds",
        "receipts",
    }
    assert set(INTERNAL_TRIGGER_COLUMNS) == {"receipts"}
    assert set(ROW_FROZEN_AFTER_STATUS) == {"payments", "payment_refunds"}

    expected_columns_by_table = {
        "requests": {"public_no"},
        "request_finance": {"request_id"},
        "payments": {
            "request_id",
            "kind",
            "method",
            "comment",
            "created_by_type",
            "created_by_client_id",
            "created_by_admin_id",
            "created_at",
            "amount",
            "status",
            "confirmed_by_admin_id",
            "confirmed_at",
            "voided_by_admin_id",
            "voided_at",
            "void_reason",
        },
        "payment_refunds": {
            "payment_id",
            "amount",
            "reason",
            "created_by_admin_id",
            "created_at",
            "status",
            "completed_by_admin_id",
            "completed_at",
            "cancelled_by_admin_id",
            "cancelled_at",
            "cancel_reason",
        },
        "receipts": {
            "request_id",
            "receipt_group_id",
            "version_no",
            "storage_key",
            "original_filename",
            "mime_type",
            "size_bytes",
            "upload_source",
            "uploaded_by_type",
            "uploaded_by_client_id",
            "uploaded_by_admin_id",
            "uploaded_at",
            "payment_id",
            "is_current",
            "replaced_at",
        },
    }

    for registry in (
        IMMUTABLE_COLUMNS,
        CONDITIONALLY_MUTABLE_COLUMNS,
        INTERNAL_TRIGGER_COLUMNS,
    ):
        for table, columns in registry.items():
            assert table in expected_columns_by_table
            assert set(columns) <= expected_columns_by_table[table]
            assert len(columns) == len(set(columns))

    for statuses in ROW_FROZEN_AFTER_STATUS.values():
        assert len(statuses) == len(set(statuses))


def test_financial_records_are_protected_from_delete() -> None:
    assert PROTECTED_FROM_DELETE_TABLES == (
        "receipts",
        "receipt_group_history",
        "request_finance",
        "payments",
        "payment_refunds",
    )


def test_receipts_versions_are_protected_from_delete() -> None:
    assert "receipts" in PROTECTED_FROM_DELETE_TABLES
    assert "receipt_group_history" in PROTECTED_FROM_DELETE_TABLES


def test_participant_limit_matches_documentation() -> None:
    assert PARTICIPANT_LIMIT.min_count == 1
    assert PARTICIPANT_LIMIT.max_count == 10
    assert PARTICIPANT_LIMIT.enforced_at_commit is True
    assert PARTICIPANT_LIMIT.lock_parent_for_update is True


def test_bike_source_mechanism_is_resolved_as_check_constraint() -> None:
    assert BIKE_SOURCE_RULE.table == "request_participants"
    assert BIKE_SOURCE_RULE.column == "bike_source"
    assert BIKE_SOURCE_RULE.mechanism.startswith("CHECK")
    assert "ck_request_participants_company_requires_model" in (
        BIKE_SOURCE_RULE.mechanism
    )


def test_partial_unique_rules_match_documentation() -> None:
    assert {(rule.table, rule.name) for rule in PARTIAL_UNIQUE_RULES} == {
        ("locations", "uq_locations_is_default"),
        ("motorcycle_model_images", "uq_motorcycle_model_images_is_primary"),
        ("receipts", "uq_receipts_current_per_group"),
    }


def test_reservation_exclusion_matches_documentation() -> None:
    assert RESERVATION_EXCLUSION.table == "motorcycle_reservations"
    assert RESERVATION_EXCLUSION.name == exclude_name(
        "motorcycle_reservations",
        "unit_period",
    )
    assert RESERVATION_EXCLUSION.expression == "unit_id WITH =, period WITH &&"
    assert RESERVATION_EXCLUSION.predicate == "released_at IS NULL"


def test_all_registry_names_are_valid_identifiers() -> None:
    names = [RESERVATION_EXCLUSION.name]
    names.extend(rule.name for rule in PARTIAL_UNIQUE_RULES)

    for name in names:
        assert ensure_identifier(name) == name
        assert len(name.encode("utf-8")) <= 63
