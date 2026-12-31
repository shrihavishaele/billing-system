from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SchemaBase(BaseModel):
	model_config = ConfigDict(from_attributes=True)


class IDSchema(SchemaBase):
	id: int


class TimestampSchema(SchemaBase):
	created_at: datetime
	updated_at: datetime


class IDTimestampSchema(IDSchema, TimestampSchema):
	pass
