import { useEffect, useMemo, useState } from 'react'

import { apiJson } from '../api/client.js'

const MONTH_COLS = ['APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC', 'JAN', 'FEB', 'MAR']

const ALL_COLUMNS = [
  { key: 'division', label: 'Division', group: 'meta' },
  { key: 'received_date', label: 'Recvd On', group: 'meta' },
  { key: 'gst_percent', label: 'GST %', group: 'meta' },
  { key: 'product_name', label: 'Product Name', group: 'core' },
  { key: 'hsn', label: 'HSN', group: 'meta' },
  { key: 'pack', label: 'Pack', group: 'core' },
  { key: 'mfg', label: 'Mfg', group: 'core' },
  { key: 'batch_number', label: 'Batch No.', group: 'core' },
  { key: 'expiry_date', label: 'Expiry', group: 'core' },
  { key: 'mrp', label: 'MRP', group: 'cost' },
  { key: 'new_mrp', label: 'New MRP', group: 'core' },
  { key: 'ptr', label: 'PTR', group: 'core' },
  { key: 'cp', label: 'CP', group: 'cost' },
  { key: 'net_cost', label: 'Net Cost', group: 'cost' },
  { key: 'cost_percent', label: 'Cost %', group: 'cost' },
  { key: 'ratio', label: 'Ratio', group: 'cost' },
  { key: 'opening_qty', label: 'Opening', group: 'monthly' },
  ...MONTH_COLS.map((m) => ({ key: `m_${m}`, label: m, group: 'monthly' })),
  { key: 'bal', label: 'BAL', group: 'core' },
]

const DEFAULT_VISIBLE = new Set([
  'division',
  'gst_percent',
  'product_name',
  'pack',
  'mfg',
  'batch_number',
  'expiry_date',
  'new_mrp',
  'ptr',
  'bal',
])

