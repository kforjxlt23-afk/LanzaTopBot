"""Approved request status transition matrix (Q-R2, D-087)."""

from __future__ import annotations

from collections.abc import Mapping

from app.domain.errors import InvalidStatusTransition
from app.domain.statuses import PaymentStatus, RefundStatus, RequestStatus

REQUEST_STATUS_TRANSITIONS: Mapping[RequestStatus, frozenset[RequestStatus]] = {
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

TERMINAL_REQUEST_STATUSES: frozenset[RequestStatus] = frozenset(
    {RequestStatus.REJECTED, RequestStatus.CANCELLED}
)

INITIAL_REQUEST_STATUS = RequestStatus.NEW

PAYMENT_STATUS_TRANSITIONS: Mapping[PaymentStatus, frozenset[PaymentStatus]] = {
    PaymentStatus.AWAITING_VERIFICATION: frozenset(
        {PaymentStatus.CONFIRMED, PaymentStatus.VOIDED}
    ),
    PaymentStatus.CONFIRMED: frozenset(),
    PaymentStatus.VOIDED: frozenset(),
}

INITIAL_PAYMENT_STATUS = PaymentStatus.AWAITING_VERIFICATION

REFUND_STATUS_TRANSITIONS: Mapping[RefundStatus, frozenset[RefundStatus]] = {
    RefundStatus.PENDING: frozenset(
        {RefundStatus.COMPLETED, RefundStatus.CANCELLED}
    ),
    RefundStatus.COMPLETED: frozenset(),
    RefundStatus.CANCELLED: frozenset(),
}

INITIAL_REFUND_STATUS = RefundStatus.PENDING


def can_transition(current: RequestStatus, target: RequestStatus) -> bool:
    """Return True when ``current -> target`` is allowed by Q-R2."""
    return target in REQUEST_STATUS_TRANSITIONS[current]


def ensure_transition(current: RequestStatus, target: RequestStatus) -> None:
    """Raise InvalidStatusTransition unless ``current -> target`` is allowed."""
    if not can_transition(current, target):
        raise InvalidStatusTransition(current, target)


def can_payment_transition(
    current: PaymentStatus,
    target: PaymentStatus,
) -> bool:
    """Return True when ``current -> target`` is allowed by D-088."""
    return target in PAYMENT_STATUS_TRANSITIONS[current]


def ensure_payment_transition(
    current: PaymentStatus,
    target: PaymentStatus,
) -> None:
    """Raise InvalidStatusTransition unless the payment transition is allowed."""
    if not can_payment_transition(current, target):
        raise InvalidStatusTransition(current, target, entity="Payment")


def can_refund_transition(
    current: RefundStatus,
    target: RefundStatus,
) -> bool:
    """Return True when ``current -> target`` is allowed by D-088."""
    return target in REFUND_STATUS_TRANSITIONS[current]


def ensure_refund_transition(
    current: RefundStatus,
    target: RefundStatus,
) -> None:
    """Raise InvalidStatusTransition unless the refund transition is allowed."""
    if not can_refund_transition(current, target):
        raise InvalidStatusTransition(current, target, entity="Refund")
