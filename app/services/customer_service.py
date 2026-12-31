from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select

from sqlalchemy.orm import Session

from app.db.models.customer import Customer


class CustomerServiceError(Exception):
	pass


class CustomerValidationError(CustomerServiceError):
	pass


class CustomerNotFoundError(CustomerServiceError):
	pass


_UNSET = object()


def create_customer(
	db: Session,
	*,
	name: str,
	phone: str | None,
	email: str | None,
	address: str | None = None,
	gstin: str | None = None,
	dl_no_1: str | None = None,
	dl_no_2: str | None = None,
	default_discount_percent: Decimal = Decimal("0.00"),
	notes: str | None = None,
) -> Customer:
	name = name.strip()
	phone = phone.strip() if isinstance(phone, str) else None
	address = address.strip() if isinstance(address, str) else None
	gstin = gstin.strip().upper() if isinstance(gstin, str) else None
	dl_no_1 = dl_no_1.strip() if isinstance(dl_no_1, str) else None
	dl_no_2 = dl_no_2.strip() if isinstance(dl_no_2, str) else None
	notes = notes.strip() if isinstance(notes, str) else None
	if not name:
		raise CustomerValidationError("name is required")
	if phone == "":
		raise CustomerValidationError("phone must not be empty")
	if address == "":
		raise CustomerValidationError("address must not be empty")
	if gstin == "":
		raise CustomerValidationError("gstin must not be empty")
	if gstin is not None and len(gstin) != 15:
		raise CustomerValidationError("gstin must be 15 characters")
	if dl_no_1 == "":
		raise CustomerValidationError("dl_no_1 must not be empty")
	if dl_no_2 == "":
		raise CustomerValidationError("dl_no_2 must not be empty")
	if default_discount_percent < 0 or default_discount_percent > 100:
		raise CustomerValidationError("default_discount_percent must be between 0 and 100")

	customer = Customer(
		name=name,
		phone=phone,
		email=email,
		address=address,
		gstin=gstin,
		dl_no_1=dl_no_1,
		dl_no_2=dl_no_2,
		default_discount_percent=default_discount_percent,
		notes=notes if notes else None,
	)
	try:
		db.add(customer)
		db.flush()  # allocate customer.id
		db.refresh(customer)  # load server defaults (timestamps)
		db.commit()
		return customer
	except Exception:
		db.rollback()
		raise


def get_customer(db: Session, *, customer_id: int) -> Customer:
	if customer_id <= 0:
		raise CustomerValidationError("customer_id must be a positive integer")

	customer = db.get(Customer, customer_id)
	if customer is None or customer.is_deleted or not customer.is_active:
		raise CustomerNotFoundError("customer not found")
	return customer


def update_customer(
	db: Session,
	*,
	customer_id: int,
	name: str | None | object = _UNSET,
	phone: str | None | object = _UNSET,
	email: str | None | object = _UNSET,
	address: str | None | object = _UNSET,
	gstin: str | None | object = _UNSET,
	dl_no_1: str | None | object = _UNSET,
	dl_no_2: str | None | object = _UNSET,
	default_discount_percent: Decimal | None | object = _UNSET,
	notes: str | None | object = _UNSET,
) -> Customer:
	customer = get_customer(db, customer_id=customer_id)

	def _norm_optional(value: str | None) -> str | None:
		return value.strip() if isinstance(value, str) else None

	name_n = _norm_optional(name) if name is not _UNSET else None
	phone_n = _norm_optional(phone) if phone is not _UNSET else None
	address_n = _norm_optional(address) if address is not _UNSET else None
	gstin_n = gstin.strip().upper() if isinstance(gstin, str) else None
	dl1_n = _norm_optional(dl_no_1) if dl_no_1 is not _UNSET else None
	dl2_n = _norm_optional(dl_no_2) if dl_no_2 is not _UNSET else None

	if name is not _UNSET and name_n == "":
		raise CustomerValidationError("name must not be empty")
	if phone is not _UNSET and phone_n == "":
		raise CustomerValidationError("phone must not be empty")
	if address is not _UNSET and address_n == "":
		raise CustomerValidationError("address must not be empty")
	if gstin is not _UNSET and gstin_n == "":
		raise CustomerValidationError("gstin must not be empty")
	if gstin is not _UNSET and gstin_n is not None and len(gstin_n) != 15:
		raise CustomerValidationError("gstin must be 15 characters")
	if dl_no_1 is not _UNSET and dl1_n == "":
		raise CustomerValidationError("dl_no_1 must not be empty")
	if dl_no_2 is not _UNSET and dl2_n == "":
		raise CustomerValidationError("dl_no_2 must not be empty")

	if name is not _UNSET:
		if name is None:
			raise CustomerValidationError("name must not be null")
		customer.name = name_n or customer.name
	if phone is not _UNSET:
		customer.phone = phone_n
	if email is not _UNSET:
		customer.email = email if email is None or isinstance(email, str) else str(email)
	if address is not _UNSET:
		customer.address = address_n
	if gstin is not _UNSET:
		customer.gstin = gstin_n
	if dl_no_1 is not _UNSET:
		customer.dl_no_1 = dl1_n
	if dl_no_2 is not _UNSET:
		customer.dl_no_2 = dl2_n
	if default_discount_percent is not _UNSET:
		if default_discount_percent is None:
			customer.default_discount_percent = Decimal("0.00")
		else:
			if default_discount_percent < 0 or default_discount_percent > 100:
				raise CustomerValidationError("default_discount_percent must be between 0 and 100")
			customer.default_discount_percent = default_discount_percent
	if notes is not _UNSET:
		notes_n = _norm_optional(notes)  # type: ignore[arg-type]
		customer.notes = notes_n if notes_n else None

	try:
		db.add(customer)
		db.flush()
		db.refresh(customer)
		db.commit()
		return customer
	except Exception:
		db.rollback()
		raise


def list_customers(
	db: Session,
	*,
	q: str | None = None,
	limit: int = 50,
	offset: int = 0,
) -> list[Customer]:
	q_n = q.strip().lower() if isinstance(q, str) and q.strip() else None
	limit_n = int(limit) if isinstance(limit, int) else 50
	offset_n = int(offset) if isinstance(offset, int) else 0
	if limit_n < 1 or limit_n > 200:
		raise CustomerValidationError("limit must be between 1 and 200")
	if offset_n < 0:
		raise CustomerValidationError("offset must be >= 0")

	stmt = (
		select(Customer)
		.where(Customer.is_deleted.is_(False))
		.where(Customer.is_active.is_(True))
	)
	if q_n is not None:
		stmt = stmt.where(
			func.lower(Customer.name).contains(q_n)
			| func.lower(func.coalesce(Customer.phone, "")).contains(q_n)
			| func.lower(func.coalesce(Customer.gstin, "")).contains(q_n)
		)
	stmt = stmt.order_by(Customer.name.asc(), Customer.id.asc()).limit(limit_n).offset(offset_n)

	items = db.execute(stmt).scalars().all()
	return list(items)


def delete_customer(db: Session, *, customer_id: int) -> None:
	customer = get_customer(db, customer_id=customer_id)
	customer.is_active = False
	customer.is_deleted = True
	try:
		db.add(customer)
		db.commit()
	except Exception:
		db.rollback()
		raise
