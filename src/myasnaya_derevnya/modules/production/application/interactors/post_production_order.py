import logging
from uuid import UUID

from myasnaya_derevnya.core.database.transaction_manager.base import TransactionManager
from myasnaya_derevnya.core.errors import ForbiddenError
from myasnaya_derevnya.core.identity_provider import IdentityProvider
from myasnaya_derevnya.modules.catalog.presentation.catalog_api import CatalogAPI
from myasnaya_derevnya.modules.inventory.presentation.inventory_api import (
    InventoryAPI,
    ProductionIssue,
    ProductionMaterial,
    ProductionReceipt,
)
from myasnaya_derevnya.modules.production.domain.entities.production_order import (
    ProductionOrder,
)
from myasnaya_derevnya.modules.production.domain.errors import (
    MaterialCostPriceRequiredError,
    ProductionLocationNotFoundError,
    ProductionOrderNotFoundError,
)
from myasnaya_derevnya.modules.production.domain.permissions import POST_ORDER
from myasnaya_derevnya.modules.production.infrastructure.repositories.production_order.base import (
    ProductionOrderRepository,
)
from myasnaya_derevnya.modules.staff.presentation.staff_api import StaffAPI

logger = logging.getLogger(__name__)


class PostProductionOrderInteractor:
    def __init__(
        self,
        identity_provider: IdentityProvider,
        staff_api: StaffAPI,
        inventory_api: InventoryAPI,
        catalog_api: CatalogAPI,
        order_repository: ProductionOrderRepository,
        transaction_manager: TransactionManager,
    ) -> None:
        self._identity_provider = identity_provider
        self._staff_api = staff_api
        self._inventory_api = inventory_api
        self._catalog_api = catalog_api
        self._order_repository = order_repository
        self._transaction_manager = transaction_manager

    async def __call__(self, order_id: UUID) -> None:
        user_id = await self._identity_provider.get_current_user_id()

        order = await self._order_repository.get_by_id(order_id)
        if order is None:
            raise ProductionOrderNotFoundError(order_id)

        location = await self._inventory_api.get_location(order.org_unit_id)
        if location is None:
            raise ProductionLocationNotFoundError(order.org_unit_id)

        allowed = await self._staff_api.can(
            user_id=user_id,
            permission=POST_ORDER,
            org_unit_id=location.id,
        )
        if not allowed:
            raise ForbiddenError()


        order.post()

        components = [
            line
            for line in order.components
            if line.actual_quantity > 0 and line.nomenclature_id is not None
        ]
        outputs = [line for line in order.outputs if line.actual_quantity > 0]

        settings = await self._catalog_api.nomenclature_stock_settings(
            line.nomenclature_id for line in components
        )

        issues: list[ProductionIssue] = []
        materials: list[ProductionMaterial] = []
        for line in components:
            nomenclature_id = line.nomenclature_id
            if nomenclature_id is None:
                continue

            setting = settings.get(nomenclature_id)
            if setting is None or setting.is_stock_tracked:
                issues.append(
                    ProductionIssue(
                        nomenclature_id=nomenclature_id,
                        quantity=line.actual_quantity,
                        lot_id=line.lot_id,
                    )
                )
                continue

            if setting.cost_price is None:
                names = await self._catalog_api.nomenclature_names(
                    [nomenclature_id]
                )
                raise MaterialCostPriceRequiredError(
                    names.get(nomenclature_id, str(nomenclature_id))
                )

            materials.append(
                ProductionMaterial(
                    nomenclature_id=nomenclature_id,
                    quantity=line.actual_quantity,
                    unit_cost_kopecks=setting.cost_price,
                )
            )

        posted = await self._inventory_api.post_production(
            document_id=order.id,
            org_unit_id=order.org_unit_id,
            occurred_at=order.occurred_at,
            issues=issues,
            materials=materials,
            receipts=[
                ProductionReceipt(
                    nomenclature_id=line.nomenclature_id,
                    quantity=line.actual_quantity,
                    share=line.cost_weight,
                    lot_code=self._lot_code(order, index),
                    expires_at=line.expires_at,
                    vetis_vsd_number=line.vetis_production_vsd_number,
                    vetis_vsd_guid=line.vetis_production_vsd_guid,
                    vetis_batch_id=line.vetis_batch_id,
                )
                for index, line in enumerate(outputs, start=1)
            ],
            posted_by=user_id,
        )

        order.apply_costs(
            {
                line.id: posted.receipts[index].cost_kopecks
                for index, line in enumerate(outputs)
            }
        )
        order.apply_output_lots(
            {
                line.id: posted.receipts[index].lot_id
                for index, line in enumerate(outputs)
            }
        )

        await self._order_repository.save(order)
        await self._transaction_manager.commit()

        logger.info(
            "Производственный заказ проведён",
            extra={
                "production_order_id": str(order.id),
                "org_unit_id": str(order.org_unit_id),
                "issued_cost_kopecks": posted.issued_cost_kopecks,
            },
        )

    def _lot_code(self, order: ProductionOrder, output_number: int) -> str:
        day = order.occurred_at.strftime("%Y%m%d")
        prefix = order.tech_card_code or "MANUAL"

        return f"{prefix}-{day}-{str(order.id)[:8]}-{output_number:02d}"
