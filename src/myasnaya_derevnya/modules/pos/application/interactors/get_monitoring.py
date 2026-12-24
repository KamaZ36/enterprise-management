import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from myasnaya_derevnya.core.errors import ForbiddenError
from myasnaya_derevnya.core.identity_provider import IdentityProvider
from myasnaya_derevnya.modules.business.presentation.business_api import BusinessAPI
from myasnaya_derevnya.modules.pos.application.dto import (
    PosMonitoringAgentItem,
    PosMonitoringSnapshot,
    PosMonitoringSourceItem,
    PosSourceReceiptStats,
)
from myasnaya_derevnya.modules.pos.domain.entities.agent import PosAgent
from myasnaya_derevnya.modules.pos.domain.permissions import POS_SOURCE_READ
from myasnaya_derevnya.modules.pos.infrastructure.readers.receipt.base import (
    PosReceiptReader,
)
from myasnaya_derevnya.modules.pos.infrastructure.repositories.agent.base import (
    PosAgentRepository,
)
from myasnaya_derevnya.modules.pos.infrastructure.repositories.source.base import (
    PosSourceRepository,
)
from myasnaya_derevnya.modules.staff.presentation.staff_api import StaffAPI
from myasnaya_derevnya.utils import get_datetime_utc

logger = logging.getLogger(__name__)

ONLINE_WINDOW = timedelta(minutes=10)
STALE_WINDOW = timedelta(minutes=30)


@dataclass(frozen=True, slots=True)
class GetPosMonitoringQuery:
    pass


def connection_state(agent: PosAgent, *, now: datetime) -> str:
    """Состояние связи агента по давности последнего запроса.

    Heartbeat приходит раз в 5 минут, поэтому 10 минут — ещё «на связи»,
    до 30 минут — «давно не отвечает», больше 30 минут — «пропал».
    """

    if not agent.is_active:
        return "disabled"
    if agent.last_seen_at is None:
        return "never_connected"

    age = now - agent.last_seen_at
    if age > STALE_WINDOW:
        return "offline"
    if age > ONLINE_WINDOW:
        return "stale"
    return "online"


class GetPosMonitoringInteractor:
    """Сводка для панели технического администратора: кассы, агенты, чеки."""

    def __init__(
        self,
        identity_provider: IdentityProvider,
        staff_api: StaffAPI,
        business_api: BusinessAPI,
        source_repository: PosSourceRepository,
        agent_repository: PosAgentRepository,
        receipt_reader: PosReceiptReader,
    ) -> None:
        self._identity_provider = identity_provider
        self._staff_api = staff_api
        self._business_api = business_api
        self._source_repository = source_repository
        self._agent_repository = agent_repository
        self._receipt_reader = receipt_reader

    async def __call__(
        self, query: GetPosMonitoringQuery
    ) -> PosMonitoringSnapshot:
        user_id = await self._identity_provider.get_current_user_id()
        scope = await self._staff_api.scope_for(
            user_id=user_id, permission=POS_SOURCE_READ
        )
        if scope.is_empty():
            raise ForbiddenError()

        sources = [
            source
            for source in await self._source_repository.list_all()
            if source.is_doka
        ]
        if not scope.is_company_wide:
            sources = [
                source for source in sources if scope.covers(source.org_unit_id)
            ]

        source_ids = {source.id for source in sources}
        agents = await self._agent_repository.list_all()
        agents_by_source: dict[UUID, list[PosAgent]] = {}
        for agent in agents:
            if agent.source_id in source_ids:
                agents_by_source.setdefault(agent.source_id, []).append(agent)

        stats = await self._receipt_reader.stats_by_source(frozenset(source_ids))
        titles = await self._business_api.org_unit_titles(
            {source.org_unit_id for source in sources}
        )

        now = get_datetime_utc()
        items = tuple(
            PosMonitoringSourceItem(
                id=source.id,
                kind=source.kind.value,
                doka_org_id=source.doka_org_id,
                name=source.name,
                org_unit_id=source.org_unit_id,
                org_unit_name=titles.get(source.org_unit_id),
                is_active=source.is_active,
                agents=tuple(
                    _agent_item(agent, now=now)
                    for agent in agents_by_source.get(source.id, [])
                ),
                receipts=stats.get(
                    source.id, PosSourceReceiptStats(source_id=source.id)
                ),
            )
            for source in sources
        )

        logger.debug(
            "Сформирована сводка мониторинга касс DoKa",
            extra={
                "sources_count": len(items),
                "agents_count": sum(len(item.agents) for item in items),
            },
        )

        return PosMonitoringSnapshot(server_time=now, sources=items)


def _agent_item(agent: PosAgent, *, now: datetime) -> PosMonitoringAgentItem:
    return PosMonitoringAgentItem(
        id=agent.id,
        install_id=agent.install_id,
        hostname=agent.hostname,
        version=agent.version,
        api_key_prefix=agent.api_key_prefix,
        is_active=agent.is_active,
        status=agent.status.value,
        connection_state=connection_state(agent, now=now),
        pending_receipts=agent.pending_receipts,
        last_seen_at=agent.last_seen_at,
        last_success_at=agent.last_success_at,
        last_error=agent.last_error,
        created_at=agent.created_at,
    )
