from myasnaya_derevnya.core.identity_provider import IdentityProvider
from myasnaya_derevnya.modules.business.presentation.business_api import BusinessAPI
from myasnaya_derevnya.modules.pos.application.dto import PosLocationItem
from myasnaya_derevnya.modules.pos.domain.permissions import (
    POS_MANUAL_SALE_MANAGE,
    POS_MANUAL_SALE_READ,
)
from myasnaya_derevnya.modules.staff.presentation.staff_api import StaffAPI


class ListPosManualSaleLocationsInteractor:
    """Точки, где сотруднику разрешены продажи ручной кассы."""

    def __init__(
        self,
        identity_provider: IdentityProvider,
        staff_api: StaffAPI,
        business_api: BusinessAPI,
    ) -> None:
        self._identity_provider = identity_provider
        self._staff_api = staff_api
        self._business_api = business_api

    async def __call__(self) -> list[PosLocationItem]:
        user_id = await self._identity_provider.get_current_user_id()
        locations = await self._business_api.stock_locations()

        allowed: list[PosLocationItem] = []
        for location in locations:
            if not location.is_active:
                continue
            can_read = await self._staff_api.can(
                user_id=user_id,
                permission=POS_MANUAL_SALE_READ,
                org_unit_id=location.id,
            )
            can_sell = await self._staff_api.can(
                user_id=user_id,
                permission=POS_MANUAL_SALE_MANAGE,
                org_unit_id=location.id,
            )
            if can_read or can_sell:
                allowed.append(
                    PosLocationItem(
                        id=location.id,
                        name=location.name,
                        is_active=location.is_active,
                    )
                )

        return allowed
