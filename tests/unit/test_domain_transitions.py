"""Unit tests for the approved request status transition matrix (Q-R2)."""

from __future__ import annotations

import pytest

from app.domain.errors import DomainError, InvalidStatusTransition
from app.domain.statuses import PaymentStatus, RefundStatus, RequestStatus
from app.domain.transitions import (
    INITIAL_PAYMENT_STATUS,
    INITIAL_REFUND_STATUS,
    INITIAL_REQUEST_STATUS,
    PAYMENT_STATUS_TRANSITIONS,
    REFUND_STATUS_TRANSITIONS,
    REQUEST_STATUS_TRANSITIONS,
    TERMINAL_REQUEST_STATUSES,
    can_payment_transition,
    can_refund_transition,
    can_transition,
    ensure_payment_transition,
    ensure_refund_transition,
    ensure_transition,
)

APPROVED_TRANSITIONS: dict[RequestStatus, frozenset[RequestStatus]] = {
    RequestStatus.NEW: frozenset(
        {
            RequestStatus.PENDING_CONFIRMATION,
            RequestStatus.REJECTED,
            RequestStatus.CANCELLED,
        }
    ),
    RequestStatus.PENDING_CONFIRMATION: frozenset(
        {
            RequestStatus.CONFIRMED,
            RequestStatus.REJECTED,
            RequestStatus.CANCELLED,
        }
    ),
    RequestStatus.CONFIRMED: frozenset({RequestStatus.CANCELLED}),
    RequestStatus.REJECTED: frozenset(),
    RequestStatus.CANCELLED: frozenset(),
}


def test_transition_table_matches_approved_matrix() -> None:
    assert dict(REQUEST_STATUS_TRANSITIONS) == APPROVED_TRANSITIONS


@pytest.mark.parametrize("current", list(RequestStatus))
@pytest.mark.parametrize("target", list(RequestStatus))
def test_every_transition_pair(
    current: RequestStatus,
    target: RequestStatus,
) -> None:
    allowed = target in APPROVED_TRANSITIONS[current]

    assert can_transition(current, target) is allowed
    if allowed:
        ensure_transition(current, target)
    else:
        with pytest.raises(InvalidStatusTransition):
            ensure_transition(current, target)


def test_direct_new_to_confirmed_is_forbidden() -> None:
    assert not can_transition(RequestStatus.NEW, RequestStatus.CONFIRMED)
    with pytest.raises(InvalidStatusTransition):
        ensure_transition(RequestStatus.NEW, RequestStatus.CONFIRMED)


@pytest.mark.parametrize(
    "status",
    [RequestStatus.REJECTED, RequestStatus.CANCELLED],
)
def test_terminal_statuses_cannot_be_reopened(status: RequestStatus) -> None:
    assert status in TERMINAL_REQUEST_STATUSES
    assert REQUEST_STATUS_TRANSITIONS[status] == frozenset()
    for target in RequestStatus:
        assert not can_transition(status, target)


@pytest.mark.parametrize("status", list(RequestStatus))
def test_self_transitions_are_forbidden(status: RequestStatus) -> None:
    assert not can_transition(status, status)


def test_initial_status_is_new() -> None:
    assert INITIAL_REQUEST_STATUS is RequestStatus.NEW


def test_invalid_transition_error_is_domain_error() -> None:
    with pytest.raises(InvalidStatusTransition) as exc_info:
        ensure_transition(RequestStatus.CONFIRMED, RequestStatus.NEW)

    error = exc_info.value
    assert isinstance(error, DomainError)
    assert error.current == RequestStatus.CONFIRMED
    assert error.target == RequestStatus.NEW
    assert error.entity == "Request"
    assert str(error) == (
        "Request status transition is not allowed: confirmed -> new"
    )


APPROVED_PAYMENT_TRANSITIONS: dict[
    PaymentStatus, frozenset[PaymentStatus]
] = {
    PaymentStatus.AWAITING_VERIFICATION: frozenset(
        {PaymentStatus.CONFIRMED, PaymentStatus.VOIDED}
    ),
    PaymentStatus.CONFIRMED: frozenset(),
    PaymentStatus.VOIDED: frozenset(),
}

APPROVED_REFUND_TRANSITIONS: dict[RefundStatus, frozenset[RefundStatus]] = {
    RefundStatus.PENDING: frozenset(
        {RefundStatus.COMPLETED, RefundStatus.CANCELLED}
    ),
    RefundStatus.COMPLETED: frozenset(),
    RefundStatus.CANCELLED: frozenset(),
}


def test_payment_transition_table_matches_d088() -> None:
    assert dict(PAYMENT_STATUS_TRANSITIONS) == APPROVED_PAYMENT_TRANSITIONS


def test_refund_transition_table_matches_d088() -> None:
    assert dict(REFUND_STATUS_TRANSITIONS) == APPROVED_REFUND_TRANSITIONS


def test_initial_payment_and_refund_statuses() -> None:
    assert INITIAL_PAYMENT_STATUS is PaymentStatus.AWAITING_VERIFICATION
    assert INITIAL_REFUND_STATUS is RefundStatus.PENDING


@pytest.mark.parametrize("current", list(PaymentStatus))
@pytest.mark.parametrize("target", list(PaymentStatus))
def test_every_payment_transition_pair(
    current: PaymentStatus,
    target: PaymentStatus,
) -> None:
    allowed = target in APPROVED_PAYMENT_TRANSITIONS[current]

    assert can_payment_transition(current, target) is allowed
    if allowed:
        ensure_payment_transition(current, target)
    else:
        with pytest.raises(InvalidStatusTransition) as exc_info:
            ensure_payment_transition(current, target)
        assert exc_info.value.entity == "Payment"


@pytest.mark.parametrize("current", list(RefundStatus))
@pytest.mark.parametrize("target", list(RefundStatus))
def test_every_refund_transition_pair(
    current: RefundStatus,
    target: RefundStatus,
) -> None:
    allowed = target in APPROVED_REFUND_TRANSITIONS[current]

    assert can_refund_transition(current, target) is allowed
    if allowed:
        ensure_refund_transition(current, target)
    else:
        with pytest.raises(InvalidStatusTransition) as exc_info:
            ensure_refund_transition(current, target)
        assert exc_info.value.entity == "Refund"


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (PaymentStatus.CONFIRMED, PaymentStatus.AWAITING_VERIFICATION),
        (PaymentStatus.CONFIRMED, PaymentStatus.VOIDED),
        (PaymentStatus.VOIDED, PaymentStatus.CONFIRMED),
        (PaymentStatus.VOIDED, PaymentStatus.AWAITING_VERIFICATION),
        (PaymentStatus.AWAITING_VERIFICATION, PaymentStatus.AWAITING_VERIFICATION),
    ],
)
def test_invalid_payment_transitions_are_rejected(
    current: PaymentStatus,
    target: PaymentStatus,
) -> None:
    with pytest.raises(InvalidStatusTransition, match="Payment status transition"):
        ensure_payment_transition(current, target)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (RefundStatus.COMPLETED, RefundStatus.PENDING),
        (RefundStatus.COMPLETED, RefundStatus.CANCELLED),
        (RefundStatus.CANCELLED, RefundStatus.PENDING),
        (RefundStatus.CANCELLED, RefundStatus.COMPLETED),
        (RefundStatus.PENDING, RefundStatus.PENDING),
    ],
)
def test_invalid_refund_transitions_are_rejected(
    current: RefundStatus,
    target: RefundStatus,
) -> None:
    with pytest.raises(InvalidStatusTransition, match="Refund status transition"):
        ensure_refund_transition(current, target)
