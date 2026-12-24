from abc import ABC, abstractmethod
from uuid import UUID

from myasnaya_derevnya.modules.inventory.application.dto import KnownCostCandidate


class KnownCostReader(ABC):
    @abstractmethod
    async def candidates(self, nomenclature_id: UUID) -> list[KnownCostCandidate]:
        """Известные ненулевые себестоимости товара, от более приоритетных."""
        raise NotImplementedError
