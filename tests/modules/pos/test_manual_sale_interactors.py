from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from myasnaya_derevnya.core.errors import ForbiddenError
from myasnaya_derevnya.modules.business.presentation.business_api import (
    StockLocation,
)
from myasnaya_derevnya.modules.catalog.application.dto import AssortmentItem
from myasnaya_derevnya.modules.catalog.domain.entities.nomenclature import (
    UnitOfMeasurement,
)
from myasnaya_derevnya.modules.inventory.domain.errors import (
    DocumentNotPostedError,
    InsufficientStockError,
)
from myasnaya_derevnya.modules.pos.application.errors import (
    DuplicateManualSaleItemError,
    ManualSaleInsufficientStockError,
    ManualSaleItemNotSellableError,
    ManualSaleNoLinesError,
    ManualSaleSourceInactiveError,
    ManualSaleSourceUnavailableError,
    PosLocationNotFoundError,
    PosManualSaleNotFoundError,
    PosReceiptNotCancellableError,
)
from myasnaya_derevnya.modules.pos.application.interactors.cancel_manual_sale import (
    CancelPosManualSaleCommand,
    CancelPosManualSaleInteractor,
)
from myasnaya_derevnya.modules.pos.application.interactors.create_manual_sale import (
    CreatePosManualSaleCommand,
    CreatePosManualSaleInteractor,
    ManualSaleLineCommand,
)
from myasnaya_derevnya.modules.pos.application.interactors.list_manual_sale_assortment import (
    ListPosManualSaleAssortmentInteractor,
    ListPosManualSaleAssortmentQuery,
)
from myasnaya_derevnya.modules.pos.application.interactors.list_manual_sale_locations import (
    ListPosManualSaleLocationsInteractor,
)
from myasnaya_derevnya.modules.pos.domain.entities.receipt import (
    PosReceipt,
    PosReceiptLine,
    PosReceiptStatus,
)
from myasnaya_derevnya.modules.pos.domain.entities.source import PosSource
from myasnaya_derevnya.modules.pos.domain.errors import InvalidPosQuantityError
from myasnaya_derevnya.modules.pos.domain.permissions import (
    POS_MANUAL_SALE_MANAGE,
    POS_MANUAL_SALE_READ,
)

OCCURRED_AT = datetime(2026, 12, 24, 9, 0, tzinfo=UTC)


class FakeIdentityProvider:
    def __init__(self, user_id: UUID | None = None) -> None:
        self._user_id = user_id or uuid4()

    async def get_current_user_id(self) -> UUID:
        return self._user_id


class FakeStaffAPI:
    def __init__(
        self,
        *,
        allowed: bool = True,
        allowed_pairs: set[tuple[str, UUID]] | None = None,
    ) -> None:
        self._allowed = allowed
        self._allowed_pairs = allowed_pairs
        self.calls: list[tuple[str, UUID | None]] = []

    async def can(
        self, user_id: UUID, permission, org_unit_id: UUID | None
    ) -> bool:
        self.calls.append((permission.code, org_unit_id))
        if self._allowed_pairs is not None:
            return (permission.code, org_unit_id) in self._allowed_pairs
        return self._allowed


class FakeBusinessAPI:
    def __init__(
        self,
        location: StockLocation | None = None,
        *,
        locations: list[StockLocation] | None = None,
    ) -> None:
        self.location = location
        if locations is None:
            locations = [location] if location is not None else []
        self.locations = locations

    async def stock_location(self, org_unit_id: UUID) -> StockLocation | None:
        return self.location

    async def stock_locations(self) -> list[StockLocation]:
        return self.locations


class FakeCatalogAPI:
    def __init__(self, items: list[AssortmentItem]) -> None:
        self.items = items
        self.calls: list[UUID] = []

    async def assortment_for_point(self, org_unit_id: UUID) -> list[AssortmentItem]:
        self.calls.append(org_unit_id)
        return self.items


