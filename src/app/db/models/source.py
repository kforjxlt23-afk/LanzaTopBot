"""Request source reference model for D-087 Phase 2."""

from __future__ import annotations

from sqlalchemy import Boolean, Integer, Text, UniqueConstraint, text, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UuidPkMixin


class Source(UuidPkMixin, TimestampMixin, Base):
    """An extensible request source dictionary entry.

    ``SourceCode`` in the domain layer only lists the eight initial seed codes;
    the table itself intentionally has no CHECK limiting ``code`` to them.
    """

    __tablename__ = "sources"
    __table_args__ = (
        UniqueConstraint("code", name="uq_sources_code"),
        UniqueConstraint("deep_link_tag", name="uq_sources_deep_link_tag"),
    )

    code: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    deep_link_tag: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )
