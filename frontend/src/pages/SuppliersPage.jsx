import React, { useEffect, useState } from 'react';
import { Truck, Plus, PackageCheck } from 'lucide-react';
import { apiRequest } from '../api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export default function SuppliersPage({ branches }) {
  const [suppliers, setSuppliers] = useState([]);
  const [pos, setPos] = useState([]);
  const [medicines, setMedicines] = useState([]);
  const [supForm, setSupForm] = useState({ name: '', contact_person: '', phone: '', lead_time_days: 5, return_window_days: 45, return_policy_notes: '' });
  const [poForm, setPoForm] = useState({ branch_id: 1, supplier_id: '', medicine_id: '', ordered_qty: 50, unit_cost: 12 });
  const { user } = useAuth();
  const { addToast } = useToast();

  const loadData = async () => {
    try {
      const [sRes, pRes, mRes] = await Promise.all([apiRequest('/suppliers'), apiRequest('/purchase-orders'), apiRequest('/medicines')]);
      setSuppliers(sRes.suppliers || []);
      setPos(pRes.purchase_orders || []);
      setMedicines(mRes.medicines || []);
      if (sRes.suppliers?.length && !poForm.supplier_id) {
        setPoForm((p) => ({ ...p, supplier_id: String(sRes.suppliers[0].id), medicine_id: String(mRes.medicines?.[0]?.id || '') }));
      }
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreateSupplier = async (e) => {
    e.preventDefault();
    try {
      await apiRequest('/suppliers', { method: 'POST', body: JSON.stringify(supForm) });
      addToast('Supplier added.', 'success');
      setSupForm({ name: '', contact_person: '', phone: '', lead_time_days: 5, return_window_days: 45, return_policy_notes: '' });
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleCreatePo = async (e) => {
    e.preventDefault();
    try {
      await apiRequest('/purchase-orders', { method: 'POST', body: JSON.stringify(poForm) });
      addToast('Purchase order created.', 'success');
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleReceivePo = async (poId) => {
    try {
      const res = await apiRequest(`/purchase-orders/${poId}/receive`, { method: 'POST', body: JSON.stringify({}) });
      addToast(res.message, 'success');
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight flex items-center gap-2"><Truck className="w-5 h-5 text-teal-600" /> Supplier Management &amp; Purchase Orders</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">Configure supplier lead times, pre-expiry return policies, and receive purchase orders into batches.</p>
      </div>

      {user?.role === 'admin' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <form onSubmit={handleCreateSupplier} className="card-panel p-4 space-y-3">
            <h3 className="text-sm font-semibold">Add Supplier</h3>
            <div className="grid grid-cols-2 gap-2">
              <input className="input-field" placeholder="Supplier Name *" required value={supForm.name} onChange={(e) => setSupForm({ ...supForm, name: e.target.value })} />
              <input className="input-field" placeholder="Contact Person" value={supForm.contact_person} onChange={(e) => setSupForm({ ...supForm, contact_person: e.target.value })} />
              <input type="number" className="input-field" placeholder="Lead Time (days)" value={supForm.lead_time_days} onChange={(e) => setSupForm({ ...supForm, lead_time_days: e.target.value })} />
              <input type="number" className="input-field" placeholder="Return Window (days)" value={supForm.return_window_days} onChange={(e) => setSupForm({ ...supForm, return_window_days: e.target.value })} />
            </div>
            <button type="submit" className="btn-primary"><Plus className="w-4 h-4" /> Save Supplier</button>
          </form>

          <form onSubmit={handleCreatePo} className="card-panel p-4 space-y-3">
            <h3 className="text-sm font-semibold">Create Purchase Order</h3>
            <div className="grid grid-cols-2 gap-2">
              <select className="input-field" value={poForm.medicine_id} onChange={(e) => setPoForm({ ...poForm, medicine_id: e.target.value })}>
                {medicines.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
              </select>
              <select className="input-field" value={poForm.supplier_id} onChange={(e) => setPoForm({ ...poForm, supplier_id: e.target.value })}>
                {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
              <select className="input-field" value={poForm.branch_id} onChange={(e) => setPoForm({ ...poForm, branch_id: e.target.value })}>
                {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
              </select>
              <input type="number" min={1} className="input-field" placeholder="Quantity" value={poForm.ordered_qty} onChange={(e) => setPoForm({ ...poForm, ordered_qty: e.target.value })} />
            </div>
            <button type="submit" className="btn-primary"><Plus className="w-4 h-4" /> Place Purchase Order</button>
          </form>
        </div>
      )}

      <div className="card-panel overflow-x-auto">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold">Suppliers &amp; Return Policies</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
            <tr><th className="p-3">Supplier</th><th className="p-3">Contact</th><th className="p-3">Lead Time</th><th className="p-3">Return Window</th><th className="p-3">Policy</th><th className="p-3">Active Stock</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {suppliers.map((s) => (
              <tr key={s.id}>
                <td className="p-3 font-semibold">{s.name}</td>
                <td className="p-3">{s.contact_person} &bull; {s.phone}</td>
                <td className="p-3">{s.lead_time_days} days</td>
                <td className="p-3 font-semibold text-teal-600">{s.return_window_days}d before expiry</td>
                <td className="p-3 text-slate-500">{s.return_policy_notes}</td>
                <td className="p-3 font-mono">{s.active_units_in_stock} units</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card-panel overflow-x-auto">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold">Purchase Orders</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
            <tr><th className="p-3">PO #</th><th className="p-3">Medicine</th><th className="p-3">Supplier</th><th className="p-3">Branch</th><th className="p-3">Qty</th><th className="p-3">Status</th><th className="p-3 text-right">Receive</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {pos.map((po) => (
              <tr key={po.id}>
                <td className="p-3 font-mono font-semibold">{po.po_number}</td>
                <td className="p-3">{po.medicine_name}</td>
                <td className="p-3">{po.supplier_name}</td>
                <td className="p-3">{po.branch_name}</td>
                <td className="p-3 font-mono">{po.ordered_qty}</td>
                <td className="p-3 font-semibold">{po.status}</td>
                <td className="p-3 text-right">
                  {po.status === 'ORDERED' && (
                    <button onClick={() => handleReceivePo(po.id)} className="btn-primary py-1 px-2.5 text-xs">
                      <PackageCheck className="w-3.5 h-3.5" /> Receive into Batch
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {pos.length === 0 && <tr><td colSpan={7} className="p-6 text-center text-slate-400">No purchase orders created yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
