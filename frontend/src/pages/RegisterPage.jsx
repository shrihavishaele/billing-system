import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { apiJson } from '../api/client.js'
import { useAuth } from '../auth/AuthContext.jsx'

export default function RegisterPage() {
  const { accessToken, setAccessToken } = useAuth()
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  async function onSubmit(e) {
    e.preventDefault()
    if (isSubmitting) return

    setErrorMessage('')
    setSuccessMessage('')
    setIsSubmitting(true)

    try {
      const data = await apiJson('/api/v1/auth/register', {
        method: 'POST',
        json: { email, password },
      })

      const token = data?.access_token
      if (typeof token === 'string' && token) {
        if (accessToken) {
          setEmail('')
          setPassword('')
          setSuccessMessage('Staff account created successfully.')
          return
        }
        setAccessToken(token)
        setTimeout(() => navigate('/', { replace: true }), 0)
        return
      }

      setErrorMessage('Registration failed')
    } catch (err) {
      if (err?.status === 401 || err?.status === 403) {
        setErrorMessage('Account registration is restricted to administrators. Please sign in as an admin first.')
      } else {
        setErrorMessage(err?.message || 'Registration failed')
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <form onSubmit={onSubmit}>
      <p style={{ fontSize: '0.9em', opacity: 0.8 }}>
        Staff accounts can only be created by a signed-in administrator.
      </p>
      <div>
        <label>
          Email
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="username"
            disabled={isSubmitting}
            required
          />
        </label>
      </div>

      <div>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="new-password"
            disabled={isSubmitting}
            required
          />
        </label>
      </div>

      {errorMessage ? <div role="alert">{errorMessage}</div> : null}
      {successMessage ? <div role="status">{successMessage}</div> : null}

      <button type="submit" disabled={isSubmitting}>
        {isSubmitting ? 'Creating…' : 'Create account'}
      </button>

      <div style={{ marginTop: 12 }}>
        <Link to="/login">Back to login</Link>
      </div>
    </form>
  )
}
