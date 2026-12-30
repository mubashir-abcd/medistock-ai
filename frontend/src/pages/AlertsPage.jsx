import React, { useEffect, useState } from 'react';
import { BellRing, CheckCircle, Trash2 } from 'lucide-react';
import { apiRequest } from '../api';
import { useToast } from '../context/ToastContext';

const TIERS = ['EXPIRED', '7_DAYS', '15_DAYS', '30_DAYS', '60_DAYS', '90_DAYS'];

export default function AlertsPage({ selectedBranch, onAlertsUpdated }) {
  const [data, setData] = useState(null);
  const [tier, setTier] = useState('');
  const { addToast } = useToast();

  const loadAlerts = async () => {
    try {
      const res = await apiRequest(`/alerts?branch_id=${selectedBranch}&tier=${tier}`);
      setData(res);
      if (onAlertsUpdated) onAlertsUpdated(res.unacknowledged_count || 0);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadAlerts();
  }, [selectedBranch, tier]);

  const handleAck = async (id) => {
    try {
      await apiRequest(`/alerts/${id}/acknowledge`, { method: 'POST' });
      addToast('Alert acknowledged.', 'success');
      loadAlerts();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleDispose = async (batch) => {
    try {
      await apiRequest(`/batches/${batch.id}/adjust`, {
        method: 'POST',
        body: JSON.stringify({ tx_type: 'DISPOSAL', new_quantity: 0, reason: 'Expired quarantine disposal' }),
      });
      addToast(`Disposed expired batch ${batch.batch_number}.`, 'success');
      loadAlerts();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const counts = data?.tier_counts || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight flex items-center gap-2"><BellRing className="w-5 h-5 text-rose-500" /> Expiry Alerts &amp; Quarantine Center</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">Multi-tier expiry tracking (90d, 60d, 30d, 15d, 7d, Expired) with automatic quarantine.</p>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {TIERS.map((t) => (
          <button
            key={t}
            onClick={() => setTier(tier === t ? '' : t)}
            className={`card-panel p-3.5 text-left transition-all ${tier === t ? 'ring-2 ring-teal-500' : ''}`}
          >
            <div className="text-[11px] font-semibold text-slate-500">{t.replace('_', ' ')}</div>
            <div className={`text-xl font-bold mt-1 ${t === 'EXPIRED' || t === '7_DAYS' ? 'text-rose-600' : 'text-amber-500'}`}>
              {counts[t] || 0}
            </div>
          </button>
        ))}
      </div>

      <div className="card-panel overflow-x-auto">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold">Active Expiry Notifications</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
            <tr><th className="p-3">Tier</th><th className="p-3">Message</th><th className="p-3">Branch</th><th className="p-3">Supplier Return Window</th><th className="p-3 text-right">Status</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {(data?.alerts || []).map((a) => (
              <tr key={a.id}>
                <td className="p-3 font-bold">{a.alert_tier}</td>
                <td className="p-3">{a.message}</td>
                <td className="p-3">{a.branch_name}</td>
                <td className="p-3">{a.return_window_days}d before expiry</td>
                <td className="p-3 text-right">
                  {a.is_acknowledged ? (
                    <span className="text-emerald-600 font-semibold inline-flex items-center gap-1"><CheckCircle className="w-3.5 h-3.5" /> Acknowledged</span>
                  ) : (
                    <button onClick={() => handleAck(a.id)} className="btn-secondary py-1 px-2.5 text-xs">Acknowledge</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card-panel overflow-x-auto">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold text-rose-600">Quarantined &amp; Expired Batches (Blocked from Sale)</div>
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/70 uppercase text-slate-500">
            <tr><th className="p-3">Medicine</th><th className="p-3">Batch #</th><th className="p-3">Branch</th><th className="p-3">Expiry</th><th className="p-3">Qty</th><th className="p-3 text-right">Dispose</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {(data?.quarantined_batches || []).map((b) => (
              <tr key={b.id}>
                <td className="p-3 font-semibold">{b.medicine_name}</td>
                <td className="p-3 font-mono">{b.batch_number}</td>
                <td className="p-3">{b.branch_name}</td>
                <td className="p-3 text-rose-500 font-semibold">{b.expiry_date}</td>
                <td className="p-3 font-mono">{b.available_quantity} {b.unit}</td>
                <td className="p-3 text-right">
                  <button onClick={() => handleDispose(b)} className="btn-secondary py-1 px-2.5 text-xs text-rose-500"><Trash2 className="w-3.5 h-3.5" /> Dispose</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
