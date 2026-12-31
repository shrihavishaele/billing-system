from __future__ import annotations

from passlib.context import CryptContext


_pwd_context = CryptContext(
	schemes=["bcrypt"],
	deprecated="auto",
)


def hash_password(plain_password: str) -> str:
	"""Hash a plaintext password using a secure one-way algorithm.

	- Uses bcrypt via passlib.
	- Never store or log plaintext passwords.
	"""
	if not isinstance(plain_password, str) or not plain_password:
		raise ValueError("plain_password must be a non-empty string")
	return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
	"""Verify a plaintext password against a stored hash."""
	if (
		not isinstance(plain_password, str)
		or not plain_password
		or not isinstance(hashed_password, str)
		or not hashed_password
	):
		return False
	return _pwd_context.verify(plain_password, hashed_password)


def needs_password_rehash(hashed_password: str) -> bool:
	"""Return True if the stored hash should be upgraded (e.g., stronger params)."""
	if not isinstance(hashed_password, str) or not hashed_password:
		return False
	return _pwd_context.needs_update(hashed_password)
