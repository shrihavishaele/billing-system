import { useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'

import { useAccessibility } from '../auth/AccessibilityContext.jsx'
import { useAuth } from '../auth/AuthContext.jsx'

function NavItem({ to, label }) {
  return (
    <NavLink
      to={to}
      className={({ isActive }) => (isActive ? 'nav-item nav-item-active' : 'nav-item')}
    >
      {label}
    </NavLink>
  )
}

export default function Sidebar() {
  const navigate = useNavigate()
  const { userRole, clearAuth } = useAuth()
  const { prefs, setPref, resetPrefs } = useAccessibility()
  const [showA11y, setShowA11y] = useState(false)

  function onLogout() {
    clearAuth()
    navigate('/login', { replace: true })
  }

  return (
    <aside className="sidebar" aria-label="Main navigation">
      <div className="sidebar-header">
        <div className="sidebar-title">SSM Billing</div>
        <div className="sidebar-meta">Role: {userRole || 'unknown'}</div>
      </div>

      <nav className="sidebar-nav">
        <div className="nav-section">
          <div className="nav-section-title">Menu</div>
          <NavItem to="/" label="Dashboard" />
          <NavItem to="/invoices/new" label="Billing (New Invoice)" />
          <NavItem to="/invoices" label="Invoices" />
          <NavItem to="/credit-notes/new" label="Credit Note (Return)" />
          <NavItem to="/credit-notes" label="Credit Notes" />
          <NavItem to="/stock" label="SSM Stock Sheet" />
          <NavItem to="/customers" label="Customers" />
          <NavItem to="/customers/new" label="Add Customer" />
          <NavItem to="/products" label="Products" />
        </div>

        <div className="nav-section">
          <div className="nav-section-title">Admin</div>
          <NavItem to="/admin" label="Admin" />
        </div>
      </nav>

      <div className="sidebar-footer">
        <button
          type="button"
          className="btn"
          aria-expanded={showA11y}
          onClick={() => setShowA11y((v) => !v)}
        >
          Display &amp; Accessibility {showA11y ? '▾' : '▸'}
        </button>

        {showA11y ? (
          <div className="a11y-panel" role="region" aria-label="Display and Accessibility Settings">
            <div className="hint-text">
              Adjust text size, contrast &amp; spacing. Saved automatically; print format stays unchanged.
            </div>

            <div>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>Text Size</div>
              <div className="a11y-btn-group">
                {[
                  { id: 'sm', label: 'A-' },
                  { id: 'md', label: 'A' },
                  { id: 'lg', label: 'A+' },
                  { id: 'xl', label: 'A++' },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    aria-pressed={prefs.fontSize === opt.id}
                    className={`a11y-chip ${prefs.fontSize === opt.id ? 'a11y-chip-active' : ''}`}
                    onClick={() => setPref('fontSize', opt.id)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>Theme</div>
              <div className="a11y-btn-group">
                {[
                  { id: 'standard', label: 'Light' },
                  { id: 'high-contrast', label: 'High Contrast' },
                  { id: 'dark', label: 'Dark' },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    aria-pressed={prefs.theme === opt.id}
                    className={`a11y-chip ${prefs.theme === opt.id ? 'a11y-chip-active' : ''}`}
                    onClick={() => setPref('theme', opt.id)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div style={{ fontWeight: 600, marginBottom: 4 }}>Row Spacing</div>
              <div className="a11y-btn-group">
                {[
                  { id: 'compact', label: 'Compact' },
                  { id: 'comfortable', label: 'Comfy' },
                  { id: 'spacious', label: 'Spacious' },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    aria-pressed={prefs.density === opt.id}
                    className={`a11y-chip ${prefs.density === opt.id ? 'a11y-chip-active' : ''}`}
                    onClick={() => setPref('density', opt.id)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            <label style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <input
                type="checkbox"
                checked={prefs.clearFont}
                onChange={(e) => setPref('clearFont', e.target.checked)}
              />
              Clear readable font (Verdana)
            </label>

            <label style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <input
                type="checkbox"
                checked={prefs.reduceMotion}
                onChange={(e) => setPref('reduceMotion', e.target.checked)}
              />
              Reduce motion
            </label>

            <button type="button" className="a11y-chip" onClick={resetPrefs}>
              Reset defaults
            </button>
          </div>
        ) : null}

        <button type="button" className="btn" onClick={onLogout}>
          Logout
        </button>
      </div>
    </aside>
  )
}
