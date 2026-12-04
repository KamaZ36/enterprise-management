"""nomenclature stock tracking

Вода, лёд и подобные расходники не лежат на складе: они поступают из
водопровода и сразу уходят в производство. Признак ``is_stock_tracked``
выключает для номенклатуры складской учёт, а ``cost_price`` задаёт цену
за единицу, по которой её стоимость попадает в себестоимость.

Revision ID: c9d0e1f2a3b4
Revises: a7b8c9d0e1f2
Create Date: 2026-12-05 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9d0e1f2a3b4"
down_revision: str | Sequence[str] | None = "a7b8c9d0e1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "catalog"


def upgrade() -> None:
    op.add_column(
        "nomenclatures",
        sa.Column(
            "is_stock_tracked",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        schema=SCHEMA,
    )
    op.add_column(
        "nomenclatures",
        sa.Column("cost_price", sa.BigInteger(), nullable=True),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_nomenclatures_cost_price_non_negative",
        "nomenclatures",
        "cost_price IS NULL OR cost_price >= 0",
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_nomenclatures_cost_price_non_negative",
        "nomenclatures",
        type_="check",
        schema=SCHEMA,
    )
    op.drop_column("nomenclatures", "cost_price", schema=SCHEMA)
    op.drop_column("nomenclatures", "is_stock_tracked", schema=SCHEMA)
