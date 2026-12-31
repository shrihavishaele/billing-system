from __future__ import annotations

import logging
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_staff_or_admin
from app.db.models.credit_note import CreditNote
from app.db.models.invoice import Invoice
from app.db.session import get_db
from app.schemas.customer import CustomerCreate, CustomerRead, CustomerUpdate
from app.schemas.error import ErrorResponse
from app.services.customer_service import (
	CustomerNotFoundError,
	CustomerValidationError,
	create_customer,
	delete_customer,
	get_customer,
	list_customers,
	update_customer,
)


router = APIRouter(
	prefix="/customers",
	tags=["customers"],
	dependencies=[Depends(require_staff_or_admin)],
)


logger = logging.getLogger(__name__)


def _raise_api_error(*, code: str, message: str, http_status: int) -> None:
	raise HTTPException(
		status_code=http_status,
		detail={"error": code, "message": message},
	)


@router.post(
	"",
	response_model=CustomerRead,
	status_code=status.HTTP_201_CREATED,
	responses={
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def create_customer_route(
	payload: CustomerCreate,
	db: Session = Depends(get_db),
) -> CustomerRead:
	try:
		customer = create_customer(
			db,
			name=payload.name,
			phone=payload.phone,
			email=str(payload.email) if payload.email is not None else None,
			address=payload.address,
			gstin=payload.gstin,
			dl_no_1=payload.dl_no_1,
			dl_no_2=payload.dl_no_2,
			default_discount_percent=payload.default_discount_percent,
			notes=payload.notes,
		)
		return customer
	except CustomerValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except Exception:
		logger.exception("create_customer_failed")
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)



@router.get(
	"",
	response_model=list[CustomerRead],
	responses={
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def list_customers_route(
	db: Session = Depends(get_db),
	q: str | None = Query(default=None),
	limit: int = Query(default=50, ge=1, le=200),
	offset: int = Query(default=0, ge=0),
) -> list[CustomerRead]:
	try:
		return list_customers(db, q=q, limit=limit, offset=offset)
	except CustomerValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except Exception:
		logger.exception("list_customers_failed")
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)


@router.get(
	"/{customer_id}",
	response_model=CustomerRead,
	responses={
		404: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def get_customer_route(
	customer_id: int,
	db: Session = Depends(get_db),
) -> CustomerRead:
	try:
		customer = get_customer(db, customer_id=customer_id)
		return customer
	except CustomerValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except CustomerNotFoundError as e:
		_raise_api_error(
			code="NOT_FOUND",
			message=str(e),
			http_status=status.HTTP_404_NOT_FOUND,
		)
	except Exception:
		logger.exception("get_customer_failed")
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)


@router.patch(
	"/{customer_id}",
	response_model=CustomerRead,
	responses={
		404: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def update_customer_route(
	customer_id: int,
	payload: CustomerUpdate,
	db: Session = Depends(get_db),
) -> CustomerRead:
	try:
		data = payload.model_dump(exclude_unset=True)
		if "email" in data:
			data["email"] = str(data["email"]) if data["email"] is not None else None
		customer = update_customer(
			db,
			customer_id=customer_id,
			**data,
		)
		return customer
	except CustomerValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except CustomerNotFoundError as e:
		_raise_api_error(
			code="NOT_FOUND",
			message=str(e),
			http_status=status.HTTP_404_NOT_FOUND,
		)
	except Exception:
		logger.exception("update_customer_failed")
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)


@router.delete(
	"/{customer_id}",
	status_code=status.HTTP_204_NO_CONTENT,
	response_class=Response,
	responses={
		404: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def delete_customer_route(customer_id: int, db: Session = Depends(get_db)) -> Response:
	try:
		delete_customer(db, customer_id=customer_id)
		return Response(status_code=status.HTTP_204_NO_CONTENT)
	except CustomerValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except CustomerNotFoundError as e:
		_raise_api_error(
			code="NOT_FOUND",
			message=str(e),
			http_status=status.HTTP_404_NOT_FOUND,
		)
	except Exception:
		logger.exception("delete_customer_failed")
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)


@router.get("/{customer_id}/summary")
def get_customer_summary_route(customer_id: int, db: Session = Depends(get_db)) -> dict:
	get_customer(db, customer_id=customer_id)
	inv_row = db.execute(
		select(
			func.count(Invoice.id),
			func.coalesce(func.sum(Invoice.total_amount), Decimal("0.00")),
		).where(
			Invoice.customer_id == customer_id,
			Invoice.is_deleted.is_(False),
			Invoice.status == "CONFIRMED",
		)
	).one()
	cn_row = db.execute(
		select(
			func.count(CreditNote.id),
			func.coalesce(func.sum(CreditNote.total_amount), Decimal("0.00")),
		).where(
			CreditNote.customer_id == customer_id,
			CreditNote.is_deleted.is_(False),
			CreditNote.status == "CONFIRMED",
		)
	).one()
	total_invoiced = Decimal(inv_row[1])
	total_credited = Decimal(cn_row[1])
	return {
		"customer_id": customer_id,
		"invoice_count": int(inv_row[0]),
		"total_invoiced": str(total_invoiced),
		"credit_note_count": int(cn_row[0]),
		"total_credited": str(total_credited),
		"net_sales": str(total_invoiced - total_credited),
	}
