export function friendlyHttpStatusText(status) {
  switch (status) {
    case 400:
      return 'Bad request'
    case 401:
      return 'Unauthorized'
    case 403:
      return 'Forbidden'
    case 404:
      return 'Not found'
    case 409:
      return 'Conflict'
    case 422:
      return 'Validation error'
    case 429:
      return 'Too many requests'
    default:
      if (status >= 500) return 'Server error'
      if (status >= 400) return 'Request error'
      return 'Error'
  }
}

export async function readBackendErrorMessageFromResponse(response) {
  // Use a clone so callers can still read the original body.
  const cloned = response.clone()
  const data = await cloned.json().catch(() => null)
  const message = data?.message
  return typeof message === 'string' && message ? message : response.statusText || 'Request failed'
}

export function formatGlobalErrorLine({ status, backendMessage }) {
  const label = friendlyHttpStatusText(status)
  const suffix = typeof backendMessage === 'string' && backendMessage ? backendMessage : 'Request failed'
  return `${label} (${status}): ${suffix}`
}
