from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest

from myasnaya_derevnya.core.errors import ForbiddenError
from myasnaya_derevnya.modules.pos.application.dto import PosSourceReceiptStats
from myasnaya_derevnya.modules.pos.application.interactors.get_monitoring import (
    GetPosMonitoringInteractor,
    GetPosMonitoringQuery,
)
from myasnaya_derevnya.modules.pos.domain.entities.agent import (
    PosAgent,
    PosAgentStatus,
)
from myasnaya_derevnya.modules.pos.domain.entities.source import PosSource
from myasnaya_derevnya.modules.staff.domain.value_objects.access_scope import (
    AccessScope,
)
from myasnaya_derevnya.utils import get_datetime_utc

NOW = get_datetime_utc()


class FakeIdentityProvider:
    def __init__(self, user_id: UUID) -> None:
        self._user_id = user_id

    async def get_current_user_id(self) -> UUID:
        return self._user_id


class FakeStaffAPI:
    def __init__(self, scope: AccessScope) -> None:
        self._scope = scope

    async def scope_for(self, *, user_id, permission) -> AccessScope:
        return self._scope


class FakeBusinessAPI:
    def __init__(self, titles: dict[UUID, str]) -> None:
        self._titles = titles

    async def org_unit_titles(self, org_unit_ids) -> dict[UUID, str]:
        return {
            org_unit_id: self._titles[org_unit_id]
            for org_unit_id in org_unit_ids
            if org_unit_id in self._titles
        }


class FakeSourceRepository:
    def __init__(self, sources: list[PosSource]) -> None:
        self._sources = sources

    async def list_all(self) -> list[PosSource]:
        return self._sources


class FakeAgentRepository:
    def __init__(self, agents: list[PosAgent]) -> None:
        self._agents = agents

    async def list_all(self) -> list[PosAgent]:
        return self._agents


class FakeReceiptReader:
    def __init__(self, stats: dict[UUID, PosSourceReceiptStats]) -> None:
        self._stats = stats

    async def stats_by_source(
        self, source_ids: frozenset[UUID]
    ) -> dict[UUID, PosSourceReceiptStats]:
        return {
            source_id: stats
            for source_id, stats in self._stats.items()
            if source_id in source_ids
        }


def build_agent(
    source_id: UUID,
    *,
    last_seen_at: datetime | None,
    is_active: bool = True,
    pending_receipts: int = 0,
    last_success_at: datetime | None = None,
    last_error: str | None = None,
) -> PosAgent:
    return PosAgent(
        id=uuid4(),
        source_id=source_id,
        install_id="install-1",
        api_key_hash="hash",
        api_key_prefix="ABCDEFGH",
        hostname="PC-01",
        version="1.0.0",
        status=PosAgentStatus.OK,
        pending_receipts=pending_receipts,
        last_seen_at=last_seen_at,
        last_success_at=last_success_at,
        last_error=last_error,
        is_active=is_active,
        created_at=NOW - timedelta(days=5),
        updated_at=NOW,
    )


def build_interactor(
    *,
    sources: list[PosSource],
    agents: list[PosAgent],
    stats: dict[UUID, PosSourceReceiptStats] | None = None,
    scope: AccessScope | None = None,
    titles: dict[UUID, str] | None = None,
) -> GetPosMonitoringInteractor:
    return GetPosMonitoringInteractor(
        identity_provider=FakeIdentityProvider(uuid4()),
        staff_api=FakeStaffAPI(scope or AccessScope.company_wide()),
        business_api=FakeBusinessAPI(titles or {}),
        source_repository=FakeSourceRepository(sources),
        agent_repository=FakeAgentRepository(agents),
        receipt_reader=FakeReceiptReader(stats or {}),
    )


async def test_connection_states_are_computed_from_last_seen() -> None:
    source = PosSource.create(
        doka_org_id="915612757914",
        name="Кафе",
        org_unit_id=uuid4(),
    )
    agents = [
        build_agent(source.id, last_seen_at=NOW - timedelta(minutes=1)),
        build_agent(source.id, last_seen_at=NOW - timedelta(minutes=20)),
        build_agent(source.id, last_seen_at=NOW - timedelta(hours=1)),
        build_agent(source.id, last_seen_at=None),
        build_agent(
            source.id,
            last_seen_at=NOW - timedelta(minutes=1),
            is_active=False,
        ),
    ]

    snapshot = await build_interactor(sources=[source], agents=agents)(
        GetPosMonitoringQuery()
    )

    assert snapshot.server_time >= NOW
    assert [agent.connection_state for agent in snapshot.sources[0].agents] == [
        "online",
        "stale",
        "offline",
        "never_connected",
        "disabled",
    ]


async def test_scope_filters_sources_and_their_agents_and_stats() -> None:
    visible = PosSource.create(
        doka_org_id="915612757914", name="Кафе", org_unit_id=uuid4()
    )
    hidden = PosSource.create(
        doka_org_id="964896450583", name="Магазин", org_unit_id=uuid4()
    )
    visible_agent = build_agent(visible.id, last_seen_at=NOW)
    hidden_agent = build_agent(hidden.id, last_seen_at=NOW)
    stats = {
        visible.id: PosSourceReceiptStats(
            source_id=visible.id,
            total=2,
            needs_stock=2,
            last_receipt_at=NOW,
        ),
        hidden.id: PosSourceReceiptStats(source_id=hidden.id, total=5),
    }

    snapshot = await build_interactor(
        sources=[visible, hidden],
        agents=[visible_agent, hidden_agent],
        stats=stats,
        scope=AccessScope.of({visible.org_unit_id}),
        titles={
            visible.org_unit_id: "Кафе Зёрнышко",
            hidden.org_unit_id: "Магазин",
        },
    )(GetPosMonitoringQuery())

    assert [source.id for source in snapshot.sources] == [visible.id]
    source = snapshot.sources[0]
    assert source.org_unit_name == "Кафе Зёрнышко"
    assert [agent.id for agent in source.agents] == [visible_agent.id]
    assert source.receipts.total == 2
    assert source.receipts.needs_stock == 2


async def test_monitoring_requires_pos_permission() -> None:
    with pytest.raises(ForbiddenError):
        await build_interactor(
            sources=[], agents=[], scope=AccessScope.of([])
        )(GetPosMonitoringQuery())
