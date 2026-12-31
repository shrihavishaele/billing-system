from __future__ import annotations

from typing import Literal

from pydantic import EmailStr, Field

from app.schemas.base import SchemaBase


class LoginRequest(SchemaBase):
	email: EmailStr
	password: str = Field(min_length=1, max_length=128)


class RegisterRequest(SchemaBase):
	email: EmailStr
	password: str = Field(min_length=8, max_length=128)


class TokenResponse(SchemaBase):
	access_token: str
	token_type: Literal["bearer"] = "bearer"
