import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { apiRequest } from '../api/client.js'

async function readErrorPayload(response) {
  const data = await response.json().catch(() => null)
  const message = data?.message
  const fields = data?.fields
  return {
    message: typeof message === 'string' && message ? message : 'Request failed',
    fields: fields && typeof fields === 'object' ? fields : null,
  }
}

export default function CustomerCreatePage() {
  const navigate = useNavigate()

  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [email, setEmail] = useState('')
  const [address, setAddress] = useState('')
  const [gstin, setGstin] = useState('')
  const [dlNo1, setDlNo1] = useState('')
  const [dlNo2, setDlNo2] = useState('')
  const [defaultDiscountPercent, setDefaultDiscountPercent] = useState('0')
  const [notes, setNotes] = useState('')

  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  async function onSubmit(e) {
    e.preventDefault()
    if (isSubmitting) return

    setErrorMessage('')
    setIsSubmitting(true)

    try {
      const payload = {
        name: name.trim(),
        phone: phone.trim() ? phone.trim() : null,
        email: email.trim() ? email.trim() : null,
        address: address.trim() ? address.trim() : null,
        gstin: gstin.trim() ? gstin.trim() : null,
        dl_no_1: dlNo1.trim() ? dlNo1.trim() : null,
        dl_no_2: dlNo2.trim() ? dlNo2.trim() : null,
        default_discount_percent: Number(defaultDiscountPercent || 0),
        notes: notes.trim() ? notes.trim() : null,
      }

      const res = await apiRequest('/api/v1/customers', { method: 'POST', json: payload })
      if (!res.ok) {
        const { message } = await readErrorPayload(res)
        setErrorMessage(message)
        return
      }

      const created = await res.json().catch(() => null)
      const id = created?.id
      if (typeof id === 'number') {
        navigate(`/customers/${id}`)
      } else {
        setErrorMessage('Request failed')
      }
    } catch {
      setErrorMessage('Network error')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div>
      <h2>Create Customer</h2>

      <div style={{ marginBottom: 12 }}>
        <Link to="/customers">Back to customers</Link>
      </div>

      {errorMessage ? <div role="alert">{errorMessage}</div> : null}

      <form onSubmit={onSubmit}>
        <div style={{ marginBottom: 8 }}>
          <label>
            Name
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              disabled={isSubmitting}
              required
              style={{ marginLeft: 8 }}
            />
          </label>
        </div>

        <div style={{ marginBottom: 8 }}>
          <label>
            Phone
            <input
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              disabled={isSubmitting}
              style={{ marginLeft: 8 }}
            />
          </label>
        </div>

        <div style={{ marginBottom: 8 }}>
          <label>
            Email
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={isSubmitting}
              style={{ marginLeft: 8 }}
            />
          </label>
        </div>

        <div style={{ marginBottom: 8 }}>
          <label>
            Address
            <textarea
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              disabled={isSubmitting}
              rows={3}
              style={{ marginLeft: 8, verticalAlign: 'top', width: 'min(520px, 100%)' }}
            />
          </label>
        </div>

        <div style={{ marginBottom: 8 }}>
          <label>
            GSTIN
            <input
              value={gstin}
              onChange={(e) => setGstin(e.target.value)}
              disabled={isSubmitting}
              style={{ marginLeft: 8 }}
            />
          </label>
        </div>

        <div style={{ marginBottom: 8 }}>
          <label>
            DL No. 1
            <input
              value={dlNo1}
              onChange={(e) => setDlNo1(e.target.value)}
              disabled={isSubmitting}
              style={{ marginLeft: 8 }}
            />
          </label>
        </div>

        <div style={{ marginBottom: 8 }}>
          <label>
            DL No. 2
            <input
              value={dlNo2}
              onChange={(e) => setDlNo2(e.target.value)}
              disabled={isSubmitting}
              style={{ marginLeft: 8 }}
            />
          </label>
        </div>

        <div style={{ marginBottom: 8 }}>
          <label>
            Default Discount (%)
            <input
              type="number"
              step="0.01"
              min="0"
              max="100"
              value={defaultDiscountPercent}
              onChange={(e) => setDefaultDiscountPercent(e.target.value)}
              disabled={isSubmitting}
              style={{ marginLeft: 8 }}
            />
          </label>
        </div>

        <div style={{ marginBottom: 8 }}>
          <label>
            Notes / Offer / Doctor
            <input
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              disabled={isSubmitting}
              style={{ marginLeft: 8, width: 'min(400px, 100%)' }}
            />
          </label>
        </div>

        <button type="submit" className="btn" disabled={isSubmitting || !name.trim()}>
          {isSubmitting ? 'Creating…' : 'Create'}
        </button>
      </form>
    </div>
  )
}
