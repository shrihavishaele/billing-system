from __future__ import annotations

from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Numeric, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.base import SoftDeleteMixin, TimestampMixin
from app.db.types import MONEY


class InvoiceItem(Base, TimestampMixin, SoftDeleteMixin):
	__tablename__ = "invoice_items"
	__table_args__ = (
		Index("ix_invoice_items_invoice_id", "invoice_id"),
		Index("ix_invoice_items_batch_id", "batch_id"),
		CheckConstraint("quantity >= 0", name="ck_invoice_items_quantity_non_negative"),
		CheckConstraint("free_quantity >= 0", name="ck_invoice_items_free_quantity_non_negative"),
		CheckConstraint("unit_price >= 0", name="ck_invoice_items_unit_price_non_negative"),
		CheckConstraint("line_total >= 0", name="ck_invoice_items_line_total_non_negative"),
	)

	id: Mapped[int] = mapped_column(primary_key=True)
	invoice_id: Mapped[int] = mapped_column(
		ForeignKey("invoices.id"),
		nullable=False,
	)
	batch_id: Mapped[int] = mapped_column(
		ForeignKey("batches.id"),
		nullable=False,
	)
	quantity: Mapped[int] = mapped_column(nullable=False)
	free_quantity: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
	unit_price: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
	gst_percent: Mapped[Decimal] = mapped_column(
		Numeric(5, 2), nullable=False, server_default=text("5.00")
	)
	discount_percent: Mapped[Decimal] = mapped_column(
		Numeric(5, 2), nullable=False, server_default=text("0.00")
	)
	taxable_amount: Mapped[Decimal] = mapped_column(
		MONEY, nullable=False, server_default=text("0.00")
	)
	gst_amount: Mapped[Decimal] = mapped_column(
		MONEY, nullable=False, server_default=text("0.00")
	)
	line_total: Mapped[Decimal] = mapped_column(MONEY, nullable=False)

	invoice = relationship("Invoice", back_populates="items")
	batch = relationship("Batch")
