from uuid import uuid4

from myasnaya_derevnya.modules.business.application.dto import OrgUnitListItem
from myasnaya_derevnya.modules.business.application.interactors.list_public_locations import (
    ListPublicLocationsInteractor,
)
from myasnaya_derevnya.modules.business.domain.entities.org_unit import (
    OrgUnitPublicStatus,
    OrgUnitType,
)


class FakeReader:
    def __init__(self, items: list[OrgUnitListItem]) -> None:
        self.items = items

    async def get_public_units(self) -> list[OrgUnitListItem]:
        return self.items


def make_unit(
    *,
    unit_type: OrgUnitType,
    name: str,
    public_group: str | None = None,
    address: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    working_hours: list[dict] | None = None,
    public_status: OrgUnitPublicStatus = OrgUnitPublicStatus.OPEN,
    sort_order: int = 0,
) -> OrgUnitListItem:
    return OrgUnitListItem(
        id=uuid4(),
        parent_id=None,
        type=unit_type,
        code="TEST",
        name=name,
        is_active=True,
        address=address,
        phone_number=None,
        working_hours=working_hours or [],
        latitude=latitude,
        longitude=longitude,
        is_public=True,
        public_status=public_status,
        public_group=public_group,
        sort_order=sort_order,
    )


async def test_groups_units_by_public_group_and_orders_shop_first() -> None:
    cafe = make_unit(
        unit_type=OrgUnitType.CAFE,
        name="Кафе",
        public_group="Gribanovsky",
        working_hours=[
            {"days": [1, 2, 3, 4, 5], "opens": "11:00", "closes": "22:00"}
        ],
        public_status=OrgUnitPublicStatus.OPEN,
    )
    shop = make_unit(
        unit_type=OrgUnitType.SHOP,
        name="Магазин",
        public_group=" gribanovsky ",
        address="Советская, 208",
        latitude=51.1,
        longitude=40.2,
        working_hours=[
            {"days": [1, 2, 3, 4, 5, 6, 7], "opens": "09:00", "closes": "20:00"}
        ],
        sort_order=1,
    )

    result = await ListPublicLocationsInteractor(
        FakeReader([cafe, shop])  # type: ignore[arg-type]
    )()

    assert len(result) == 1
    location = result[0]
    assert location.key == "gribanovsky"
    assert location.name == "Магазин"
    assert location.address == "Советская, 208"
    assert (location.latitude, location.longitude) == (51.1, 40.2)
    assert [unit.type for unit in location.units] == [
        OrgUnitType.SHOP,
        OrgUnitType.CAFE,
    ]
    assert location.units[1].working_hours[0]["opens"] == "11:00"


async def test_separate_units_become_separate_locations_and_sort() -> None:
    first = make_unit(
        unit_type=OrgUnitType.SHOP, name="Магазин А", sort_order=2
    )
    second = make_unit(
        unit_type=OrgUnitType.SHOP,
        name="Магазин Б",
        sort_order=1,
        public_status=OrgUnitPublicStatus.COMING_SOON,
    )

    result = await ListPublicLocationsInteractor(
        FakeReader([first, second])  # type: ignore[arg-type]
    )()

    assert [location.name for location in result] == ["Магазин Б", "Магазин А"]
    assert result[0].units[0].public_status is OrgUnitPublicStatus.COMING_SOON
