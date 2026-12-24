from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from myasnaya_derevnya.modules.pos.application.dto import (
    PosManualSaleItem,
    PosReceiptDetail,
    PosReceiptListItem,
    PosSourceReceiptStats,
)


class PosReceiptReader(ABC):
    @abstractmethod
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
        raise NotImplementedError

    @abstractmethod
    async def get(self, receipt_id: UUID) -> PosReceiptDetail | None:
        raise NotImplementedError

    @abstractmethod
    async def stats_by_source(
        self, source_ids: frozenset[UUID]
    ) -> dict[UUID, PosSourceReceiptStats]:
        raise NotImplementedError

    @abstractmethod
    async def list_manual_sales(
        self, org_unit_id: UUID, *, limit: int = 20
    ) -> list[PosManualSaleItem]:
        raise NotImplementedError
