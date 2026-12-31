from __future__ import annotations

from decimal import Decimal

from pydantic import Field

from app.schemas.base import IDTimestampSchema, SchemaBase


class ProductRead(IDTimestampSchema):
	name: str
	sku: str
	mrp: Decimal | None = None
	purchase_price: Decimal | None = None
	division: str | None = None
	hsn: str | None = None
	pack: str | None = None
	mfg: str | None = None
	gst_percent: Decimal = Decimal("5.00")


class ProductCreate(SchemaBase):
	name: str = Field(min_length=1, max_length=255)
	sku: str = Field(min_length=1, max_length=64)
	mrp: Decimal | None = Field(default=None, ge=0)
	purchase_price: Decimal | None = Field(default=None, ge=0)
	division: str | None = Field(default=None, max_length=64)
	hsn: str | None = Field(default=None, max_length=32)
	pack: str | None = Field(default=None, max_length=32)
	mfg: str | None = Field(default=None, max_length=64)
	gst_percent: Decimal = Field(default=Decimal("5.00"), ge=0, le=100)


class ProductUpdate(SchemaBase):
	name: str | None = Field(default=None, min_length=1, max_length=255)
	sku: str | None = Field(default=None, min_length=1, max_length=64)
	mrp: Decimal | None = Field(default=None, ge=0)
	purchase_price: Decimal | None = Field(default=None, ge=0)
	division: str | None = Field(default=None, max_length=64)
	hsn: str | None = Field(default=None, max_length=32)
	pack: str | None = Field(default=None, max_length=32)
	mfg: str | None = Field(default=None, max_length=64)
	gst_percent: Decimal | None = Field(default=None, ge=0, le=100)
