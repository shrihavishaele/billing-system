from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_staff_or_admin
from app.db.models.batch import Batch
from app.db.models.invoice import Invoice
from app.db.models.invoice_item import InvoiceItem
from app.db.session import get_db
from app.schemas.error import ErrorResponse
from app.schemas.invoice import (
	GstBreakupRow,
	InvoiceCreate,
	InvoiceItemRead,
	InvoiceListItemRead,
	InvoiceRead,
)
from app.services.billing_service import (
	BusinessRuleViolation,
	CreateInvoiceItemInput,
	NotFoundError,
	ValidationError,
	_next_invoice_number,
	cancel_invoice,
	create_invoice,
)


router = APIRouter(
	prefix="/invoices",
	tags=["invoices"],
	dependencies=[Depends(require_staff_or_admin)],
)


def _raise_api_error(*, code: str, message: str, http_status: int) -> None:
	raise HTTPException(
		status_code=http_status,
		detail={"error": code, "message": message},
	)


def _load_full_invoice(db: Session, invoice_id: int) -> Invoice | None:
	return (
		db.execute(
			select(Invoice)
			.where(Invoice.id == invoice_id)
			.options(
				selectinload(Invoice.customer),
				selectinload(Invoice.items).selectinload(InvoiceItem.batch).selectinload(Batch.product),
			)
		)
		.scalars()
		.one_or_none()
	)


