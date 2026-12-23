"""Administrator account model for D-087 Phase 3."""

from __future__ import annotations

from sqlalchemy import BigInteger, Boolean, Text, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.constraints import check_in
from app.db.mixins import TimestampMixin, UuidPkMixin
from app.domain.statuses import AdminRole


class AdminUser(UuidPkMixin, TimestampMixin, Base):
    """An administrative system account.

    Only the storage schema is defined here. Authentication, sessions,
    Argon2 and CSRF are outside D-087; no initial owner account is created.
    """

    __tablename__ = "admin_users"
    __table_args__ = (
        UniqueConstraint("telegram_id", name="uq_admin_users_telegram_id"),
        UniqueConstraint("login", name="uq_admin_users_login"),
        check_in("role", AdminRole, table="admin_users", rule="role"),
    )

    telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    login: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )
