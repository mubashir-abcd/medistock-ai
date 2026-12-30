import React, { useEffect, useState } from 'react';
import { Sparkles, Check, X, RefreshCw } from 'lucide-react';
import { apiRequest } from '../api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const PRIO_BADGE = {
  CRITICAL: 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300',
  HIGH: 'bg-orange-100 text-orange-800 dark:bg-orange-950 dark:text-orange-300',
  MEDIUM: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300',
  LOW: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
};

export default function RecommendationsPage({ selectedBranch }) {
  const [recs, setRecs] = useState([]);
  const [typeFilter, setTypeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const { user } = useAuth();
  const { addToast } = useToast();

  const loadRecs = async () => {
    try {
      const res = await apiRequest(`/recommendations?branch_id=${selectedBranch}&action_type=${typeFilter}&status=${statusFilter}`);
      setRecs(res.recommendations || []);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadRecs();
  }, [selectedBranch, typeFilter, statusFilter]);

  const handleDecision = async (id, decision) => {
    try {
      await apiRequest(`/recommendations/${id}/decision`, {
        method: 'POST',
        body: JSON.stringify({ decision }),
      });
      addToast(`Recommendation ${decision.toLowerCase()}.`, 'success');
      loadRecs();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleRefresh = async () => {
    try {
      const res = await apiRequest('/recommendations/refresh', { method: 'POST' });
      addToast(`Regenerated ${res.generated} recommendations.`, 'success');
      loadRecs();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-teal-600" /> Explainable Smart Recommendations
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Preventive interventions generated from ML demand &amp; expiry risk. All actions require authorized Admin approval.
          </p>
        </div>
        {user?.role === 'admin' && (
          <button onClick={handleRefresh} className="btn-primary">
            <RefreshCw className="w-4 h-4" /> Regenerate Recommendations
          </button>
        )}
      </div>

      <div className="card-panel p-4 flex flex-wrap gap-3">
        <select className="input-field w-56 py-1.5" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="">All Recommendation Types</option>
          <option value="STOCK_REDISTRIBUTION">Stock Redistribution</option>
          <option value="SUPPLIER_RETURN">Supplier Return</option>
          <option value="SMART_RESTOCKING">Smart Restocking</option>
          <option value="PURCHASE_REDUCTION">Purchase Reduction</option>
          <option value="QUARANTINE">Quarantine</option>
        </select>
        <select className="input-field w-44 py-1.5" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Statuses</option>
          <option value="PENDING">PENDING</option>
          <option value="APPROVED">APPROVED</option>
          <option value="REJECTED">REJECTED</option>
        </select>
      </div>

      <div className="space-y-3">
        {recs.map((r) => (
          <div key={r.id} className="card-panel p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
            <div className="space-y-1.5 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${PRIO_BADGE[r.priority]}`}>{r.priority}</span>
                <span className="px-2 py-0.5 rounded bg-teal-50 dark:bg-teal-950 text-teal-700 dark:text-teal-300 text-[11px] font-semibold">
                  {r.action_type.replace('_', ' ')}
                </span>
                <span className="font-bold text-sm">{r.medicine_name}</span>
                {r.batch_number && <span className="font-mono text-xs text-slate-500">Batch: {r.batch_number}</span>}
                <span className="text-xs text-slate-500">&bull; {r.branch_name}{r.target_branch_name ? ` → ${r.target_branch_name}` : ''}</span>
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300">{r.reason}</p>
              <div className="flex flex-wrap gap-4 text-[11px] text-slate-500">
                <span>Recommended Qty: <strong>{r.recommended_qty}</strong></span>
                <span>Recoverable Value: <strong className="text-emerald-600">₹{Number(r.estimated_recoverable_value).toFixed(2)}</strong></span>
                <span>Deadline: <strong>{r.suggested_deadline}</strong></span>
                <span>Status: <strong>{r.status}</strong></span>
              </div>
            </div>

            {user?.role === 'admin' && r.status === 'PENDING' && (
              <div className="flex items-center gap-2 shrink-0">
                <button onClick={() => handleDecision(r.id, 'APPROVED')} className="btn-primary py-1.5 px-3 text-xs">
                  <Check className="w-3.5 h-3.5" /> Approve
                </button>
                <button onClick={() => handleDecision(r.id, 'REJECTED')} className="btn-secondary py-1.5 px-3 text-xs text-rose-500">
                  <X className="w-3.5 h-3.5" /> Reject
                </button>
              </div>
            )}
          </div>
        ))}
        {recs.length === 0 && <div className="card-panel p-8 text-center text-sm text-slate-400">No recommendations match current filter.</div>}
      </div>
    </div>
  );
}
