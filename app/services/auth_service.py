from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.jwt import create_access_token
from app.core.security import hash_password, verify_password
from app.db.models.user import User

# Precomputed dummy bcrypt hash used when a login email does not exist,
# so response timing matches an existing user with a wrong password.
_DUMMY_BCRYPT_HASH = hash_password("__timing_equalization_placeholder__")
_MAX_PASSWORD_LEN = 128


class AuthServiceError(Exception):
	pass


class AuthValidationError(AuthServiceError):
	pass


class InvalidCredentialsError(AuthServiceError):
	"""Raised when email/password is invalid.

	Intentionally does not reveal whether the email exists.
	"""


class UserInactiveError(AuthServiceError):
	"""Raised when the user exists but is inactive/deleted."""


class UserAlreadyExistsError(AuthServiceError):
	"""Raised when attempting to register an email that already exists."""


def authenticate_user(db: Session, *, email: str, password: str) -> User:
	"""Validate user credentials and return the authenticated User.

	Raises:
	- AuthValidationError
	- InvalidCredentialsError
	- UserInactiveError
	"""
	if not isinstance(email, str) or not email.strip():
		raise AuthValidationError("email is required")
	if not isinstance(password, str) or not password or len(password) > _MAX_PASSWORD_LEN:
		raise InvalidCredentialsError("invalid credentials")

	normalized_email = email.strip().lower()

	user = (
		db.execute(select(User).where(func.lower(User.email) == normalized_email))
		.scalars()
		.one_or_none()
	)
	if user is None:
		verify_password(password, _DUMMY_BCRYPT_HASH)
		raise InvalidCredentialsError("invalid credentials")

	if not verify_password(password, user.hashed_password):
		raise InvalidCredentialsError("invalid credentials")

	if user.is_deleted or not user.is_active:
		raise UserInactiveError("user is inactive")

	return user


def register_staff_user(db: Session, *, email: str, password: str) -> User:
	"""Register a new STAFF user.

	Security rules:
	- Role is always STAFF (cannot self-register as admin)
	"""
	if not isinstance(email, str) or not email.strip():
		raise AuthValidationError("email is required")
	if not isinstance(password, str) or not password:
		raise AuthValidationError("password is required")
	if len(password) < 8:
		raise AuthValidationError("password must be at least 8 characters")
	if len(password) > _MAX_PASSWORD_LEN:
		raise AuthValidationError(f"password must be at most {_MAX_PASSWORD_LEN} characters")

	normalized_email = email.strip().lower()

	exists = (
		db.execute(select(User.id).where(func.lower(User.email) == normalized_email))
		.scalars()
		.first()
	)
	if exists is not None:
		raise UserAlreadyExistsError("email already registered")

	user = User(
		email=normalized_email,
		hashed_password=hash_password(password),
		role="staff",
		is_active=True,
		is_deleted=False,
	)
	db.add(user)
	db.commit()
	db.refresh(user)
	return user


def bootstrap_single_admin_if_empty(
	db: Session,
	*,
	email: str,
	password: str,
) -> User | None:
	"""Ensure there is exactly one initial admin when the users table is empty.

	- If any user exists, does nothing.
	- If the users table is empty, creates one admin with the provided credentials.
	"""
	if not isinstance(email, str) or not email.strip():
		raise AuthValidationError("bootstrap admin email is required")
	if not isinstance(password, str) or not password:
		raise AuthValidationError("bootstrap admin password is required")
	if len(password) < 5:
		raise AuthValidationError("bootstrap admin password must be at least 5 characters")

	user_count = db.execute(select(func.count(User.id))).scalar_one()
	if int(user_count or 0) > 0:
		return None

	normalized_email = email.strip().lower()
	admin = User(
		email=normalized_email,
		hashed_password=hash_password(password),
		role="admin",
		is_active=True,
		is_deleted=False,
	)
	db.add(admin)
	db.commit()
	db.refresh(admin)
	return admin


def issue_access_token(*, user: User) -> str:
	"""Issue a JWT access token for a user."""
	role = (user.role or "").strip().upper()
	if role not in {"ADMIN", "STAFF"}:
		raise AuthValidationError("user has invalid role")

	return create_access_token(sub=str(user.id), role=role)


def login(db: Session, *, email: str, password: str) -> str:
	"""Authenticate credentials and return a JWT access token."""
	user = authenticate_user(db, email=email, password=password)
	return issue_access_token(user=user)
