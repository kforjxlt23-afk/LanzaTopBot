"""ORM model package.

D-087 Phase 2 registers the five reference/catalog tables; Phase 3 adds the
``clients`` and ``admin_users`` tables; Phase 4 adds the ten request tables.
Every model module must import ``Base`` from ``app.db.base`` so Alembic sees it.
"""

from app.db.models.admin_user import AdminUser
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
from app.db.models.source import Source

__all__ = [
    "AdminUser",
    "Client",
    "EnduroDetails",
    "Location",
    "MotorcycleModel",
    "MotorcycleModelImage",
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
