# SSM Billing System — Features & Reference Guide

Complete overview of every feature implemented in **`billing-system`**, how it works, and where to find it in the UI and codebase.

---

## 1. Authentication & Role-Based Access
- **Where in UI:** `/login`, `/register` (sidebar **Logout** at bottom-left)
- **Where in Code:** [auth.py](app/api/v1/routers/auth.py), [AuthContext.jsx](frontend/src/auth/AuthContext.jsx), [LoginPage.jsx](frontend/src/pages/LoginPage.jsx)
- **How it works:**
  - Supports **Local JWT Auth** (`AUTH_MODE=legacy`, bootstrap admin configured via `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD`) and **Supabase Auth** (`AUTH_MODE=supabase`, verified via JWKS).
  - Protected routes require `admin` or `staff` role; unauthorized users are redirected to `/forbidden`.

---

## 2. Dashboard
- **Where in UI:** `/` (**Dashboard** in sidebar)
- **Where in Code:** [DashboardPage.jsx](frontend/src/pages/DashboardPage.jsx), `GET /api/v1/stock/dashboard` in [stock.py](app/api/v1/routers/stock.py)
- **How it works:**
  - Displays live totals for **Stock Units (`BAL`)**, **Stock Value (PTR & Cost)**, **Expiring Soon (≤90 days)**, **Expired**, **Low Stock (≤20)**, **Total Sales**, and **Customer / Invoice counts**.
  - Quick buttons to jump to **+ New Bill / Invoice** or **Open Stock Sheet**.

---

## 3. SSM Stock Sheet (Replaces Division Excel Tabs)
- **Where in UI:** `/stock` (**SSM Stock Sheet** in sidebar)
- **Where in Code:** [StockSheetPage.jsx](frontend/src/pages/StockSheetPage.jsx), [stock.py](app/api/v1/routers/stock.py)
- **How it works:**
  - **Filters:** Filter by **Division** (`Allendale`, `Indizen Resp`, `INDIZEN CD`, `BIODOSE`, `Vibcare`, etc.), search by **Medicine / Batch / Mfg**, toggle **In Stock Only (`BAL > 0`)**, or **Expiring ≤ 90 days**.
  - **On-Demand Column Picker:** Click **Columns** at top-right to toggle any field (`Recvd On`, `GST %`, `HSN`, `MRP`, `CP`, `Net Cost`, `Cost %`, `Ratio`, `Opening`, `APR`–`MAR` monthly sales, `BAL`), or use presets (**Quick View**, **+ Costing & Tax**, **All Columns**).
  - **Color-Blind Safe Badges:** `BAL` shows `OUT (0)`, `LOW (n)`, or green stock count; `Expiry` shows `EXP` or `SOON` badges.
  - **Inline Batch Editing:** Click **Edit** on any row to update `BAL`, `Expiry`, `GST %`, `MRP`, `New MRP`, `PTR`, `CP`, or `Net Cost`.
  - **Excel Import:** Click **Import Excel (`.xls` / `.xlsx`)** to import/update products, batches, and customers (CLI equivalent: [import_ssm_excel.py](scripts/import_ssm_excel.py)).

---

## 4. Billing & Tax Invoices
- **Where in UI:** `/invoices/new` (**Billing (New Invoice)**), `/invoices` (**Invoices**), `/invoices/:id`
- **Where in Code:** [InvoiceCreatePage.jsx](frontend/src/pages/InvoiceCreatePage.jsx), [InvoiceDetailPage.jsx](frontend/src/pages/InvoiceDetailPage.jsx), [billing_service.py](app/services/billing_service.py), [invoices.py](app/api/v1/routers/invoices.py)
- **How it works:**
  - **Auto-Increment Invoice No.:** Generates `J1251`, `J1252`, `J1253`, … sequentially (editable if needed).
  - **Customer Defaults:** Selecting a customer auto-fills their `GSTIN`, `DL No.s`, `Address`, `Notes`, and **`Default Discount %`**. Click **Edit Customer Defaults** right on the billing screen to update and save defaults back to that customer.
  - **Fast Medicine Search:** Press `/` or `Ctrl+K` to focus search, type medicine name or batch, use `↑`/`↓` + `Enter` to add to the bill.
  - **Dynamic PTR Formula:** Defaults to `(New MRP × 0.80) / (1 + GST% / 100)`. Changing `GST %` (`0%`, `5%`, `12%`, `18%`) recalculates `PTR` automatically, or you can override `PTR` manually per line.
  - **Free Qty & Atomic Stock:** Deducts **`Qty + Free`** from batch `BAL` inside a `SELECT ... FOR UPDATE` transaction (and restores stock if the invoice is cancelled).
  - **Multi-Rate GST Breakup:** Calculates `Taxable`, `CGST`, and `SGST` grouped by each GST slab present on the bill.

