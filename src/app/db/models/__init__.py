"""ORM model package.

D-087 Phase 2 registers the five reference/catalog tables; Phase 3 adds the
``clients`` and ``admin_users`` tables; Phase 4 adds the ten request tables;
Phase 5 adds bookings, calendar entries, reservations and booking history;
Phase 6 adds financial history, payments, refunds and their history tables,
then receipts, receipt group binding history and the read-only payment summary
view mapping.
Every model module must import ``Base`` from ``app.db.base`` so Alembic sees it.
"""

from app.db.models.admin_user import AdminUser
from app.db.models.booking import Booking
from app.db.models.booking_history import BookingStatusHistory
from app.db.models.calendar import CalendarEntry
from app.db.models.catalog import (
    MotorcycleModel,
    MotorcycleModelImage,
    MotorcycleUnit,
)
from app.db.models.client import Client
from app.db.models.location import Location
from app.db.models.request import (
    Request,
    RequestDraft,
    RequestNumberSequence,
)
from app.db.models.payment import Payment
from app.db.models.payment_history import PaymentHistory
from app.db.models.payment_refund import PaymentRefund
from app.db.models.payment_refund_history import PaymentRefundHistory
from app.db.models.receipt import Receipt
from app.db.models.receipt_group_history import ReceiptGroupHistory
from app.db.models.request_details import EnduroDetails, ServiceDetails
from app.db.models.request_finance import RequestFinance
from app.db.models.request_finance_history import RequestFinanceHistory
from app.db.models.request_history import RequestStatusHistory
from app.db.models.request_payment_summary import RequestPaymentSummary
from app.db.models.request_items import (
    RequestMotorcycle,
    RequestParticipant,
    RequestPriceLine,
)
from app.db.models.reservation import MotorcycleReservation
from app.db.models.source import Source

__all__ = [
    "AdminUser",
    "Booking",
    "BookingStatusHistory",
    "CalendarEntry",
    "Client",
    "EnduroDetails",
    "Location",
    "MotorcycleModel",
    "MotorcycleModelImage",
    "MotorcycleReservation",
    "MotorcycleUnit",
    "Payment",
    "PaymentHistory",
    "PaymentRefund",
    "PaymentRefundHistory",
    "Receipt",
    "ReceiptGroupHistory",
    "Request",
    "RequestDraft",
    "RequestFinance",
    "RequestFinanceHistory",
    "RequestMotorcycle",
    "RequestNumberSequence",
    "RequestParticipant",
    "RequestPaymentSummary",
    "RequestPriceLine",
    "RequestStatusHistory",
    "ServiceDetails",
    "Source",
]
