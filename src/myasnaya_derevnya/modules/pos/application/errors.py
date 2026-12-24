from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from myasnaya_derevnya.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)


@dataclass(slots=True, eq=False)
class PosSourceNotFoundError(NotFoundError):
    source_id: UUID

    def __str__(self) -> str:
        return f"Источник продаж DoKa {self.source_id} не найден."


@dataclass(slots=True, eq=False)
class PosSourceByDokaOrgIdNotFoundError(NotFoundError):
    doka_org_id: str

    def __str__(self) -> str:
        return f"Источник DoKa с ИД {self.doka_org_id} не зарегистрирован."


@dataclass(slots=True, eq=False)
class PosSourceAlreadyExistsError(ConflictError):
    doka_org_id: str

    def __str__(self) -> str:
        return f"Источник DoKa с ИД {self.doka_org_id} уже существует."


@dataclass(slots=True, eq=False)
class ManualPosSourceAlreadyExistsError(ConflictError):
    org_unit_id: UUID

    def __str__(self) -> str:
        return f"Ручная касса для точки {self.org_unit_id} уже создана."


class PosDokaOrgIdRequiredError(ValidationError):
    def __str__(self) -> str:
        return "Для кассы DoKa нужно указать ИД организации DoKa."


@dataclass(slots=True, eq=False)
class PosAgentNotFoundError(NotFoundError):
    agent_id: UUID

    def __str__(self) -> str:
        return f"Агент сбора продаж {self.agent_id} не найден."


@dataclass(slots=True, eq=False)
class PosReceiptNotFoundError(NotFoundError):
    receipt_id: UUID

    def __str__(self) -> str:
        return f"Чек DoKa {self.receipt_id} не найден."


@dataclass(slots=True, eq=False)
class PosProductMappingNotFoundError(NotFoundError):
    mapping_id: UUID

    def __str__(self) -> str:
        return f"Сопоставление товара DoKa {self.mapping_id} не найдено."


@dataclass(slots=True, eq=False)
class NomenclatureForMappingNotFoundError(NotFoundError):
    nomenclature_id: UUID

    def __str__(self) -> str:
        return f"Номенклатура {self.nomenclature_id} не найдена."


class InvalidAgentCredentialsError(UnauthorizedError):
    def __str__(self) -> str:
        return "Неверный или отозванный ключ агента."


class MissingAgentHeadersError(UnauthorizedError):
    def __str__(self) -> str:
        return "Не передан заголовок Authorization или X-Install-Id."


@dataclass(slots=True, eq=False)
class PosSourceInactiveError(ForbiddenError):
    doka_org_id: str

    def __str__(self) -> str:
        return f"Источник продаж DoKa {self.doka_org_id} отключён."


@dataclass(slots=True, eq=False)
class PosLocationNotFoundError(ValidationError):
    org_unit_id: UUID

    def __str__(self) -> str:
        return (
            f"Подразделение {self.org_unit_id} не найдено "
            "или не является складской локацией."
        )


class EmptyReceiptsBatchError(ValidationError):
    def __str__(self) -> str:
        return "В запросе нет ни одного чека."


class TooManyReceiptsError(ValidationError):
    def __str__(self) -> str:
        return "За один запрос можно передать не более 100 чеков."


@dataclass(slots=True, eq=False)
class AgentSourceMismatchError(ForbiddenError):
    doka_org_id: str

    def __str__(self) -> str:
        return (
            f"Ключ агента выдан другому источнику DoKa, "
            f"а запрос прислан от {self.doka_org_id}."
        )


class PosSourceNotDokaError(ValidationError):
    def __str__(self) -> str:
        return "Ручная касса не поддерживает агентов и ключи DoKa."


class ManualSaleSourceInactiveError(ForbiddenError):
    def __str__(self) -> str:
        return "Ручная касса отключена."


class ManualSaleSourceUnavailableError(ConflictError):
    def __str__(self) -> str:
        return (
            "Не удалось подготовить ручную кассу для точки. "
            "Повторите попытку."
        )


class ManualSaleNoLinesError(ValidationError):
    def __str__(self) -> str:
        return "В продаже нет ни одной позиции."


@dataclass(slots=True, eq=False)
class ManualSaleItemNotSellableError(ValidationError):
    nomenclature_id: UUID

    def __str__(self) -> str:
        return (
            f"Номенклатура {self.nomenclature_id} недоступна к продаже в точке "
            "(нет цены в прайс-листе или товар в стоп-листе)."
        )


@dataclass(slots=True, eq=False)
class DuplicateManualSaleItemError(ValidationError):
    nomenclature_id: UUID

    def __str__(self) -> str:
        return f"Номенклатура {self.nomenclature_id} указана в продаже несколько раз."


@dataclass(slots=True, eq=False)
class ManualSaleInsufficientStockError(ValidationError):
    message: str

    def __str__(self) -> str:
        return f"Недостаточно остатка для продажи: {self.message}"


@dataclass(slots=True, eq=False)
class PosReceiptNotCancellableError(ValidationError):
    receipt_id: UUID
    status: str

    def __str__(self) -> str:
        return (
            f"Продажу {self.receipt_id} нельзя отменить: статус «{self.status}»."
        )


@dataclass(slots=True, eq=False)
class PosManualSaleNotFoundError(NotFoundError):
    receipt_id: UUID

    def __str__(self) -> str:
        return f"Продажа ручной кассы {self.receipt_id} не найдена."
