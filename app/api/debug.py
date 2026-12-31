from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import Field
from sqlalchemy.orm import Session

from app.db.models.batch import Batch
from app.db.session import get_db
from app.schemas.base import SchemaBase


router = APIRouter(prefix="/debug", tags=["debug"])


class TransactionTestRequest(SchemaBase):
	"""DEBUG ONLY: input for transaction rollback test."""

	batch_id: int = Field(..., gt=0)
	delta: int = Field(1, description="Quantity increment applied inside transaction before forced failure")


class TransactionTestResponse(SchemaBase):
	"""DEBUG ONLY: shows before/after quantities to confirm rollback."""

	batch_id: int
	quantity_before: int
	quantity_inside_tx: int
	quantity_after: int
	rolled_back: bool


@router.post(
	"/transaction-test",
	status_code=status.HTTP_200_OK,
	response_model=TransactionTestResponse,
)
def transaction_test(
	payload: TransactionTestRequest,
	db: Session = Depends(get_db),
) -> TransactionTestResponse:
	"""DEBUG ONLY.

	Creates an intentional failure inside a DB transaction after modifying a batch.
	Then verifies the change was rolled back.
	"""
	batch = db.get(Batch, payload.batch_id)
	if batch is None:
		raise HTTPException(
			status_code=status.HTTP_404_NOT_FOUND,
			detail={"error": "NOT_FOUND", "message": "batch not found"},
		)

	quantity_before = int(batch.quantity)
	quantity_inside = quantity_before

	try:
		locked = db.get(Batch, payload.batch_id, with_for_update=True)
		assert locked is not None
		locked.quantity = locked.quantity + payload.delta
		db.flush()
		quantity_inside = int(locked.quantity)
		raise RuntimeError("DEBUG: forced exception to validate rollback")
	except Exception:
		db.rollback()
		pass

	# Ensure we read fresh state after rollback.
	db.expire_all()
	batch_after = db.get(Batch, payload.batch_id)
	assert batch_after is not None
	quantity_after = int(batch_after.quantity)

	return TransactionTestResponse(
		batch_id=payload.batch_id,
		quantity_before=quantity_before,
		quantity_inside_tx=quantity_inside,
		quantity_after=quantity_after,
		rolled_back=(quantity_after == quantity_before),
	)
