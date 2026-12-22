"""Unit tests for the approved request status transition matrix (Q-R2)."""

from __future__ import annotations

import pytest

from app.domain.errors import DomainError, InvalidStatusTransition
from app.domain.statuses import RequestStatus
from app.domain.transitions import (
    INITIAL_REQUEST_STATUS,
    REQUEST_STATUS_TRANSITIONS,
    TERMINAL_REQUEST_STATUSES,
    can_transition,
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
    assert "confirmed" in str(error)
    assert "new" in str(error)
