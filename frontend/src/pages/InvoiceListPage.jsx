import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import { apiRequest } from '../api/client.js'

async function readErrorPayload(response) {
  const data = await response.json().catch(() => null)
  const message = data?.message
  return {
    message: typeof message === 'string' && message ? message : 'Request failed',
  }
}

function formatDate(value) {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return String(value)
  return d.toLocaleString()
}

export default function InvoiceListPage() {
  const [invoices, setInvoices] = useState([])
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  useEffect(() => {
    let cancelled = false

    async function loadInvoices() {
      setIsLoading(true)
      setErrorMessage('')

      try {
        const res = await apiRequest('/api/v1/invoices', { method: 'GET' })
        if (!res.ok) {
          const { message } = await readErrorPayload(res)
          if (!cancelled) setErrorMessage(message)
          return
        }

        const data = await res.json().catch(() => [])
        if (!cancelled) setInvoices(Array.isArray(data) ? data : [])
      } catch {
        if (!cancelled) setErrorMessage('Network error')
      } finally {
        if (!cancelled) setIsLoading(false)
      }
    }

    loadInvoices()
    return () => {
      cancelled = true
    }
  }, [])

  const rows = useMemo(() => {
    if (!Array.isArray(invoices)) return []
    return invoices.map((inv) => ({
      id: inv?.id,
      invoiceNumber: inv?.invoice_number || `#${inv?.id}`,
      invoiceDate: inv?.invoice_date,
      customerName: inv?.customer_name || `Customer #${inv?.customer_id}`,
      status: inv?.status,
      customerId: inv?.customer_id,
      createdAt: inv?.created_at,
      discountAmount: inv?.discount_amount, // percent (0..100)
      totalAmount: inv?.total_amount,
    }))
  }, [invoices])

  return (
    <div>
      <h2>Invoices</h2>

      {isLoading ? <div>Loading…</div> : null}
      {errorMessage ? <div role="alert">{errorMessage}</div> : null}

      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead>
          <tr>
            <th align="left">Invoice No.</th>
            <th align="left">Customer</th>
            <th align="left">Status</th>
            <th align="left">Date</th>
            <th align="right">Discount (%)</th>
            <th align="right">Net Payable</th>
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && !isLoading ? (
            <tr>
              <td colSpan={6}>No invoices found.</td>
            </tr>
          ) : null}

          {rows.map((r) => (
            <tr key={String(r.id)}>
              <td>
                {typeof r.id === 'number' ? <Link to={`/invoices/${r.id}`}>{r.invoiceNumber}</Link> : ''}
              </td>
              <td>{r.customerName}</td>
              <td>{typeof r.status === 'string' ? r.status : ''}</td>
              <td>{r.invoiceDate || formatDate(r.createdAt)}</td>
              <td align="right">{r.discountAmount === null || r.discountAmount === undefined ? '' : String(r.discountAmount)}</td>
              <td align="right">{r.totalAmount === null || r.totalAmount === undefined ? '' : String(r.totalAmount)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {/* Filters intentionally omitted because backend does not advertise query params for listing. */}
    </div>
  )
}
