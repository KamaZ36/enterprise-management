from abc import ABC, abstractmethod
from collections.abc import Iterable
from uuid import UUID

from myasnaya_derevnya.modules.pos.application.dto import PosUnmappedProductItem


class PosProductMapReader(ABC):
    @abstractmethod
    async def unmapped_products(
        self, source_id: UUID, *, limit: int = 200
    ) -> list[PosUnmappedProductItem]:
        """Товары DoKa из чеков источника без действующего сопоставления."""
        raise NotImplementedError

    @abstractmethod
    async def product_names(
        self, source_id: UUID, product_guids: Iterable[str]
    ) -> dict[str, str]:
        """Названия товаров DoKa из чеков источника по их GUID."""
        raise NotImplementedError
