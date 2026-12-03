from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid7

from myasnaya_derevnya.modules.production.domain.entities.tech_card import TechCard
from myasnaya_derevnya.modules.production.domain.errors import (
    EmptyBatchError,
    EmptyProductionInputError,
    EmptyProductionOutputError,
    InvalidProductionLineQuantityError,
    OutputExceedsInputError,
    ProductionOrderLineNotFoundError,
    ProductionOrderNotDraftError,
    ProductionOrderNotPostedError,
    VetisReferenceRequiredError,
    WrongProductionLineRoleError,
)
from myasnaya_derevnya.modules.production.domain.services.quantity_split import (
    split_quantity,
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
from myasnaya_derevnya.modules.production.domain.value_objects.vetis_status import (
    VetisStatus,
)
from myasnaya_derevnya.utils import get_datetime_utc

ONE = Decimal(1)


@dataclass(frozen=True, slots=True)
class ProductionOrderLine:
    id: UUID
    role: SpecLineRole
    planned_quantity: Decimal
    actual_quantity: Decimal
    nomenclature_id: UUID | None = None
    lot_id: UUID | None = None
    loss_kind: LossKind | None = None
    output_kind: OutputKind | None = None
    cost_coefficient: Decimal | None = None
    expires_at: date | None = None
    vetis_production_vsd_number: str | None = None
    vetis_production_vsd_guid: UUID | None = None
    vetis_batch_id: str | None = None
    cost_kopecks: int | None = None

    def with_actual(self, quantity: Decimal) -> ProductionOrderLine:
        return replace(self, actual_quantity=quantity)

    def with_lot(self, lot_id: UUID | None) -> ProductionOrderLine:
        return replace(self, lot_id=lot_id)

    def with_expiry(self, expires_at: date | None) -> ProductionOrderLine:
        return replace(self, expires_at=expires_at)

    def with_output_vetis(
        self,
        *,
        production_vsd_number: str | None,
        production_vsd_guid: UUID | None,
        batch_id: str | None,
    ) -> ProductionOrderLine:
        return replace(
            self,
            vetis_production_vsd_number=production_vsd_number,
            vetis_production_vsd_guid=production_vsd_guid,
            vetis_batch_id=batch_id,
        )

    def with_cost(self, kopecks: int) -> ProductionOrderLine:
        return replace(self, cost_kopecks=kopecks)

    @property
    def cost_weight(self) -> Decimal:
        coefficient = (
            self.cost_coefficient if self.cost_coefficient is not None else ONE
        )

        return self.actual_quantity * coefficient


@dataclass(frozen=True, slots=True)
class ManualProductionLine:
    """Строка задания, введённая вручную: без техкарты.

    Для входа количество обязательно, для выхода — необязательно:
    факт выхода цех вводит при проведении.
    """

    nomenclature_id: UUID
    quantity: Decimal = Decimal(0)


class ProductionOrder:
    def __init__(
        self,
        id: UUID,
        org_unit_id: UUID,
        tech_card_id: UUID | None,
        tech_card_code: str | None,
        tech_card_version: int | None,
        status: ProductionOrderStatus,
        occurred_at: datetime,
        batch_count: Decimal,
        created_at: datetime,
        lines: list[ProductionOrderLine],
        created_by: UUID | None = None,
        comment: str | None = None,
        posted_at: datetime | None = None,
        vetis_status: VetisStatus = VetisStatus.NOT_SPECIFIED,
        vetis_operation_id: str | None = None,
        vetis_no_vsd_reason: str | None = None,
        vetis_entered_by: UUID | None = None,
        vetis_entered_at: datetime | None = None,
    ) -> None:
        self._id = id
        self._org_unit_id = org_unit_id
        self._tech_card_id = tech_card_id
        self._tech_card_code = tech_card_code
        self._tech_card_version = tech_card_version
        self._status = status
        self._occurred_at = occurred_at
        self._batch_count = batch_count
        self._created_at = created_at
        self._lines = lines
        self._created_by = created_by
        self._comment = comment
        self._posted_at = posted_at
        self._vetis_status = vetis_status
        self._vetis_operation_id = vetis_operation_id
        self._vetis_no_vsd_reason = vetis_no_vsd_reason
        self._vetis_entered_by = vetis_entered_by
        self._vetis_entered_at = vetis_entered_at

    @classmethod
    def create(
        cls,
        *,
        org_unit_id: UUID,
        tech_card: TechCard,
        batch_count: Decimal,
        occurred_at: datetime,
        created_by: UUID | None = None,
        comment: str | None = None,
    ) -> ProductionOrder:
        if batch_count <= 0:
            raise EmptyBatchError()

        # Сырьё списывается по норме, а фактический выход цех вводит сам:
        # иначе проведение без правок записывало бы план как факт.
        lines = [
            ProductionOrderLine(
                id=uuid7(),
                role=line.role,
                planned_quantity=line.quantity * batch_count,
                actual_quantity=(
                    line.quantity * batch_count
                    if line.role is SpecLineRole.COMPONENT
                    else Decimal(0)
                ),
                nomenclature_id=line.nomenclature_id,
                loss_kind=line.loss_kind,
                output_kind=line.output_kind,
                cost_coefficient=line.cost_coefficient,
            )
            for line in tech_card.lines
        ]

        return cls(
            id=uuid7(),
            org_unit_id=org_unit_id,
            tech_card_id=tech_card.id,
            tech_card_code=tech_card.code,
            tech_card_version=tech_card.version,
            status=ProductionOrderStatus.DRAFT,
            occurred_at=occurred_at,
            batch_count=batch_count,
            created_at=get_datetime_utc(),
            lines=lines,
            created_by=created_by,
            comment=comment,
        )

    @classmethod
    def create_manual(
        cls,
        *,
        org_unit_id: UUID,
        components: Sequence[ManualProductionLine],
        outputs: Sequence[ManualProductionLine],
        occurred_at: datetime,
        created_by: UUID | None = None,
        comment: str | None = None,
    ) -> ProductionOrder:
        """Задание без техкарты: вход и выход задаются вручную.

        Сырьё списывается введённым количеством, фактический выход цех
        вводит при проведении — так же, как в задании по техкарте.
        """
        if not components:
            raise EmptyProductionInputError()
        if not outputs:
            raise EmptyProductionOutputError()

        lines: list[ProductionOrderLine] = []

        for component in components:
            if component.quantity <= 0:
                raise InvalidProductionLineQuantityError()
            lines.append(
                ProductionOrderLine(
                    id=uuid7(),
                    role=SpecLineRole.COMPONENT,
                    planned_quantity=component.quantity,
                    actual_quantity=component.quantity,
                    nomenclature_id=component.nomenclature_id,
                )
            )

        for output in outputs:
            if output.quantity < 0:
                raise InvalidProductionLineQuantityError()
            lines.append(
                ProductionOrderLine(
                    id=uuid7(),
                    role=SpecLineRole.OUTPUT,
                    planned_quantity=output.quantity,
                    actual_quantity=Decimal(0),
                    nomenclature_id=output.nomenclature_id,
                    output_kind=OutputKind.MAIN,
                )
            )

        return cls(
            id=uuid7(),
            org_unit_id=org_unit_id,
            tech_card_id=None,
            tech_card_code=None,
            tech_card_version=None,
            status=ProductionOrderStatus.DRAFT,
            occurred_at=occurred_at,
            batch_count=ONE,
            created_at=get_datetime_utc(),
            lines=lines,
            created_by=created_by,
            comment=comment,
        )

    @property
    def id(self) -> UUID:
        return self._id

    @property
    def org_unit_id(self) -> UUID:
        return self._org_unit_id

    @property
    def tech_card_id(self) -> UUID | None:
        return self._tech_card_id

    @property
    def tech_card_code(self) -> str | None:
        return self._tech_card_code

    @property
    def tech_card_version(self) -> int | None:
        return self._tech_card_version

    @property
    def status(self) -> ProductionOrderStatus:
        return self._status

    @property
    def occurred_at(self) -> datetime:
        return self._occurred_at

    @property
    def batch_count(self) -> Decimal:
        return self._batch_count

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def created_by(self) -> UUID | None:
        return self._created_by

    @property
    def comment(self) -> str | None:
        return self._comment

    @property
    def posted_at(self) -> datetime | None:
        return self._posted_at

    @property
    def vetis_status(self) -> VetisStatus:
        return self._vetis_status

    @property
    def vetis_operation_id(self) -> str | None:
        return self._vetis_operation_id

    @property
    def vetis_no_vsd_reason(self) -> str | None:
        return self._vetis_no_vsd_reason

    @property
    def vetis_entered_by(self) -> UUID | None:
        return self._vetis_entered_by

    @property
    def vetis_entered_at(self) -> datetime | None:
        return self._vetis_entered_at

    @property
    def is_draft(self) -> bool:
        return self._status is ProductionOrderStatus.DRAFT

    @property
    def lines(self) -> list[ProductionOrderLine]:
        return list(self._lines)

    @property
    def components(self) -> list[ProductionOrderLine]:
        return [line for line in self._lines if line.role is SpecLineRole.COMPONENT]

    @property
    def outputs(self) -> list[ProductionOrderLine]:
        return [line for line in self._lines if line.role is SpecLineRole.OUTPUT]

    @property
    def losses(self) -> list[ProductionOrderLine]:
        return [line for line in self._lines if line.role is SpecLineRole.LOSS]

    def add_component(
        self, *, nomenclature_id: UUID, quantity: Decimal
    ) -> UUID:
        """Добавляет вход в черновик задания.

        Нужно, когда в техкарте не хватило строки или ручное задание
        создали без части сырья. Партию цех выберет в карточке.
        """
        if not self.is_draft:
            raise ProductionOrderNotDraftError()
        if quantity <= 0:
            raise InvalidProductionLineQuantityError()

        line = ProductionOrderLine(
            id=uuid7(),
            role=SpecLineRole.COMPONENT,
            planned_quantity=quantity,
            actual_quantity=quantity,
            nomenclature_id=nomenclature_id,
        )
        self._lines = [*self._lines, line]

        return line.id

    def set_actual(self, line_id: UUID, quantity: Decimal) -> None:
        if not self.is_draft:
            raise ProductionOrderNotDraftError()
        if not any(line.id == line_id for line in self._lines):
            raise ProductionOrderLineNotFoundError(line_id)

        self._lines = [
            line.with_actual(quantity) if line.id == line_id else line
            for line in self._lines
        ]

    def set_lot(self, line_id: UUID, lot_id: UUID | None) -> None:
        if not self.is_draft:
            raise ProductionOrderNotDraftError()

        line = self._line(line_id)
        if line.role is not SpecLineRole.COMPONENT:
            raise WrongProductionLineRoleError(
                line_id=line_id, expected_role=SpecLineRole.COMPONENT.value
            )

        self._lines = [
            item.with_lot(lot_id) if item.id == line_id else item
            for item in self._lines
        ]

    def set_expires_at(self, line_id: UUID, expires_at: date | None) -> None:
        if not self.is_draft:
            raise ProductionOrderNotDraftError()

        line = self._line(line_id)
        if line.role is not SpecLineRole.OUTPUT:
            raise WrongProductionLineRoleError(
                line_id=line_id, expected_role=SpecLineRole.OUTPUT.value
            )

        self._lines = [
            item.with_expiry(expires_at) if item.id == line_id else item
            for item in self._lines
        ]

    def set_vetis(
        self,
        *,
        status: VetisStatus,
        operation_id: str | None,
        no_vsd_reason: str | None,
        entered_by: UUID | None,
    ) -> None:
        """Фиксирует связь с ВетИСом. Не привязана к статусу документа."""
        if status is VetisStatus.MANUAL and not operation_id:
            raise VetisReferenceRequiredError()

        if status is VetisStatus.MANUAL:
            self._vetis_operation_id = operation_id
            self._vetis_no_vsd_reason = None
        elif status is VetisStatus.NO_VSD:
            self._vetis_operation_id = None
            self._vetis_no_vsd_reason = no_vsd_reason
        else:
            self._vetis_operation_id = None
            self._vetis_no_vsd_reason = None

        self._vetis_status = status
        self._vetis_entered_by = entered_by
        self._vetis_entered_at = get_datetime_utc()

    def set_output_vetis(
        self,
        *,
        line_id: UUID,
        production_vsd_number: str | None = None,
        production_vsd_guid: UUID | None = None,
        batch_id: str | None = None,
    ) -> None:
        line = self._line(line_id)
        if line.role is not SpecLineRole.OUTPUT:
            raise WrongProductionLineRoleError(
                line_id=line_id, expected_role=SpecLineRole.OUTPUT.value
            )

        self._lines = [
            item.with_output_vetis(
                production_vsd_number=production_vsd_number,
                production_vsd_guid=production_vsd_guid,
                batch_id=batch_id,
            )
            if item.id == line_id
            else item
            for item in self._lines
        ]

    def apply_output_lots(self, lot_ids: Mapping[UUID, UUID | None]) -> None:
        """Запоминает партии, созданные при проведении по выходным строкам."""
        self._lines = [
            replace(item, lot_id=lot_ids[item.id])
            if item.id in lot_ids and item.role is SpecLineRole.OUTPUT
            else item
            for item in self._lines
        ]

    def post(self) -> None:
        if not self.is_draft:
            raise ProductionOrderNotDraftError()

        inputs = sum(
            (line.actual_quantity for line in self.components), start=Decimal(0)
        )
        outputs = sum(
            (line.actual_quantity for line in self.outputs), start=Decimal(0)
        )

        if not self.outputs or outputs <= 0:
            raise EmptyProductionOutputError()
        if not self.components or inputs <= 0:
            raise EmptyProductionInputError()

        residual = inputs - outputs
        if residual < 0:
            raise OutputExceedsInputError()

        self._lines = [
            *self.components,
            *self.outputs,
            *self._loss_lines(residual),
        ]
        self._status = ProductionOrderStatus.POSTED
        self._posted_at = get_datetime_utc()

    def reset_posting(self) -> None:
        """Возвращает проведённое задание в черновик после сторно движений."""

        if self._status is not ProductionOrderStatus.POSTED:
            raise ProductionOrderNotPostedError()

        self._status = ProductionOrderStatus.DRAFT
        self._posted_at = None
        self._lines = [
            replace(line, cost_kopecks=None, lot_id=None)
            if line.role is SpecLineRole.OUTPUT
            else line
            for line in self._lines
        ]

    def apply_costs(self, costs: Mapping[UUID, int]) -> None:
        self._lines = [
            line.with_cost(costs[line.id]) if line.id in costs else line
            for line in self._lines
        ]

    def cancel(self) -> None:
        if not self.is_draft:
            raise ProductionOrderNotDraftError()

        self._status = ProductionOrderStatus.CANCELLED

    def _line(self, line_id: UUID) -> ProductionOrderLine:
        for line in self._lines:
            if line.id == line_id:
                return line

        raise ProductionOrderLineNotFoundError(line_id)

    def _loss_lines(self, residual: Decimal) -> list[ProductionOrderLine]:
        planned = self.losses

        if residual == 0:
            return [line.with_actual(Decimal(0)) for line in planned]
        if not planned:
            return [
                ProductionOrderLine(
                    id=uuid7(),
                    role=SpecLineRole.LOSS,
                    planned_quantity=residual,
                    actual_quantity=residual,
                )
            ]

        parts = split_quantity(residual, [line.planned_quantity for line in planned])

        return [
            line.with_actual(part)
            for line, part in zip(planned, parts, strict=True)
        ]
