from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from myasnaya_derevnya.modules.business.domain.entities.org_unit import (
    OrgUnitPublicStatus,
    OrgUnitType,
)


@dataclass(frozen=True, slots=True)
class OrgUnitListItem:
    id: UUID
    parent_id: UUID | None
    type: OrgUnitType
    code: str
    name: str
    is_active: bool
    address: str | None
    phone_number: str | None
    working_hours: list[dict] = field(default_factory=list)
    latitude: float | None = None
    longitude: float | None = None
    is_public: bool = False
    public_status: OrgUnitPublicStatus = OrgUnitPublicStatus.OPEN
    opening_date: date | None = None
    public_group: str | None = None
    sort_order: int = 0


@dataclass(frozen=True, slots=True)
class CafeOrgUnitListItem:
    id: UUID
    type: OrgUnitType
    code: str
    name: str
    address: str | None
    phone_number: str | None


@dataclass(frozen=True, slots=True)
class PublicLocationUnit:
    id: UUID
    type: OrgUnitType
    code: str
    name: str
    phone_number: str | None
    working_hours: list[dict]
    public_status: OrgUnitPublicStatus
    opening_date: date | None


@dataclass(frozen=True, slots=True)
class PublicLocation:
    key: str
    name: str
    address: str | None
    latitude: float | None
    longitude: float | None
    units: list[PublicLocationUnit]
