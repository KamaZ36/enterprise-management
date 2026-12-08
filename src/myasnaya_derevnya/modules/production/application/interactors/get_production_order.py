from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from myasnaya_derevnya.core.errors import ForbiddenError
from myasnaya_derevnya.core.identity_provider import IdentityProvider
from myasnaya_derevnya.modules.catalog.presentation.catalog_api import CatalogAPI
from myasnaya_derevnya.modules.inventory.presentation.inventory_api import (
    InventoryAPI,
)
from myasnaya_derevnya.modules.production.application.dto import (
    ProductionOrderDetail,
    ProductionOrderLineItem,
    ProductionOrderLotItem,
)
from myasnaya_derevnya.modules.production.domain.errors import (
    ProductionLocationNotFoundError,
    ProductionOrderNotFoundError,
)
from myasnaya_derevnya.modules.production.domain.permissions import READ_ORDERS
from myasnaya_derevnya.modules.production.infrastructure.repositories.production_order.base import (
    ProductionOrderRepository,
)
from myasnaya_derevnya.modules.staff.presentation.staff_api import StaffAPI


class GetProductionOrderInteractor:
    def __init__(
        self,
        identity_provider: IdentityProvider,
        staff_api: StaffAPI,
        inventory_api: InventoryAPI,
        order_repository: ProductionOrderRepository,
        catalog_api: CatalogAPI,
    ) -> None:
        self._identity_provider = identity_provider
        self._staff_api = staff_api
        self._inventory_api = inventory_api
        self._order_repository = order_repository
        self._catalog_api = catalog_api

    async def __call__(self, order_id: UUID) -> ProductionOrderDetail:
        user_id = await self._identity_provider.get_current_user_id()

        order = await self._order_repository.get_by_id(order_id)
        if order is None:
            raise ProductionOrderNotFoundError(order_id)

        location = await self._inventory_api.get_location(order.org_unit_id)
        if location is None:
            raise ProductionLocationNotFoundError(order.org_unit_id)

        allowed = await self._staff_api.can(
            user_id=user_id,
            permission=READ_ORDERS,
            org_unit_id=location.id,
        )
        if not allowed:
            raise ForbiddenError()

        names = await self._catalog_api.nomenclature_names(
            [
                line.nomenclature_id
                for line in order.lines
                if line.nomenclature_id is not None
            ]
        )

        component_nomenclature_ids = [
            line.nomenclature_id
            for line in order.components
            if line.nomenclature_id is not None
        ]
        settings = await self._catalog_api.nomenclature_stock_settings(
            component_nomenclature_ids
        )
        available = await self._inventory_api.available_lots(
            org_unit_id=order.org_unit_id,
            nomenclature_ids=component_nomenclature_ids,
        )
        available_by_nomenclature: dict[UUID, list[ProductionOrderLotItem]] = {}
        lot_unit_costs: dict[UUID, Decimal] = {}
        for lot in available:
            available_by_nomenclature.setdefault(lot.nomenclature_id, []).append(
                ProductionOrderLotItem(
                    id=lot.id,
                    code=lot.code,
                    quantity=lot.quantity,
                    expires_at=lot.expires_at,
                    unit_cost=lot.unit_cost,
                )
            )
            if lot.unit_cost is not None:
                lot_unit_costs[lot.id] = lot.unit_cost

        average_costs = await self._inventory_api.average_unit_costs(
            org_unit_id=order.org_unit_id,
            nomenclature_ids=component_nomenclature_ids,
        )

        component_line_ids = {line.id for line in order.components}
        lot_codes = await self._inventory_api.lot_codes(
            line.lot_id for line in order.lines if line.lot_id is not None
        )

        def unit_cost_for(line: object) -> int | None:
            nomenclature_id = getattr(line, "nomenclature_id", None)
            if line.id not in component_line_ids or nomenclature_id is None:
                return None

            setting = settings.get(nomenclature_id)
            if setting is not None and not setting.is_stock_tracked:
                return setting.cost_price

            lot_id = getattr(line, "lot_id", None)
            if lot_id is not None and lot_id in lot_unit_costs:
                return _rubles_to_kopecks(lot_unit_costs[lot_id])

            average = average_costs.get(nomenclature_id)
            if average is None:
                return None

            return _rubles_to_kopecks(average)

        line_unit_costs: dict[UUID, int | None] = {
            line.id: unit_cost_for(line) for line in order.lines
        }

        return ProductionOrderDetail(
            id=order.id,
            org_unit_id=order.org_unit_id,
            location_name=location.name,
            tech_card_id=order.tech_card_id,
            tech_card_code=order.tech_card_code,
            tech_card_version=order.tech_card_version,
            status=order.status,
            occurred_at=order.occurred_at,
            batch_count=order.batch_count,
            created_at=order.created_at,
            comment=order.comment,
            posted_at=order.posted_at,
            vetis_status=order.vetis_status.value,
            vetis_operation_id=order.vetis_operation_id,
            vetis_no_vsd_reason=order.vetis_no_vsd_reason,
            vetis_entered_at=order.vetis_entered_at,
            lines=[
                ProductionOrderLineItem(
                    id=line.id,
                    role=line.role,
                    planned_quantity=line.planned_quantity,
                    actual_quantity=line.actual_quantity,
                    nomenclature_id=line.nomenclature_id,
                    nomenclature_name=names.get(line.nomenclature_id)
                    if line.nomenclature_id
                    else None,
                    lot_id=line.lot_id,
                    lot_code=lot_codes.get(line.lot_id)
                    if line.lot_id is not None
                    else None,
                    expires_at=line.expires_at,
                    vetis_production_vsd_number=line.vetis_production_vsd_number,
                    vetis_production_vsd_guid=line.vetis_production_vsd_guid,
                    vetis_batch_id=line.vetis_batch_id,
                    available_lots=tuple(
                        available_by_nomenclature.get(line.nomenclature_id, ())
                    )
                    if line.id in component_line_ids
                    and line.nomenclature_id is not None
                    else (),
                    loss_kind=line.loss_kind,
                    output_kind=line.output_kind,
                    cost=line.cost_kopecks,
                    is_stock_tracked=(
                        settings[line.nomenclature_id].is_stock_tracked
                        if line.nomenclature_id in settings
                        else True
                    ),
                    cost_price=(
                        settings[line.nomenclature_id].cost_price
                        if line.nomenclature_id in settings
                        else None
                    ),
                    unit_cost=line_unit_costs.get(line.id),
                )
                for line in order.lines
            ],
        )


def _rubles_to_kopecks(value: Decimal) -> int:
    return int((value * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
