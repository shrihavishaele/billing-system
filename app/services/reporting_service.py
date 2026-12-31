from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.invoice import Invoice


@dataclass(frozen=True)
class DailySalesSummary:
	report_date: date
	confirmed_invoices: int
	cancelled_invoices: int
	gross_sales_total: Decimal

	def to_dict(self) -> dict[str, object]:
		return {
			"report_date": self.report_date.isoformat(),
			"confirmed_invoices": self.confirmed_invoices,
			"cancelled_invoices": self.cancelled_invoices,
			"gross_sales_total": str(self.gross_sales_total.quantize(Decimal("0.01"))),
		}


def _day_bounds_utc(report_date: date) -> tuple[datetime, datetime]:
	start = datetime.combine(report_date, time.min, tzinfo=timezone.utc)
	end = start + timedelta(days=1)
	return start, end


def generate_daily_sales_summary(db: Session, *, report_date: date) -> DailySalesSummary:
	"""Generate a daily sales summary.

	Definition (simple, stable):
	- confirmed_invoices: count of invoices with status=CONFIRMED created on report_date
	- cancelled_invoices: count of invoices with status=CANCELLED created on report_date
	- gross_sales_total: sum(total_amount) for CONFIRMED invoices created on report_date

	Note: We treat `created_at` as UTC timestamps.
	"""
	start, end = _day_bounds_utc(report_date)

	confirmed_count_stmt = (
		select(func.count())
		.select_from(Invoice)
		.where(
			Invoice.created_at >= start,
			Invoice.created_at < end,
			Invoice.status == "CONFIRMED",
		)
	)
	cancelled_count_stmt = (
		select(func.count())
		.select_from(Invoice)
		.where(
			Invoice.created_at >= start,
			Invoice.created_at < end,
			Invoice.status == "CANCELLED",
		)
	)
	gross_total_stmt = (
		select(func.coalesce(func.sum(Invoice.total_amount), 0))
		.select_from(Invoice)
		.where(
			Invoice.created_at >= start,
			Invoice.created_at < end,
			Invoice.status == "CONFIRMED",
		)
	)

	confirmed_invoices = int(db.execute(confirmed_count_stmt).scalar_one())
	cancelled_invoices = int(db.execute(cancelled_count_stmt).scalar_one())
	gross_raw = db.execute(gross_total_stmt).scalar_one()
	gross_sales_total = gross_raw if isinstance(gross_raw, Decimal) else Decimal(str(gross_raw))

	return DailySalesSummary(
		report_date=report_date,
		confirmed_invoices=confirmed_invoices,
		cancelled_invoices=cancelled_invoices,
		gross_sales_total=gross_sales_total,
	)


def write_daily_sales_report(
	*,
	summary: DailySalesSummary,
	reports_dir: Path,
) -> Path:
	"""Write report JSON to disk (atomic write) and return the final path."""
	reports_dir.mkdir(parents=True, exist_ok=True)
	final_path = reports_dir / f"daily_sales_{summary.report_date.isoformat()}.json"
	tmp_path = reports_dir / f".{final_path.name}.tmp"

	payload = summary.to_dict()
	data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"

	tmp_path.write_text(data, encoding="utf-8")
	tmp_path.replace(final_path)
	return final_path
