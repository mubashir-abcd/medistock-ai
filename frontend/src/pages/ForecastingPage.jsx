import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer, ComposedChart, Line, Area, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
} from 'recharts';
import { TrendingUp, Calendar } from 'lucide-react';
import { apiRequest } from '../api';
import { useToast } from '../context/ToastContext';

export default function ForecastingPage({ selectedBranch }) {
  const activeBranch = selectedBranch === 'all' ? '1' : selectedBranch;
  const [horizon, setHorizon] = useState(30);
  const [selectedMedId, setSelectedMedId] = useState('');
  const [data, setData] = useState(null);
  const { addToast } = useToast();

  const loadForecasts = async (medIdOverride = selectedMedId, hOverride = horizon) => {
    try {
      const qs = `branch_id=${activeBranch}&horizon=${hOverride}${medIdOverride ? `&medicine_id=${medIdOverride}` : ''}`;
      const res = await apiRequest(`/ml/forecasts?${qs}`);
      setData(res);
      if (!medIdOverride && res.selected_detail?.medicine_id) {
        setSelectedMedId(String(res.selected_detail.medicine_id));
      }
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadForecasts(selectedMedId, horizon);
  }, [activeBranch, horizon]);

  const detail = data?.selected_detail;
  const chartSeries = [];
  if (detail) {
    (detail.historical_series || []).slice(-30).forEach((h) => {
      chartSeries.push({ date: h.date, actual: h.actual_qty, predicted: null, range: null });
    });
    (detail.daily_forecast || []).forEach((f) => {
      chartSeries.push({
        date: f.date,
        actual: null,
        predicted: f.predicted_qty,
        lower: f.lower_bound ?? 0,
        upper: f.upper_bound ?? f.predicted_qty,
      });
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">AI Demand Forecasting</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Causal recursive multi-step demand forecasts using Scikit-learn models without future data leakage.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {[7, 30, 60, 90].map((h) => (
            <button
              key={h}
              onClick={() => setHorizon(h)}
              className={horizon === h ? 'btn-primary py-1.5' : 'btn-secondary py-1.5'}
            >
              {h} Days
            </button>
          ))}
        </div>
      </div>

      {detail && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="card-panel p-4">
              <div className="text-xs text-slate-500">Selected Medicine</div>
              <select
                className="input-field mt-1 font-semibold"
                value={selectedMedId}
                onChange={(e) => {
                  setSelectedMedId(e.target.value);
                  loadForecasts(e.target.value, horizon);
                }}
              >
                {(data?.forecasts || []).map((f) => (
                  <option key={f.medicine_id} value={f.medicine_id}>{f.medicine_name}</option>
                ))}
              </select>
            </div>
            <div className="card-panel p-4">
              <div className="text-xs text-slate-500">Predicted {horizon}-Day Demand</div>
              <div className="text-2xl font-bold text-teal-600 mt-1">{detail.predicted_total_qty} units</div>
              <div className="text-xs text-slate-400 mt-0.5 flex items-center gap-1">
                <Calendar className="w-3.5 h-3.5" /> {detail.forecast_start_date} to {detail.forecast_end_date}
              </div>
            </div>
            <div className="card-panel p-4">
              <div className="text-xs text-slate-500">Daily Avg &amp; Uncertainty</div>
              <div className="text-2xl font-bold mt-1">{detail.daily_avg_qty} / day</div>
              <div className="text-xs text-slate-400 mt-0.5">&plusmn; {detail.uncertainty_std} std dev</div>
            </div>
            <div className="card-panel p-4">
              <div className="text-xs text-slate-500">Active Forecasting Method</div>
              <div className="text-sm font-bold mt-1">{detail.model_name}</div>
              <div className="text-xs text-slate-400 mt-0.5">
                {detail.is_baseline ? 'Baseline Fallback (Limited History)' : `${detail.data_points_used} days causal history`}
              </div>
            </div>
          </div>

          <div className="card-panel p-5">
            <h3 className="text-sm font-semibold mb-4 flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-teal-600" />
              Historical Demand (Last 30d) vs Recursive {horizon}-Day Forecast ({detail.medicine_name})
            </h3>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartSeries}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Area type="monotone" dataKey="upper" name="Upper Uncertainty" stroke="none" fill="#38BDF8" fillOpacity={0.15} />
                  <Line type="monotone" dataKey="actual" name="Historical Sales" stroke="#0F766E" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="predicted" name="Recursive Forecast" stroke="#38BDF8" strokeWidth={2.5} dot={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}

      <div className="card-panel overflow-x-auto">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold">
          All Medicines {horizon}-Day Demand Ranking (Click any row to inspect)
        </div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
            <tr><th className="p-3">Medicine</th><th className="p-3">Category</th><th className="p-3">Predicted {horizon}d</th><th className="p-3">Daily Avg</th><th className="p-3">Uncertainty</th><th className="p-3">Model</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {(data?.forecasts || []).map((f) => (
              <tr
                key={f.id}
                onClick={() => {
                  setSelectedMedId(String(f.medicine_id));
                  loadForecasts(String(f.medicine_id), horizon);
                }}
                className="cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/40"
              >
                <td className="p-3 font-semibold">{f.medicine_name}</td>
                <td className="p-3 text-slate-500">{f.category}</td>
                <td className="p-3 font-mono font-bold text-teal-600">{f.predicted_total_qty}</td>
                <td className="p-3 font-mono">{f.daily_avg_qty}/day</td>
                <td className="p-3 font-mono">&plusmn;{f.uncertainty_std}</td>
                <td className="p-3">{f.is_baseline ? 'Baseline' : f.model_name}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
