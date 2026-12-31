from __future__ import annotations

from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.base import SoftDeleteMixin, TimestampMixin
from app.db.types import MONEY


class CreditNoteItem(Base, TimestampMixin, SoftDeleteMixin):
	__tablename__ = "credit_note_items"
	__table_args__ = (
		Index("ix_credit_note_items_cn_id", "credit_note_id"),
		Index("ix_credit_note_items_batch_id", "batch_id"),
		CheckConstraint("quantity >= 0", name="ck_cn_items_quantity_non_negative"),
		CheckConstraint("free_quantity >= 0", name="ck_cn_items_free_quantity_non_negative"),
		CheckConstraint("unit_price >= 0", name="ck_cn_items_unit_price_non_negative"),
		CheckConstraint("line_total >= 0", name="ck_cn_items_line_total_non_negative"),
	)

	id: Mapped[int] = mapped_column(primary_key=True)
	credit_note_id: Mapped[int] = mapped_column(
		ForeignKey("credit_notes.id"),
		nullable=False,
	)
	batch_id: Mapped[int] = mapped_column(
		ForeignKey("batches.id"),
		nullable=False,
	)
	quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
	free_quantity: Mapped[Decimal] = mapped_column(
		Numeric(10, 2), nullable=False, server_default=text("0.00")
	)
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

	credit_note = relationship("CreditNote", back_populates="items")
	batch = relationship("Batch")
