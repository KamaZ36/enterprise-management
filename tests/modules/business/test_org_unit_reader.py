from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from myasnaya_derevnya.core.seed import bootstrap_system
from myasnaya_derevnya.core.types.phone_number import PhoneNumber
from myasnaya_derevnya.modules.business.domain.entities.org_unit import (
    OrgUnit,
    OrgUnitPublicStatus,
    OrgUnitType,
)
from myasnaya_derevnya.modules.business.infrastructure.readers.org_unit.sqlalchemy import (
    SQLAlchemyOrgUnitReader,
)
from myasnaya_derevnya.modules.business.infrastructure.repositories.org_unit_repository.sqlalchemy import (
    SQLAlchemyOrgUnitRepository,
)
from tests.modules.helpers import TEST_PREFIX

pytestmark = pytest.mark.db


async def test_reader_returns_flat_items_with_parent(
    db_session: AsyncSession,
) -> None:
    await bootstrap_system()

    root_id = await db_session.scalar(
        text("select id from business.org_units where parent_id is null limit 1")
    )
    assert root_id is not None

    marker = uuid4().hex[:6]
    repository = SQLAlchemyOrgUnitRepository(db_session)
    child = OrgUnit.create_child(
        parent_id=root_id,
        type=OrgUnitType.CAFE,
        code=f"{TEST_PREFIX}{marker}",
        name=f"Кафе {marker}",
        address="ул. Ленина, 1",
        phone_number=PhoneNumber.parse("+79001112233"),
    )
    await repository.add(child)
    await db_session.commit()

    items = await SQLAlchemyOrgUnitReader(db_session).list()

    by_id = {item.id: item for item in items}
    assert child.id in by_id
    assert by_id[child.id].parent_id == root_id
    assert by_id[child.id].type is OrgUnitType.CAFE
    assert by_id[child.id].is_active is True
    assert by_id[child.id].address == "ул. Ленина, 1"
    assert by_id[child.id].phone_number == "+79001112233"
    assert by_id[child.id].code == f"{TEST_PREFIX}{marker}"
    assert not hasattr(by_id[child.id], "created_at")


async def test_public_units_filter_visibility_and_types(
    db_session: AsyncSession,
) -> None:
    await bootstrap_system()

    root_id = await db_session.scalar(
        text("select id from business.org_units where parent_id is null limit 1")
    )
    marker = uuid4().hex[:6]
    repository = SQLAlchemyOrgUnitRepository(db_session)

    public_shop = OrgUnit.create_child(
        parent_id=root_id,
        type=OrgUnitType.SHOP,
        code=f"{TEST_PREFIX}PUB-{marker}",
        name=f"Публичный магазин {marker}",
        address="Советская, 208",
        is_public=True,
        working_hours=[
            {"days": [1, 2, 3, 4, 5, 6, 7], "opens": "09:00", "closes": "20:00"}
        ],
        latitude=51.1,
        longitude=40.2,
        public_group=f"group-{marker}",
    )
    private_shop = OrgUnit.create_child(
        parent_id=root_id,
        type=OrgUnitType.SHOP,
        code=f"{TEST_PREFIX}PRIV-{marker}",
        name=f"Скрытый магазин {marker}",
        is_public=False,
        public_group=f"group-{marker}",
    )
    public_production = OrgUnit.create_child(
        parent_id=root_id,
        type=OrgUnitType.PRODUCTION,
        code=f"{TEST_PREFIX}PROD-{marker}",
        name=f"Цех {marker}",
        is_public=True,
        public_group=f"group-{marker}",
    )
    closed_shop = OrgUnit.create_child(
        parent_id=root_id,
        type=OrgUnitType.SHOP,
        code=f"{TEST_PREFIX}CLOSED-{marker}",
        name=f"Закрытый магазин {marker}",
        is_public=True,
        public_status=OrgUnitPublicStatus.OPEN,
    )
    closed_shop.deactivate()

    for unit in (public_shop, private_shop, public_production, closed_shop):
        await repository.add(unit)
    await db_session.commit()

    items = await SQLAlchemyOrgUnitReader(db_session).get_public_units()
    ids = {item.id for item in items}

    assert public_shop.id in ids
    assert private_shop.id not in ids
    assert public_production.id not in ids
    assert closed_shop.id not in ids

    by_id = {item.id: item for item in items}
    item = by_id[public_shop.id]
    assert item.working_hours[0]["opens"] == "09:00"
    assert item.latitude == 51.1
    assert item.public_group == f"group-{marker}"
