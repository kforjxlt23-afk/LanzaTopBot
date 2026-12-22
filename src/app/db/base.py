"""Declarative base shared by all ORM models."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    # CHECK names are always passed in full as ck_<table>_<rule>; the
    # convention must not add another ck_<table>_ prefix.
    "ck": "%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Base class for the ORM models and the metadata used by Alembic.

    D-087 Phase 1 declares no business tables. The metadata is intentionally
    empty; model modules register themselves when imported in later phases.
    """

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
