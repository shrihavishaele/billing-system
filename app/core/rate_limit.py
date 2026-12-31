from __future__ import annotations

import math
import threading
import time
from collections import deque

from starlette.requests import Request


class SlidingWindowRateLimiter:
	"""Thread-safe, bounded in-memory sliding-window rate limiter.

	Suitable for single-worker deployments (e.g. Render Free Web Service).
	Evicts expired/oldest keys once max_keys is exceeded to bound memory.
	"""

	def __init__(self, *, max_attempts: int, window_seconds: int, max_keys: int = 10_000) -> None:
		self.max_attempts = max_attempts
		self.window_seconds = window_seconds
		self.max_keys = max_keys
		self._lock = threading.Lock()
		self._hits: dict[str, deque[float]] = {}

	def _prune(self, key: str, now: float) -> deque[float]:
		cutoff = now - self.window_seconds
		q = self._hits.get(key)
		if q is None:
			return deque()
		while q and q[0] <= cutoff:
			q.popleft()
		if not q:
			self._hits.pop(key, None)
		return q

	def _evict_if_needed(self, now: float) -> None:
		if len(self._hits) < self.max_keys:
			return
		cutoff = now - self.window_seconds
		stale_keys = [k for k, q in self._hits.items() if not q or q[-1] <= cutoff]
		for k in stale_keys:
			self._hits.pop(k, None)
		while len(self._hits) >= self.max_keys:
			oldest_key = next(iter(self._hits))
			self._hits.pop(oldest_key, None)

	def check(self, key: str) -> tuple[bool, int]:
		"""Return (allowed, retry_after_seconds) without recording a hit."""
		now = time.monotonic()
		with self._lock:
			q = self._prune(key, now)
			if len(q) >= self.max_attempts:
				retry_after = max(1, math.ceil((q[0] + self.window_seconds) - now))
				return False, retry_after
			return True, 0

	def hit(self, key: str) -> tuple[bool, int]:
		"""Record an attempt and return (allowed, retry_after_seconds)."""
		now = time.monotonic()
		with self._lock:
			q = self._prune(key, now)
			if len(q) >= self.max_attempts:
				retry_after = max(1, math.ceil((q[0] + self.window_seconds) - now))
				return False, retry_after
			if key not in self._hits:
				self._evict_if_needed(now)
				self._hits[key] = q
			q.append(now)
			return True, 0

	def reset(self, key: str) -> None:
		with self._lock:
			self._hits.pop(key, None)


def get_client_ip(request: Request) -> str:
	"""Extract client IP safely behind a reverse proxy (uses rightmost X-Forwarded-For entry)."""
	xff = request.headers.get("x-forwarded-for")
	if xff:
		parts = [p.strip() for p in xff.split(",") if p.strip()]
		if parts:
			return parts[-1]
	if request.client and request.client.host:
		return request.client.host
	return "unknown"
