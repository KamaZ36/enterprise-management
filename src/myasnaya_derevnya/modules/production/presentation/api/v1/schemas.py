from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from myasnaya_derevnya.modules.production.application.dto import (
    ProductionOrderDetail,
    ProductionOrderLineItem,
    ProductionOrderListItem,
    TechCardDetail,
    TechCardLineItem,
    TechCardListItem,
)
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
from myasnaya_derevnya.modules.production.domain.value_objects.vetis_status import (
    VetisStatus,
)


class TechCardLineSchema(BaseModel):
    id: UUID
    role: SpecLineRole
    quantity: Decimal
    nomenclature_id: UUID | None = None
    nomenclature_name: str | None = None
    loss_kind: LossKind | None = None
    output_kind: OutputKind | None = None
    cost_coefficient: Decimal | None = None

    @classmethod
    def from_dto(cls, item: TechCardLineItem) -> TechCardLineSchema:
        return cls(
            id=item.id,
            role=item.role,
            quantity=item.quantity,
            nomenclature_id=item.nomenclature_id,
            nomenclature_name=item.nomenclature_name,
            loss_kind=item.loss_kind,
            output_kind=item.output_kind,
            cost_coefficient=item.cost_coefficient,
        )


class TechCardListItemSchema(BaseModel):
    id: UUID
    code: str
    version: int
    name: str
    basis: TechCardBasis
    created_at: datetime
    line_count: int
    valid_from: date | None = None
    comment: str | None = None

    @classmethod
    def from_dto(cls, item: TechCardListItem) -> TechCardListItemSchema:
        return cls(
            id=item.id,
            code=item.code,
            version=item.version,
            name=item.name,
            basis=item.basis,
            created_at=item.created_at,
            line_count=item.line_count,
            valid_from=item.valid_from,
            comment=item.comment,
        )


class TechCardListSchema(BaseModel):
    items: list[TechCardListItemSchema]
    total: int


class TechCardDetailSchema(BaseModel):
    id: UUID
    code: str
    version: int
    name: str
    basis: TechCardBasis
    created_at: datetime
    lines: list[TechCardLineSchema]
    valid_from: date | None = None
    comment: str | None = None

    @classmethod
    def from_dto(cls, item: TechCardDetail) -> TechCardDetailSchema:
        return cls(
            id=item.id,
            code=item.code,
            version=item.version,
            name=item.name,
            basis=item.basis,
            created_at=item.created_at,
            lines=[TechCardLineSchema.from_dto(line) for line in item.lines],
            valid_from=item.valid_from,
            comment=item.comment,
        )


class TechCardLineInputSchema(BaseModel):
    role: SpecLineRole
    quantity: Decimal = Field(gt=0)
    nomenclature_id: UUID | None = None
    loss_kind: LossKind | None = None
    output_kind: OutputKind | None = None
    cost_coefficient: Decimal | None = Field(default=None, gt=0)


class CreateTechCardSchema(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=255)
    basis: TechCardBasis
    lines: list[TechCardLineInputSchema] = Field(min_length=1)
    valid_from: date | None = None
    comment: str | None = None


class ProductionOrderLotSchema(BaseModel):
    id: UUID
    code: str
    quantity: Decimal
    expires_at: date | None = None
    unit_cost: Decimal | None = None


class ProductionOrderLineSchema(BaseModel):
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
    available_lots: list[ProductionOrderLotSchema] = Field(default_factory=list)

    @classmethod
    def from_dto(cls, item: ProductionOrderLineItem) -> ProductionOrderLineSchema:
        return cls(
            id=item.id,
            role=item.role,
            planned_quantity=item.planned_quantity,
            actual_quantity=item.actual_quantity,
            nomenclature_id=item.nomenclature_id,
            nomenclature_name=item.nomenclature_name,
            lot_id=item.lot_id,
            lot_code=item.lot_code,
            expires_at=item.expires_at,
            vetis_production_vsd_number=item.vetis_production_vsd_number,
            vetis_production_vsd_guid=item.vetis_production_vsd_guid,
            vetis_batch_id=item.vetis_batch_id,
            loss_kind=item.loss_kind,
            output_kind=item.output_kind,
            cost=item.cost,
            is_stock_tracked=item.is_stock_tracked,
            cost_price=item.cost_price,
            unit_cost=item.unit_cost,
            available_lots=[
                ProductionOrderLotSchema(
                    id=lot.id,
                    code=lot.code,
                    quantity=lot.quantity,
                    expires_at=lot.expires_at,
                    unit_cost=lot.unit_cost,
                )
                for lot in item.available_lots
            ],
        )