class FakeInventoryAPI:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.post_calls: list[dict] = []
        self.reverse_calls: list[dict] = []

    async def post_sale(self, **kwargs) -> tuple[int, ...]:
        self.post_calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return ()

    async def reverse_sale(self, **kwargs) -> None:
        self.reverse_calls.append(kwargs)
        if self.error is not None:
            raise self.error


class FakeTransactionManager:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1


class FakeSourceRepository:
    def __init__(
        self,
        source: PosSource | None = None,
        *,
        add_result: bool = True,
    ) -> None:
        self.source = source
        self._add_result = add_result
        self.added: list[PosSource] = []

    async def get_by_id(self, source_id: UUID) -> PosSource | None:
        if self.source is not None and self.source.id == source_id:
            return self.source
        return None

    async def get_manual_by_org_unit(self, org_unit_id: UUID) -> PosSource | None:
        if self.source is not None and self.source.org_unit_id == org_unit_id:
            return self.source
        return None

    async def add_if_absent_manual(self, source: PosSource) -> bool:
        self.added.append(source)
        if self._add_result:
            self.source = source
            return True
        return False

    async def save(self, source: PosSource) -> None:
        self.source = source


class FakeReceiptRepository:
    def __init__(self, receipt: PosReceipt | None = None) -> None:
        self.receipts: dict[UUID, PosReceipt] = {}
        if receipt is not None:
            self.receipts[receipt.id] = receipt
        self.added: list[PosReceipt] = []
        self.saved: list[PosReceipt] = []

    async def add_if_absent(self, receipt: PosReceipt) -> bool:
        self.added.append(receipt)
        self.receipts[receipt.id] = receipt
        return True

    async def get_by_id_for_update(self, receipt_id: UUID) -> PosReceipt | None:
        return self.receipts.get(receipt_id)

    async def save(self, receipt: PosReceipt) -> None:
        self.saved.append(receipt)
        self.receipts[receipt.id] = receipt


def active_location(org_unit_id: UUID) -> StockLocation:
    return StockLocation(
        id=org_unit_id,
        code="SHOP",
        name="Магазин",
        is_active=True,
        type="store",
    )


def assortment_item(
    nomenclature_id: UUID,
    *,
    name: str = "Сыр",
    sku: str = "CHEESE-1",
    price: int = 50000,
    category_name: str = "Молочное",
    description: str | None = None,
) -> AssortmentItem:
    return AssortmentItem(
        nomenclature_id=nomenclature_id,
        name=name,
        sku=sku,
        unit=UnitOfMeasurement.KG,
        value=price,
        category_name=category_name,
        description=description,
    )


def build_create_interactor(
    *,
    org_unit_id: UUID,
    items: list[AssortmentItem] | None = None,
    source: PosSource | None = None,
    add_result: bool = True,
    staff_allowed: bool = True,
    location: StockLocation | None = None,
    inventory_error: Exception | None = None,
) -> tuple[CreatePosManualSaleInteractor, dict]:
    staff_api = FakeStaffAPI(allowed=staff_allowed)
    source_repository = FakeSourceRepository(source, add_result=add_result)
    receipt_repository = FakeReceiptRepository()
    inventory_api = FakeInventoryAPI(inventory_error)
    transactions = FakeTransactionManager()
    catalog_api = FakeCatalogAPI(items or [])

    interactor = CreatePosManualSaleInteractor(
        identity_provider=FakeIdentityProvider(),
        staff_api=staff_api,
        business_api=FakeBusinessAPI(location or active_location(org_unit_id)),
        catalog_api=catalog_api,
        inventory_api=inventory_api,
        source_repository=source_repository,
        receipt_repository=receipt_repository,
        transaction_manager=transactions,
    )
    return interactor, {
        "staff_api": staff_api,
        "source_repository": source_repository,
        "receipt_repository": receipt_repository,
        "inventory_api": inventory_api,
        "transactions": transactions,
        "catalog_api": catalog_api,
    }


