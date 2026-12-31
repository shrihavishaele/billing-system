from __future__ import annotations

import io
import zipfile
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_admin, require_staff_or_admin
from app.core.config import get_settings
from app.db.models.batch import Batch
from app.db.models.customer import Customer
from app.db.models.invoice import Invoice
from app.db.models.invoice_item import InvoiceItem
from app.db.models.product import Product
from app.db.session import get_db
from app.services.billing_service import compute_ptr
from app.services.excel_import_service import import_ssm_workbook


router = APIRouter(
	prefix="/stock",
	tags=["stock"],
	dependencies=[Depends(require_staff_or_admin)],
)

_MONTH_KEYS = {
	4: "APR",
	5: "MAY",
	6: "JUN",
	7: "JUL",
	8: "AUG",
	9: "SEP",
	10: "OCT",
	11: "NOV",
	12: "DEC",
	1: "JAN",
	2: "FEB",
	3: "MAR",
}


class StockRowRead(BaseModel):
	batch_id: int
	product_id: int
	division: str | None = None
	received_date: date | None = None
	gst_percent: Decimal
	product_name: str
	sku: str
	hsn: str | None = None
	pack: str | None = None
	mfg: str | None = None
	batch_number: str
	expiry_date: date
	mrp: Decimal | None = None
	new_mrp: Decimal | None = None
	ptr: Decimal | None = None
	cp: Decimal | None = None
	net_cost: Decimal | None = None
	cost_percent: Decimal | None = None
	ratio: Decimal | None = None
	opening_qty: int = 0
	bal: int = 0
	monthly_sales: dict[str, int] = Field(default_factory=dict)


class StockSheetResponse(BaseModel):
	divisions: list[str]
	rows: list[StockRowRead]


class StockBatchUpdate(BaseModel):
	quantity: int | None = Field(default=None, ge=0)
	expiry_date: date | None = None
	mrp: Decimal | None = Field(default=None, ge=0)
	new_mrp: Decimal | None = Field(default=None, ge=0)
	ptr: Decimal | None = Field(default=None, ge=0)
	cp: Decimal | None = Field(default=None, ge=0)
	net_cost: Decimal | None = Field(default=None, ge=0)
	gst_percent: Decimal | None = Field(default=None, ge=0, le=100)


class DashboardSummary(BaseModel):
	total_products: int
	total_batches: int
	total_stock_units: int
	total_stock_value_ptr: Decimal
	total_stock_value_cost: Decimal
	expiring_soon_count: int
	expired_count: int
	low_stock_count: int
	total_customers: int
	total_invoices: int
	total_sales_amount: Decimal


