import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { apiJson } from '../api/client.js'
import PrintDocumentTemplate from '../components/PrintDocumentTemplate.jsx'

export default function InvoiceDetailPage() {
  const { invoiceId } = useParams()
  const [invoice, setInvoice] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [cancelling, setCancelling] = useState(false)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    apiJson(`/api/v1/invoices/${invoiceId}`)
      .then((data) => {
        if (active) setInvoice(data)
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Failed to load invoice')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [invoiceId])

  async function onCancel() {
    if (!invoice || invoice.status === 'CANCELLED') return
    if (!window.confirm('Cancel this invoice and restore stock to batches?')) return
    setCancelling(true)
    try {
      const updated = await apiJson(`/api/v1/invoices/${invoice.id}/cancel`, { method: 'POST' })
      setInvoice(updated)
    } catch (err) {
      setError(err?.message || 'Failed to cancel invoice')
    } finally {
      setCancelling(false)
    }
  }

  if (loading) return <div>Loading invoice…</div>
  if (error) return <div role="alert" style={{ color: '#b91c1c' }}>{error}</div>
  if (!invoice) return <div>Invoice not found.</div>

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div
        className="no-print"
        style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}
      >
        <Link to="/invoices">← Back to Invoices</Link>
        <div style={{ display: 'flex', gap: 8 }}>
          <button type="button" className="btn" onClick={() => window.print()}>
            Print / Save PDF
          </button>
          {invoice.status === 'CONFIRMED' ? (
            <button type="button" className="btn" onClick={onCancel} disabled={cancelling} style={{ color: '#b91c1c' }}>
              {cancelling ? 'Cancelling…' : 'Cancel Invoice'}
            </button>
          ) : null}
        </div>
      </div>

      <PrintDocumentTemplate type="INVOICE" doc={invoice} />
    </div>
  )
}
