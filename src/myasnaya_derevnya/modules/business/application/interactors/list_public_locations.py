from myasnaya_derevnya.modules.business.application.dto import (
    OrgUnitListItem,
    PublicLocation,
    PublicLocationUnit,
)
from myasnaya_derevnya.modules.business.domain.entities.org_unit import OrgUnitType
from myasnaya_derevnya.modules.business.infrastructure.readers.org_unit.base import (
    OrgUnitReader,
)

UNIT_TYPE_ORDER = {
    OrgUnitType.SHOP: 0,
    OrgUnitType.CAFE: 1,
}


class ListPublicLocationsInteractor:
    def __init__(self, org_unit_reader: OrgUnitReader) -> None:
        self._org_unit_reader = org_unit_reader

    async def __call__(self) -> list[PublicLocation]:
        units = await self._org_unit_reader.get_public_units()

        grouped: dict[str, list[OrgUnitListItem]] = {}
        for unit in units:
            key = (unit.public_group or "").strip().lower() or str(unit.id)
            grouped.setdefault(key, []).append(unit)

        locations: list[tuple[tuple[int, str, str], PublicLocation]] = []
        for key, group_units in grouped.items():
            group_units.sort(
                key=lambda unit: (
                    UNIT_TYPE_ORDER.get(unit.type, 9),
                    unit.sort_order,
                    unit.name,
                )
            )
            main_unit = group_units[0]
            address = next(
                (unit.address for unit in group_units if unit.address), None
            )
            latitude = next(
                (
                    unit.latitude
                    for unit in group_units
                    if unit.latitude is not None
                ),
                None,
            )
            longitude = next(
                (
                    unit.longitude
                    for unit in group_units
                    if unit.longitude is not None
                ),
                None,
            )
            public_units = [
                PublicLocationUnit(
                    id=unit.id,
                    type=unit.type,
                    code=unit.code,
                    name=unit.name,
                    phone_number=unit.phone_number,
                    working_hours=unit.working_hours,
                    public_status=unit.public_status,
                    opening_date=unit.opening_date,
                )
                for unit in group_units
            ]
            location = PublicLocation(
                key=key,
                name=main_unit.name,
                address=address,
                latitude=latitude,
                longitude=longitude,
                units=public_units,
            )
            sort_key = (
                min(unit.sort_order for unit in group_units),
                main_unit.name,
                key,
            )
            locations.append((sort_key, location))

        locations.sort(key=lambda item: item[0])
        return [location for _, location in locations]
