from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.base import SoftDeleteMixin, TimestampMixin
from app.db.types import MONEY


class Invoice(Base, TimestampMixin, SoftDeleteMixin):
	__tablename__ = "invoices"
	__table_args__ = (
		Index("ix_invoices_customer_id", "customer_id"),
		Index("ix_invoices_invoice_number", "invoice_number", unique=True),
		CheckConstraint(
			"status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')",
			name="ck_invoices_status",
		),
		CheckConstraint(
			# discount_amount is stored/treated as percent (0..100)
			"discount_amount >= 0 AND discount_amount <= 100",
			name="ck_invoices_discount_amount_non_negative",
		),
	)

	id: Mapped[int] = mapped_column(primary_key=True)
	customer_id: Mapped[int] = mapped_column(
		ForeignKey("customers.id"),
		nullable=False,
	)
	invoice_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
	invoice_date: Mapped[date] = mapped_column(
		Date, nullable=False, server_default=text("CURRENT_DATE")
	)
	status: Mapped[str] = mapped_column(String(16), nullable=False)
	discount_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
	adjust_amount: Mapped[Decimal] = mapped_column(
		MONEY, nullable=False, server_default=text("0.00")
	)
	subtotal_amount: Mapped[Decimal] = mapped_column(
		MONEY, nullable=False, server_default=text("0.00")
	)
	gst_amount: Mapped[Decimal] = mapped_column(
		MONEY, nullable=False, server_default=text("0.00")
	)
	cgst_amount: Mapped[Decimal] = mapped_column(
		MONEY, nullable=False, server_default=text("0.00")
	)
	sgst_amount: Mapped[Decimal] = mapped_column(
		MONEY, nullable=False, server_default=text("0.00")
	)
	total_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)

	customer = relationship("Customer")
	items = relationship("InvoiceItem", back_populates="invoice")
