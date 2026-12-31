from __future__ import annotations

from typing import Literal

from pydantic import ConfigDict

from app.schemas.base import SchemaBase


ErrorCode = Literal[
	"BUSINESS_RULE_VIOLATION",
	"VALIDATION_ERROR",
	"NOT_FOUND",
	"INTERNAL_ERROR",
]


class ErrorResponse(SchemaBase):
	model_config = ConfigDict(extra="forbid")

	error: ErrorCode
	message: str
	fields: dict[str, str] | None = None
