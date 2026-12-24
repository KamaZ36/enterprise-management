from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ReceiptListItem:
    id: UUID
    org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    supplier_name: str | None
    supplier_document_number: str | None
    line_count: int
    total_kopecks: int
    edo_document_number: str | None = None
    number: str | None = None


@dataclass(frozen=True, slots=True)
class ReceiptLineItem:
    id: UUID
    nomenclature_id: UUID
    quantity: Decimal
    unit_cost: Decimal
    total_kopecks: int
    lot_code: str | None
    expires_at: date | None
    nomenclature_name: str | None = None
    vetis_vsd_number: str | None = None
    vetis_vsd_guid: UUID | None = None
    vetis_batch_id: str | None = None
    vetis_product_item_guid: UUID | None = None
    requires_vetis: bool = False


@dataclass(frozen=True, slots=True)
class ReceiptDetail:
    id: UUID
    org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    supplier_name: str | None
    supplier_document_number: str | None
    comment: str | None
    lines: list[ReceiptLineItem]
    edo_document_id: UUID | None = None
    edo_document_number: str | None = None
    number: str | None = None


@dataclass(frozen=True, slots=True)
class WriteOffListItem:
    id: UUID
    org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    reason: str | None
    line_count: int
    number: str | None = None


@dataclass(frozen=True, slots=True)
class WriteOffLineItem:
    id: UUID
    nomenclature_id: UUID
    quantity: Decimal
    lot_code: str | None
    nomenclature_name: str | None = None


@dataclass(frozen=True, slots=True)
class WriteOffDetail:
    id: UUID
    org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    reason: str | None
    comment: str | None
    lines: list[WriteOffLineItem]
    number: str | None = None


@dataclass(frozen=True, slots=True)
class ShipmentListItem:
    id: UUID
    org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    recipient: str
    line_count: int
    number: str | None = None


@dataclass(frozen=True, slots=True)
class ShipmentLineItem:
    id: UUID
    nomenclature_id: UUID
    quantity: Decimal
    lot_code: str | None
    nomenclature_name: str | None = None


@dataclass(frozen=True, slots=True)
class ShipmentDetail:
    id: UUID
    org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    recipient: str
    comment: str | None
    lines: list[ShipmentLineItem]
    number: str | None = None


@dataclass(frozen=True, slots=True)
class BalanceListItem:
    org_unit_id: UUID
    nomenclature_id: UUID
    quantity: Decimal
    nomenclature_name: str | None = None
    average_unit_cost: Decimal | None = None
    total_value_kopecks: int | None = None


@dataclass(frozen=True, slots=True)
class LotBalanceListItem:
    org_unit_id: UUID
    nomenclature_id: UUID
    lot_id: UUID
    lot_code: str
    quantity: Decimal
    expires_at: date | None = None
    produced_at: date | None = None
    supplier_name: str | None = None
    nomenclature_name: str | None = None
    unit_cost: Decimal | None = None
    total_value_kopecks: int | None = None
    vetis_vsd_number: str | None = None
    vetis_vsd_guid: UUID | None = None
    vetis_batch_id: str | None = None


@dataclass(frozen=True, slots=True)
class MovementListItem:
    id: UUID
    occurred_at: datetime
    org_unit_id: UUID
    nomenclature_id: UUID
    movement_type: str
    quantity: Decimal
    lot_id: UUID | None = None
    lot_code: str | None = None
    total_cost_kopecks: int | None = None
    nomenclature_name: str | None = None
    location_name: str | None = None


@dataclass(frozen=True, slots=True)
class LocationListItem:
    id: UUID
    name: str
    is_active: bool
    type: str = ""


@dataclass(frozen=True, slots=True)
class TransferListItem:
    id: UUID
    from_org_unit_id: UUID
    to_org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    comment: str | None
    line_count: int
    number: str | None = None


@dataclass(frozen=True, slots=True)
class TransferLineItem:
    id: UUID
    nomenclature_id: UUID
    quantity: Decimal
    lot_code: str | None
    nomenclature_name: str | None = None


@dataclass(frozen=True, slots=True)
class TransferDetail:
    id: UUID
    from_org_unit_id: UUID
    to_org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    comment: str | None
    lines: list[TransferLineItem]
    number: str | None = None


@dataclass(frozen=True, slots=True)
class InventoryCountListItem:
    id: UUID
    org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    comment: str | None
    line_count: int
    number: str | None = None


@dataclass(frozen=True, slots=True)
class InventoryCountLineItem:
    id: UUID
    nomenclature_id: UUID
    counted_quantity: Decimal
    lot_code: str | None
    nomenclature_name: str | None = None


@dataclass(frozen=True, slots=True)
class InventoryCountDetail:
    id: UUID
    org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    comment: str | None
    lines: list[InventoryCountLineItem]
    number: str | None = None


@dataclass(frozen=True, slots=True)
class OpeningBalanceListItem:
    id: UUID
    org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    comment: str | None
    line_count: int
    total_kopecks: int
    number: str | None = None


@dataclass(frozen=True, slots=True)
class OpeningBalanceLineItem:
    id: UUID
    nomenclature_id: UUID
    quantity: Decimal
    unit_cost: Decimal
    total_kopecks: int
    lot_code: str | None
    expires_at: date | None
    nomenclature_name: str | None = None


@dataclass(frozen=True, slots=True)
class OpeningBalanceDetail:
    id: UUID
    org_unit_id: UUID
    status: str
    occurred_at: datetime
    posted_at: datetime | None
    comment: str | None
    lines: list[OpeningBalanceLineItem]
    number: str | None = None


@dataclass(frozen=True, slots=True)
class KnownCostCandidate:
    unit_cost: Decimal
    source_org_unit_id: UUID
    source_kind: str


@dataclass(frozen=True, slots=True)
class OpeningBalanceCostSuggestion:
    unit_cost: Decimal | None = None
    source_org_unit_id: UUID | None = None
    source_org_unit_name: str | None = None
    source_kind: str | None = None