---

## 5. Credit Notes (Customer Returns)
- **Where in UI:** `/credit-notes/new` (**Credit Note (Return)**), `/credit-notes` (**Credit Notes**), `/credit-notes/:id`
- **Where in Code:** [CreditNoteCreatePage.jsx](frontend/src/pages/CreditNoteCreatePage.jsx), [CreditNoteDetailPage.jsx](frontend/src/pages/CreditNoteDetailPage.jsx), [credit_note_service.py](app/services/credit_note_service.py), [credit_notes.py](app/api/v1/routers/credit_notes.py)
- **How it works:**
  - **Auto-Increment CN No.:** Generates `CN101`, `CN102`, `CN103`, … sequentially.
  - **Inventory Option (`restock`):** Checkbox **"Add returned Qty + Free back to inventory (+BAL)"** — leave unchecked for expired/damaged returns, check for salable returns.
  - **All-Batch Search:** Searches all batches (including `BAL = 0` and expired batches) with `/` or `Ctrl+K` keyboard navigation.
  - **Editable `Rate`, `Qty`, `Free`, `GST %`:** Supports custom return rates (e.g., 50% of MRP) and multi-rate GST breakup.

---

## 6. Customers & Purchase vs Return Summary
- **Where in UI:** `/customers` (**Customers**), `/customers/new` (**Add Customer**), `/customers/:id`
- **Where in Code:** [CustomersPage.jsx](frontend/src/pages/CustomersPage.jsx), [CustomerDetailPage.jsx](frontend/src/pages/CustomerDetailPage.jsx), [customers.py](app/api/v1/routers/customers.py)
- **How it works:**
  - Stores `Name`, `Phone`, `Email`, `Address`, `GSTIN`, `DL No. 1`, `DL No. 2`, **`Default Discount (%)`**, and **`Notes / Offer / Doctor`**.
  - Customer Detail & Credit Notes List display **Total Purchased**, **Total Returned**, and **Net Sales** (`GET /api/v1/customers/{id}/summary`).

---

## 7. 1-Page Dot-Matrix Print Template
- **Where in UI:** **Print / Save PDF** button (or `Ctrl+P`) on any Tax Invoice (`/invoices/:id`) or Credit Note (`/credit-notes/:id`)
- **Where in Code:** [PrintDocumentTemplate.jsx](frontend/src/components/PrintDocumentTemplate.jsx), `@media print` in [index.css](frontend/src/styles/index.css)
- **How it works:**
  - Hides the sidebar and action buttons during printing.
  - Uses monospace `Courier New` with dashed dividers with company details (`Name`, `Address`, `GSTIN`, `DL No.s`) configured via `VITE_COMPANY_*` environment variables.
  - Uses full-height flex layout (`95vh`) so the GST summary, `NET PAYABLE`, and `E. & O. E.` stay pinned at the bottom of **1 single page** regardless of item count.

---

## 8. Readability & Accessibility Controls
- **Where in UI:** Sidebar bottom → **Display & Accessibility ▸**
- **Where in Code:** [AccessibilityContext.jsx](frontend/src/auth/AccessibilityContext.jsx), [Sidebar.jsx](frontend/src/components/Sidebar.jsx), [index.css](frontend/src/styles/index.css)
- **How it works:**
  - **Text Size:** `A-` (14px), `A` (16px), `A+` (18px), `A++` (20px) — scales all text, inputs, and tables proportionally.
  - **Theme:** `Light`, `High Contrast` (pure black/white with strong borders & yellow focus/hover), and `Dark`.
  - **Row Spacing:** `Compact`, `Comfy`, `Spacious` — adjusts table row padding and button/input heights.
  - **Clear Readable Font:** Toggles `Verdana / Tahoma` with extra letter-spacing for easier digit reading.
  - **Reduce Motion:** Disables transitions/animations.
  - **Sticky Table Headers & Aligned Numbers:** Headers stay pinned while scrolling (`.table-wrap`), with zebra striping and `tabular-nums` alignment.
  - **Print Isolation:** All accessibility settings apply on screen only and never alter printed invoices or credit notes.
