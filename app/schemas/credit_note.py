from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.schemas.base import IDTimestampSchema, SchemaBase
from app.schemas.invoice import GstBreakupRow


class CreditNoteItemCreate(SchemaBase):
	batch_id: int = Field(gt=0)
	quantity: Decimal = Field(gt=0)
	free_quantity: Decimal = Field(default=Decimal("0.00"), ge=0)
	gst_percent: Decimal | None = Field(default=None, ge=0, le=100)
	unit_price_override: Decimal | None = Field(default=None, ge=0)


class CreditNoteCreate(SchemaBase):
	customer_id: int = Field(gt=0)
	restock: bool = False
	reason: str | None = Field(default=None, max_length=255)
	discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0, le=100)
	adjust_amount: Decimal = Field(default=Decimal("0.00"))
	credit_note_date: date | None = None
	credit_note_number: str | None = Field(default=None, max_length=32)
	items: list[CreditNoteItemCreate] = Field(min_length=1)


class CreditNoteItemRead(IDTimestampSchema):
	credit_note_id: int
	batch_id: int
	quantity: Decimal
	free_quantity: Decimal = Decimal("0.00")
	unit_price: Decimal
	gst_percent: Decimal = Decimal("5.00")
	discount_percent: Decimal = Decimal("0.00")
	taxable_amount: Decimal = Decimal("0.00")
	gst_amount: Decimal = Decimal("0.00")
	line_total: Decimal
	product_name: str | None = None
	hsn: str | None = None
	pack: str | None = None
	mfg: str | None = None
	batch_number: str | None = None
	expiry_date: date | None = None
	mrp: Decimal | None = None
	new_mrp: Decimal | None = None


class CreditNoteRead(IDTimestampSchema):
	customer_id: int
	customer_name: str | None = None
	customer_address: str | None = None
	customer_gstin: str | None = None
	customer_dl_no_1: str | None = None
	customer_dl_no_2: str | None = None
	customer_phone: str | None = None
	credit_note_number: str | None = None
	credit_note_date: date | None = None
	status: Literal["DRAFT", "CONFIRMED", "CANCELLED"]
	restock: bool = False
	reason: str | None = None
	discount_amount: Decimal
	adjust_amount: Decimal = Decimal("0.00")
	subtotal_amount: Decimal = Decimal("0.00")
	gst_amount: Decimal = Decimal("0.00")
	cgst_amount: Decimal = Decimal("0.00")
	sgst_amount: Decimal = Decimal("0.00")
	total_amount: Decimal
	gst_breakup: list[GstBreakupRow] = Field(default_factory=list)
	items: list[CreditNoteItemRead] = Field(default_factory=list)


class CreditNoteListItemRead(IDTimestampSchema):
	customer_id: int
	customer_name: str | None = None
	credit_note_number: str | None = None
	credit_note_date: date | None = None
	status: Literal["DRAFT", "CONFIRMED", "CANCELLED"]
	restock: bool = False
	reason: str | None = None
	discount_amount: Decimal
	subtotal_amount: Decimal = Decimal("0.00")
	gst_amount: Decimal = Decimal("0.00")
	total_amount: Decimal
