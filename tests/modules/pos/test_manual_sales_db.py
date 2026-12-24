from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from myasnaya_derevnya.core.timezone import company_today
from myasnaya_derevnya.modules.catalog.domain.entities.price import Price
from myasnaya_derevnya.modules.catalog.domain.entities.price_list import PriceList
from myasnaya_derevnya.modules.catalog.domain.entities.price_list_binding import (
    PriceListBinding,
)
from myasnaya_derevnya.modules.catalog.domain.entities.stop_list_entry import (
    StopListEntry,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.price.sqlalchemy import (
    SQLAlchemyPriceRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.price_list.sqlalchemy import (
    SQLAlchemyPriceListRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.price_list_binding.sqlalchemy import (
    SQLAlchemyPriceListBindingRepository,
)
from myasnaya_derevnya.modules.catalog.infrastructure.repositories.stop_list.sqlalchemy import (
    SQLAlchemyStopListEntryRepository,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.create import (
    CreateReceiptCommand,
    ReceiptLineCommand,
)
from myasnaya_derevnya.modules.inventory.application.interactors.receipts.post import (
    PostReceiptCommand,
)
from myasnaya_derevnya.modules.inventory.infrastructure.repositories.stock_balance.sqlalchemy import (
    SQLAlchemyStockBalanceRepository,
)
from myasnaya_derevnya.modules.pos.infrastructure.repositories.source.sqlalchemy import (
    SQLAlchemyPosSourceRepository,
)
from myasnaya_derevnya.modules.reports.infrastructure.readers.sqlalchemy import (
    SQLAlchemyReportsReader,
)
from tests.modules.helpers import TEST_PREFIX
from tests.modules.inventory.helpers import build_interactors

pytestmark = pytest.mark.db

STOCK_AT = datetime(2026, 10, 1, 12, 0, tzinfo=UTC)


async def receive_lot(
    session: AsyncSession,
    org_unit_id: UUID,
    nomenclature_id: UUID,
    quantity: str,
    unit_cost: str,
    lot_code: str,
    expires_at: date,
) -> None:
    interactors = build_interactors(session)
    receipt_id = await interactors.create_receipt(
        CreateReceiptCommand(
            org_unit_id=org_unit_id,
            occurred_at=STOCK_AT,
            lines=[
                ReceiptLineCommand(
                    nomenclature_id=nomenclature_id,
                    quantity=Decimal(quantity),
                    unit_cost=Decimal(unit_cost),
                    lot_code=lot_code,
                    expires_at=expires_at,
                )
            ],
        )
    )
    await interactors.post_receipt(PostReceiptCommand(receipt_id=receipt_id))


async def bind_price_list(
    session: AsyncSession,
    org_unit_id: UUID,
    prices: dict[UUID, int],
) -> PriceList:
    marker = uuid4().hex[:6]
    price_list = PriceList.create(name=f"{TEST_PREFIX}Ручная касса {marker}")
    await SQLAlchemyPriceListRepository(session).add(price_list)

    price_repository = SQLAlchemyPriceRepository(session)
    for nomenclature_id, value in prices.items():
        await price_repository.add(
            Price.create(
                nomenclature_id=nomenclature_id,
                price_list_id=price_list.id,
                value=value,
            )
        )

    await SQLAlchemyPriceListBindingRepository(session).save(
        PriceListBinding.create(
            org_unit_id=org_unit_id, price_list_id=price_list.id
        )
    )
    await session.commit()
    return price_list


async def balance(
    session: AsyncSession, org_unit_id: UUID, nomenclature_id: UUID
):
    return await SQLAlchemyStockBalanceRepository(session).get(
        org_unit_id, nomenclature_id
    )


async def lot_balances(
    session: AsyncSession, org_unit_id: UUID, nomenclature_id: UUID
) -> dict[str, tuple[Decimal, int]]:
    rows = (
        await session.execute(
            text(
                "select l.lot_code, lb.quantity, lb.total_value"
                " from inventory.stock_lot_balances lb"
                " join inventory.stock_lots l on l.id = lb.lot_id"
                " where lb.org_unit_id = :org_unit_id"
                " and lb.nomenclature_id = :nomenclature_id"
                " order by l.lot_code"
            ),
            {"org_unit_id": org_unit_id, "nomenclature_id": nomenclature_id},
        )
    ).all()
    return {row.lot_code: (row.quantity, int(row.total_value)) for row in rows}


async def test_manual_sale_posts_reports_cancels_and_restores_lots(
    client: AsyncClient,
    db_session: AsyncSession,
    warehouse,
    make_nomenclature,
) -> None:
    product = await make_nomenclature(
        name=f"{TEST_PREFIX}Сыр для ручной кассы",
        sku=f"{TEST_PREFIX}MANUAL-CHEESE-{uuid4().hex[:6]}",
    )
    await receive_lot(
        db_session,
        warehouse.id,
        product.id,
        "1",
        "100",
        "L-01",
        date(2027, 1, 10),
    )
    await receive_lot(
        db_session,
        warehouse.id,
        product.id,
        "1",
        "200",
        "L-02",
        date(2027, 2, 10),
    )
    await bind_price_list(db_session, warehouse.id, {product.id: 50000})

    response = await client.post(
        "/api/pos/manual-sales",
        json={
            "org_unit_id": str(warehouse.id),
            "lines": [
                {
                    "nomenclature_id": str(product.id),
                    "quantity": "1.5",
                }
            ],
        },
    )
    assert response.status_code == 200, response.text
    sale = response.json()
    sale_id = sale["id"]
    assert sale["status"] == "posted"
    assert sale["total_kopecks"] == 75000
    assert len(sale["lines"]) == 1
    assert sale["lines"][0]["nomenclature_id"] == str(product.id)
    assert sale["lines"][0]["nomenclature_name"] == product.name
    assert Decimal(sale["lines"][0]["quantity"]) == Decimal("1.5")
    assert sale["lines"][0]["price_kopecks"] == 50000
    assert sale["lines"][0]["amount_kopecks"] == 75000

    source = await SQLAlchemyPosSourceRepository(
        db_session
    ).get_manual_by_org_unit(warehouse.id)
    assert source is not None
    assert source.is_manual
    assert source.name == "Ручная касса"

    stock = await balance(db_session, warehouse.id, product.id)
    assert stock is not None
    assert stock.quantity == Decimal("0.5")
    assert stock.total_value.kopecks == 10000
    assert await lot_balances(db_session, warehouse.id, product.id) == {
        "L-01": (Decimal(0), 0),
        "L-02": (Decimal("0.5"), 10000),
    }

    assortment = await client.get(
        "/api/pos/manual-sales/assortment",
        params={"org_unit_id": str(warehouse.id)},
    )
    assert assortment.status_code == 200, assortment.text
    products = assortment.json()
    assert [item["nomenclature_id"] for item in products] == [str(product.id)]
    assert products[0]["price_kopecks"] == 50000
    assert products[0]["unit"] == "kg"

    listed = await client.get(
        "/api/pos/manual-sales",
        params={"org_unit_id": str(warehouse.id)},
    )
    assert listed.status_code == 200, listed.text
    assert [item["id"] for item in listed.json()] == [sale_id]
    assert listed.json()[0]["status"] == "posted"

    receipts = await client.get("/api/pos/receipts")
    assert receipts.status_code == 200, receipts.text
    assert receipts.json()["total"] == 0

    report_reader = SQLAlchemyReportsReader(db_session)
    today = company_today()
    rows = await report_reader.sales(today, today, [warehouse.id])
    assert len(rows) == 1
    assert rows[0].revenue_kopecks == 75000
    assert rows[0].cost_kopecks == 20000
    assert rows[0].margin_kopecks == 55000
    assert rows[0].receipts_count == 1

    cancelled = await client.post(
        f"/api/pos/manual-sales/{sale_id}/cancel"
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"

    stock = await balance(db_session, warehouse.id, product.id)
    assert stock is not None
    assert stock.quantity == Decimal(2)
    assert stock.total_value.kopecks == 30000
    assert await lot_balances(db_session, warehouse.id, product.id) == {
        "L-01": (Decimal(1), 10000),
        "L-02": (Decimal(1), 20000),
    }

    postings = (
        await db_session.execute(
            text(
                "select document_type from inventory.stock_postings"
                " where document_id = :document_id"
                " order by document_type"
            ),
            {"document_id": UUID(sale_id)},
        )
    ).scalars().all()
    assert postings == ["sale", "sale_reversal"]

    returns = await db_session.scalar(
        text(
            "select count(*) from inventory.stock_movements m"
            " join inventory.stock_postings p on p.id = m.posting_id"
            " where p.document_id = :document_id"
            " and p.document_type = 'sale_reversal'"
            " and m.movement_type = 'sale_return'"
        ),
        {"document_id": UUID(sale_id)},
    )
    assert returns == 2

    assert await report_reader.sales(today, today, [warehouse.id]) == []

    listed = await client.get(
        "/api/pos/manual-sales",
        params={"org_unit_id": str(warehouse.id)},
    )
    assert listed.json()[0]["status"] == "cancelled"

    repeated = await client.post(
        f"/api/pos/manual-sales/{sale_id}/cancel"
    )
    assert repeated.status_code == 422, repeated.text
    assert "нельзя отменить" in repeated.json()["message"]


async def test_manual_sale_insufficient_stock_rolls_back_source_and_receipt(
    client: AsyncClient,
    db_session: AsyncSession,
    warehouse,
    make_nomenclature,
) -> None:
    product = await make_nomenclature(
        name=f"{TEST_PREFIX}Молоко для ручной кассы",
        sku=f"{TEST_PREFIX}MANUAL-MILK-{uuid4().hex[:6]}",
    )
    await receive_lot(
        db_session,
        warehouse.id,
        product.id,
        "0.5",
        "80",
        "M-01",
        date(2027, 1, 10),
    )
    await bind_price_list(db_session, warehouse.id, {product.id: 12000})

    response = await client.post(
        "/api/pos/manual-sales",
        json={
            "org_unit_id": str(warehouse.id),
            "lines": [
                {
                    "nomenclature_id": str(product.id),
                    "quantity": "1",
                }
            ],
        },
    )
    assert response.status_code == 422, response.text
    assert "Недостаточно остатка" in response.json()["message"]

    stock = await balance(db_session, warehouse.id, product.id)
    assert stock is not None
    assert stock.quantity == Decimal("0.5")
    assert (
        await SQLAlchemyPosSourceRepository(db_session).get_manual_by_org_unit(
            warehouse.id
        )
        is None
    )
    receipts = await db_session.scalar(text("select count(*) from pos.receipts"))
    assert receipts == 0

    listed = await client.get(
        "/api/pos/manual-sales",
        params={"org_unit_id": str(warehouse.id)},
    )
    assert listed.status_code == 200
    assert listed.json() == []


async def test_manual_sale_excludes_stopped_and_unpriced_products(
    client: AsyncClient,
    db_session: AsyncSession,
    warehouse,
    make_nomenclature,
) -> None:
    priced = await make_nomenclature(
        name=f"{TEST_PREFIX}Товар с ценой",
        sku=f"{TEST_PREFIX}MANUAL-PRICED-{uuid4().hex[:6]}",
    )
    stopped = await make_nomenclature(
        name=f"{TEST_PREFIX}Товар в стопе",
        sku=f"{TEST_PREFIX}MANUAL-STOPPED-{uuid4().hex[:6]}",
    )
    unpriced = await make_nomenclature(
        name=f"{TEST_PREFIX}Товар без цены",
        sku=f"{TEST_PREFIX}MANUAL-UNPRICED-{uuid4().hex[:6]}",
    )
    await bind_price_list(
        db_session,
        warehouse.id,
        {priced.id: 12000, stopped.id: 15000},
    )
    await SQLAlchemyStopListEntryRepository(db_session).add(
        StopListEntry.create(
            org_unit_id=warehouse.id,
            nomenclature_id=stopped.id,
            created_by=None,
        )
    )
    await db_session.commit()

    assortment = await client.get(
        "/api/pos/manual-sales/assortment",
        params={"org_unit_id": str(warehouse.id)},
    )
    assert assortment.status_code == 200, assortment.text
    assert [item["nomenclature_id"] for item in assortment.json()] == [
        str(priced.id)
    ]

    for unavailable in (stopped, unpriced):
        response = await client.post(
            "/api/pos/manual-sales",
            json={
                "org_unit_id": str(warehouse.id),
                "lines": [
                    {
                        "nomenclature_id": str(unavailable.id),
                        "quantity": "1",
                    }
                ],
            },
        )
        assert response.status_code == 422, response.text
        assert "недоступна к продаже" in response.json()["message"]


async def test_manual_source_has_no_doka_agents_and_is_unique_per_point(
    client: AsyncClient,
    warehouse,
) -> None:
    created = await client.post(
        "/api/pos/sources",
        json={
            "kind": "manual",
            "name": f"{TEST_PREFIX}Ручная касса",
            "org_unit_id": str(warehouse.id),
        },
    )
    assert created.status_code == 200, created.text
    source = created.json()
    assert source["kind"] == "manual"
    assert source["doka_org_id"] is None

    keys = await client.post(
        f"/api/pos/sources/{source['id']}/agents/keys",
        json={"install_id": "manual-install"},
    )
    assert keys.status_code == 422, keys.text
    assert "Ручная касса не поддерживает" in keys.json()["message"]

    duplicate = await client.post(
        "/api/pos/sources",
        json={
            "kind": "manual",
            "name": f"{TEST_PREFIX}Ещё ручная касса",
            "org_unit_id": str(warehouse.id),
        },
    )
    assert duplicate.status_code == 409, duplicate.text

    doka = await client.post(
        "/api/pos/sources",
        json={
            "kind": "doka",
            "doka_org_id": "915612757914",
            "name": f"{TEST_PREFIX}Касса DoKa",
            "org_unit_id": str(warehouse.id),
        },
    )
    assert doka.status_code == 200, doka.text
    assert doka.json()["kind"] == "doka"

    monitoring = await client.get("/api/pos/monitoring")
    assert monitoring.status_code == 200, monitoring.text
    monitored_ids = [item["id"] for item in monitoring.json()["sources"]]
    assert doka.json()["id"] in monitored_ids
    assert source["id"] not in monitored_ids

    receipts = await client.get(
        "/api/pos/receipts", params={"source_id": source["id"]}
    )
    assert receipts.status_code == 200, receipts.text
    assert receipts.json()["total"] == 0
