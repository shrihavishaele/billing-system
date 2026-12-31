import { Navigate, Route, Routes } from 'react-router-dom'

import ProtectedRoute from './ProtectedRoute.jsx'

import DashboardLayout from '../components/DashboardLayout.jsx'
import DashboardPage from '../pages/DashboardPage.jsx'
import AdminPage from '../pages/AdminPage.jsx'
import ForbiddenPage from '../pages/ForbiddenPage.jsx'
import InvoiceCreatePage from '../pages/InvoiceCreatePage.jsx'
import InvoiceDetailPage from '../pages/InvoiceDetailPage.jsx'
import InvoiceListPage from '../pages/InvoiceListPage.jsx'
import LoginPage from '../pages/LoginPage.jsx'
import RegisterPage from '../pages/RegisterPage.jsx'
import ProductsPage from '../pages/ProductsPage.jsx'
import StockSheetPage from '../pages/StockSheetPage.jsx'
import CustomersPage from '../pages/CustomersPage.jsx'
import CustomerDetailPage from '../pages/CustomerDetailPage.jsx'
import CustomerCreatePage from '../pages/CustomerCreatePage.jsx'
import CreditNoteCreatePage from '../pages/CreditNoteCreatePage.jsx'
import CreditNoteListPage from '../pages/CreditNoteListPage.jsx'
import CreditNoteDetailPage from '../pages/CreditNoteDetailPage.jsx'

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
		<Route path="/register" element={<RegisterPage />} />
      <Route path="/forbidden" element={<ForbiddenPage />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<DashboardLayout />}>
          <Route path="/" element={<DashboardPage />} />

          <Route path="/invoices" element={<InvoiceListPage />} />
          <Route path="/invoices/:invoiceId" element={<InvoiceDetailPage />} />
          <Route path="/invoices/new" element={<InvoiceCreatePage />} />

          <Route path="/credit-notes" element={<CreditNoteListPage />} />
          <Route path="/credit-notes/new" element={<CreditNoteCreatePage />} />
          <Route path="/credit-notes/:creditNoteId" element={<CreditNoteDetailPage />} />

          <Route path="/stock" element={<StockSheetPage />} />
          <Route path="/products" element={<ProductsPage />} />
          <Route path="/customers" element={<CustomersPage />} />
          <Route path="/customers/new" element={<CustomerCreatePage />} />
          <Route path="/customers/:customerId" element={<CustomerDetailPage />} />

          <Route path="/admin" element={<AdminPage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
