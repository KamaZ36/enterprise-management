from uuid import UUID

from sqlalchemy import RowMapping, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from myasnaya_derevnya.core.database.search import like_pattern
from myasnaya_derevnya.modules.catalog.application.dto import (
    NomenclatureStockSettings,
)
from myasnaya_derevnya.modules.catalog.domain.entities.nomenclature import (
    Nomenclature,
    UnitOfMeasurement,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.nomenclature.base import (
    NomenclatureRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.tables import NOMENCLATURES_TABLE


class SQLAlchemyNomenclatureRepository(NomenclatureRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, nomenclature: Nomenclature) -> None:
        await self._session.execute(
            insert(NOMENCLATURES_TABLE).values(
                id=nomenclature.id,
                sku=nomenclature.sku,
                name=nomenclature.name,
                unit=nomenclature.unit.value,
                category_id=nomenclature.category_id,
                is_active=nomenclature.is_active,
                image_url=nomenclature.image_url,
                description=nomenclature.description,
                requires_vetis=nomenclature.requires_vetis,
                gtin=nomenclature.gtin,
                is_stock_tracked=nomenclature.is_stock_tracked,
                cost_price=nomenclature.cost_price,
                created_at=nomenclature.created_at,
            )
        )

    async def save(self, nomenclature: Nomenclature) -> None:
        await self._session.execute(
            update(NOMENCLATURES_TABLE)
            .where(NOMENCLATURES_TABLE.c.id == nomenclature.id)
            .values(
                sku=nomenclature.sku,
                name=nomenclature.name,
                category_id=nomenclature.category_id,
                unit=nomenclature.unit.value,
                is_active=nomenclature.is_active,
                image_url=nomenclature.image_url,
                description=nomenclature.description,
                requires_vetis=nomenclature.requires_vetis,
                gtin=nomenclature.gtin,
                is_stock_tracked=nomenclature.is_stock_tracked,
                cost_price=nomenclature.cost_price,
            )
        )

    async def get_by_id(self, nomenclature_id: UUID) -> Nomenclature | None:
        stmt = select(NOMENCLATURES_TABLE).where(
            NOMENCLATURES_TABLE.c.id == nomenclature_id
        )
        result = await self._session.execute(stmt)
        row = result.mappings().one_or_none()

        if row is None:
            return None

        return self._to_entity(row)

    async def get_names(self, nomenclature_ids: set[UUID]) -> dict[UUID, str]:
        if not nomenclature_ids:
            return {}

        stmt = select(NOMENCLATURES_TABLE.c.id, NOMENCLATURES_TABLE.c.name).where(
            NOMENCLATURES_TABLE.c.id.in_(nomenclature_ids)
        )
        rows = (await self._session.execute(stmt)).all()

        return {row[0]: row[1] for row in rows}

    async def get_vetis_requirements(
        self, nomenclature_ids: set[UUID]
    ) -> dict[UUID, bool]:
        if not nomenclature_ids:
            return {}

        stmt = select(
            NOMENCLATURES_TABLE.c.id,
            NOMENCLATURES_TABLE.c.requires_vetis,
        ).where(NOMENCLATURES_TABLE.c.id.in_(nomenclature_ids))
        rows = (await self._session.execute(stmt)).all()

        return {row[0]: row[1] for row in rows}

    async def get_stock_settings(
        self, nomenclature_ids: set[UUID]
    ) -> dict[UUID, NomenclatureStockSettings]:
        if not nomenclature_ids:
            return {}

        stmt = select(
            NOMENCLATURES_TABLE.c.id,
            NOMENCLATURES_TABLE.c.is_stock_tracked,
            NOMENCLATURES_TABLE.c.cost_price,
        ).where(NOMENCLATURES_TABLE.c.id.in_(nomenclature_ids))
        rows = (await self._session.execute(stmt)).all()

        return {
            row[0]: NomenclatureStockSettings(
                is_stock_tracked=row[1],
                cost_price=row[2],
            )
            for row in rows
        }

    async def get_ids_by_search(self, search: str, *, limit: int) -> list[UUID]:
        tokens = [token for token in search.split() if token.strip()]
        if not tokens or limit <= 0:
            return []

        conditions = [
            or_(
                NOMENCLATURES_TABLE.c.name.ilike(like_pattern(token), escape="\\"),
                NOMENCLATURES_TABLE.c.sku.ilike(like_pattern(token), escape="\\"),
                NOMENCLATURES_TABLE.c.gtin == token,
            )
            for token in tokens
        ]

        stmt = (
            select(NOMENCLATURES_TABLE.c.id)
            .where(*conditions)
            .order_by(
                NOMENCLATURES_TABLE.c.name.asc(),
                NOMENCLATURES_TABLE.c.id.asc(),
            )
            .limit(limit)
        )

        return list((await self._session.execute(stmt)).scalars().all())

    async def get_id_by_gtin(self, gtin: str) -> UUID | None:
        normalized = gtin.strip()
        if not normalized:
            return None

        stmt = (
            select(NOMENCLATURES_TABLE.c.id)
            .where(
                NOMENCLATURES_TABLE.c.gtin == normalized,
                NOMENCLATURES_TABLE.c.is_active.is_(True),
            )
            .order_by(NOMENCLATURES_TABLE.c.name.asc())
            .limit(1)
        )

        return (await self._session.execute(stmt)).scalar_one_or_none()

    def _to_entity(self, row: RowMapping) -> Nomenclature:
        return Nomenclature(
            id=row["id"],
            sku=row["sku"],
            name=row["name"],
            unit=UnitOfMeasurement(row["unit"]),
            category_id=row["category_id"],
            created_at=row["created_at"],
            is_active=row["is_active"],
            image_url=row["image_url"],
            description=row["description"],
            requires_vetis=row["requires_vetis"],
            gtin=row["gtin"],
            is_stock_tracked=row["is_stock_tracked"],
            cost_price=row["cost_price"],
        )
