"""org unit public profile

Публичные данные подразделений для сайта: часы работы, координаты,
признак показа и группировка нескольких подразделений в одну точку.

Revision ID: 9f8e7d6c5b4a
Revises: d1e2f3a4b5c6
Create Date: 2026-12-25 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "9f8e7d6c5b4a"
down_revision: str | Sequence[str] | None = "d1e2f3a4b5c6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BUSINESS_SCHEMA = "business"


def upgrade() -> None:
    op.add_column(
        "org_units",
        sa.Column(
            "working_hours",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        schema=BUSINESS_SCHEMA,
    )
    op.add_column(
        "org_units",
        sa.Column("latitude", sa.Float(), nullable=True),
        schema=BUSINESS_SCHEMA,
    )
    op.add_column(
        "org_units",
        sa.Column("longitude", sa.Float(), nullable=True),
        schema=BUSINESS_SCHEMA,
    )
    op.add_column(
        "org_units",
        sa.Column(
            "is_public",
            sa.Boolean(),
            nullable=False,
            server_default="false",
        ),
        schema=BUSINESS_SCHEMA,
    )
    op.add_column(
        "org_units",
        sa.Column(
            "public_status",
            sa.String(length=32),
            nullable=False,
            server_default="open",
        ),
        schema=BUSINESS_SCHEMA,
    )
    op.add_column(
        "org_units",
        sa.Column("opening_date", sa.Date(), nullable=True),
        schema=BUSINESS_SCHEMA,
    )
    op.add_column(
        "org_units",
        sa.Column("public_group", sa.String(length=64), nullable=True),
        schema=BUSINESS_SCHEMA,
    )
    op.add_column(
        "org_units",
        sa.Column(
            "sort_order",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        schema=BUSINESS_SCHEMA,
    )


def downgrade() -> None:
    op.drop_column("org_units", "sort_order", schema=BUSINESS_SCHEMA)
    op.drop_column("org_units", "public_group", schema=BUSINESS_SCHEMA)
    op.drop_column("org_units", "opening_date", schema=BUSINESS_SCHEMA)
    op.drop_column("org_units", "public_status", schema=BUSINESS_SCHEMA)
    op.drop_column("org_units", "is_public", schema=BUSINESS_SCHEMA)
    op.drop_column("org_units", "longitude", schema=BUSINESS_SCHEMA)
    op.drop_column("org_units", "latitude", schema=BUSINESS_SCHEMA)
    op.drop_column("org_units", "working_hours", schema=BUSINESS_SCHEMA)
