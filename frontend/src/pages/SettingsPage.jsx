import React, { useEffect, useState } from 'react';
import { Settings, Users, Shield, Database, Upload } from 'lucide-react';
import { apiRequest } from '../api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export default function SettingsPage({ branches }) {
  const [sysInfo, setSysInfo] = useState(null);
  const [users, setUsers] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [userForm, setUserForm] = useState({ username: '', password: '', full_name: '', role: 'pharmacist', branch_id: 1 });
  const { user } = useAuth();
  const { addToast } = useToast();

  const loadData = async () => {
    try {
      const info = await apiRequest('/settings/system-info');
      setSysInfo(info);
      if (user?.role === 'admin') {
        const [uRes, aRes] = await Promise.all([apiRequest('/users'), apiRequest('/audit-logs?limit=50')]);
        setUsers(uRes.users || []);
        setAuditLogs(aRes.audit_logs || []);
      }
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadData();
  }, [user]);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    try {
      await apiRequest('/users', { method: 'POST', body: JSON.stringify(userForm) });
      addToast('User created.', 'success');
      setUserForm({ username: '', password: '', full_name: '', role: 'pharmacist', branch_id: 1 });
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleSalesImport = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await apiRequest('/ml/import-sales-csv', { method: 'POST', body: fd });
      addToast(`Imported ${res.imported} historical sales records (${res.skipped} skipped).`, 'success');
    } catch (err) {
      addToast(err.message, 'error');
    }
    e.target.value = '';
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight flex items-center gap-2"><Settings className="w-5 h-5 text-teal-600" /> Settings, Users, Audit &amp; Architecture</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">System configuration, user management, MySQL migration readiness, and predictive optimization overview.</p>
      </div>

      {/* Traditional vs Predictive Comparison */}
      <div className="card-panel p-5 space-y-2">
        <h3 className="text-sm font-bold">Traditional Inventory Management vs MediStock AI Predictive Optimization</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
            <div className="font-bold mb-1">Traditional Pharmacy Systems</div>
            <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300">
              <li>Reactive reminders triggered only after a fixed number of days before expiry.</li>
              <li>Static reorder points ignoring seasonality and branch-specific demand shifts.</li>
              <li>Manual data entry prone to batch/date errors and unrecognized expired shelf stock.</li>
            </ul>
          </div>
          <div className="p-3 rounded-lg bg-teal-50/70 dark:bg-teal-950/40 border border-teal-200 dark:border-teal-800">
            <div className="font-bold text-teal-700 dark:text-teal-300 mb-1">MediStock AI Predictive Optimization</div>
            <ul className="list-disc pl-4 space-y-1 text-slate-700 dark:text-slate-200">
              <li>Predicts future medicine demand (7/30/60/90d) via Random Forest &amp; Linear Regression.</li>
              <li>Simulates multi-batch FEFO burn-down to estimate unsold units &amp; financial loss before expiry.</li>
              <li>Proactively recommends supplier returns, branch redistribution, and smart restocking.</li>
            </ul>
          </div>
        </div>
      </div>

      {user?.role === 'admin' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="card-panel p-5 space-y-4">
            <h3 className="text-sm font-bold flex items-center gap-2"><Users className="w-4 h-4 text-teal-600" /> User Management (Admin)</h3>
            <form onSubmit={handleCreateUser} className="grid grid-cols-2 gap-2">
              <input className="input-field" placeholder="Username" required value={userForm.username} onChange={(e) => setUserForm({ ...userForm, username: e.target.value })} />
              <input type="password" className="input-field" placeholder="Password (6+ chars)" required value={userForm.password} onChange={(e) => setUserForm({ ...userForm, password: e.target.value })} />
              <input className="input-field" placeholder="Full Name" required value={userForm.full_name} onChange={(e) => setUserForm({ ...userForm, full_name: e.target.value })} />
              <select className="input-field" value={userForm.role} onChange={(e) => setUserForm({ ...userForm, role: e.target.value })}>
                <option value="pharmacist">Pharmacist</option>
                <option value="admin">Admin</option>
              </select>
              <button type="submit" className="btn-primary col-span-2">Create User</button>
            </form>
            <div className="space-y-2 text-xs">
              {users.map((u) => (
                <div key={u.id} className="flex items-center justify-between p-2 rounded border border-slate-200 dark:border-slate-800">
                  <div><strong>{u.full_name}</strong> ({u.username}) &bull; <span className="uppercase text-teal-600">{u.role}</span></div>
                  <button
                    onClick={async () => { await apiRequest(`/users/${u.id}/toggle`, { method: 'PATCH' }); loadData(); }}
                    className="btn-secondary py-1 px-2 text-[11px]"
                  >
                    {u.is_active ? 'Active' : 'Disabled'}
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="card-panel p-5 space-y-4">
            <h3 className="text-sm font-bold flex items-center gap-2"><Shield className="w-4 h-4 text-teal-600" /> Audit Logs &amp; Custom Dataset Import</h3>
            <label className="btn-secondary cursor-pointer w-fit">
              <Upload className="w-4 h-4" /> Import Custom Historical Sales CSV
              <input type="file" accept=".csv" className="hidden" onChange={handleSalesImport} />
            </label>
            <div className="max-h-64 overflow-y-auto space-y-1.5 text-xs">
              {auditLogs.map((l) => (
                <div key={l.id} className="p-2 rounded bg-slate-50 dark:bg-slate-800/50">
                  <span className="font-mono font-semibold text-teal-600">{l.action}</span> by <strong>{l.username}</strong> — {l.details}
                  <div className="text-[10px] text-slate-400">{l.created_at}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {sysInfo && (
        <div className="card-panel p-5 space-y-3 text-xs">
          <h3 className="text-sm font-bold flex items-center gap-2"><Database className="w-4 h-4 text-teal-600" /> Database &amp; Future MySQL Migration</h3>
          <div><strong>Active Engine:</strong> {sysInfo.system.active_db_engine} ({sysInfo.system.tables_count} Normalized Tables)</div>
          <div><strong>MySQL Migration Target:</strong> {sysInfo.mysql_migration.target_host}:{sysInfo.mysql_migration.target_port}/{sysInfo.mysql_migration.target_db}</div>
          <p className="text-slate-500">{sysInfo.mysql_migration.notes}</p>
        </div>
      )}
    </div>
  );
}
