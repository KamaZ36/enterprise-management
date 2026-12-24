from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from myasnaya_derevnya.modules.catalog.application.interactors.add_stop_list_item import (
    AddStopListItemInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.bind_price_list import (
    BindPriceListInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.create_category import (
    CreateCategoryInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.create_nomenclature import (
    CreateNomenclatureInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.create_price import (
    CreatePriceInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.create_price_list import (
    CreatePriceListInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.get_point_assortment import (
    GetPointAssortmentInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.get_point_prices import (
    GetPointPricesInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.get_price_list_binding import (
    GetPriceListBindingInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.list_categories import (
    ListCategoriesInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.list_nomenclature_prices import (
    ListNomenclaturePricesInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.list_nomenclatures import (
    ListNomenclaturesInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.list_price_list_prices import (
    ListPriceListPricesInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.list_price_lists import (
    ListPriceListsInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.list_stop_list import (
    ListStopListInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.remove_stop_list_item import (
    RemoveStopListItemInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.update_category import (
    UpdateCategoryInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.update_nomenclature import (
    UpdateNomenclatureInteractor,
)
from myasnaya_derevnya.modules.catalog.application.interactors.upload_image import (
    UploadImageInteractor,
)
from myasnaya_derevnya.modules.catalog.domain.services.nomenclature_changes import (
    NomenclatureChangesPolicy,
)
from myasnaya_derevnya.modules.catalog.infrastructure.readers.category.base import (
    CategoryReader,
)
from myasnaya_derevnya.modules.catalog.infrastructure.readers.category.sqlalchemy import (
    SQLAlchemyCategoryReader,
)
from myasnaya_derevnya.modules.catalog.infrastructure.readers.nomenclature.base import (
    NomenclatureReader,
)
from myasnaya_derevnya.modules.catalog.infrastructure.readers.nomenclature.sqlalchemy import (
    SQLAlchemyNomenclatureReader,
)
from myasnaya_derevnya.modules.catalog.infrastructure.readers.nomenclature_prices.base import (
    NomenclaturePricesReader,
)
from myasnaya_derevnya.modules.catalog.infrastructure.readers.nomenclature_prices.price_lists import (
    SQLAlchemyPriceListsReader,
)
from myasnaya_derevnya.modules.catalog.infrastructure.readers.nomenclature_prices.sqlalchemy import (
    SQLAlchemyNomenclaturePricesReader,
)
from myasnaya_derevnya.modules.catalog.infrastructure.readers.stop_list.base import (
    StopListReader,
)
from myasnaya_derevnya.modules.catalog.infrastructure.readers.stop_list.sqlalchemy import (
    SQLAlchemyStopListReader,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.category.base import (
    CategoryRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.category.sqlalchemy import (
    SQLAlchemyCategoryRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.nomenclature.base import (
    NomenclatureRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.nomenclature.sqlalchemy import (
    SQLAlchemyNomenclatureRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.price.base import (
    PriceRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.price.sqlalchemy import (
    SQLAlchemyPriceRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.price_list.base import (
    PriceListRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.price_list.sqlalchemy import (
    SQLAlchemyPriceListRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.price_list_binding.base import (
    PriceListBindingRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.price_list_binding.sqlalchemy import (
    SQLAlchemyPriceListBindingRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.stop_list.base import (
    StopListEntryRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.stop_list.sqlalchemy import (
    SQLAlchemyStopListEntryRepository,
)
from myasnaya_derevnya.modules.catalog.presentation.catalog_api import CatalogAPI


class CatalogDepProvider(Provider):
    get_point_prices_interactor = provide(GetPointPricesInteractor, scope=Scope.REQUEST)
    get_point_assortment_interactor = provide(
        GetPointAssortmentInteractor, scope=Scope.REQUEST
    )

    @provide(scope=Scope.REQUEST)
    def get_price_lists_reader(
        self, session: AsyncSession
    ) -> SQLAlchemyPriceListsReader:
        return SQLAlchemyPriceListsReader(session)

    list_price_lists_interactor = provide(ListPriceListsInteractor, scope=Scope.REQUEST)
    list_price_list_prices_interactor = provide(
        ListPriceListPricesInteractor, scope=Scope.REQUEST
    )

    @provide(scope=Scope.REQUEST)
    def get_nomenclature_prices_reader(
        self, session: AsyncSession
    ) -> NomenclaturePricesReader:
        return SQLAlchemyNomenclaturePricesReader(session)

    list_nomenclature_prices_interactor = provide(
        ListNomenclaturePricesInteractor, scope=Scope.REQUEST
    )

    @provide(scope=Scope.REQUEST)
    def get_price_list_binding_repository(
        self, session: AsyncSession
    ) -> PriceListBindingRepository:
        return SQLAlchemyPriceListBindingRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_stop_list_repository(
        self, session: AsyncSession
    ) -> StopListEntryRepository:
        return SQLAlchemyStopListEntryRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_stop_list_reader(self, session: AsyncSession) -> StopListReader:
        return SQLAlchemyStopListReader(session)

    add_stop_list_item_interactor = provide(
        AddStopListItemInteractor, scope=Scope.REQUEST
    )
    remove_stop_list_item_interactor = provide(
        RemoveStopListItemInteractor, scope=Scope.REQUEST
    )
    list_stop_list_interactor = provide(ListStopListInteractor, scope=Scope.REQUEST)

    bind_price_list_interactor = provide(BindPriceListInteractor, scope=Scope.REQUEST)
    get_price_list_binding_interactor = provide(
        GetPriceListBindingInteractor, scope=Scope.REQUEST
    )


    @provide(scope=Scope.REQUEST)
    def get_nomenclature_repository(
        self, session: AsyncSession
    ) -> NomenclatureRepository:
        return SQLAlchemyNomenclatureRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_category_repository(self, session: AsyncSession) -> CategoryRepository:
        return SQLAlchemyCategoryRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_price_list_repository(self, session: AsyncSession) -> PriceListRepository:
        return SQLAlchemyPriceListRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_price_repository(self, session: AsyncSession) -> PriceRepository:
        return SQLAlchemyPriceRepository(session)


    @provide(scope=Scope.REQUEST)
    def get_nomenclature_reader(self, session: AsyncSession) -> NomenclatureReader:
        return SQLAlchemyNomenclatureReader(session)

    @provide(scope=Scope.REQUEST)
    def get_category_reader(self, session: AsyncSession) -> CategoryReader:
        return SQLAlchemyCategoryReader(session)


    @provide(scope=Scope.REQUEST)
    def get_catalog_api(
        self,
        nomenclature_repository: NomenclatureRepository,
        get_point_prices_interactor: GetPointPricesInteractor,
        get_point_assortment_interactor: GetPointAssortmentInteractor,
    ) -> CatalogAPI:
        return CatalogAPI(
            get_point_prices_interactor=get_point_prices_interactor,
            nomenclature_repository=nomenclature_repository,
            get_point_assortment_interactor=get_point_assortment_interactor,
        )


    create_nomenclature_interactor = provide(
        CreateNomenclatureInteractor, scope=Scope.REQUEST
    )
    list_nomenclatures_interactor = provide(
        ListNomenclaturesInteractor, scope=Scope.REQUEST
    )

    update_nomenclature_interactor = provide(
        UpdateNomenclatureInteractor, scope=Scope.REQUEST
    )

    upload_image_interactor = provide(UploadImageInteractor, scope=Scope.REQUEST)

    nomenclature_changes_policy = provide(
        NomenclatureChangesPolicy, scope=Scope.REQUEST
    )
    list_categories_interactor = provide(ListCategoriesInteractor, scope=Scope.REQUEST)

    update_category_interactor = provide(UpdateCategoryInteractor, scope=Scope.REQUEST)
    create_category_interactor = provide(CreateCategoryInteractor, scope=Scope.REQUEST)
    create_price_list_interactor = provide(
        CreatePriceListInteractor, scope=Scope.REQUEST
    )
    create_price_interactor = provide(CreatePriceInteractor, scope=Scope.REQUEST)