async def test_create_manual_sale_uses_point_price_and_auto_creates_source() -> None:
    org_unit_id = uuid4()
    nomenclature_id = uuid4()
    interactor, deps = build_create_interactor(
        org_unit_id=org_unit_id,
        items=[
            assortment_item(
                nomenclature_id,
                name="Сыр Российский",
                sku="CHEESE",
                price=1001,
            )
        ],
    )

    item = await interactor(
        CreatePosManualSaleCommand(
            org_unit_id=org_unit_id,
            lines=(
                ManualSaleLineCommand(
                    nomenclature_id=nomenclature_id,
                    quantity=Decimal("2.5"),
                ),
            ),
        )
    )

    assert item.status == PosReceiptStatus.POSTED.value
    assert item.total_kopecks == 2503
    assert item.lines[0].nomenclature_name == "Сыр Российский"
    assert item.lines[0].price_kopecks == 1001
    assert item.lines[0].amount_kopecks == 2503
    assert item.lines[0].quantity == Decimal("2.5")

    source = deps["source_repository"].source
    assert source is not None and source.is_manual
    assert source.name == "Ручная касса"
    assert source.org_unit_id == org_unit_id

    posted = deps["receipt_repository"].added[0]
    assert posted.status is PosReceiptStatus.POSTED
    assert posted.source_id == source.id
    assert posted.total_kopecks == 2503
    assert posted.kind.value == "sale"
    assert deps["receipt_repository"].saved == [posted]

    call = deps["inventory_api"].post_calls[0]
    assert call["document_id"] == posted.id
    assert call["org_unit_id"] == org_unit_id
    assert len(call["lines"]) == 1
    assert call["lines"][0].nomenclature_id == nomenclature_id
    assert call["lines"][0].quantity == Decimal("2.5")
    assert deps["transactions"].commits == 1
    assert deps["transactions"].rollbacks == 0


async def test_create_manual_sale_requires_permission_and_location() -> None:
    org_unit_id = uuid4()
    interactor, _ = build_create_interactor(
        org_unit_id=org_unit_id, staff_allowed=False
    )
    with pytest.raises(ForbiddenError):
        await interactor(
            CreatePosManualSaleCommand(
                org_unit_id=org_unit_id,
                lines=(
                    ManualSaleLineCommand(
                        nomenclature_id=uuid4(), quantity=Decimal(1)
                    ),
                ),
            )
        )

    inactive = StockLocation(
        id=org_unit_id,
        code="SHOP",
        name="Магазин",
        is_active=False,
        type="store",
    )
    interactor, _ = build_create_interactor(
        org_unit_id=org_unit_id, location=inactive
    )
    with pytest.raises(PosLocationNotFoundError):
        await interactor(
            CreatePosManualSaleCommand(
                org_unit_id=org_unit_id,
                lines=(
                    ManualSaleLineCommand(
                        nomenclature_id=uuid4(), quantity=Decimal(1)
                    ),
                ),
            )
        )


async def test_create_manual_sale_validates_lines_before_posting() -> None:
    org_unit_id = uuid4()
    nomenclature_id = uuid4()
    interactor, deps = build_create_interactor(
        org_unit_id=org_unit_id,
        items=[assortment_item(nomenclature_id)],
    )

    with pytest.raises(ManualSaleNoLinesError):
        await interactor(
            CreatePosManualSaleCommand(org_unit_id=org_unit_id, lines=())
        )

    with pytest.raises(InvalidPosQuantityError):
        await interactor(
            CreatePosManualSaleCommand(
                org_unit_id=org_unit_id,
                lines=(
                    ManualSaleLineCommand(
                        nomenclature_id=nomenclature_id, quantity=Decimal(0)
                    ),
                ),
            )
        )

    with pytest.raises(DuplicateManualSaleItemError):
        await interactor(
            CreatePosManualSaleCommand(
                org_unit_id=org_unit_id,
                lines=(
                    ManualSaleLineCommand(
                        nomenclature_id=nomenclature_id, quantity=Decimal(1)
                    ),
                    ManualSaleLineCommand(
                        nomenclature_id=nomenclature_id, quantity=Decimal(2)
                    ),
                ),
            )
        )

    with pytest.raises(ManualSaleItemNotSellableError):
        await interactor(
            CreatePosManualSaleCommand(
                org_unit_id=org_unit_id,
                lines=(
                    ManualSaleLineCommand(
                        nomenclature_id=uuid4(), quantity=Decimal(1)
                    ),
                ),
            )
        )

    assert deps["inventory_api"].post_calls == []
    assert deps["receipt_repository"].added == []


