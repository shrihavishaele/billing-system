from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.schemas.base import IDTimestampSchema


class BatchRead(IDTimestampSchema):
	product_id: int
	batch_number: str
	expiry_date: date
	quantity: int
	received_date: date | None = None
	opening_qty: int = 0
	mrp: Decimal | None = None
	new_mrp: Decimal | None = None
	ptr: Decimal | None = None
	cp: Decimal | None = None
	net_cost: Decimal | None = None
	gst_percent: Decimal | None = None
