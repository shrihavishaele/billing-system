import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { apiJson } from '../api/client.js'

export default function DashboardPage() {
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const data = await apiJson('/api/v1/stock/dashboard')
        if (active) setSummary(data)
      } catch (err) {
        if (active) setError(err?.message || 'Failed to load dashboard summary')
      } finally {
        if (active) setLoading(false)
      }
    }
    load()
    return () => {
      active = false
    }
  }, [])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1 style={{ margin: 0 }}>{import.meta.env.VITE_COMPANY_NAME || 'Medical Billing System'}</h1>
          <div style={{ fontSize: 13, opacity: 0.75 }}>Stock, Customers &amp; Tax Invoice Management</div>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          <Link to="/invoices/new" className="btn" style={{ textDecoration: 'none', background: '#111827', color: '#fff', borderRadius: 6, padding: '8px 14px' }}>
            + New Bill / Invoice
          </Link>
          <Link to="/stock" className="btn" style={{ textDecoration: 'none', border: '1px solid #d1d5db', borderRadius: 6, padding: '8px 14px' }}>
            Open Stock Sheet
          </Link>
        </div>
      </div>

      {loading ? <div>Loading summary…</div> : null}
      {error ? <div role="alert" style={{ color: '#b91c1c' }}>{error}</div> : null}

      {summary ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 14 }}>
          <div style={{ border: '1px solid #e5e7eb', borderRadius: 8, padding: 14 }}>
            <div style={{ fontSize: 12, opacity: 0.7 }}>Total Stock Units (BAL)</div>
            <div style={{ fontSize: 24, fontWeight: 700, marginTop: 4 }}>{summary.total_stock_units}</div>
            <div style={{ fontSize: 12, opacity: 0.7, marginTop: 4 }}>
              {summary.total_products} products · {summary.total_batches} batches
            </div>
          </div>

          <div style={{ border: '1px solid #e5e7eb', borderRadius: 8, padding: 14 }}>
            <div style={{ fontSize: 12, opacity: 0.7 }}>Stock Value (PTR)</div>
            <div style={{ fontSize: 24, fontWeight: 700, marginTop: 4 }}>₹{Number(summary.total_stock_value_ptr).toLocaleString('en-IN')}</div>
            <div style={{ fontSize: 12, opacity: 0.7, marginTop: 4 }}>
              Cost: ₹{Number(summary.total_stock_value_cost).toLocaleString('en-IN')}
            </div>
          </div>

          <div style={{ border: '1px solid #e5e7eb', borderRadius: 8, padding: 14 }}>
            <div style={{ fontSize: 12, opacity: 0.7 }}>Expiring / Low Stock</div>
            <div style={{ fontSize: 24, fontWeight: 700, marginTop: 4, color: summary.expiring_soon_count > 0 ? '#b45309' : 'inherit' }}>
              {summary.expiring_soon_count} expiring
            </div>
            <div style={{ fontSize: 12, opacity: 0.75, marginTop: 4 }}>
              {summary.expired_count} expired · {summary.low_stock_count} low stock (≤20)
            </div>
          </div>

          <div style={{ border: '1px solid #e5e7eb', borderRadius: 8, padding: 14 }}>
            <div style={{ fontSize: 12, opacity: 0.7 }}>Sales &amp; Customers</div>
            <div style={{ fontSize: 24, fontWeight: 700, marginTop: 4 }}>₹{Number(summary.total_sales_amount).toLocaleString('en-IN')}</div>
            <div style={{ fontSize: 12, opacity: 0.7, marginTop: 4 }}>
              {summary.total_invoices} invoices · {summary.total_customers} customers
            </div>
          </div>
        </div>
      ) : null}
    </div>
  )
}
