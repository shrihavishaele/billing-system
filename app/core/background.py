from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

from app.core.config import Settings
from app.db.session import SessionLocal
from app.services.reporting_service import generate_daily_sales_summary, write_daily_sales_report


logger = logging.getLogger(__name__)


def _parse_hhmm(value: str) -> tuple[int, int]:
	text = (value or "").strip()
	parts = text.split(":")
	if len(parts) != 2:
		raise ValueError("time must be in HH:MM format")
	hour = int(parts[0])
	minute = int(parts[1])
	if not (0 <= hour <= 23 and 0 <= minute <= 59):
		raise ValueError("time must be a valid 24h HH:MM")
	return hour, minute


def _next_run_at_local(hhmm: str, *, now: datetime | None = None) -> datetime:
	now = now or datetime.now().astimezone()
	hour, minute = _parse_hhmm(hhmm)

	tz = now.tzinfo
	assert tz is not None

	today_run = datetime.combine(now.date(), time(hour=hour, minute=minute), tzinfo=tz)
	if now < today_run:
		return today_run
	return today_run + timedelta(days=1)


@dataclass
class DailySalesReportRunner:
	report_time: str
	reports_dir: Path

	_stop: threading.Event = threading.Event()
	_thread: threading.Thread | None = None

	def start(self) -> None:
		if self._thread is not None and self._thread.is_alive():
			return
		self._stop = threading.Event()
		self._thread = threading.Thread(target=self._run_loop, name="daily-sales-report", daemon=True)
		self._thread.start()

	def stop(self, *, timeout_seconds: float = 2.0) -> None:
		self._stop.set()
		if self._thread is not None:
			self._thread.join(timeout=timeout_seconds)

	def _run_loop(self) -> None:
		logger.info("daily_sales_report_runner_started", extra={"report_time": self.report_time})
		while not self._stop.is_set():
			now = datetime.now().astimezone()
			try:
				next_run = _next_run_at_local(self.report_time, now=now)
			except Exception:
				logger.exception("daily_sales_report_invalid_time", extra={"report_time": self.report_time})
				return

			wait_seconds = max(0.0, (next_run - now).total_seconds())
			if self._stop.wait(timeout=wait_seconds):
				break

			# Job runs shortly after midnight -> export previous day's summary.
			report_date = (next_run - timedelta(days=1)).date()
			try:
				self._run_once(report_date)
			except Exception:
				logger.exception("daily_sales_report_failed", extra={"report_date": report_date.isoformat()})

		logger.info("daily_sales_report_runner_stopped")

	def _run_once(self, report_date: date) -> None:
		logger.info("daily_sales_report_started", extra={"report_date": report_date.isoformat()})
		with SessionLocal() as db:
			summary = generate_daily_sales_summary(db, report_date=report_date)
			path = write_daily_sales_report(summary=summary, reports_dir=self.reports_dir)
		logger.info(
			"daily_sales_report_written",
			extra={"report_date": report_date.isoformat(), "path": str(path)},
		)


def build_daily_sales_report_runner(settings: Settings) -> DailySalesReportRunner:
	reports_dir = settings.REPORTS_DIR
	if not reports_dir.is_absolute():
		# Resolve relative to current working directory (project root when running uvicorn).
		reports_dir = Path.cwd() / reports_dir

	return DailySalesReportRunner(
		report_time=settings.DAILY_SALES_REPORT_TIME,
		reports_dir=reports_dir,
	)
