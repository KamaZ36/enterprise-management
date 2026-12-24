import logging
from dataclasses import dataclass
from uuid import UUID

from myasnaya_derevnya.core.database.transaction_manager.base import TransactionManager
from myasnaya_derevnya.core.errors import ForbiddenError
from myasnaya_derevnya.core.identity_provider import IdentityProvider
from myasnaya_derevnya.modules.inventory.domain.errors import (
    DocumentAlreadyPostedError,
    DocumentNotPostedError,
)
from myasnaya_derevnya.modules.inventory.presentation.inventory_api import (
    InventoryAPI,
)
from myasnaya_derevnya.modules.pos.application.dto import PosManualSaleItem
from myasnaya_derevnya.modules.pos.application.errors import (
    PosManualSaleNotFoundError,
    PosReceiptNotCancellableError,
)
from myasnaya_derevnya.modules.pos.application.manual_sale import manual_sale_item
from myasnaya_derevnya.modules.pos.domain.entities.receipt import PosReceiptStatus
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
class CancelPosManualSaleCommand:
    receipt_id: UUID


class CancelPosManualSaleInteractor:
    """Отменяет продажу ручной кассы и возвращает товар на склад."""

    def __init__(
        self,
        identity_provider: IdentityProvider,
        staff_api: StaffAPI,
        inventory_api: InventoryAPI,
        source_repository: PosSourceRepository,
        receipt_repository: PosReceiptRepository,
        transaction_manager: TransactionManager,
    ) -> None:
        self._identity_provider = identity_provider
        self._staff_api = staff_api
        self._inventory_api = inventory_api
        self._source_repository = source_repository
        self._receipt_repository = receipt_repository
        self._transaction_manager = transaction_manager

    async def __call__(
        self, command: CancelPosManualSaleCommand
    ) -> PosManualSaleItem:
        user_id = await self._identity_provider.get_current_user_id()

        receipt = await self._receipt_repository.get_by_id_for_update(
            command.receipt_id
        )
        if receipt is None:
            raise PosManualSaleNotFoundError(command.receipt_id)

        source = await self._source_repository.get_by_id(receipt.source_id)
        if source is None or not source.is_manual:
            raise PosManualSaleNotFoundError(command.receipt_id)

        allowed = await self._staff_api.can(
            user_id=user_id,
            permission=POS_MANUAL_SALE_MANAGE,
            org_unit_id=receipt.org_unit_id,
        )
        if not allowed:
            raise ForbiddenError()

        if receipt.status is not PosReceiptStatus.POSTED:
            raise PosReceiptNotCancellableError(
                receipt.id, receipt.status.value
            )

        try:
            await self._inventory_api.reverse_sale(
                document_id=receipt.id,
                occurred_at=get_datetime_utc(),
                posted_by=user_id,
            )
        except (DocumentNotPostedError, DocumentAlreadyPostedError) as exc:
            await self._transaction_manager.rollback()
            raise PosReceiptNotCancellableError(
                receipt.id, receipt.status.value
            ) from exc
        except Exception:
            await self._transaction_manager.rollback()
            raise

        receipt.mark_cancelled()
        await self._receipt_repository.save(receipt)
        await self._transaction_manager.commit()

        logger.info(
            "Продажа ручной кассы отменена",
            extra={
                "receipt_id": str(receipt.id),
                "source_id": str(source.id),
                "org_unit_id": str(receipt.org_unit_id),
                "total_kopecks": receipt.total_kopecks,
                "cancelled_by": str(user_id),
            },
        )

        return manual_sale_item(receipt)
