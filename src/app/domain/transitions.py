"""Approved request status transition matrix (Q-R2, D-087)."""

from __future__ import annotations

from collections.abc import Mapping

from app.domain.errors import InvalidStatusTransition
from app.domain.statuses import RequestStatus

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


def can_transition(current: RequestStatus, target: RequestStatus) -> bool:
    """Return True when ``current -> target`` is allowed by Q-R2."""
    return target in REQUEST_STATUS_TRANSITIONS[current]


def ensure_transition(current: RequestStatus, target: RequestStatus) -> None:
    """Raise InvalidStatusTransition unless ``current -> target`` is allowed."""
    if not can_transition(current, target):
        raise InvalidStatusTransition(current, target)
