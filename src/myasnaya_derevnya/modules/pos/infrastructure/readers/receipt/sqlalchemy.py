from dataclasses import asdict
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from myasnaya_derevnya.modules.pos.application.dto import (
    PosManualSaleItem,
    PosManualSaleLineItem,
    PosReceiptDetail,
    PosReceiptLineItem,
    PosReceiptListItem,
    PosSourceReceiptStats,
)
from myasnaya_derevnya.modules.pos.infrastructure.readers.receipt.base import (
    PosReceiptReader,
)
from myasnaya_derevnya.modules.pos.infrastructure.tables import (
    POS_RECEIPT_LINES_TABLE,
    POS_RECEIPTS_TABLE,
    POS_SOURCES_TABLE,
)


class SQLAlchemyPosReceiptReader(PosReceiptReader):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(
        self,
        *,
        source_id: UUID | None,
        status: str | None,
        date_from: datetime | None,
        date_to: datetime | None,
        org_unit_ids: frozenset[UUID] | None,
        limit: int,
        offset: int,
    ) -> tuple[list[PosReceiptListItem], int]:
        conditions = self._conditions(
            source_id=source_id,
            status=status,
            date_from=date_from,
            date_to=date_to,
            org_unit_ids=org_unit_ids,
        )

        stmt = (
            select(
                POS_RECEIPTS_TABLE,
                POS_SOURCES_TABLE.c.name.label("source_name"),
                self._line_count().label("line_count"),
                self._unmapped_count().label("unmapped_count"),
            )
            .join(
                POS_SOURCES_TABLE,
                POS_SOURCES_TABLE.c.id == POS_RECEIPTS_TABLE.c.source_id,
            )
            .where(*conditions, POS_SOURCES_TABLE.c.kind == "doka")
            .order_by(
                POS_RECEIPTS_TABLE.c.occurred_at.desc(),
                POS_RECEIPTS_TABLE.c.created_at.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        rows = (await self._session.execute(stmt)).mappings().all()

        total = await self._session.scalar(
            select(func.count())
            .select_from(POS_RECEIPTS_TABLE)
            .join(
                POS_SOURCES_TABLE,
                POS_SOURCES_TABLE.c.id == POS_RECEIPTS_TABLE.c.source_id,
            )
            .where(*conditions, POS_SOURCES_TABLE.c.kind == "doka")
        )

        return [self._to_list_item(row) for row in rows], int(total or 0)

    async def get(self, receipt_id: UUID) -> PosReceiptDetail | None:
        row = (
            (
                await self._session.execute(
                    select(
                        POS_RECEIPTS_TABLE,
                        POS_SOURCES_TABLE.c.name.label("source_name"),
                        self._line_count().label("line_count"),
                        self._unmapped_count().label("unmapped_count"),
                    )
                    .join(
                        POS_SOURCES_TABLE,
                        POS_SOURCES_TABLE.c.id == POS_RECEIPTS_TABLE.c.source_id,
                    )
                    .where(
                        POS_RECEIPTS_TABLE.c.id == receipt_id,
                        POS_SOURCES_TABLE.c.kind == "doka",
                    )
                )
            )
            .mappings()
            .one_or_none()
        )

        if row is None:
            return None

        line_rows = (
            (
                await self._session.execute(
                    select(POS_RECEIPT_LINES_TABLE)
                    .where(POS_RECEIPT_LINES_TABLE.c.receipt_id == receipt_id)
                    .order_by(POS_RECEIPT_LINES_TABLE.c.line_number.asc())
                )
            )
            .mappings()
            .all()
        )

        item = self._to_list_item(row)

        return PosReceiptDetail(
            **asdict(item),
            subdivision_code=row["subdivision_code"],
            cashier=row["cashier"],
            shift=row["shift"],
            number=row["number"],
            fd_number=row["fd_number"],
            fp_number=row["fp_number"],
            fn_number=row["fn_number"],
            raw=row["raw"],
            lines=tuple(self._to_line_item(line) for line in line_rows),
        )

    async def stats_by_source(
        self, source_ids: frozenset[UUID]
    ) -> dict[UUID, PosSourceReceiptStats]:
        if not source_ids:
            return {}

        stmt = (
            select(
                POS_RECEIPTS_TABLE.c.source_id,
                POS_RECEIPTS_TABLE.c.status,
                func.count().label("count"),
                func.max(POS_RECEIPTS_TABLE.c.created_at).label("last_receipt_at"),
            )
            .where(POS_RECEIPTS_TABLE.c.source_id.in_(source_ids))
            .group_by(
                POS_RECEIPTS_TABLE.c.source_id,
                POS_RECEIPTS_TABLE.c.status,
            )
        )
        rows = (await self._session.execute(stmt)).mappings().all()

        accumulated: dict[UUID, dict] = {}
        for row in rows:
            source_id = row["source_id"]
            data = accumulated.setdefault(
                source_id,
                {
                    "total": 0,
                    "new": 0,
                    "needs_mapping": 0,
                    "ready": 0,
                    "needs_stock": 0,
                    "posted": 0,
                    "failed": 0,
                    "ignored": 0,
                    "last_receipt_at": None,
                },
            )
            count = int(row["count"] or 0)
            data["total"] += count
            status = row["status"]
            if status in data and status not in ("total", "last_receipt_at"):
                data[status] += count
            last_receipt_at = row["last_receipt_at"]
            if last_receipt_at is not None and (
                data["last_receipt_at"] is None
                or last_receipt_at > data["last_receipt_at"]
            ):
                data["last_receipt_at"] = last_receipt_at

        return {
            source_id: PosSourceReceiptStats(source_id=source_id, **data)
            for source_id, data in accumulated.items()
        }

    async def list_manual_sales(
        self, org_unit_id: UUID, *, limit: int = 20
    ) -> list[PosManualSaleItem]:
        rows = (
            (
                await self._session.execute(
                    select(
                        POS_RECEIPTS_TABLE.c.id,
                        POS_RECEIPTS_TABLE.c.occurred_at,
                        POS_RECEIPTS_TABLE.c.total_kopecks,
                        POS_RECEIPTS_TABLE.c.status,
                        POS_RECEIPTS_TABLE.c.cashier,
                    )
                    .join(
                        POS_SOURCES_TABLE,
                        POS_SOURCES_TABLE.c.id == POS_RECEIPTS_TABLE.c.source_id,
                    )
                    .where(
                        POS_SOURCES_TABLE.c.kind == "manual",
                        POS_RECEIPTS_TABLE.c.org_unit_id == org_unit_id,
                    )
                    .order_by(
                        POS_RECEIPTS_TABLE.c.occurred_at.desc(),
                        POS_RECEIPTS_TABLE.c.created_at.desc(),
                    )
                    .limit(limit)
                )
            )
            .mappings()
            .all()
        )
        if not rows:
            return []

        receipt_ids = [row["id"] for row in rows]
        line_rows = (
            (
                await self._session.execute(
                    select(POS_RECEIPT_LINES_TABLE)
                    .where(POS_RECEIPT_LINES_TABLE.c.receipt_id.in_(receipt_ids))
                    .order_by(
                        POS_RECEIPT_LINES_TABLE.c.receipt_id.asc(),
                        POS_RECEIPT_LINES_TABLE.c.line_number.asc(),
                    )
                )
            )
            .mappings()
            .all()
        )
        lines_by_receipt: dict[UUID, list[PosManualSaleLineItem]] = {}
        for line in line_rows:
            if line["nomenclature_id"] is None:
                continue
            lines_by_receipt.setdefault(line["receipt_id"], []).append(
                PosManualSaleLineItem(
                    nomenclature_id=line["nomenclature_id"],
                    nomenclature_name=line["product_name"],
                    quantity=line["quantity"],
                    price_kopecks=line["price_kopecks"],
                    amount_kopecks=line["amount_kopecks"],
                )
            )

        return [
            PosManualSaleItem(
                id=row["id"],
                occurred_at=row["occurred_at"],
                total_kopecks=row["total_kopecks"],
                status=row["status"],
                cashier=row["cashier"],
                lines=tuple(lines_by_receipt.get(row["id"], [])),
            )
            for row in rows
        ]

    def _line_count(self):
        return (
            select(func.count())
            .select_from(POS_RECEIPT_LINES_TABLE)
            .where(POS_RECEIPT_LINES_TABLE.c.receipt_id == POS_RECEIPTS_TABLE.c.id)
            .scalar_subquery()
        )

    def _unmapped_count(self):
        return (
            select(func.count())
            .select_from(POS_RECEIPT_LINES_TABLE)
            .where(
                POS_RECEIPT_LINES_TABLE.c.receipt_id == POS_RECEIPTS_TABLE.c.id,
                POS_RECEIPT_LINES_TABLE.c.mapping_status == "unmapped",
            )
            .scalar_subquery()
        )

    @staticmethod
    def _conditions(
        *,
        source_id: UUID | None,
        status: str | None,
        date_from: datetime | None,
        date_to: datetime | None,
        org_unit_ids: frozenset[UUID] | None,
    ) -> list:
        conditions = []

        if source_id is not None:
            conditions.append(POS_RECEIPTS_TABLE.c.source_id == source_id)
        if status is not None:
            conditions.append(POS_RECEIPTS_TABLE.c.status == status)
        if date_from is not None:
            conditions.append(POS_RECEIPTS_TABLE.c.occurred_at >= date_from)
        if date_to is not None:
            conditions.append(POS_RECEIPTS_TABLE.c.occurred_at <= date_to)
        if org_unit_ids is not None:
            conditions.append(POS_RECEIPTS_TABLE.c.org_unit_id.in_(org_unit_ids))

        return conditions

    @staticmethod
    def _to_list_item(row) -> PosReceiptListItem:
        return PosReceiptListItem(
            id=row["id"],
            source_id=row["source_id"],
            source_name=row["source_name"],
            external_guid=row["external_guid"],
            occurred_at=row["occurred_at"],
            kind=row["kind"],
            payment_kind=row["payment_kind"],
            total_kopecks=row["total_kopecks"],
            subdivision_name=row["subdivision_name"],
            status=row["status"],
            error=row["error"],
            line_count=row["line_count"],
            unmapped_count=row["unmapped_count"],
            posted_at=row["posted_at"],
            org_unit_id=row["org_unit_id"],
        )

    @staticmethod
    def _to_line_item(row) -> PosReceiptLineItem:
        return PosReceiptLineItem(
            id=row["id"],
            line_number=row["line_number"],
            external_guid=row["external_guid"],
            product_guid=row["product_guid"],
            product_name=row["product_name"],
            unit=row["unit"],
            quantity=row["quantity"],
            unit_factor=row["unit_factor"],
            price_kopecks=row["price_kopecks"],
            amount_kopecks=row["amount_kopecks"],
            discount_kopecks=row["discount_kopecks"],
            barcode=row["barcode"],
            mark_code=row["mark_code"],
            nomenclature_id=row["nomenclature_id"],
            mapping_status=row["mapping_status"],
            mapping_error=row["mapping_error"],
        )
