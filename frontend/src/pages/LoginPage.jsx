import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { apiJson } from '../api/client.js'
import { useAuth } from '../auth/AuthContext.jsx'

export default function LoginPage() {
  const { setAccessToken } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const fromPath = location?.state?.from?.pathname

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  async function onSubmit(e) {
    e.preventDefault()
    if (isSubmitting) return
    setErrorMessage('')
    setIsSubmitting(true)

    try {
      const data = await apiJson('/api/v1/auth/login', {
        method: 'POST',
        skipAuth: true,
        json: { email, password },
      })

      const token = data?.access_token
      if (typeof token !== 'string' || !token) {
        setErrorMessage('Login failed')
        return
      }

      // Keep backend API token in sync (api/client.js reads this key)
      setAccessToken(token)

      const target = typeof fromPath === 'string' && fromPath ? fromPath : '/'
      // Let AuthContext/ProtectedRoute observe the new token/role before routing.
      setTimeout(() => navigate(target, { replace: true }), 0)
    } catch (err) {
      setErrorMessage(err?.message || 'Login failed')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <form onSubmit={onSubmit}>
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
            autoComplete="current-password"
            disabled={isSubmitting}
            required
          />
        </label>
      </div>

      {errorMessage ? <div role="alert">{errorMessage}</div> : null}

      <button type="submit" disabled={isSubmitting}>
        {isSubmitting ? 'Signing in…' : 'Sign in'}
      </button>

      <div style={{ marginTop: 12, fontSize: '0.9em', opacity: 0.75 }}>
        Need an account? Contact your administrator.
      </div>
    </form>
  )
}
