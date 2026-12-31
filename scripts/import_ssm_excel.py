from __future__ import annotations

import sys
from pathlib import Path

from app.db.session import SessionLocal
from app.services.excel_import_service import import_ssm_workbook


def main() -> None:
	if len(sys.argv) < 2:
		print("Usage: python -m scripts.import_ssm_excel <path-to-xls>")
		sys.exit(1)

	path = Path(sys.argv[1])
	if not path.exists():
		print(f"File not found: {path}")
		sys.exit(1)

	data = path.read_bytes()
	with SessionLocal() as db:
		summary = import_ssm_workbook(db, file_bytes=data, filename=path.name)
		print("Import complete:", summary)


if __name__ == "__main__":
	main()
