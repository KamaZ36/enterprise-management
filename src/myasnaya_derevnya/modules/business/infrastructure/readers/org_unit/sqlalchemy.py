from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from myasnaya_derevnya.modules.business.application.dto import (
    CafeOrgUnitListItem,
    OrgUnitListItem,
)
from myasnaya_derevnya.modules.business.domain.entities.org_unit import (
    OrgUnitPublicStatus,
    OrgUnitType,
)
from myasnaya_derevnya.modules.business.infrastructure.readers.org_unit.base import (
    OrgUnitReader,
)
from myasnaya_derevnya.modules.business.infrastructure.tables import ORG_UNITS_TABLE


class SQLAlchemyOrgUnitReader(OrgUnitReader):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(self) -> list[OrgUnitListItem]:
        stmt = select(
            ORG_UNITS_TABLE.c.id,
            ORG_UNITS_TABLE.c.parent_id,
            ORG_UNITS_TABLE.c.type,
            ORG_UNITS_TABLE.c.code,
            ORG_UNITS_TABLE.c.name,
            ORG_UNITS_TABLE.c.is_active,
            ORG_UNITS_TABLE.c.address,
            ORG_UNITS_TABLE.c.phone_number,
            ORG_UNITS_TABLE.c.working_hours,
            ORG_UNITS_TABLE.c.latitude,
            ORG_UNITS_TABLE.c.longitude,
            ORG_UNITS_TABLE.c.is_public,
            ORG_UNITS_TABLE.c.public_status,
            ORG_UNITS_TABLE.c.opening_date,
            ORG_UNITS_TABLE.c.public_group,
            ORG_UNITS_TABLE.c.sort_order,
        ).order_by(ORG_UNITS_TABLE.c.name.asc(), ORG_UNITS_TABLE.c.code.asc())

        rows = (await self._session.execute(stmt)).mappings().all()

        return [self._to_list_item(row) for row in rows]

    async def get_public_units(self) -> list[OrgUnitListItem]:
        stmt = (
            select(
                ORG_UNITS_TABLE.c.id,
                ORG_UNITS_TABLE.c.parent_id,
                ORG_UNITS_TABLE.c.type,
                ORG_UNITS_TABLE.c.code,
                ORG_UNITS_TABLE.c.name,
                ORG_UNITS_TABLE.c.is_active,
                ORG_UNITS_TABLE.c.address,
                ORG_UNITS_TABLE.c.phone_number,
                ORG_UNITS_TABLE.c.working_hours,
                ORG_UNITS_TABLE.c.latitude,
                ORG_UNITS_TABLE.c.longitude,
                ORG_UNITS_TABLE.c.is_public,
                ORG_UNITS_TABLE.c.public_status,
                ORG_UNITS_TABLE.c.opening_date,
                ORG_UNITS_TABLE.c.public_group,
                ORG_UNITS_TABLE.c.sort_order,
            )
            .where(
                ORG_UNITS_TABLE.c.type.in_(
                    [OrgUnitType.SHOP.value, OrgUnitType.CAFE.value]
                ),
                ORG_UNITS_TABLE.c.is_active.is_(True),
                ORG_UNITS_TABLE.c.is_public.is_(True),
                ORG_UNITS_TABLE.c.public_status.in_(
                    [
                        OrgUnitPublicStatus.OPEN.value,
                        OrgUnitPublicStatus.COMING_SOON.value,
                    ]
                ),
            )
            .order_by(
                ORG_UNITS_TABLE.c.sort_order.asc(),
                ORG_UNITS_TABLE.c.name.asc(),
            )
        )
        rows = (await self._session.execute(stmt)).mappings().all()

        return [self._to_list_item(row) for row in rows]

    @staticmethod
    def _to_list_item(row) -> OrgUnitListItem:
        return OrgUnitListItem(
            id=row["id"],
            parent_id=row["parent_id"],
            type=OrgUnitType(row["type"]),
            code=row["code"],
            name=row["name"],
            is_active=row["is_active"],
            address=row["address"],
            phone_number=row["phone_number"],
            working_hours=row["working_hours"] or [],
            latitude=row["latitude"],
            longitude=row["longitude"],
            is_public=row["is_public"],
            public_status=OrgUnitPublicStatus(row["public_status"]),
            opening_date=row["opening_date"],
            public_group=row["public_group"],
            sort_order=row["sort_order"],
        )

    async def get_cafe_list(self) -> list[CafeOrgUnitListItem]:
        stmt = select(ORG_UNITS_TABLE).where(
            ORG_UNITS_TABLE.c.type == OrgUnitType.CAFE,
            ORG_UNITS_TABLE.c.is_active == True,
        )
        rows = (await self._session.execute(stmt)).mappings().all()

        return [
            CafeOrgUnitListItem(
                id=row["id"],
                type=OrgUnitType(row["type"]),
                code=row["code"],
                name=row["name"],
                address=row["address"],
                phone_number=row["phone_number"],
            )
            for row in rows
        ]
