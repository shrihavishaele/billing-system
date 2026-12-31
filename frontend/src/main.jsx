import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import './styles/index.css'
import { AccessibilityProvider } from './auth/AccessibilityContext.jsx'
import { AuthProvider } from './auth/AuthContext.jsx'
import AppRoutes from './routes/AppRoutes.jsx'
import GlobalErrorBanner from './components/GlobalErrorBanner.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <AccessibilityProvider>
      <AuthProvider>
        <BrowserRouter>
          <GlobalErrorBanner />
          <AppRoutes />
        </BrowserRouter>
      </AuthProvider>
    </AccessibilityProvider>
  </StrictMode>,
)