@router.get("", response_model=StockSheetResponse)
def get_stock_sheet(
	db: Session = Depends(get_db),
	division: str | None = Query(default=None),
	q: str | None = Query(default=None),
	in_stock_only: bool = Query(default=False),
	expiring_days: int | None = Query(default=None, ge=0, le=730),
) -> StockSheetResponse:
	divisions = [
		d
		for d in db.execute(
			select(Product.division)
			.where(Product.is_deleted.is_(False), Product.division.is_not(None))
			.distinct()
			.order_by(Product.division.asc())
		)
		.scalars()
		.all()
		if d
	]

	stmt = (
		select(Batch)
		.join(Batch.product)
		.where(Batch.is_deleted.is_(False), Batch.is_active.is_(True))
		.where(Product.is_deleted.is_(False), Product.is_active.is_(True))
		.options(selectinload(Batch.product))
	)

	if division:
		stmt = stmt.where(Product.division == division)
	if in_stock_only:
		stmt = stmt.where(Batch.quantity > 0)
	if expiring_days is not None:
		cutoff = date.today() + timedelta(days=expiring_days)
		stmt = stmt.where(Batch.expiry_date <= cutoff)
	if q and q.strip():
		ql = q.strip().lower()
		stmt = stmt.where(
			func.lower(Product.name).contains(ql)
			| func.lower(Batch.batch_number).contains(ql)
			| func.lower(func.coalesce(Product.mfg, "")).contains(ql)
		)

	stmt = stmt.order_by(Product.division.asc(), Product.name.asc(), Batch.expiry_date.asc())
	batches = db.execute(stmt).scalars().all()

	# Aggregate monthly sales from confirmed invoices
	monthly_by_batch: dict[int, dict[str, int]] = defaultdict(lambda: {m: 0 for m in _MONTH_KEYS.values()})
	if batches:
		batch_ids = [b.id for b in batches]
		sales_rows = db.execute(
			select(
				InvoiceItem.batch_id,
				Invoice.invoice_date,
				InvoiceItem.quantity,
				InvoiceItem.free_quantity,
			)
			.join(InvoiceItem.invoice)
			.where(
				InvoiceItem.batch_id.in_(batch_ids),
				InvoiceItem.is_deleted.is_(False),
				Invoice.is_deleted.is_(False),
				Invoice.status == "CONFIRMED",
			)
		).all()
		for b_id, inv_date, qty, free_qty in sales_rows:
			if inv_date is not None:
				m_key = _MONTH_KEYS.get(inv_date.month)
				if m_key:
					monthly_by_batch[b_id][m_key] += int(qty or 0) + int(free_qty or 0)

	rows_out: list[StockRowRead] = []
	for b in batches:
		p = b.product
		gst_pct = b.gst_percent if b.gst_percent is not None else p.gst_percent
		new_mrp = b.new_mrp or b.mrp or p.mrp
		ptr = b.ptr if b.ptr is not None else (compute_ptr(new_mrp, gst_pct) if new_mrp is not None else None)
		net_cost = b.net_cost if b.net_cost is not None else (
			(b.cp * Decimal("1.10")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if b.cp is not None else None
		)
		cost_pct = None
		ratio = None
		if net_cost and net_cost > 0 and new_mrp and new_mrp > 0:
			cost_pct = ((net_cost / new_mrp) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
			ratio = (new_mrp / net_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

		rows_out.append(
			StockRowRead(
				batch_id=b.id,
				product_id=p.id,
				division=p.division,
				received_date=b.received_date,
				gst_percent=gst_pct,
				product_name=p.name,
				sku=p.sku,
				hsn=p.hsn,
				pack=p.pack,
				mfg=p.mfg,
				batch_number=b.batch_number,
				expiry_date=b.expiry_date,
				mrp=b.mrp or p.mrp,
				new_mrp=new_mrp,
				ptr=ptr,
				cp=b.cp,
				net_cost=net_cost,
				cost_percent=cost_pct,
				ratio=ratio,
				opening_qty=b.opening_qty or 0,
				bal=b.quantity,
				monthly_sales=monthly_by_batch[b.id],
			)
		)

	return StockSheetResponse(divisions=divisions, rows=rows_out)


@router.patch("/batches/{batch_id}", response_model=StockRowRead)
def update_stock_batch(
	batch_id: int,
	payload: StockBatchUpdate,
	db: Session = Depends(get_db),
) -> StockRowRead:
	batch = db.execute(
		select(Batch)
		.join(Batch.product)
		.where(
			Batch.id == batch_id,
			Batch.is_deleted.is_(False),
			Batch.is_active.is_(True),
			Product.is_deleted.is_(False),
			Product.is_active.is_(True),
		)
		.options(selectinload(Batch.product))
	).scalar_one_or_none()
	if batch is None:
		raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found")

	data = payload.model_dump(exclude_unset=True)
	for field, val in data.items():
		setattr(batch, field, val)
	db.add(batch)
	db.commit()
	db.refresh(batch)

	p = batch.product
	gst_pct = batch.gst_percent if batch.gst_percent is not None else p.gst_percent
	new_mrp = batch.new_mrp or batch.mrp or p.mrp
	ptr = batch.ptr if batch.ptr is not None else (compute_ptr(new_mrp, gst_pct) if new_mrp is not None else None)
	return StockRowRead(
		batch_id=batch.id,
		product_id=p.id,
		division=p.division,
		received_date=batch.received_date,
		gst_percent=gst_pct,
		product_name=p.name,
		sku=p.sku,
		hsn=p.hsn,
		pack=p.pack,
		mfg=p.mfg,
		batch_number=batch.batch_number,
		expiry_date=batch.expiry_date,
		mrp=batch.mrp or p.mrp,
		new_mrp=new_mrp,
		ptr=ptr,
		cp=batch.cp,
		net_cost=batch.net_cost,
		opening_qty=batch.opening_qty or 0,
		bal=batch.quantity,
		monthly_sales={m: 0 for m in _MONTH_KEYS.values()},
	)


@router.get("/dashboard", response_model=DashboardSummary)
def get_dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummary:
	today = date.today()
	soon = today + timedelta(days=90)

	total_products = db.execute(
		select(func.count(Product.id)).where(Product.is_deleted.is_(False), Product.is_active.is_(True))
	).scalar_one()
	batches = (
		db.execute(
			select(Batch)
			.where(Batch.is_deleted.is_(False), Batch.is_active.is_(True))
			.options(selectinload(Batch.product))
		)
		.scalars()
		.all()
	)

	total_units = 0
	val_ptr = Decimal("0.00")
	val_cost = Decimal("0.00")
	expiring_soon = 0
	expired = 0
	low_stock = 0

	for b in batches:
		qty = b.quantity or 0
		total_units += qty
		if b.expiry_date < today and qty > 0:
			expired += 1
		elif today <= b.expiry_date <= soon and qty > 0:
			expiring_soon += 1
		if 0 < qty <= 20:
			low_stock += 1

		p = b.product
		gst_pct = b.gst_percent if b.gst_percent is not None else (p.gst_percent if p else Decimal("5.00"))
		new_mrp = b.new_mrp or b.mrp or (p.mrp if p else None)
		ptr = b.ptr if b.ptr is not None else (compute_ptr(new_mrp, gst_pct) if new_mrp is not None else Decimal("0.00"))
		cost = b.net_cost or b.cp or Decimal("0.00")
		val_ptr += ptr * Decimal(qty)
		val_cost += cost * Decimal(qty)

	total_customers = db.execute(
		select(func.count(Customer.id)).where(Customer.is_deleted.is_(False), Customer.is_active.is_(True))
	).scalar_one()
	total_invoices = db.execute(
		select(func.count(Invoice.id)).where(Invoice.is_deleted.is_(False), Invoice.status == "CONFIRMED")
	).scalar_one()
	total_sales = db.execute(
		select(func.coalesce(func.sum(Invoice.total_amount), Decimal("0.00"))).where(
			Invoice.is_deleted.is_(False), Invoice.status == "CONFIRMED"
		)
	).scalar_one()

	return DashboardSummary(
		total_products=int(total_products),
		total_batches=len(batches),
		total_stock_units=total_units,
		total_stock_value_ptr=val_ptr.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
		total_stock_value_cost=val_cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
		expiring_soon_count=expiring_soon,
		expired_count=expired,
		low_stock_count=low_stock,
		total_customers=int(total_customers),
		total_invoices=int(total_invoices),
		total_sales_amount=Decimal(total_sales).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
	)


@router.post("/import-excel", dependencies=[Depends(require_admin)])
async def import_excel_route(
	file: UploadFile = File(...),
	db: Session = Depends(get_db),
) -> dict[str, int]:
	settings = get_settings()
	filename = file.filename or ""
	ext = Path(filename).suffix.lower()
	if ext not in {".xls", ".xlsx"}:
		raise HTTPException(
			status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
			detail="Only .xls and .xlsx files are supported",
		)

	max_bytes = settings.MAX_EXCEL_UPLOAD_BYTES
	chunk_size = 64 * 1024
	chunks: list[bytes] = []
	total = 0
	while True:
		chunk = await file.read(chunk_size)
		if not chunk:
			break
		total += len(chunk)
		if total > max_bytes:
			raise HTTPException(
				status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
				detail=f"File exceeds maximum allowed size of {max_bytes} bytes",
			)
		chunks.append(chunk)
	content = b"".join(chunks)

	if ext == ".xls" and not content.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
		raise HTTPException(
			status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
			detail="Invalid .xls file header",
		)
	if ext == ".xlsx":
		if not content.startswith(b"PK\x03\x04"):
			raise HTTPException(
				status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
				detail="Invalid .xlsx file header",
			)
		try:
			with zipfile.ZipFile(io.BytesIO(content)) as zf:
				infos = zf.infolist()
				if len(infos) > 200 or sum(i.file_size for i in infos) > 25 * 1024 * 1024:
					raise HTTPException(
						status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
						detail="XLSX archive exceeds safe expansion limits",
					)
		except zipfile.BadZipFile:
			raise HTTPException(
				status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
				detail="Invalid or corrupted .xlsx file",
			)

	try:
		summary = import_ssm_workbook(db, file_bytes=content, filename=filename)
	except ValueError as e:
		raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
	return {
		"products_created": summary.products_created,
		"products_updated": summary.products_updated,
		"batches_created": summary.batches_created,
		"batches_updated": summary.batches_updated,
		"customers_created": summary.customers_created,
		"customers_updated": summary.customers_updated,
		"skipped_rows": summary.skipped_rows,
	}
