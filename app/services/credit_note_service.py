from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models.batch import Batch
from app.db.models.credit_note import CreditNote
from app.db.models.credit_note_item import CreditNoteItem
from app.db.models.customer import Customer
from app.services.billing_service import (
	InvalidInvoiceStateError,
	NotFoundError,
	ValidationError,
	_as_money,
	compute_ptr,
)


@dataclass(frozen=True)
class CreateCreditNoteItemInput:
	batch_id: int
	quantity: Decimal
	free_quantity: Decimal = Decimal("0.00")
	gst_percent: Decimal | None = None
	unit_price_override: Decimal | None = None


def next_credit_note_number(db: Session) -> str:
	"""Generate next sequential credit note number starting from CN101."""
	existing = db.execute(
		select(CreditNote.credit_note_number).where(CreditNote.credit_note_number.is_not(None))
	).scalars().all()
	max_num = 100
	for cn_no in existing:
		if not cn_no:
			continue
		s = cn_no.strip().upper()
		if s.startswith("CN") and s[2:].isdigit():
			num = int(s[2:])
			if num > max_num:
				max_num = num
	return f"CN{max_num + 1}"


def create_credit_note(
	db: Session,
	*,
	customer_id: int,
	items: Sequence[CreateCreditNoteItemInput],
	restock: bool = False,
	reason: str | None = None,
	discount_amount: Decimal | None = None,
	adjust_amount: Decimal | None = None,
	credit_note_date: date | None = None,
	credit_note_number: str | None = None,
) -> CreditNote:
	if customer_id <= 0:
		raise ValidationError("customer_id must be a positive integer")
	if not items:
		raise ValidationError("items must not be empty")

	discount_pct = _as_money(discount_amount) if discount_amount is not None else Decimal("0.00")
	if discount_pct < 0 or discount_pct > 100:
		raise ValidationError("discount_amount must be between 0 and 100")

	adj = _as_money(adjust_amount) if adjust_amount is not None else Decimal("0.00")

	qty_by_batch: dict[int, Decimal] = defaultdict(lambda: Decimal("0.00"))
	normalized: list[CreateCreditNoteItemInput] = []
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
		normalized.append(item)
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

		for batch_id in batch_ids:
			batch = batches_by_id[batch_id]
			if batch.is_deleted or not batch.is_active:
				raise NotFoundError(f"batch not available: {batch_id}")
			product = getattr(batch, "product", None)
			if product is None or product.is_deleted or not product.is_active:
				raise NotFoundError(f"product not available for batch: {batch_id}")

		cn_no = (
			credit_note_number.strip()
			if isinstance(credit_note_number, str) and credit_note_number.strip()
			else next_credit_note_number(db)
		)
		cn_date = credit_note_date or date.today()

		cn = CreditNote(
			customer_id=customer_id,
			credit_note_number=cn_no,
			credit_note_date=cn_date,
			status="CONFIRMED",
			restock=bool(restock),
			reason=reason.strip() if isinstance(reason, str) and reason.strip() else None,
			discount_amount=discount_pct,
			adjust_amount=adj,
			subtotal_amount=Decimal("0.00"),
			gst_amount=Decimal("0.00"),
			cgst_amount=Decimal("0.00"),
			sgst_amount=Decimal("0.00"),
			total_amount=Decimal("0.00"),
		)
		db.add(cn)
		db.flush()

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
				base_mrp = batch.new_mrp or batch.mrp or product.mrp or Decimal("0.00")
				unit_price = compute_ptr(base_mrp, gst_pct)

			value = _as_money(unit_price * item.quantity)
			disc_val = _as_money((value * discount_pct) / Decimal("100"))
			taxable = _as_money(value - disc_val)
			item_gst = _as_money((taxable * gst_pct) / Decimal("100"))
			line_total = _as_money(taxable + item_gst)

			subtotal += value
			total_taxable += taxable
			total_gst += item_gst

			db.add(
				CreditNoteItem(
					credit_note_id=cn.id,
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

		if restock:
			for batch_id, add_qty in qty_by_batch.items():
				batches_by_id[batch_id].quantity += int(add_qty.to_integral_value(rounding=ROUND_HALF_UP))

		cgst = _as_money(total_gst / Decimal("2"))
		sgst = _as_money(total_gst - cgst)
		net_payable = _as_money(total_taxable + total_gst + adj)
		if net_payable < 0:
			raise ValidationError("net payable cannot be negative")

		cn.subtotal_amount = _as_money(subtotal)
		cn.gst_amount = _as_money(total_gst)
		cn.cgst_amount = cgst
		cn.sgst_amount = sgst
		cn.total_amount = net_payable
		db.commit()
		return cn
	except Exception:
		db.rollback()
		raise


def cancel_credit_note(db: Session, *, credit_note_id: int) -> CreditNote:
	if credit_note_id <= 0:
		raise ValidationError("credit_note_id must be a positive integer")

	try:
		cn = (
			db.execute(select(CreditNote).where(CreditNote.id == credit_note_id).with_for_update())
			.scalars()
			.one_or_none()
		)
		if cn is None or cn.is_deleted or not cn.is_active:
			raise NotFoundError("credit note not found")
		if cn.status == "CANCELLED":
			raise InvalidInvoiceStateError(invoice_id=credit_note_id, state=cn.status)

		if cn.restock:
			locked_items = (
				db.execute(
					select(CreditNoteItem)
					.where(CreditNoteItem.credit_note_id == credit_note_id)
					.with_for_update()
				)
				.scalars()
				.all()
			)
			qty_by_batch: dict[int, Decimal] = defaultdict(lambda: Decimal("0.00"))
			for it in locked_items:
				if it.is_deleted or not it.is_active:
					continue
				qty_by_batch[it.batch_id] += it.quantity + (it.free_quantity or Decimal("0.00"))

			if qty_by_batch:
				batches = (
					db.execute(select(Batch).where(Batch.id.in_(list(qty_by_batch.keys()))).with_for_update())
					.scalars()
					.all()
				)
				for b in batches:
					dec = int(qty_by_batch[b.id].to_integral_value(rounding=ROUND_HALF_UP))
					b.quantity = max(0, b.quantity - dec)

		cn.status = "CANCELLED"
		db.commit()
		return cn
	except Exception:
		db.rollback()
		raise
