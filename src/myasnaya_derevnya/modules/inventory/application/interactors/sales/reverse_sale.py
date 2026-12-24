from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from myasnaya_derevnya.modules.inventory.application.services.stock_ledger import (
    StockLedger,
)
from myasnaya_derevnya.modules.inventory.domain.entities.stock_movement import (
    MovementType,
)
from myasnaya_derevnya.modules.inventory.domain.errors import (
    DocumentAlreadyPostedError,
    DocumentNotPostedError,
    EmptyDocumentError,
)
from myasnaya_derevnya.modules.inventory.domain.value_objects.document_type import (
    DocumentType,
)
from myasnaya_derevnya.modules.inventory.domain.value_objects.money import Money
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_movement.base import (
    StockMovementRepository,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_posting.base import (
    StockPostingRepository,
)


@dataclass(frozen=True, slots=True)
class ReverseSaleCommand:
    document_id: UUID
    occurred_at: datetime
    posted_by: UUID | None = None


class ReverseSaleInteractor:
    """Возвращает товар на склад при отмене проведённой продажи.

    Не удаляет исходные движения (после продажи могли быть другие списания),
    а создаёт обратное проведение с точными партиями и себестоимостью.
    """

    def __init__(
        self,
        posting_repository: StockPostingRepository,
        movement_repository: StockMovementRepository,
        ledger: StockLedger,
    ) -> None:
        self._posting_repository = posting_repository
        self._movement_repository = movement_repository
        self._ledger = ledger

    async def __call__(self, command: ReverseSaleCommand) -> None:
        sale_posting = await self._posting_repository.get_by_document(
            document_type=DocumentType.SALE.value,
            document_id=command.document_id,
        )
        if sale_posting is None:
            raise DocumentNotPostedError(command.document_id)

        if (
            await self._posting_repository.get_by_document(
                document_type=DocumentType.SALE_REVERSAL.value,
                document_id=command.document_id,
            )
            is not None
        ):
            raise DocumentAlreadyPostedError(command.document_id)

        movements = await self._movement_repository.list_by_posting(sale_posting.id)
        sale_movements = [
            movement
            for movement in movements
            if movement.movement_type is MovementType.SALE
            and movement.quantity < 0
        ]
        if not sale_movements:
            raise EmptyDocumentError(command.document_id)

        balance_keys = [
            (movement.org_unit_id, movement.nomenclature_id)
            for movement in sale_movements
        ]
        lot_keys = [
            (movement.org_unit_id, movement.nomenclature_id, movement.lot_id)
            for movement in sale_movements
            if movement.lot_id is not None
        ]

        async with self._ledger.posting(
            document_type=DocumentType.SALE_REVERSAL.value,
            document_id=command.document_id,
            org_unit_id=sale_posting.org_unit_id,
            occurred_at=command.occurred_at,
            posted_by=command.posted_by,
        ) as posting:
            await posting.lock(balance_keys=balance_keys, lot_keys=lot_keys)

            for movement in sale_movements:
                await posting.receive(
                    org_unit_id=movement.org_unit_id,
                    nomenclature_id=movement.nomenclature_id,
                    quantity=-movement.quantity,
                    cost=Money(kopecks=-movement.total_cost.kopecks),
                    movement_type=MovementType.SALE_RETURN,
                    lot_id=movement.lot_id,
                )
