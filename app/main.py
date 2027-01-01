import logging
import os

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from alembic.runtime.migration import MigrationContext
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1 import api_router
from app.api.debug import router as debug_router
from app.core.config import get_settings
from app.core.background import build_daily_sales_report_runner
from app.core.logging import configure_logging
from app.core.middleware import RequestIdMiddleware, SecurityHeadersMiddleware
from app.db.session import SessionLocal
from app.db.models.user import User


settings = get_settings()

configure_logging(level=settings.LOG_LEVEL)

app = FastAPI(
	title=settings.APP_NAME,
	version=settings.APP_VERSION,
	debug=False,
	docs_url=None if settings.ENV == "production" else "/docs",
	redoc_url=None if settings.ENV == "production" else "/redoc",
	openapi_url=None if settings.ENV == "production" else "/openapi.json",
)

app.add_middleware(
	CORSMiddleware,
	allow_origins=settings.CORS_ALLOW_ORIGINS,
	allow_credentials=False,
	allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
	allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)

app.add_middleware(RequestIdMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

logger = logging.getLogger(__name__)


def _startup_bootstrap_admin_user() -> None:
	if not getattr(settings, "BOOTSTRAP_ADMIN_ENABLED", True):
		return

	# Warn loudly if running in production with default or weak bootstrap credentials.
	if settings.ENV == "production":
		pw = settings.BOOTSTRAP_ADMIN_PASSWORD or ""
		if settings.BOOTSTRAP_ADMIN_EMAIL == "admin@example.com" or pw == "admin123" or len(pw) < 12:
			logger.warning(
				"bootstrap_admin_using_weak_or_default_credentials",
				extra={"email": settings.BOOTSTRAP_ADMIN_EMAIL, "password_len": len(pw)},
			)

	try:
		from app.services.auth_service import bootstrap_single_admin_if_empty

		with SessionLocal() as db:
			created = bootstrap_single_admin_if_empty(
				db,
				email=settings.BOOTSTRAP_ADMIN_EMAIL,
				password=settings.BOOTSTRAP_ADMIN_PASSWORD,
			)
			if created is not None:
				logger.info(
					"bootstrap_admin_created",
					extra={"user_id": created.id, "email": created.email, "role": created.role},
				)
	except Exception:
		# Never fail startup because of bootstrap.
		logger.exception("bootstrap_admin_failed")


def _startup_validate_or_die() -> None:
	"""Fail-fast startup validation.

	Requirements:
	- Verify DB connection
	- Log current Alembic version
	- Log environment (dev/prod)
	- Fail startup if DB unreachable
	"""
	logger.info("startup_environment", extra={"env": settings.ENV})
	try:
		with SessionLocal() as db:
			# DB connectivity
			db.execute(text("SELECT 1"))

			# Alembic revision in DB (best-effort; should not block startup)
			try:
				conn = db.connection()
				ctx = MigrationContext.configure(conn)
				rev = ctx.get_current_revision()
				logger.info("startup_alembic_revision", extra={"revision": rev or "unknown"})
			except Exception:
				logger.info("startup_alembic_revision", extra={"revision": "unknown"})
	except Exception as exc:
		logger.exception("startup_db_unreachable")
		raise RuntimeError("Startup failed: database unreachable") from exc


@app.on_event("startup")

def _startup() -> None:
	is_vercel = bool(os.getenv("VERCEL"))
	if not is_vercel:
		_startup_validate_or_die()
		_startup_bootstrap_admin_user()
	if settings.DAILY_SALES_REPORT_ENABLED and not is_vercel:
		runner = build_daily_sales_report_runner(settings)
		app.state.daily_sales_report_runner = runner
		runner.start()


@app.on_event("shutdown")
def _stop_background_tasks() -> None:
	runner = getattr(app.state, "daily_sales_report_runner", None)
	if runner is not None:
		runner.stop()


def _error_response(
	*,
	http_status: int,
	error: str,
	message: str,
	headers: dict[str, str] | None = None,
) -> JSONResponse:
	return JSONResponse(
		status_code=http_status,
		content={"error": error, "message": message},
		headers=headers,
	)


@app.exception_handler(RequestValidationError)
def request_validation_exception_handler(_request, exc: RequestValidationError):
	# Return structured field errors so clients can map messages per input.
	# Keys use dotted-path notation (e.g. "items.0.quantity").
	field_errors: dict[str, str] = {}
	for err in exc.errors():
		loc = err.get("loc")
		msg = err.get("msg")
		if not isinstance(loc, (list, tuple)) or not loc:
			continue
		if not isinstance(msg, str) or not msg:
			continue
		# Typical loc examples:
		# ("body", "customer_id")
		# ("body", "items", 0, "quantity")
		# ("path", "invoice_id")
		parts = [str(p) for p in loc if p not in ("body", "query", "path", "header")]
		if not parts:
			continue
		key = ".".join(parts)
		# Keep first message per key (avoid noisy overwrites)
		field_errors.setdefault(key, msg)

	return JSONResponse(
		status_code=422,
		content={
			"error": "VALIDATION_ERROR",
			"message": "Validation error",
			"fields": field_errors or None,
		},
	)


@app.exception_handler(StarletteHTTPException)
def http_exception_handler(request, exc: StarletteHTTPException):
	# If routes raised HTTPException(detail={error,message}), emit it directly.
	if isinstance(exc.detail, dict) and set(exc.detail.keys()) >= {"error", "message"}:
		return _error_response(
			http_status=exc.status_code,
			error=str(exc.detail.get("error")),
			message=str(exc.detail.get("message")),
			headers=getattr(exc, "headers", None),
		)

	# Otherwise, normalize to our contract.
	if exc.status_code >= 500:
		# Never leak internal details for server errors.
		logger.warning(
			"http_exception_5xx",
			extra={"status_code": exc.status_code, "path": getattr(request, "url", None) and str(request.url)},
		)
		msg = "Internal error"
	else:
		msg = exc.detail if isinstance(exc.detail, str) else "Request error"
	if exc.status_code == 401:
		error = "UNAUTHORIZED"
	elif exc.status_code == 403:
		error = "FORBIDDEN"
	elif exc.status_code == 429:
		error = "TOO_MANY_REQUESTS"
	else:
		error = "INTERNAL_ERROR" if exc.status_code >= 500 else "VALIDATION_ERROR"
	return _error_response(
		http_status=exc.status_code,
		error=error,
		message=str(msg),
		headers=getattr(exc, "headers", None),
	)


@app.exception_handler(Exception)
def unhandled_exception_handler(request, exc: Exception):
	logger.exception(
		"unhandled_exception",
		extra={"path": getattr(request, "url", None) and str(request.url)},
	)
	return _error_response(
		http_status=500,
		error="INTERNAL_ERROR",
		message="Internal error",
	)


# Service-layer exception mapping (imported after app is created).
from app.services.billing_service import (  # noqa: E402
	BusinessRuleViolation,
	NotFoundError,
	ValidationError,
)
from app.services.customer_service import (  # noqa: E402
	CustomerNotFoundError,
	CustomerValidationError,
)


@app.exception_handler(ValidationError)
def billing_validation_exception_handler(_request, exc: ValidationError):
	return _error_response(http_status=422, error="VALIDATION_ERROR", message=str(exc))


@app.exception_handler(NotFoundError)
def billing_not_found_exception_handler(_request, exc: NotFoundError):
	return _error_response(http_status=404, error="NOT_FOUND", message=str(exc))


@app.exception_handler(BusinessRuleViolation)
def billing_business_rule_exception_handler(_request, exc: BusinessRuleViolation):
	return _error_response(http_status=409, error="BUSINESS_RULE_VIOLATION", message=str(exc))


@app.exception_handler(CustomerValidationError)
def customer_validation_exception_handler(_request, exc: CustomerValidationError):
	return _error_response(http_status=422, error="VALIDATION_ERROR", message=str(exc))


@app.exception_handler(CustomerNotFoundError)
def customer_not_found_exception_handler(_request, exc: CustomerNotFoundError):
	return _error_response(http_status=404, error="NOT_FOUND", message=str(exc))

app.include_router(api_router)

# DEBUG endpoints are only available outside production.
if settings.ENV != "production":
	app.include_router(debug_router)


@app.get("/health")
def health() -> dict[str, object]:
	"""Health check endpoint.

	- Returns 200 when the API and database are healthy
	- Returns 503 when the database check fails
	"""
	try:
		with SessionLocal() as db:
			db.execute(text("SELECT 1"))
		return {
			"status": "ok",
			"database": "ok",
			"version": settings.APP_VERSION,
		}
	except Exception:
		logger.warning("health_check_failed", exc_info=True)
		return JSONResponse(
			status_code=503,
			content={
				"status": "degraded",
				"database": "down",
				"version": settings.APP_VERSION,
			},
		)
