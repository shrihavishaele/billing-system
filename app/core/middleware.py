from __future__ import annotations

from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.request_id import reset_request_id, set_request_id


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
	"""Attach basic security headers suitable for an API-only backend."""

	async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
		response = await call_next(request)

		# Prevent MIME sniffing
		response.headers.setdefault("X-Content-Type-Options", "nosniff")
		# Prevent clickjacking
		response.headers.setdefault("X-Frame-Options", "DENY")
		# Avoid leaking referrer data
		response.headers.setdefault("Referrer-Policy", "no-referrer")
		# Disable powerful browser features (API-only; can be loosened later if needed)
		response.headers.setdefault(
			"Permissions-Policy",
			"accelerometer=(), ambient-light-sensor=(), autoplay=(), battery=(), camera=(), display-capture=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), midi=(), payment=(), usb=()",
		)

		# HSTS only when behind HTTPS
		if request.url.scheme == "https":
			response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")

		return response


class RequestIdMiddleware(BaseHTTPMiddleware):
	"""Attach a request id to every request/response and store it in context.

	- If client sends X-Request-ID, we keep it (trimmed)
	- Otherwise we generate a UUID4 hex
	- Response always includes X-Request-ID
	"""

	def __init__(self, app, header_name: str = "X-Request-ID", max_length: int = 128):
		super().__init__(app)
		self.header_name = header_name
		self.max_length = max_length

	async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
		incoming = request.headers.get(self.header_name)
		request_id = (incoming or "").strip() or uuid4().hex
		if len(request_id) > self.max_length:
			request_id = request_id[: self.max_length]

		token = set_request_id(request_id)
		try:
			response = await call_next(request)
		finally:
			reset_request_id(token)

		response.headers[self.header_name] = request_id
		return response
