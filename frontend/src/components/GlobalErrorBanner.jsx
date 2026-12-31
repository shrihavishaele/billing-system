import { useEffect, useState } from 'react'

import { formatGlobalErrorLine } from '../api/errors.js'

export default function GlobalErrorBanner() {
  const [lastError, setLastError] = useState(null)

  useEffect(() => {
    function onApiError(e) {
      const detail = e?.detail
      if (!detail || typeof detail !== 'object') return

      const status = Number(detail.status)
      const message = typeof detail.message === 'string' ? detail.message : 'Request failed'

      setLastError({
        status: Number.isFinite(status) ? status : 0,
        backendMessage: message,
      })
    }

    window.addEventListener('api:error', onApiError)
    return () => window.removeEventListener('api:error', onApiError)
  }, [])

  if (!lastError) return null

  return (
    <div className="global-error" role="alert">
      <div>{formatGlobalErrorLine(lastError)}</div>
      <button type="button" className="btn" onClick={() => setLastError(null)}>
        Dismiss
      </button>
    </div>
  )
}
