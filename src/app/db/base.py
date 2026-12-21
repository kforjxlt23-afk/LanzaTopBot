"""Declarative base shared by all ORM models."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for the ORM models and the metadata used by Alembic.

    No models are declared at this phase; the metadata is intentionally empty so
    migrations stay the single source of the schema.
    """
