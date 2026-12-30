import React, { useEffect, useState } from 'react';
import { ArrowLeftRight, Check, X, RotateCcw } from 'lucide-react';
import { apiRequest } from '../api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export default function RedistributionPage({ branches }) {
  const [transfers, setTransfers] = useState([]);
  const [returns, setReturns] = useState([]);
  const [batches, setBatches] = useState([]);
  const [form, setForm] = useState({ source_batch_id: '', dest_branch_id: 3, quantity: 10, transfer_days: 2, notes: '' });
  const { user } = useAuth();
  const { addToast } = useToast();

  const loadData = async () => {
    try {
      const [tRes, rRes, bRes] = await Promise.all([
        apiRequest('/transfers'),
        apiRequest('/supplier-returns'),
        apiRequest('/batches?branch_id=all'),
      ]);
      setTransfers(tRes.transfers || []);
      setReturns(rRes.supplier_returns || []);
      const eligible = (bRes.batches || []).filter((b) => b.available_quantity > 5 && b.days_remaining > 5 && !b.is_quarantined);
      setBatches(eligible);
      if (eligible.length && !form.source_batch_id) {
        setForm((p) => ({ ...p, source_batch_id: String(eligible[0].id) }));
      }
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRequestTransfer = async (e) => {
    e.preventDefault();
    try {
      await apiRequest('/transfers', { method: 'POST', body: JSON.stringify(form) });
      addToast('Stock redistribution request created.', 'success');
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleTransferDecision = async (id, decision) => {
    try {
      await apiRequest(`/transfers/${id}/decision`, { method: 'POST', body: JSON.stringify({ decision }) });
      addToast(`Transfer ${decision.toLowerCase()}.`, 'success');
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleReturnDecision = async (id, decision) => {
    try {
      await apiRequest(`/supplier-returns/${id}/decision`, { method: 'POST', body: JSON.stringify({ decision }) });
      addToast(`Supplier return ${decision.toLowerCase()}.`, 'success');
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
          <ArrowLeftRight className="w-5 h-5 text-teal-600" /> Multi-Branch Stock Redistribution &amp; Supplier Returns
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Move excess near-expiry inventory to higher-demand branches or authorize supplier returns before expiry deadlines.
        </p>
      </div>

      {/* Create Transfer Form */}
      <form onSubmit={handleRequestTransfer} className="card-panel p-4 grid grid-cols-1 sm:grid-cols-5 gap-3 items-end">
        <div className="sm:col-span-2">
          <label className="text-xs font-semibold">Source Batch</label>
          <select className="input-field" value={form.source_batch_id} onChange={(e) => setForm({ ...form, source_batch_id: e.target.value })}>
            {batches.map((b) => (
              <option key={b.id} value={b.id}>
                {b.medicine_name} ({b.batch_number}) - {b.branch_code} [{b.available_quantity} qty, {b.days_remaining}d left]
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="text-xs font-semibold">Destination Branch</label>
          <select className="input-field" value={form.dest_branch_id} onChange={(e) => setForm({ ...form, dest_branch_id: Number(e.target.value) })}>
            {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
        </div>
        <div>
          <label className="text-xs font-semibold">Quantity</label>
          <input type="number" min={1} className="input-field" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: Number(e.target.value) })} required />
        </div>
        <button type="submit" className="btn-primary">Request Transfer</button>
      </form>

      {/* Transfers Table */}
      <div className="card-panel overflow-x-auto">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold">Inter-Branch Transfers</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
            <tr><th className="p-3">Transfer #</th><th className="p-3">Medicine / Batch</th><th className="p-3">Route</th><th className="p-3">Qty</th><th className="p-3">Shelf Life</th><th className="p-3">Wastage Avoided</th><th className="p-3">Status</th><th className="p-3 text-right">Action</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {transfers.map((t) => (
              <tr key={t.id}>
                <td className="p-3 font-mono font-semibold">{t.transfer_no}</td>
                <td className="p-3"><strong>{t.medicine_name}</strong> ({t.batch_number})</td>
                <td className="p-3">{t.source_branch_name} &rarr; {t.dest_branch_name}</td>
                <td className="p-3 font-mono font-bold">{t.quantity}</td>
                <td className="p-3">{t.days_remaining}d ({t.transfer_days}d transit)</td>
                <td className="p-3 font-mono text-emerald-600">₹{Number(t.estimated_wastage_avoided).toFixed(2)}</td>
                <td className="p-3 font-semibold">{t.status}</td>
                <td className="p-3 text-right">
                  {user?.role === 'admin' && t.status === 'PENDING' && (
                    <div className="inline-flex gap-1.5">
                      <button onClick={() => handleTransferDecision(t.id, 'APPROVED')} className="btn-primary py-1 px-2 text-xs"><Check className="w-3.5 h-3.5" /></button>
                      <button onClick={() => handleTransferDecision(t.id, 'REJECTED')} className="btn-secondary py-1 px-2 text-xs text-rose-500"><X className="w-3.5 h-3.5" /></button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
            {transfers.length === 0 && <tr><td colSpan={8} className="p-6 text-center text-slate-400">No inter-branch transfers yet. Approve a recommendation or request one above.</td></tr>}
          </tbody>
        </table>
      </div>

      {/* Supplier Returns Table */}
      <div className="card-panel overflow-x-auto">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold flex items-center gap-2">
          <RotateCcw className="w-4 h-4 text-teal-600" /> Supplier Return Authorizations
        </div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
            <tr><th className="p-3">Return #</th><th className="p-3">Medicine / Batch</th><th className="p-3">Supplier</th><th className="p-3">Qty</th><th className="p-3">Est. Credit</th><th className="p-3">Deadline</th><th className="p-3">Status</th><th className="p-3 text-right">Action</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {returns.map((r) => (
              <tr key={r.id}>
                <td className="p-3 font-mono font-semibold">{r.return_no}</td>
                <td className="p-3"><strong>{r.medicine_name}</strong> ({r.batch_number})</td>
                <td className="p-3">{r.supplier_name}</td>
                <td className="p-3 font-mono">{r.quantity}</td>
                <td className="p-3 font-mono text-emerald-600">₹{Number(r.estimated_credit).toFixed(2)}</td>
                <td className="p-3">{r.deadline_date}</td>
                <td className="p-3 font-semibold">{r.status}</td>
                <td className="p-3 text-right">
                  {user?.role === 'admin' && r.status === 'PENDING' && (
                    <div className="inline-flex gap-1.5">
                      <button onClick={() => handleReturnDecision(r.id, 'APPROVED')} className="btn-primary py-1 px-2 text-xs"><Check className="w-3.5 h-3.5" /></button>
                      <button onClick={() => handleReturnDecision(r.id, 'REJECTED')} className="btn-secondary py-1 px-2 text-xs text-rose-500"><X className="w-3.5 h-3.5" /></button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
            {returns.length === 0 && <tr><td colSpan={8} className="p-6 text-center text-slate-400">No supplier return requests yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
