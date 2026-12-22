"""Approved motorcycle catalog seed data for D-087 Phase 2.

Descriptions are copied verbatim from PROJECT_CONTEXT.md section 3.5,
table "Карточки каталога и физические экземпляры".
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class ModelSeed:
    model_key: str
    title: str
    power_hp: int
    description: str | None
    hourly_price: Decimal
    weekend_hourly_price: Decimal | None
    storage_key: str
    is_active: bool = True
    sort_order: int = 0


@dataclass(frozen=True, slots=True)
class UnitSeed:
    unit_code: str
    model_key: str
    is_active: bool = True
    availability_status: str | None = None
    internal_name: str | None = None
    notes: str | None = None


MODELS_SEED: tuple[ModelSeed, ...] = (
    ModelSeed(
        model_key="kews_k16",
        title="Kews K16",
        power_hp=28,
        description=(
            "Новый красивый мощный мотоцикл. Полноразмерный, но низкий, "
            "послушный и тяговитый. Выбор для тех, кто хочет больше, чем "
            "поездки по полям и грунтовкам."
        ),
        hourly_price=Decimal("2500.00"),
        weekend_hourly_price=None,
        storage_key="catalog/kews-k16/main.webp",
    ),
    ModelSeed(
        model_key="kayo_k1_250mx",
        title="Kayo K1 250MX",
        power_hp=21,
        description=(
            "Среднеразмерный мотоцикл на 172 моторе для людей с невысоким "
            "ростом, подростков и девушек. Лёгкий и компактный, но при этом "
            "тяговитый и быстрый."
        ),
        hourly_price=Decimal("2000.00"),
        weekend_hourly_price=None,
        storage_key="catalog/kayo-k1-250mx/main.webp",
    ),
    ModelSeed(
        model_key="hengjian_mt250_2t",
        title="Hengjian MT250 2T",
        power_hp=31,
        description=(
            "«Молодой брат» из Китая. Двухтактная техника для более опытных "
            "райдеров: более резкий, техничный и яркий по ощущениям."
        ),
        hourly_price=Decimal("3500.00"),
        weekend_hourly_price=None,
        storage_key="catalog/hengjian-mt250-2t/main.webp",
    ),
    ModelSeed(
        model_key="yamaha_wr250f",
        title="Yamaha WR250F",
        power_hp=44,
        description=(
            "Чистокровный японский эндуро. Мощный, мягкий, идеален для "
            "новичка: прощает ошибки, удобная посадка, великолепная подвеска "
            "для кочек, ям и небольших брёвен. Отличный выбор для уверенного "
            "старта."
        ),
        hourly_price=Decimal("3500.00"),
        weekend_hourly_price=None,
        storage_key="catalog/yamaha-wr250f/main.webp",
    ),
    ModelSeed(
        model_key="sharmax_sport_190",
        title="Pitbike Sharmax Sport 190",
        power_hp=12,
        description=(
            "Суперлёгкий вес — 55 кг, подходит для девушек и подростков. "
            "Честный и сверхнадёжный 110-кубовый мотор. Маневренный, прощает "
            "ошибки новичка и готовит к полноценному полноразмерному эндуро."
        ),
        hourly_price=Decimal("1500.00"),
        weekend_hourly_price=Decimal("2000.00"),
        storage_key="catalog/sharmax-sport-190/main.webp",
    ),
    ModelSeed(
        model_key="arctic_leopard_clouded_xe_pro_s_2026",
        title="Arctic Leopard Clouded XE PRO S 2026",
        power_hp=30,
        description=(
            "Революционный электрический мотоцикл, готовый к жёсткому "
            "хард-эндуро: безумный крутящий момент, длинноходная регулируемая "
            "подвеска KKE сглаживает брёвна, камни и кочки, а цепкая "
            "внедорожная резина гарантирует уверенный зацеп. При этом подойдёт "
            "девушкам и подросткам: высота всего 830 мм, вес 71 кг."
        ),
        hourly_price=Decimal("4000.00"),
        weekend_hourly_price=None,
        storage_key=(
            "catalog/arctic-leopard-clouded-xe-pro-s-2026/main.webp"
        ),
    ),
)


UNITS_SEED: tuple[UnitSeed, ...] = (
    UnitSeed(unit_code="KEWS-K16-01", model_key="kews_k16"),
    UnitSeed(unit_code="KEWS-K16-02", model_key="kews_k16"),
    UnitSeed(unit_code="KEWS-K16-03", model_key="kews_k16"),
    UnitSeed(unit_code="KAYO-K1-250MX-01", model_key="kayo_k1_250mx"),
    UnitSeed(unit_code="HENGJIAN-MT250-2T-01", model_key="hengjian_mt250_2t"),
    UnitSeed(unit_code="YAMAHA-WR250F-01", model_key="yamaha_wr250f"),
    UnitSeed(unit_code="SHARMAX-190-01", model_key="sharmax_sport_190"),
    UnitSeed(unit_code="SHARMAX-190-02", model_key="sharmax_sport_190"),
    UnitSeed(
        unit_code="ARCTIC-LEOPARD-XE-PRO-S-01",
        model_key="arctic_leopard_clouded_xe_pro_s_2026",
    ),
)
