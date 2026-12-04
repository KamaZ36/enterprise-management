from uuid import UUID

from myasnaya_derevnya.core.errors import ConflictError, DomainError, NotFoundError


class ProductionDomainError(DomainError):
    def __str__(self) -> str:
        return "Ошибка правил производства"


class TechCardNotFoundError(NotFoundError):
    def __init__(self, tech_card_id: UUID) -> None:
        self._tech_card_id = tech_card_id

    def __str__(self) -> str:
        return f"Техкарта {self._tech_card_id} не найдена."


class ProductionLocationNotFoundError(NotFoundError):
    def __init__(self, org_unit_id: UUID) -> None:
        self._org_unit_id = org_unit_id

    def __str__(self) -> str:
        return f"Цех {self._org_unit_id} не найден."


class ProductionLocationTypeError(ProductionDomainError):
    def __str__(self) -> str:
        return "Производственное задание можно создать только в цехе."


class ProductionOrderNotFoundError(NotFoundError):
    def __init__(self, order_id: UUID) -> None:
        self._order_id = order_id

    def __str__(self) -> str:
        return f"Производственное задание {self._order_id} не найдено."


class ProductionOrderLineNotFoundError(NotFoundError):
    def __init__(self, line_id: UUID) -> None:
        self._line_id = line_id

    def __str__(self) -> str:
        return f"Строка производственного задания {self._line_id} не найдена."


class InvalidTechCardLineError(ProductionDomainError):
    def __init__(self, reason: str) -> None:
        self._reason = reason

    def __str__(self) -> str:
        return f"Некорректная строка техкарты: {self._reason}"


class EmptyTechCardError(ProductionDomainError):
    def __str__(self) -> str:
        return "В техкарте должны быть хотя бы один вход и хотя бы один выход."


class MainOutputRequiredError(ProductionDomainError):
    def __str__(self) -> str:
        return "В техкарте с нормой по выходу должен быть ровно один основной продукт."


class EmptyBatchError(ProductionDomainError):
    def __str__(self) -> str:
        return "Количество закладок должно быть больше нуля."


class EmptyProductionOutputError(ProductionDomainError):
    def __str__(self) -> str:
        return "Нельзя провести задание без выпуска."


class EmptyProductionInputError(ProductionDomainError):
    def __str__(self) -> str:
        return "Нельзя провести задание без списания компонентов."


class InvalidProductionLineQuantityError(ProductionDomainError):
    def __str__(self) -> str:
        return "Количество в строке задания должно быть больше нуля."


class OutputExceedsInputError(ProductionDomainError):
    def __str__(self) -> str:
        return "Выпуск больше входа: проверьте фактические количества."


class CostAllocationError(ProductionDomainError):
    def __str__(self) -> str:
        return "Сумма долей выпуска равна нулю: себестоимость разложить нечем."


class ProductionOrderNotDraftError(ConflictError):
    def __str__(self) -> str:
        return "Изменить можно только черновик производственного задания."


class ProductionOrderNotPostedError(ConflictError):
    def __str__(self) -> str:
        return "Отменить проведение можно только у проведённого задания."


class VetisReferenceRequiredError(ProductionDomainError):
    def __str__(self) -> str:
        return "Для ручного ВетИСа укажите идентификатор производственной операции."


class WrongProductionLineRoleError(ProductionDomainError):
    def __init__(self, line_id: UUID, expected_role: str) -> None:
        self._line_id = line_id
        self._expected_role = expected_role

    def __str__(self) -> str:
        return (
            f"Строка {self._line_id} не является строкой роли "
            f"'{self._expected_role}'."
        )


class MaterialCostPriceRequiredError(ProductionDomainError):
    def __init__(self, name: str) -> None:
        self._name = name

    def __str__(self) -> str:
        return (
            f"У материала «{self._name}» не задана цена для себестоимости. "
            "Заполните её в карточке номенклатуры."
        )
