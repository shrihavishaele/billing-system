from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.batch import Batch
from app.db.models.customer import Customer
from app.db.models.product import Product


SKIP_SHEETS = {"Customer", "CALCI", "Sheet2"}


@dataclass
class ImportSummary:
	products_created: int = 0
	products_updated: int = 0
	batches_created: int = 0
	batches_updated: int = 0
	customers_created: int = 0
	customers_updated: int = 0
	skipped_rows: int = 0


def _to_str(val: Any) -> str:
	if val is None:
		return ""
	if isinstance(val, float):
		if val.is_integer():
			return str(int(val))
		return str(val).strip()
	return str(val).strip()


def _to_decimal(val: Any) -> Decimal | None:
	if val is None or val == "":
		return None
	if isinstance(val, (int, float)):
		try:
			d = Decimal(str(val))
			if d.is_nan() or d.is_infinite():
				return None
			return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
		except (InvalidOperation, ValueError):
			return None
	s = str(val).strip().replace("*", "").replace("%", "").replace(",", "")
	if not s or s.startswith("#"):
		return None
	try:
		d = Decimal(s)
		return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
	except (InvalidOperation, ValueError):
		return None


def _to_int(val: Any) -> int | None:
	if val is None or val == "":
		return None
	if isinstance(val, (int, float)):
		return int(round(val))
	s = str(val).strip().replace("*", "").replace(",", "")
	if not s:
		return None
	try:
		return int(round(float(s)))
	except ValueError:
		return None


def _parse_gst_percent(val: Any, default: Decimal = Decimal("5.00")) -> Decimal:
	if val is None or val == "":
		return default
	if isinstance(val, (int, float)):
		d = Decimal(str(val))
		# Excel stores 12% as 0.12
		if Decimal("0") < d < Decimal("1"):
			d = d * Decimal("100")
		return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
	d = _to_decimal(val)
	if d is None:
		return default
	if Decimal("0") < d < Decimal("1"):
		d = d * Decimal("100")
	return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _parse_expiry_date(val: Any) -> date | None:
	if val is None or val == "":
		return None
	if isinstance(val, (datetime, date)):
		return val.date() if isinstance(val, datetime) else val
	s = _to_str(val)
	# Formats: MM/YY or MM/YYYY
	m = re.match(r"^(\d{1,2})/(\d{2,4})$", s)
	if m:
		month = int(m.group(1))
		year = int(m.group(2))
		if year < 100:
			year += 2000
		if 1 <= month <= 12:
			last_day = calendar.monthrange(year, month)[1]
			return date(year, month, last_day)
	return None


def _parse_received_date(val: Any, datemode: int = 0) -> date | None:
	if val is None or val == "":
		return None
	if isinstance(val, (datetime, date)):
		return val.date() if isinstance(val, datetime) else val
	if isinstance(val, (int, float)) and val > 20000:
		try:
			import xlrd  # type: ignore

			dt_tuple = xlrd.xldate_as_tuple(float(val), datemode)
			return date(dt_tuple[0], dt_tuple[1], dt_tuple[2])
		except Exception:
			pass
	s = _to_str(val).rstrip("`")
	m = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{2,4})$", s)
	if m:
		d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
		if y < 100:
			y += 2000
		try:
			return date(y, mo, d)
		except ValueError:
			return None
	return None


def _read_sheets(file_bytes: bytes, filename: str) -> tuple[dict[str, list[list[Any]]], int]:
	ext = Path(filename).suffix.lower()
	sheets: dict[str, list[list[Any]]] = {}
	datemode = 0
	if ext == ".xls":
		import xlrd  # type: ignore

		wb = xlrd.open_workbook(file_contents=file_bytes)
		datemode = wb.datemode
		for name in wb.sheet_names():
			sh = wb.sheet_by_name(name)
			rows = [sh.row_values(r) for r in range(sh.nrows)]
			sheets[name] = rows
	elif ext in {".xlsx", ".xlsm"}:
		import io
		import openpyxl  # type: ignore

		wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
		for name in wb.sheetnames:
			sh = wb[name]
			rows = [list(r) for r in sh.iter_rows(values_only=True)]
			sheets[name] = rows
	else:
		raise ValueError(f"Unsupported Excel format: {ext}. Please upload .xls or .xlsx.")
	return sheets, datemode


def _make_sku(division: str, name: str, pack: str) -> str:
	raw = f"{division}-{name}-{pack}".upper()
	slug = re.sub(r"[^A-Z0-9]+", "-", raw).strip("-")
	return slug[:64]


