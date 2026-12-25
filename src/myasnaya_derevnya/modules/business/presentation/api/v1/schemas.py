from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from myasnaya_derevnya.modules.business.application.dto import (
    CafeOrgUnitListItem,
    OrgUnitListItem,
    PublicLocation,
)
from myasnaya_derevnya.modules.business.domain.entities.org_unit import (
    OrgUnitPublicStatus,
    OrgUnitType,
)

TIME_PATTERN = r"^(?:[01]\d|2[0-3]):[0-5]\d$"


class WorkingHourIntervalSchema(BaseModel):
    days: list[int] = Field(min_length=1)
    opens: str = Field(pattern=TIME_PATTERN)
    closes: str = Field(pattern=TIME_PATTERN)

    @field_validator("days")
    @classmethod
    def validate_days(cls, value: list[int]) -> list[int]:
        if any(day < 1 or day > 7 for day in value):
            raise ValueError("День недели должен быть от 1 до 7")
        return sorted(set(value))


class CreateOrgUnitSchema(BaseModel):
    parent_id: UUID
    type: OrgUnitType
    code: str
    name: str
    address: str | None
    phone_number: str | None
    working_hours: list[WorkingHourIntervalSchema] = Field(default_factory=list)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    is_public: bool = False
    public_status: OrgUnitPublicStatus = OrgUnitPublicStatus.OPEN
    opening_date: date | None = None
    public_group: str | None = Field(default=None, max_length=64)
    sort_order: int = 0


class UpdateOrgUnitSchema(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    address: str | None = None
    phone_number: str | None = None
    is_active: bool | None = None
    working_hours: list[WorkingHourIntervalSchema] | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    is_public: bool | None = None
    public_status: OrgUnitPublicStatus | None = None
    opening_date: date | None = None
    public_group: str | None = Field(default=None, max_length=64)
    sort_order: int | None = None


class OrgUnitSchema(BaseModel):
    id: UUID
    parent_id: UUID | None
    type: OrgUnitType
    code: str
    name: str
    is_active: bool
    address: str | None
    phone_number: str | None
    working_hours: list[WorkingHourIntervalSchema]
    latitude: float | None
    longitude: float | None
    is_public: bool
    public_status: OrgUnitPublicStatus
    opening_date: date | None
    public_group: str | None
    sort_order: int

    @classmethod
    def from_dto(cls, item: OrgUnitListItem) -> OrgUnitSchema:
        return cls(
            id=item.id,
            parent_id=item.parent_id,
            type=item.type,
            code=item.code,
            name=item.name,
            is_active=item.is_active,
            address=item.address,
            phone_number=item.phone_number,
            working_hours=[
                WorkingHourIntervalSchema.model_validate(interval)
                for interval in item.working_hours
            ],
            latitude=item.latitude,
            longitude=item.longitude,
            is_public=item.is_public,
            public_status=item.public_status,
            opening_date=item.opening_date,
            public_group=item.public_group,
            sort_order=item.sort_order,
        )


class CafeOrgUnitSchema(BaseModel):
    id: UUID
    type: OrgUnitType
    code: str
    name: str
    address: str | None
    phone_number: str | None

    @classmethod
    def from_dto(cls, item: CafeOrgUnitListItem) -> CafeOrgUnitSchema:
        return cls(
            id=item.id,
            type=item.type,
            code=item.code,
            name=item.name,
            address=item.address,
            phone_number=item.phone_number,
        )


class PublicLocationUnitSchema(BaseModel):
    id: UUID
    type: OrgUnitType
    code: str
    name: str
    phone_number: str | None
    working_hours: list[WorkingHourIntervalSchema]
    status: OrgUnitPublicStatus
    opening_date: date | None

    @classmethod
    def from_dto(cls, item) -> PublicLocationUnitSchema:
        return cls(
            id=item.id,
            type=item.type,
            code=item.code,
            name=item.name,
            phone_number=item.phone_number,
            working_hours=[
                WorkingHourIntervalSchema.model_validate(interval)
                for interval in item.working_hours
            ],
            status=item.public_status,
            opening_date=item.opening_date,
        )


class PublicLocationSchema(BaseModel):
    key: str
    name: str
    address: str | None
    latitude: float | None
    longitude: float | None
    units: list[PublicLocationUnitSchema]

    @classmethod
    def from_dto(cls, item: PublicLocation) -> PublicLocationSchema:
        return cls(
            key=item.key,
            name=item.name,
            address=item.address,
            latitude=item.latitude,
            longitude=item.longitude,
            units=[
                PublicLocationUnitSchema.from_dto(unit) for unit in item.units
            ],
        )
