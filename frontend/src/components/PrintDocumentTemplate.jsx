function formatExpiryMmYy(value) {
  if (!value) return ''
  const parts = String(value).split('-')
  if (parts.length === 3) {
    return `${parts[1]}/${parts[0].slice(2)}`
  }
  return String(value)
}

function formatDateDots(value) {
  if (!value) return ''
  const s = String(value).slice(0, 10)
  const parts = s.split('-')
  if (parts.length === 3) {
    return `${parts[2]}.${parts[1]}.${parts[0]}`
  }
  return s
}

export default function PrintDocumentTemplate({ type, doc }) {
  const isCreditNote = type === 'CREDIT_NOTE'
  const title = isCreditNote ? 'CREDIT NOTE' : 'TAX INVOICE'
  const docNumber = isCreditNote
    ? doc.credit_note_number || `#${doc.id}`
    : doc.invoice_number || `#${doc.id}`
  const docDate = formatDateDots(
    isCreditNote ? doc.credit_note_date : doc.invoice_date || doc.created_at
  )
  const items = doc.items || []
  const totalUnits = items.reduce(
    (sum, it) => sum + Number(it.quantity || 0) + Number(it.free_quantity || 0),
    0
  )
  const subTotal = Number(doc.subtotal_amount || 0)
  const discPct = Number(doc.discount_amount || 0)
  const discAmt = (subTotal * discPct) / 100
  const netTotal = subTotal - discAmt

  const dashed = '1px dashed #333'

  return (
    <div
      className="ssm-print-sheet"
      style={{
        fontFamily: "'Courier New', Courier, monospace",
        fontSize: 12,
        lineHeight: 1.4,
        color: '#000',
        background: '#fff',
        padding: '16px 20px',
        maxWidth: 960,
        minHeight: '720px',
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div className="ssm-print-body" style={{ flex: 1 }}>
      <div style={{ textAlign: 'center', fontWeight: 700, fontSize: 14, marginBottom: 4 }}>
        {title}
        {doc.status === 'CANCELLED' ? ' (CANCELLED)' : ''}
      </div>

      {/* Company Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', paddingBottom: 8 }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 13 }}>{import.meta.env.VITE_COMPANY_NAME || 'YOUR MEDICAL STORE'}</div>
          <div>{import.meta.env.VITE_COMPANY_ADDRESS_LINE1 || ''}</div>
          <div>{import.meta.env.VITE_COMPANY_ADDRESS_LINE2 || ''}</div>
        </div>
        <div style={{ textAlign: 'left', minWidth: 250 }}>
          <div>GSTIN : {import.meta.env.VITE_COMPANY_GSTIN || ''}</div>
          <div>DL.No.: {import.meta.env.VITE_COMPANY_DL_NO_1 || ''}</div>
          <div>DL.No.: {import.meta.env.VITE_COMPANY_DL_NO_2 || ''}</div>
        </div>
      </div>

      {/* Customer & Invoice Meta */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1.3fr 1fr 0.8fr',
          gap: 12,
          borderTop: dashed,
          borderBottom: dashed,
          padding: '6px 0',
        }}
      >
        <div>
          <div>
            <strong>To :</strong> {doc.customer_name || `Customer #${doc.customer_id}`}
          </div>
          {doc.customer_address ? <div>{doc.customer_address}</div> : null}
          {doc.customer_phone ? <div>Ph: {doc.customer_phone}</div> : null}
        </div>
        <div>
          <div>GSTIN : {doc.customer_gstin || ''}</div>
          <div>DL No.s : {doc.customer_dl_no_1 || ''}</div>
          <div>DL No.s : {doc.customer_dl_no_2 || ''}</div>
        </div>
        <div>
          <div>
            Invoice No.: <strong>{docNumber}</strong>
          </div>
          <div>Date : {docDate}</div>
        </div>
      </div>

      {/* Items Table */}
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11.5, marginTop: 2 }}>
        <thead>
          <tr style={{ borderBottom: dashed }}>
            <th style={{ padding: '4px 3px', textAlign: 'left' }}>S.No.</th>
            <th style={{ padding: '4px 3px', textAlign: 'left' }}>Product Name</th>
            <th style={{ padding: '4px 3px', textAlign: 'left' }}>HSN</th>
            <th style={{ padding: '4px 3px', textAlign: 'left' }}>Pack</th>
            <th style={{ padding: '4px 3px', textAlign: 'left' }}>Mfg</th>
            <th style={{ padding: '4px 3px', textAlign: 'left' }}>Batch</th>
            <th style={{ padding: '4px 3px', textAlign: 'left' }}>Expiry</th>
            <th style={{ padding: '4px 3px', textAlign: 'right' }}>Qty</th>
            <th style={{ padding: '4px 3px', textAlign: 'right' }}>Free</th>
            <th style={{ padding: '4px 3px', textAlign: 'right' }}>MRP</th>
            {!isCreditNote ? (
              <th style={{ padding: '4px 3px', textAlign: 'right' }}>New MRP</th>
            ) : null}
            <th style={{ padding: '4px 3px', textAlign: 'right' }}>
              {isCreditNote ? 'Rate' : 'PTR'}
            </th>
            <th style={{ padding: '4px 3px', textAlign: 'right' }}>Value</th>
            {isCreditNote ? (
              <th style={{ padding: '4px 3px', textAlign: 'right' }}>Net Value</th>
            ) : null}
            <th style={{ padding: '4px 3px', textAlign: 'right' }}>GST%</th>
            <th style={{ padding: '4px 3px', textAlign: 'right' }}>Amount</th>
          </tr>
        </thead>
        <tbody>
          {items.map((it, idx) => {
            const val = Number(it.unit_price || 0) * Number(it.quantity || 0)
            return (
              <tr key={it.id || idx}>
                <td style={{ padding: '3px' }}>{idx + 1}</td>
                <td style={{ padding: '3px' }}>{it.product_name || ''}</td>
                <td style={{ padding: '3px' }}>{it.hsn || ''}</td>
                <td style={{ padding: '3px' }}>{it.pack || ''}</td>
                <td style={{ padding: '3px' }}>{it.mfg || ''}</td>
                <td style={{ padding: '3px' }}>{it.batch_number || ''}</td>
                <td style={{ padding: '3px' }}>{formatExpiryMmYy(it.expiry_date)}</td>
                <td style={{ padding: '3px', textAlign: 'right' }}>{Number(it.quantity)}</td>
                <td style={{ padding: '3px', textAlign: 'right' }}>{Number(it.free_quantity || 0)}</td>
                <td style={{ padding: '3px', textAlign: 'right' }}>
                  {it.mrp != null ? Number(it.mrp).toFixed(2) : ''}
                </td>
                {!isCreditNote ? (
                  <td style={{ padding: '3px', textAlign: 'right' }}>
                    {it.new_mrp != null ? Number(it.new_mrp).toFixed(2) : ''}
                  </td>
                ) : null}
                <td style={{ padding: '3px', textAlign: 'right' }}>
                  {Number(it.unit_price || 0).toFixed(2)}
                </td>
                <td style={{ padding: '3px', textAlign: 'right' }}>{val.toFixed(2)}</td>
                {isCreditNote ? (
                  <td style={{ padding: '3px', textAlign: 'right' }}>
                    {Number(it.taxable_amount || 0).toFixed(2)}
                  </td>
                ) : null}
                <td style={{ padding: '3px', textAlign: 'right' }}>
                  {Number(it.gst_percent || 0)}
                </td>
                <td style={{ padding: '3px', textAlign: 'right' }}>
                  {Number(it.line_total || 0).toFixed(2)}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
      </div>

      {/* Summary Section (pinned to bottom) */}
      <div className="ssm-print-footer" style={{ marginTop: 'auto', paddingTop: 16 }}>
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1.4fr 0.9fr 0.9fr',
          gap: 16,
          borderTop: dashed,
          borderBottom: dashed,
          padding: '6px 0',
        }}
      >
        <div>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11.5 }}>
            <thead>
              <tr>
                <th style={{ textAlign: 'left', padding: '2px 4px' }}>GST %</th>
                <th style={{ textAlign: 'right', padding: '2px 4px' }}>Amount</th>
                <th style={{ textAlign: 'right', padding: '2px 4px' }}>CGST AMT</th>
                <th style={{ textAlign: 'right', padding: '2px 4px' }}>SGST AMT</th>
              </tr>
            </thead>
            <tbody>
              {(doc.gst_breakup || []).map((g) => (
                <tr key={g.gst_percent}>
                  <td style={{ padding: '2px 4px' }}>{Number(g.gst_percent)}%</td>
                  <td style={{ textAlign: 'right', padding: '2px 4px' }}>
                    {Number(g.taxable_amount).toFixed(2)}
                  </td>
                  <td style={{ textAlign: 'right', padding: '2px 4px' }}>
                    {Number(g.cgst_amount).toFixed(2)}
                  </td>
                  <td style={{ textAlign: 'right', padding: '2px 4px' }}>
                    {Number(g.sgst_amount).toFixed(2)}
                  </td>
                </tr>
              ))}
              {isCreditNote ? (
                <tr style={{ fontWeight: 700 }}>
                  <td style={{ padding: '2px 4px' }}>TOTAL :</td>
                  <td style={{ textAlign: 'right', padding: '2px 4px' }}>{netTotal.toFixed(2)}</td>
                  <td style={{ textAlign: 'right', padding: '2px 4px' }}>
                    {Number(doc.cgst_amount || 0).toFixed(2)}
                  </td>
                  <td style={{ textAlign: 'right', padding: '2px 4px' }}>
                    {Number(doc.sgst_amount || 0).toFixed(2)}
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>Disc % :</span>
            <span>{discPct > 0 ? `${discPct.toFixed(2)}%` : ''}</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>No.of Items :</span>
            <span>{items.length}</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>No.of Units :</span>
            <span>{totalUnits}</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>Adjust (+/-) :</span>
            <span>{Number(doc.adjust_amount || 0) !== 0 ? Number(doc.adjust_amount).toFixed(2) : ''}</span>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>Sub Total:</span>
            <span>{subTotal.toFixed(2)}</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>Disc amt :</span>
            <span>{discAmt.toFixed(2)}</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>Net Total:</span>
            <span>{netTotal.toFixed(2)}</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span>GST:</span>
            <span>{Number(doc.gst_amount || 0).toFixed(2)}</span>
          </div>
        </div>
      </div>

      {/* NET PAYABLE */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'flex-end',
          alignItems: 'baseline',
          gap: 24,
          padding: '6px 0',
          borderBottom: dashed,
        }}
      >
        <span style={{ fontWeight: 700 }}>NET PAYABLE :</span>
        <span style={{ fontWeight: 700, fontSize: 17 }}>
          {Number(doc.total_amount || 0).toFixed(2)}
        </span>
      </div>

      {/* Footer */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          paddingTop: 6,
          fontSize: 11.5,
        }}
      >
        <span>E. &amp; O. E.</span>
        <span>for {import.meta.env.VITE_COMPANY_SIGNATURE || import.meta.env.VITE_COMPANY_NAME || 'Your Medical Store'}</span>
      </div>
      </div>
    </div>
  )
}
