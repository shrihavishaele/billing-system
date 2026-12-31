from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, Numeric, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.base import SoftDeleteMixin, TimestampMixin


class Batch(Base, TimestampMixin, SoftDeleteMixin):
	__tablename__ = "batches"
	__table_args__ = (
		UniqueConstraint("product_id", "batch_number", name="uq_batches_product_batch_number"),
		CheckConstraint("quantity >= 0", name="ck_batches_quantity_non_negative"),
	)

	id: Mapped[int] = mapped_column(primary_key=True)
	product_id: Mapped[int] = mapped_column(
		ForeignKey("products.id"),
		nullable=False,
	)
	batch_number: Mapped[str] = mapped_column(nullable=False)
	expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
	quantity: Mapped[int] = mapped_column(nullable=False)
	received_date: Mapped[date | None] = mapped_column(Date, nullable=True)
	opening_qty: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
	mrp: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
	new_mrp: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
	ptr: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
	cp: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
	net_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
	gst_percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)

	product = relationship("Product")
