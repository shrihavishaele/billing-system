import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { apiJson } from '../api/client.js'
import PrintDocumentTemplate from '../components/PrintDocumentTemplate.jsx'

export default function CreditNoteDetailPage() {
  const { creditNoteId } = useParams()
  const [cn, setCn] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [cancelling, setCancelling] = useState(false)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    apiJson(`/api/v1/credit-notes/${creditNoteId}`)
      .then((data) => {
        if (active) setCn(data)
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Failed to load credit note')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [creditNoteId])

  async function onCancel() {
    if (!cn || cn.status === 'CANCELLED') return
    if (!window.confirm('Cancel this credit note?')) return
    setCancelling(true)
    try {
      const updated = await apiJson(`/api/v1/credit-notes/${cn.id}/cancel`, { method: 'POST' })
      setCn(updated)
    } catch (err) {
      setError(err?.message || 'Failed to cancel credit note')
    } finally {
      setCancelling(false)
    }
  }

  if (loading) return <div>Loading credit note…</div>
  if (error) return <div role="alert" style={{ color: '#b91c1c' }}>{error}</div>
  if (!cn) return <div>Credit note not found.</div>

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div
        className="no-print"
        style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}
      >
        <Link to="/credit-notes">← Back to Credit Notes</Link>
        <div style={{ display: 'flex', gap: 8 }}>
          <button type="button" className="btn" onClick={() => window.print()}>
            Print / Save PDF
          </button>
          {cn.status === 'CONFIRMED' ? (
            <button type="button" className="btn" onClick={onCancel} disabled={cancelling} style={{ color: '#b91c1c' }}>
              {cancelling ? 'Cancelling…' : 'Cancel Credit Note'}
            </button>
          ) : null}
        </div>
      </div>

      <PrintDocumentTemplate type="CREDIT_NOTE" doc={cn} />
    </div>
  )
}
