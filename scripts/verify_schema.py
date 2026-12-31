from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import create_engine, text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
	sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings


def main() -> None:
	settings = get_settings()
	engine = create_engine(settings.DATABASE_URL)

	with engine.connect() as conn:
		tables = conn.execute(
			text(
				"""
				select tablename
				from pg_tables
				where schemaname = 'public'
				  and tablename in (
					'users',
					'products',
					'batches',
					'customers',
					'invoices',
					'invoice_items'
				  )
				order by tablename
				"""
			)
		).fetchall()
		print("tables:", tables)

		indexes = conn.execute(
			text(
				"""
				select tablename, indexname
				from pg_indexes
				where schemaname = 'public'
				  and tablename in (
					'users',
					'products',
					'batches',
					'customers',
					'invoices',
					'invoice_items'
				  )
				order by tablename, indexname
				"""
			)
		).fetchall()
		print("indexes:", indexes)

		constraints = conn.execute(
			text(
				"""
				select
					conrelid::regclass::text as table_name,
					conname,
					contype
				from pg_constraint
				where conrelid::regclass::text in (
					'users',
					'products',
					'batches',
					'customers',
					'invoices',
					'invoice_items'
				)
				order by 1, 2
				"""
			)
		).fetchall()
		print("constraints:", constraints)


if __name__ == "__main__":
	main()
