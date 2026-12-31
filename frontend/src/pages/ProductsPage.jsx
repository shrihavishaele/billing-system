import { useEffect, useMemo, useState } from 'react'

import { apiRequest } from '../api/client.js'

async function readErrorMessage(response) {
  const data = await response.json().catch(() => null)
  const message = data?.message
  return typeof message === 'string' && message ? message : 'Request failed'
}

function formatDate(value) {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return String(value)
  return d.toLocaleDateString()
}

export default function ProductsPage() {
  const [products, setProducts] = useState([])
  const [selectedProductId, setSelectedProductId] = useState('')

  const [batches, setBatches] = useState([])
  const [isLoadingProducts, setIsLoadingProducts] = useState(false)
  const [isLoadingBatches, setIsLoadingBatches] = useState(false)

  const [isCreatingProduct, setIsCreatingProduct] = useState(false)
  const [productName, setProductName] = useState('')
  const [productSku, setProductSku] = useState('')
  const [productMrp, setProductMrp] = useState('')
  const [productPurchasePrice, setProductPurchasePrice] = useState('')

  const [isUpdatingProduct, setIsUpdatingProduct] = useState(false)
  const [isDeletingProduct, setIsDeletingProduct] = useState(false)
  const [editName, setEditName] = useState('')
  const [editSku, setEditSku] = useState('')
  const [editMrp, setEditMrp] = useState('')
  const [editPurchasePrice, setEditPurchasePrice] = useState('')

  const [isCreatingBatch, setIsCreatingBatch] = useState(false)
  const [batchNumber, setBatchNumber] = useState('')
  const [batchExpiry, setBatchExpiry] = useState('')
  const [batchQty, setBatchQty] = useState('')

  const [errorMessage, setErrorMessage] = useState('')

  useEffect(() => {
    let cancelled = false

    async function loadProducts() {
      setIsLoadingProducts(true)
      setErrorMessage('')
      try {
        const res = await apiRequest('/api/v1/products', { method: 'GET' })
        if (!res.ok) {
          const msg = await readErrorMessage(res)
          if (!cancelled) setErrorMessage(msg)
          return
        }
        const data = await res.json().catch(() => [])
        if (!cancelled) setProducts(Array.isArray(data) ? data : [])
      } catch {
        if (!cancelled) setErrorMessage('Network error')
      } finally {
        if (!cancelled) setIsLoadingProducts(false)
      }
    }

    loadProducts()
    return () => {
      cancelled = true
    }
  }, [])

  async function reloadProducts() {
    setIsLoadingProducts(true)
    setErrorMessage('')
    try {
      const res = await apiRequest('/api/v1/products', { method: 'GET' })
      if (!res.ok) {
        const msg = await readErrorMessage(res)
        setErrorMessage(msg)
        return
      }
      const data = await res.json().catch(() => [])
      setProducts(Array.isArray(data) ? data : [])
    } catch {
      setErrorMessage('Network error')
    } finally {
      setIsLoadingProducts(false)
    }
  }

  useEffect(() => {
    let cancelled = false

    async function loadBatches(productId) {
      if (!productId) {
        setBatches([])
        return
      }

      setIsLoadingBatches(true)
      setErrorMessage('')
      try {
        const res = await apiRequest(`/api/v1/products/${productId}/batches`, { method: 'GET' })
        if (!res.ok) {
          const msg = await readErrorMessage(res)
          if (!cancelled) setErrorMessage(msg)
          return
        }
        const data = await res.json().catch(() => [])
        if (!cancelled) setBatches(Array.isArray(data) ? data : [])
      } catch {
        if (!cancelled) setErrorMessage('Network error')
      } finally {
        if (!cancelled) setIsLoadingBatches(false)
      }
    }

    loadBatches(selectedProductId)
    return () => {
      cancelled = true
    }
  }, [selectedProductId])

  const selectedProduct = useMemo(() => {
    if (!selectedProductId) return null
    const n = Number(selectedProductId)
    if (!Number.isFinite(n)) return null
    return products.find((p) => p?.id === n) || null
  }, [products, selectedProductId])

  useEffect(() => {
    if (!selectedProduct) {
      setEditName('')
      setEditSku('')
      setEditMrp('')
      setEditPurchasePrice('')
      return
    }
    setEditName(typeof selectedProduct.name === 'string' ? selectedProduct.name : '')
    setEditSku(typeof selectedProduct.sku === 'string' ? selectedProduct.sku : '')
    setEditMrp(selectedProduct.mrp === null || selectedProduct.mrp === undefined ? '' : String(selectedProduct.mrp))
    setEditPurchasePrice(
      selectedProduct.purchase_price === null || selectedProduct.purchase_price === undefined
        ? ''
        : String(selectedProduct.purchase_price)
    )
  }, [selectedProduct])

  async function onCreateProduct(e) {
    e.preventDefault()
    if (isCreatingProduct) return

    setErrorMessage('')
    setIsCreatingProduct(true)
    try {
      const payload = {
        name: productName.trim(),
        sku: productSku.trim(),
        // Send as string to avoid floating-point rounding; backend parses Decimal.
        mrp: productMrp.trim() ? productMrp.trim() : null,
        purchase_price: productPurchasePrice.trim() ? productPurchasePrice.trim() : null,
      }

      const res = await apiRequest('/api/v1/products', { method: 'POST', json: payload })
      if (!res.ok) {
        const msg = await readErrorMessage(res)
        setErrorMessage(msg)
        return
      }

      const created = await res.json().catch(() => null)
      const id = created?.id
      await reloadProducts()

      setProductName('')
      setProductSku('')
      setProductMrp('')
      setProductPurchasePrice('')

      if (typeof id === 'number') setSelectedProductId(String(id))
    } catch {
      setErrorMessage('Network error')
    } finally {
      setIsCreatingProduct(false)
    }
  }

  async function onCreateBatch(e) {
    e.preventDefault()
    if (isCreatingBatch) return
    if (!selectedProductId) return

    setErrorMessage('')
    setIsCreatingBatch(true)
    try {
      const qty = batchQty.trim() ? Number(batchQty) : NaN
      const payload = {
        batch_number: batchNumber.trim(),
        expiry_date: batchExpiry,
        quantity: Number.isFinite(qty) ? qty : batchQty,
      }

      const res = await apiRequest(`/api/v1/products/${selectedProductId}/batches`, {
        method: 'POST',
        json: payload,
      })
      if (!res.ok) {
        const msg = await readErrorMessage(res)
        setErrorMessage(msg)
        return
      }

      setBatchNumber('')
      setBatchExpiry('')
      setBatchQty('')

      // Refresh batches list
      const batchesRes = await apiRequest(`/api/v1/products/${selectedProductId}/batches`, { method: 'GET' })
      if (batchesRes.ok) {
        const data = await batchesRes.json().catch(() => [])
        setBatches(Array.isArray(data) ? data : [])
      }
    } catch {
      setErrorMessage('Network error')
    } finally {
      setIsCreatingBatch(false)
    }
  }

  async function onUpdateSelectedProduct(e) {
    e.preventDefault()
    if (!selectedProductId) return
    if (isUpdatingProduct) return

    setErrorMessage('')
    setIsUpdatingProduct(true)
    try {
      const payload = {
        name: editName.trim(),
        sku: editSku.trim(),
        mrp: editMrp.trim() ? editMrp.trim() : null,
        purchase_price: editPurchasePrice.trim() ? editPurchasePrice.trim() : null,
      }

      const res = await apiRequest(`/api/v1/products/${selectedProductId}`, { method: 'PATCH', json: payload })
      if (!res.ok) {
        const msg = await readErrorMessage(res)
        setErrorMessage(msg)
        return
      }
      await reloadProducts()
    } catch {
      setErrorMessage('Network error')
    } finally {
      setIsUpdatingProduct(false)
    }
  }

  async function onDeleteSelectedProduct() {
    if (!selectedProductId) return
    if (isDeletingProduct) return
    const ok = window.confirm('Delete this product?')
    if (!ok) return

    setErrorMessage('')
    setIsDeletingProduct(true)
    try {
      const res = await apiRequest(`/api/v1/products/${selectedProductId}`, { method: 'DELETE' })
      if (!res.ok) {
        const msg = await readErrorMessage(res)
        setErrorMessage(msg)
        return
      }
      await reloadProducts()
      setSelectedProductId('')
      setBatches([])
    } catch {
      setErrorMessage('Network error')
    } finally {
      setIsDeletingProduct(false)
    }
  }

  return (
    <div>
      <h2>Products</h2>

      {errorMessage ? <div role="alert">{errorMessage}</div> : null}

      <h3>Create product</h3>
      <form onSubmit={onCreateProduct} style={{ marginBottom: 16 }}>
        <div style={{ display: 'grid', gap: 8, maxWidth: 720 }}>
          <label>
            Name
            <input value={productName} onChange={(e) => setProductName(e.target.value)} disabled={isCreatingProduct} required />
          </label>

          <label>
            SKU
            <input value={productSku} onChange={(e) => setProductSku(e.target.value)} disabled={isCreatingProduct} required />
          </label>

          <label>
            MRP (stored)
            <input type="number" step="0.01" min="0" value={productMrp} onChange={(e) => setProductMrp(e.target.value)} disabled={isCreatingProduct} />
          </label>

          <label>
            Purchase price (stored)
            <input type="number" step="0.01" min="0" value={productPurchasePrice} onChange={(e) => setProductPurchasePrice(e.target.value)} disabled={isCreatingProduct} />
          </label>

          <button type="submit" className="btn" disabled={isCreatingProduct || !productName.trim() || !productSku.trim()}>
            {isCreatingProduct ? 'Creating…' : 'Create product'}
          </button>
        </div>
      </form>

      <div style={{ marginBottom: 12 }}>
        <label>
          Product
          <select
            value={selectedProductId}
            onChange={(e) => setSelectedProductId(e.target.value)}
            disabled={isLoadingProducts}
            style={{ marginLeft: 8 }}
          >
            <option value="">Select…</option>
            {products.map((p) => (
              <option key={p.id} value={String(p.id)}>
                {p.name} ({p.sku})
              </option>
            ))}
          </select>
        </label>
        {isLoadingProducts ? <span style={{ marginLeft: 8 }}>Loading…</span> : null}
      </div>

      {selectedProduct ? (
        <div style={{ marginBottom: 12 }}>
          <div>
            <strong>Product ID:</strong> {selectedProduct.id}
          </div>
          <div>
            <strong>Name:</strong> {selectedProduct.name}
          </div>
          <div>
            <strong>SKU:</strong> {selectedProduct.sku}
          </div>
          <div>
            <strong>MRP (stored):</strong>{' '}
            {'mrp' in selectedProduct && selectedProduct.mrp !== null && selectedProduct.mrp !== undefined
              ? String(selectedProduct.mrp)
              : ''}
          </div>
          <div>
            <strong>Purchase price (stored):</strong>{' '}
            {'purchase_price' in selectedProduct && selectedProduct.purchase_price !== null && selectedProduct.purchase_price !== undefined
              ? String(selectedProduct.purchase_price)
              : ''}
          </div>

          <h3 style={{ marginTop: 16 }}>Edit product</h3>
          <form onSubmit={onUpdateSelectedProduct} style={{ display: 'grid', gap: 8, maxWidth: 720 }}>
            <label>
              Name
              <input value={editName} onChange={(e) => setEditName(e.target.value)} disabled={isUpdatingProduct || isDeletingProduct} required />
            </label>

            <label>
              SKU
              <input value={editSku} onChange={(e) => setEditSku(e.target.value)} disabled={isUpdatingProduct || isDeletingProduct} required />
            </label>

            <label>
              MRP (stored)
              <input type="number" step="0.01" min="0" value={editMrp} onChange={(e) => setEditMrp(e.target.value)} disabled={isUpdatingProduct || isDeletingProduct} />
            </label>

            <label>
              Purchase price (stored)
              <input type="number" step="0.01" min="0" value={editPurchasePrice} onChange={(e) => setEditPurchasePrice(e.target.value)} disabled={isUpdatingProduct || isDeletingProduct} />
            </label>

            <div>
              <button type="submit" className="btn" disabled={isUpdatingProduct || isDeletingProduct || !editName.trim() || !editSku.trim()}>
                {isUpdatingProduct ? 'Saving…' : 'Save product'}
              </button>
              <button type="button" className="btn" onClick={onDeleteSelectedProduct} disabled={isUpdatingProduct || isDeletingProduct} style={{ marginLeft: 8 }}>
                {isDeletingProduct ? 'Deleting…' : 'Delete product'}
              </button>
            </div>
          </form>
        </div>
      ) : null}

      <h3>Add batch</h3>
      <form onSubmit={onCreateBatch} style={{ marginBottom: 16 }}>
        <div style={{ display: 'grid', gap: 8, maxWidth: 720 }}>
          <div style={{ fontSize: 12, opacity: 0.8 }}>
            Select a product above, then add a batch with expiry date and quantity.
          </div>
          <label>
            Batch number
            <input value={batchNumber} onChange={(e) => setBatchNumber(e.target.value)} disabled={isCreatingBatch || !selectedProductId} required />
          </label>
          <label>
            Expiry date
            <input type="date" value={batchExpiry} onChange={(e) => setBatchExpiry(e.target.value)} disabled={isCreatingBatch || !selectedProductId} required />
          </label>
          <label>
            Quantity
            <input type="number" min="0" step="1" value={batchQty} onChange={(e) => setBatchQty(e.target.value)} disabled={isCreatingBatch || !selectedProductId} required />
          </label>
          <button type="submit" className="btn" disabled={isCreatingBatch || !selectedProductId}>
            {isCreatingBatch ? 'Adding…' : 'Add batch'}
          </button>
        </div>
      </form>

      <h3>Batches</h3>
      {isLoadingBatches ? <div>Loading…</div> : null}

      <table style={{ width: '100%', borderCollapse: 'collapse' }}>
        <thead>
          <tr>
            <th align="left">Batch #</th>
            <th align="left">Expiry</th>
            <th align="right">Quantity (backend)</th>
            <th align="left">Batch ID</th>
          </tr>
        </thead>
        <tbody>
          {!selectedProductId ? (
            <tr>
              <td colSpan={4}>Select a product to view batches.</td>
            </tr>
          ) : null}

          {selectedProductId && batches.length === 0 && !isLoadingBatches ? (
            <tr>
              <td colSpan={4}>No batches found.</td>
            </tr>
          ) : null}

          {batches.map((b) => (
            <tr key={String(b.id)}>
              <td>{typeof b.batch_number === 'string' ? b.batch_number : ''}</td>
              <td>{formatDate(b.expiry_date)}</td>
              <td align="right">{typeof b.quantity === 'number' ? b.quantity : ''}</td>
              <td>{typeof b.id === 'number' ? b.id : ''}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div style={{ marginTop: 8, fontSize: 12, opacity: 0.8 }}>
        Stock, expiry eligibility, and oversell rules are enforced by the backend.
      </div>
    </div>
  )
}
