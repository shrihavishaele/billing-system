from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.product import Product


class ProductServiceError(Exception):
	pass


class ProductValidationError(ProductServiceError):
	pass


class ProductConflictError(ProductServiceError):
	pass


class ProductNotFoundError(ProductServiceError):
	pass


def create_product(
	db: Session,
	*,
	name: str,
	sku: str,
	mrp: Decimal | None = None,
	purchase_price: Decimal | None = None,
	division: str | None = None,
	hsn: str | None = None,
	pack: str | None = None,
	mfg: str | None = None,
	gst_percent: Decimal = Decimal("5.00"),
) -> Product:
	name_n = name.strip() if isinstance(name, str) else ""
	sku_n = sku.strip() if isinstance(sku, str) else ""
	if not name_n:
		raise ProductValidationError("name is required")
	if not sku_n:
		raise ProductValidationError("sku is required")

	if mrp is not None and mrp < 0:
		raise ProductValidationError("mrp must be >= 0")
	if purchase_price is not None and purchase_price < 0:
		raise ProductValidationError("purchase_price must be >= 0")
	if gst_percent < 0 or gst_percent > 100:
		raise ProductValidationError("gst_percent must be between 0 and 100")

	product = Product(
		name=name_n,
		sku=sku_n,
		mrp=mrp,
		purchase_price=purchase_price,
		division=division.strip() if isinstance(division, str) and division.strip() else None,
		hsn=hsn.strip() if isinstance(hsn, str) and hsn.strip() else None,
		pack=pack.strip() if isinstance(pack, str) and pack.strip() else None,
		mfg=mfg.strip() if isinstance(mfg, str) and mfg.strip() else None,
		gst_percent=gst_percent,
	)

	try:
		db.add(product)
		db.flush()
		db.refresh(product)
		db.commit()
		return product
	except IntegrityError as e:
		db.rollback()
		# Unique constraint on sku
		raise ProductConflictError("product with this sku already exists") from e
	except Exception:
		db.rollback()
		raise


def get_product(db: Session, *, product_id: int) -> Product:
	if product_id <= 0:
		raise ProductValidationError("product_id must be a positive integer")

	product = db.get(Product, product_id)
	if product is None or product.is_deleted or not product.is_active:
		raise ProductNotFoundError("product not found")
	return product


def list_products(
	db: Session,
	*,
	q: str | None = None,
	limit: int = 50,
	offset: int = 0,
) -> list[Product]:
	q_n = q.strip().lower() if isinstance(q, str) and q.strip() else None
	limit_n = int(limit) if isinstance(limit, int) else 50
	offset_n = int(offset) if isinstance(offset, int) else 0
	if limit_n < 1 or limit_n > 200:
		raise ProductValidationError("limit must be between 1 and 200")
	if offset_n < 0:
		raise ProductValidationError("offset must be >= 0")

	stmt = (
		select(Product)
		.where(Product.is_deleted.is_(False))
		.where(Product.is_active.is_(True))
	)
	if q_n is not None:
		stmt = stmt.where(
			func.lower(Product.name).contains(q_n) | func.lower(Product.sku).contains(q_n)
		)
	stmt = stmt.order_by(Product.name.asc(), Product.id.asc()).limit(limit_n).offset(offset_n)

	products = db.execute(stmt).scalars().all()
	return list(products)


_UNSET = object()


def update_product(
	db: Session,
	*,
	product_id: int,
	name: str | object = _UNSET,
	sku: str | object = _UNSET,
	mrp: Decimal | None | object = _UNSET,
	purchase_price: Decimal | None | object = _UNSET,
	division: str | None | object = _UNSET,
	hsn: str | None | object = _UNSET,
	pack: str | None | object = _UNSET,
	mfg: str | None | object = _UNSET,
	gst_percent: Decimal | None | object = _UNSET,
) -> Product:
	product = get_product(db, product_id=product_id)

	if name is not _UNSET:
		if name is None:
			raise ProductValidationError("name must not be null")
		name_n = name.strip() if isinstance(name, str) else ""
		if not name_n:
			raise ProductValidationError("name must not be empty")
		product.name = name_n

	if sku is not _UNSET:
		if sku is None:
			raise ProductValidationError("sku must not be null")
		sku_n = sku.strip() if isinstance(sku, str) else ""
		if not sku_n:
			raise ProductValidationError("sku must not be empty")
		product.sku = sku_n

	if mrp is not _UNSET:
		if mrp is not None and mrp < 0:
			raise ProductValidationError("mrp must be >= 0")
		product.mrp = mrp if mrp is None or isinstance(mrp, Decimal) else mrp

	if purchase_price is not _UNSET:
		if purchase_price is not None and purchase_price < 0:
			raise ProductValidationError("purchase_price must be >= 0")
		product.purchase_price = (
			purchase_price if purchase_price is None or isinstance(purchase_price, Decimal) else purchase_price
		)
	if division is not _UNSET:
		product.division = division.strip() if isinstance(division, str) and division.strip() else None
	if hsn is not _UNSET:
		product.hsn = hsn.strip() if isinstance(hsn, str) and hsn.strip() else None
	if pack is not _UNSET:
		product.pack = pack.strip() if isinstance(pack, str) and pack.strip() else None
	if mfg is not _UNSET:
		product.mfg = mfg.strip() if isinstance(mfg, str) and mfg.strip() else None
	if gst_percent is not _UNSET:
		if gst_percent is not None:
			if gst_percent < 0 or gst_percent > 100:
				raise ProductValidationError("gst_percent must be between 0 and 100")
			product.gst_percent = gst_percent

	try:
		db.add(product)
		db.flush()
		db.refresh(product)
		db.commit()
		return product
	except IntegrityError as e:
		db.rollback()
		raise ProductConflictError("product with this sku already exists") from e
	except Exception:
		db.rollback()
		raise


def delete_product(db: Session, *, product_id: int) -> None:
	product = get_product(db, product_id=product_id)
	product.is_active = False
	product.is_deleted = True
	try:
		db.add(product)
		db.commit()
	except Exception:
		db.rollback()
		raise
