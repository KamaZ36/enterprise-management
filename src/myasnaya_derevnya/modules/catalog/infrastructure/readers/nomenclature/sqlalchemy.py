from uuid import UUID

from sqlalchemy import RowMapping, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from myasnaya_derevnya.core.database.search import like_pattern
from myasnaya_derevnya.modules.catalog.application.dto import NomenclatureListItem
from myasnaya_derevnya.modules.catalog.domain.entities.nomenclature import (
    UnitOfMeasurement,
)
from myasnaya_derevnya.modules.catalog.infrastructure.readers.nomenclature.base import (
    NomenclatureReader,
)
from myasnaya_derevnya.modules.catalog.infrastructure.tables import (
    CATEGORIES_TABLE,
    NOMENCLATURES_TABLE,
)


class SQLAlchemyNomenclatureReader(NomenclatureReader):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(
        self,
        *,
        search: str | None = None,
        category_id: UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[NomenclatureListItem], int]:
        conditions = self._conditions(search=search, category_id=category_id)

        total = await self._session.scalar(
            select(func.count()).select_from(NOMENCLATURES_TABLE).where(*conditions)
        )

        stmt = (
            select(
                NOMENCLATURES_TABLE.c.id,
                NOMENCLATURES_TABLE.c.sku,
                NOMENCLATURES_TABLE.c.name,
                NOMENCLATURES_TABLE.c.unit,
                NOMENCLATURES_TABLE.c.category_id,
                NOMENCLATURES_TABLE.c.is_active,
                NOMENCLATURES_TABLE.c.image_url,
                NOMENCLATURES_TABLE.c.description,
                NOMENCLATURES_TABLE.c.requires_vetis,
                NOMENCLATURES_TABLE.c.gtin,
                NOMENCLATURES_TABLE.c.is_stock_tracked,
                NOMENCLATURES_TABLE.c.cost_price,
                CATEGORIES_TABLE.c.name.label("category_name"),
            )
            .join(
                CATEGORIES_TABLE,
                CATEGORIES_TABLE.c.id == NOMENCLATURES_TABLE.c.category_id,
            )
            .where(*conditions)
            .order_by(
                self._exact_match_key(search),
                NOMENCLATURES_TABLE.c.name.asc(),
                NOMENCLATURES_TABLE.c.sku.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        rows = (await self._session.execute(stmt)).mappings().all()

        return [self._to_dto(row) for row in rows], total or 0

    @staticmethod
    def _exact_match_key(search: str | None):
        exact = (search or "").strip()

        return case(
            (
                or_(
                    NOMENCLATURES_TABLE.c.sku == exact,
                    NOMENCLATURES_TABLE.c.name == exact,
                    NOMENCLATURES_TABLE.c.gtin == exact,
                ),
                0,
            ),
            else_=1,
        )

    def _conditions(
        self,
        *,
        search: str | None,
        category_id: UUID | None,
    ) -> list:
        conditions: list = []

        if search:
            conditions.extend(
                or_(
                    NOMENCLATURES_TABLE.c.name.ilike(like_pattern(token), escape="\\"),
                    NOMENCLATURES_TABLE.c.sku.ilike(like_pattern(token), escape="\\"),
                    NOMENCLATURES_TABLE.c.gtin == token,
                )
                for token in search.split()
            )
        if category_id is not None:
            conditions.append(NOMENCLATURES_TABLE.c.category_id == category_id)

        return conditions

    def _to_dto(self, row: RowMapping) -> NomenclatureListItem:
        return NomenclatureListItem(
            id=row["id"],
            sku=row["sku"],
            name=row["name"],
            unit=UnitOfMeasurement(row["unit"]),
            category_id=row["category_id"],
            category_name=row["category_name"],
            is_active=row["is_active"],
            image_url=row["image_url"],
            description=row["description"],
            requires_vetis=row["requires_vetis"],
            gtin=row["gtin"],
            is_stock_tracked=row["is_stock_tracked"],
            cost_price=row["cost_price"],
        )
