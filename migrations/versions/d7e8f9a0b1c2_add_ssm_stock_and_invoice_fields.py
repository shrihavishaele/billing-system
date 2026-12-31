"""add ssm stock and invoice fields

Revision ID: d7e8f9a0b1c2
Revises: c4c8f0e1a2b3
Create Date: 2026-12-11

"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "d7e8f9a0b1c2"
down_revision = "c4c8f0e1a2b3"
branch_labels = None
depends_on = None


def upgrade() -> None:
	# Customers
	op.add_column(
		"customers",
		sa.Column(
			"default_discount_percent",
			sa.Numeric(5, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
	)
	op.add_column(
		"customers",
		sa.Column("notes", sa.String(length=512), nullable=True),
	)

	# Products
	op.add_column("products", sa.Column("division", sa.String(length=64), nullable=True))
	op.add_column("products", sa.Column("hsn", sa.String(length=32), nullable=True))
	op.add_column("products", sa.Column("pack", sa.String(length=32), nullable=True))
	op.add_column("products", sa.Column("mfg", sa.String(length=64), nullable=True))
	op.add_column(
		"products",
		sa.Column(
			"gst_percent",
			sa.Numeric(5, 2),
			nullable=False,
			server_default=sa.text("5.00"),
		),
	)
	op.create_index("ix_products_division", "products", ["division"])

	# Batches
	op.add_column("batches", sa.Column("received_date", sa.Date(), nullable=True))
	op.add_column(
		"batches",
		sa.Column("opening_qty", sa.Integer(), nullable=False, server_default=sa.text("0")),
	)
	op.add_column("batches", sa.Column("mrp", sa.Numeric(12, 2), nullable=True))
	op.add_column("batches", sa.Column("new_mrp", sa.Numeric(12, 2), nullable=True))
	op.add_column("batches", sa.Column("ptr", sa.Numeric(12, 2), nullable=True))
	op.add_column("batches", sa.Column("cp", sa.Numeric(12, 2), nullable=True))
	op.add_column("batches", sa.Column("net_cost", sa.Numeric(12, 2), nullable=True))
	op.add_column("batches", sa.Column("gst_percent", sa.Numeric(5, 2), nullable=True))

	# Invoices
	op.add_column("invoices", sa.Column("invoice_number", sa.String(length=32), nullable=True))
	op.add_column(
		"invoices",
		sa.Column(
			"invoice_date",
			sa.Date(),
			nullable=False,
			server_default=sa.text("CURRENT_DATE"),
		),
	)
	op.add_column(
		"invoices",
		sa.Column(
			"adjust_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
	)
	op.add_column(
		"invoices",
		sa.Column(
			"subtotal_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
	)
	op.add_column(
		"invoices",
		sa.Column(
			"gst_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
	)
	op.add_column(
		"invoices",
		sa.Column(
			"cgst_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
	)
	op.add_column(
		"invoices",
		sa.Column(
			"sgst_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
	)
	op.create_index("ix_invoices_invoice_number", "invoices", ["invoice_number"], unique=True)

	# Invoice items
	op.add_column(
		"invoice_items",
		sa.Column("free_quantity", sa.Integer(), nullable=False, server_default=sa.text("0")),
	)
	op.add_column(
		"invoice_items",
		sa.Column(
			"gst_percent",
			sa.Numeric(5, 2),
			nullable=False,
			server_default=sa.text("5.00"),
		),
	)
	op.add_column(
		"invoice_items",
		sa.Column(
			"discount_percent",
			sa.Numeric(5, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
	)
	op.add_column(
		"invoice_items",
		sa.Column(
			"taxable_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
	)
	op.add_column(
		"invoice_items",
		sa.Column(
			"gst_amount",
			sa.Numeric(12, 2),
			nullable=False,
			server_default=sa.text("0.00"),
		),
	)
	op.create_check_constraint(
		"ck_invoice_items_free_quantity_non_negative",
		"invoice_items",
		"free_quantity >= 0",
	)


def downgrade() -> None:
	op.drop_constraint(
		"ck_invoice_items_free_quantity_non_negative",
		"invoice_items",
		type_="check",
	)
	op.drop_column("invoice_items", "gst_amount")
	op.drop_column("invoice_items", "taxable_amount")
	op.drop_column("invoice_items", "discount_percent")
	op.drop_column("invoice_items", "gst_percent")
	op.drop_column("invoice_items", "free_quantity")

	op.drop_index("ix_invoices_invoice_number", table_name="invoices")
	op.drop_column("invoices", "sgst_amount")
	op.drop_column("invoices", "cgst_amount")
	op.drop_column("invoices", "gst_amount")
	op.drop_column("invoices", "subtotal_amount")
	op.drop_column("invoices", "adjust_amount")
	op.drop_column("invoices", "invoice_date")
	op.drop_column("invoices", "invoice_number")

	op.drop_column("batches", "gst_percent")
	op.drop_column("batches", "net_cost")
	op.drop_column("batches", "cp")
	op.drop_column("batches", "ptr")
	op.drop_column("batches", "new_mrp")
	op.drop_column("batches", "mrp")
	op.drop_column("batches", "opening_qty")
	op.drop_column("batches", "received_date")

	op.drop_index("ix_products_division", table_name="products")
	op.drop_column("products", "gst_percent")
	op.drop_column("products", "mfg")
	op.drop_column("products", "pack")
	op.drop_column("products", "hsn")
	op.drop_column("products", "division")

	op.drop_column("customers", "notes")
	op.drop_column("customers", "default_discount_percent")
