from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from decimal import ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.orm import Session

from app.db.models.batch import Batch
from app.db.models.customer import Customer
from app.db.models.invoice import Invoice
from app.db.models.invoice_item import InvoiceItem


@dataclass(frozen=True)
class CreateInvoiceItemInput:
	batch_id: int
	quantity: int
	free_quantity: int = 0
	gst_percent: Decimal | None = None
	unit_price_override: Decimal | None = None


class BillingServiceError(Exception):
	pass


class ValidationError(BillingServiceError):
	pass


class NotFoundError(BillingServiceError):
	pass


class ConflictError(BillingServiceError):
	pass


class BusinessRuleViolation(BillingServiceError):
	"""Base class for domain/business rule violations."""


class ExpiredBatchError(BusinessRuleViolation):
	def __init__(self, *, batch_id: int) -> None:
		super().__init__(f"batch expired: {batch_id}")
		self.batch_id = batch_id


class InsufficientStockError(BusinessRuleViolation):
	def __init__(self, *, batch_id: int, have: int, need: int) -> None:
		super().__init__(f"insufficient stock for batch {batch_id}: have {have}, need {need}")
		self.batch_id = batch_id
		self.have = have
		self.need = need


class InvalidInvoiceStateError(BusinessRuleViolation):
	def __init__(self, *, invoice_id: int, state: str, expected: str | None = None) -> None:
		if expected is None:
			super().__init__(f"invalid invoice state for {invoice_id}: {state}")
		else:
			super().__init__(f"invalid invoice state for {invoice_id}: {state} (expected {expected})")
		self.invoice_id = invoice_id
		self.state = state
		self.expected = expected


_CENT = Decimal("0.01")


def _as_money(value: Decimal) -> Decimal:
	# Enforce 2dp money values in Python to match NUMERIC(12,2) storage.
	# Never coerce from float.
	return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def compute_ptr(base_mrp: Decimal, gst_percent: Decimal) -> Decimal:
	"""PTR = (MRP * 0.80) / (1 + GST% / 100)."""
	divisor = Decimal("1") + (gst_percent / Decimal("100"))
	return _as_money((base_mrp * Decimal("0.80")) / divisor)


def _next_invoice_number(db: Session) -> str:
	"""Generate next sequential invoice number starting from J1251."""
	existing = db.execute(
		select(Invoice.invoice_number).where(Invoice.invoice_number.is_not(None))
	).scalars().all()
	max_num = 1250
	for inv_no in existing:
		if not inv_no:
			continue
		s = inv_no.strip().upper()
		if s.startswith("J") and s[1:].isdigit():
			num = int(s[1:])
			if num > max_num:
				max_num = num
	return f"J{max_num + 1}"


