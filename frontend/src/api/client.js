/**
 * Centralized API client.
 * - Base URL from Vite env: VITE_API_BASE_URL
 * - Attaches JWT (if present)
 * - Global 401 handling (no retries)
 * - No hardcoded endpoints
 */

import {
  friendlyHttpStatusText,
  readBackendErrorMessageFromResponse,
} from './errors.js'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

function getStoredAccessToken() {
  try {
    return window.localStorage.getItem('access_token')
  } catch {
    return null
  }
}

function clearStoredAccessToken() {
  try {
    window.localStorage.removeItem('access_token')
  } catch {
    // ignore
  }
}

function joinUrl(baseUrl, path) {
  if (!baseUrl) return path
  if (!path) return baseUrl
  return `${baseUrl}${path.startsWith('/') ? '' : '/'}${path}`
}

/**
 * Global 401 handler.
 *
 * Default behavior:
 * - clears stored token
 * - emits a browser event: "auth:unauthorized"
 */
function handleUnauthorized() {
  clearStoredAccessToken()

  if (typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
    window.dispatchEvent(new CustomEvent('auth:unauthorized'))
  }
}

/**
 * @param {string} path - relative API path (e.g. "/api/v1/invoices")
 * @param {RequestInit & { json?: any, skipAuth?: boolean, onUnauthorized?: () => void }} options
 */
export async function apiRequest(path, options = {}) {
  const {
    json,
    skipAuth = false,
    onUnauthorized,
    headers: userHeaders,
    ...rest
  } = options

  const url = joinUrl(API_BASE_URL, path)

  /** @type {Record<string, string>} */
  const headers = {
    ...(userHeaders || {}),
  }

  if (json !== undefined) {
    headers['Content-Type'] = headers['Content-Type'] || 'application/json'
  }

  if (!skipAuth) {
    const token = getStoredAccessToken()
    if (token) {
      headers.Authorization = `Bearer ${token}`
    }
  }

  const method = (rest.method || 'GET').toUpperCase()

  function dispatchApiError(detail) {
    if (typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
      window.dispatchEvent(new CustomEvent('api:error', { detail }))
    }
  }

  let response
  try {
    response = await fetch(url, {
      ...rest,
      headers,
      body: json !== undefined ? JSON.stringify(json) : rest.body,
    })
  } catch (err) {
    dispatchApiError({
      path,
      method,
      status: 0,
      title: 'Network error',
      message: 'Network error',
    })
    throw err
  }

  if (response.status === 401) {
    // For unauthenticated calls like /auth/login (skipAuth), do not globally clear auth by default.
    if (!skipAuth) {
      ;(onUnauthorized || handleUnauthorized)()
    } else if (typeof onUnauthorized === 'function') {
      onUnauthorized()
    }
  }

  if (!response.ok) {
    // Clone so downstream callers can still do res.json() if they want.
    const backendMessage = await readBackendErrorMessageFromResponse(response.clone())
    dispatchApiError({
      path,
      method,
      status: response.status,
      title: friendlyHttpStatusText(response.status),
      message: backendMessage,
    })
  }

  return response
}

export async function apiJson(path, options = {}) {
  const response = await apiRequest(path, options)
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const msg =
      (typeof data?.detail?.message === 'string' && data.detail.message) ||
      (typeof data?.detail === 'string' && data.detail) ||
      (typeof data?.message === 'string' && data.message) ||
      friendlyHttpStatusText(response.status)
    const err = new Error(msg)
    err.status = response.status
    throw err
  }
  return data
}

export function getApiBaseUrl() {
  return API_BASE_URL
}
