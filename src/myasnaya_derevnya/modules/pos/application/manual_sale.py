from myasnaya_derevnya.modules.pos.application.dto import (
    PosManualSaleItem,
    PosManualSaleLineItem,
)
from myasnaya_derevnya.modules.pos.domain.entities.receipt import PosReceipt


def manual_sale_item(receipt: PosReceipt) -> PosManualSaleItem:
    return PosManualSaleItem(
        id=receipt.id,
        occurred_at=receipt.occurred_at,
        total_kopecks=receipt.total_kopecks,
        status=receipt.status.value,
        cashier=receipt.cashier,
        lines=tuple(
            PosManualSaleLineItem(
                nomenclature_id=line.nomenclature_id,
                nomenclature_name=line.product_name,
                quantity=line.quantity,
                price_kopecks=line.price_kopecks,
                amount_kopecks=line.amount_kopecks,
            )
            for line in receipt.lines
            if line.nomenclature_id is not None
        ),
    )
