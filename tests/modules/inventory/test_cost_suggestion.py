from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from myasnaya_derevnya.core.errors import ForbiddenError
from myasnaya_derevnya.modules.business.presentation.business_api import (
    StockLocation,
)
from myasnaya_derevnya.modules.catalog.application.dto import (
    NomenclatureStockSettings,
)
from myasnaya_derevnya.modules.inventory.application.dto import KnownCostCandidate
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.create import (
    CreateOpeningBalanceCommand,
    OpeningBalanceLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.post import (
    PostOpeningBalanceCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.suggest_cost import (
    SuggestOpeningBalanceCostInteractor,
    SuggestOpeningBalanceCostQuery,
)
from myasnaya_derevnya.modules.inventory.domain.errors import (
    LocationNotFoundError,
    NomenclatureNotFoundError,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.known_cost.sqlalchemy import (
    SQLAlchemyKnownCostReader,
)
from tests.modules.inventory.helpers import (
    build_opening_balance_actors,
)

TARGET = uuid4()
SOURCE = uuid4()
OTHER_SOURCE = uuid4()
NOMENCLATURE = uuid4()


class FakeIdentityProvider:
    async def get_current_user_id(self) -> UUID:
        return uuid4()


class FakeBusinessAPI:
    def __init__(
        self,
        location: StockLocation | None,
        titles: dict[UUID, str] | None = None,
    ) -> None:
        self._location = location
        self._titles = titles or {}

    async def stock_location(self, org_unit_id: UUID) -> StockLocation | None:
        if self._location is None or self._location.id != org_unit_id:
            return None
        return self._location

    async def org_unit_titles(self, org_unit_ids) -> dict[UUID, str]:
        return {
            unit_id: self._titles[unit_id]
            for unit_id in org_unit_ids
            if unit_id in self._titles
        }


class FakeCatalogAPI:
    def __init__(
        self,
        names: dict[UUID, str] | None = None,
        settings: dict[UUID, NomenclatureStockSettings] | None = None,
    ) -> None:
        self._names = names or {}
        self._settings = settings or {}

    async def nomenclature_names(self, nomenclature_ids) -> dict[UUID, str]:
        return {
            key: self._names[key]
            for key in nomenclature_ids
            if key in self._names
        }

    async def nomenclature_stock_settings(
        self, nomenclature_ids
    ) -> dict[UUID, NomenclatureStockSettings]:
        return {
            key: self._settings[key]
            for key in nomenclature_ids
            if key in self._settings
        }


class FakeStaffAPI:
    def __init__(self, allowed: set[tuple[str, UUID]]) -> None:
        self._allowed = allowed
        self.checked: list[tuple[str, UUID | None]] = []

    async def can(self, *, user_id, permission, org_unit_id) -> bool:
        self.checked.append((permission.code, org_unit_id))
        return (permission.code, org_unit_id) in self._allowed


class FakeKnownCostReader:
    def __init__(self, candidates: list[KnownCostCandidate]) -> None:
        self._candidates = candidates
        self.calls: list[UUID] = []

    async def candidates(self, nomenclature_id: UUID) -> list[KnownCostCandidate]:
        self.calls.append(nomenclature_id)
        return list(self._candidates)


def make_location(org_unit_id: UUID, name: str = "Магазин") -> StockLocation:
    return StockLocation(
        id=org_unit_id,
        code=f"LOC-{org_unit_id.hex[:4]}",
        name=name,
        is_active=True,
    )


def build_interactor(
    *,
    candidates: list[KnownCostCandidate] | None = None,
    allowed: set[tuple[str, UUID]] | None = None,
    location: StockLocation | None = None,
    names: dict[UUID, str] | None = None,
    settings: dict[UUID, NomenclatureStockSettings] | None = None,
) -> tuple[SuggestOpeningBalanceCostInteractor, FakeKnownCostReader, FakeStaffAPI]:
    reader = FakeKnownCostReader(candidates or [])
    staff = FakeStaffAPI(
        allowed
        if allowed is not None
        else {
            ("inventory.opening_balance.manage", TARGET),
            ("inventory.cost.read", SOURCE),
        }
    )
    interactor = SuggestOpeningBalanceCostInteractor(
        identity_provider=FakeIdentityProvider(),
        business_api=FakeBusinessAPI(
            location=location or make_location(TARGET),
            titles={TARGET: "Магазин", SOURCE: "Цех-1", OTHER_SOURCE: "Склад"},
        ),
        catalog_api=FakeCatalogAPI(
            names=names if names is not None else {NOMENCLATURE: "Колбаса"},
            settings=settings,
        ),
        staff_api=staff,
        known_cost_reader=reader,
    )
    return interactor, reader, staff


async def test_returns_cost_from_stock_of_readable_source() -> None:
    interactor, _, staff = build_interactor(
        candidates=[
            KnownCostCandidate(
                unit_cost=Decimal("450.50"),
                source_org_unit_id=SOURCE,
                source_kind="stock",
            )
        ]
    )

    result = await interactor(
        SuggestOpeningBalanceCostQuery(
            org_unit_id=TARGET,
            nomenclature_id=NOMENCLATURE,
        )
    )

    assert result.unit_cost == Decimal("450.50")
    assert result.source_org_unit_id == SOURCE
    assert result.source_org_unit_name == "Цех-1"
    assert result.source_kind == "stock"
    assert staff.checked == [
        ("inventory.opening_balance.manage", TARGET),
        ("inventory.cost.read", SOURCE),
    ]


async def test_skips_source_without_read_cost_permission() -> None:
    interactor, _, staff = build_interactor(
        candidates=[
            KnownCostCandidate(
                unit_cost=Decimal(100),
                source_org_unit_id=SOURCE,
                source_kind="stock",
            ),
            KnownCostCandidate(
                unit_cost=Decimal(200),
                source_org_unit_id=OTHER_SOURCE,
                source_kind="receipt",
            ),
        ],
        allowed={
            ("inventory.opening_balance.manage", TARGET),
            ("inventory.cost.read", OTHER_SOURCE),
        },
    )

    result = await interactor(
        SuggestOpeningBalanceCostQuery(
            org_unit_id=TARGET,
            nomenclature_id=NOMENCLATURE,
        )
    )

    assert result.unit_cost == Decimal(200)
    assert result.source_org_unit_id == OTHER_SOURCE
    assert result.source_kind == "receipt"
    assert staff.checked == [
        ("inventory.opening_balance.manage", TARGET),
        ("inventory.cost.read", SOURCE),
        ("inventory.cost.read", OTHER_SOURCE),
    ]


async def test_falls_back_to_catalogue_cost_price() -> None:
    interactor, _, _ = build_interactor(
        settings={
            NOMENCLATURE: NomenclatureStockSettings(
                is_stock_tracked=False,
                cost_price=1500,
            )
        }
    )

    result = await interactor(
        SuggestOpeningBalanceCostQuery(
            org_unit_id=TARGET,
            nomenclature_id=NOMENCLATURE,
        )
    )

    assert result.unit_cost == Decimal(15)
    assert result.source_kind == "catalogue"
    assert result.source_org_unit_id is None


async def test_returns_empty_suggestion_when_nothing_known() -> None:
    interactor, _, _ = build_interactor()

    result = await interactor(
        SuggestOpeningBalanceCostQuery(
            org_unit_id=TARGET,
            nomenclature_id=NOMENCLATURE,
        )
    )

    assert result.unit_cost is None
    assert result.source_kind is None


async def test_requires_manage_opening_balance_permission() -> None:
    interactor, reader, _ = build_interactor(allowed=set())

    with pytest.raises(ForbiddenError):
        await interactor(
            SuggestOpeningBalanceCostQuery(
                org_unit_id=TARGET,
                nomenclature_id=NOMENCLATURE,
            )
        )

    assert reader.calls == []


async def test_requires_stock_location() -> None:
    interactor, _, _ = build_interactor(location=make_location(uuid4()))

    with pytest.raises(LocationNotFoundError):
        await interactor(
            SuggestOpeningBalanceCostQuery(
                org_unit_id=TARGET,
                nomenclature_id=NOMENCLATURE,
            )
        )


async def test_requires_existing_nomenclature() -> None:
    interactor, reader, _ = build_interactor(names={})

    with pytest.raises(NomenclatureNotFoundError):
        await interactor(
            SuggestOpeningBalanceCostQuery(
                org_unit_id=TARGET,
                nomenclature_id=NOMENCLATURE,
            )
        )

    assert reader.calls == []


@pytest.mark.db
async def test_reader_returns_stock_candidate_after_posting(
    db_session: AsyncSession,
    make_location,
    make_nomenclature,
) -> None:
    location = await make_location()
    nomenclature = await make_nomenclature()
    actors = build_opening_balance_actors(db_session)
    document_id = await actors.create(
        CreateOpeningBalanceCommand(
            org_unit_id=location.id,
            occurred_at=datetime(2026, 11, 1, 9, 0, tzinfo=UTC),
            lines=[
                OpeningBalanceLineCommand(
                    nomenclature_id=nomenclature.id,
                    quantity=Decimal(10),
                    unit_cost=Decimal("450.50"),
                )
            ],
        )
    )
    reader = SQLAlchemyKnownCostReader(db_session)

    assert await reader.candidates(nomenclature.id) == []

    await actors.post(PostOpeningBalanceCommand(opening_balance_id=document_id))

    candidates = await reader.candidates(nomenclature.id)

    assert candidates
    assert candidates[0].source_org_unit_id == location.id
    assert candidates[0].source_kind == "stock"
    assert candidates[0].unit_cost == Decimal("450.50")
    assert any(
        candidate.source_kind == "opening_balance"
        and candidate.unit_cost == Decimal("450.50")
        for candidate in candidates
    )
