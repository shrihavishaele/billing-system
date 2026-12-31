from __future__ import annotations

from decimal import Decimal

from pydantic import EmailStr, Field

from app.schemas.base import IDTimestampSchema, SchemaBase


class CustomerCreate(SchemaBase):
	name: str = Field(min_length=1, max_length=255)
	phone: str | None = Field(default=None, max_length=32)
	email: EmailStr | None = None
	address: str | None = Field(default=None, max_length=512)
	gstin: str | None = Field(default=None, max_length=15)
	dl_no_1: str | None = Field(default=None, max_length=64)
	dl_no_2: str | None = Field(default=None, max_length=64)
	default_discount_percent: Decimal = Field(default=Decimal("0.00"), ge=0, le=100)
	notes: str | None = Field(default=None, max_length=512)


class CustomerRead(IDTimestampSchema):
	name: str
	phone: str | None = None
	email: EmailStr | None = None
	address: str | None = None
	gstin: str | None = None
	dl_no_1: str | None = None
	dl_no_2: str | None = None
	default_discount_percent: Decimal = Decimal("0.00")
	notes: str | None = None


class CustomerUpdate(SchemaBase):
	name: str | None = Field(default=None, min_length=1, max_length=255)
	phone: str | None = Field(default=None, max_length=32)
	email: EmailStr | None = None
	address: str | None = Field(default=None, max_length=512)
	gstin: str | None = Field(default=None, max_length=15)
	dl_no_1: str | None = Field(default=None, max_length=64)
	dl_no_2: str | None = Field(default=None, max_length=64)
	default_discount_percent: Decimal | None = Field(default=None, ge=0, le=100)
	notes: str | None = Field(default=None, max_length=512)