class ProductionOrderListItemSchema(BaseModel):
    id: UUID
    org_unit_id: UUID
    tech_card_id: UUID | None = None
    tech_card_code: str | None = None
    tech_card_version: int | None = None
    status: ProductionOrderStatus
    occurred_at: datetime
    batch_count: Decimal
    created_at: datetime
    posted_at: datetime | None = None
    location_name: str | None = None
    vetis_status: VetisStatus = VetisStatus.NOT_SPECIFIED

    @classmethod
    def from_dto(
        cls, item: ProductionOrderListItem
    ) -> ProductionOrderListItemSchema:
        return cls(
            id=item.id,
            org_unit_id=item.org_unit_id,
            tech_card_id=item.tech_card_id,
            tech_card_code=item.tech_card_code,
            tech_card_version=item.tech_card_version,
            status=item.status,
            occurred_at=item.occurred_at,
            batch_count=item.batch_count,
            created_at=item.created_at,
            posted_at=item.posted_at,
            location_name=item.location_name,
            vetis_status=VetisStatus(item.vetis_status),
        )


class ProductionOrderListSchema(BaseModel):
    items: list[ProductionOrderListItemSchema]
    total: int


class ProductionOrderDetailSchema(BaseModel):
    id: UUID
    org_unit_id: UUID
    tech_card_id: UUID | None = None
    tech_card_code: str | None = None
    tech_card_version: int | None = None
    status: ProductionOrderStatus
    occurred_at: datetime
    batch_count: Decimal
    created_at: datetime
    lines: list[ProductionOrderLineSchema]
    comment: str | None = None
    posted_at: datetime | None = None
    location_name: str | None = None
    vetis_status: VetisStatus = VetisStatus.NOT_SPECIFIED
    vetis_operation_id: str | None = None
    vetis_no_vsd_reason: str | None = None
    vetis_entered_at: datetime | None = None

    @classmethod
    def from_dto(
        cls, item: ProductionOrderDetail
    ) -> ProductionOrderDetailSchema:
        return cls(
            id=item.id,
            org_unit_id=item.org_unit_id,
            tech_card_id=item.tech_card_id,
            tech_card_code=item.tech_card_code,
            tech_card_version=item.tech_card_version,
            status=item.status,
            occurred_at=item.occurred_at,
            batch_count=item.batch_count,
            created_at=item.created_at,
            lines=[
                ProductionOrderLineSchema.from_dto(line) for line in item.lines
            ],
            comment=item.comment,
            posted_at=item.posted_at,
            location_name=item.location_name,
            vetis_status=VetisStatus(item.vetis_status),
            vetis_operation_id=item.vetis_operation_id,
            vetis_no_vsd_reason=item.vetis_no_vsd_reason,
            vetis_entered_at=item.vetis_entered_at,
        )


class ManualProductionLineSchema(BaseModel):
    nomenclature_id: UUID
    quantity: Decimal = Field(default=Decimal(0), ge=0)


class CreateProductionOrderSchema(BaseModel):
    """Задание по техкарте или вручную.

    По техкарте: ``tech_card_id`` + ``batch_count``.
    Вручную: ``components`` (сырьё с количеством) и ``outputs`` (что
    выпускаем; фактическое количество вводится при проведении).
    """

    org_unit_id: UUID
    occurred_at: datetime
    tech_card_id: UUID | None = None
    batch_count: Decimal | None = Field(default=None, gt=0)
    components: list[ManualProductionLineSchema] = Field(default_factory=list)
    outputs: list[ManualProductionLineSchema] = Field(default_factory=list)
    comment: str | None = None

    @model_validator(mode="after")
    def validate_mode(self) -> CreateProductionOrderSchema:
        if self.tech_card_id is not None:
            if self.batch_count is None:
                raise ValueError(
                    "Для задания по техкарте укажите количество закладок"
                )
            return self

        if not self.components:
            raise ValueError("Добавьте хотя бы одну строку сырья")
        if not self.outputs:
            raise ValueError("Добавьте хотя бы один вид готовой продукции")

        return self


class ProductionOrderActualSchema(BaseModel):
    line_id: UUID
    quantity: Decimal = Field(ge=0)
    lot_id: UUID | None = None
    expires_at: date | None = None


class UpdateProductionOrderSchema(BaseModel):
    actuals: list[ProductionOrderActualSchema] = Field(min_length=1)


class AddProductionComponentSchema(BaseModel):
    nomenclature_id: UUID
    quantity: Decimal = Field(gt=0)


class CreatedProductionSchema(BaseModel):
    id: UUID


class ProductionOutputVetisSchema(BaseModel):
    line_id: UUID
    production_vsd_number: str | None = Field(default=None, max_length=64)
    production_vsd_guid: UUID | None = None
    batch_id: str | None = Field(default=None, max_length=255)


class SetProductionOrderVetisSchema(BaseModel):
    status: VetisStatus
    operation_id: str | None = Field(default=None, max_length=64)
    no_vsd_reason: str | None = Field(default=None, max_length=255)
    outputs: list[ProductionOutputVetisSchema] = Field(default_factory=list)
