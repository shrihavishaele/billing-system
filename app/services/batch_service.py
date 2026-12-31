from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models.batch import Batch
from app.services.product_service import ProductNotFoundError, ProductValidationError, get_product


class BatchServiceError(Exception):
	pass


class BatchValidationError(BatchServiceError):
	pass


class BatchConflictError(BatchServiceError):
	pass


class BatchProductNotFoundError(BatchServiceError):
	pass


def create_batch(
	db: Session,
	*,
	product_id: int,
	batch_number: str,
	expiry_date: date,
	quantity: int,
	received_date: date | None = None,
	opening_qty: int | None = None,
	mrp: Decimal | None = None,
	new_mrp: Decimal | None = None,
	ptr: Decimal | None = None,
	cp: Decimal | None = None,
	net_cost: Decimal | None = None,
	gst_percent: Decimal | None = None,
) -> Batch:
	# Ensure product exists and is active
	try:
		product = get_product(db, product_id=product_id)
	except ProductValidationError as e:
		raise BatchValidationError(str(e)) from e
	except ProductNotFoundError as e:
		raise BatchProductNotFoundError(str(e)) from e

	batch_number_n = batch_number.strip() if isinstance(batch_number, str) else ""
	if not batch_number_n:
		raise BatchValidationError("batch_number is required")
	if not isinstance(expiry_date, date):
		raise BatchValidationError("expiry_date is required")
	if not isinstance(quantity, int) or quantity < 0:
		raise BatchValidationError("quantity must be >= 0")

	effective_mrp = new_mrp if new_mrp is not None else (mrp if mrp is not None else product.mrp)
	effective_gst = gst_percent if gst_percent is not None else product.gst_percent
	if ptr is None and effective_mrp is not None:
		ptr = ((effective_mrp * Decimal("0.80")) / (Decimal("1") + effective_gst / Decimal("100"))).quantize(
			Decimal("0.01"), rounding=ROUND_HALF_UP
		)
	if net_cost is None and cp is not None:
		net_cost = (cp * Decimal("1.10")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

	batch = Batch(
		product_id=product_id,
		batch_number=batch_number_n,
		expiry_date=expiry_date,
		quantity=quantity,
		received_date=received_date,
		opening_qty=opening_qty if opening_qty is not None else quantity,
		mrp=mrp if mrp is not None else product.mrp,
		new_mrp=new_mrp if new_mrp is not None else effective_mrp,
		ptr=ptr,
		cp=cp,
		net_cost=net_cost,
		gst_percent=gst_percent,
	)

	try:
		db.add(batch)
		db.flush()
		db.refresh(batch)
		db.commit()
		return batch
	except IntegrityError as e:
		db.rollback()
		# Unique constraint on (product_id, batch_number)
		raise BatchConflictError("batch_number already exists for this product") from e
	except Exception:
		db.rollback()
		raise
