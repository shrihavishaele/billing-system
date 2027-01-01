from __future__ import annotations

import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings


settings = get_settings()

_is_serverless = bool(os.getenv("VERCEL")) or (
	os.getenv("DB_NULL_POOL", "").strip().lower() in {"1", "true", "yes"}
)
_db_url = settings.DATABASE_URL or ""

_engine_kwargs: dict[str, object] = {"pool_pre_ping": True}
if _is_serverless:
	_engine_kwargs["poolclass"] = NullPool
if ":6543" in _db_url:
	# Supabase Transaction Pooler (PgBouncer) requires disabling psycopg3 prepared statements.
	_engine_kwargs["connect_args"] = {"prepare_threshold": None}

engine = create_engine(_db_url, **_engine_kwargs)

SessionLocal = sessionmaker(
	bind=engine,
	autocommit=False,
	autoflush=False,
	expire_on_commit=False,
	class_=Session,
)


def get_db() -> Generator[Session, None, None]:
	db = SessionLocal()
	try:
		yield db
	finally:
		db.close()
