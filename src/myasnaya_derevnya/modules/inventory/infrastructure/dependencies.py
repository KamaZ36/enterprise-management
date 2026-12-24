from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncSession

from myasnaya_derevnya.modules.business.presentation.business_api import BusinessAPI
from myasnaya_derevnya.modules.catalog.presentation.catalog_api import CatalogAPI
from myasnaya_derevnya.modules.inventory.application.interactors.balances.get import (
    GetBalanceInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.balances.list import (
    ListBalancesInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.create import (
    CreateInventoryCountInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.delete import (
    DeleteInventoryCountInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.get import (
    GetInventoryCountInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.list import (
    ListInventoryCountsInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.post import (
    PostInventoryCountInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.unpost import (
    UnpostInventoryCountInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.update import (
    UpdateInventoryCountInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.locations.list import (
    ListLocationsInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.lots.list import (
    ListLotBalancesInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.movements.list import (
    ListMovementsInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.create import (
    CreateOpeningBalanceInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.delete import (
    DeleteOpeningBalanceInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.get import (
    GetOpeningBalanceInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.list import (
    ListOpeningBalancesInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.post import (
    PostOpeningBalanceInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.suggest_cost import (
    SuggestOpeningBalanceCostInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.unpost import (
    UnpostOpeningBalanceInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.update import (
    UpdateOpeningBalanceInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.production.post_production import (
    PostProductionInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.production.unpost import (
    UnpostProductionInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.create import (
    CreateReceiptInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.delete import (
    DeleteReceiptInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.get import (
    GetReceiptInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.list import (
    ListReceiptsInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.post import (
    PostReceiptInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.unpost import (
    UnpostReceiptInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.update import (
    UpdateReceiptInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.sales.post_sale import (
    PostSaleInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.sales.reverse_sale import (
    ReverseSaleInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.create import (
    CreateShipmentInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.delete import (
    DeleteShipmentInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.get import (
    GetShipmentInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.list import (
    ListShipmentsInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.post import (
    PostShipmentInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.unpost import (
    UnpostShipmentInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.update import (
    UpdateShipmentInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.create import (
    CreateTransferInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.delete import (
    DeleteTransferInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.get import (
    GetTransferInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.list import (
    ListTransfersInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.post import (
    PostTransferInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.unpost import (
    UnpostTransferInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.update import (
    UpdateTransferInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.create import (
    CreateWriteOffInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.delete import (
    DeleteWriteOffInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.get import (
    GetWriteOffInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.list import (
    ListWriteOffsInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.post import (
    PostWriteOffInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.unpost import (
    UnpostWriteOffInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.update import (
    UpdateWriteOffInteractor,
)
from myasnaya_derevnya.modules.inventory.application.services.document_scope import (
    DocumentScope,
)
from myasnaya_derevnya.modules.inventory.application.services.lot_resolver import (
    LotResolver,
)
from myasnaya_derevnya.modules.inventory.application.services.posting_preconditions import (
    PostingPreconditions,
)
from myasnaya_derevnya.modules.inventory.application.services.stock_ledger import (
    StockLedger,
)
from myasnaya_derevnya.modules.inventory.application.services.transfer_posting import (
    TransferPosting,
)
from myasnaya_derevnya.modules.inventory.domain.services.cost_policy import (
    CostPolicy,
    MovingAverageCostPolicy,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.balance.base import (
    BalanceReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.balance.sqlalchemy import (
    SQLAlchemyBalanceReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.inventory_count.base import (
    InventoryCountReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.inventory_count.sqlalchemy import (
    SQLAlchemyInventoryCountReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.known_cost.base import (
    KnownCostReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.known_cost.sqlalchemy import (
    SQLAlchemyKnownCostReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.lot_balance.base import (
    LotBalanceReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.lot_balance.sqlalchemy import (
    SQLAlchemyLotBalanceReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.movement.base import (
    MovementReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.movement.sqlalchemy import (
    SQLAlchemyMovementReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.opening_balance.base import (
    OpeningBalanceReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.opening_balance.sqlalchemy import (
    SQLAlchemyOpeningBalanceReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.receipt.base import (
    ReceiptReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.receipt.sqlalchemy import (
    SQLAlchemyReceiptReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.shipment.base import (
    ShipmentReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.shipment.sqlalchemy import (
    SQLAlchemyShipmentReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.transfer.base import (
    TransferReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.transfer.sqlalchemy import (
    SQLAlchemyTransferReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.write_off.base import (
    WriteOffReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.write_off.sqlalchemy import (
    SQLAlchemyWriteOffReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.document_number.base import (
    DocumentNumberRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.document_number.sqlalchemy import (
    SQLAlchemyDocumentNumberRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.inventory_count.base import (
    InventoryCountRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.inventory_count.sqlalchemy import (
    SQLAlchemyInventoryCountRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.opening_balance.base import (
    OpeningBalanceRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.opening_balance.sqlalchemy import (
    SQLAlchemyOpeningBalanceRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.receipt.base import (
    ReceiptRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.receipt.sqlalchemy import (
    SQLAlchemyReceiptRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.shipment.base import (
    ShipmentRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.shipment.sqlalchemy import (
    SQLAlchemyShipmentRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_balance.base import (
    StockBalanceRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_balance.sqlalchemy import (
    SQLAlchemyStockBalanceRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_lot.base import (
    StockLotRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_lot.sqlalchemy import (
    SQLAlchemyStockLotRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_lot_balance.base import (
    StockLotBalanceRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_lot_balance.sqlalchemy import (
    SQLAlchemyStockLotBalanceRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_movement.base import (
    StockMovementRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_movement.sqlalchemy import (
    SQLAlchemyStockMovementRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_posting.base import (
    StockPostingRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_posting.sqlalchemy import (
    SQLAlchemyStockPostingRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.transfer.base import (
    TransferRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.transfer.sqlalchemy import (
    SQLAlchemyTransferRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.write_off.base import (
    WriteOffRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.write_off.sqlalchemy import (
    SQLAlchemyWriteOffRepository,
)
from myasnaya_derevnya.modules.inventory.presentation.inventory_api import InventoryAPI


class InventoryDepProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def get_stock_lot_repository(self, session: AsyncSession) -> StockLotRepository:
        return SQLAlchemyStockLotRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_stock_posting_repository(
        self, session: AsyncSession
    ) -> StockPostingRepository:
        return SQLAlchemyStockPostingRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_document_number_repository(
        self, session: AsyncSession
    ) -> DocumentNumberRepository:
        return SQLAlchemyDocumentNumberRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_receipt_repository(self, session: AsyncSession) -> ReceiptRepository:
        return SQLAlchemyReceiptRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_write_off_repository(self, session: AsyncSession) -> WriteOffRepository:
        return SQLAlchemyWriteOffRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_shipment_repository(self, session: AsyncSession) -> ShipmentRepository:
        return SQLAlchemyShipmentRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_inventory_count_repository(
        self, session: AsyncSession
    ) -> InventoryCountRepository:
        return SQLAlchemyInventoryCountRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_opening_balance_repository(
        self, session: AsyncSession
    ) -> OpeningBalanceRepository:
        return SQLAlchemyOpeningBalanceRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_stock_movement_repository(
        self, session: AsyncSession
    ) -> StockMovementRepository:
        return SQLAlchemyStockMovementRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_stock_balance_repository(
        self, session: AsyncSession
    ) -> StockBalanceRepository:
        return SQLAlchemyStockBalanceRepository(session)

    @provide(scope=Scope.REQUEST)
    def get_stock_lot_balance_repository(
        self, session: AsyncSession
    ) -> StockLotBalanceRepository:
        return SQLAlchemyStockLotBalanceRepository(session)


    @provide(scope=Scope.REQUEST)
    def get_balance_reader(self, session: AsyncSession) -> BalanceReader:
        return SQLAlchemyBalanceReader(session)

    @provide(scope=Scope.REQUEST)
    def get_known_cost_reader(self, session: AsyncSession) -> KnownCostReader:
        return SQLAlchemyKnownCostReader(session)

    @provide(scope=Scope.REQUEST)
    def get_lot_balance_reader(self, session: AsyncSession) -> LotBalanceReader:
        return SQLAlchemyLotBalanceReader(session)

    @provide(scope=Scope.REQUEST)
    def get_movement_reader(self, session: AsyncSession) -> MovementReader:
        return SQLAlchemyMovementReader(session)

    @provide(scope=Scope.REQUEST)
    def get_receipt_reader(self, session: AsyncSession) -> ReceiptReader:
        return SQLAlchemyReceiptReader(session)

    @provide(scope=Scope.REQUEST)
    def get_write_off_reader(self, session: AsyncSession) -> WriteOffReader:
        return SQLAlchemyWriteOffReader(session)

    @provide(scope=Scope.REQUEST)
    def get_shipment_reader(self, session: AsyncSession) -> ShipmentReader:
        return SQLAlchemyShipmentReader(session)

    @provide(scope=Scope.REQUEST)
    def get_inventory_count_reader(
        self, session: AsyncSession
    ) -> InventoryCountReader:
        return SQLAlchemyInventoryCountReader(session)

    @provide(scope=Scope.REQUEST)
    def get_opening_balance_reader(
        self, session: AsyncSession
    ) -> OpeningBalanceReader:
        return SQLAlchemyOpeningBalanceReader(session)


    @provide(scope=Scope.REQUEST)
    def get_cost_policy(self) -> CostPolicy:
        return MovingAverageCostPolicy()


    document_scope = provide(DocumentScope, scope=Scope.REQUEST)

    @provide(scope=Scope.REQUEST)
    def get_lot_resolver(self, lot_repository: StockLotRepository) -> LotResolver:
        return LotResolver(lot_repository=lot_repository)

    @provide(scope=Scope.REQUEST)
    def get_posting_preconditions(
        self,
        business_api: BusinessAPI,
        catalog_api: CatalogAPI,
    ) -> PostingPreconditions:
        return PostingPreconditions(
            business_api=business_api,
            catalog_api=catalog_api,
        )

    @provide(scope=Scope.REQUEST)
    def get_stock_ledger(
        self,
        posting_repository: StockPostingRepository,
        movement_repository: StockMovementRepository,
        balance_repository: StockBalanceRepository,
        lot_balance_repository: StockLotBalanceRepository,
        cost_policy: CostPolicy,
    ) -> StockLedger:
        return StockLedger(
            posting_repository=posting_repository,
            movement_repository=movement_repository,
            balance_repository=balance_repository,
            lot_balance_repository=lot_balance_repository,
            cost_policy=cost_policy,
        )


    create_receipt_interactor = provide(CreateReceiptInteractor, scope=Scope.REQUEST)
    delete_receipt_interactor = provide(DeleteReceiptInteractor, scope=Scope.REQUEST)
    post_receipt_interactor = provide(PostReceiptInteractor, scope=Scope.REQUEST)
    update_receipt_interactor = provide(UpdateReceiptInteractor, scope=Scope.REQUEST)
    post_production_interactor = provide(
        PostProductionInteractor, scope=Scope.REQUEST
    )
    unpost_production_interactor = provide(
        UnpostProductionInteractor, scope=Scope.REQUEST
    )
    post_sale_interactor = provide(PostSaleInteractor, scope=Scope.REQUEST)
    reverse_sale_interactor = provide(ReverseSaleInteractor, scope=Scope.REQUEST)
    create_write_off_interactor = provide(CreateWriteOffInteractor, scope=Scope.REQUEST)
    delete_write_off_interactor = provide(
        DeleteWriteOffInteractor, scope=Scope.REQUEST
    )
    post_write_off_interactor = provide(PostWriteOffInteractor, scope=Scope.REQUEST)
    update_write_off_interactor = provide(
        UpdateWriteOffInteractor, scope=Scope.REQUEST
    )
    create_shipment_interactor = provide(CreateShipmentInteractor, scope=Scope.REQUEST)
    delete_shipment_interactor = provide(DeleteShipmentInteractor, scope=Scope.REQUEST)
    post_shipment_interactor = provide(PostShipmentInteractor, scope=Scope.REQUEST)
    update_shipment_interactor = provide(UpdateShipmentInteractor, scope=Scope.REQUEST)
    create_inventory_count_interactor = provide(
        CreateInventoryCountInteractor, scope=Scope.REQUEST
    )
    delete_inventory_count_interactor = provide(
        DeleteInventoryCountInteractor, scope=Scope.REQUEST
    )
    post_inventory_count_interactor = provide(
        PostInventoryCountInteractor, scope=Scope.REQUEST
    )
    list_inventory_counts_interactor = provide(
        ListInventoryCountsInteractor, scope=Scope.REQUEST
    )
    get_inventory_count_interactor = provide(
        GetInventoryCountInteractor, scope=Scope.REQUEST
    )
    update_inventory_count_interactor = provide(
        UpdateInventoryCountInteractor, scope=Scope.REQUEST
    )
    create_opening_balance_interactor = provide(
        CreateOpeningBalanceInteractor, scope=Scope.REQUEST
    )
    delete_opening_balance_interactor = provide(
        DeleteOpeningBalanceInteractor, scope=Scope.REQUEST
    )
    update_opening_balance_interactor = provide(
        UpdateOpeningBalanceInteractor, scope=Scope.REQUEST
    )
    post_opening_balance_interactor = provide(
        PostOpeningBalanceInteractor, scope=Scope.REQUEST
    )
    suggest_opening_balance_cost_interactor = provide(
        SuggestOpeningBalanceCostInteractor, scope=Scope.REQUEST
    )
    list_opening_balances_interactor = provide(
        ListOpeningBalancesInteractor, scope=Scope.REQUEST
    )
    get_opening_balance_interactor = provide(
        GetOpeningBalanceInteractor, scope=Scope.REQUEST
    )
    get_balance_interactor = provide(GetBalanceInteractor, scope=Scope.REQUEST)
    list_balances_interactor = provide(ListBalancesInteractor, scope=Scope.REQUEST)
    list_locations_interactor = provide(ListLocationsInteractor, scope=Scope.REQUEST)
    list_movements_interactor = provide(ListMovementsInteractor, scope=Scope.REQUEST)
    list_lot_balances_interactor = provide(
        ListLotBalancesInteractor, scope=Scope.REQUEST
    )
    list_receipts_interactor = provide(ListReceiptsInteractor, scope=Scope.REQUEST)
    get_receipt_interactor = provide(GetReceiptInteractor, scope=Scope.REQUEST)
    list_write_offs_interactor = provide(ListWriteOffsInteractor, scope=Scope.REQUEST)
    get_write_off_interactor = provide(GetWriteOffInteractor, scope=Scope.REQUEST)
    list_shipments_interactor = provide(ListShipmentsInteractor, scope=Scope.REQUEST)
    get_shipment_interactor = provide(GetShipmentInteractor, scope=Scope.REQUEST)
    create_transfer_interactor = provide(CreateTransferInteractor, scope=Scope.REQUEST)
    delete_transfer_interactor = provide(DeleteTransferInteractor, scope=Scope.REQUEST)
    post_transfer_interactor = provide(PostTransferInteractor, scope=Scope.REQUEST)
    list_transfers_interactor = provide(ListTransfersInteractor, scope=Scope.REQUEST)

    unpost_receipt_interactor = provide(
        UnpostReceiptInteractor, scope=Scope.REQUEST
    )
    unpost_write_off_interactor = provide(
        UnpostWriteOffInteractor, scope=Scope.REQUEST
    )
    unpost_shipment_interactor = provide(
        UnpostShipmentInteractor, scope=Scope.REQUEST
    )
    unpost_inventory_count_interactor = provide(
        UnpostInventoryCountInteractor, scope=Scope.REQUEST
    )
    unpost_opening_balance_interactor = provide(
        UnpostOpeningBalanceInteractor, scope=Scope.REQUEST
    )
    unpost_transfer_interactor = provide(
        UnpostTransferInteractor, scope=Scope.REQUEST
    )
    get_transfer_interactor = provide(GetTransferInteractor, scope=Scope.REQUEST)
    update_transfer_interactor = provide(UpdateTransferInteractor, scope=Scope.REQUEST)


    @provide(scope=Scope.REQUEST)
    def get_transfer_reader(self, session: AsyncSession) -> TransferReader:
        return SQLAlchemyTransferReader(session)

    @provide(scope=Scope.REQUEST)
    def get_transfer_posting(
        self, ledger: StockLedger, lot_resolver: LotResolver
    ) -> TransferPosting:
        return TransferPosting(ledger=ledger, lot_resolver=lot_resolver)

    @provide(scope=Scope.REQUEST)
    def get_transfer_repository(self, session: AsyncSession) -> TransferRepository:
        return SQLAlchemyTransferRepository(session)


    @provide(scope=Scope.REQUEST)
    def get_inventory_api(
        self,
        create_receipt_interactor: CreateReceiptInteractor,
        post_receipt_interactor: PostReceiptInteractor,
        post_production_interactor: PostProductionInteractor,
        unpost_production_interactor: UnpostProductionInteractor,
        post_sale_interactor: PostSaleInteractor,
        reverse_sale_interactor: ReverseSaleInteractor,
        balance_repository: StockBalanceRepository,
        movement_repository: StockMovementRepository,
        posting_repository: StockPostingRepository,
        lot_repository: StockLotRepository,
        lot_balance_reader: LotBalanceReader,
        business_api: BusinessAPI,
    ) -> InventoryAPI:
        return InventoryAPI(
            create_receipt_interactor=create_receipt_interactor,
            post_receipt_interactor=post_receipt_interactor,
            post_production_interactor=post_production_interactor,
            unpost_production_interactor=unpost_production_interactor,
            post_sale_interactor=post_sale_interactor,
            reverse_sale_interactor=reverse_sale_interactor,
            balance_repository=balance_repository,
            movement_repository=movement_repository,
            posting_repository=posting_repository,
            lot_repository=lot_repository,
            lot_balance_reader=lot_balance_reader,
            business_api=business_api,
        )