def _serialize_invoice(invoice: Invoice) -> InvoiceRead:
	by_rate: dict[Decimal, dict[str, Decimal]] = defaultdict(
		lambda: {"taxable": Decimal("0.00"), "gst": Decimal("0.00")}
	)
	items_out: list[InvoiceItemRead] = []
	for it in invoice.items:
		if it.is_deleted or not it.is_active:
			continue
		batch = it.batch
		product = batch.product if batch else None
		rate = it.gst_percent if it.gst_percent is not None else Decimal("5.00")
		taxable = it.taxable_amount if it.taxable_amount is not None else it.line_total
		gst_amt = it.gst_amount if it.gst_amount is not None else Decimal("0.00")
		by_rate[rate]["taxable"] += taxable
		by_rate[rate]["gst"] += gst_amt

		items_out.append(
			InvoiceItemRead(
				id=it.id,
				created_at=it.created_at,
				updated_at=it.updated_at,
				invoice_id=it.invoice_id,
				batch_id=it.batch_id,
				quantity=it.quantity,
				free_quantity=it.free_quantity or 0,
				unit_price=it.unit_price,
				gst_percent=rate,
				discount_percent=it.discount_percent or Decimal("0.00"),
				taxable_amount=taxable,
				gst_amount=gst_amt,
				line_total=it.line_total,
				product_name=product.name if product else None,
				hsn=product.hsn if product else None,
				pack=product.pack if product else None,
				mfg=product.mfg if product else None,
				batch_number=batch.batch_number if batch else None,
				expiry_date=batch.expiry_date if batch else None,
				mrp=(batch.mrp if batch and batch.mrp is not None else (product.mrp if product else None)),
				new_mrp=(batch.new_mrp if batch else None),
			)
		)

	breakup: list[GstBreakupRow] = []
	for rate in sorted(by_rate.keys()):
		taxable = by_rate[rate]["taxable"].quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
		gst_amt = by_rate[rate]["gst"].quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
		cgst = (gst_amt / Decimal("2")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
		sgst = (gst_amt - cgst).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
		breakup.append(
			GstBreakupRow(
				gst_percent=rate,
				taxable_amount=taxable,
				cgst_amount=cgst,
				sgst_amount=sgst,
				gst_amount=gst_amt,
			)
		)

	cust = invoice.customer
	return InvoiceRead(
		id=invoice.id,
		created_at=invoice.created_at,
		updated_at=invoice.updated_at,
		customer_id=invoice.customer_id,
		customer_name=cust.name if cust else None,
		customer_address=cust.address if cust else None,
		customer_gstin=cust.gstin if cust else None,
		customer_dl_no_1=cust.dl_no_1 if cust else None,
		customer_dl_no_2=cust.dl_no_2 if cust else None,
		customer_phone=cust.phone if cust else None,
		invoice_number=invoice.invoice_number,
		invoice_date=invoice.invoice_date,
		status=invoice.status,  # type: ignore[arg-type]
		discount_amount=invoice.discount_amount,
		adjust_amount=invoice.adjust_amount or Decimal("0.00"),
		subtotal_amount=invoice.subtotal_amount or Decimal("0.00"),
		gst_amount=invoice.gst_amount or Decimal("0.00"),
		cgst_amount=invoice.cgst_amount or Decimal("0.00"),
		sgst_amount=invoice.sgst_amount or Decimal("0.00"),
		total_amount=invoice.total_amount,
		gst_breakup=breakup,
		items=items_out,
	)


@router.get("/next-number")
def get_next_invoice_number_route(db: Session = Depends(get_db)) -> dict[str, str]:
	return {"next_invoice_number": _next_invoice_number(db)}


@router.get(
	"",
	response_model=list[InvoiceListItemRead],
	responses={
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def list_invoices_route(db: Session = Depends(get_db)) -> list[InvoiceListItemRead]:
	"""List invoices."""
	try:
		invoices = (
			db.execute(
				select(Invoice)
				.where(Invoice.is_deleted.is_(False))
				.options(selectinload(Invoice.customer))
				.order_by(Invoice.created_at.desc())
				.limit(200)
			)
			.scalars()
			.all()
		)
		return [
			InvoiceListItemRead(
				id=inv.id,
				created_at=inv.created_at,
				updated_at=inv.updated_at,
				customer_id=inv.customer_id,
				customer_name=inv.customer.name if inv.customer else None,
				invoice_number=inv.invoice_number,
				invoice_date=inv.invoice_date,
				status=inv.status,  # type: ignore[arg-type]
				discount_amount=inv.discount_amount,
				subtotal_amount=inv.subtotal_amount or Decimal("0.00"),
				gst_amount=inv.gst_amount or Decimal("0.00"),
				total_amount=inv.total_amount,
			)
			for inv in invoices
		]
	except Exception:
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)


@router.post(
	"",
	response_model=InvoiceRead,
	status_code=status.HTTP_201_CREATED,
	responses={
		404: {"model": ErrorResponse},
		409: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def create_invoice_route(
	payload: InvoiceCreate,
	db: Session = Depends(get_db),
) -> InvoiceRead:
	"""Create an invoice (thin route; all business logic in service layer)."""
	try:
		# Client does not send totals (or pricing). Pricing is derived server-side.
		items = [
			CreateInvoiceItemInput(
				batch_id=item.batch_id,
				quantity=item.quantity,
				free_quantity=item.free_quantity,
				gst_percent=item.gst_percent,
				unit_price_override=item.unit_price_override,
			)
			for item in payload.items
		]

		invoice = create_invoice(
			db,
			customer_id=payload.customer_id,
			items=items,
			discount_amount=payload.discount_amount,
			adjust_amount=payload.adjust_amount,
			invoice_date=payload.invoice_date,
			invoice_number=payload.invoice_number,
		)

		invoice_with_items = _load_full_invoice(db, invoice.id)
		assert invoice_with_items is not None
		return _serialize_invoice(invoice_with_items)

	except ValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except NotFoundError as e:
		_raise_api_error(
			code="NOT_FOUND",
			message=str(e),
			http_status=status.HTTP_404_NOT_FOUND,
		)
	except BusinessRuleViolation as e:
		_raise_api_error(
			code="BUSINESS_RULE_VIOLATION",
			message=str(e),
			http_status=status.HTTP_409_CONFLICT,
		)
	except Exception:
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)


@router.get(
	"/{invoice_id}",
	response_model=InvoiceRead,
	responses={
		404: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def get_invoice_route(
	invoice_id: int,
	db: Session = Depends(get_db),
) -> InvoiceRead:
	try:
		if invoice_id <= 0:
			raise ValidationError("invoice_id must be a positive integer")
		inv = _load_full_invoice(db, invoice_id)
		if inv is None or inv.is_deleted or not inv.is_active:
			raise NotFoundError("invoice not found")
		return _serialize_invoice(inv)
	except ValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except NotFoundError as e:
		_raise_api_error(
			code="NOT_FOUND",
			message=str(e),
			http_status=status.HTTP_404_NOT_FOUND,
		)
	except Exception:
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)


@router.post(
	"/{invoice_id}/cancel",
	response_model=InvoiceRead,
	responses={
		404: {"model": ErrorResponse},
		409: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def cancel_invoice_route(
	invoice_id: int,
	db: Session = Depends(get_db),
) -> InvoiceRead:
	"""Cancel an invoice and restore stock (server-side).

	Clients must not mutate stock locally.
	"""
	try:
		invoice = cancel_invoice(db, invoice_id=invoice_id)
		invoice_with_items = _load_full_invoice(db, invoice.id)
		assert invoice_with_items is not None
		return _serialize_invoice(invoice_with_items)
	except ValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except NotFoundError as e:
		_raise_api_error(
			code="NOT_FOUND",
			message=str(e),
			http_status=status.HTTP_404_NOT_FOUND,
		)
	except BusinessRuleViolation as e:
		_raise_api_error(
			code="BUSINESS_RULE_VIOLATION",
			message=str(e),
			http_status=status.HTTP_409_CONFLICT,
		)
	except Exception:
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)
