import React, { useEffect, useState } from 'react';
import {
  ResponsiveContainer, BarChart, Bar, LineChart, Line, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, AreaChart, Area,
} from 'recharts';
import {
  Pill, Boxes, IndianRupee, AlertTriangle, XCircle, TrendingDown,
  ShieldCheck, Sparkles, RefreshCw, Info,
} from 'lucide-react';
import { apiRequest } from '../api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const RISK_COLORS = {
  LOW: '#22C55E',
  MODERATE: '#F59E0B',
  HIGH: '#F97316',
  CRITICAL: '#EF4444',
  EXPIRED: '#991B1B',
};

export default function DashboardPage({ selectedBranch }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [bootstrapping, setBootstrapping] = useState(false);
  const { user } = useAuth();
  const { addToast } = useToast();

  const loadDashboard = async () => {
    setLoading(true);
    try {
      const res = await apiRequest(`/dashboard?branch_id=${selectedBranch}`);
      setData(res);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, [selectedBranch]);

  const handleBootstrap = async () => {
    setBootstrapping(true);
    try {
      const res = await apiRequest('/ml/bootstrap-ai', {
        method: 'POST',
        body: JSON.stringify({ force_reseed: false }),
      });
      addToast(`AI Pipeline ready! Best model: ${res.training_metrics.best_model_name}`, 'success');
      await loadDashboard();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setBootstrapping(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="flex items-center justify-center h-64 text-sm text-slate-500">
        Loading MediStock AI Intelligence Dashboard...
      </div>
    );
  }

  const kpis = data?.kpis || {};
  const charts = data?.charts || {};

  const kpiCards = [
    { label: 'Total Medicines', val: kpis.total_medicines ?? 0, sub: 'Active catalog items', icon: Pill, tone: 'text-teal-600 bg-teal-50 dark:bg-teal-950/50' },
    { label: 'Available Stock', val: (kpis.total_available_stock ?? 0).toLocaleString(), sub: 'Usable non-expired units', icon: Boxes, tone: 'text-sky-600 bg-sky-50 dark:bg-sky-950/50' },
    { label: 'Inventory Value', val: `₹${Number(kpis.total_inventory_value || 0).toLocaleString()}`, sub: 'At purchase cost', icon: IndianRupee, tone: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/50' },
    { label: 'Near-Expiry Batches', val: kpis.near_expiry_medicines ?? 0, sub: 'Expiring within 30 days', icon: AlertTriangle, tone: 'text-amber-600 bg-amber-50 dark:bg-amber-950/50' },
    { label: 'Expired Batches', val: kpis.expired_medicines ?? 0, sub: `Actual loss ₹${Number(kpis.actual_expired_loss || 0).toLocaleString()}`, icon: XCircle, tone: 'text-rose-600 bg-rose-50 dark:bg-rose-950/50' },
    { label: 'Predicted Wastage', val: `${Number(kpis.predicted_stock_wastage || 0).toLocaleString()} units`, sub: 'ML FEFO forecast unsold', icon: TrendingDown, tone: 'text-orange-600 bg-orange-50 dark:bg-orange-950/50' },
    { label: 'Est. Financial Loss', val: `₹${Number(kpis.estimated_financial_loss || 0).toLocaleString()}`, sub: 'Predicted expiry exposure', icon: IndianRupee, tone: 'text-rose-600 bg-rose-50 dark:bg-rose-950/50' },
    { label: 'Recoverable Value', val: `₹${Number(kpis.potential_recoverable_value || 0).toLocaleString()}`, sub: 'Via returns & transfers', icon: ShieldCheck, tone: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/50' },
    { label: 'Low-Stock Medicines', val: kpis.low_stock_medicines ?? 0, sub: 'Below reorder threshold', icon: AlertTriangle, tone: 'text-amber-600 bg-amber-50 dark:bg-amber-950/50' },
    { label: 'High-Risk Batches', val: kpis.high_risk_batches ?? 0, sub: 'Expiry risk > 50%', icon: Sparkles, tone: 'text-rose-600 bg-rose-50 dark:bg-rose-950/50' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Predictive Pharmacy Intelligence Dashboard</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Real-time inventory telemetry, ML demand forecasting, and predictive expiry risk analytics.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={loadDashboard} className="btn-secondary">
            <RefreshCw className="w-4 h-4" /> Refresh
          </button>
          {user?.role === 'admin' && (
            <button onClick={handleBootstrap} disabled={bootstrapping} className="btn-primary">
              <Sparkles className="w-4 h-4" />
              {bootstrapping ? 'Running AI Pipeline...' : (data?.model_trained ? 'Retrain & Refresh AI' : 'Initialize Demo Data & Train AI')}
            </button>
          )}
        </div>
      </div>

      {data?.dataset_notice && (
        <div className="flex items-center gap-2.5 px-4 py-2.5 rounded-xl border border-sky-200 dark:border-sky-900 bg-sky-50/70 dark:bg-sky-950/40 text-xs text-sky-900 dark:text-sky-200">
          <Info className="w-4 h-4 shrink-0 text-sky-600" />
          <span>{data.dataset_notice}</span>
        </div>
      )}

      {/* 10 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {kpiCards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="card-panel p-4 flex items-start justify-between gap-3">
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  {c.label}
                </div>
                <div className="text-xl font-bold mt-1">{c.val}</div>
                <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">{c.sub}</div>
              </div>
              <div className={`p-2.5 rounded-lg shrink-0 ${c.tone}`}>
                <Icon className="w-4 h-4" />
              </div>
            </div>
          );
        })}
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 1. Monthly Sales */}
        <div className="card-panel p-5">
          <h3 className="text-sm font-semibold mb-4">Monthly Medicine Sales Revenue &amp; Units</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts.monthly_sales || []}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Area type="monotone" dataKey="revenue" name="Revenue (₹)" stroke="#0D9488" fill="#0D9488" fillOpacity={0.2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 2. Actual vs Predicted Demand */}
        <div className="card-panel p-5">
          <h3 className="text-sm font-semibold mb-4">Actual vs Predicted Demand (Chronological Validation Set)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={charts.actual_vs_predicted || []}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="actual" name="Actual Sales" stroke="#0F766E" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="predicted_best" name="ML Predicted" stroke="#38BDF8" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 3. Expiry Risk Distribution */}
        <div className="card-panel p-5">
          <h3 className="text-sm font-semibold mb-4">Batch Expiry Risk Distribution</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={charts.expiry_risk_distribution || []}
                  dataKey="count"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={55}
                  outerRadius={88}
                  paddingAngle={2}
                >
                  {(charts.expiry_risk_distribution || []).map((entry) => (
                    <Cell key={entry.name} fill={RISK_COLORS[entry.name] || '#64748B'} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 4. Inventory by Category */}
        <div className="card-panel p-5">
          <h3 className="text-sm font-semibold mb-4">Usable Inventory Units by Category</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={(charts.inventory_by_category || []).slice(0, 10)}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="category" tick={{ fontSize: 10 }} angle={-15} textAnchor="end" height={50} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="units" name="Usable Units" fill="#0D9488" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 5. Monthly Financial Losses */}
        <div className="card-panel p-5">
          <h3 className="text-sm font-semibold mb-4">Monthly Expiry Financial Exposure (Actual vs Predicted)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.monthly_financial_losses || []}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="actual_loss" name="Actual Expired Loss (₹)" fill="#EF4444" radius={[4, 4, 0, 0]} />
                <Bar dataKey="predicted_loss" name="Predicted Future Loss (₹)" fill="#F59E0B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 6. Stock Movement Trends */}
        <div className="card-panel p-5">
          <h3 className="text-sm font-semibold mb-4">Recent Stock Movement Trends (Inflow vs Outflow)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts.stock_movement_trends || []}>
                <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                <XAxis dataKey="day" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="stock_in" name="Stock In" fill="#22C55E" radius={[4, 4, 0, 0]} />
                <Bar dataKey="stock_out" name="Stock Out" fill="#38BDF8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