def _import_customers_sheet(db: Session, rows: list[list[Any]], summary: ImportSummary) -> None:
	existing_by_name = {
		c.name.strip().lower(): c
		for c in db.execute(select(Customer).where(Customer.is_deleted.is_(False))).scalars().all()
	}

	i = 0
	while i < len(rows):
		row = rows[i]
		b_val = _to_str(row[1]) if len(row) > 1 else ""
		if b_val.lower().startswith("to"):
			name = _to_str(row[2]) if len(row) > 2 else ""
			if not name:
				# Sometimes "To:Dr.S.Sunil MD" is inside col B
				name = re.sub(r"^to\s*:?\s*", "", b_val, flags=re.IGNORECASE).strip()
			if not name:
				i += 1
				continue

			addr_parts = []
			dl1 = None
			dl2 = None
			gstin = None
			phone = None
			notes_parts = []
			disc_pct = Decimal("0.00")

			for offset in range(3):
				if i + offset >= len(rows):
					break
				r = rows[i + offset]
				a_v = _to_str(r[0]) if len(r) > 0 else ""
				b_v = _to_str(r[1]) if len(r) > 1 else ""
				c_v = _to_str(r[2]) if len(r) > 2 else ""
				g_v = _to_str(r[6]) if len(r) > 6 else ""
				h_v = _to_str(r[7]) if len(r) > 7 else ""
				i_v = _to_str(r[8]) if len(r) > 8 else ""
				l_v = _to_str(r[11]) if len(r) > 11 else ""
				m_v = _to_str(r[12]) if len(r) > 12 else ""

				if offset > 0 and b_v and not b_v.lower().startswith("to"):
					addr_parts.append(b_v)
				if offset > 0 and c_v and "m." in c_v.lower() or "mob" in c_v.lower():
					m_phone = re.search(r"(\d{10})", c_v)
					if m_phone:
						phone = m_phone.group(1)

				label = (g_v + " " + h_v).lower()
				if "gstin" in label and i_v:
					cand = re.sub(r"\s+", "", i_v).upper()
					if len(cand) == 15:
						gstin = cand
				elif "dl" in label and i_v:
					if dl1 is None:
						dl1 = i_v[:64]
					elif dl2 is None:
						dl2 = i_v[:64]

				for txt in (a_v, l_v, m_v):
					if not txt:
						continue
					m_phone = re.search(r"\b(\d{10})\b", txt)
					if m_phone and not phone:
						phone = m_phone.group(1)
					m_pct = re.match(r"^(\d+(?:\.\d+)?)%$", txt)
					if m_pct and disc_pct == Decimal("0.00"):
						disc_pct = Decimal(m_pct.group(1)).quantize(Decimal("0.01"))
					elif txt.lower() not in {"gst", "ur"} and not txt.isdigit():
						notes_parts.append(txt)

			address = ", ".join(addr_parts)[:512] if addr_parts else None
			notes = " | ".join(dict.fromkeys(notes_parts))[:512] if notes_parts else None
			key = name.lower()
			cust = existing_by_name.get(key)
			if cust is None:
				cust = Customer(
					name=name[:255],
					phone=phone,
					address=address,
					gstin=gstin,
					dl_no_1=dl1,
					dl_no_2=dl2,
					default_discount_percent=disc_pct,
					notes=notes,
				)
				db.add(cust)
				db.flush()
				existing_by_name[key] = cust
				summary.customers_created += 1
			else:
				cust.phone = cust.phone or phone
				cust.address = cust.address or address
				cust.gstin = cust.gstin or gstin
				cust.dl_no_1 = cust.dl_no_1 or dl1
				cust.dl_no_2 = cust.dl_no_2 or dl2
				if disc_pct > 0 and cust.default_discount_percent == Decimal("0.00"):
					cust.default_discount_percent = disc_pct
				if notes and not cust.notes:
					cust.notes = notes
				summary.customers_updated += 1
			i += 3
			continue
		i += 1


