from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.schemas.base import IDTimestampSchema, SchemaBase


class InvoiceItemCreate(SchemaBase):
	batch_id: int = Field(gt=0)
	quantity: int = Field(gt=0)
	free_quantity: int = Field(default=0, ge=0)
	gst_percent: Decimal | None = Field(default=None, ge=0, le=100)
	unit_price_override: Decimal | None = Field(default=None, ge=0)


class InvoiceCreate(SchemaBase):
	customer_id: int = Field(gt=0)
	# discount_amount is a percentage (0..100)
	discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0, le=100)
	adjust_amount: Decimal = Field(default=Decimal("0.00"))
	invoice_date: date | None = None
	invoice_number: str | None = Field(default=None, max_length=32)
	items: list[InvoiceItemCreate] = Field(min_length=1)


class InvoiceItemRead(IDTimestampSchema):
	invoice_id: int
	batch_id: int
	quantity: int
	free_quantity: int = 0
	unit_price: Decimal
	gst_percent: Decimal = Decimal("5.00")
	discount_percent: Decimal = Decimal("0.00")
	taxable_amount: Decimal = Decimal("0.00")
	gst_amount: Decimal = Decimal("0.00")
	line_total: Decimal
	# Enriched display fields for invoice view / print
	product_name: str | None = None
	hsn: str | None = None
	pack: str | None = None
	mfg: str | None = None
	batch_number: str | None = None
	expiry_date: date | None = None
	mrp: Decimal | None = None
	new_mrp: Decimal | None = None


class GstBreakupRow(SchemaBase):
	gst_percent: Decimal
	taxable_amount: Decimal
	cgst_amount: Decimal
	sgst_amount: Decimal
	gst_amount: Decimal


class InvoiceRead(IDTimestampSchema):
	customer_id: int
	customer_name: str | None = None
	customer_address: str | None = None
	customer_gstin: str | None = None
	customer_dl_no_1: str | None = None
	customer_dl_no_2: str | None = None
	customer_phone: str | None = None
	invoice_number: str | None = None
	invoice_date: date | None = None
	status: Literal["DRAFT", "CONFIRMED", "CANCELLED"]
	# discount_amount is a percentage (0..100)
	discount_amount: Decimal
	adjust_amount: Decimal = Decimal("0.00")
	subtotal_amount: Decimal = Decimal("0.00")
	gst_amount: Decimal = Decimal("0.00")
	cgst_amount: Decimal = Decimal("0.00")
	sgst_amount: Decimal = Decimal("0.00")
	total_amount: Decimal
	gst_breakup: list[GstBreakupRow] = Field(default_factory=list)
	items: list[InvoiceItemRead] = Field(default_factory=list)


class InvoiceListItemRead(IDTimestampSchema):
	customer_id: int
	customer_name: str | None = None
	invoice_number: str | None = None
	invoice_date: date | None = None
	status: Literal["DRAFT", "CONFIRMED", "CANCELLED"]
	# discount_amount is a percentage (0..100)
	discount_amount: Decimal
	subtotal_amount: Decimal = Decimal("0.00")
	gst_amount: Decimal = Decimal("0.00")
	total_amount: Decimal
