"""Client card model for D-087 Phase 3."""

from __future__ import annotations

from sqlalchemy import BigInteger, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UuidPkMixin


class Client(UuidPkMixin, TimestampMixin, Base):
    """A client card.

    A client may exist without Telegram ID and without a phone (D-087);
    ``first_name`` is the only mandatory contact field. Both optional
    identifiers are unique when present, and PostgreSQL UNIQUE constraints
    allow multiple NULL values.
    """

    __tablename__ = "clients"
    __table_args__ = (
        UniqueConstraint("telegram_id", name="uq_clients_telegram_id"),
        UniqueConstraint(
            "phone_normalized",
            name="uq_clients_phone_normalized",
        ),
    )

    telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    username: Mapped[str | None] = mapped_column(Text, nullable=True)
    first_name: Mapped[str] = mapped_column(Text, nullable=False)
    last_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone_normalized: Mapped[str | None] = mapped_column(Text, nullable=True)
    language_code: Mapped[str | None] = mapped_column(Text, nullable=True)
