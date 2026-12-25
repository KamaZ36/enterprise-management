from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from myasnaya_derevnya.modules.business.application.interactors.create_org_unit import (
    CreateOrgUnitInteractor,
)
from myasnaya_derevnya.modules.business.application.interactors.get_cafe_list import (
    CafeListOrgUnitsInteractor,
)
from myasnaya_derevnya.modules.business.application.interactors.list_org_units import (
    ListOrgUnitsInteractor,
)
from myasnaya_derevnya.modules.business.application.interactors.list_public_locations import (
    ListPublicLocationsInteractor,
)
from myasnaya_derevnya.modules.business.application.interactors.update_org_unit import (
    UpdateOrgUnitInteractor,
)
from myasnaya_derevnya.modules.business.infrastructure.readers.org_unit.base import (
    OrgUnitReader,
)
from myasnaya_derevnya.modules.business.infrastructure.readers.org_unit.sqlalchemy import (
    SQLAlchemyOrgUnitReader,
)
from myasnaya_derevnya.modules.business.infrastructure.repositories.org_unit_repository.base import (
    OrgUnitRepository,
)
from myasnaya_derevnya.modules.business.infrastructure.repositories.org_unit_repository.sqlalchemy import (
    SQLAlchemyOrgUnitRepository,
)
from myasnaya_derevnya.modules.business.presentation.business_api import BusinessAPI


class BusinessDepProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def get_org_unit_repository(self, session: AsyncSession) -> OrgUnitRepository:
        return SQLAlchemyOrgUnitRepository(session)


    @provide(scope=Scope.REQUEST)
    def get_org_unit_reader(self, session: AsyncSession) -> OrgUnitReader:
        return SQLAlchemyOrgUnitReader(session)


    @provide(scope=Scope.REQUEST)
    def get_business_api_facade(
        self, org_unit_repository: OrgUnitRepository
    ) -> BusinessAPI:
        return BusinessAPI(org_unit_repository=org_unit_repository)


    create_org_unit_interactor = provide(CreateOrgUnitInteractor, scope=Scope.REQUEST)

    update_org_unit_interactor = provide(UpdateOrgUnitInteractor, scope=Scope.REQUEST)
    list_org_units_interactor = provide(ListOrgUnitsInteractor, scope=Scope.REQUEST)
    cafe_list_org_units_interactor = provide(
        CafeListOrgUnitsInteractor, scope=Scope.REQUEST
    )
    list_public_locations_interactor = provide(
        ListPublicLocationsInteractor, scope=Scope.REQUEST
    )
