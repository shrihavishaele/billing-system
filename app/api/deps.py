from __future__ import annotations

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.jwt import TokenExpiredError, TokenInvalidError, decode_access_token
from app.core.supabase_jwt import AuthenticatedPrincipal, SupabaseTokenInvalidError, verify_supabase_jwt
from app.db.models.user import User
from app.db.session import get_db


def _raise_unauthorized(message: str) -> None:
	raise HTTPException(
		status_code=status.HTTP_401_UNAUTHORIZED,
		detail={"error": "UNAUTHORIZED", "message": message},
		headers={"WWW-Authenticate": "Bearer"},
	)


def _raise_forbidden(message: str = "Forbidden") -> None:
	raise HTTPException(
		status_code=status.HTTP_403_FORBIDDEN,
		detail={"error": "FORBIDDEN", "message": message},
	)


def get_current_user(
	db: Session = Depends(get_db),
	authorization: str | None = Header(default=None, alias="Authorization"),
) -> User | AuthenticatedPrincipal:
	"""Extract current user from JWT access token and load from DB.

	Expected header:
	- Authorization: Bearer <token>

	Returns:
	- User ORM model (active, not deleted)
	"""
	if not authorization:
		_raise_unauthorized("Missing Authorization header")

	parts = authorization.split()
	if len(parts) != 2 or parts[0].lower() != "bearer":
		_raise_unauthorized("Invalid Authorization header")

	token = parts[1].strip()
	settings = get_settings()
	if settings.AUTH_MODE == "supabase":
		try:
			return verify_supabase_jwt(token)
		except SupabaseTokenInvalidError:
			_raise_unauthorized("Invalid token")

	try:
		payload = decode_access_token(token)
	except TokenExpiredError:
		_raise_unauthorized("Token expired")
	except TokenInvalidError:
		_raise_unauthorized("Invalid token")

	try:
		user_id = int(payload.sub)
	except ValueError:
		_raise_unauthorized("Invalid token subject")

	user = db.get(User, user_id)
	if user is None or user.is_deleted or not user.is_active:
		_raise_unauthorized("Invalid credentials")

	# Optional: ensure token role matches DB role (prevents stale/forged role escalation)
	if (user.role or "").strip().lower() != (payload.role or "").strip().lower():
		_raise_unauthorized("Invalid credentials")

	return user


def require_roles(*allowed_roles: str):
	allowed = {r.strip().lower() for r in allowed_roles if isinstance(r, str) and r.strip()}
	if not allowed:
		raise ValueError("require_roles() needs at least one role")

	def _dependency(current_user: User | AuthenticatedPrincipal = Depends(get_current_user)) -> User | AuthenticatedPrincipal:
		role = (getattr(current_user, "role", "") or "").strip().lower()
		if role not in allowed:
			_raise_forbidden()
		return current_user

	return _dependency


def require_staff_or_admin(current_user: User | AuthenticatedPrincipal = Depends(get_current_user)) -> User | AuthenticatedPrincipal:
	return require_roles("admin", "staff")(current_user)


def require_admin(current_user: User | AuthenticatedPrincipal = Depends(get_current_user)) -> User | AuthenticatedPrincipal:
	return require_roles("admin")(current_user)
