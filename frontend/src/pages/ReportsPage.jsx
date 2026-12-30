import React, { useEffect, useState } from 'react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip } from 'recharts';
import { BarChart3, Download, FileText } from 'lucide-react';
import { apiRequest } from '../api';
import { useToast } from '../context/ToastContext';

export default function ReportsPage({ selectedBranch }) {
  const [data, setData] = useState(null);
  const { addToast } = useToast();

  useEffect(() => {
    apiRequest(`/reports/financial?branch_id=${selectedBranch}`)
      .then(setData)
      .catch((err) => addToast(err.message, 'error'));
  }, [selectedBranch]);

  const downloadFile = async (endpoint, filename) => {
    try {
      const blob = await apiRequest(endpoint, { responseType: 'blob' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const actual = data?.actual_outcomes || {};
  const pred = data?.predicted_outcomes || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2"><BarChart3 className="w-5 h-5 text-teal-600" /> Financial Analytics &amp; Reports</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">Clear separation between realized financial outcomes and model-predicted future exposure.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => downloadFile('/reports/export-csv', 'medistock_ai_report.csv')} className="btn-secondary">
            <Download className="w-4 h-4" /> Export CSV
          </button>
          <button onClick={() => downloadFile('/reports/export-pdf', 'medistock_ai_report.pdf')} className="btn-primary">
            <FileText className="w-4 h-4" /> Download PDF Report
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-panel p-5 space-y-3">
          <div className="text-xs font-bold uppercase text-emerald-600">Actual Realized Financial Metrics</div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60"><div className="text-xs text-slate-500">Inventory Cost Value</div><div className="font-bold font-mono text-lg">₹{Number(actual.total_inventory_cost_value || 0).toLocaleString()}</div></div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60"><div className="text-xs text-slate-500">Inventory Retail Value</div><div className="font-bold font-mono text-lg">₹{Number(actual.total_inventory_retail_value || 0).toLocaleString()}</div></div>
            <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40"><div className="text-xs text-rose-600">Actual Expired Loss</div><div className="font-bold font-mono text-lg text-rose-600">₹{Number(actual.actual_expired_stock_loss || 0).toLocaleString()}</div></div>
            <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/40"><div className="text-xs text-emerald-600">Completed Recovery</div><div className="font-bold font-mono text-lg text-emerald-600">₹{Number((actual.completed_returns_credit || 0) + (actual.completed_transfers_saved || 0)).toLocaleString()}</div></div>
          </div>
        </div>

        <div className="card-panel p-5 space-y-3">
          <div className="text-xs font-bold uppercase text-sky-600">Predicted / Hypothetical Exposure &amp; Savings</div>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-950/40"><div className="text-xs text-amber-600">Predicted Expiry Loss</div><div className="font-bold font-mono text-lg text-amber-600">₹{Number(pred.predicted_expiry_losses || 0).toLocaleString()}</div></div>
            <div className="p-3 rounded-lg bg-sky-50 dark:bg-sky-950/40"><div className="text-xs text-sky-600">Potential Recoverable</div><div className="font-bold font-mono text-lg text-sky-600">₹{Number(pred.total_potential_recoverable_value || 0).toLocaleString()}</div></div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60"><div className="text-xs text-slate-500">Supplier Return Potential</div><div className="font-bold font-mono">₹{Number(pred.potential_supplier_return_value || 0).toLocaleString()}</div></div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60"><div className="text-xs text-slate-500">Redistribution Potential</div><div className="font-bold font-mono">₹{Number(pred.potential_redistribution_value || 0).toLocaleString()}</div></div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-panel p-5">
          <h3 className="text-sm font-semibold mb-4">Top Medicines by Gross Profit (₹)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={(data?.medicine_profitability || []).slice(0, 8)}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="medicine_name" tick={{ fontSize: 10 }} angle={-15} textAnchor="end" height={50} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="gross_profit" name="Gross Profit (₹)" fill="#0D9488" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-panel overflow-x-auto">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold">High-Risk Medicine Categories</div>
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
              <tr><th className="p-3">Category</th><th className="p-3">Batches at Risk</th><th className="p-3">Pred. Unsold</th><th className="p-3 text-right">Potential Loss (₹)</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {(data?.high_risk_categories || []).map((c) => (
                <tr key={c.category}>
                  <td className="p-3 font-semibold">{c.category}</td>
                  <td className="p-3">{c.batches_at_risk}</td>
                  <td className="p-3 font-mono">{c.predicted_unsold_units}</td>
                  <td className="p-3 text-right font-mono font-bold text-rose-500">₹{Number(c.potential_loss).toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
