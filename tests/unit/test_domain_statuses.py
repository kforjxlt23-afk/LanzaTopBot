"""Unit tests for approved D-087 StrEnum values."""

from __future__ import annotations

from enum import StrEnum

import pytest

from app.domain.statuses import (
    AdminRole,
    BikeSource,
    BookingStatus,
    CalendarEntryType,
    PaymentAggregateStatus,
    PaymentStatus,
    RequestDirection,
    RequestStatus,
    SourceCode,
)


@pytest.mark.parametrize(
    ("enum_cls", "expected"),
    [
        (
            RequestStatus,
            {
                "new",
                "pending_confirmation",
                "confirmed",
                "rejected",
                "cancelled",
            },
        ),
        (RequestDirection, {"enduro", "service"}),
        (BookingStatus, {"tentative", "confirmed", "cancelled", "completed"}),
        (
            CalendarEntryType,
            {
                "enduro_booking",
                "service_visit",
                "manual_note",
                "manual_unit_block",
            },
        ),
        (PaymentStatus, {"awaiting_verification", "confirmed", "voided"}),
        (
            PaymentAggregateStatus,
            {"unpaid", "partially_paid", "paid", "overpaid"},
        ),
        (BikeSource, {"company", "own"}),
        (AdminRole, {"owner", "admin"}),
        (
            SourceCode,
            {
                "telegram",
                "phone",
                "whatsapp",
                "max",
                "avito",
                "website",
                "maps",
                "other",
            },
        ),
    ],
)
def test_enum_values_match_approved_codes(
    enum_cls: type[StrEnum],
    expected: set[str],
) -> None:
    members = list(enum_cls)

    assert issubclass(enum_cls, StrEnum)
    assert {member.value for member in members} == expected
    assert len(members) == len(expected)
    assert all(isinstance(member, str) for member in members)
    assert all(member.value == member.value.lower() for member in members)


def test_request_status_has_no_completed_status() -> None:
    assert "completed" not in {member.value for member in RequestStatus}


def test_source_max_is_distinct_from_whatsapp() -> None:
    assert SourceCode.MAX.value == "max"
    assert SourceCode.WHATSAPP.value == "whatsapp"
    assert SourceCode.MAX is not SourceCode.WHATSAPP


def test_payment_aggregate_statuses_are_view_values() -> None:
    assert {member.value for member in PaymentAggregateStatus} == {
        "unpaid",
        "partially_paid",
        "paid",
        "overpaid",
    }
