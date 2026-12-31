from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Index, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.base import SoftDeleteMixin, TimestampMixin


class Customer(Base, TimestampMixin, SoftDeleteMixin):
	__tablename__ = "customers"
	__table_args__ = (
		Index("ix_customers_phone", "phone"),
		Index("ix_customers_email", "email"),
		Index("ix_customers_gstin", "gstin"),
	)

	id: Mapped[int] = mapped_column(primary_key=True)
	name: Mapped[str] = mapped_column(String(255), nullable=False)
	phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
	email: Mapped[str | None] = mapped_column(String(320), nullable=True)
	address: Mapped[str | None] = mapped_column(String(512), nullable=True)
	gstin: Mapped[str | None] = mapped_column(String(15), nullable=True)
	dl_no_1: Mapped[str | None] = mapped_column(String(64), nullable=True)
	dl_no_2: Mapped[str | None] = mapped_column(String(64), nullable=True)
	default_discount_percent: Mapped[Decimal] = mapped_column(
		Numeric(5, 2), nullable=False, server_default=text("0.00")
	)
	notes: Mapped[str | None] = mapped_column(String(512), nullable=True)
