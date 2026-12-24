"""pos manual sales

Ручная (виртуальная) касса: вид источника ``manual`` в pos.sources и
разрешение движений/проведений для отмены продажи.

Revision ID: d1e2f3a4b5c6
Revises: c9d0e1f2a3b4
Create Date: 2026-12-24 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d1e2f3a4b5c6"
down_revision: str | Sequence[str] | None = "c9d0e1f2a3b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

POS_SCHEMA = "pos"
INVENTORY_SCHEMA = "inventory"

MOVEMENT_TYPES = (
    "receipt",
    "issue",
    "write_off",
    "shipment",
    "sale",
    "sale_return",
    "transfer_out",
    "transfer_in",
    "inventory_surplus",
    "inventory_shortage",
    "production_out",
    "production_in",
    "opening_balance",
)

DOCUMENT_TYPES = (
    "receipt",
    "write_off",
    "shipment",
    "transfer",
    "inventory_count",
    "production",
    "sale",
    "opening_balance",
    "sale_reversal",
)


def _values(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


def _replace_movement_constraints(
    movement_types: tuple[str, ...],
    document_types: tuple[str, ...],
) -> None:
    op.drop_constraint(
        "movement_type",
        "stock_movements",
        schema=INVENTORY_SCHEMA,
        type_="check",
    )
    op.create_check_constraint(
        "movement_type",
        "stock_movements",
        sa.text(f"movement_type IN ({_values(movement_types)})"),
        schema=INVENTORY_SCHEMA,
    )
    op.drop_constraint(
        "document_type",
        "stock_postings",
        schema=INVENTORY_SCHEMA,
        type_="check",
    )
    op.create_check_constraint(
        "document_type",
        "stock_postings",
        sa.text(f"document_type IN ({_values(document_types)})"),
        schema=INVENTORY_SCHEMA,
    )


def upgrade() -> None:
    op.add_column(
        "sources",
        sa.Column(
            "kind",
            sa.String(length=16),
            nullable=False,
            server_default="doka",
        ),
        schema=POS_SCHEMA,
    )
    op.alter_column(
        "sources",
        "doka_org_id",
        existing_type=sa.String(length=32),
        nullable=True,
        schema=POS_SCHEMA,
    )
    op.create_index(
        "uq_pos_sources_manual_org_unit",
        "sources",
        ["org_unit_id"],
        unique=True,
        schema=POS_SCHEMA,
        postgresql_where=sa.text("kind = 'manual'"),
    )

    _replace_movement_constraints(MOVEMENT_TYPES, DOCUMENT_TYPES)


def downgrade() -> None:
    manual_receipts = (
        f"SELECT r.id FROM {POS_SCHEMA}.receipts r "
        f"JOIN {POS_SCHEMA}.sources s ON s.id = r.source_id "
        f"WHERE s.kind = 'manual'"
    )
    manual_postings = (
        f"SELECT p.id FROM {INVENTORY_SCHEMA}.stock_postings p "
        f"WHERE p.document_type IN ('sale', 'sale_reversal') "
        f"AND p.document_id IN ({manual_receipts})"
    )

    # Возвращаем остатки к состоянию без ручных продаж и их отмен.
    op.execute(
        f"""
        UPDATE {INVENTORY_SCHEMA}.stock_balances AS b
        SET quantity = b.quantity - delta.quantity,
            total_value = b.total_value - delta.total_cost,
            average_unit_cost = CASE
                WHEN b.quantity - delta.quantity = 0 THEN 0
                ELSE ROUND(
                    (b.total_value - delta.total_cost)::numeric
                    / (b.quantity - delta.quantity),
                    6
                )
            END,
            updated_at = now()
        FROM (
            SELECT m.org_unit_id,
                   m.nomenclature_id,
                   SUM(m.quantity) AS quantity,
                   SUM(m.total_cost) AS total_cost
            FROM {INVENTORY_SCHEMA}.stock_movements m
            WHERE m.posting_id IN ({manual_postings})
            GROUP BY m.org_unit_id, m.nomenclature_id
        ) AS delta
        WHERE b.org_unit_id = delta.org_unit_id
          AND b.nomenclature_id = delta.nomenclature_id
        """
    )
    op.execute(
        f"""
        UPDATE {INVENTORY_SCHEMA}.stock_lot_balances AS b
        SET quantity = b.quantity - delta.quantity,
            total_value = b.total_value - delta.total_cost,
            average_unit_cost = CASE
                WHEN b.quantity - delta.quantity = 0 THEN 0
                ELSE ROUND(
                    (b.total_value - delta.total_cost)::numeric
                    / (b.quantity - delta.quantity),
                    6
                )
            END,
            updated_at = now()
        FROM (
            SELECT m.org_unit_id,
                   m.nomenclature_id,
                   m.lot_id,
                   SUM(m.quantity) AS quantity,
                   SUM(m.total_cost) AS total_cost
            FROM {INVENTORY_SCHEMA}.stock_movements m
            WHERE m.posting_id IN ({manual_postings})
              AND m.lot_id IS NOT NULL
            GROUP BY m.org_unit_id, m.nomenclature_id, m.lot_id
        ) AS delta
        WHERE b.org_unit_id = delta.org_unit_id
          AND b.nomenclature_id = delta.nomenclature_id
          AND b.lot_id = delta.lot_id
        """
    )

    op.execute(
        f"DELETE FROM {INVENTORY_SCHEMA}.stock_movements "
        f"WHERE posting_id IN ({manual_postings})"
    )
    op.execute(
        f"DELETE FROM {INVENTORY_SCHEMA}.stock_postings "
        f"WHERE document_type IN ('sale', 'sale_reversal') "
        f"AND document_id IN ({manual_receipts})"
    )
    op.execute(
        f"DELETE FROM {POS_SCHEMA}.receipts r "
        f"USING {POS_SCHEMA}.sources s "
        f"WHERE r.source_id = s.id AND s.kind = 'manual'"
    )
    op.execute(f"DELETE FROM {POS_SCHEMA}.sources WHERE kind = 'manual'")

    _replace_movement_constraints(
        tuple(value for value in MOVEMENT_TYPES if value != "sale_return"),
        tuple(value for value in DOCUMENT_TYPES if value != "sale_reversal"),
    )

    op.drop_index(
        "uq_pos_sources_manual_org_unit",
        table_name="sources",
        schema=POS_SCHEMA,
    )
    op.alter_column(
        "sources",
        "doka_org_id",
        existing_type=sa.String(length=32),
        nullable=False,
        schema=POS_SCHEMA,
    )
    op.drop_column("sources", "kind", schema=POS_SCHEMA)
