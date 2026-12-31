from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_staff_or_admin
from app.db.models.batch import Batch
from app.db.models.credit_note import CreditNote
from app.db.models.credit_note_item import CreditNoteItem
from app.db.session import get_db
from app.schemas.credit_note import (
	CreditNoteCreate,
	CreditNoteItemRead,
	CreditNoteListItemRead,
	CreditNoteRead,
)
from app.schemas.error import ErrorResponse
from app.schemas.invoice import GstBreakupRow
from app.services.billing_service import BusinessRuleViolation, NotFoundError, ValidationError
from app.services.credit_note_service import (
	CreateCreditNoteItemInput,
	cancel_credit_note,
	create_credit_note,
	next_credit_note_number,
)


router = APIRouter(
	prefix="/credit-notes",
	tags=["credit-notes"],
	dependencies=[Depends(require_staff_or_admin)],
)


def _raise_api_error(*, code: str, message: str, http_status: int) -> None:
	raise HTTPException(
		status_code=http_status,
		detail={"error": code, "message": message},
	)


def _load_full_credit_note(db: Session, cn_id: int) -> CreditNote | None:
	return (
		db.execute(
			select(CreditNote)
			.where(CreditNote.id == cn_id)
			.options(
				selectinload(CreditNote.customer),
				selectinload(CreditNote.items).selectinload(CreditNoteItem.batch).selectinload(Batch.product),
			)
		)
		.scalars()
		.one_or_none()
	)


