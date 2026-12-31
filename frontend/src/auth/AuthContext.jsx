import { createContext, useContext, useEffect, useMemo, useState } from 'react'

import { supabase } from './supabaseClient.js'

const ACCESS_TOKEN_STORAGE_KEY = 'access_token'

function safeJsonParse(text) {
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

function decodeBase64Url(base64Url) {
  const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/')
  const padLength = (4 - (base64.length % 4)) % 4
  const padded = base64 + '='.repeat(padLength)

  try {
    return atob(padded)
  } catch {
    return null
  }
}

function decodeJwtPayload(token) {
  if (!token) return null
  const parts = token.split('.')
  if (parts.length < 2) return null

  const decoded = decodeBase64Url(parts[1])
  if (!decoded) return null

  return safeJsonParse(decoded)
}

function extractRoleFromPayload(payload) {
  if (!payload || typeof payload !== 'object') return null

  // Supabase JWT commonly includes app/user metadata objects.
  const roleFromMeta =
    payload?.app_metadata?.role ??
    payload?.user_metadata?.role ??
    payload?.role ??
    payload?.user_role ??
    payload?.userRole

  return typeof roleFromMeta === 'string' ? roleFromMeta : null
}

function readStoredAccessToken() {
  try {
    return window.localStorage.getItem(ACCESS_TOKEN_STORAGE_KEY)
  } catch {
    return null
  }
}

function writeStoredAccessToken(token) {
  try {
    if (token) window.localStorage.setItem(ACCESS_TOKEN_STORAGE_KEY, token)
    else window.localStorage.removeItem(ACCESS_TOKEN_STORAGE_KEY)
  } catch {
    // ignore
  }
}

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [accessToken, setAccessTokenState] = useState(() => readStoredAccessToken())
  const [userRole, setUserRole] = useState(() => {
    const token = readStoredAccessToken()
    return extractRoleFromPayload(decodeJwtPayload(token))
  })

  const isAuthenticated = Boolean(accessToken)

  function setAccessToken(token) {
    setAccessTokenState(token)
    writeStoredAccessToken(token)

    const payload = decodeJwtPayload(token)
    setUserRole(extractRoleFromPayload(payload))
  }

  function clearAuth() {
    setAccessToken(null)

    // Best-effort: clear Supabase session.
    try {
      supabase.auth.signOut()
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    let isMounted = true

    async function initSession() {
      try {
        const { data } = await supabase.auth.getSession()
        const token = data?.session?.access_token
        if (!isMounted) return
        if (typeof token === 'string' && token) setAccessToken(token)
        else setAccessToken(null)
      } catch {
        if (!isMounted) return
        setAccessToken(null)
      }
    }

    initSession()

    const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
      const token = session?.access_token
      if (typeof token === 'string' && token) setAccessToken(token)
      else setAccessToken(null)
    })

    function onUnauthorized() {
      clearAuth()
    }

    window.addEventListener('auth:unauthorized', onUnauthorized)
    return () => {
      isMounted = false
      window.removeEventListener('auth:unauthorized', onUnauthorized)
      sub?.subscription?.unsubscribe?.()
    }
  }, [])

  const value = useMemo(
    () => ({
      isAuthenticated,
      userRole,
      accessToken,
      setAccessToken,
      clearAuth,
    }),
    [isAuthenticated, userRole, accessToken],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return ctx
}