def create_invoice(
	db: Session,
	*,
	customer_id: int,
	items: Sequence[CreateInvoiceItemInput],
	discount_amount: Decimal | None = None,
	adjust_amount: Decimal | None = None,
	invoice_date: date | None = None,
	invoice_number: str | None = None,
) -> Invoice:
	"""Create an invoice and its items atomically.

	Behavior:
	- Validates input
	- Locks referenced batch rows (FOR UPDATE)
	- Rejects expired batches and insufficient stock (quantity + free_quantity)
	- Creates invoice + invoice_items with per-item GST and dynamic PTR
	- Deducts (quantity + free_quantity) from batches
	- Commits on success; rolls back on any error
	"""
	if customer_id <= 0:
		raise ValidationError("customer_id must be a positive integer")
	if not items:
		raise ValidationError("items must not be empty")

	# discount_amount is treated as a percentage (0..100)
	if discount_amount is None:
		discount_pct = Decimal("0.00")
	else:
		if not isinstance(discount_amount, Decimal):
			raise ValidationError("discount_amount must be Decimal")
		if discount_amount < 0 or discount_amount > 100:
			raise ValidationError("discount_amount must be between 0 and 100")
		discount_pct = _as_money(discount_amount)

	adj = _as_money(adjust_amount) if adjust_amount is not None else Decimal("0.00")

	# Normalize and validate items; also aggregate (quantity + free_quantity) per batch.
	qty_by_batch: dict[int, int] = defaultdict(int)
	normalized: list[CreateInvoiceItemInput] = []
	for idx, item in enumerate(items):
		if item.batch_id <= 0:
			raise ValidationError(f"items[{idx}].batch_id must be a positive integer")
		if item.quantity <= 0:
			raise ValidationError(f"items[{idx}].quantity must be > 0")
		if item.free_quantity < 0:
			raise ValidationError(f"items[{idx}].free_quantity must be >= 0")
		if item.gst_percent is not None and (item.gst_percent < 0 or item.gst_percent > 100):
			raise ValidationError(f"items[{idx}].gst_percent must be between 0 and 100")
		if item.unit_price_override is not None and item.unit_price_override < 0:
			raise ValidationError(f"items[{idx}].unit_price_override must be >= 0")
		normalized_item = CreateInvoiceItemInput(
			batch_id=item.batch_id,
			quantity=item.quantity,
			free_quantity=item.free_quantity,
			gst_percent=item.gst_percent,
			unit_price_override=item.unit_price_override,
		)
		normalized.append(normalized_item)
		qty_by_batch[item.batch_id] += item.quantity + item.free_quantity

	try:
		customer = db.get(Customer, customer_id)
		if customer is None or customer.is_deleted or not customer.is_active:
			raise NotFoundError("customer not found")

		batch_ids = list(qty_by_batch.keys())
		locked_batches = (
			db.execute(
				select(Batch)
				.where(Batch.id.in_(batch_ids))
				.options(selectinload(Batch.product))
				.with_for_update()
			)
			.scalars()
			.all()
		)
		batches_by_id: dict[int, Batch] = {b.id: b for b in locked_batches}

		missing = [bid for bid in batch_ids if bid not in batches_by_id]
		if missing:
			raise NotFoundError(f"batch not found: {missing}")

		today = date.today()
		for batch_id, requested_qty in qty_by_batch.items():
			batch = batches_by_id[batch_id]
			if batch.is_deleted or not batch.is_active:
				raise NotFoundError(f"batch not available: {batch_id}")
			# Ensure product is active and has a sell price.
			product = getattr(batch, "product", None)
			if product is None or getattr(product, "is_deleted", False) or not getattr(product, "is_active", True):
				raise NotFoundError(f"product not available for batch: {batch_id}")
			base_mrp = batch.new_mrp or batch.mrp or getattr(product, "mrp", None)
			if base_mrp is None and batch.ptr is None:
				raise ValidationError(f"product mrp not set for batch: {batch_id}")
			if batch.expiry_date < today:
				raise ExpiredBatchError(batch_id=batch_id)
			if batch.quantity < requested_qty:
				raise InsufficientStockError(
					batch_id=batch_id,
					have=batch.quantity,
					need=requested_qty,
				)

		inv_no = invoice_number.strip() if isinstance(invoice_number, str) and invoice_number.strip() else _next_invoice_number(db)
		inv_date = invoice_date or today

		invoice = Invoice(
			customer_id=customer_id,
			invoice_number=inv_no,
			invoice_date=inv_date,
			status="CONFIRMED",
			# stored as percent (0..100)
			discount_amount=discount_pct,
			adjust_amount=adj,
			subtotal_amount=_as_money(Decimal("0.00")),
			gst_amount=_as_money(Decimal("0.00")),
			cgst_amount=_as_money(Decimal("0.00")),
			sgst_amount=_as_money(Decimal("0.00")),
			total_amount=_as_money(Decimal("0.00")),
		)
		db.add(invoice)
		db.flush()  # allocate invoice.id

		subtotal = Decimal("0.00")
		total_taxable = Decimal("0.00")
		total_gst = Decimal("0.00")
		for item in normalized:
			batch = batches_by_id[item.batch_id]
			product = batch.product
			gst_pct = (
				item.gst_percent
				if item.gst_percent is not None
				else (batch.gst_percent if batch.gst_percent is not None else product.gst_percent)
			)
			gst_pct = _as_money(gst_pct)

			if item.unit_price_override is not None:
				unit_price = _as_money(item.unit_price_override)
			elif batch.ptr is not None and item.gst_percent is None:
				unit_price = _as_money(batch.ptr)
			else:
				base_mrp = batch.new_mrp or batch.mrp or product.mrp
				unit_price = compute_ptr(base_mrp, gst_pct)  # type: ignore[arg-type]

			value = _as_money(unit_price * Decimal(item.quantity))
			disc_val = _as_money((value * discount_pct) / Decimal("100"))
			taxable = _as_money(value - disc_val)
			item_gst = _as_money((taxable * gst_pct) / Decimal("100"))
			line_total = _as_money(taxable + item_gst)

			subtotal += value
			total_taxable += taxable
			total_gst += item_gst

			db.add(
				InvoiceItem(
					invoice_id=invoice.id,
					batch_id=item.batch_id,
					quantity=item.quantity,
					free_quantity=item.free_quantity,
					unit_price=unit_price,
					gst_percent=gst_pct,
					discount_percent=discount_pct,
					taxable_amount=taxable,
					gst_amount=item_gst,
					line_total=line_total,
				)
			)

		# Deduct stock (quantity + free_quantity)
		for batch_id, requested_qty in qty_by_batch.items():
			batch = batches_by_id[batch_id]
			batch.quantity -= requested_qty

		cgst = _as_money(total_gst / Decimal("2"))
		sgst = _as_money(total_gst - cgst)
		net_payable = _as_money(total_taxable + total_gst + adj)
		if net_payable < 0:
			raise ValidationError("net payable cannot be negative")

		invoice.subtotal_amount = _as_money(subtotal)
		invoice.gst_amount = _as_money(total_gst)
		invoice.cgst_amount = cgst
		invoice.sgst_amount = sgst
		invoice.total_amount = net_payable
		db.commit()
		return invoice
	except Exception:
		db.rollback()
		raise


