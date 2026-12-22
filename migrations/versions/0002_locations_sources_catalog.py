"""locations, sources and motorcycle catalog

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "locations",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("address_line", sa.Text(), nullable=False),
        sa.Column("timezone", sa.Text(), nullable=False),
        sa.Column(
            "is_default",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "btrim(timezone) <> ''",
            name="ck_locations_timezone_not_empty",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_locations"),
        sa.UniqueConstraint("code", name="uq_locations_code"),
    )
    op.create_index(
        "uq_locations_is_default",
        "locations",
        ["is_default"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )

    op.create_table(
        "sources",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("deep_link_tag", sa.Text(), nullable=True),
        sa.Column(
            "sort_order",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sources"),
        sa.UniqueConstraint("code", name="uq_sources_code"),
        sa.UniqueConstraint("deep_link_tag", name="uq_sources_deep_link_tag"),
    )

    op.create_table(
        "motorcycle_models",
        sa.Column("model_key", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("power_hp", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("hourly_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "weekend_hourly_price",
            sa.Numeric(precision=12, scale=2),
            nullable=True,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
        sa.Column(
            "sort_order",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "hourly_price >= 0",
            name="ck_motorcycle_models_hourly_price_non_negative",
        ),
        sa.CheckConstraint(
            "weekend_hourly_price >= 0",
            name="ck_motorcycle_models_weekend_hourly_price_non_negative",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_motorcycle_models"),
        sa.UniqueConstraint("model_key", name="uq_motorcycle_models_model_key"),
        sa.UniqueConstraint("title", name="uq_motorcycle_models_title"),
    )

    op.create_table(
        "motorcycle_model_images",
        sa.Column("model_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("original_filename", sa.Text(), nullable=True),
        sa.Column("mime_type", sa.Text(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column(
            "is_primary",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column(
            "sort_order",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["motorcycle_models.id"],
            name="fk_motorcycle_model_images_model_id_motorcycle_models",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_motorcycle_model_images"),
        sa.UniqueConstraint(
            "storage_key",
            name="uq_motorcycle_model_images_storage_key",
        ),
    )
    op.create_index(
        "ix_motorcycle_model_images_model_id",
        "motorcycle_model_images",
        ["model_id"],
        unique=False,
    )
    op.create_index(
        "uq_motorcycle_model_images_is_primary",
        "motorcycle_model_images",
        ["model_id"],
        unique=True,
        postgresql_where=sa.text("is_primary"),
    )

    op.create_table(
        "motorcycle_units",
        sa.Column("model_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("unit_code", sa.Text(), nullable=False),
        sa.Column("internal_name", sa.Text(), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.true(),
            nullable=False,
        ),
        sa.Column("availability_status", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["motorcycle_models.id"],
            name="fk_motorcycle_units_model_id_motorcycle_models",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_motorcycle_units"),
        sa.UniqueConstraint("unit_code", name="uq_motorcycle_units_unit_code"),
    )
    op.create_index(
        "ix_motorcycle_units_model_id",
        "motorcycle_units",
        ["model_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_motorcycle_units_model_id", table_name="motorcycle_units")
    op.drop_index(
        "uq_motorcycle_model_images_is_primary",
        table_name="motorcycle_model_images",
    )
    op.drop_index(
        "ix_motorcycle_model_images_model_id",
        table_name="motorcycle_model_images",
    )
    op.drop_table("motorcycle_units")
    op.drop_table("motorcycle_model_images")
    op.drop_table("motorcycle_models")
    op.drop_table("sources")
    op.drop_index("uq_locations_is_default", table_name="locations")
    op.drop_table("locations")
