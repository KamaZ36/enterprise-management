from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse

from myasnaya_derevnya.core.dependencies import container
from myasnaya_derevnya.modules.inventory.application.interactors.balances.get import (
    GetBalanceInteractor,
    GetBalanceQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.balances.list import (
    ListBalancesInteractor,
    ListBalancesQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.create import (
    CreateInventoryCountCommand,
    CreateInventoryCountInteractor,
    InventoryCountLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.delete import (
    DeleteInventoryCountCommand,
    DeleteInventoryCountInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.get import (
    GetInventoryCountInteractor,
    GetInventoryCountQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.list import (
    ListInventoryCountsInteractor,
    ListInventoryCountsQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.post import (
    PostInventoryCountCommand,
    PostInventoryCountInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.unpost import (
    UnpostInventoryCountCommand,
    UnpostInventoryCountInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.inventory_counts.update import (
    UpdateInventoryCountCommand,
    UpdateInventoryCountInteractor,
    UpdateInventoryCountLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.locations.list import (
    ListLocationsInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.lots.list import (
    ListLotBalancesInteractor,
    ListLotBalancesQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.movements.list import (
    ListMovementsInteractor,
    ListMovementsQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.create import (
    CreateOpeningBalanceCommand,
    CreateOpeningBalanceInteractor,
    OpeningBalanceLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.delete import (
    DeleteOpeningBalanceCommand,
    DeleteOpeningBalanceInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.get import (
    GetOpeningBalanceInteractor,
    GetOpeningBalanceQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.list import (
    ListOpeningBalancesInteractor,
    ListOpeningBalancesQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.post import (
    PostOpeningBalanceCommand,
    PostOpeningBalanceInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.suggest_cost import (
    SuggestOpeningBalanceCostInteractor,
    SuggestOpeningBalanceCostQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.unpost import (
    UnpostOpeningBalanceCommand,
    UnpostOpeningBalanceInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.opening_balances.update import (
    UpdateOpeningBalanceCommand,
    UpdateOpeningBalanceInteractor,
    UpdateOpeningBalanceLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.create import (
    CreateReceiptCommand,
    CreateReceiptInteractor,
    ReceiptLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.delete import (
    DeleteReceiptCommand,
    DeleteReceiptInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.get import (
    GetReceiptInteractor,
    GetReceiptQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.list import (
    ListReceiptsInteractor,
    ListReceiptsQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.post import (
    PostReceiptCommand,
    PostReceiptInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.unpost import (
    UnpostReceiptCommand,
    UnpostReceiptInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.update import (
    UpdateReceiptCommand,
    UpdateReceiptInteractor,
    UpdateReceiptLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.create import (
    CreateShipmentCommand,
    CreateShipmentInteractor,
    ShipmentLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.delete import (
    DeleteShipmentCommand,
    DeleteShipmentInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.get import (
    GetShipmentInteractor,
    GetShipmentQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.list import (
    ListShipmentsInteractor,
    ListShipmentsQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.post import (
    PostShipmentCommand,
    PostShipmentInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.unpost import (
    UnpostShipmentCommand,
    UnpostShipmentInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.shipments.update import (
    UpdateShipmentCommand,
    UpdateShipmentInteractor,
    UpdateShipmentLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.create import (
    CreateTransferCommand,
    CreateTransferInteractor,
    TransferLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.delete import (
    DeleteTransferCommand,
    DeleteTransferInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.get import (
    GetTransferInteractor,
    GetTransferQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.list import (
    ListTransfersInteractor,
    ListTransfersQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.post import (
    PostTransferCommand,
    PostTransferInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.unpost import (
    UnpostTransferCommand,
    UnpostTransferInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.transfers.update import (
    UpdateTransferCommand,
    UpdateTransferInteractor,
    UpdateTransferLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.create import (
    CreateWriteOffCommand,
    CreateWriteOffInteractor,
    WriteOffLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.delete import (
    DeleteWriteOffCommand,
    DeleteWriteOffInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.get import (
    GetWriteOffInteractor,
    GetWriteOffQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.list import (
    ListWriteOffsInteractor,
    ListWriteOffsQuery,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.post import (
    PostWriteOffCommand,
    PostWriteOffInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.unpost import (
    UnpostWriteOffCommand,
    UnpostWriteOffInteractor,
)
from myasnaya_derevnya.modules.inventory.application.interactors.write_offs.update import (
    UpdateWriteOffCommand,
    UpdateWriteOffInteractor,
    UpdateWriteOffLineCommand,
)
from myasnaya_derevnya.modules.inventory.presentation.api.v1.schemas import (
    BalanceListSchema,
    BalanceSchema,
    CreateInventoryCountSchema,
    CreateOpeningBalanceSchema,
    CreateReceiptSchema,
    CreateShipmentSchema,
    CreateTransferSchema,
    CreateWriteOffSchema,
    InventoryCountDetailSchema,
    InventoryCountLineSchema,
    InventoryCountListItemSchema,
    InventoryCountListSchema,
    LocationSchema,
    LotBalanceListSchema,
    LotBalanceSchema,
    MovementItemSchema,
    MovementListSchema,
    OpeningBalanceCostSuggestionSchema,
    OpeningBalanceDetailSchema,
    OpeningBalanceLineSchema,
    OpeningBalanceListItemSchema,
    OpeningBalanceListSchema,
    ReceiptDetailSchema,
    ReceiptLineSchema,
    ReceiptListItemSchema,
    ReceiptListSchema,
    ShipmentDetailSchema,
    ShipmentLineSchema,
    ShipmentListItemSchema,
    ShipmentListSchema,
    TransferDetailSchema,
    TransferLineSchema,
    TransferListItemSchema,
    TransferListSchema,
    UpdateInventoryCountSchema,
    UpdateOpeningBalanceSchema,
    UpdateReceiptSchema,
    UpdateShipmentSchema,
    UpdateTransferSchema,
    UpdateWriteOffSchema,
    WriteOffDetailSchema,
    WriteOffLineSchema,
    WriteOffListItemSchema,
    WriteOffListSchema,
)

router = APIRouter(prefix="/api/inventory", tags=["Склад"])


def _receipt_lines(lines: list[ReceiptLineSchema]) -> list[ReceiptLineCommand]:
    return [
        ReceiptLineCommand(
            nomenclature_id=line.nomenclature_id,
            quantity=line.quantity,
            unit_cost=line.unit_cost,
            lot_code=line.lot_code,
            expires_at=line.expires_at,
            vetis_vsd_number=line.vetis_vsd_number,
            vetis_vsd_guid=line.vetis_vsd_guid,
            vetis_batch_id=line.vetis_batch_id,
            vetis_product_item_guid=line.vetis_product_item_guid,
        )
        for line in lines
    ]


def _write_off_lines(lines: list[WriteOffLineSchema]) -> list[WriteOffLineCommand]:
    return [
        WriteOffLineCommand(
            nomenclature_id=line.nomenclature_id,
            quantity=line.quantity,
            lot_code=line.lot_code,
        )
        for line in lines
    ]


def _shipment_lines(lines: list[ShipmentLineSchema]) -> list[ShipmentLineCommand]:
    return [
        ShipmentLineCommand(
            nomenclature_id=line.nomenclature_id,
            quantity=line.quantity,
            lot_code=line.lot_code,
        )
        for line in lines
    ]


def _update_shipment_lines(
    lines: list[ShipmentLineSchema],
) -> list[UpdateShipmentLineCommand]:
    return [
        UpdateShipmentLineCommand(
            nomenclature_id=line.nomenclature_id,
            quantity=line.quantity,
            lot_code=line.lot_code,
        )
        for line in lines
    ]


def _update_receipt_lines(
    lines: list[ReceiptLineSchema],
) -> list[UpdateReceiptLineCommand]:
    return [
        UpdateReceiptLineCommand(
            nomenclature_id=line.nomenclature_id,
            quantity=line.quantity,
            unit_cost=line.unit_cost,
            lot_code=line.lot_code,
            expires_at=line.expires_at,
            vetis_vsd_number=line.vetis_vsd_number,
            vetis_vsd_guid=line.vetis_vsd_guid,
            vetis_batch_id=line.vetis_batch_id,
            vetis_product_item_guid=line.vetis_product_item_guid,
        )
        for line in lines
    ]


def _update_write_off_lines(
    lines: list[WriteOffLineSchema],
) -> list[UpdateWriteOffLineCommand]:
    return [
        UpdateWriteOffLineCommand(
            nomenclature_id=line.nomenclature_id,
            quantity=line.quantity,
            lot_code=line.lot_code,
        )
        for line in lines
    ]


def _opening_balance_lines(
    lines: list[OpeningBalanceLineSchema],
) -> list[OpeningBalanceLineCommand]:
    return [
        OpeningBalanceLineCommand(
            nomenclature_id=line.nomenclature_id,
            quantity=line.quantity,
            unit_cost=line.unit_cost,
            lot_code=line.lot_code,
            expires_at=line.expires_at,
        )
        for line in lines
    ]


def _update_opening_balance_lines(
    lines: list[OpeningBalanceLineSchema],
) -> list[UpdateOpeningBalanceLineCommand]:
    return [
        UpdateOpeningBalanceLineCommand(
            nomenclature_id=line.nomenclature_id,
            quantity=line.quantity,
            unit_cost=line.unit_cost,
            lot_code=line.lot_code,
            expires_at=line.expires_at,
        )
        for line in lines
    ]


@router.get(
    "/locations",
    response_model=list[LocationSchema],
    description="Список складских локаций (подразделений)",
)
async def list_locations(request: Request) -> list[LocationSchema]:
    async with container(context={Request: request}) as context:
        interactor = await context.get(ListLocationsInteractor)
        locations = await interactor()

    return [LocationSchema.from_dto(location) for location in locations]


@router.post("/receipts", description="Создать поступление (черновик)", status_code=201)
async def create_receipt(request: Request, data: CreateReceiptSchema) -> JSONResponse:
    command = CreateReceiptCommand(
        org_unit_id=data.org_unit_id,
        occurred_at=data.occurred_at,
        lines=_receipt_lines(data.lines),
        supplier_name=data.supplier_name,
        supplier_document_number=data.supplier_document_number,
        edo_document_id=data.edo_document_id,
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(CreateReceiptInteractor)
        receipt_id = await interactor(command)

    return JSONResponse(status_code=201, content={"receipt_id": str(receipt_id)})


@router.post("/receipts/{receipt_id}/post", description="Провести поступление")
async def post_receipt(request: Request, receipt_id: UUID) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(PostReceiptInteractor)
        await interactor(PostReceiptCommand(receipt_id=receipt_id))

    return JSONResponse(content={"message": "ok"})


@router.post(
    "/receipts/{receipt_id}/unpost",
    description="Отменить проведение поступления",
)
async def unpost_receipt(request: Request, receipt_id: UUID) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(UnpostReceiptInteractor)
        await interactor(UnpostReceiptCommand(receipt_id=receipt_id))

    return JSONResponse(content={"message": "ok"})


@router.post("/write-offs", description="Создать списание (черновик)", status_code=201)
async def create_write_off(
    request: Request, data: CreateWriteOffSchema
) -> JSONResponse:
    command = CreateWriteOffCommand(
        org_unit_id=data.org_unit_id,
        occurred_at=data.occurred_at,
        lines=_write_off_lines(data.lines),
        reason=data.reason,
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(CreateWriteOffInteractor)
        write_off_id = await interactor(command)

    return JSONResponse(status_code=201, content={"write_off_id": str(write_off_id)})


@router.post("/write-offs/{write_off_id}/post", description="Провести списание")
async def post_write_off(request: Request, write_off_id: UUID) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(PostWriteOffInteractor)
        await interactor(PostWriteOffCommand(write_off_id=write_off_id))

    return JSONResponse(content={"message": "ok"})


@router.post(
    "/write-offs/{write_off_id}/unpost",
    description="Отменить проведение списания",
)
async def unpost_write_off(
    request: Request, write_off_id: UUID
) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(UnpostWriteOffInteractor)
        await interactor(UnpostWriteOffCommand(write_off_id=write_off_id))

    return JSONResponse(content={"message": "ok"})


@router.patch("/receipts/{receipt_id}", description="Изменить черновик поступления")
async def update_receipt(
    request: Request, receipt_id: UUID, data: UpdateReceiptSchema
) -> JSONResponse:
    command = UpdateReceiptCommand(
        receipt_id=receipt_id,
        occurred_at=data.occurred_at,
        lines=_update_receipt_lines(data.lines),
        supplier_name=data.supplier_name,
        supplier_document_number=data.supplier_document_number,
        edo_document_id=data.edo_document_id,
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(UpdateReceiptInteractor)
        await interactor(command)

    return JSONResponse(content={"message": "ok"})


@router.patch("/write-offs/{write_off_id}", description="Изменить черновик списания")
async def update_write_off(
    request: Request, write_off_id: UUID, data: UpdateWriteOffSchema
) -> JSONResponse:
    command = UpdateWriteOffCommand(
        write_off_id=write_off_id,
        occurred_at=data.occurred_at,
        lines=_update_write_off_lines(data.lines),
        reason=data.reason,
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(UpdateWriteOffInteractor)
        await interactor(command)

    return JSONResponse(content={"message": "ok"})


@router.delete("/receipts/{receipt_id}", description="Удалить черновик поступления")
async def delete_receipt(request: Request, receipt_id: UUID) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(DeleteReceiptInteractor)
        await interactor(DeleteReceiptCommand(receipt_id=receipt_id))

    return JSONResponse(content={"message": "ok"})


@router.delete("/write-offs/{write_off_id}", description="Удалить черновик списания")
async def delete_write_off(request: Request, write_off_id: UUID) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(DeleteWriteOffInteractor)
        await interactor(DeleteWriteOffCommand(write_off_id=write_off_id))

    return JSONResponse(content={"message": "ok"})


@router.post(
    "/shipments",
    description="Создать отгрузку получателю (черновик)",
    status_code=201,
)
async def create_shipment(
    request: Request, data: CreateShipmentSchema
) -> JSONResponse:
    command = CreateShipmentCommand(
        org_unit_id=data.org_unit_id,
        occurred_at=data.occurred_at,
        recipient=data.recipient,
        lines=_shipment_lines(data.lines),
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(CreateShipmentInteractor)
        shipment_id = await interactor(command)

    return JSONResponse(status_code=201, content={"shipment_id": str(shipment_id)})


@router.post("/shipments/{shipment_id}/post", description="Провести отгрузку")
async def post_shipment(request: Request, shipment_id: UUID) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(PostShipmentInteractor)
        await interactor(PostShipmentCommand(shipment_id=shipment_id))

    return JSONResponse(content={"message": "ok"})


@router.post(
    "/shipments/{shipment_id}/unpost",
    description="Отменить проведение отгрузки",
)
async def unpost_shipment(request: Request, shipment_id: UUID) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(UnpostShipmentInteractor)
        await interactor(UnpostShipmentCommand(shipment_id=shipment_id))

    return JSONResponse(content={"message": "ok"})


@router.patch("/shipments/{shipment_id}", description="Изменить черновик отгрузки")
async def update_shipment(
    request: Request, shipment_id: UUID, data: UpdateShipmentSchema
) -> JSONResponse:
    command = UpdateShipmentCommand(
        shipment_id=shipment_id,
        occurred_at=data.occurred_at,
        recipient=data.recipient,
        lines=_update_shipment_lines(data.lines),
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(UpdateShipmentInteractor)
        await interactor(command)

    return JSONResponse(content={"message": "ok"})


@router.delete("/shipments/{shipment_id}", description="Удалить черновик отгрузки")
async def delete_shipment(request: Request, shipment_id: UUID) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(DeleteShipmentInteractor)
        await interactor(DeleteShipmentCommand(shipment_id=shipment_id))

    return JSONResponse(content={"message": "ok"})


@router.post(
    "/opening-balances",
    description="Создать ввод начальных остатков (черновик)",
    status_code=201,
)
async def create_opening_balance(
    request: Request, data: CreateOpeningBalanceSchema
) -> JSONResponse:
    command = CreateOpeningBalanceCommand(
        org_unit_id=data.org_unit_id,
        occurred_at=data.occurred_at,
        lines=_opening_balance_lines(data.lines),
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(CreateOpeningBalanceInteractor)
        opening_balance_id = await interactor(command)

    return JSONResponse(
        status_code=201, content={"opening_balance_id": str(opening_balance_id)}
    )


@router.post(
    "/opening-balances/{opening_balance_id}/post",
    description="Провести ввод начальных остатков",
)
async def post_opening_balance(
    request: Request, opening_balance_id: UUID
) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(PostOpeningBalanceInteractor)
        await interactor(
            PostOpeningBalanceCommand(opening_balance_id=opening_balance_id)
        )

    return JSONResponse(content={"message": "ok"})


@router.post(
    "/opening-balances/{opening_balance_id}/unpost",
    description="Отменить проведение ввода начальных остатков",
)
async def unpost_opening_balance(
    request: Request, opening_balance_id: UUID
) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(UnpostOpeningBalanceInteractor)
        await interactor(
            UnpostOpeningBalanceCommand(
                opening_balance_id=opening_balance_id
            )
        )

    return JSONResponse(content={"message": "ok"})


@router.patch(
    "/opening-balances/{opening_balance_id}",
    description="Изменить черновик ввода начальных остатков",
)
async def update_opening_balance(
    request: Request, opening_balance_id: UUID, data: UpdateOpeningBalanceSchema
) -> JSONResponse:
    command = UpdateOpeningBalanceCommand(
        opening_balance_id=opening_balance_id,
        occurred_at=data.occurred_at,
        lines=_update_opening_balance_lines(data.lines),
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(UpdateOpeningBalanceInteractor)
        await interactor(command)

    return JSONResponse(content={"message": "ok"})


@router.delete(
    "/opening-balances/{opening_balance_id}",
    description="Удалить черновик ввода начальных остатков",
)
async def delete_opening_balance(
    request: Request, opening_balance_id: UUID
) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(DeleteOpeningBalanceInteractor)
        await interactor(
            DeleteOpeningBalanceCommand(opening_balance_id=opening_balance_id)
        )

    return JSONResponse(content={"message": "ok"})


@router.get(
    "/cost-suggestions/opening-balance",
    response_model=OpeningBalanceCostSuggestionSchema,
    description="Подсказать себестоимость для ввода начальных остатков",
)
async def suggest_opening_balance_cost(
    request: Request,
    org_unit_id: UUID,
    nomenclature_id: UUID,
) -> OpeningBalanceCostSuggestionSchema:
    query = SuggestOpeningBalanceCostQuery(
        org_unit_id=org_unit_id,
        nomenclature_id=nomenclature_id,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(SuggestOpeningBalanceCostInteractor)
        suggestion = await interactor(query)

    return OpeningBalanceCostSuggestionSchema.from_dto(suggestion)


@router.get(
    "/opening-balances",
    response_model=OpeningBalanceListSchema,
    description="Журнал ввода начальных остатков",
)
async def list_opening_balances(
    request: Request,
    org_unit_id: UUID | None = None,
    limit: int = 20,
    offset: int = 0,
    search: str | None = None,
) -> OpeningBalanceListSchema:
    query = ListOpeningBalancesQuery(
        org_unit_id=org_unit_id, limit=limit, offset=offset, search=search
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(ListOpeningBalancesInteractor)
        page = await interactor(query)

    return OpeningBalanceListSchema(
        items=[OpeningBalanceListItemSchema.from_dto(item) for item in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/opening-balances/{opening_balance_id}",
    response_model=OpeningBalanceDetailSchema,
    description="Карточка ввода начальных остатков",
)
async def get_opening_balance(
    request: Request, opening_balance_id: UUID
) -> OpeningBalanceDetailSchema:
    async with container(context={Request: request}) as context:
        interactor = await context.get(GetOpeningBalanceInteractor)
        detail = await interactor(
            GetOpeningBalanceQuery(opening_balance_id=opening_balance_id)
        )

    return OpeningBalanceDetailSchema.from_dto(detail)


@router.get(
    "/locations/{org_unit_id}/balances",
    response_model=BalanceListSchema,
    description="Остатки локации",
)
async def list_balances(
    request: Request,
    org_unit_id: UUID,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> BalanceListSchema:
    async with container(context={Request: request}) as context:
        interactor = await context.get(ListBalancesInteractor)
        items, total = await interactor(
            ListBalancesQuery(
                org_unit_id=org_unit_id,
                search=search,
                limit=limit,
                offset=offset,
            )
        )

    return BalanceListSchema(
        items=[BalanceSchema.from_dto(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/locations/{org_unit_id}/balances/{nomenclature_id}",
    response_model=BalanceSchema,
    description="Остаток и себестоимость по номенклатуре",
)
async def get_balance(
    request: Request, org_unit_id: UUID, nomenclature_id: UUID
) -> BalanceSchema:
    query = GetBalanceQuery(org_unit_id=org_unit_id, nomenclature_id=nomenclature_id)

    async with container(context={Request: request}) as context:
        interactor = await context.get(GetBalanceInteractor)
        item = await interactor(query)

    return BalanceSchema.from_dto(item)


@router.get(
    "/locations/{org_unit_id}/lots",
    response_model=LotBalanceListSchema,
    description="Остатки по партиям со сроками годности",
)
async def list_lot_balances(
    request: Request,
    org_unit_id: UUID,
    search: Annotated[str | None, Query(max_length=100)] = None,
    expiring_before: date | None = None,
    include_empty: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> LotBalanceListSchema:
    query = ListLotBalancesQuery(
        org_unit_id=org_unit_id,
        search=search,
        expiring_before=expiring_before,
        include_empty=include_empty,
        limit=limit,
        offset=offset,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(ListLotBalancesInteractor)
        items, total = await interactor(query)

    return LotBalanceListSchema(
        items=[LotBalanceSchema.from_dto(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


def _movement_types(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return ()
    return tuple(token.strip() for token in raw.split(",") if token.strip())


@router.get(
    "/movements",
    response_model=MovementListSchema,
    description="Регистр движений: приход и расход по локациям",
)
async def list_movements(
    request: Request,
    org_unit_id: UUID | None = None,
    nomenclature_id: UUID | None = None,
    movement_types: Annotated[
        str | None, Query(description="Типы движений через запятую")
    ] = None,
    occurred_from: datetime | None = None,
    occurred_to: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MovementListSchema:
    query = ListMovementsQuery(
        org_unit_id=org_unit_id,
        nomenclature_id=nomenclature_id,
        movement_types=_movement_types(movement_types),
        occurred_from=occurred_from,
        occurred_to=occurred_to,
        limit=limit,
        offset=offset,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(ListMovementsInteractor)
        page = await interactor(query)

    return MovementListSchema(
        items=[MovementItemSchema.from_dto(item) for item in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/receipts",
    response_model=ReceiptListSchema,
    description="Журнал поступлений",
)
async def list_receipts(
    request: Request,
    org_unit_id: UUID | None = None,
    limit: int = 20,
    offset: int = 0,
    search: str | None = None,
) -> ReceiptListSchema:
    query = ListReceiptsQuery(
        org_unit_id=org_unit_id, limit=limit, offset=offset, search=search
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(ListReceiptsInteractor)
        page = await interactor(query)

    return ReceiptListSchema(
        items=[ReceiptListItemSchema.from_dto(item) for item in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/receipts/{receipt_id}",
    response_model=ReceiptDetailSchema,
    description="Карточка поступления",
)
async def get_receipt(request: Request, receipt_id: UUID) -> ReceiptDetailSchema:
    async with container(context={Request: request}) as context:
        interactor = await context.get(GetReceiptInteractor)
        detail = await interactor(GetReceiptQuery(receipt_id=receipt_id))

    return ReceiptDetailSchema.from_dto(detail)


@router.get(
    "/write-offs",
    response_model=WriteOffListSchema,
    description="Журнал списаний",
)
async def list_write_offs(
    request: Request,
    org_unit_id: UUID | None = None,
    limit: int = 20,
    offset: int = 0,
    search: str | None = None,
) -> WriteOffListSchema:
    query = ListWriteOffsQuery(
        org_unit_id=org_unit_id, limit=limit, offset=offset, search=search
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(ListWriteOffsInteractor)
        page = await interactor(query)

    return WriteOffListSchema(
        items=[WriteOffListItemSchema.from_dto(item) for item in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/write-offs/{write_off_id}",
    response_model=WriteOffDetailSchema,
    description="Карточка списания",
)
async def get_write_off(request: Request, write_off_id: UUID) -> WriteOffDetailSchema:
    async with container(context={Request: request}) as context:
        interactor = await context.get(GetWriteOffInteractor)
        detail = await interactor(GetWriteOffQuery(write_off_id=write_off_id))

    return WriteOffDetailSchema.from_dto(detail)


@router.get(
    "/shipments",
    response_model=ShipmentListSchema,
    description="Журнал отгрузок",
)
async def list_shipments(
    request: Request,
    org_unit_id: UUID | None = None,
    limit: int = 20,
    offset: int = 0,
    search: str | None = None,
) -> ShipmentListSchema:
    query = ListShipmentsQuery(
        org_unit_id=org_unit_id, limit=limit, offset=offset, search=search
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(ListShipmentsInteractor)
        page = await interactor(query)

    return ShipmentListSchema(
        items=[ShipmentListItemSchema.from_dto(item) for item in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/shipments/{shipment_id}",
    response_model=ShipmentDetailSchema,
    description="Карточка отгрузки",
)
async def get_shipment(
    request: Request, shipment_id: UUID
) -> ShipmentDetailSchema:
    async with container(context={Request: request}) as context:
        interactor = await context.get(GetShipmentInteractor)
        detail = await interactor(GetShipmentQuery(shipment_id=shipment_id))

    return ShipmentDetailSchema.from_dto(detail)


def _transfer_lines(lines: list[TransferLineSchema]) -> list[TransferLineCommand]:
    return [
        TransferLineCommand(
            nomenclature_id=line.nomenclature_id,
            quantity=line.quantity,
            lot_code=line.lot_code,
        )
        for line in lines
    ]


def _update_transfer_lines(
    lines: list[TransferLineSchema],
) -> list[UpdateTransferLineCommand]:
    return [
        UpdateTransferLineCommand(
            nomenclature_id=line.nomenclature_id,
            quantity=line.quantity,
            lot_code=line.lot_code,
        )
        for line in lines
    ]


@router.post(
    "/transfers", description="Создать перемещение (черновик)", status_code=201
)
async def create_transfer(request: Request, data: CreateTransferSchema) -> JSONResponse:
    command = CreateTransferCommand(
        from_org_unit_id=data.from_org_unit_id,
        to_org_unit_id=data.to_org_unit_id,
        occurred_at=data.occurred_at,
        lines=_transfer_lines(data.lines),
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(CreateTransferInteractor)
        transfer_id = await interactor(command)

    return JSONResponse(status_code=201, content={"transfer_id": str(transfer_id)})


@router.post("/transfers/{transfer_id}/post", description="Провести перемещение")
async def post_transfer(request: Request, transfer_id: UUID) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(PostTransferInteractor)
        await interactor(PostTransferCommand(transfer_id=transfer_id))

    return JSONResponse(content={"message": "ok"})


@router.post(
    "/transfers/{transfer_id}/unpost",
    description="Отменить проведение перемещения",
)
async def unpost_transfer(request: Request, transfer_id: UUID) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(UnpostTransferInteractor)
        await interactor(UnpostTransferCommand(transfer_id=transfer_id))

    return JSONResponse(content={"message": "ok"})


@router.get(
    "/transfers",
    response_model=TransferListSchema,
    description="Журнал перемещений",
)
async def list_transfers(
    request: Request,
    org_unit_id: UUID | None = None,
    limit: int = 20,
    offset: int = 0,
    search: str | None = None,
) -> TransferListSchema:
    query = ListTransfersQuery(
        org_unit_id=org_unit_id, limit=limit, offset=offset, search=search
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(ListTransfersInteractor)
        page = await interactor(query)

    return TransferListSchema(
        items=[TransferListItemSchema.from_dto(item) for item in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.patch(
    "/transfers/{transfer_id}",
    description="Изменить черновик перемещения",
)
async def update_transfer(
    request: Request, transfer_id: UUID, data: UpdateTransferSchema
) -> JSONResponse:
    command = UpdateTransferCommand(
        transfer_id=transfer_id,
        occurred_at=data.occurred_at,
        lines=_update_transfer_lines(data.lines),
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(UpdateTransferInteractor)
        await interactor(command)

    return JSONResponse(content={"message": "ok"})


@router.delete("/transfers/{transfer_id}", description="Удалить черновик перемещения")
async def delete_transfer(request: Request, transfer_id: UUID) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(DeleteTransferInteractor)
        await interactor(DeleteTransferCommand(transfer_id=transfer_id))

    return JSONResponse(content={"message": "ok"})


@router.get(
    "/transfers/{transfer_id}",
    response_model=TransferDetailSchema,
    description="Карточка перемещения",
)
async def get_transfer(request: Request, transfer_id: UUID) -> TransferDetailSchema:
    async with container(context={Request: request}) as context:
        interactor = await context.get(GetTransferInteractor)
        detail = await interactor(GetTransferQuery(transfer_id=transfer_id))

    return TransferDetailSchema.from_dto(detail)


def _inventory_count_lines(
    lines: list[InventoryCountLineSchema],
) -> list[InventoryCountLineCommand]:
    return [
        InventoryCountLineCommand(
            nomenclature_id=line.nomenclature_id,
            counted_quantity=line.counted_quantity,
            lot_code=line.lot_code,
        )
        for line in lines
    ]


def _update_inventory_count_lines(
    lines: list[InventoryCountLineSchema],
) -> list[UpdateInventoryCountLineCommand]:
    return [
        UpdateInventoryCountLineCommand(
            nomenclature_id=line.nomenclature_id,
            counted_quantity=line.counted_quantity,
            lot_code=line.lot_code,
        )
        for line in lines
    ]


@router.post(
    "/inventory-counts",
    description="Создать инвентаризацию (черновик)",
    status_code=201,
)
async def create_inventory_count(
    request: Request, data: CreateInventoryCountSchema
) -> JSONResponse:
    command = CreateInventoryCountCommand(
        org_unit_id=data.org_unit_id,
        occurred_at=data.occurred_at,
        lines=_inventory_count_lines(data.lines),
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(CreateInventoryCountInteractor)
        inventory_count_id = await interactor(command)

    return JSONResponse(
        status_code=201, content={"inventory_count_id": str(inventory_count_id)}
    )


@router.patch(
    "/inventory-counts/{inventory_count_id}",
    description="Изменить черновик инвентаризации",
)
async def update_inventory_count(
    request: Request, inventory_count_id: UUID, data: UpdateInventoryCountSchema
) -> JSONResponse:
    command = UpdateInventoryCountCommand(
        inventory_count_id=inventory_count_id,
        occurred_at=data.occurred_at,
        lines=_update_inventory_count_lines(data.lines),
        comment=data.comment,
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(UpdateInventoryCountInteractor)
        await interactor(command)

    return JSONResponse(content={"message": "ok"})


@router.post(
    "/inventory-counts/{inventory_count_id}/post",
    description="Провести инвентаризацию",
)
async def post_inventory_count(
    request: Request, inventory_count_id: UUID
) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(PostInventoryCountInteractor)
        await interactor(
            PostInventoryCountCommand(inventory_count_id=inventory_count_id)
        )

    return JSONResponse(content={"message": "ok"})


@router.post(
    "/inventory-counts/{inventory_count_id}/unpost",
    description="Отменить проведение инвентаризации",
)
async def unpost_inventory_count(
    request: Request, inventory_count_id: UUID
) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(UnpostInventoryCountInteractor)
        await interactor(
            UnpostInventoryCountCommand(
                inventory_count_id=inventory_count_id
            )
        )

    return JSONResponse(content={"message": "ok"})


@router.delete(
    "/inventory-counts/{inventory_count_id}",
    description="Удалить черновик инвентаризации",
)
async def delete_inventory_count(
    request: Request, inventory_count_id: UUID
) -> JSONResponse:
    async with container(context={Request: request}) as context:
        interactor = await context.get(DeleteInventoryCountInteractor)
        await interactor(
            DeleteInventoryCountCommand(inventory_count_id=inventory_count_id)
        )

    return JSONResponse(content={"message": "ok"})


@router.get(
    "/inventory-counts",
    response_model=InventoryCountListSchema,
    description="Журнал инвентаризаций",
)
async def list_inventory_counts(
    request: Request,
    org_unit_id: UUID | None = None,
    limit: int = 20,
    offset: int = 0,
    search: str | None = None,
) -> InventoryCountListSchema:
    query = ListInventoryCountsQuery(
        org_unit_id=org_unit_id, limit=limit, offset=offset, search=search
    )

    async with container(context={Request: request}) as context:
        interactor = await context.get(ListInventoryCountsInteractor)
        page = await interactor(query)

    return InventoryCountListSchema(
        items=[InventoryCountListItemSchema.from_dto(item) for item in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/inventory-counts/{inventory_count_id}",
    response_model=InventoryCountDetailSchema,
    description="Карточка инвентаризации",
)
async def get_inventory_count(
    request: Request, inventory_count_id: UUID
) -> InventoryCountDetailSchema:
    async with container(context={Request: request}) as context:
        interactor = await context.get(GetInventoryCountInteractor)
        detail = await interactor(
            GetInventoryCountQuery(inventory_count_id=inventory_count_id)
        )

    return InventoryCountDetailSchema.from_dto(detail)