export default function StockSheetPage() {
  const [divisions, setDivisions] = useState([])
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [division, setDivision] = useState('')
  const [search, setSearch] = useState('')
  const [inStockOnly, setInStockOnly] = useState(false)
  const [expiringOnly, setExpiringOnly] = useState(false)

  const [visibleCols, setVisibleCols] = useState(() => new Set(DEFAULT_VISIBLE))
  const [showColPicker, setShowColPicker] = useState(false)

  const [editingRow, setEditingRow] = useState(null)
  const [editValues, setEditValues] = useState({})
  const [savingEdit, setSavingEdit] = useState(false)

  const [importing, setImporting] = useState(false)
  const [importMsg, setImportMsg] = useState('')

  async function fetchStock() {
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams()
      if (division) params.set('division', division)
      if (search.trim()) params.set('q', search.trim())
      if (inStockOnly) params.set('in_stock_only', 'true')
      if (expiringOnly) params.set('expiring_days', '90')
      const qs = params.toString()
      const data = await apiJson(`/api/v1/stock${qs ? `?${qs}` : ''}`)
      setDivisions(data.divisions || [])
      setRows(data.rows || [])
    } catch (err) {
      setError(err?.message || 'Failed to load stock sheet')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchStock()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [division, inStockOnly, expiringOnly])

  function toggleCol(key) {
    setVisibleCols((prev) => {
      const next = new Set(prev)
      if (next.has(key)) next.delete(key)
      else next.add(key)
      return next
    })
  }

  function applyPreset(preset) {
    if (preset === 'quick') {
      setVisibleCols(new Set(DEFAULT_VISIBLE))
    } else if (preset === 'costing') {
      setVisibleCols(new Set(ALL_COLUMNS.filter((c) => c.group !== 'monthly').map((c) => c.key)))
    } else if (preset === 'all') {
      setVisibleCols(new Set(ALL_COLUMNS.map((c) => c.key)))
    }
  }

  const totals = useMemo(() => {
    let bal = 0
    let ptrVal = 0
    let costVal = 0
    for (const r of rows) {
      const q = Number(r.bal || 0)
      bal += q
      ptrVal += q * Number(r.ptr || 0)
      costVal += q * Number(r.net_cost || r.cp || 0)
    }
    return { bal, ptrVal, costVal }
  }, [rows])

  async function onImportExcel(e) {
    const file = e.target.files?.[0]
    if (!file) return
    setImporting(true)
    setImportMsg('')
    setError('')
    try {
      const formData = new FormData()
      formData.append('file', file)
      const res = await apiJson('/api/v1/stock/import-excel', {
        method: 'POST',
        body: formData,
      })
      setImportMsg(
        `Imported: ${res.products_created} new products, ${res.batches_created} new batches (${res.batches_updated} updated), ${res.customers_created} new customers.`
      )
      await fetchStock()
    } catch (err) {
      setError(err?.message || 'Excel import failed')
    } finally {
      setImporting(false)
      e.target.value = ''
    }
  }

  function startEdit(row) {
    setEditingRow(row)
    setEditValues({
      quantity: row.bal,
      expiry_date: row.expiry_date,
      mrp: row.mrp ?? '',
      new_mrp: row.new_mrp ?? '',
      ptr: row.ptr ?? '',
      cp: row.cp ?? '',
      net_cost: row.net_cost ?? '',
      gst_percent: row.gst_percent ?? 5,
    })
  }

  async function saveEdit(e) {
    e.preventDefault()
    if (!editingRow) return
    setSavingEdit(true)
    try {
      const payload = {
        quantity: Number(editValues.quantity),
        expiry_date: editValues.expiry_date,
        mrp: editValues.mrp === '' ? null : editValues.mrp,
        new_mrp: editValues.new_mrp === '' ? null : editValues.new_mrp,
        ptr: editValues.ptr === '' ? null : editValues.ptr,
        cp: editValues.cp === '' ? null : editValues.cp,
        net_cost: editValues.net_cost === '' ? null : editValues.net_cost,
        gst_percent: editValues.gst_percent === '' ? null : editValues.gst_percent,
      }
      await apiJson(`/api/v1/stock/batches/${editingRow.batch_id}`, {
        method: 'PATCH',
        json: payload,
      })
      setEditingRow(null)
      await fetchStock()
    } catch (err) {
      setError(err?.message || 'Failed to update batch')
    } finally {
      setSavingEdit(false)
    }
  }

  const activeCols = ALL_COLUMNS.filter((c) => visibleCols.has(c.key))

  function renderCell(row, key) {
    if (key.startsWith('m_')) {
      const m = key.slice(2)
      const val = row.monthly_sales?.[m] ?? 0
      return val > 0 ? val : ''
    }
    switch (key) {
      case 'gst_percent':
        return `${Number(row.gst_percent)}%`
      case 'expiry_date': {
        const today = new Date().toISOString().slice(0, 10)
        const soon = new Date(Date.now() + 90 * 86400000).toISOString().slice(0, 10)
        if (row.expiry_date < today) {
          return <span className="badge badge-danger">{row.expiry_date} · EXP</span>
        }
        if (row.expiry_date <= soon) {
          return <span className="badge badge-warn">{row.expiry_date} · SOON</span>
        }
        return row.expiry_date
      }
      case 'bal':
        if (row.bal <= 0) return <span className="badge badge-danger">OUT (0)</span>
        if (row.bal <= 20) return <span className="badge badge-warn">LOW ({row.bal})</span>
        return <span className="badge badge-ok">{row.bal}</span>
      case 'mrp':
      case 'new_mrp':
      case 'ptr':
      case 'cp':
      case 'net_cost':
      case 'cost_percent':
      case 'ratio':
        return row[key] != null ? Number(row[key]).toFixed(2) : ''
      default:
        return row[key] ?? ''
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <h1 style={{ margin: 0 }}>SSM Stock Sheet</h1>
          <div className="hint-text">
            Use Filters to narrow by division or expiry, click Columns to show/hide fields on demand, or click Edit to update BAL/prices.
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <label className="btn" style={{ border: '1px solid #d1d5db', borderRadius: 6, padding: '6px 12px', cursor: 'pointer', fontSize: 13 }}>
            {importing ? 'Importing…' : 'Import Excel (.xls / .xlsx)'}
            <input type="file" accept=".xls,.xlsx" onChange={onImportExcel} style={{ display: 'none' }} disabled={importing} />
          </label>
          <button
            type="button"
            className="btn"
            onClick={() => setShowColPicker((s) => !s)}
            style={{ border: '1px solid #d1d5db', borderRadius: 6, padding: '6px 12px', fontSize: 13 }}
          >
            Columns ({activeCols.length}/{ALL_COLUMNS.length})
          </button>
        </div>
      </div>

      {importMsg ? <div style={{ padding: 10, background: '#ecfdf5', border: '1px solid #a7f3d0', borderRadius: 6, fontSize: 13 }}>{importMsg}</div> : null}
      {error ? <div role="alert" style={{ color: '#b91c1c' }}>{error}</div> : null}

      {/* Filters */}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          fetchStock()
        }}
        style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center', padding: 12, background: '#f9fafb', borderRadius: 8, border: '1px solid #e5e7eb' }}
      >
        <select value={division} onChange={(e) => setDivision(e.target.value)} style={{ padding: '6px 10px', borderRadius: 6, border: '1px solid #d1d5db' }}>
          <option value="">All Divisions</option>
          {divisions.map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>

        <input
          type="text"
          placeholder="Search medicine, batch, mfg…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ padding: '6px 10px', borderRadius: 6, border: '1px solid #d1d5db', minWidth: 220 }}
        />
        <button type="submit" className="btn" style={{ padding: '6px 12px' }}>Search</button>

        <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13 }}>
          <input type="checkbox" checked={inStockOnly} onChange={(e) => setInStockOnly(e.target.checked)} />
          In Stock Only (BAL &gt; 0)
        </label>

        <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13 }}>
          <input type="checkbox" checked={expiringOnly} onChange={(e) => setExpiringOnly(e.target.checked)} />
          Expiring ≤ 90 days
        </label>
      </form>

      {/* On-Demand Column Picker */}
      {showColPicker ? (
        <div style={{ padding: 12, border: '1px solid #d1d5db', borderRadius: 8, background: '#fff', display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
            <strong style={{ fontSize: 13 }}>Show / Hide Columns on Demand</strong>
            <div style={{ display: 'flex', gap: 6 }}>
              <button type="button" className="btn" onClick={() => applyPreset('quick')} style={{ fontSize: 12 }}>Quick View</button>
              <button type="button" className="btn" onClick={() => applyPreset('costing')} style={{ fontSize: 12 }}>+ Costing &amp; Tax</button>
              <button type="button" className="btn" onClick={() => applyPreset('all')} style={{ fontSize: 12 }}>All Columns (incl. Monthly)</button>
            </div>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            {ALL_COLUMNS.map((col) => (
              <label key={col.key} style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 12 }}>
                <input type="checkbox" checked={visibleCols.has(col.key)} onChange={() => toggleCol(col.key)} />
                {col.label}
              </label>
            ))}
          </div>
        </div>
      ) : null}

      {/* Summary bar */}
      <div style={{ display: 'flex', gap: 20, fontSize: 13, padding: '8px 12px', background: '#fefce8', border: '1px solid #fde047', borderRadius: 6, flexWrap: 'wrap' }}>
        <span><strong>Rows:</strong> {rows.length}</span>
        <span><strong>Total BAL:</strong> {totals.bal}</span>
        <span><strong>Total PTR Value:</strong> ₹{totals.ptrVal.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
        <span><strong>Total Cost Value:</strong> ₹{totals.costVal.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
      </div>

      {/* Edit modal/drawer */}
      {editingRow ? (
        <form onSubmit={saveEdit} style={{ padding: 14, border: '1px solid #93c5fd', background: '#eff6ff', borderRadius: 8, display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <strong>Edit Batch: {editingRow.product_name} ({editingRow.batch_number})</strong>
            <button type="button" onClick={() => setEditingRow(null)}>Close</button>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: 10 }}>
            <label style={{ fontSize: 12 }}>BAL (Qty)
              <input type="number" min="0" value={editValues.quantity} onChange={(e) => setEditValues({ ...editValues, quantity: e.target.value })} style={{ width: '100%' }} />
            </label>
            <label style={{ fontSize: 12 }}>Expiry
              <input type="date" value={editValues.expiry_date} onChange={(e) => setEditValues({ ...editValues, expiry_date: e.target.value })} style={{ width: '100%' }} />
            </label>
            <label style={{ fontSize: 12 }}>GST %
              <input type="number" step="0.01" value={editValues.gst_percent} onChange={(e) => setEditValues({ ...editValues, gst_percent: e.target.value })} style={{ width: '100%' }} />
            </label>
            <label style={{ fontSize: 12 }}>MRP
              <input type="number" step="0.01" value={editValues.mrp} onChange={(e) => setEditValues({ ...editValues, mrp: e.target.value })} style={{ width: '100%' }} />
            </label>
            <label style={{ fontSize: 12 }}>New MRP
              <input type="number" step="0.01" value={editValues.new_mrp} onChange={(e) => setEditValues({ ...editValues, new_mrp: e.target.value })} style={{ width: '100%' }} />
            </label>
            <label style={{ fontSize: 12 }}>PTR
              <input type="number" step="0.01" value={editValues.ptr} onChange={(e) => setEditValues({ ...editValues, ptr: e.target.value })} style={{ width: '100%' }} />
            </label>
            <label style={{ fontSize: 12 }}>CP
              <input type="number" step="0.01" value={editValues.cp} onChange={(e) => setEditValues({ ...editValues, cp: e.target.value })} style={{ width: '100%' }} />
            </label>
            <label style={{ fontSize: 12 }}>Net Cost
              <input type="number" step="0.01" value={editValues.net_cost} onChange={(e) => setEditValues({ ...editValues, net_cost: e.target.value })} style={{ width: '100%' }} />
            </label>
          </div>
          <div>
            <button type="submit" className="btn" disabled={savingEdit}>{savingEdit ? 'Saving…' : 'Save Changes'}</button>
          </div>
        </form>
      ) : null}

      {/* Table */}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              {activeCols.map((c) => (
                <th key={c.key} style={{ textAlign: 'left' }}>{c.label}</th>
              ))}
              <th style={{ textAlign: 'left' }}>Action</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={activeCols.length + 1} style={{ padding: 16 }}>Loading stock…</td></tr>
            ) : rows.length === 0 ? (
              <tr><td colSpan={activeCols.length + 1} style={{ padding: 16 }}>No stock rows found.</td></tr>
            ) : (
              rows.map((row) => (
                <tr key={row.batch_id} style={{ borderBottom: '1px solid #f3f4f6' }}>
                  {activeCols.map((c) => (
                    <td key={c.key} style={{ padding: '7px 10px', whiteSpace: 'nowrap' }}>
                      {renderCell(row, c.key)}
                    </td>
                  ))}
                  <td style={{ padding: '7px 10px' }}>
                    <button type="button" onClick={() => startEdit(row)} style={{ fontSize: 12, padding: '3px 8px' }}>
                      Edit
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
