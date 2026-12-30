import React, { useEffect, useState } from 'react';
import { Receipt, Plus, Trash2, Printer, CheckCircle2, Barcode } from 'lucide-react';
import { apiRequest } from '../api';
import { useToast } from '../context/ToastContext';

export default function BillingPage({ selectedBranch }) {
  const activeBranch = selectedBranch === 'all' ? 1 : Number(selectedBranch);
  const [medicines, setMedicines] = useState([]);
  const [sales, setSales] = useState([]);
  const [selMedId, setSelMedId] = useState('');
  const [qty, setQty] = useState(1);
  const [cart, setCart] = useState([]);

  const [customerName, setCustomerName] = useState('Walk-in Customer');
  const [customerPhone, setCustomerPhone] = useState('');
  const [doctorName, setDoctorName] = useState('');
  const [discountPct, setDiscountPct] = useState(0);
  const [taxPct, setTaxPct] = useState(5);
  const [paymentMethod, setPaymentMethod] = useState('CASH');
  const [paymentRef, setPaymentRef] = useState('');
  const [barcodeQuick, setBarcodeQuick] = useState('');

  const [invoice, setInvoice] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const { addToast } = useToast();

  const loadData = async () => {
    try {
      const [mRes, sRes] = await Promise.all([
        apiRequest(`/medicines?branch_id=${activeBranch}`),
        apiRequest(`/billing/sales?branch_id=${activeBranch}&limit=25`),
      ]);
      const avail = (mRes.medicines || []).filter((m) => m.usable_stock > 0);
      setMedicines(avail);
      if (avail.length && !selMedId) setSelMedId(String(avail[0].id));
      setSales(sRes.sales || []);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadData();
  }, [activeBranch]);

  const addToCart = (medObj, count = 1) => {
    if (!medObj) return;
    if (count <= 0) return;
    setCart((prev) => {
      const idx = prev.findIndex((i) => i.medicine_id === medObj.id);
      if (idx > -1) {
        const nextQty = prev[idx].quantity + count;
        if (nextQty > medObj.usable_stock) {
          addToast(`Only ${medObj.usable_stock} eligible non-expired units available.`, 'error');
          return prev;
        }
        return prev.map((item, i) => (i === idx ? { ...item, quantity: nextQty } : item));
      }
      if (count > medObj.usable_stock) {
        addToast(`Only ${medObj.usable_stock} eligible non-expired units available.`, 'error');
        return prev;
      }
      return [
        ...prev,
        {
          medicine_id: medObj.id,
          name: medObj.name,
          unit_price: Number(medObj.selling_price || 0),
          max_stock: medObj.usable_stock,
          quantity: count,
        },
      ];
    });
  };

  const handleQuickBarcodeAdd = async () => {
    if (!barcodeQuick.trim()) return;
    try {
      const res = await apiRequest(`/scanner/lookup?code=${encodeURIComponent(barcodeQuick)}&branch_id=${activeBranch}`);
      if (!res.found) {
        addToast(res.message || 'Barcode not found', 'error');
        return;
      }
      if (!res.checkout_allowed) {
        addToast(res.warning || 'No non-expired stock available for checkout.', 'error');
        return;
      }
      const med = medicines.find((m) => m.id === res.medicine.id);
      if (med) {
        addToCart(med, 1);
        setBarcodeQuick('');
      }
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const subtotal = cart.reduce((acc, i) => acc + i.unit_price * i.quantity, 0);
  const discountAmt = subtotal * (Number(discountPct || 0) / 100);
  const taxable = Math.max(0, subtotal - discountAmt);
  const taxAmt = taxable * (Number(taxPct || 0) / 100);
  const grandTotal = taxable + taxAmt;

  const handleCheckout = async (e) => {
    e.preventDefault();
    if (!cart.length) return;
    setSubmitting(true);
    const idempotencyKey = `POS-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    try {
      const res = await apiRequest('/billing/checkout', {
        method: 'POST',
        body: JSON.stringify({
          branch_id: activeBranch,
          customer_name: customerName,
          customer_phone: customerPhone,
          doctor_name: doctorName,
          discount_pct: Number(discountPct),
          tax_pct: Number(taxPct),
          payment_method: paymentMethod,
          payment_ref: paymentRef,
          idempotency_key: idempotencyKey,
          items: cart.map((c) => ({ medicine_id: c.medicine_id, quantity: c.quantity })),
        }),
      });
      setInvoice(res);
      setCart([]);
      addToast(`Bill ${res.sale.invoice_no} completed via automated FEFO!`, 'success');
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="no-print flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Billing &amp; Automated FEFO Dispensing</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Strictly blocks expired/quarantined batches and allocates earliest-expiring stock automatically.
          </p>
        </div>
      </div>

      {/* Printable Invoice View */}
      {invoice && (
        <div className="card-panel p-6 border-2 border-teal-500/40 space-y-4">
          <div className="flex justify-between items-start border-b border-slate-200 dark:border-slate-700 pb-4">
            <div>
              <h2 className="text-lg font-bold text-teal-600">MediStock AI Tax Invoice</h2>
              <div className="text-xs text-slate-500">{invoice.sale.branch_name} &bull; FEFO Verified</div>
            </div>
            <div className="text-right">
              <div className="font-mono font-bold">{invoice.sale.invoice_no}</div>
              <div className="text-xs text-slate-500">{invoice.sale.sale_date} &bull; {invoice.sale.payment_method}</div>
            </div>
          </div>
          <div className="text-xs flex justify-between">
            <span><strong>Customer:</strong> {invoice.sale.customer_name} {invoice.sale.customer_phone && `(${invoice.sale.customer_phone})`}</span>
            <span><strong>Doctor:</strong> {invoice.sale.doctor_name || 'N/A'}</span>
          </div>
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 dark:bg-slate-800">
              <tr><th className="p-2">Medicine</th><th className="p-2">FEFO Batch</th><th className="p-2">Expiry</th><th className="p-2">Qty</th><th className="p-2 text-right">Total</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {invoice.items.map((it, idx) => (
                <tr key={idx}>
                  <td className="p-2 font-semibold">{it.medicine_name}</td>
                  <td className="p-2 font-mono">{it.batch_number}</td>
                  <td className="p-2">{it.expiry_date}</td>
                  <td className="p-2">{it.quantity}</td>
                  <td className="p-2 text-right font-mono">₹{Number(it.line_total).toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="flex justify-between items-center pt-2 border-t border-slate-200 dark:border-slate-700">
            <div className="text-xs text-slate-500">
              Subtotal: ₹{invoice.sale.subtotal.toFixed(2)} | Discount: -₹{invoice.sale.discount_amount.toFixed(2)} | Tax: +₹{invoice.sale.tax_amount.toFixed(2)}
            </div>
            <div className="text-lg font-bold text-teal-600 font-mono">Grand Total: ₹{invoice.sale.grand_total.toFixed(2)}</div>
          </div>
          <div className="no-print flex justify-end gap-2">
            <button onClick={() => setInvoice(null)} className="btn-secondary">Close Invoice</button>
            <button onClick={() => window.print()} className="btn-primary"><Printer className="w-4 h-4" /> Print Invoice</button>
          </div>
        </div>
      )}

      {/* POS Builder */}
      <form onSubmit={handleCheckout} className="no-print grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 space-y-4">
          <div className="card-panel p-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div><label className="text-xs font-semibold">Customer Name</label><input className="input-field" value={customerName} onChange={(e) => setCustomerName(e.target.value)} required /></div>
            <div><label className="text-xs font-semibold">Phone</label><input className="input-field" value={customerPhone} onChange={(e) => setCustomerPhone(e.target.value)} /></div>
            <div><label className="text-xs font-semibold">Doctor</label><input className="input-field" value={doctorName} onChange={(e) => setDoctorName(e.target.value)} /></div>
          </div>

          <div className="card-panel p-4 space-y-3">
            <div className="flex flex-wrap gap-2">
              <div className="flex-1 min-w-[200px]">
                <select className="input-field" value={selMedId} onChange={(e) => setSelMedId(e.target.value)}>
                  {medicines.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name} — ₹{Number(m.selling_price || 0).toFixed(2)} (Usable: {m.usable_stock})
                    </option>
                  ))}
                </select>
              </div>
              <input type="number" min={1} className="input-field w-20 text-center" value={qty} onChange={(e) => setQty(Number(e.target.value))} />
              <button type="button" onClick={() => addToCart(medicines.find((m) => String(m.id) === selMedId), qty)} className="btn-primary">
                <Plus className="w-4 h-4" /> Add
              </button>
            </div>
            <div className="flex gap-2">
              <div className="relative flex-1">
                <Barcode className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  className="input-field pl-9 font-mono"
                  placeholder="Scan product or batch barcode to quick-add..."
                  value={barcodeQuick}
                  onChange={(e) => setBarcodeQuick(e.target.value)}
                  onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleQuickBarcodeAdd(); } }}
                />
              </div>
              <button type="button" onClick={handleQuickBarcodeAdd} className="btn-secondary">Scan Add</button>
            </div>
          </div>

          <div className="card-panel overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 dark:bg-slate-800/70 text-xs uppercase text-slate-500">
                <tr><th className="px-4 py-3">Medicine</th><th className="px-4 py-3">MRP (₹)</th><th className="px-4 py-3">Qty</th><th className="px-4 py-3">Line Total</th><th className="px-4 py-3"></th></tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {cart.map((c) => (
                  <tr key={c.medicine_id}>
                    <td className="px-4 py-3 font-semibold">{c.name}</td>
                    <td className="px-4 py-3 font-mono">₹{c.unit_price.toFixed(2)}</td>
                    <td className="px-4 py-3 font-mono">{c.quantity}</td>
                    <td className="px-4 py-3 font-mono font-bold">₹{(c.unit_price * c.quantity).toFixed(2)}</td>
                    <td className="px-4 py-3 text-right">
                      <button type="button" onClick={() => setCart((p) => p.filter((x) => x.medicine_id !== c.medicine_id))} className="text-rose-500">
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
                {cart.length === 0 && (
                  <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-400">Cart empty. Add medicines above to dispense via FEFO.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="lg:col-span-4 card-panel p-5 space-y-4 h-fit">
          <h3 className="text-sm font-bold flex items-center gap-2"><Receipt className="w-4 h-4 text-teal-600" /> Billing Summary</h3>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between"><span className="text-slate-500">Subtotal</span><span className="font-mono font-semibold">₹{subtotal.toFixed(2)}</span></div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-500">Discount (%)</span>
              <input type="number" min={0} max={100} step="0.5" className="input-field w-24 text-right py-1" value={discountPct} onChange={(e) => setDiscountPct(e.target.value)} />
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-500">GST Tax (%)</span>
              <input type="number" min={0} max={50} step="0.5" className="input-field w-24 text-right py-1" value={taxPct} onChange={(e) => setTaxPct(e.target.value)} />
            </div>
          </div>

          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/70 text-center">
            <div className="text-[11px] uppercase text-slate-500 font-semibold">Grand Total</div>
            <div className="text-2xl font-bold font-mono text-teal-600">₹{grandTotal.toFixed(2)}</div>
          </div>

          <div>
            <label className="text-xs font-semibold block mb-1.5">Payment Method</label>
            <div className="grid grid-cols-3 gap-2">
              {['CASH', 'UPI', 'CARD'].map((pm) => (
                <button
                  key={pm}
                  type="button"
                  onClick={() => setPaymentMethod(pm)}
                  className={`py-2 rounded-lg text-xs font-semibold border ${
                    paymentMethod === pm ? 'bg-teal-600 text-white border-teal-600' : 'border-slate-300 dark:border-slate-700'
                  }`}
                >
                  {pm}
                </button>
              ))}
            </div>
          </div>
          {paymentMethod !== 'CASH' && (
            <input className="input-field font-mono text-xs" placeholder="UPI / Card Reference" value={paymentRef} onChange={(e) => setPaymentRef(e.target.value)} />
          )}

          <button type="submit" disabled={!cart.length || submitting} className="btn-primary w-full py-2.5">
            <CheckCircle2 className="w-4 h-4" /> {submitting ? 'Processing FEFO...' : 'Complete Sale & Generate Invoice'}
          </button>
        </div>
      </form>

      {/* Recent Sales */}
      <div className="no-print card-panel overflow-x-auto">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 font-semibold text-sm">Recent Counter Sales (Live Transactions)</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
            <tr><th className="p-3">Invoice</th><th className="p-3">Customer</th><th className="p-3">Mode</th><th className="p-3">Units</th><th className="p-3">Total (₹)</th><th className="p-3">Action</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {sales.map((s) => (
              <tr key={s.id}>
                <td className="p-3 font-mono font-semibold text-teal-600">{s.invoice_no}</td>
                <td className="p-3">{s.customer_name}</td>
                <td className="p-3">{s.payment_method}</td>
                <td className="p-3">{s.total_units}</td>
                <td className="p-3 font-mono font-bold">₹{Number(s.grand_total).toFixed(2)}</td>
                <td className="p-3">
                  <button
                    onClick={async () => {
                      const d = await apiRequest(`/billing/sales/${s.id}`);
                      setInvoice(d);
                    }}
                    className="btn-secondary py-1 px-2.5 text-xs"
                  >
                    View Invoice
                  </button>
                </td>
              </tr>
            ))}
            {sales.length === 0 && <tr><td colSpan={6} className="p-6 text-center text-slate-400">No live POS counter bills yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
