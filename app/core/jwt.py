from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

from app.core.config import get_settings


class TokenError(Exception):
	pass


class TokenExpiredError(TokenError):
	pass


class TokenInvalidError(TokenError):
	pass


@dataclass(frozen=True)
class AccessTokenPayload:
	sub: str
	role: str
	exp: datetime
	iat: datetime


def create_access_token(
	*,
	sub: str,
	role: str,
	expires_in: timedelta | None = None,
) -> str:
	"""Create a signed JWT access token.

	- Uses settings.JWT_SECRET_KEY and settings.JWT_ALGORITHM
	- Adds iat/exp claims
	"""
	if not isinstance(sub, str) or not sub:
		raise ValueError("sub must be a non-empty string")
	if not isinstance(role, str) or not role:
		raise ValueError("role must be a non-empty string")

	settings = get_settings()
	now = datetime.now(timezone.utc)
	if expires_in is None:
		expires_in = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

	exp = now + expires_in
	payload = {
		"sub": sub,
		"role": role,
		"iat": int(now.timestamp()),
		"exp": int(exp.timestamp()),
	}
	return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> AccessTokenPayload:
	"""Decode and validate an access token.

	Raises:
	- TokenExpiredError
	- TokenInvalidError
	"""
	if not isinstance(token, str) or not token:
		raise TokenInvalidError("missing token")

	settings = get_settings()
	try:
		payload = jwt.decode(
			token,
			settings.JWT_SECRET_KEY,
			algorithms=[settings.JWT_ALGORITHM],
			options={
				"require_exp": True,
				"require_iat": True,
				"require_sub": True,
			},
		)
	except JWTError as e:
		msg = str(e).lower()
		if "signature has expired" in msg or "expired" in msg:
			raise TokenExpiredError("token expired") from e
		raise TokenInvalidError("invalid token") from e

	sub = payload.get("sub")
	role = payload.get("role")
	exp_raw = payload.get("exp")
	iat_raw = payload.get("iat")

	if not isinstance(sub, str) or not sub:
		raise TokenInvalidError("invalid token subject")
	if not isinstance(role, str) or not role:
		raise TokenInvalidError("invalid token role")
	if not isinstance(exp_raw, (int, float)):
		raise TokenInvalidError("invalid token exp")
	if not isinstance(iat_raw, (int, float)):
		raise TokenInvalidError("invalid token iat")

	exp = datetime.fromtimestamp(exp_raw, tz=timezone.utc)
	iat = datetime.fromtimestamp(iat_raw, tz=timezone.utc)
	return AccessTokenPayload(sub=sub, role=role, exp=exp, iat=iat)
