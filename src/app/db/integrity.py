"""Registry of D-087 integrity rules approved in ``docs/data-model.md``.

Phase 1 only declares this registry: no triggers, constraints or DDL are
created here. Every entry is traceable to a rule already approved in
``docs/data-model.md`` (sections 6 and 9); no new business rules are added.

Simple CHECK/UNIQUE/FK constraints are not duplicated here: they are built in
model declarations through :func:`app.db.constraints.check_in` and standard
SQLAlchemy constraints. This registry covers only rules that need DDL beyond a
plain column constraint.
"""

from __future__ import annotations

from dataclasses import dataclass

APPEND_ONLY_TABLES: tuple[str, ...] = (
    "request_status_history",
    "booking_status_history",
    "request_finance_history",
    "payment_history",
    "payment_refund_history",
    "receipt_group_history",
)

IMMUTABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    "requests": ("public_no",),
    "request_finance": ("request_id",),
    "payments": (
        "request_id",
        "created_by_type",
        "created_by_client_id",
        "created_by_admin_id",
        "created_at",
        "confirmed_by_admin_id",
        "confirmed_at",
        "voided_by_admin_id",
        "voided_at",
        "void_reason",
    ),
    "payment_refunds": (
        "payment_id",
        "amount",
        "reason",
        "created_by_admin_id",
        "created_at",
    ),
    "receipts": (
        "storage_key",
        "version_no",
        "receipt_group_id",
        "request_id",
    ),
}

PROTECTED_FROM_DELETE_TABLES: tuple[str, ...] = (
    "receipts",
    "receipt_group_history",
    "request_finance",
    "payments",
    "payment_refunds",
)


@dataclass(frozen=True, slots=True)
class ParticipantLimitRule:
    """Approved 1-10 participant rule for enduro requests (docs section 9)."""

    min_count: int
    max_count: int
    enforced_at_commit: bool
    lock_parent_for_update: bool
    phase: int
    doc_ref: str


PARTICIPANT_LIMIT = ParticipantLimitRule(
    min_count=1,
    max_count=10,
    enforced_at_commit=True,
    lock_parent_for_update=True,
    phase=4,
    doc_ref="docs/data-model.md section 9; DECISIONS.md D-087 section 14",
)


@dataclass(frozen=True, slots=True)
class BikeSourceRule:
    """Approved company-bike rule, enforced by a CHECK constraint (Phase 4)."""

    table: str
    column: str
    rule: str
    mechanism: str
    phase: int
    doc_ref: str


BIKE_SOURCE_RULE = BikeSourceRule(
    table="request_participants",
    column="bike_source",
    rule="bike_source = 'company' requires motorcycle_model_id",
    mechanism="CHECK ck_request_participants_company_requires_model (resolved in Phase 4)",
    phase=4,
    doc_ref="docs/data-model.md section 5, section 9",
)


@dataclass(frozen=True, slots=True)
class PartialUniqueRule:
    """Partial unique constraint approved in docs section 9."""

    table: str
    name: str
    rule: str
    phase: int
    doc_ref: str


PARTIAL_UNIQUE_RULES: tuple[PartialUniqueRule, ...] = (
    PartialUniqueRule(
        table="locations",
        name="uq_locations_is_default",
        rule="only one default location",
        phase=2,
        doc_ref="docs/data-model.md section 3, section 9",
    ),
    PartialUniqueRule(
        table="motorcycle_model_images",
        name="uq_motorcycle_model_images_is_primary",
        rule="one primary image per model",
        phase=2,
        doc_ref="docs/data-model.md section 3, section 9",
    ),
    PartialUniqueRule(
        table="receipts",
        name="uq_receipts_current_per_group",
        rule="one current receipt version per receipt_group_id",
        phase=6,
        doc_ref="docs/data-model.md section 7, section 9",
    ),
)


@dataclass(frozen=True, slots=True)
class ExclusionRule:
    """Reservation EXCLUDE constraint approved in docs section 6 (Q-R3)."""

    table: str
    name: str
    expression: str
    predicate: str
    phase: int
    doc_ref: str


RESERVATION_EXCLUSION = ExclusionRule(
    table="motorcycle_reservations",
    name="ex_motorcycle_reservations_unit_period",
    expression="unit_id WITH =, period WITH &&",
    predicate="released_at IS NULL",
    phase=5,
    doc_ref="docs/data-model.md section 6, section 9; DECISIONS.md D-087 section 16",
)
