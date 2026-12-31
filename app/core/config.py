from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
	model_config = SettingsConfigDict(
		env_file=None,
		env_file_encoding="utf-8",
		case_sensitive=True,
		env_ignore_empty=True,
		extra="ignore",
	)

	ENV: Literal["development", "production", "test"] = "development"

	APP_NAME: str = "Billing System"
	APP_VERSION: str = "0.1.0"

	LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

	# Minimal CORS config for API-only backend
	CORS_ALLOW_ORIGINS: list[str] = Field(
		default_factory=lambda: [
			"http://localhost:3000",
			"http://127.0.0.1:3000",
			"http://localhost:5173",
			"http://127.0.0.1:5173",
		],
	)

	# Phase 6: in-process daily background report (no queues)
	DAILY_SALES_REPORT_ENABLED: bool = True
	# Local time (24h) when the report job should run.
	DAILY_SALES_REPORT_TIME: str = "00:05"
	# Directory (relative to project root or absolute) where reports are written.
	REPORTS_DIR: Path = Path("reports")

	# Docker Compose / local Postgres connection pieces (optional)
	POSTGRES_DB: str = "billing_db"
	POSTGRES_USER: str = "postgres"
	POSTGRES_PASSWORD: str = "postgres"
	POSTGRES_HOST: str = "localhost"
	POSTGRES_PORT: int = 5433

	DATABASE_URL: str | None = Field(None, description="SQLAlchemy database URL")

	# Auth mode:
	# - legacy: local HS* JWTs signed by JWT_SECRET_KEY
	# - supabase: verify Supabase (GoTrue) JWTs via JWKS
	AUTH_MODE: Literal["legacy", "supabase"] = "legacy"

	# Supabase Auth settings (used when AUTH_MODE=supabase)
	SUPABASE_URL: str | None = Field(
		default=None,
		description="Supabase project URL, e.g. https://<ref>.supabase.co",
	)
	SUPABASE_JWT_AUDIENCE: str = "authenticated"
	SUPABASE_ISSUER: str | None = Field(
		default=None,
		description="JWT issuer; defaults to <SUPABASE_URL>/auth/v1 when not set",
	)
	SUPABASE_JWKS_URL: str | None = Field(
		default=None,
		description="JWKS URL; defaults to <SUPABASE_URL>/auth/v1/.well-known/jwks.json when not set",
	)
	# Claim paths checked (in order) for the application role.
	# Expected final role values: admin|staff
	SUPABASE_ROLE_CLAIM_PATHS: list[str] = Field(
		default_factory=lambda: [
			"app_metadata.role",
		],
	)

	JWT_SECRET_KEY: str | None = Field(None, min_length=32)

	@model_validator(mode="after")
	def _validate_production_settings(self) -> "Settings":
		# Normalize AUTH_MODE
		self.AUTH_MODE = (self.AUTH_MODE or "legacy").strip().lower()  # type: ignore[assignment]
		if self.AUTH_MODE not in {"legacy", "supabase"}:
			raise ValueError("AUTH_MODE must be 'legacy' or 'supabase'")

		# Allow developer-friendly configuration: if DATABASE_URL isn't set in
		# development/test, derive it from POSTGRES_* variables.
		database_url = (self.DATABASE_URL or "").strip()
		if not database_url:
			if self.ENV == "production":
				raise ValueError("DATABASE_URL must be set in production")
			postgres_db = self.POSTGRES_DB.strip()
			postgres_user = self.POSTGRES_USER.strip()
			postgres_password = self.POSTGRES_PASSWORD
			db_host = self.POSTGRES_HOST.strip()
			db_port = int(self.POSTGRES_PORT)
			self.DATABASE_URL = (
				f"postgresql+psycopg://{postgres_user}:{postgres_password}@{db_host}:{db_port}/{postgres_db}"
			)

		# Extra guard: prevent shipping with placeholder secrets.
		if self.AUTH_MODE == "legacy":
			if not isinstance(self.JWT_SECRET_KEY, str) or not self.JWT_SECRET_KEY.strip():
				raise ValueError("JWT_SECRET_KEY must be set when AUTH_MODE=legacy")
			if self.ENV == "production" and self.JWT_SECRET_KEY.strip().startswith("change_me_"):
				raise ValueError("JWT_SECRET_KEY must be set to a real secret in production")

		if self.AUTH_MODE == "supabase":
			if not isinstance(self.SUPABASE_URL, str) or not self.SUPABASE_URL.strip():
				raise ValueError("SUPABASE_URL must be set when AUTH_MODE=supabase")
			base = self.SUPABASE_URL.rstrip("/")
			if self.SUPABASE_ISSUER is None or not str(self.SUPABASE_ISSUER).strip():
				self.SUPABASE_ISSUER = f"{base}/auth/v1"
			if self.SUPABASE_JWKS_URL is None or not str(self.SUPABASE_JWKS_URL).strip():
				self.SUPABASE_JWKS_URL = f"{base}/auth/v1/.well-known/jwks.json"

		return self

	JWT_ALGORITHM: Literal[
		"HS256",
		"HS384",
		"HS512",
		"RS256",
		"RS384",
		"RS512",
		"ES256",
		"ES384",
		"ES512",
	] = "HS256"
	ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(30, ge=1)

	# Security: disable unauthenticated self-registration by default.
	# When False, only an authenticated admin can create staff accounts via POST /auth/register.
	ALLOW_SELF_REGISTRATION: bool = False

	# Upload size limit for Excel stock imports (default 5 MB).
	MAX_EXCEL_UPLOAD_BYTES: int = Field(5 * 1024 * 1024, ge=1024)

	# Bootstrap: create a single initial admin user if the users table is empty.
	# Intended for local/dev and for recovering from an empty users table.
	BOOTSTRAP_ADMIN_ENABLED: bool = True
	BOOTSTRAP_ADMIN_EMAIL: str = "admin@example.com"
	BOOTSTRAP_ADMIN_PASSWORD: str = "admin123"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
	# Separate dev/prod behavior:
	# - development/test: load .env for convenience
	# - production: do not load .env implicitly; rely on real environment
	selected_env = (os.getenv("ENV") or os.getenv("APP_ENV") or "development").strip().lower()
	if selected_env in {"development", "test"}:
		return Settings(_env_file=".env")
	return Settings(_env_file=None)
