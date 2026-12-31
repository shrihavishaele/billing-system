from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.rate_limit import SlidingWindowRateLimiter, get_client_ip
from app.db.session import get_db
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.error import ErrorResponse
from app.services.auth_service import (
	AuthValidationError,
	InvalidCredentialsError,
	UserInactiveError,
	UserAlreadyExistsError,
	login,
	issue_access_token,
	register_staff_user,
)


router = APIRouter(prefix="/auth", tags=["auth"])

_login_ip_limiter = SlidingWindowRateLimiter(max_attempts=20, window_seconds=60)
_login_fail_limiter = SlidingWindowRateLimiter(max_attempts=5, window_seconds=300)
_register_ip_limiter = SlidingWindowRateLimiter(max_attempts=5, window_seconds=300)


def _raise_api_error(
	*,
	code: str,
	message: str,
	http_status: int,
	headers: dict[str, str] | None = None,
) -> None:
	raise HTTPException(
		status_code=http_status,
		detail={"error": code, "message": message},
		headers=headers,
	)


@router.post(
	"/login",
	response_model=TokenResponse,
	status_code=status.HTTP_200_OK,
	responses={
		401: {"model": ErrorResponse},
		403: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		429: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def login_route(request: Request, payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
	"""Login endpoint that returns a JWT access token."""
	ip = get_client_ip(request)
	ip_allowed, ip_retry = _login_ip_limiter.hit(ip)
	if not ip_allowed:
		_raise_api_error(
			code="TOO_MANY_REQUESTS",
			message="Too many login attempts. Please try again later.",
			http_status=status.HTTP_429_TOO_MANY_REQUESTS,
			headers={"Retry-After": str(ip_retry)},
		)

	acct_key = f"{ip}:{str(payload.email).strip().lower()}"
	acct_allowed, acct_retry = _login_fail_limiter.check(acct_key)
	if not acct_allowed:
		_raise_api_error(
			code="TOO_MANY_REQUESTS",
			message="Too many failed login attempts. Please try again later.",
			http_status=status.HTTP_429_TOO_MANY_REQUESTS,
			headers={"Retry-After": str(acct_retry)},
		)

	try:
		token = login(db, email=str(payload.email), password=payload.password)
		_login_fail_limiter.reset(acct_key)
		return TokenResponse(access_token=token)
	except AuthValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except InvalidCredentialsError:
		_login_fail_limiter.hit(acct_key)
		_raise_api_error(
			code="UNAUTHORIZED",
			message="Invalid credentials",
			http_status=status.HTTP_401_UNAUTHORIZED,
			headers={"WWW-Authenticate": "Bearer"},
		)
	except UserInactiveError:
		_raise_api_error(
			code="FORBIDDEN",
			message="User is inactive",
			http_status=status.HTTP_403_FORBIDDEN,
		)
	except Exception:
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)


@router.post(
	"/register",
	response_model=TokenResponse,
	status_code=status.HTTP_201_CREATED,
	responses={
		401: {"model": ErrorResponse},
		403: {"model": ErrorResponse},
		409: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		429: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def register_route(
	request: Request,
	payload: RegisterRequest,
	db: Session = Depends(get_db),
	authorization: str | None = Header(default=None, alias="Authorization"),
) -> TokenResponse:
	"""Register a new STAFF user.

	Security:
	- Self-registration never grants admin.
	- When ALLOW_SELF_REGISTRATION is False (default), requires an authenticated admin.
	"""
	ip = get_client_ip(request)
	reg_allowed, reg_retry = _register_ip_limiter.hit(ip)
	if not reg_allowed:
		_raise_api_error(
			code="TOO_MANY_REQUESTS",
			message="Too many registration attempts. Please try again later.",
			http_status=status.HTTP_429_TOO_MANY_REQUESTS,
			headers={"Retry-After": str(reg_retry)},
		)

	settings = get_settings()
	if not settings.ALLOW_SELF_REGISTRATION:
		if not authorization:
			_raise_api_error(
				code="FORBIDDEN",
				message="Self-registration is disabled. Only an administrator can create staff accounts.",
				http_status=status.HTTP_403_FORBIDDEN,
			)
		current_user = get_current_user(db=db, authorization=authorization)
		role = (getattr(current_user, "role", "") or "").strip().lower()
		if role != "admin":
			_raise_api_error(
				code="FORBIDDEN",
				message="Self-registration is disabled. Only an administrator can create staff accounts.",
				http_status=status.HTTP_403_FORBIDDEN,
			)

	try:
		user = register_staff_user(db, email=str(payload.email), password=payload.password)
		return TokenResponse(access_token=issue_access_token(user=user))
	except AuthValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except UserAlreadyExistsError as e:
		_raise_api_error(
			code="BUSINESS_RULE_VIOLATION",
			message=str(e),
			http_status=status.HTTP_409_CONFLICT,
		)
	except Exception:
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)
