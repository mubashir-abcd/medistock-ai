import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer, LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
} from 'recharts';
import { Cpu, Award, FlaskConical } from 'lucide-react';
import { apiRequest } from '../api';
import { useToast } from '../context/ToastContext';

export default function ModelPerformancePage({ selectedBranch }) {
  const activeBranch = selectedBranch === 'all' ? '1' : selectedBranch;
  const [perf, setPerf] = useState(null);
  const [sim, setSim] = useState(null);
  const { addToast } = useToast();

  useEffect(() => {
    Promise.all([apiRequest('/ml/performance'), apiRequest(`/ml/simulation?branch_id=${activeBranch}&days=120`)])
      .then(([p, s]) => {
        setPerf(p);
        setSim(s);
      })
      .catch((err) => addToast(err.message, 'error'));
  }, [activeBranch]);

  if (!perf?.trained) {
    return (
      <div className="card-panel p-8 text-center text-sm text-slate-500">
        Models have not been trained yet. Click "Initialize Demo Data &amp; Train AI" on the Dashboard (Admin).
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight flex items-center gap-2"><Cpu className="w-5 h-5 text-teal-600" /> ML Model Performance &amp; Inventory Policy Simulation</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Genuine chronological validation metrics (no fabricated accuracy) &amp; deterministic FIFO vs FEFO vs Predictive replay.
        </p>
      </div>

      {/* Metadata Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
        <div className="card-panel p-4"><div className="text-slate-500">Dataset Size</div><div className="text-lg font-bold mt-1">{perf.dataset_rows?.toLocaleString()} rows</div><div className="text-slate-400">Train: {perf.train_rows} | Test: {perf.test_rows}</div></div>
        <div className="card-panel p-4"><div className="text-slate-500">Chronological Split</div><div className="font-semibold mt-1">Train: {perf.train_period}</div><div className="text-slate-400">Test: {perf.test_period}</div></div>
        <div className="card-panel p-4"><div className="text-slate-500">Selected Best Model</div><div className="text-sm font-bold text-teal-600 mt-1 flex items-center gap-1"><Award className="w-4 h-4" /> {perf.best_model_name}</div><div className="text-slate-400">Residual &sigma;: {perf.residual_std}</div></div>
        <div className="card-panel p-4"><div className="text-slate-500">Features ({perf.features?.length})</div><div className="text-[11px] text-slate-500 mt-1">{perf.features?.join(', ')}</div></div>
      </div>

      {/* Model Comparison Table */}
      <div className="card-panel overflow-x-auto">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold">Chronological Test Set Model Comparison</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
            <tr><th className="p-3">Model</th><th className="p-3">Parameters</th><th className="p-3">MAE</th><th className="p-3">RMSE</th><th className="p-3">R&sup2; Score</th><th className="p-3">Selection</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {perf.comparison.map((m) => (
              <tr key={m.model_key}>
                <td className="p-3 font-semibold">{m.model_name}</td>
                <td className="p-3 font-mono text-[11px] text-slate-500">{JSON.stringify(m.params)}</td>
                <td className="p-3 font-mono">{m.mae}</td>
                <td className="p-3 font-mono font-bold">{m.rmse}</td>
                <td className="p-3 font-mono">{m.r2}</td>
                <td className="p-3">
                  {m.model_key === perf.best_model_key && (
                    <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 font-bold text-[11px]">
                      Best Performing
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Actual vs Predicted & Feature Importance */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-panel p-5">
          <h3 className="text-sm font-semibold mb-4">Validation Set: Actual vs Random Forest vs Linear Regression</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={(perf.actual_vs_predicted || []).slice(-35)}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="actual" name="Actual" stroke="#0F766E" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="predicted_rf" name="Random Forest" stroke="#38BDF8" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="predicted_lr" name="Linear Reg" stroke="#F59E0B" strokeWidth={1.5} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-panel p-5">
          <h3 className="text-sm font-semibold mb-4">Random Forest Feature Importance</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={(perf.feature_importance || []).slice(0, 8)} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="feature" width={140} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="importance" fill="#0D9488" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Residuals */}
      <div className="card-panel p-5">
        <h3 className="text-sm font-semibold mb-4">Forecast Residuals (Actual &minus; Predicted on Holdout Test Dates)</h3>
        <div className="h-52">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={(perf.actual_vs_predicted || []).slice(-40)}>
              <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
              <XAxis dataKey="date" tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="residual" name="Residual Error" fill="#38BDF8" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Policy Simulation */}
      {sim && (
        <div className="card-panel p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold flex items-center gap-2"><FlaskConical className="w-4 h-4 text-teal-600" /> Fair Policy Simulation: FIFO vs FEFO vs FEFO + Predictive</h3>
              <p className="text-xs text-slate-500">{sim.note} Period: {sim.period} ({sim.medicines_simulated} top medicines)</p>
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
                <tr><th className="p-3">Inventory Policy</th><th className="p-3">Sold Units</th><th className="p-3">Expired Units</th><th className="p-3">Wastage %</th><th className="p-3">Stockout Events</th><th className="p-3">Financial Loss (₹)</th><th className="p-3">Recovered Value (₹)</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {sim.results.map((r) => (
                  <tr key={r.policy}>
                    <td className="p-3 font-semibold">{r.label}</td>
                    <td className="p-3 font-mono">{r.total_sold_units}</td>
                    <td className="p-3 font-mono text-rose-500 font-bold">{r.expired_units}</td>
                    <td className="p-3 font-mono">{r.wastage_pct}%</td>
                    <td className="p-3 font-mono">{r.stockout_events} ({r.stockout_units} u)</td>
                    <td className="p-3 font-mono font-bold text-rose-600">₹{Number(r.financial_loss).toLocaleString()}</td>
                    <td className="p-3 font-mono font-bold text-emerald-600">₹{Number(r.recovered_value).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
