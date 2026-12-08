from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from myasnaya_derevnya.modules.production.domain.value_objects.loss_kind import (
    LossKind,
)
from myasnaya_derevnya.modules.production.domain.value_objects.order_status import (
    ProductionOrderStatus,
)
from myasnaya_derevnya.modules.production.domain.value_objects.spec_line_role import (
    OutputKind,
    SpecLineRole,
)
from myasnaya_derevnya.modules.production.domain.value_objects.tech_card_basis import (
    TechCardBasis,
)


@dataclass(frozen=True, slots=True)
class TechCardLineItem:
    id: UUID
    role: SpecLineRole
    nomenclature_id: UUID | None
    quantity: Decimal
    nomenclature_name: str | None = None
    loss_kind: LossKind | None = None
    output_kind: OutputKind | None = None
    cost_coefficient: Decimal | None = None


@dataclass(frozen=True, slots=True)
class TechCardListItem:
    id: UUID
    code: str
    version: int
    name: str
    basis: TechCardBasis
    created_at: datetime
    line_count: int
    valid_from: date | None = None
    comment: str | None = None


@dataclass(frozen=True, slots=True)
class TechCardDetail:
    id: UUID
    code: str
    version: int
    name: str
    basis: TechCardBasis
    created_at: datetime
    lines: list[TechCardLineItem]
    valid_from: date | None = None
    comment: str | None = None


@dataclass(frozen=True, slots=True)
class TechCardPage:
    items: list[TechCardListItem]
    total: int


@dataclass(frozen=True, slots=True)
class ProductionOrderLotItem:
    id: UUID
    code: str
    quantity: Decimal
    expires_at: date | None = None
    unit_cost: Decimal | None = None


@dataclass(frozen=True, slots=True)
class ProductionOrderLineItem:
    id: UUID
    role: SpecLineRole
    planned_quantity: Decimal
    actual_quantity: Decimal
    nomenclature_id: UUID | None = None
    nomenclature_name: str | None = None
    lot_id: UUID | None = None
    lot_code: str | None = None
    expires_at: date | None = None
    vetis_production_vsd_number: str | None = None
    vetis_production_vsd_guid: UUID | None = None
    vetis_batch_id: str | None = None
    loss_kind: LossKind | None = None
    output_kind: OutputKind | None = None
    cost: int | None = None
    is_stock_tracked: bool = True
    cost_price: int | None = None
    unit_cost: int | None = None
    available_lots: tuple[ProductionOrderLotItem, ...] = ()


@dataclass(frozen=True, slots=True)
class ProductionOrderListItem:
    id: UUID
    org_unit_id: UUID
    tech_card_id: UUID | None
    tech_card_code: str | None
    tech_card_version: int | None
    status: ProductionOrderStatus
    occurred_at: datetime
    batch_count: Decimal
    created_at: datetime
    posted_at: datetime | None = None
    location_name: str | None = None
    vetis_status: str = "not_specified"


@dataclass(frozen=True, slots=True)
class ProductionOrderDetail:
    id: UUID
    org_unit_id: UUID
    tech_card_id: UUID | None
    tech_card_code: str | None
    tech_card_version: int | None
    status: ProductionOrderStatus
    occurred_at: datetime
    batch_count: Decimal
    created_at: datetime
    lines: list[ProductionOrderLineItem]
    comment: str | None = None
    posted_at: datetime | None = None
    location_name: str | None = None
    vetis_status: str = "not_specified"
    vetis_operation_id: str | None = None
    vetis_no_vsd_reason: str | None = None
    vetis_entered_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class ProductionOrderPage:
    items: list[ProductionOrderListItem]
    total: int
