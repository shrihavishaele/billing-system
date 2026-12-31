import { createContext, useContext, useEffect, useMemo, useState } from 'react'

const STORAGE_KEY = 'ssm_a11y_prefs'

const DEFAULT_PREFS = {
  fontSize: 'md', // sm (14px), md (16px), lg (18px), xl (20px)
  density: 'comfortable', // compact, comfortable, spacious
  theme: 'standard', // standard, high-contrast, dark
  clearFont: false,
  reduceMotion: false,
}

const FONT_PX = {
  sm: '14px',
  md: '16px',
  lg: '18px',
  xl: '20px',
}

function loadPrefs() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return DEFAULT_PREFS
    const parsed = JSON.parse(raw)
    return { ...DEFAULT_PREFS, ...(parsed && typeof parsed === 'object' ? parsed : {}) }
  } catch {
    return DEFAULT_PREFS
  }
}

const AccessibilityContext = createContext(null)

export function AccessibilityProvider({ children }) {
  const [prefs, setPrefs] = useState(loadPrefs)

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs))
    } catch {
      // ignore
    }

    const root = document.documentElement
    root.style.setProperty('--a11y-font-size', FONT_PX[prefs.fontSize] || '16px')
    root.setAttribute('data-theme', prefs.theme)
    root.setAttribute('data-density', prefs.density)
    root.setAttribute('data-clear-font', prefs.clearFont ? 'true' : 'false')
    root.setAttribute('data-reduce-motion', prefs.reduceMotion ? 'true' : 'false')
  }, [prefs])

  const value = useMemo(
    () => ({
      prefs,
      setPref: (key, val) => setPrefs((p) => ({ ...p, [key]: val })),
      resetPrefs: () => setPrefs(DEFAULT_PREFS),
    }),
    [prefs]
  )

  return <AccessibilityContext.Provider value={value}>{children}</AccessibilityContext.Provider>
}

export function useAccessibility() {
  const ctx = useContext(AccessibilityContext)
  if (!ctx) throw new Error('useAccessibility must be used within AccessibilityProvider')
  return ctx
}
