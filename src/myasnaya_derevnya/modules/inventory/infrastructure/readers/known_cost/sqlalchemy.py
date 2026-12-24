from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from myasnaya_derevnya.modules.inventory.application.dto import KnownCostCandidate
from myasnaya_derevnya.modules.inventory.domain.value_objects.document_status import (
    DocumentStatus,
)
from myasnaya_derevnya.modules.inventory.infrastructure.readers.known_cost.base import (
    KnownCostReader,
)
from myasnaya_derevnya.modules.inventory.infrastructure.tables import (
    OPENING_BALANCE_LINES_TABLE,
    OPENING_BALANCES_TABLE,
    RECEIPT_LINES_TABLE,
    RECEIPTS_TABLE,
    STOCK_BALANCES_TABLE,
)

DOCUMENT_LIMIT = 100


class SQLAlchemyKnownCostReader(KnownCostReader):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def candidates(self, nomenclature_id: UUID) -> list[KnownCostCandidate]:
        stock_stmt = (
            select(
                STOCK_BALANCES_TABLE.c.org_unit_id,
                STOCK_BALANCES_TABLE.c.average_unit_cost,
            )
            .where(
                STOCK_BALANCES_TABLE.c.nomenclature_id == nomenclature_id,
                STOCK_BALANCES_TABLE.c.quantity > 0,
                STOCK_BALANCES_TABLE.c.average_unit_cost > 0,
            )
            .order_by(
                STOCK_BALANCES_TABLE.c.quantity.desc(),
                STOCK_BALANCES_TABLE.c.updated_at.desc(),
            )
        )
        stock_rows = (await self._session.execute(stock_stmt)).mappings().all()
        candidates = [
            KnownCostCandidate(
                unit_cost=row["average_unit_cost"],
                source_org_unit_id=row["org_unit_id"],
                source_kind="stock",
            )
            for row in stock_rows
        ]

        posted = DocumentStatus.POSTED.value
        opening_rows = (
            await self._session.execute(
                select(
                    OPENING_BALANCES_TABLE.c.org_unit_id,
                    OPENING_BALANCE_LINES_TABLE.c.unit_cost,
                    OPENING_BALANCES_TABLE.c.occurred_at,
                )
                .join(
                    OPENING_BALANCES_TABLE,
                    OPENING_BALANCES_TABLE.c.id
                    == OPENING_BALANCE_LINES_TABLE.c.opening_balance_id,
                )
                .where(
                    OPENING_BALANCE_LINES_TABLE.c.nomenclature_id == nomenclature_id,
                    OPENING_BALANCE_LINES_TABLE.c.unit_cost > 0,
                    OPENING_BALANCES_TABLE.c.status == posted,
                )
                .order_by(
                    OPENING_BALANCES_TABLE.c.occurred_at.desc(),
                    OPENING_BALANCES_TABLE.c.created_at.desc(),
                )
                .limit(DOCUMENT_LIMIT)
            )
        ).mappings().all()
        receipt_rows = (
            await self._session.execute(
                select(
                    RECEIPTS_TABLE.c.org_unit_id,
                    RECEIPT_LINES_TABLE.c.unit_cost,
                    RECEIPTS_TABLE.c.occurred_at,
                )
                .join(
                    RECEIPTS_TABLE,
                    RECEIPTS_TABLE.c.id == RECEIPT_LINES_TABLE.c.receipt_id,
                )
                .where(
                    RECEIPT_LINES_TABLE.c.nomenclature_id == nomenclature_id,
                    RECEIPT_LINES_TABLE.c.unit_cost > 0,
                    RECEIPTS_TABLE.c.status == posted,
                )
                .order_by(
                    RECEIPTS_TABLE.c.occurred_at.desc(),
                    RECEIPTS_TABLE.c.created_at.desc(),
                )
                .limit(DOCUMENT_LIMIT)
            )
        ).mappings().all()

        document_candidates: list[tuple[datetime, KnownCostCandidate]] = []
        for kind, rows in (
            ("opening_balance", opening_rows),
            ("receipt", receipt_rows),
        ):
            document_candidates.extend(
                (
                    row["occurred_at"],
                    KnownCostCandidate(
                        unit_cost=row["unit_cost"],
                        source_org_unit_id=row["org_unit_id"],
                        source_kind=kind,
                    ),
                )
                for row in rows
            )

        document_candidates.sort(key=lambda pair: pair[0], reverse=True)
        candidates.extend(candidate for _, candidate in document_candidates)

        return candidates
