import logging
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID, uuid7

from myasnaya_derevnya.core.database.transaction_manager.base import TransactionManager
from myasnaya_derevnya.core.errors import ForbiddenError
from myasnaya_derevnya.core.identity_provider import IdentityProvider
from myasnaya_derevnya.modules.business.presentation.business_api import BusinessAPI
from myasnaya_derevnya.modules.catalog.presentation.catalog_api import CatalogAPI
from myasnaya_derevnya.modules.inventory.domain.errors import InsufficientStockError
from myasnaya_derevnya.modules.inventory.presentation.inventory_api import (
    InventoryAPI,
    SaleLine,
)
from myasnaya_derevnya.modules.pos.application.dto import PosManualSaleItem
from myasnaya_derevnya.modules.pos.application.errors import (
    DuplicateManualSaleItemError,
    ManualSaleInsufficientStockError,
    ManualSaleItemNotSellableError,
    ManualSaleNoLinesError,
    ManualSaleSourceInactiveError,
    ManualSaleSourceUnavailableError,
    PosLocationNotFoundError,
)
from myasnaya_derevnya.modules.pos.application.manual_sale import manual_sale_item
from myasnaya_derevnya.modules.pos.domain.entities.receipt import (
    PosReceipt,
    PosReceiptLine,
)
from myasnaya_derevnya.modules.pos.domain.entities.source import PosSource
from myasnaya_derevnya.modules.pos.domain.errors import InvalidPosQuantityError
from myasnaya_derevnya.modules.pos.domain.permissions import POS_MANUAL_SALE_MANAGE
from myasnaya_derevnya.modules.pos.infrastructure.repositories.receipt.base import (
    PosReceiptRepository,
)
from myasnaya_derevnya.modules.pos.infrastructure.repositories.source.base import (
    PosSourceRepository,
)
from myasnaya_derevnya.modules.staff.presentation.staff_api import StaffAPI
from myasnaya_derevnya.utils import get_datetime_utc

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ManualSaleLineCommand:
    nomenclature_id: UUID
    quantity: Decimal


@dataclass(frozen=True, slots=True)
class CreatePosManualSaleCommand:
    org_unit_id: UUID
    lines: tuple[ManualSaleLineCommand, ...]


