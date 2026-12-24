from myasnaya_derevnya.core.types.permission import Permission

POS_SOURCE_READ = Permission(
    code="pos.source_read", description="Просмотр источников продаж DoKa"
)

POS_SOURCE_MANAGE = Permission(
    code="pos.source_manage",
    description="Управление источниками DoKa и ключами агентов",
)

POS_RECEIPT_READ = Permission(
    code="pos.receipt_read", description="Просмотр чеков DoKa"
)

POS_RECEIPT_MANAGE = Permission(
    code="pos.receipt_manage",
    description="Сопоставление и проведение чеков DoKa",
)


POS_MANUAL_SALE_READ = Permission(
    code="pos.manual_sale_read",
    description="Просмотр продаж ручной кассы",
)

POS_MANUAL_SALE_MANAGE = Permission(
    code="pos.manual_sale_manage",
    description="Проведение и отмена продаж ручной кассы",
)
