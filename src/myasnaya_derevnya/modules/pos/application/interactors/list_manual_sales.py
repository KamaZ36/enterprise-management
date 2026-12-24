from dataclasses import dataclass
from uuid import UUID

from myasnaya_derevnya.core.errors import ForbiddenError
from myasnaya_derevnya.core.identity_provider import IdentityProvider
from myasnaya_derevnya.modules.pos.application.dto import PosManualSaleItem
from myasnaya_derevnya.modules.pos.domain.permissions import (
    POS_MANUAL_SALE_MANAGE,
    POS_MANUAL_SALE_READ,
)
from myasnaya_derevnya.modules.pos.infrastructure.readers.receipt.base import (
    PosReceiptReader,
)
from myasnaya_derevnya.modules.staff.presentation.staff_api import StaffAPI


@dataclass(frozen=True, slots=True)
class ListPosManualSalesQuery:
    org_unit_id: UUID
    limit: int = 20


class ListPosManualSalesInteractor:
    def __init__(
        self,
        identity_provider: IdentityProvider,
        staff_api: StaffAPI,
        receipt_reader: PosReceiptReader,
    ) -> None:
        self._identity_provider = identity_provider
        self._staff_api = staff_api
        self._receipt_reader = receipt_reader

    async def __call__(
        self, query: ListPosManualSalesQuery
    ) -> list[PosManualSaleItem]:
        user_id = await self._identity_provider.get_current_user_id()
        can_read = await self._staff_api.can(
            user_id=user_id,
            permission=POS_MANUAL_SALE_READ,
            org_unit_id=query.org_unit_id,
        )
        can_sell = await self._staff_api.can(
            user_id=user_id,
            permission=POS_MANUAL_SALE_MANAGE,
            org_unit_id=query.org_unit_id,
        )
        if not (can_read or can_sell):
            raise ForbiddenError()

        return await self._receipt_reader.list_manual_sales(
            query.org_unit_id, limit=query.limit
        )
