import React, { useEffect, useState } from 'react';
import { ShieldAlert, RefreshCw } from 'lucide-react';
import { apiRequest } from '../api';
import { useToast } from '../context/ToastContext';

const RISK_STYLE = {
  LOW: { badge: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300', bar: 'bg-emerald-500' },
  MODERATE: { badge: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300', bar: 'bg-amber-500' },
  HIGH: { badge: 'bg-orange-100 text-orange-800 dark:bg-orange-950 dark:text-orange-300', bar: 'bg-orange-500' },
  CRITICAL: { badge: 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300', bar: 'bg-rose-500' },
  EXPIRED: { badge: 'bg-rose-900 text-white', bar: 'bg-rose-700' },
};

export default function ExpiryRiskPage({ selectedBranch }) {
  const [data, setData] = useState(null);
  const [riskFilter, setRiskFilter] = useState('');
  const [lowMax, setLowMax] = useState(20);
  const [modMax, setModMax] = useState(50);
  const [highMax, setHighMax] = useState(80);
  const { addToast } = useToast();

  const loadRisk = async (recompute = false) => {
    try {
      const qs = `branch_id=${selectedBranch}&risk_level=${riskFilter}&low_max=${lowMax}&moderate_max=${modMax}&high_max=${highMax}${recompute ? '&recompute=true' : ''}`;
      const res = await apiRequest(`/ml/expiry-risk?${qs}`);
      setData(res);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadRisk(false);
  }, [selectedBranch, riskFilter]);

  const summary = data?.summary || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-teal-600" /> Predictive Expiry Risk Analysis
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            FEFO-allocated demand simulation across batches to predict unsold stock and financial loss before expiration.
          </p>
        </div>

        <button onClick={() => loadRisk(true)} className="btn-primary">
          <RefreshCw className="w-4 h-4" /> Recalculate Thresholds
        </button>
      </div>

      {/* Configurable Thresholds & Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-5 card-panel p-4 space-y-2">
          <div className="text-xs font-semibold uppercase text-slate-500">Configurable Risk Thresholds (%)</div>
          <div className="grid grid-cols-3 gap-2">
            <div><label className="text-[11px]">Low &le;</label><input type="number" className="input-field py-1" value={lowMax} onChange={(e) => setLowMax(e.target.value)} /></div>
            <div><label className="text-[11px]">Moderate &le;</label><input type="number" className="input-field py-1" value={modMax} onChange={(e) => setModMax(e.target.value)} /></div>
            <div><label className="text-[11px]">High &le;</label><input type="number" className="input-field py-1" value={highMax} onChange={(e) => setHighMax(e.target.value)} /></div>
          </div>
        </div>
        <div className="lg:col-span-7 grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="card-panel p-3.5"><div className="text-[11px] text-slate-500">Unsold Predicted</div><div className="text-lg font-bold text-orange-500">{summary.total_predicted_unsold_units || 0}</div></div>
          <div className="card-panel p-3.5"><div className="text-[11px] text-slate-500">Potential Loss</div><div className="text-lg font-bold text-rose-600">₹{Number(summary.total_potential_loss || 0).toLocaleString()}</div></div>
          <div className="card-panel p-3.5"><div className="text-[11px] text-slate-500">Critical + High</div><div className="text-lg font-bold text-rose-500">{(summary.critical_count || 0) + (summary.high_count || 0)}</div></div>
          <div className="card-panel p-3.5"><div className="text-[11px] text-slate-500">Filter Level</div>
            <select className="input-field py-1 mt-1 text-xs" value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)}>
              <option value="">All Levels</option>
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MODERATE">MODERATE</option>
              <option value="LOW">LOW</option>
              <option value="EXPIRED">EXPIRED</option>
            </select>
          </div>
        </div>
      </div>

      {/* Risk Table */}
      <div className="card-panel overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
            <tr>
              <th className="p-3">Medicine / Batch</th>
              <th className="p-3">Branch</th>
              <th className="p-3">Shelf Life</th>
              <th className="p-3">Avail Qty</th>
              <th className="p-3">FEFO Expected Sold</th>
              <th className="p-3">Pred. Unsold</th>
              <th className="p-3">Expiry Risk %</th>
              <th className="p-3 text-right">Potential Loss</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {(data?.risks || []).slice(0, 100).map((r) => {
              const st = RISK_STYLE[r.risk_level] || RISK_STYLE.LOW;
              return (
                <tr key={r.id}>
                  <td className="p-3">
                    <div className="font-semibold">{r.medicine_name}</div>
                    <div className="font-mono text-[11px] text-slate-500">{r.batch_number} &bull; Exp: {r.expiry_date}</div>
                  </td>
                  <td className="p-3">{r.branch_name}</td>
                  <td className="p-3 font-semibold">{r.days_remaining < 0 ? `${Math.abs(r.days_remaining)}d overdue` : `${r.days_remaining}d`}</td>
                  <td className="p-3 font-mono">{r.available_quantity}</td>
                  <td className="p-3 font-mono text-emerald-600">{r.expected_allocated_sales}</td>
                  <td className="p-3 font-mono font-bold text-rose-500">{r.predicted_unsold_qty}</td>
                  <td className="p-3 w-40">
                    <div className="flex items-center justify-between mb-1">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${st.badge}`}>{r.risk_level}</span>
                      <span className="font-mono font-bold">{r.expiry_risk_pct}%</span>
                    </div>
                    <div className="w-full h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                      <div className={`h-full ${st.bar}`} style={{ width: `${Math.min(100, r.expiry_risk_pct)}%` }} />
                    </div>
                  </td>
                  <td className="p-3 text-right font-mono font-bold text-rose-600">₹{Number(r.potential_financial_loss).toFixed(2)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
