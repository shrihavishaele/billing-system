"""add credit notes

Revision ID: e1f2a3b4c5d6
Revises: d7e8f9a0b1c2
Create Date: 2026-12-12

"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "e1f2a3b4c5d6"
down_revision = "d7e8f9a0b1c2"
branch_labels = None
depends_on = None


def upgrade() -> None:
	op.create_table(
		"credit_notes",
		sa.Column("id", sa.Integer(), primary_key=True),
		sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id"), nullable=False),
		sa.Column("credit_note_number", sa.String(length=32), nullable=True),
		sa.Column(
			"credit_note_date",
			sa.Date(),
			nullable=False,
			server_default=sa.text("CURRENT_DATE"),
		),
		sa.Column("status", sa.String(length=16), nullable=False),
		sa.Column(
			"restock",
			sa.Boolean(),
			nullable=False,
			server_default=sa.text("false"),
		),
		sa.Column("reason", sa.String(length=255), nullable=True),
		sa.Column(
			"discount_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
		sa.Column(
			"adjust_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
		sa.Column(
			"subtotal_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
		sa.Column(
			"gst_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
		sa.Column(
			"cgst_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
		sa.Column(
			"sgst_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
		sa.Column(
			"total_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
		sa.Column(
			"created_at",
			sa.DateTime(timezone=True),
			nullable=False,
			server_default=sa.text("now()"),
		),
		sa.Column(
			"updated_at",
			sa.DateTime(timezone=True),
			nullable=False,
			server_default=sa.text("now()"),
		),
		sa.Column(
			"is_active",
			sa.Boolean(),
			nullable=False,
			server_default=sa.text("true"),
		),
		sa.Column(
			"is_deleted",
			sa.Boolean(),
			nullable=False,
			server_default=sa.text("false"),
		),
		sa.CheckConstraint(
			"status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')",
			name="ck_credit_notes_status",
		),
		sa.CheckConstraint(
			"discount_amount >= 0 AND discount_amount <= 100",
			name="ck_credit_notes_discount_amount_range",
		),
	)
	op.create_index("ix_credit_notes_customer_id", "credit_notes", ["customer_id"])
	op.create_index("ix_credit_notes_number", "credit_notes", ["credit_note_number"], unique=True)

	op.create_table(
		"credit_note_items",
		sa.Column("id", sa.Integer(), primary_key=True),
		sa.Column("credit_note_id", sa.Integer(), sa.ForeignKey("credit_notes.id"), nullable=False),
		sa.Column("batch_id", sa.Integer(), sa.ForeignKey("batches.id"), nullable=False),
		sa.Column("quantity", sa.Numeric(10, 2), nullable=False),
		sa.Column(
			"free_quantity",
			sa.Numeric(10, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
		sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
		sa.Column(
			"gst_percent",
			sa.Numeric(5, 2),
			nullable=False,
			server_default=sa.text("5.00"),
		),
		sa.Column(
			"discount_percent",
			sa.Numeric(5, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
		sa.Column(
			"taxable_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
		sa.Column(
			"gst_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
		sa.Column("line_total", sa.Numeric(12, 2), nullable=False),
		sa.Column(
			"created_at",
			sa.DateTime(timezone=True),
			nullable=False,
			server_default=sa.text("now()"),
		),
		sa.Column(
			"updated_at",
			sa.DateTime(timezone=True),
			nullable=False,
			server_default=sa.text("now()"),
		),
		sa.Column(
			"is_active",
			sa.Boolean(),
			nullable=False,
			server_default=sa.text("true"),
		),
		sa.Column(
			"is_deleted",
			sa.Boolean(),
			nullable=False,
			server_default=sa.text("false"),
		),
		sa.CheckConstraint("quantity >= 0", name="ck_cn_items_quantity_non_negative"),
		sa.CheckConstraint("free_quantity >= 0", name="ck_cn_items_free_quantity_non_negative"),
		sa.CheckConstraint("unit_price >= 0", name="ck_cn_items_unit_price_non_negative"),
		sa.CheckConstraint("line_total >= 0", name="ck_cn_items_line_total_non_negative"),
	)
	op.create_index("ix_credit_note_items_cn_id", "credit_note_items", ["credit_note_id"])
	op.create_index("ix_credit_note_items_batch_id", "credit_note_items", ["batch_id"])


def downgrade() -> None:
	op.drop_index("ix_credit_note_items_batch_id", table_name="credit_note_items")
	op.drop_index("ix_credit_note_items_cn_id", table_name="credit_note_items")
	op.drop_table("credit_note_items")

	op.drop_index("ix_credit_notes_number", table_name="credit_notes")
	op.drop_index("ix_credit_notes_customer_id", table_name="credit_notes")
	op.drop_table("credit_notes")
