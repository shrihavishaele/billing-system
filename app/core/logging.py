from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from app.core.request_id import get_request_id


class JsonFormatter(logging.Formatter):
	def format(self, record: logging.LogRecord) -> str:
		request_id = get_request_id()
		payload: dict[str, Any] = {
			"timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
			"level": (record.levelname or "").strip(),
			"logger": record.name,
			"request_id": request_id,
			"message": record.getMessage(),
			"module": record.module,
			"func": record.funcName,
			"line": record.lineno,
		}

		if record.exc_info:
			payload["exception"] = self.formatException(record.exc_info)
		if record.stack_info:
			payload["stack"] = self.formatStack(record.stack_info)

		return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def configure_logging(*, level: str = "INFO") -> None:
	"""Configure application-wide structured logging.

	- JSON logs to stdout
	- Controls root + uvicorn loggers
	- Safe to call multiple times (replaces handlers)
	"""
	level_name = (level or "INFO").strip().upper()
	level_value = logging.getLevelName(level_name)
	if not isinstance(level_value, int):
		level_value = logging.INFO

	handler = logging.StreamHandler(sys.stdout)
	handler.setFormatter(JsonFormatter())

	root = logging.getLogger()
	root.handlers.clear()
	root.setLevel(level_value)
	root.addHandler(handler)

	# Keep uvicorn logs consistent and avoid double-logging.
	for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
		logger = logging.getLogger(name)
		logger.handlers.clear()
		logger.setLevel(level_value)
		logger.propagate = True

	logging.captureWarnings(True)