def _serialize_credit_note(cn: CreditNote) -> CreditNoteRead:
	by_rate: dict[Decimal, dict[str, Decimal]] = defaultdict(
		lambda: {"taxable": Decimal("0.00"), "gst": Decimal("0.00")}
	)
	items_out: list[CreditNoteItemRead] = []
	for it in cn.items:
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
			CreditNoteItemRead(
				id=it.id,
				created_at=it.created_at,
				updated_at=it.updated_at,
				credit_note_id=it.credit_note_id,
				batch_id=it.batch_id,
				quantity=it.quantity,
				free_quantity=it.free_quantity or Decimal("0.00"),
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

	cust = cn.customer
	return CreditNoteRead(
		id=cn.id,
		created_at=cn.created_at,
		updated_at=cn.updated_at,
		customer_id=cn.customer_id,
		customer_name=cust.name if cust else None,
		customer_address=cust.address if cust else None,
		customer_gstin=cust.gstin if cust else None,
		customer_dl_no_1=cust.dl_no_1 if cust else None,
		customer_dl_no_2=cust.dl_no_2 if cust else None,
		customer_phone=cust.phone if cust else None,
		credit_note_number=cn.credit_note_number,
		credit_note_date=cn.credit_note_date,
		status=cn.status,  # type: ignore[arg-type]
		restock=cn.restock,
		reason=cn.reason,
		discount_amount=cn.discount_amount,
		adjust_amount=cn.adjust_amount or Decimal("0.00"),
		subtotal_amount=cn.subtotal_amount or Decimal("0.00"),
		gst_amount=cn.gst_amount or Decimal("0.00"),
		cgst_amount=cn.cgst_amount or Decimal("0.00"),
		sgst_amount=cn.sgst_amount or Decimal("0.00"),
		total_amount=cn.total_amount,
		gst_breakup=breakup,
		items=items_out,
	)


@router.get("/next-number")
def get_next_cn_number_route(db: Session = Depends(get_db)) -> dict[str, str]:
	return {"next_credit_note_number": next_credit_note_number(db)}


@router.get("", response_model=list[CreditNoteListItemRead])
def list_credit_notes_route(
	db: Session = Depends(get_db),
	customer_id: int | None = Query(default=None),
) -> list[CreditNoteListItemRead]:
	stmt = (
		select(CreditNote)
		.where(CreditNote.is_deleted.is_(False))
		.options(selectinload(CreditNote.customer))
		.order_by(CreditNote.created_at.desc())
		.limit(200)
	)
	if customer_id is not None:
		stmt = stmt.where(CreditNote.customer_id == customer_id)
	rows = db.execute(stmt).scalars().all()
	return [
		CreditNoteListItemRead(
			id=cn.id,
			created_at=cn.created_at,
			updated_at=cn.updated_at,
			customer_id=cn.customer_id,
			customer_name=cn.customer.name if cn.customer else None,
			credit_note_number=cn.credit_note_number,
			credit_note_date=cn.credit_note_date,
			status=cn.status,  # type: ignore[arg-type]
			restock=cn.restock,
			reason=cn.reason,
			discount_amount=cn.discount_amount,
			subtotal_amount=cn.subtotal_amount or Decimal("0.00"),
			gst_amount=cn.gst_amount or Decimal("0.00"),
			total_amount=cn.total_amount,
		)
		for cn in rows
	]


@router.post(
	"",
	response_model=CreditNoteRead,
	status_code=status.HTTP_201_CREATED,
	responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def create_credit_note_route(
	payload: CreditNoteCreate,
	db: Session = Depends(get_db),
) -> CreditNoteRead:
	try:
		items = [
			CreateCreditNoteItemInput(
				batch_id=it.batch_id,
				quantity=it.quantity,
				free_quantity=it.free_quantity,
				gst_percent=it.gst_percent,
				unit_price_override=it.unit_price_override,
			)
			for it in payload.items
		]
		cn = create_credit_note(
			db,
			customer_id=payload.customer_id,
			items=items,
			restock=payload.restock,
			reason=payload.reason,
			discount_amount=payload.discount_amount,
			adjust_amount=payload.adjust_amount,
			credit_note_date=payload.credit_note_date,
			credit_note_number=payload.credit_note_number,
		)
		full = _load_full_credit_note(db, cn.id)
		assert full is not None
		return _serialize_credit_note(full)
	except ValidationError as e:
		_raise_api_error(code="VALIDATION_ERROR", message=str(e), http_status=status.HTTP_422_UNPROCESSABLE_ENTITY)
	except NotFoundError as e:
		_raise_api_error(code="NOT_FOUND", message=str(e), http_status=status.HTTP_404_NOT_FOUND)
	except BusinessRuleViolation as e:
		_raise_api_error(code="BUSINESS_RULE_VIOLATION", message=str(e), http_status=status.HTTP_409_CONFLICT)


@router.get("/{credit_note_id}", response_model=CreditNoteRead)
def get_credit_note_route(
	credit_note_id: int,
	db: Session = Depends(get_db),
) -> CreditNoteRead:
	if credit_note_id <= 0:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message="credit_note_id must be a positive integer",
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	cn = _load_full_credit_note(db, credit_note_id)
	if cn is None or cn.is_deleted or not cn.is_active:
		_raise_api_error(code="NOT_FOUND", message="credit note not found", http_status=status.HTTP_404_NOT_FOUND)
	assert cn is not None
	return _serialize_credit_note(cn)


@router.post("/{credit_note_id}/cancel", response_model=CreditNoteRead)
def cancel_credit_note_route(
	credit_note_id: int,
	db: Session = Depends(get_db),
) -> CreditNoteRead:
	try:
		cn = cancel_credit_note(db, credit_note_id=credit_note_id)
		full = _load_full_credit_note(db, cn.id)
		assert full is not None
		return _serialize_credit_note(full)
	except ValidationError as e:
		_raise_api_error(code="VALIDATION_ERROR", message=str(e), http_status=status.HTTP_422_UNPROCESSABLE_ENTITY)
	except NotFoundError as e:
		_raise_api_error(code="NOT_FOUND", message=str(e), http_status=status.HTTP_404_NOT_FOUND)
	except BusinessRuleViolation as e:
		_raise_api_error(code="BUSINESS_RULE_VIOLATION", message=str(e), http_status=status.HTTP_409_CONFLICT)
