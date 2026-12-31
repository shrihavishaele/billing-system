from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Numeric

# Use for all money fields. Backed by exact decimal in Postgres.
# IMPORTANT: never use Float for money.
MONEY = Numeric(12, 2)

# Convenience typing alias for money values in Python code.
Money = Decimal
