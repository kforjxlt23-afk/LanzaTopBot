"""Approved domain codes from D-087.

Values match ``docs/data-model.md`` and ``DECISIONS.md`` exactly. In the
database they are stored as ``text`` columns with CHECK constraints; native
PostgreSQL ENUM types are not used.
"""

from __future__ import annotations

from enum import StrEnum


class RequestStatus(StrEnum):
    """Unified request statuses for rental and service."""

    NEW = "new"
    PENDING_CONFIRMATION = "pending_confirmation"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class RequestDirection(StrEnum):
    """Internal direction codes: rental (``enduro``) and service."""

    ENDURO = "enduro"
    SERVICE = "service"


class BookingStatus(StrEnum):
    """Shared by ``bookings`` and ``calendar_entries`` (identical sets)."""

    TENTATIVE = "tentative"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class CalendarEntryType(StrEnum):
    """Calendar entry kinds approved by D-087."""

    ENDURO_BOOKING = "enduro_booking"
    SERVICE_VISIT = "service_visit"
    MANUAL_NOTE = "manual_note"
    MANUAL_UNIT_BLOCK = "manual_unit_block"


class PaymentStatus(StrEnum):
    """Statuses of an individual payment (D-079)."""

    AWAITING_VERIFICATION = "awaiting_verification"
    CONFIRMED = "confirmed"
    VOIDED = "voided"


class PaymentAggregateStatus(StrEnum):
    """Values of ``request_payment_summary.aggregate_status`` (not stored)."""

    UNPAID = "unpaid"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    OVERPAID = "overpaid"


class RefundStatus(StrEnum):
    """Statuses of an individual refund (D-088)."""

    PENDING = "pending"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ActorType(StrEnum):
    """Actor kind for payments and payment history (D-088)."""

    CLIENT = "client"
    ADMIN = "admin"


REQUEST_FINANCE_HISTORY_EVENT_INITIALIZED = "finance_conditions_initialized"
REQUEST_FINANCE_HISTORY_EVENT_CHANGED = "finance_conditions_changed"

PAYMENT_HISTORY_EVENT_CREATED = "payment_created"
PAYMENT_HISTORY_EVENT_AMOUNT_CHANGED = "payment_amount_changed"
PAYMENT_HISTORY_EVENT_CONFIRMED = "payment_confirmed"
PAYMENT_HISTORY_EVENT_VOIDED = "payment_voided"

PAYMENT_REFUND_HISTORY_EVENT_CREATED = "refund_created"
PAYMENT_REFUND_HISTORY_EVENT_COMPLETED = "refund_completed"
PAYMENT_REFUND_HISTORY_EVENT_CANCELLED = "refund_cancelled"

REQUEST_FINANCE_HISTORY_EVENT_TYPES: frozenset[str] = frozenset(
    {
        REQUEST_FINANCE_HISTORY_EVENT_INITIALIZED,
        REQUEST_FINANCE_HISTORY_EVENT_CHANGED,
    }
)
PAYMENT_HISTORY_EVENT_TYPES: frozenset[str] = frozenset(
    {
        PAYMENT_HISTORY_EVENT_CREATED,
        PAYMENT_HISTORY_EVENT_AMOUNT_CHANGED,
        PAYMENT_HISTORY_EVENT_CONFIRMED,
        PAYMENT_HISTORY_EVENT_VOIDED,
    }
)
PAYMENT_REFUND_HISTORY_EVENT_TYPES: frozenset[str] = frozenset(
    {
        PAYMENT_REFUND_HISTORY_EVENT_CREATED,
        PAYMENT_REFUND_HISTORY_EVENT_COMPLETED,
        PAYMENT_REFUND_HISTORY_EVENT_CANCELLED,
    }
)


class BikeSource(StrEnum):
    """Whether a participant rides a company motorcycle or their own."""

    COMPANY = "company"
    OWN = "own"


class AdminRole(StrEnum):
    """Administrator roles approved by D-087."""

    OWNER = "owner"
    ADMIN = "admin"


class SourceCode(StrEnum):
    """Initial seed codes for the extensible ``sources`` dictionary (Q3)."""

    TELEGRAM = "telegram"
    PHONE = "phone"
    WHATSAPP = "whatsapp"
    MAX = "max"
    AVITO = "avito"
    WEBSITE = "website"
    MAPS = "maps"
    OTHER = "other"