class CreatePosManualSaleInteractor:
    """Проводит продажу ручной кассы: цена из прайс-листа точки, списание FEFO."""

    def __init__(
        self,
        identity_provider: IdentityProvider,
        staff_api: StaffAPI,
        business_api: BusinessAPI,
        catalog_api: CatalogAPI,
        inventory_api: InventoryAPI,
        source_repository: PosSourceRepository,
        receipt_repository: PosReceiptRepository,
        transaction_manager: TransactionManager,
    ) -> None:
        self._identity_provider = identity_provider
        self._staff_api = staff_api
        self._business_api = business_api
        self._catalog_api = catalog_api
        self._inventory_api = inventory_api
        self._source_repository = source_repository
        self._receipt_repository = receipt_repository
        self._transaction_manager = transaction_manager

    async def __call__(
        self, command: CreatePosManualSaleCommand
    ) -> PosManualSaleItem:
        user_id = await self._identity_provider.get_current_user_id()
        allowed = await self._staff_api.can(
            user_id=user_id,
            permission=POS_MANUAL_SALE_MANAGE,
            org_unit_id=command.org_unit_id,
        )
        if not allowed:
            raise ForbiddenError()

        location = await self._business_api.stock_location(command.org_unit_id)
        if location is None or not location.is_active:
            raise PosLocationNotFoundError(command.org_unit_id)

        if not command.lines:
            raise ManualSaleNoLinesError()

        line_by_nomenclature: dict[UUID, ManualSaleLineCommand] = {}
        for line in command.lines:
            if line.quantity <= 0:
                raise InvalidPosQuantityError()
            if line.nomenclature_id in line_by_nomenclature:
                raise DuplicateManualSaleItemError(line.nomenclature_id)
            line_by_nomenclature[line.nomenclature_id] = line

        assortment = {
            item.nomenclature_id: item
            for item in await self._catalog_api.assortment_for_point(
                command.org_unit_id
            )
        }
        prepared: list[tuple[UUID, str, str, Decimal, int, int]] = []
        for nomenclature_id, line in line_by_nomenclature.items():
            product = assortment.get(nomenclature_id)
            if product is None:
                raise ManualSaleItemNotSellableError(nomenclature_id)

            amount_kopecks = int(
                (line.quantity * Decimal(product.value)).quantize(
                    Decimal(1), rounding=ROUND_HALF_UP
                )
            )
            prepared.append(
                (
                    nomenclature_id,
                    product.name,
                    product.unit.value,
                    line.quantity,
                    product.value,
                    amount_kopecks,
                )
            )

        source = await self._source_repository.get_manual_by_org_unit(
            command.org_unit_id
        )
        if source is None:
            candidate = PosSource.create_manual(org_unit_id=command.org_unit_id)
            if await self._source_repository.add_if_absent_manual(candidate):
                source = candidate
            else:
                source = await self._source_repository.get_manual_by_org_unit(
                    command.org_unit_id
                )
        if source is None:
            raise ManualSaleSourceUnavailableError()
        if not source.is_active:
            raise ManualSaleSourceInactiveError()

        receipt_id = uuid7()
        occurred_at = get_datetime_utc()
        total_kopecks = sum(item[5] for item in prepared)
        receipt_lines: list[PosReceiptLine] = []
        for line_number, (
            nomenclature_id,
            name,
            unit,
            quantity,
            price_kopecks,
            amount_kopecks,
        ) in enumerate(prepared, start=1):
            receipt_line = PosReceiptLine.create(
                receipt_id=receipt_id,
                line_number=line_number,
                external_guid=None,
                product_guid=nomenclature_id.hex.upper(),
                product_name=name,
                unit=unit,
                quantity=quantity,
                unit_factor=Decimal(1),
                price_kopecks=price_kopecks,
                amount_kopecks=amount_kopecks,
                discount_kopecks=0,
                raw={"manual": True},
            )
            receipt_line.map_to(nomenclature_id)
            receipt_lines.append(receipt_line)

        receipt = PosReceipt.create(
            receipt_id=receipt_id,
            source_id=source.id,
            agent_id=None,
            batch_id=None,
            external_guid=receipt_id.hex.upper(),
            occurred_at=occurred_at,
            kind="sale",
            payment_kind="cash",
            total_kopecks=total_kopecks,
            subdivision_code=None,
            subdivision_name=None,
            cashier=None,
            shift=None,
            number=None,
            fd_number=None,
            fp_number=None,
            fn_number=None,
            org_unit_id=command.org_unit_id,
            lines=receipt_lines,
            raw={"manual": True, "created_by": str(user_id)},
        )
        await self._receipt_repository.add_if_absent(receipt)

        try:
            await self._inventory_api.post_sale(
                document_id=receipt.id,
                org_unit_id=receipt.org_unit_id,
                occurred_at=receipt.occurred_at,
                lines=[
                    SaleLine(
                        nomenclature_id=line.nomenclature_id,  # type: ignore[arg-type]
                        quantity=line.quantity,
                    )
                    for line in receipt.lines
                    if line.nomenclature_id is not None
                ],
                posted_by=user_id,
            )
        except InsufficientStockError as exc:
            await self._transaction_manager.rollback()
            raise ManualSaleInsufficientStockError(str(exc)) from exc
        except Exception:
            await self._transaction_manager.rollback()
            raise

        receipt.mark_posted()
        await self._receipt_repository.save(receipt)
        await self._transaction_manager.commit()

        logger.info(
            "Проведена продажа ручной кассы",
            extra={
                "receipt_id": str(receipt.id),
                "source_id": str(source.id),
                "org_unit_id": str(receipt.org_unit_id),
                "total_kopecks": receipt.total_kopecks,
                "lines_count": len(receipt.lines),
                "created_by": str(user_id),
            },
        )

        return manual_sale_item(receipt)
