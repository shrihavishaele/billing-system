import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { apiJson } from '../api/client.js'

export default function CreditNoteListPage() {
  const [creditNotes, setCreditNotes] = useState([])
  const [customers, setCustomers] = useState([])
  const [customerId, setCustomerId] = useState('')
  const [custSummary, setCustSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function load(custFilter) {
    setLoading(true)
    setError('')
    try {
      const qs = custFilter ? `?customer_id=${custFilter}` : ''
      const data = await apiJson(`/api/v1/credit-notes${qs}`)
      setCreditNotes(Array.isArray(data) ? data : [])
      if (custFilter) {
        const sum = await apiJson(`/api/v1/customers/${custFilter}/summary`)
        setCustSummary(sum)
      } else {
        setCustSummary(null)
      }
    } catch (err) {
      setError(err?.message || 'Failed to load credit notes')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    apiJson('/api/v1/customers?limit=200')
      .then((c) => setCustomers(Array.isArray(c) ? c : []))
      .catch(() => {})
    load('')
  }, [])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <h1 style={{ margin: 0 }}>Credit Notes (Returns)</h1>
        <Link to="/credit-notes/new" className="btn" style={{ textDecoration: 'none', background: '#111827', color: '#fff', borderRadius: 6, padding: '8px 14px' }}>
          + New Credit Note
        </Link>
      </div>

      <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
        <select
          value={customerId}
          onChange={(e) => {
            setCustomerId(e.target.value)
            load(e.target.value)
          }}
          style={{ padding: '6px 10px', borderRadius: 6, border: '1px solid #d1d5db', minWidth: 240 }}
        >
          <option value="">All Customers</option>
          {customers.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>

        {custSummary ? (
          <div style={{ fontSize: 13, background: '#fefce8', border: '1px solid #fde047', borderRadius: 6, padding: '6px 12px' }}>
            Purchased: <strong>₹{Number(custSummary.total_invoiced).toFixed(2)}</strong> ({custSummary.invoice_count} bills) ·
            Returned: <strong style={{ color: '#b91c1c' }}>₹{Number(custSummary.total_credited).toFixed(2)}</strong> ({custSummary.credit_note_count} CNs) ·
            Net Sales: <strong>₹{Number(custSummary.net_sales).toFixed(2)}</strong>
          </div>
        ) : null}
      </div>

      {error ? <div role="alert" style={{ color: '#b91c1c' }}>{error}</div> : null}

      <div style={{ overflowX: 'auto', border: '1px solid #e5e7eb', borderRadius: 8 }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
          <thead>
            <tr style={{ background: '#f3f4f6', textAlign: 'left' }}>
              <th style={{ padding: 8 }}>CN No.</th>
              <th style={{ padding: 8 }}>Customer</th>
              <th style={{ padding: 8 }}>Date</th>
              <th style={{ padding: 8 }}>Status</th>
              <th style={{ padding: 8 }}>Restocked</th>
              <th style={{ padding: 8 }}>Reason</th>
              <th style={{ padding: 8, textAlign: 'right' }}>Total Return</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={7} style={{ padding: 14 }}>Loading…</td></tr>
            ) : creditNotes.length === 0 ? (
              <tr><td colSpan={7} style={{ padding: 14 }}>No credit notes found.</td></tr>
            ) : (
              creditNotes.map((cn) => (
                <tr key={cn.id} style={{ borderBottom: '1px solid #f3f4f6' }}>
                  <td style={{ padding: 8 }}>
                    <Link to={`/credit-notes/${cn.id}`}><strong>{cn.credit_note_number || `#${cn.id}`}</strong></Link>
                  </td>
                  <td style={{ padding: 8 }}>{cn.customer_name || `Customer #${cn.customer_id}`}</td>
                  <td style={{ padding: 8 }}>{cn.credit_note_date}</td>
                  <td style={{ padding: 8 }}>{cn.status}</td>
                  <td style={{ padding: 8 }}>{cn.restock ? 'Yes (+BAL)' : 'No'}</td>
                  <td style={{ padding: 8 }}>{cn.reason || '—'}</td>
                  <td style={{ padding: 8, textAlign: 'right' }}><strong>₹{Number(cn.total_amount).toFixed(2)}</strong></td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
