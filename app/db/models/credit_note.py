from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.base import SoftDeleteMixin, TimestampMixin
from app.db.types import MONEY


class CreditNote(Base, TimestampMixin, SoftDeleteMixin):
	__tablename__ = "credit_notes"
	__table_args__ = (
		Index("ix_credit_notes_customer_id", "customer_id"),
		Index("ix_credit_notes_number", "credit_note_number", unique=True),
		CheckConstraint(
			"status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')",
			name="ck_credit_notes_status",
		),
		CheckConstraint(
			"discount_amount >= 0 AND discount_amount <= 100",
			name="ck_credit_notes_discount_amount_range",
		),
	)

	id: Mapped[int] = mapped_column(primary_key=True)
	customer_id: Mapped[int] = mapped_column(
		ForeignKey("customers.id"),
		nullable=False,
	)
	credit_note_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
	credit_note_date: Mapped[date] = mapped_column(
		Date, nullable=False, server_default=text("CURRENT_DATE")
	)
	status: Mapped[str] = mapped_column(String(16), nullable=False)
	restock: Mapped[bool] = mapped_column(
		Boolean, nullable=False, server_default=text("false")
	)
	reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
	discount_amount: Mapped[Decimal] = mapped_column(
		MONEY, nullable=False, server_default=text("0.00")
	)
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
	total_amount: Mapped[Decimal] = mapped_column(
		MONEY, nullable=False, server_default=text("0.00")
	)

	customer = relationship("Customer")
	items = relationship("CreditNoteItem", back_populates="credit_note")