def cancel_invoice(
	db: Session,
	*,
	invoice_id: int,
) -> Invoice:
	"""Cancel a confirmed invoice atomically and restore stock.

	Behavior:
	- Locks the invoice row (FOR UPDATE)
	- Locks invoice_items rows and related batch rows (FOR UPDATE)
	- Restores batch.quantity based on invoice_items.quantity
	- Updates invoice.status to CANCELLED
	- Commits on success; rolls back on any error
	"""
	if invoice_id <= 0:
		raise ValidationError("invoice_id must be a positive integer")

	try:
		invoice = (
			db.execute(select(Invoice).where(Invoice.id == invoice_id).with_for_update())
			.scalars()
			.one_or_none()
		)
		if invoice is None or invoice.is_deleted or not invoice.is_active:
			raise NotFoundError("invoice not found")

		if invoice.status == "CANCELLED":
			raise InvalidInvoiceStateError(invoice_id=invoice_id, state=invoice.status)
		if invoice.status != "CONFIRMED":
			raise InvalidInvoiceStateError(
				invoice_id=invoice_id,
				state=invoice.status,
				expected="CONFIRMED",
			)

		locked_items = (
			db.execute(
				select(InvoiceItem)
				.where(InvoiceItem.invoice_id == invoice_id)
				.with_for_update()
			)
			.scalars()
			.all()
		)
		if not locked_items:
			raise InvalidInvoiceStateError(invoice_id=invoice_id, state="NO_ITEMS")

		qty_by_batch: dict[int, int] = defaultdict(int)
		for item in locked_items:
			if item.is_deleted or not item.is_active:
				continue
			qty_by_batch[item.batch_id] += item.quantity + (item.free_quantity or 0)

		batch_ids = list(qty_by_batch.keys())
		locked_batches = (
			db.execute(select(Batch).where(Batch.id.in_(batch_ids)).with_for_update())
			.scalars()
			.all()
		)
		batches_by_id: dict[int, Batch] = {b.id: b for b in locked_batches}
		missing = [bid for bid in batch_ids if bid not in batches_by_id]
		if missing:
			raise NotFoundError(f"batch not found while restoring stock: {missing}")

		for batch_id, restore_qty in qty_by_batch.items():
			batches_by_id[batch_id].quantity += restore_qty

		invoice.status = "CANCELLED"
		db.commit()
		return invoice
	except Exception:
		db.rollback()
		raise


def get_invoice_details(db: Session, *, invoice_id: int) -> Invoice:
	"""Fetch an invoice and its items.

	Service-layer read helper so API routes can remain thin.
	"""
	if invoice_id <= 0:
		raise ValidationError("invoice_id must be a positive integer")

	invoice = (
		db.execute(
			select(Invoice)
			.where(Invoice.id == invoice_id)
			.options(selectinload(Invoice.items))
		)
		.scalars()
		.one_or_none()
	)
	if invoice is None or invoice.is_deleted or not invoice.is_active:
		raise NotFoundError("invoice not found")
	return invoice
