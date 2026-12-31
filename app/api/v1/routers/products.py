from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi import Response
from sqlalchemy.orm import Session

from app.api.deps import require_staff_or_admin
from app.db.session import get_db
from app.schemas.batch import BatchRead
from app.schemas.error import ErrorResponse
from pydantic import Field

from app.schemas.base import SchemaBase
from app.schemas.product import ProductCreate, ProductRead, ProductUpdate
from app.services.batch_service import (
	BatchConflictError,
	BatchProductNotFoundError,
	BatchValidationError,
	create_batch,
)
from app.services.product_service import (
	ProductConflictError,
	ProductNotFoundError,
	ProductValidationError,
	create_product,
	delete_product,
	get_product,
	list_products,
	update_product,
)
from fastapi import Query


router = APIRouter(
	prefix="/products",
	tags=["products"],
	dependencies=[Depends(require_staff_or_admin)],
)


def _raise_api_error(*, code: str, message: str, http_status: int) -> None:
	raise HTTPException(
		status_code=http_status,
		detail={"error": code, "message": message},
	)


@router.get(
	"",
	response_model=list[ProductRead],
	responses={
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def list_products_route(
	db: Session = Depends(get_db),
	q: str | None = Query(default=None),
	limit: int = Query(default=50, ge=1, le=200),
	offset: int = Query(default=0, ge=0),
) -> list[ProductRead]:
	try:
		return list_products(db, q=q, limit=limit, offset=offset)
	except ProductValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except Exception:
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)


@router.get(
	"/{product_id}",
	response_model=ProductRead,
	responses={
		404: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def get_product_route(product_id: int, db: Session = Depends(get_db)) -> ProductRead:
	try:
		return get_product(db, product_id=product_id)
	except ProductValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except ProductNotFoundError as e:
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
	"",
	response_model=ProductRead,
	status_code=status.HTTP_201_CREATED,
	responses={
		409: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def create_product_route(
	payload: ProductCreate,
	db: Session = Depends(get_db),
) -> ProductRead:
	try:
		product = create_product(
			db,
			name=payload.name,
			sku=payload.sku,
			mrp=payload.mrp,
			purchase_price=payload.purchase_price,
			division=payload.division,
			hsn=payload.hsn,
			pack=payload.pack,
			mfg=payload.mfg,
			gst_percent=payload.gst_percent,
		)
		return product
	except ProductValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except ProductConflictError as e:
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
	"/{product_id}/batches",
	response_model=list[BatchRead],
	responses={
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def list_batches_for_product_route(
	product_id: int,
	db: Session = Depends(get_db),
) -> list[BatchRead]:
	if product_id <= 0:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message="product_id must be a positive integer",
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)

	# Ensure product exists and is active.
	try:
		get_product(db, product_id=product_id)
	except ProductValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except ProductNotFoundError as e:
		_raise_api_error(
			code="NOT_FOUND",
			message=str(e),
			http_status=status.HTTP_404_NOT_FOUND,
		)

	# Keep list implementation local for now.
	from sqlalchemy import select
	from app.db.models.batch import Batch

	try:
		batches = (
			db.execute(
				select(Batch)
				.where(Batch.product_id == product_id)
				.where(Batch.is_deleted.is_(False))
				.where(Batch.is_active.is_(True))
				.order_by(Batch.expiry_date.asc(), Batch.id.asc())
			)
			.scalars()
			.all()
		)
		return list(batches)
	except Exception:
		_raise_api_error(
			code="INTERNAL_ERROR",
			message="Internal error",
			http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
		)


class BatchCreatePayload(SchemaBase):
	batch_number: str = Field(min_length=1)
	expiry_date: date
	quantity: int = Field(ge=0)
	received_date: date | None = None
	opening_qty: int | None = Field(default=None, ge=0)
	mrp: Decimal | None = Field(default=None, ge=0)
	new_mrp: Decimal | None = Field(default=None, ge=0)
	ptr: Decimal | None = Field(default=None, ge=0)
	cp: Decimal | None = Field(default=None, ge=0)
	net_cost: Decimal | None = Field(default=None, ge=0)
	gst_percent: Decimal | None = Field(default=None, ge=0, le=100)


@router.post(
	"/{product_id}/batches",
	response_model=BatchRead,
	status_code=status.HTTP_201_CREATED,
	responses={
		409: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def create_batch_for_product_route(
	product_id: int,
	payload: BatchCreatePayload,
	db: Session = Depends(get_db),
) -> BatchRead:
	if product_id <= 0:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message="product_id must be a positive integer",
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)

	try:
		batch = create_batch(
			db,
			product_id=product_id,
			batch_number=payload.batch_number,
			expiry_date=payload.expiry_date,
			quantity=payload.quantity,
			received_date=payload.received_date,
			opening_qty=payload.opening_qty,
			mrp=payload.mrp,
			new_mrp=payload.new_mrp,
			ptr=payload.ptr,
			cp=payload.cp,
			net_cost=payload.net_cost,
			gst_percent=payload.gst_percent,
		)
		return batch
	except BatchProductNotFoundError as e:
		_raise_api_error(
			code="NOT_FOUND",
			message=str(e),
			http_status=status.HTTP_404_NOT_FOUND,
		)
	except BatchValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except BatchConflictError as e:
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


@router.patch(
	"/{product_id}",
	response_model=ProductRead,
	responses={
		404: {"model": ErrorResponse},
		409: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def update_product_route(
	product_id: int,
	payload: ProductUpdate,
	db: Session = Depends(get_db),
) -> ProductRead:
	try:
		data = payload.model_dump(exclude_unset=True)
		product = update_product(db, product_id=product_id, **data)
		return product
	except ProductValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except ProductNotFoundError as e:
		_raise_api_error(
			code="NOT_FOUND",
			message=str(e),
			http_status=status.HTTP_404_NOT_FOUND,
		)
	except ProductConflictError as e:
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


@router.delete(
	"/{product_id}",
	status_code=status.HTTP_204_NO_CONTENT,
	response_class=Response,
	responses={
		404: {"model": ErrorResponse},
		422: {"model": ErrorResponse},
		500: {"model": ErrorResponse},
	},
)
def delete_product_route(product_id: int, db: Session = Depends(get_db)) -> Response:
	try:
		delete_product(db, product_id=product_id)
		return Response(status_code=status.HTTP_204_NO_CONTENT)
	except ProductValidationError as e:
		_raise_api_error(
			code="VALIDATION_ERROR",
			message=str(e),
			http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
		)
	except ProductNotFoundError as e:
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
