"""add invoice discount amount

Revision ID: c4c8f0e1a2b3
Revises: b2e5a2f4c0d1
Create Date: 2025-12-22

"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "c4c8f0e1a2b3"
down_revision = "b2e5a2f4c0d1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "invoices",
        sa.Column(
            "discount_amount",
            sa.Numeric(precision=12, scale=2),
            nullable=False,
            server_default=sa.text("0.00"),
        ),
    )
    op.create_check_constraint(
        "ck_invoices_discount_amount_non_negative",
        "invoices",
        # Interpreted as percent (0..100)
        "discount_amount >= 0 AND discount_amount <= 100",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_invoices_discount_amount_non_negative",
        "invoices",
        type_="check",
    )
    op.drop_column("invoices", "discount_amount")
