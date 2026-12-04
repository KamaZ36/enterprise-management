from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from myasnaya_derevnya.modules.inventory.application.services.cost_split import (
    split_kopecks,
)
from myasnaya_derevnya.modules.inventory.application.services.lot_resolver import (
    LotResolver,
)
from myasnaya_derevnya.modules.inventory.application.services.posting_preconditions import (
    PostingPreconditions,
)
from myasnaya_derevnya.modules.inventory.application.services.stock_ledger import (
    StockLedger,
    StockPostingHandle,
)
from myasnaya_derevnya.modules.inventory.domain.entities.stock_movement import (
    MovementType,
)
from myasnaya_derevnya.modules.inventory.domain.errors import EmptyDocumentError
from myasnaya_derevnya.modules.inventory.domain.value_objects.document_type import (
    DocumentType,
)
from myasnaya_derevnya.modules.inventory.domain.value_objects.money import Money


@dataclass(frozen=True, slots=True)
class ProductionIssueCommand:
    nomenclature_id: UUID
    quantity: Decimal
    lot_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class ProductionReceiptCommand:
    nomenclature_id: UUID
    quantity: Decimal
    share: Decimal
    lot_code: str | None = None
    produced_at: date | None = None
    expires_at: date | None = None
    vetis_vsd_number: str | None = None
    vetis_vsd_guid: UUID | None = None
    vetis_batch_id: str | None = None


@dataclass(frozen=True, slots=True)
class ProductionMaterialCommand:
    """Материал без склада: стоимость берём из цены, остатки не трогаем."""

    nomenclature_id: UUID
    quantity: Decimal
    unit_cost_kopecks: int


@dataclass(frozen=True, slots=True)
class PostProductionCommand:
    document_id: UUID
    org_unit_id: UUID
    occurred_at: datetime
    issues: tuple[ProductionIssueCommand, ...]
    receipts: tuple[ProductionReceiptCommand, ...]
    materials: tuple[ProductionMaterialCommand, ...] = ()
    posted_by: UUID | None = None


@dataclass(frozen=True, slots=True)
class PostedProductionReceipt:
    nomenclature_id: UUID
    quantity: Decimal
    cost_kopecks: int
    lot_id: UUID | None


@dataclass(frozen=True, slots=True)
class PostedProduction:
    issued_cost_kopecks: int
    receipts: tuple[PostedProductionReceipt, ...]


class PostProductionInteractor:
    def __init__(
        self,
        preconditions: PostingPreconditions,
        lot_resolver: LotResolver,
        ledger: StockLedger,
    ) -> None:
        self._preconditions = preconditions
        self._lot_resolver = lot_resolver
        self._ledger = ledger

    async def __call__(self, command: PostProductionCommand) -> PostedProduction:
        if not command.issues or not command.receipts:
            raise EmptyDocumentError(command.document_id)

        org_unit_id = command.org_unit_id

        await self._preconditions.ensure_ready(
            org_unit_id=org_unit_id,
            nomenclature_ids=[
                *(issue.nomenclature_id for issue in command.issues),
                *(
                    material.nomenclature_id
                    for material in command.materials
                ),
                *(receipt.nomenclature_id for receipt in command.receipts),
            ],
        )

        receipt_lots = [
            await self._lot_resolver.find_or_create(
                nomenclature_id=receipt.nomenclature_id,
                lot_code=receipt.lot_code,
                produced_at=receipt.produced_at,
                expires_at=receipt.expires_at,
                origin_org_unit_id=org_unit_id,
                vetis_vsd_number=receipt.vetis_vsd_number,
                vetis_vsd_guid=receipt.vetis_vsd_guid,
                vetis_batch_id=receipt.vetis_batch_id,
                vetis_entered_by=command.posted_by,
                refresh_expiry=True,
            )
            for receipt in command.receipts
        ]

        async with self._ledger.posting(
            document_type=DocumentType.PRODUCTION,
            document_id=command.document_id,
            org_unit_id=org_unit_id,
            occurred_at=command.occurred_at,
            posted_by=command.posted_by,
        ) as posting:
            await posting.lock(
                balance_keys=[
                    *(
                        (org_unit_id, issue.nomenclature_id)
                        for issue in command.issues
                    ),
                    *(
                        (org_unit_id, receipt.nomenclature_id)
                        for receipt in command.receipts
                    ),
                ],
                lot_keys=[
                    (org_unit_id, receipt.nomenclature_id, lot_id)
                    for receipt, lot_id in zip(
                        command.receipts, receipt_lots, strict=True
                    )
                    if lot_id is not None
                ],
            )

            issued = Money.zero()
            for issue in command.issues:
                slices = await self._issue_slices(posting, org_unit_id, issue)
                for lot_id, quantity in slices:
                    issued = issued + await posting.issue(
                        org_unit_id=org_unit_id,
                        nomenclature_id=issue.nomenclature_id,
                        quantity=quantity,
                        movement_type=MovementType.PRODUCTION_OUT,
                        lot_id=lot_id,
                    )

            material_cost = sum(
                (material.quantity * material.unit_cost_kopecks).quantize(
                    Decimal(1), rounding=ROUND_HALF_UP
                )
                for material in command.materials
            )
            if material_cost:
                issued = issued + Money(kopecks=int(material_cost))

            costs = split_kopecks(
                issued.kopecks, [receipt.share for receipt in command.receipts]
            )

            posted: list[PostedProductionReceipt] = []
            for receipt, lot_id, cost in zip(
                command.receipts, receipt_lots, costs, strict=True
            ):
                await posting.receive(
                    org_unit_id=org_unit_id,
                    nomenclature_id=receipt.nomenclature_id,
                    quantity=receipt.quantity,
                    cost=Money(kopecks=cost),
                    movement_type=MovementType.PRODUCTION_IN,
                    lot_id=lot_id,
                )
                posted.append(
                    PostedProductionReceipt(
                        nomenclature_id=receipt.nomenclature_id,
                        quantity=receipt.quantity,
                        cost_kopecks=cost,
                        lot_id=lot_id,
                    )
                )

        return PostedProduction(
            issued_cost_kopecks=issued.kopecks,
            receipts=tuple(posted),
        )

    async def _issue_slices(
        self,
        posting: StockPostingHandle,
        org_unit_id: UUID,
        issue: ProductionIssueCommand,
    ) -> list[tuple[UUID | None, Decimal]]:
        if issue.lot_id is not None:
            await self._lot_resolver.ensure_matches(
                nomenclature_id=issue.nomenclature_id,
                lot_id=issue.lot_id,
            )
            await posting.lock(
                lot_keys=[(org_unit_id, issue.nomenclature_id, issue.lot_id)]
            )
            return [(issue.lot_id, issue.quantity)]

        return await posting.allocate(
            org_unit_id=org_unit_id,
            nomenclature_id=issue.nomenclature_id,
            quantity=issue.quantity,
        )
