import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { apiJson } from '../api/client.js'

function computePtr(mrp, gstPct) {
  const m = Number(mrp || 0)
  const g = Number(gstPct || 0)
  if (m <= 0) return 0
  return Math.round(((m * 0.8) / (1 + g / 100)) * 100) / 100
}

export default function InvoiceCreatePage() {
  const navigate = useNavigate()

  const [customers, setCustomers] = useState([])
  const [customerSearch, setCustomerSearch] = useState('')
  const [selectedCustomerId, setSelectedCustomerId] = useState('')

  const [stockRows, setStockRows] = useState([])
  const [medSearch, setMedSearch] = useState('')
  const [activeMatchIdx, setActiveMatchIdx] = useState(0)
  const [announcement, setAnnouncement] = useState('')
  const medSearchRef = useRef(null)

  const [invoiceNumber, setInvoiceNumber] = useState('')
  const [invoiceDate, setInvoiceDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [discountPercent, setDiscountPercent] = useState('0')
  const [adjustAmount, setAdjustAmount] = useState('0')

  const [editingDefaults, setEditingDefaults] = useState(false)
  const [custDefaultDisc, setCustDefaultDisc] = useState('0')
  const [custNotes, setCustNotes] = useState('')
  const [savingCustDefaults, setSavingCustDefaults] = useState(false)

  const [billItems, setBillItems] = useState([])
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const [custs, stock, nextInv] = await Promise.all([
          apiJson('/api/v1/customers?limit=200'),
          apiJson('/api/v1/stock?in_stock_only=true'),
          apiJson('/api/v1/invoices/next-number'),
        ])
        if (!active) return
        setCustomers(Array.isArray(custs) ? custs : [])
        setStockRows(stock?.rows || [])
        setInvoiceNumber(nextInv?.next_invoice_number || 'J1251')
      } catch (err) {
        if (active) setError(err?.message || 'Failed to load billing data')
      }
    }
    load()
    return () => {
      active = false
    }
  }, [])

  const selectedCustomer = useMemo(
    () => customers.find((c) => String(c.id) === String(selectedCustomerId)) || null,
    [customers, selectedCustomerId]
  )

  function onSelectCustomer(id) {
    setSelectedCustomerId(id)
    const c = customers.find((x) => String(x.id) === String(id))
    if (c) {
      const defDisc = c.default_discount_percent ?? '0'
      setDiscountPercent(String(defDisc))
      setCustDefaultDisc(String(defDisc))
      setCustNotes(c.notes || '')
    }
    setEditingDefaults(false)
  }

  async function saveCustomerDefaults() {
    if (!selectedCustomer) return
    setSavingCustDefaults(true)
    setError('')
    try {
      const updated = await apiJson(`/api/v1/customers/${selectedCustomer.id}`, {
        method: 'PATCH',
        json: {
          default_discount_percent: Number(custDefaultDisc || 0),
          notes: custNotes.trim() || null,
        },
      })
      setCustomers((prev) => prev.map((c) => (c.id === updated.id ? updated : c)))
      setDiscountPercent(String(updated.default_discount_percent ?? 0))
      setEditingDefaults(false)
    } catch (err) {
      setError(err?.message || 'Failed to update customer defaults')
    } finally {
      setSavingCustDefaults(false)
    }
  }

  const filteredCustomers = useMemo(() => {
    const q = customerSearch.trim().toLowerCase()
    if (!q) return customers
    return customers.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        (c.gstin && c.gstin.toLowerCase().includes(q)) ||
        (c.phone && c.phone.includes(q))
    )
  }, [customers, customerSearch])

  const medMatches = useMemo(() => {
    const q = medSearch.trim().toLowerCase()
    if (!q) return []
    return stockRows
      .filter(
        (r) =>
          r.product_name.toLowerCase().includes(q) ||
          r.batch_number.toLowerCase().includes(q)
      )
      .slice(0, 15)
  }, [stockRows, medSearch])

  useEffect(() => {
    function onKeyDown(e) {
      if ((e.ctrlKey && e.key.toLowerCase() === 'k') || (e.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName))) {
        e.preventDefault()
        medSearchRef.current?.focus()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  function addBatchToBill(row) {
    setError('')
    setAnnouncement(`Added ${row.product_name} (${row.batch_number}) to invoice`)
    setBillItems((prev) => {
      const existing = prev.find((it) => it.batch_id === row.batch_id)
      if (existing) {
        return prev.map((it) =>
          it.batch_id === row.batch_id ? { ...it, quantity: it.quantity + 1 } : it
        )
      }
      const gst = Number(row.gst_percent ?? 5)
      const baseMrp = Number(row.new_mrp ?? row.mrp ?? 0)
      const ptr = row.ptr != null ? Number(row.ptr) : computePtr(baseMrp, gst)
      return [
        ...prev,
        {
          batch_id: row.batch_id,
          product_name: row.product_name,
          pack: row.pack,
          mfg: row.mfg,
          hsn: row.hsn,
          batch_number: row.batch_number,
          expiry_date: row.expiry_date,
          bal: row.bal,
          mrp: baseMrp,
          quantity: 1,
          free_quantity: 0,
          gst_percent: gst,
          ptr,
          ptr_overridden: false,
        },
      ]
    })
    setMedSearch('')
  }

  function updateLine(batchId, patch) {
    setBillItems((prev) =>
      prev.map((it) => {
        if (it.batch_id !== batchId) return it
        const next = { ...it, ...patch }
        if ('gst_percent' in patch && !next.ptr_overridden) {
          next.ptr = computePtr(next.mrp, next.gst_percent)
        }
        return next
      })
    )
  }

  function removeLine(batchId) {
    setBillItems((prev) => prev.filter((it) => it.batch_id !== batchId))
  }

  const summary = useMemo(() => {
    const discPct = Number(discountPercent || 0)
    const adj = Number(adjustAmount || 0)
    let subTotal = 0
    let discAmt = 0
    let totalGst = 0
    let totalUnits = 0
    const byRate = {}

    for (const it of billItems) {
      const qty = Number(it.quantity || 0)
      const free = Number(it.free_quantity || 0)
      const ptr = Number(it.ptr || 0)
      const gstPct = Number(it.gst_percent || 0)

      totalUnits += qty + free
      const val = Math.round(ptr * qty * 100) / 100
      const lineDisc = Math.round(((val * discPct) / 100) * 100) / 100
      const taxable = Math.round((val - lineDisc) * 100) / 100
      const gst = Math.round(((taxable * gstPct) / 100) * 100) / 100

      subTotal += val
      discAmt += lineDisc
      totalGst += gst

      const key = gstPct.toFixed(2)
      if (!byRate[key]) byRate[key] = { gst_percent: gstPct, taxable: 0, gst: 0 }
      byRate[key].taxable += taxable
      byRate[key].gst += gst
    }

    const netTotal = subTotal - discAmt
    const netPayable = netTotal + totalGst + adj
    const breakup = Object.values(byRate).sort((a, b) => a.gst_percent - b.gst_percent)

    return { subTotal, discAmt, netTotal, totalGst, netPayable, totalUnits, breakup }
  }, [billItems, discountPercent, adjustAmount])

  async function onSubmit(e) {
    e.preventDefault()
    if (!selectedCustomerId) {
      setError('Please select a customer.')
      return
    }
    if (billItems.length === 0) {
      setError('Please search and add at least one medicine.')
      return
    }
    for (const it of billItems) {
      const need = Number(it.quantity || 0) + Number(it.free_quantity || 0)
      if (need > it.bal) {
        setError(`Insufficient stock for ${it.product_name} (${it.batch_number}): have ${it.bal}, need ${need}`)
        return
      }
    }

    setSubmitting(true)
    setError('')
    try {
      const created = await apiJson('/api/v1/invoices', {
        method: 'POST',
        json: {
          customer_id: Number(selectedCustomerId),
          invoice_number: invoiceNumber.trim() || null,
          invoice_date: invoiceDate || null,
          discount_amount: Number(discountPercent || 0),
          adjust_amount: Number(adjustAmount || 0),
          items: billItems.map((it) => ({
            batch_id: it.batch_id,
            quantity: Number(it.quantity),
            free_quantity: Number(it.free_quantity || 0),
            gst_percent: Number(it.gst_percent),
            unit_price_override: Number(it.ptr),
          })),
        },
      })
      navigate(`/invoices/${created.id}`)
    } catch (err) {
      setError(err?.message || 'Failed to create invoice')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form onSubmit={onSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <h1 style={{ margin: 0 }}>New Tax Invoice</h1>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <label style={{ fontSize: 13 }}>
            Invoice No:{' '}
            <input
              type="text"
              value={invoiceNumber}
              onChange={(e) => setInvoiceNumber(e.target.value)}
              style={{ width: 100, padding: '4px 8px', fontWeight: 700 }}
            />
          </label>
          <label style={{ fontSize: 13 }}>
            Date:{' '}
            <input
              type="date"
              value={invoiceDate}
              onChange={(e) => setInvoiceDate(e.target.value)}
              style={{ padding: '4px 8px' }}
            />
          </label>
        </div>
      </div>

      {error ? <div role="alert" style={{ padding: 10, background: '#fef2f2', border: '1px solid #fecaca', borderRadius: 6, color: '#b91c1c' }}>{error}</div> : null}

      {/* 1. Customer Selection + Editable Defaults */}
      <div style={{ padding: 14, border: '1px solid #e5e7eb', borderRadius: 8, background: '#f9fafb', display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
          <input
            type="text"
            placeholder="Filter customer name / GSTIN…"
            value={customerSearch}
            onChange={(e) => setCustomerSearch(e.target.value)}
            style={{ padding: '6px 10px', borderRadius: 6, border: '1px solid #d1d5db', minWidth: 200 }}
          />
          <select
            value={selectedCustomerId}
            onChange={(e) => onSelectCustomer(e.target.value)}
            required
            style={{ padding: '6px 10px', borderRadius: 6, border: '1px solid #d1d5db', minWidth: 280, flex: 1 }}
          >
            <option value="">-- Select Customer --</option>
            {filteredCustomers.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} {c.gstin ? `(${c.gstin})` : '(UR)'}
              </option>
            ))}
          </select>
          <Link to="/customers/new" style={{ fontSize: 13 }}>+ New Customer</Link>
        </div>

        {selectedCustomer ? (
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 10, fontSize: 13, paddingTop: 6, borderTop: '1px solid #e5e7eb' }}>
            <div>
              <div><strong>{selectedCustomer.name}</strong> {selectedCustomer.address ? `· ${selectedCustomer.address}` : ''}</div>
              <div style={{ opacity: 0.8 }}>
                GSTIN: {selectedCustomer.gstin || 'Unregistered'} · DL: {[selectedCustomer.dl_no_1, selectedCustomer.dl_no_2].filter(Boolean).join(', ') || '—'}
                {selectedCustomer.notes ? ` · Notes: ${selectedCustomer.notes}` : ''}
              </div>
            </div>
            <button type="button" onClick={() => setEditingDefaults((v) => !v)} style={{ fontSize: 12, padding: '4px 10px' }}>
              {editingDefaults ? 'Cancel' : 'Edit Customer Defaults'}
            </button>
          </div>
        ) : null}

        {selectedCustomer && editingDefaults ? (
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'flex-end', padding: 10, background: '#fff', borderRadius: 6, border: '1px solid #d1d5db' }}>
            <label style={{ fontSize: 12 }}>
              Default Disc %
              <input
                type="number"
                step="0.01"
                min="0"
                max="100"
                value={custDefaultDisc}
                onChange={(e) => setCustDefaultDisc(e.target.value)}
                style={{ display: 'block', width: 100, padding: '4px 8px' }}
              />
            </label>
            <label style={{ fontSize: 12, flex: 1, minWidth: 220 }}>
              Notes / Offer / Doctor
              <input
                type="text"
                value={custNotes}
                onChange={(e) => setCustNotes(e.target.value)}
                style={{ display: 'block', width: '100%', padding: '4px 8px' }}
              />
            </label>
            <button type="button" onClick={saveCustomerDefaults} disabled={savingCustDefaults} className="btn">
              {savingCustDefaults ? 'Saving…' : 'Save Defaults'}
            </button>
          </div>
        ) : null}
      </div>

      {/* 2. Search & Add Medicine (Name, Batch, Expiry) */}
      <div style={{ position: 'relative' }}>
        <div className="sr-only" aria-live="polite">{announcement}</div>
        <input
          ref={medSearchRef}
          type="text"
          aria-label="Search medicine name or batch number"
          placeholder="Search medicine name or batch number to add to bill… (Press / or Ctrl+K)"
          value={medSearch}
          onChange={(e) => {
            setMedSearch(e.target.value)
            setActiveMatchIdx(0)
          }}
          onKeyDown={(e) => {
            if (medMatches.length === 0) return
            if (e.key === 'ArrowDown') {
              e.preventDefault()
              setActiveMatchIdx((i) => Math.min(i + 1, medMatches.length - 1))
            } else if (e.key === 'ArrowUp') {
              e.preventDefault()
              setActiveMatchIdx((i) => Math.max(i - 1, 0))
            } else if (e.key === 'Enter') {
              e.preventDefault()
              const chosen = medMatches[activeMatchIdx] || medMatches[0]
              if (chosen) addBatchToBill(chosen)
            } else if (e.key === 'Escape') {
              setMedSearch('')
            }
          }}
          style={{ width: '100%' }}
        />
        <div className="hint-text" style={{ marginTop: 4 }}>
          Tip: Press <code>/</code> or <code>Ctrl+K</code> to focus search · <code>↑</code>/<code>↓</code> + <code>Enter</code> to add batch · <code>Esc</code> to clear.
        </div>
        {medMatches.length > 0 ? (
          <div role="listbox" style={{ position: 'absolute', zIndex: 20, left: 0, right: 0, background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 8, boxShadow: '0 8px 20px rgba(0,0,0,0.18)', maxHeight: 280, overflowY: 'auto' }}>
            {medMatches.map((r, idx) => (
              <button
                key={r.batch_id}
                type="button"
                role="option"
                aria-selected={idx === activeMatchIdx}
                onClick={() => addBatchToBill(r)}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  width: '100%',
                  textAlign: 'left',
                  padding: '8px 12px',
                  border: 'none',
                  borderBottom: '1px solid var(--border-subtle)',
                  background: idx === activeMatchIdx ? 'var(--row-hover)' : 'var(--surface)',
                  color: 'var(--text)',
                  cursor: 'pointer',
                  fontSize: '0.9rem',
                }}
              >
                <span>
                  <strong>{r.product_name}</strong> ({r.pack || '—'}) · Batch: <code>{r.batch_number}</code> · Exp: <strong>{r.expiry_date}</strong>
                </span>
                <span>
                  BAL: <strong>{r.bal}</strong> · GST: {Number(r.gst_percent)}% · PTR: ₹{Number(r.ptr || 0).toFixed(2)}
                </span>
              </button>
            ))}
          </div>
        ) : null}
      </div>

      {/* 3. Bill Items Table */}
      <div style={{ overflowX: 'auto', border: '1px solid #e5e7eb', borderRadius: 8 }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
          <thead>
            <tr style={{ background: '#f3f4f6', textAlign: 'left' }}>
              <th style={{ padding: 8 }}>#</th>
              <th style={{ padding: 8 }}>Medicine</th>
              <th style={{ padding: 8 }}>Batch</th>
              <th style={{ padding: 8 }}>Expiry</th>
              <th style={{ padding: 8 }}>BAL</th>
              <th style={{ padding: 8 }}>Qty</th>
              <th style={{ padding: 8 }}>Free</th>
              <th style={{ padding: 8 }}>MRP</th>
              <th style={{ padding: 8 }}>GST %</th>
              <th style={{ padding: 8 }}>PTR</th>
              <th style={{ padding: 8 }}>Value</th>
              <th style={{ padding: 8 }}>Amount</th>
              <th style={{ padding: 8 }}></th>
            </tr>
          </thead>
          <tbody>
            {billItems.length === 0 ? (
              <tr><td colSpan={13} style={{ padding: 16, textAlign: 'center', opacity: 0.7 }}>Search a medicine above to add items to this bill.</td></tr>
            ) : (
              billItems.map((it, idx) => {
                const discPct = Number(discountPercent || 0)
                const val = Number(it.ptr || 0) * Number(it.quantity || 0)
                const netVal = val - (val * discPct) / 100
                const amt = netVal + (netVal * Number(it.gst_percent || 0)) / 100
                return (
                  <tr key={it.batch_id} style={{ borderBottom: '1px solid #f3f4f6' }}>
                    <td style={{ padding: 8 }}>{idx + 1}</td>
                    <td style={{ padding: 8 }}>
                      <strong>{it.product_name}</strong>
                      <div style={{ fontSize: 11, opacity: 0.7 }}>{it.pack} {it.mfg ? `· ${it.mfg}` : ''}</div>
                    </td>
                    <td style={{ padding: 8 }}>{it.batch_number}</td>
                    <td style={{ padding: 8 }}>{it.expiry_date}</td>
                    <td style={{ padding: 8 }}>{it.bal}</td>
                    <td style={{ padding: 8 }}>
                      <input
                        type="number"
                        min="1"
                        max={it.bal}
                        value={it.quantity}
                        onChange={(e) => updateLine(it.batch_id, { quantity: Number(e.target.value) })}
                        style={{ width: 60, padding: 4 }}
                      />
                    </td>
                    <td style={{ padding: 8 }}>
                      <input
                        type="number"
                        min="0"
                        value={it.free_quantity}
                        onChange={(e) => updateLine(it.batch_id, { free_quantity: Number(e.target.value) })}
                        style={{ width: 55, padding: 4 }}
                      />
                    </td>
                    <td style={{ padding: 8 }}>{Number(it.mrp).toFixed(2)}</td>
                    <td style={{ padding: 8 }}>
                      <select
                        value={it.gst_percent}
                        onChange={(e) => updateLine(it.batch_id, { gst_percent: Number(e.target.value), ptr_overridden: false })}
                        style={{ padding: 4 }}
                      >
                        <option value={0}>0%</option>
                        <option value={5}>5%</option>
                        <option value={12}>12%</option>
                        <option value={18}>18%</option>
                      </select>
                    </td>
                    <td style={{ padding: 8 }}>
                      <input
                        type="number"
                        step="0.01"
                        min="0"
                        value={it.ptr}
                        onChange={(e) => updateLine(it.batch_id, { ptr: e.target.value, ptr_overridden: true })}
                        style={{ width: 75, padding: 4 }}
                      />
                    </td>
                    <td style={{ padding: 8 }}>₹{val.toFixed(2)}</td>
                    <td style={{ padding: 8 }}><strong>₹{amt.toFixed(2)}</strong></td>
                    <td style={{ padding: 8 }}>
                      <button type="button" onClick={() => removeLine(it.batch_id)} style={{ color: '#b91c1c' }}>✕</button>
                    </td>
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>

      {/* 4. Totals & GST Breakup */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: 16 }}>
        <div style={{ border: '1px solid #e5e7eb', borderRadius: 8, padding: 12 }}>
          <strong style={{ fontSize: 13 }}>GST Breakup</strong>
          <table style={{ width: '100%', fontSize: 12, marginTop: 8, borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid #e5e7eb', textAlign: 'left' }}>
                <th style={{ padding: 4 }}>GST %</th>
                <th style={{ padding: 4 }}>Taxable</th>
                <th style={{ padding: 4 }}>CGST</th>
                <th style={{ padding: 4 }}>SGST</th>
              </tr>
            </thead>
            <tbody>
              {summary.breakup.map((b) => (
                <tr key={b.gst_percent}>
                  <td style={{ padding: 4 }}>{b.gst_percent}%</td>
                  <td style={{ padding: 4 }}>₹{b.taxable.toFixed(2)}</td>
                  <td style={{ padding: 4 }}>₹{(b.gst / 2).toFixed(2)}</td>
                  <td style={{ padding: 4 }}>₹{(b.gst / 2).toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div style={{ border: '1px solid #e5e7eb', borderRadius: 8, padding: 12, display: 'flex', flexDirection: 'column', gap: 8, fontSize: 13 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>Items / Total Units (incl. Free):</span>
            <strong>{billItems.length} / {summary.totalUnits}</strong>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>Sub Total:</span>
            <span>₹{summary.subTotal.toFixed(2)}</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span>Disc %:</span>
            <input
              type="number"
              step="0.01"
              min="0"
              max="100"
              value={discountPercent}
              onChange={(e) => setDiscountPercent(e.target.value)}
              style={{ width: 80, padding: 4, textAlign: 'right' }}
            />
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>Disc Amt:</span>
            <span>- ₹{summary.discAmt.toFixed(2)}</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>Total GST:</span>
            <span>₹{summary.totalGst.toFixed(2)}</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span>Adjust (+/-):</span>
            <input
              type="number"
              step="0.01"
              value={adjustAmount}
              onChange={(e) => setAdjustAmount(e.target.value)}
              style={{ width: 80, padding: 4, textAlign: 'right' }}
            />
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 16, fontWeight: 700, borderTop: '1px solid #e5e7eb', paddingTop: 8 }}>
            <span>NET PAYABLE:</span>
            <span>₹{summary.netPayable.toFixed(2)}</span>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="btn"
            style={{ marginTop: 8, background: '#111827', color: '#fff', padding: '10px 14px', borderRadius: 6, fontWeight: 600 }}
          >
            {submitting ? 'Saving Invoice…' : 'Save & Generate Tax Invoice'}
          </button>
        </div>
      </div>
    </form>
  )
}
