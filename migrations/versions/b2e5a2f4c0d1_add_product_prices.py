"""add product prices

Revision ID: b2e5a2f4c0d1
Revises: 9f2a1d6b4c2a
Create Date: 2025-12-22

"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "b2e5a2f4c0d1"
down_revision = "9f2a1d6b4c2a"
branch_labels = None
depends_on = None


def upgrade() -> None:
	op.add_column("products", sa.Column("mrp", sa.Numeric(precision=12, scale=2), nullable=True))
	op.add_column(
		"products",
		sa.Column("purchase_price", sa.Numeric(precision=12, scale=2), nullable=True),
	)

	op.create_check_constraint("ck_products_mrp_non_negative", "products", "mrp IS NULL OR mrp >= 0")
	op.create_check_constraint(
		"ck_products_purchase_price_non_negative",
		"products",
		"purchase_price IS NULL OR purchase_price >= 0",
	)


def downgrade() -> None:
	op.drop_constraint("ck_products_purchase_price_non_negative", "products", type_="check")
	op.drop_constraint("ck_products_mrp_non_negative", "products", type_="check")
	op.drop_column("products", "purchase_price")
	op.drop_column("products", "mrp")
