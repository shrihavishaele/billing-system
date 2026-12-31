from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
	sys.path.insert(0, str(PROJECT_ROOT))

from app.core.security import hash_password, verify_password


def main() -> None:
	password = "test123"
	h = hash_password(password)
	print("hash_prefix", h[:4])
	print("verify_ok", verify_password(password, h))
	print("verify_bad", verify_password("wrong", h))


if __name__ == "__main__":
	main()
