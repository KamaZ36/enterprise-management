from dataclasses import dataclass
from uuid import UUID

from myasnaya_derevnya.core.errors import ConflictError, DomainError


@dataclass(slots=True, eq=False)
class CatalogDomainError(DomainError):
    def __str__(self) -> str:
        return "Ошибка модуля Catalog"


@dataclass(slots=True, eq=False)
class EmptyNameError(CatalogDomainError):
    def __str__(self) -> str:
        return "Название не может быть пустым"


@dataclass(slots=True, eq=False)
class EmptySkuError(CatalogDomainError):
    def __str__(self) -> str:
        return "Артикул (SKU) не может быть пустым"


@dataclass(slots=True, eq=False)
class InvalidGtinError(CatalogDomainError):
    gtin: str

    def __str__(self) -> str:
        return f"Некорректный формат штрихкода GTIN: '{self.gtin}'. Должен содержать 8, 13 или 14 цифр."


@dataclass(slots=True, eq=False)
class CategoryCannotBeParentOfItselfError(CatalogDomainError):
    category_id: UUID

    def __str__(self) -> str:
        return f"Циклическая зависимость: категория {self.category_id} не может быть родительской для самой себя"


@dataclass(slots=True, eq=False)
class NegativePriceValueError(CatalogDomainError):
    def __str__(self) -> str:
        return "Цена не может быть отрицательной"


@dataclass(slots=True, eq=False)
class CostPriceRequiredError(CatalogDomainError):
    def __str__(self) -> str:
        return "Для позиции без складского учёта укажите цену для себестоимости"


@dataclass(slots=True, eq=False)
class NomenclatureHasStockError(ConflictError):
    nomenclature_id: UUID

    def __str__(self) -> str:
        return (
            f"Нельзя отключить складской учёт: по номенклатуре "
            f"{self.nomenclature_id} есть остаток. Сначала спишите его"
        )


@dataclass(slots=True, eq=False)
class NomenclatureInUseError(ConflictError):
    nomenclature_id: UUID
    field: str

    def __str__(self) -> str:
        return (
            f"Нельзя изменить «{self.field}»: по номенклатуре "
            f"{self.nomenclature_id} уже двигались остатки"
        )
