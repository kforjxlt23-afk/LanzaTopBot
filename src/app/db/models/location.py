"""Location reference model for D-087 Phase 2."""

from __future__ import annotations

from sqlalchemy import Boolean, CheckConstraint, Index, Text, UniqueConstraint, false, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UuidPkMixin


class Location(UuidPkMixin, TimestampMixin, Base):
    """A physical location/site of Lanza Top.

    Working hours are intentionally not stored here (D-087).
    """

    __tablename__ = "locations"
    __table_args__ = (
        UniqueConstraint("code", name="uq_locations_code"),
        CheckConstraint(
            "btrim(timezone) <> ''",
            name="ck_locations_timezone_not_empty",
        ),
        Index(
            "uq_locations_is_default",
            "is_default",
            unique=True,
            postgresql_where=text("is_default"),
        ),
    )

    code: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    address_line: Mapped[str] = mapped_column(Text, nullable=False)
    timezone: Mapped[str] = mapped_column(Text, nullable=False)
    is_default: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=false(),
    )
