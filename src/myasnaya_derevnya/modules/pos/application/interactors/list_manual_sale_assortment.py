from dataclasses import dataclass
from uuid import UUID

from myasnaya_derevnya.core.errors import ForbiddenError
from myasnaya_derevnya.core.identity_provider import IdentityProvider
from myasnaya_derevnya.modules.business.presentation.business_api import BusinessAPI
from myasnaya_derevnya.modules.catalog.presentation.catalog_api import CatalogAPI
from myasnaya_derevnya.modules.pos.application.dto import PosManualSaleProduct
from myasnaya_derevnya.modules.pos.application.errors import PosLocationNotFoundError
from myasnaya_derevnya.modules.pos.domain.permissions import (
    POS_MANUAL_SALE_MANAGE,
    POS_MANUAL_SALE_READ,
)
from myasnaya_derevnya.modules.staff.presentation.staff_api import StaffAPI


@dataclass(frozen=True, slots=True)
class ListPosManualSaleAssortmentQuery:
    org_unit_id: UUID
    search: str | None = None


class ListPosManualSaleAssortmentInteractor:
    """Товары точки с ценами из привязанного прайс-листа, без стоп-листа."""

    def __init__(
        self,
        identity_provider: IdentityProvider,
        staff_api: StaffAPI,
        business_api: BusinessAPI,
        catalog_api: CatalogAPI,
    ) -> None:
        self._identity_provider = identity_provider
        self._staff_api = staff_api
        self._business_api = business_api
        self._catalog_api = catalog_api

    async def __call__(
        self, query: ListPosManualSaleAssortmentQuery
    ) -> list[PosManualSaleProduct]:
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

        location = await self._business_api.stock_location(query.org_unit_id)
        if location is None or not location.is_active:
            raise PosLocationNotFoundError(query.org_unit_id)

        items = await self._catalog_api.assortment_for_point(query.org_unit_id)
        tokens = (query.search or "").casefold().split()

        products = [
            PosManualSaleProduct(
                nomenclature_id=item.nomenclature_id,
                name=item.name,
                sku=item.sku,
                unit=item.unit.value,
                price_kopecks=item.value,
                category_name=item.category_name,
                image_url=item.image_url,
                description=item.description,
            )
            for item in items
            if _matches(item, tokens)
        ]
        products.sort(key=lambda product: product.name.casefold())

        return products[:300]


def _matches(item, tokens: list[str]) -> bool:
    if not tokens:
        return True

    haystack = " ".join(
        part
        for part in (item.name, item.sku, item.category_name, item.description)
        if part
    ).casefold()

    return all(token in haystack for token in tokens)
