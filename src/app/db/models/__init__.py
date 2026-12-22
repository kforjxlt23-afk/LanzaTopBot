"""ORM model package.

D-087 Phase 2 registers the five reference/catalog tables. Every model module
must import ``Base`` from ``app.db.base`` so Alembic sees it.
"""

from app.db.models.catalog import (
    MotorcycleModel,
    MotorcycleModelImage,
    MotorcycleUnit,
)
from app.db.models.location import Location
from app.db.models.source import Source

__all__ = [
    "Location",
    "MotorcycleModel",
    "MotorcycleModelImage",
    "MotorcycleUnit",
    "Source",
]