async def test_create_manual_sale_rejects_inactive_and_missing_sources() -> None:
    org_unit_id = uuid4()
    nomenclature_id = uuid4()
    inactive_source = PosSource.create_manual(org_unit_id=org_unit_id)
    inactive_source.update(is_active=False)
    interactor, _ = build_create_interactor(
        org_unit_id=org_unit_id,
        items=[assortment_item(nomenclature_id)],
        source=inactive_source,
    )
    with pytest.raises(ManualSaleSourceInactiveError):
        await interactor(
            CreatePosManualSaleCommand(
                org_unit_id=org_unit_id,
                lines=(
                    ManualSaleLineCommand(
                        nomenclature_id=nomenclature_id, quantity=Decimal(1)
                    ),
                ),
            )
        )

    interactor, _ = build_create_interactor(
        org_unit_id=org_unit_id,
        items=[assortment_item(nomenclature_id)],
        add_result=False,
    )
    with pytest.raises(ManualSaleSourceUnavailableError):
        await interactor(
            CreatePosManualSaleCommand(
                org_unit_id=org_unit_id,
                lines=(
                    ManualSaleLineCommand(
                        nomenclature_id=nomenclature_id, quantity=Decimal(1)
                    ),
                ),
            )
        )


async def test_create_manual_sale_rolls_back_on_stock_and_unexpected_errors() -> None:
    org_unit_id = uuid4()
    nomenclature_id = uuid4()
    stock_error = InsufficientStockError(
        org_unit_id=org_unit_id,
        nomenclature_id=nomenclature_id,
        available=Decimal(1),
        requested=Decimal(2),
    )
    interactor, deps = build_create_interactor(
        org_unit_id=org_unit_id,
        items=[assortment_item(nomenclature_id)],
        inventory_error=stock_error,
    )
    with pytest.raises(ManualSaleInsufficientStockError):
        await interactor(
            CreatePosManualSaleCommand(
                org_unit_id=org_unit_id,
                lines=(
                    ManualSaleLineCommand(
                        nomenclature_id=nomenclature_id, quantity=Decimal(2)
                    ),
                ),
            )
        )
    assert deps["transactions"].rollbacks == 1
    assert deps["transactions"].commits == 0
    assert deps["receipt_repository"].saved == []

    unexpected = RuntimeError("boom")
    interactor, deps = build_create_interactor(
        org_unit_id=org_unit_id,
        items=[assortment_item(nomenclature_id)],
        inventory_error=unexpected,
    )
    with pytest.raises(RuntimeError, match="boom"):
        await interactor(
            CreatePosManualSaleCommand(
                org_unit_id=org_unit_id,
                lines=(
                    ManualSaleLineCommand(
                        nomenclature_id=nomenclature_id, quantity=Decimal(1)
                    ),
                ),
            )
        )
    assert deps["transactions"].rollbacks == 1
    assert deps["receipt_repository"].saved == []


