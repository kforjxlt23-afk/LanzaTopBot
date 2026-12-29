"""Unit tests for the approved integrity rules registry (Phase 1)."""

from __future__ import annotations

from app.db.constraints import ensure_identifier, exclude_name
from app.db.integrity import (
    APPEND_ONLY_TABLES,
    BIKE_SOURCE_RULE,
    IMMUTABLE_COLUMNS,
    PARTICIPANT_LIMIT,
    PARTIAL_UNIQUE_RULES,
    PROTECTED_FROM_DELETE_TABLES,
    RESERVATION_EXCLUSION,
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
            "created_by_type",
            "created_by_client_id",
            "created_by_admin_id",
            "created_at",
            "confirmed_by_admin_id",
            "confirmed_at",
            "voided_by_admin_id",
            "voided_at",
            "void_reason",
        ),
        "payment_refunds": (
            "payment_id",
            "amount",
            "reason",
            "created_by_admin_id",
            "created_at",
        ),
        "receipts": (
            "storage_key",
            "version_no",
            "receipt_group_id",
            "request_id",
        ),
    }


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
