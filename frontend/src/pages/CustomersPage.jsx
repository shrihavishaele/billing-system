import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { apiRequest } from '../api/client.js'

async function readErrorMessage(response) {
  const data = await response.json().catch(() => null)
  const message = data?.message
  return typeof message === 'string' && message ? message : 'Request failed'
}

export default function CustomersPage() {
  const navigate = useNavigate()
  const [customerId, setCustomerId] = useState('')

  const [customers, setCustomers] = useState([])
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  const numericId = useMemo(() => {
    const n = Number(customerId)
    return Number.isFinite(n) && n > 0 ? n : null
  }, [customerId])

  function onSubmit(e) {
    e.preventDefault()
    if (!numericId) return
    navigate(`/customers/${numericId}`)
  }

  async function loadCustomers() {
    setIsLoading(true)
    setErrorMessage('')
    try {
      const res = await apiRequest('/api/v1/customers?limit=50', { method: 'GET' })
      if (!res.ok) {
        const msg = await readErrorMessage(res)
        setErrorMessage(msg)
        return
      }
      const data = await res.json().catch(() => [])
      setCustomers(Array.isArray(data) ? data : [])
    } catch {
      setErrorMessage('Network error')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    loadCustomers()
  }, [])

  async function onDeleteCustomer(id) {
    if (!id) return
    const ok = window.confirm('Delete this customer?')
    if (!ok) return

    setErrorMessage('')
    try {
      const res = await apiRequest(`/api/v1/customers/${id}`, { method: 'DELETE' })
      if (!res.ok) {
        const msg = await readErrorMessage(res)
        setErrorMessage(msg)
        return
      }
      await loadCustomers()
    } catch {
      setErrorMessage('Network error')
    }
  }

  return (
    <div>
      <h2>Customers</h2>

      {errorMessage ? <div role="alert">{errorMessage}</div> : null}

      <div style={{ marginBottom: 12 }}>
        <Link className="btn" to="/customers/new">
          Create customer
        </Link>

        <button type="button" className="btn" onClick={loadCustomers} disabled={isLoading} style={{ marginLeft: 8 }}>
          {isLoading ? 'Loading…' : 'Reload list'}
        </button>
      </div>

      <form onSubmit={onSubmit}>
        <label>
          Customer ID
          <input
            type="number"
            min={1}
            value={customerId}
            onChange={(e) => setCustomerId(e.target.value)}
            style={{ marginLeft: 8 }}
          />
        </label>

        <button type="submit" className="btn" disabled={!numericId} style={{ marginLeft: 8 }}>
          View
        </button>
      </form>

      {numericId ? (
        <div style={{ marginTop: 8 }}>
          Quick link: <Link to={`/customers/${numericId}`}>/customers/{numericId}</Link>
        </div>
      ) : null}

      <h3 style={{ marginTop: 16 }}>Customer list</h3>
      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead>
          <tr>
            <th align="left">ID</th>
            <th align="left">Name</th>
            <th align="left">Phone</th>
            <th align="left">GSTIN</th>
            <th align="left">Actions</th>
          </tr>
        </thead>
        <tbody>
          {customers.length === 0 && !isLoading ? (
            <tr>
              <td colSpan={5}>No customers found.</td>
            </tr>
          ) : null}

          {customers.map((c) => (
            <tr key={String(c.id)}>
              <td>{typeof c.id === 'number' ? c.id : ''}</td>
              <td>{typeof c.name === 'string' ? c.name : ''}</td>
              <td>{c.phone || ''}</td>
              <td>{c.gstin || ''}</td>
              <td>
                {typeof c.id === 'number' ? (
                  <>
                    <Link to={`/customers/${c.id}`}>View</Link>
                    <button
                      type="button"
                      className="btn"
                      style={{ marginLeft: 8 }}
                      onClick={() => onDeleteCustomer(c.id)}
                    >
                      Delete
                    </button>
                  </>
                ) : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