def import_ssm_workbook(db: Session, *, file_bytes: bytes, filename: str) -> ImportSummary:
	sheets, datemode = _read_sheets(file_bytes, filename)
	summary = ImportSummary()

	# 1) Customers
	if "Customer" in sheets:
		_import_customers_sheet(db, sheets["Customer"], summary)

	# Preload existing products & batches
	products_by_sku: dict[str, Product] = {
		p.sku: p for p in db.execute(select(Product).where(Product.is_deleted.is_(False))).scalars().all()
	}
	batches_by_key: dict[tuple[int, str], Batch] = {
		(b.product_id, b.batch_number): b
		for b in db.execute(select(Batch).where(Batch.is_deleted.is_(False))).scalars().all()
	}

	# 2) Division stock sheets
	for sheet_name, rows in sheets.items():
		if sheet_name in SKIP_SHEETS:
			continue

		# Find header row containing "Prouduct Name" or "Product Name"
		header_idx = None
		col_map: dict[str, int] = {}
		for r_idx, row in enumerate(rows[:10]):
			normalized_cells = [_to_str(c).lower() for c in row]
			if any("prouduct name" in c or "product name" in c for c in normalized_cells):
				header_idx = r_idx
				for c_idx, cell in enumerate(normalized_cells):
					if cell and cell not in col_map:
						col_map[cell] = c_idx
				break

		if header_idx is None:
			continue

		def _col(*names: str) -> int | None:
			for n in names:
				if n in col_map:
					return col_map[n]
			return None

		c_recvd = _col("recvd on", "date")
		c_gst = _col("gst %")
		c_name = _col("prouduct name", "product name")
		c_hsn = _col("hsn")
		c_pack = _col("pack")
		c_mfg = _col("mfg")
		c_batch = _col("batch no.", "batch no")
		c_exp = _col("expiry")
		c_mrp = _col("mrp")
		c_new_mrp = _col("new mrp")
		c_ptr = _col("ptr", "ptr /0.35")
		c_cp = _col("cp", "rate")
		c_net_cost = _col("net cost")
		c_open = _col("opening", "qty")
		c_bal = _col("bal")

		if c_name is None or c_batch is None:
			continue

		for row in rows[header_idx + 1 :]:
			prod_name = _to_str(row[c_name]) if c_name < len(row) else ""
			batch_no = _to_str(row[c_batch]) if c_batch < len(row) else ""
			if not prod_name or not batch_no:
				continue

			exp_date = _parse_expiry_date(row[c_exp] if c_exp is not None and c_exp < len(row) else None)
			if exp_date is None:
				summary.skipped_rows += 1
				continue

			pack = _to_str(row[c_pack]) if c_pack is not None and c_pack < len(row) else ""
			hsn = _to_str(row[c_hsn]) if c_hsn is not None and c_hsn < len(row) else ""
			mfg = _to_str(row[c_mfg]) if c_mfg is not None and c_mfg < len(row) else ""
			gst_pct = _parse_gst_percent(row[c_gst] if c_gst is not None and c_gst < len(row) else None)

			mrp = _to_decimal(row[c_mrp] if c_mrp is not None and c_mrp < len(row) else None)
			new_mrp = _to_decimal(row[c_new_mrp] if c_new_mrp is not None and c_new_mrp < len(row) else None)
			ptr = _to_decimal(row[c_ptr] if c_ptr is not None and c_ptr < len(row) else None)
			cp = _to_decimal(row[c_cp] if c_cp is not None and c_cp < len(row) else None)
			net_cost = _to_decimal(row[c_net_cost] if c_net_cost is not None and c_net_cost < len(row) else None)
			recvd = _parse_received_date(
				row[c_recvd] if c_recvd is not None and c_recvd < len(row) else None,
				datemode=datemode,
			)

			opening_qty = _to_int(row[c_open] if c_open is not None and c_open < len(row) else None) or 0
			bal_qty = _to_int(row[c_bal] if c_bal is not None and c_bal < len(row) else None)
			if bal_qty is None:
				bal_qty = opening_qty
			if bal_qty < 0:
				bal_qty = 0

			sku = _make_sku(sheet_name, prod_name, pack)
			product = products_by_sku.get(sku)
			if product is None:
				product = Product(
					name=prod_name[:255],
					sku=sku,
					mrp=new_mrp or mrp,
					purchase_price=net_cost or cp,
					division=sheet_name[:64],
					hsn=hsn[:32] if hsn else None,
					pack=pack[:32] if pack else None,
					mfg=mfg[:64] if mfg else None,
					gst_percent=gst_pct,
				)
				db.add(product)
				db.flush()
				products_by_sku[sku] = product
				summary.products_created += 1
			else:
				product.division = product.division or sheet_name[:64]
				product.hsn = product.hsn or (hsn[:32] if hsn else None)
				product.pack = product.pack or (pack[:32] if pack else None)
				product.mfg = product.mfg or (mfg[:64] if mfg else None)
				if new_mrp or mrp:
					product.mrp = new_mrp or mrp
				summary.products_updated += 1

			# Ensure unique (product_id, batch_number)
			candidate_batch_no = batch_no
			existing_batch = batches_by_key.get((product.id, candidate_batch_no))
			if existing_batch is not None and existing_batch.expiry_date != exp_date:
				suffix = 2
				while (product.id, f"{batch_no}-{suffix}") in batches_by_key:
					suffix += 1
				candidate_batch_no = f"{batch_no}-{suffix}"
				existing_batch = None

			if existing_batch is None:
				batch = Batch(
					product_id=product.id,
					batch_number=candidate_batch_no,
					expiry_date=exp_date,
					quantity=bal_qty,
					received_date=recvd,
					opening_qty=max(opening_qty, 0),
					mrp=mrp,
					new_mrp=new_mrp or mrp,
					ptr=ptr,
					cp=cp,
					net_cost=net_cost,
					gst_percent=gst_pct if (c_gst is not None and c_gst < len(row) and row[c_gst] != "") else None,
				)
				db.add(batch)
				db.flush()
				batches_by_key[(product.id, candidate_batch_no)] = batch
				summary.batches_created += 1
			else:
				existing_batch.quantity = bal_qty
				existing_batch.opening_qty = max(opening_qty, 0)
				existing_batch.mrp = mrp or existing_batch.mrp
				existing_batch.new_mrp = new_mrp or existing_batch.new_mrp
				existing_batch.ptr = ptr or existing_batch.ptr
				existing_batch.cp = cp or existing_batch.cp
				existing_batch.net_cost = net_cost or existing_batch.net_cost
				summary.batches_updated += 1

	db.commit()
	return summary