def build_posted_receipt(source_id: UUID, org_unit_id: UUID) -> PosReceipt:
    receipt_id = uuid4()
    line = PosReceiptLine.create(
        receipt_id=receipt_id,
        line_number=1,
        external_guid=None,
        product_guid=uuid4().hex.upper(),
        product_name="Сыр",
        unit="kg",
        quantity=Decimal(1),
        unit_factor=Decimal(1),
        price_kopecks=50000,
        amount_kopecks=50000,
        discount_kopecks=0,
        raw={"manual": True},
    )
    line.map_to(uuid4())
    receipt = PosReceipt.create(
        receipt_id=receipt_id,
        source_id=source_id,
        agent_id=None,
        batch_id=None,
        external_guid=receipt_id.hex.upper(),
        occurred_at=OCCURRED_AT,
        kind="sale",
        payment_kind="cash",
        total_kopecks=50000,
        subdivision_code=None,
        subdivision_name=None,
        cashier=None,
        shift=None,
        number=None,
        fd_number=None,
        fp_number=None,
        fn_number=None,
        org_unit_id=org_unit_id,
        lines=[line],
        raw={"manual": True},
    )
    receipt.mark_posted()
    return receipt


def build_cancel_interactor(
    *,
    receipt: PosReceipt | None,
    source: PosSource | None,
    staff_allowed: bool = True,
    inventory_error: Exception | None = None,
):
    staff_api = FakeStaffAPI(allowed=staff_allowed)
    source_repository = FakeSourceRepository(source)
    receipt_repository = FakeReceiptRepository(receipt)
    inventory_api = FakeInventoryAPI(inventory_error)
    transactions = FakeTransactionManager()
    interactor = CancelPosManualSaleInteractor(
        identity_provider=FakeIdentityProvider(),
        staff_api=staff_api,
        inventory_api=inventory_api,
        source_repository=source_repository,
        receipt_repository=receipt_repository,
        transaction_manager=transactions,
    )
    return interactor, {
        "receipt_repository": receipt_repository,
        "inventory_api": inventory_api,
        "transactions": transactions,
    }


async def test_cancel_manual_sale_reverses_stock_and_marks_receipt() -> None:
    org_unit_id = uuid4()
    source = PosSource.create_manual(org_unit_id=org_unit_id)
    receipt = build_posted_receipt(source.id, org_unit_id)
    interactor, deps = build_cancel_interactor(receipt=receipt, source=source)

    item = await interactor(CancelPosManualSaleCommand(receipt_id=receipt.id))

    assert item.status == PosReceiptStatus.CANCELLED.value
    assert receipt.status is PosReceiptStatus.CANCELLED
    assert deps["receipt_repository"].saved == [receipt]
    assert deps["inventory_api"].reverse_calls[0]["document_id"] == receipt.id
    assert deps["transactions"].commits == 1
    assert deps["transactions"].rollbacks == 0


async def test_cancel_manual_sale_guards_access_status_and_source() -> None:
    org_unit_id = uuid4()
    source = PosSource.create_manual(org_unit_id=org_unit_id)
    receipt = build_posted_receipt(source.id, org_unit_id)

    interactor, _ = build_cancel_interactor(receipt=None, source=None)
    with pytest.raises(PosManualSaleNotFoundError):
        await interactor(CancelPosManualSaleCommand(receipt_id=uuid4()))

    doka_source = PosSource.create(
        doka_org_id="915612757914",
        name="Касса DoKa",
        org_unit_id=org_unit_id,
    )
    interactor, _ = build_cancel_interactor(receipt=receipt, source=doka_source)
    with pytest.raises(PosManualSaleNotFoundError):
        await interactor(CancelPosManualSaleCommand(receipt_id=receipt.id))

    interactor, _ = build_cancel_interactor(
        receipt=receipt, source=source, staff_allowed=False
    )
    with pytest.raises(ForbiddenError):
        await interactor(CancelPosManualSaleCommand(receipt_id=receipt.id))

    pending = build_posted_receipt(source.id, org_unit_id)
    pending.mark_cancelled()
    interactor, _ = build_cancel_interactor(receipt=pending, source=source)
    with pytest.raises(PosReceiptNotCancellableError):
        await interactor(CancelPosManualSaleCommand(receipt_id=pending.id))


