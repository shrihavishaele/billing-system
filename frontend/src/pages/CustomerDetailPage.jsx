import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { apiJson, apiRequest } from '../api/client.js'

async function readErrorMessage(response) {
  const data = await response.json().catch(() => null)
  const message = data?.message
  return typeof message === 'string' && message ? message : 'Request failed'
}

function formatDateTime(value) {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return String(value)
  return d.toLocaleString()
}

export default function CustomerDetailPage() {
  const { customerId } = useParams()
  const navigate = useNavigate()

  const numericCustomerId = useMemo(() => {
    const n = Number(customerId)
    return Number.isFinite(n) && n > 0 ? n : null
  }, [customerId])

  const [customer, setCustomer] = useState(null)
  const [summary, setSummary] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [isDeleting, setIsDeleting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  const [form, setForm] = useState({
    name: '',
    phone: '',
    email: '',
    address: '',
    gstin: '',
    dl_no_1: '',
    dl_no_2: '',
    default_discount_percent: '0',
    notes: '',
  })

  useEffect(() => {
    let cancelled = false

    async function loadCustomer() {
      if (!numericCustomerId) {
        setCustomer(null)
        setErrorMessage('Invalid customer ID')
        return
      }

      setIsLoading(true)
      setErrorMessage('')
      try {
        const res = await apiRequest(`/api/v1/customers/${numericCustomerId}`, { method: 'GET' })
        if (!res.ok) {
          const msg = await readErrorMessage(res)
          if (!cancelled) setErrorMessage(msg)
          return
        }
        const data = await res.json().catch(() => null)
        if (!cancelled) {
          setCustomer(data)
          setForm({
            name: typeof data?.name === 'string' ? data.name : '',
            phone: typeof data?.phone === 'string' ? data.phone : '',
            email: typeof data?.email === 'string' ? data.email : '',
            address: typeof data?.address === 'string' ? data.address : '',
            gstin: typeof data?.gstin === 'string' ? data.gstin : '',
            dl_no_1: typeof data?.dl_no_1 === 'string' ? data.dl_no_1 : '',
            dl_no_2: typeof data?.dl_no_2 === 'string' ? data.dl_no_2 : '',
            default_discount_percent: data?.default_discount_percent != null ? String(data.default_discount_percent) : '0',
            notes: typeof data?.notes === 'string' ? data.notes : '',
          })
          apiJson(`/api/v1/customers/${numericCustomerId}/summary`)
            .then((s) => {
              if (!cancelled) setSummary(s)
            })
            .catch(() => {})
        }
      } catch {
        if (!cancelled) setErrorMessage('Network error')
      } finally {
        if (!cancelled) setIsLoading(false)
      }
    }

    loadCustomer()
    return () => {
      cancelled = true
    }
  }, [numericCustomerId])

  async function onSave(e) {
    e.preventDefault()
    if (!numericCustomerId) return
    if (isSaving) return

    setIsSaving(true)
    setErrorMessage('')
    try {
      const payload = {
        name: form.name.trim(),
        phone: form.phone.trim() ? form.phone.trim() : null,
        email: form.email.trim() ? form.email.trim() : null,
        address: form.address.trim() ? form.address.trim() : null,
        gstin: form.gstin.trim() ? form.gstin.trim() : null,
        dl_no_1: form.dl_no_1.trim() ? form.dl_no_1.trim() : null,
        dl_no_2: form.dl_no_2.trim() ? form.dl_no_2.trim() : null,
        default_discount_percent: Number(form.default_discount_percent || 0),
        notes: form.notes.trim() ? form.notes.trim() : null,
      }

      const res = await apiRequest(`/api/v1/customers/${numericCustomerId}`, {
        method: 'PATCH',
        json: payload,
      })
      if (!res.ok) {
        const msg = await readErrorMessage(res)
        setErrorMessage(msg)
        return
      }
      const data = await res.json().catch(() => null)
      setCustomer(data)
    } catch {
      setErrorMessage('Network error')
    } finally {
      setIsSaving(false)
    }
  }

  async function onDelete() {
    if (!numericCustomerId) return
    if (isDeleting) return
    const ok = window.confirm('Delete this customer?')
    if (!ok) return

    setIsDeleting(true)
    setErrorMessage('')
    try {
      const res = await apiRequest(`/api/v1/customers/${numericCustomerId}`, { method: 'DELETE' })
      if (!res.ok) {
        const msg = await readErrorMessage(res)
        setErrorMessage(msg)
        return
      }
      navigate('/customers', { replace: true })
    } catch {
      setErrorMessage('Network error')
    } finally {
      setIsDeleting(false)
    }
  }

  return (
    <div>
      <h2>Customer</h2>

      <div style={{ marginBottom: 12 }}>
        <Link to="/customers">Back to customer lookup</Link>
      </div>

      {isLoading ? <div>Loading…</div> : null}
      {errorMessage ? <div role="alert">{errorMessage}</div> : null}

      {customer ? (
        <div>
          <div>
            <strong>ID:</strong> {typeof customer.id === 'number' ? customer.id : ''}
          </div>
          <div>
            <strong>Name:</strong> {typeof customer.name === 'string' ? customer.name : ''}
          </div>
          <div>
            <strong>Phone:</strong> {customer.phone || ''}
          </div>
          <div>
            <strong>Email:</strong> {customer.email || ''}
          </div>
          <div>
            <strong>Address:</strong> {customer.address || ''}
          </div>
          <div>
            <strong>GSTIN:</strong> {customer.gstin || ''}
          </div>
          <div>
            <strong>DL No. 1:</strong> {customer.dl_no_1 || ''}
          </div>
          <div>
            <strong>DL No. 2:</strong> {customer.dl_no_2 || ''}
          </div>
          <div>
            <strong>Created:</strong> {formatDateTime(customer.created_at)}
          </div>

          {summary ? (
            <div style={{ marginTop: 12, padding: 12, background: '#fefce8', border: '1px solid #fde047', borderRadius: 8, display: 'flex', gap: 20, flexWrap: 'wrap', alignItems: 'center', fontSize: 13 }}>
              <span><strong>Total Purchased:</strong> ₹{Number(summary.total_invoiced).toFixed(2)} ({summary.invoice_count} bills)</span>
              <span><strong>Total Returned:</strong> <span style={{ color: '#b91c1c' }}>₹{Number(summary.total_credited).toFixed(2)}</span> ({summary.credit_note_count} CNs)</span>
              <span><strong>Net Sales:</strong> ₹{Number(summary.net_sales).toFixed(2)}</span>
              <Link to="/credit-notes/new">+ New Credit Note</Link>
            </div>
          ) : null}

          <h3 style={{ marginTop: 16 }}>Edit</h3>
          <form onSubmit={onSave} style={{ display: 'grid', gap: 8, maxWidth: 720 }}>
            <label>
              Name
              <input value={form.name} onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))} disabled={isSaving || isDeleting} required />
            </label>

            <label>
              Phone
              <input value={form.phone} onChange={(e) => setForm((p) => ({ ...p, phone: e.target.value }))} disabled={isSaving || isDeleting} />
            </label>

            <label>
              Email
              <input type="email" value={form.email} onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))} disabled={isSaving || isDeleting} />
            </label>

            <label>
              Address
              <input value={form.address} onChange={(e) => setForm((p) => ({ ...p, address: e.target.value }))} disabled={isSaving || isDeleting} />
            </label>

            <label>
              GSTIN
              <input value={form.gstin} onChange={(e) => setForm((p) => ({ ...p, gstin: e.target.value }))} disabled={isSaving || isDeleting} />
            </label>

            <label>
              DL No. 1
              <input value={form.dl_no_1} onChange={(e) => setForm((p) => ({ ...p, dl_no_1: e.target.value }))} disabled={isSaving || isDeleting} />
            </label>

            <label>
              DL No. 2
              <input value={form.dl_no_2} onChange={(e) => setForm((p) => ({ ...p, dl_no_2: e.target.value }))} disabled={isSaving || isDeleting} />
            </label>

            <label>
              Default Discount (%)
              <input type="number" step="0.01" min="0" max="100" value={form.default_discount_percent} onChange={(e) => setForm((p) => ({ ...p, default_discount_percent: e.target.value }))} disabled={isSaving || isDeleting} />
            </label>

            <label>
              Notes / Offer / Doctor
              <input value={form.notes} onChange={(e) => setForm((p) => ({ ...p, notes: e.target.value }))} disabled={isSaving || isDeleting} />
            </label>

            <div>
              <button type="submit" className="btn" disabled={isSaving || isDeleting}>
                {isSaving ? 'Saving…' : 'Save changes'}
              </button>

              <button type="button" className="btn" onClick={onDelete} disabled={isSaving || isDeleting} style={{ marginLeft: 8 }}>
                {isDeleting ? 'Deleting…' : 'Delete customer'}
              </button>
            </div>
          </form>
        </div>
      ) : null}
    </div>
  )
}
