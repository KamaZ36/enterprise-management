from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from myasnaya_derevnya.core.errors import ForbiddenError
from myasnaya_derevnya.core.identity_provider import IdentityProvider
from myasnaya_derevnya.modules.business.presentation.business_api import BusinessAPI
from myasnaya_derevnya.modules.catalog.presentation.catalog_api import CatalogAPI
from myasnaya_derevnya.modules.inventory.application.dto import (
    OpeningBalanceCostSuggestion,
)
from myasnaya_derevnya.modules.inventory.domain.errors import (
    LocationNotFoundError,
    NomenclatureNotFoundError,
)
from myasnaya_derevnya.modules.inventory.domain.permissions import (
    MANAGE_OPENING_BALANCE,
    READ_COSTS,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.known_cost.base import (
    KnownCostReader,
)
from myasnaya_derevnya.modules.staff.presentation.staff_api import StaffAPI


@dataclass(frozen=True, slots=True)
class SuggestOpeningBalanceCostQuery:
    org_unit_id: UUID
    nomenclature_id: UUID


class SuggestOpeningBalanceCostInteractor:
    """Подсказывает себестоимость для ввода начальных остатков.

    Приоритет: средняя себестоимость по остаткам (от склада с большим
    остатком к меньшему), затем последняя ненулевая цена из проведённых
    поступлений и вводов остатков, затем цена для себестоимости из карточки.
    Стоимость из другого подразделения показывается, только если у
    пользователя есть право видеть себестоимость этого подразделения.
    """

    def __init__(
        self,
        identity_provider: IdentityProvider,
        business_api: BusinessAPI,
        catalog_api: CatalogAPI,
        staff_api: StaffAPI,
        known_cost_reader: KnownCostReader,
    ) -> None:
        self._identity_provider = identity_provider
        self._business_api = business_api
        self._catalog_api = catalog_api
        self._staff_api = staff_api
        self._known_cost_reader = known_cost_reader

    async def __call__(
        self, query: SuggestOpeningBalanceCostQuery
    ) -> OpeningBalanceCostSuggestion:
        current_user_id = await self._identity_provider.get_current_user_id()

        location = await self._business_api.stock_location(query.org_unit_id)
        if location is None:
            raise LocationNotFoundError(query.org_unit_id)

        allowed = await self._staff_api.can(
            user_id=current_user_id,
            permission=MANAGE_OPENING_BALANCE,
            org_unit_id=location.id,
        )
        if not allowed:
            raise ForbiddenError()

        names = await self._catalog_api.nomenclature_names({query.nomenclature_id})
        if query.nomenclature_id not in names:
            raise NomenclatureNotFoundError(query.nomenclature_id)

        allowed_sources: dict[UUID, bool] = {}
        for candidate in await self._known_cost_reader.candidates(
            query.nomenclature_id
        ):
            source_id = candidate.source_org_unit_id
            if source_id not in allowed_sources:
                allowed_sources[source_id] = await self._staff_api.can(
                    user_id=current_user_id,
                    permission=READ_COSTS,
                    org_unit_id=source_id,
                )
            if not allowed_sources[source_id]:
                continue

            titles = await self._business_api.org_unit_titles({source_id})

            return OpeningBalanceCostSuggestion(
                unit_cost=candidate.unit_cost,
                source_org_unit_id=source_id,
                source_org_unit_name=titles.get(source_id),
                source_kind=candidate.source_kind,
            )

        settings = await self._catalog_api.nomenclature_stock_settings(
            {query.nomenclature_id}
        )
        stock_settings = settings.get(query.nomenclature_id)
        if stock_settings is not None and stock_settings.cost_price is not None:
            return OpeningBalanceCostSuggestion(
                unit_cost=Decimal(stock_settings.cost_price) / Decimal(100),
                source_kind="catalogue",
            )

        return OpeningBalanceCostSuggestion()
