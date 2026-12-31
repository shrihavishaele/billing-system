"""add customer business details

Revision ID: 9f2a1d6b4c2a
Revises: 66b9580be77b
Create Date: 2025-12-22

"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "9f2a1d6b4c2a"
down_revision = "66b9580be77b"
branch_labels = None
depends_on = None


def upgrade() -> None:
	op.add_column("customers", sa.Column("address", sa.String(length=512), nullable=True))
	op.add_column("customers", sa.Column("gstin", sa.String(length=15), nullable=True))
	op.add_column("customers", sa.Column("dl_no_1", sa.String(length=64), nullable=True))
	op.add_column("customers", sa.Column("dl_no_2", sa.String(length=64), nullable=True))

	# Useful for lookups; not unique because duplicates can exist in real life.
	op.create_index("ix_customers_gstin", "customers", ["gstin"], unique=False)


def downgrade() -> None:
	op.drop_index("ix_customers_gstin", table_name="customers")
	op.drop_column("customers", "dl_no_2")
	op.drop_column("customers", "dl_no_1")
	op.drop_column("customers", "gstin")
	op.drop_column("customers", "address")
