"""ORM model package.

D-087 Phase 2 registers the five reference/catalog tables; Phase 3 adds the
``clients`` and ``admin_users`` tables; Phase 4 adds the ten request tables;
Phase 5 adds bookings, calendar entries, reservations and booking history.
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
from app.db.models.request_details import EnduroDetails, ServiceDetails
from app.db.models.request_finance import RequestFinance
from app.db.models.request_history import RequestStatusHistory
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
    "Request",
    "RequestDraft",
    "RequestFinance",
    "RequestMotorcycle",
    "RequestNumberSequence",
    "RequestParticipant",
    "RequestPriceLine",
    "RequestStatusHistory",
    "ServiceDetails",
    "Source",
]
