from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Index, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.base import SoftDeleteMixin, TimestampMixin


class Product(Base, TimestampMixin, SoftDeleteMixin):
	__tablename__ = "products"
	__table_args__ = (
		Index("ix_products_sku", "sku"),
		Index("ix_products_division", "division"),
	)

	id: Mapped[int] = mapped_column(primary_key=True)
	name: Mapped[str] = mapped_column(String(255), nullable=False)
	sku: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
	mrp: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
	purchase_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
	division: Mapped[str | None] = mapped_column(String(64), nullable=True)
	hsn: Mapped[str | None] = mapped_column(String(32), nullable=True)
	pack: Mapped[str | None] = mapped_column(String(32), nullable=True)
	mfg: Mapped[str | None] = mapped_column(String(64), nullable=True)
	gst_percent: Mapped[Decimal] = mapped_column(
		Numeric(5, 2), nullable=False, server_default=text("5.00")
	)
