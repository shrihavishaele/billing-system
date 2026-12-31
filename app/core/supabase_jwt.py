from __future__ import annotations

import json
import time
import urllib.request
from dataclasses import dataclass
from typing import Any

from jose import JWTError, jwk, jwt

from app.core.config import get_settings


class SupabaseAuthError(Exception):
	pass


class SupabaseTokenInvalidError(SupabaseAuthError):
	pass


@dataclass(frozen=True)
class AuthenticatedPrincipal:
	sub: str
	email: str | None
	role: str


# Simple in-process JWKS cache (per worker process)
_JWKS_CACHE: dict[str, Any] = {
	"fetched_at": 0.0,
	"jwks": None,
}


_ALLOWED_SUPABASE_ALGS = frozenset({"RS256", "RS384", "RS512", "ES256", "ES384", "ES512"})
_MAX_JWKS_BYTES = 1024 * 1024


def _fetch_jwks(jwks_url: str, *, timeout_seconds: float = 5.0) -> dict[str, Any]:
	if not jwks_url.lower().startswith("https://"):
		raise SupabaseTokenInvalidError("jwks_url must use https")
	req = urllib.request.Request(
		jwks_url,
		headers={
			"Accept": "application/json",
			"User-Agent": "billing-system/0.1.0",
		},
	)
	with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
		raw = resp.read(_MAX_JWKS_BYTES + 1)
		if len(raw) > _MAX_JWKS_BYTES:
			raise SupabaseTokenInvalidError("jwks payload too large")
		jwks = json.loads(raw.decode("utf-8"))
		if not isinstance(jwks, dict) or not isinstance(jwks.get("keys"), list):
			raise SupabaseTokenInvalidError("invalid jwks payload")
		return jwks


def _get_jwks_cached(jwks_url: str, *, ttl_seconds: float = 3600.0) -> dict[str, Any]:
	now = time.time()
	cached = _JWKS_CACHE.get("jwks")
	fetched_at = float(_JWKS_CACHE.get("fetched_at") or 0.0)
	if isinstance(cached, dict) and (now - fetched_at) < ttl_seconds:
		return cached

	jwks = _fetch_jwks(jwks_url)
	_JWKS_CACHE["jwks"] = jwks
	_JWKS_CACHE["fetched_at"] = now
	return jwks


def _get_claim_by_path(payload: dict[str, Any], path: str) -> Any:
	cur: Any = payload
	for part in path.split("."):
		if not isinstance(cur, dict):
			return None
		cur = cur.get(part)
	return cur


def _extract_app_role(payload: dict[str, Any]) -> str | None:
	settings = get_settings()
	for path in settings.SUPABASE_ROLE_CLAIM_PATHS:
		raw = _get_claim_by_path(payload, path)
		if isinstance(raw, str) and raw.strip():
			candidate = raw.strip().lower()
			if candidate in {"admin", "staff"}:
				return candidate
	return None


def verify_supabase_jwt(token: str) -> AuthenticatedPrincipal:
	"""Verify a Supabase (GoTrue) JWT and return the authenticated principal.

	- Validates signature via JWKS
	- Validates issuer and audience
	- Extracts application role from configured claim paths
	"""
	if not isinstance(token, str) or not token.strip():
		raise SupabaseTokenInvalidError("missing token")

	settings = get_settings()
	if settings.AUTH_MODE != "supabase":
		raise SupabaseTokenInvalidError("supabase auth not enabled")
	if not settings.SUPABASE_JWKS_URL or not settings.SUPABASE_ISSUER:
		raise SupabaseTokenInvalidError("supabase auth is not configured")

	try:
		header = jwt.get_unverified_header(token)
	except JWTError as e:
		raise SupabaseTokenInvalidError("invalid token header") from e

	kid = header.get("kid")
	alg = header.get("alg")
	if not isinstance(kid, str) or not kid:
		raise SupabaseTokenInvalidError("missing token kid")
	if not isinstance(alg, str) or alg not in _ALLOWED_SUPABASE_ALGS:
		raise SupabaseTokenInvalidError("unsupported token alg")

	jwks = _get_jwks_cached(settings.SUPABASE_JWKS_URL)
	keys = jwks.get("keys")
	key_data = None
	if isinstance(keys, list):
		for item in keys:
			if isinstance(item, dict) and item.get("kid") == kid:
				key_data = item
				break
	if not isinstance(key_data, dict):
		raise SupabaseTokenInvalidError("unknown token kid")

	try:
		public_key = jwk.construct(key_data)
		pem = public_key.to_pem().decode("utf-8")
		payload: dict[str, Any] = jwt.decode(
			token,
			pem,
			algorithms=[alg],
			audience=settings.SUPABASE_JWT_AUDIENCE,
			issuer=settings.SUPABASE_ISSUER,
			options={
				"verify_signature": True,
				"verify_aud": True,
				"verify_iss": True,
				"verify_exp": True,
				"require_exp": True,
				"require_iat": True,
				"require_sub": True,
			},
		)
	except JWTError as e:
		raise SupabaseTokenInvalidError("invalid token") from e

	sub = payload.get("sub")
	if not isinstance(sub, str) or not sub:
		raise SupabaseTokenInvalidError("invalid token subject")

	email = payload.get("email")
	if not isinstance(email, str) or not email.strip():
		email = None

	role = _extract_app_role(payload)
	if role is None:
		raise SupabaseTokenInvalidError("missing or invalid user role")

	return AuthenticatedPrincipal(sub=sub, email=email, role=role)