async def test_cancel_manual_sale_rolls_back_on_reversal_conflict() -> None:
    org_unit_id = uuid4()
    source = PosSource.create_manual(org_unit_id=org_unit_id)
    receipt = build_posted_receipt(source.id, org_unit_id)
    interactor, deps = build_cancel_interactor(
        receipt=receipt,
        source=source,
        inventory_error=DocumentNotPostedError(receipt.id),
    )

    with pytest.raises(PosReceiptNotCancellableError):
        await interactor(CancelPosManualSaleCommand(receipt_id=receipt.id))

    assert deps["transactions"].rollbacks == 1
    assert deps["transactions"].commits == 0
    assert receipt.status is PosReceiptStatus.POSTED


async def test_manual_locations_require_read_or_sell_permission() -> None:
    first = StockLocation(
        id=uuid4(), code="SHOP", name="Магазин", is_active=True, type="store"
    )
    second = StockLocation(
        id=uuid4(), code="CAFE", name="Кафе", is_active=True, type="cafe"
    )
    inactive = StockLocation(
        id=uuid4(), code="OLD", name="Старая", is_active=False, type="store"
    )
    business_api = FakeBusinessAPI(locations=[first, second, inactive])

    staff_api = FakeStaffAPI(
        allowed_pairs={(POS_MANUAL_SALE_READ.code, first.id)}
    )
    interactor = ListPosManualSaleLocationsInteractor(
        identity_provider=FakeIdentityProvider(),
        staff_api=staff_api,
        business_api=business_api,
    )

    items = await interactor()

    assert [(item.id, item.name) for item in items] == [(first.id, "Магазин")]

    staff_api._allowed_pairs = {(POS_MANUAL_SALE_MANAGE.code, second.id)}
    items = await interactor()
    assert [item.id for item in items] == [second.id]


async def test_manual_locations_returns_empty_list_when_nothing_allowed() -> None:
    location = StockLocation(
        id=uuid4(), code="SHOP", name="Магазин", is_active=True, type="store"
    )
    interactor = ListPosManualSaleLocationsInteractor(
        identity_provider=FakeIdentityProvider(),
        staff_api=FakeStaffAPI(allowed=False),
        business_api=FakeBusinessAPI(location),
    )

    assert await interactor() == []


async def test_manual_assortment_searches_and_requires_permission() -> None:
    org_unit_id = uuid4()
    first_id = uuid4()
    second_id = uuid4()
    items = [
        assortment_item(
            first_id,
            name="Сыр Российский",
            sku="CHEESE-1",
            category_name="Молочное",
            description="Полутвёрдый",
        ),
        assortment_item(
            second_id,
            name="Хлеб Бородинский",
            sku="BREAD-1",
            category_name="Выпечка",
        ),
    ]
    # Скрываем второй товар стоп-листом на уровне CatalogAPI.
    catalog_api = FakeCatalogAPI([items[0]])
    interactor = ListPosManualSaleAssortmentInteractor(
        identity_provider=FakeIdentityProvider(),
        staff_api=FakeStaffAPI(allowed=True),
        business_api=FakeBusinessAPI(active_location(org_unit_id)),
        catalog_api=catalog_api,
    )

    products = await interactor(
        ListPosManualSaleAssortmentQuery(org_unit_id=org_unit_id, search="сыр молочное")
    )
    assert [product.nomenclature_id for product in products] == [first_id]
    assert products[0].price_kopecks == 50000
    assert products[0].unit == "kg"

    empty = await interactor(
        ListPosManualSaleAssortmentQuery(org_unit_id=org_unit_id, search="bread")
    )
    assert empty == []

    with pytest.raises(ForbiddenError):
        await ListPosManualSaleAssortmentInteractor(
            identity_provider=FakeIdentityProvider(),
            staff_api=FakeStaffAPI(allowed=False),
            business_api=FakeBusinessAPI(active_location(org_unit_id)),
            catalog_api=catalog_api,
        )(ListPosManualSaleAssortmentQuery(org_unit_id=org_unit_id))
