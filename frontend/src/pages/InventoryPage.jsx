import React, { useEffect, useState } from 'react';
import { Plus, Search, Download, Upload, Edit2, Trash2, Sliders, History, Boxes } from 'lucide-react';
import { apiRequest } from '../api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const STATUS_BADGE = {
  ACTIVE: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300',
  LOW_STOCK: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300',
  NEAR_EXPIRY: 'bg-orange-100 text-orange-800 dark:bg-orange-950 dark:text-orange-300',
  EXPIRED: 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300',
  QUARANTINED: 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300',
  DEPLETED: 'bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400',
};

export default function InventoryPage({ selectedBranch, branches }) {
  const [tab, setTab] = useState('batches');
  const [medicines, setMedicines] = useState([]);
  const [categories, setCategories] = useState([]);
  const [batches, setBatches] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [q, setQ] = useState('');
  const [catFilter, setCatFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [sortBy, setSortBy] = useState('name');

  const [medModal, setMedModal] = useState(null);
  const [batchModal, setBatchModal] = useState(false);
  const [adjustModal, setAdjustModal] = useState(null);

  const [medForm, setMedForm] = useState({ name: '', generic_name: '', category: 'Analgesics', manufacturer: '', dosage_form: 'Tablets', unit: 'Tablets', storage_requirements: 'Room Temp (15-25C)', reorder_level: 30, barcode: '' });
  const [batchForm, setBatchForm] = useState({ medicine_id: '', branch_id: 1, supplier_id: '', batch_number: '', manufacturing_date: '', expiry_date: '', available_quantity: 50, purchase_price: 10, selling_price: 16 });
  const [adjForm, setAdjForm] = useState({ new_quantity: 0, tx_type: 'ADJUSTMENT', reason: '' });

  const { user } = useAuth();
  const { addToast } = useToast();

  const loadData = async () => {
    try {
      const [mRes, bRes, sRes, tRes] = await Promise.all([
        apiRequest(`/medicines?branch_id=${selectedBranch}&q=${encodeURIComponent(q)}&category=${encodeURIComponent(catFilter)}&sort_by=${sortBy}`),
        apiRequest(`/batches?branch_id=${selectedBranch}&status=${encodeURIComponent(statusFilter)}&q=${encodeURIComponent(q)}`),
        apiRequest('/suppliers'),
        apiRequest(`/inventory/transactions?branch_id=${selectedBranch}&limit=100`),
      ]);
      setMedicines(mRes.medicines || []);
      setCategories(mRes.categories || []);
      setBatches(bRes.batches || []);
      setSuppliers(sRes.suppliers || []);
      setTransactions(tRes.transactions || []);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedBranch, catFilter, statusFilter, sortBy]);

  const handleSaveMedicine = async (e) => {
    e.preventDefault();
    try {
      if (medModal?.id) {
        await apiRequest(`/medicines/${medModal.id}`, { method: 'PUT', body: JSON.stringify(medForm) });
        addToast('Medicine updated successfully.', 'success');
      } else {
        await apiRequest('/medicines', { method: 'POST', body: JSON.stringify(medForm) });
        addToast('Medicine registered successfully.', 'success');
      }
      setMedModal(null);
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleDeleteMedicine = async (med) => {
    if (!window.confirm(`Archive ${med.name}?`)) return;
    try {
      const res = await apiRequest(`/medicines/${med.id}`, { method: 'DELETE' });
      addToast(res.message, 'success');
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleAddBatch = async (e) => {
    e.preventDefault();
    try {
      await apiRequest('/batches', { method: 'POST', body: JSON.stringify(batchForm) });
      addToast('Stock batch added & FEFO indexed.', 'success');
      setBatchModal(false);
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleAdjustBatch = async (e) => {
    e.preventDefault();
    try {
      await apiRequest(`/batches/${adjustModal.id}/adjust`, { method: 'POST', body: JSON.stringify(adjForm) });
      addToast('Batch stock updated.', 'success');
      setAdjustModal(null);
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleExportCsv = async () => {
    try {
      const blob = await apiRequest('/inventory/export-csv', { responseType: 'blob' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'medistock_ai_inventory.csv';
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleImportCsv = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await apiRequest('/inventory/import-csv', { method: 'POST', body: fd });
      addToast(`Imported ${res.imported_medicines} medicines & ${res.imported_batches} batches.`, 'success');
      loadData();
    } catch (err) {
      addToast(err.message, 'error');
    }
    e.target.value = '';
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Batch-Level Medicine Inventory</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Multi-branch batch tracking, duplicate detection, CSV import/export, and transaction audit log.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button onClick={handleExportCsv} className="btn-secondary">
            <Download className="w-4 h-4" /> Export CSV
          </button>
          <label className="btn-secondary cursor-pointer">
            <Upload className="w-4 h-4" /> Import CSV
            <input type="file" accept=".csv" className="hidden" onChange={handleImportCsv} />
          </label>
          <button
            onClick={() => {
              setMedForm({ name: '', generic_name: '', category: 'Analgesics', manufacturer: '', dosage_form: 'Tablets', unit: 'Tablets', storage_requirements: 'Room Temp (15-25C)', reorder_level: 30, barcode: '' });
              setMedModal({});
            }}
            className="btn-secondary"
          >
            <Plus className="w-4 h-4" /> Add Medicine
          </button>
          <button
            onClick={() => {
              setBatchForm({ medicine_id: medicines[0]?.id || '', branch_id: selectedBranch === 'all' ? 1 : Number(selectedBranch), supplier_id: suppliers[0]?.id || '', batch_number: '', manufacturing_date: new Date().toISOString().slice(0, 10), expiry_date: '', available_quantity: 50, purchase_price: 10, selling_price: 16 });
              setBatchModal(true);
            }}
            className="btn-primary"
          >
            <Plus className="w-4 h-4" /> Add Batch
          </button>
        </div>
      </div>

      {/* Tabs & Filters */}
      <div className="card-panel p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          {[
            { id: 'batches', label: `Batches (${batches.length})`, icon: Boxes },
            { id: 'medicines', label: `Medicines (${medicines.length})`, icon: Plus },
            { id: 'transactions', label: `Transactions (${transactions.length})`, icon: History },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold ${
                  tab === t.id ? 'bg-teal-600 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
                }`}
              >
                <Icon className="w-3.5 h-3.5" /> {t.label}
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-2.5 top-2" />
            <input
              type="text"
              className="input-field pl-8 py-1.5 w-56"
              placeholder="Search name, batch, barcode..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && loadData()}
            />
          </div>
          {tab === 'medicines' && (
            <>
              <select className="input-field py-1.5 w-40" value={catFilter} onChange={(e) => setCatFilter(e.target.value)}>
                <option value="">All Categories</option>
                {categories.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
              <select className="input-field py-1.5 w-36" value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
                <option value="name">Sort: Name</option>
                <option value="stock_asc">Stock: Low-High</option>
                <option value="stock_desc">Stock: High-Low</option>
                <option value="expiry">Nearest Expiry</option>
              </select>
            </>
          )}
          {tab === 'batches' && (
            <select className="input-field py-1.5 w-40" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              <option value="ACTIVE">ACTIVE</option>
              <option value="NEAR_EXPIRY">NEAR_EXPIRY</option>
              <option value="LOW_STOCK">LOW_STOCK</option>
              <option value="EXPIRED">EXPIRED</option>
              <option value="QUARANTINED">QUARANTINED</option>
            </select>
          )}
          <button onClick={loadData} className="btn-primary py-1.5">Apply</button>
        </div>
      </div>

      {/* Batches Table */}
      {tab === 'batches' && (
        <div className="card-panel overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/70 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Medicine</th>
                <th className="px-4 py-3">Branch</th>
                <th className="px-4 py-3">Batch / Barcode</th>
                <th className="px-4 py-3">Expiry</th>
                <th className="px-4 py-3">Available</th>
                <th className="px-4 py-3">Buy / Sell (₹)</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Adjust</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {batches.map((b) => (
                <tr key={b.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <div className="font-semibold">{b.medicine_name}</div>
                    <div className="text-xs text-slate-500">{b.generic_name} &bull; {b.storage_requirements}</div>
                  </td>
                  <td className="px-4 py-3 text-xs">{b.branch_code}</td>
                  <td className="px-4 py-3">
                    <div className="font-mono font-semibold text-xs">{b.batch_number}</div>
                    <div className="font-mono text-[11px] text-slate-400">{b.batch_barcode}</div>
                  </td>
                  <td className="px-4 py-3 text-xs">
                    <div className="font-semibold">{b.expiry_date}</div>
                    <div className={b.days_remaining < 0 ? 'text-rose-500 font-semibold' : b.days_remaining <= 30 ? 'text-amber-500' : 'text-slate-400'}>
                      {b.days_remaining < 0 ? `${Math.abs(b.days_remaining)}d overdue` : `${b.days_remaining}d left`}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-semibold">{b.available_quantity} <span className="text-xs font-normal text-slate-400">{b.unit}</span></td>
                  <td className="px-4 py-3 font-mono text-xs">₹{b.purchase_price} / ₹{b.selling_price}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${STATUS_BADGE[b.stock_status] || ''}`}>
                      {b.stock_status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => {
                        setAdjustModal(b);
                        setAdjForm({ new_quantity: b.available_quantity, tx_type: 'ADJUSTMENT', reason: '' });
                      }}
                      className="btn-secondary py-1 px-2.5 text-xs"
                    >
                      <Sliders className="w-3.5 h-3.5" /> Adjust
                    </button>
                  </td>
                </tr>
              ))}
              {batches.length === 0 && (
                <tr><td colSpan={8} className="px-4 py-8 text-center text-slate-400">No batches found matching filters.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* Medicines Table */}
      {tab === 'medicines' && (
        <div className="card-panel overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/70 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Medicine</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Barcode</th>
                <th className="px-4 py-3">Usable Stock</th>
                <th className="px-4 py-3">Reorder Level</th>
                <th className="px-4 py-3">Nearest Expiry</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {medicines.map((m) => (
                <tr key={m.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <div className="font-semibold">{m.name}</div>
                    <div className="text-xs text-slate-500">{m.generic_name} &bull; {m.manufacturer}</div>
                  </td>
                  <td className="px-4 py-3 text-xs">{m.category}</td>
                  <td className="px-4 py-3 font-mono text-xs">{m.barcode || '-'}</td>
                  <td className="px-4 py-3">
                    <span className={`font-bold ${m.is_low_stock ? 'text-amber-500' : 'text-emerald-600'}`}>
                      {m.usable_stock}
                    </span> {m.unit}
                  </td>
                  <td className="px-4 py-3 text-xs">{m.reorder_level}</td>
                  <td className="px-4 py-3 text-xs font-mono">{m.nearest_expiry || 'None'}</td>
                  <td className="px-4 py-3 text-right space-x-2">
                    <button
                      onClick={() => { setMedForm(m); setMedModal(m); }}
                      className="btn-secondary py-1 px-2 text-xs"
                    >
                      <Edit2 className="w-3.5 h-3.5" />
                    </button>
                    {user?.role === 'admin' && (
                      <button
                        onClick={() => handleDeleteMedicine(m)}
                        className="btn-secondary py-1 px-2 text-xs text-rose-500"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Transactions Table */}
      {tab === 'transactions' && (
        <div className="card-panel overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/70 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Medicine / Batch</th>
                <th className="px-4 py-3">Delta</th>
                <th className="px-4 py-3">After</th>
                <th className="px-4 py-3">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {transactions.map((t) => (
                <tr key={t.id}>
                  <td className="px-4 py-2.5 text-xs text-slate-500">{t.created_at}</td>
                  <td className="px-4 py-2.5 text-xs font-semibold">{t.tx_type}</td>
                  <td className="px-4 py-2.5 text-xs"><strong>{t.medicine_name}</strong> ({t.batch_number})</td>
                  <td className={`px-4 py-2.5 font-mono text-xs font-bold ${t.quantity_delta >= 0 ? 'text-emerald-600' : 'text-rose-500'}`}>
                    {t.quantity_delta > 0 ? `+${t.quantity_delta}` : t.quantity_delta}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs">{t.quantity_after}</td>
                  <td className="px-4 py-2.5 text-xs text-slate-500">{t.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Add/Edit Medicine Modal */}
      {medModal !== null && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <form onSubmit={handleSaveMedicine} className="card-panel max-w-lg w-full p-6 space-y-3">
            <h3 className="font-bold text-base">{medModal.id ? 'Edit Medicine' : 'Register New Medicine'}</h3>
            <div className="grid grid-cols-2 gap-3">
              <div><label className="text-xs font-semibold">Name *</label><input className="input-field" required value={medForm.name} onChange={(e) => setMedForm({ ...medForm, name: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Generic Name *</label><input className="input-field" required value={medForm.generic_name} onChange={(e) => setMedForm({ ...medForm, generic_name: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Category *</label><input className="input-field" required value={medForm.category} onChange={(e) => setMedForm({ ...medForm, category: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Manufacturer *</label><input className="input-field" required value={medForm.manufacturer} onChange={(e) => setMedForm({ ...medForm, manufacturer: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Storage</label><input className="input-field" value={medForm.storage_requirements} onChange={(e) => setMedForm({ ...medForm, storage_requirements: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Reorder Level</label><input type="number" className="input-field" min={0} value={medForm.reorder_level} onChange={(e) => setMedForm({ ...medForm, reorder_level: e.target.value })} /></div>
              <div className="col-span-2"><label className="text-xs font-semibold">Product Barcode</label><input className="input-field font-mono" value={medForm.barcode || ''} onChange={(e) => setMedForm({ ...medForm, barcode: e.target.value })} placeholder="Auto-generated if left blank" /></div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setMedModal(null)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Save Medicine</button>
            </div>
          </form>
        </div>
      )}

      {/* Add Batch Modal */}
      {batchModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <form onSubmit={handleAddBatch} className="card-panel max-w-lg w-full p-6 space-y-3">
            <h3 className="font-bold text-base">Add New Stock Batch</h3>
            <div className="grid grid-cols-2 gap-3">
              <div className="col-span-2">
                <label className="text-xs font-semibold">Medicine *</label>
                <select className="input-field" required value={batchForm.medicine_id} onChange={(e) => setBatchForm({ ...batchForm, medicine_id: e.target.value })}>
                  {medicines.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold">Branch *</label>
                <select className="input-field" value={batchForm.branch_id} onChange={(e) => setBatchForm({ ...batchForm, branch_id: e.target.value })}>
                  {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold">Supplier</label>
                <select className="input-field" value={batchForm.supplier_id} onChange={(e) => setBatchForm({ ...batchForm, supplier_id: e.target.value })}>
                  <option value="">None</option>
                  {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                </select>
              </div>
              <div><label className="text-xs font-semibold">Batch Number *</label><input className="input-field font-mono" required value={batchForm.batch_number} onChange={(e) => setBatchForm({ ...batchForm, batch_number: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Quantity *</label><input type="number" className="input-field" min={1} required value={batchForm.available_quantity} onChange={(e) => setBatchForm({ ...batchForm, available_quantity: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Mfg Date *</label><input type="date" className="input-field" required value={batchForm.manufacturing_date} onChange={(e) => setBatchForm({ ...batchForm, manufacturing_date: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Expiry Date *</label><input type="date" className="input-field" required value={batchForm.expiry_date} onChange={(e) => setBatchForm({ ...batchForm, expiry_date: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Purchase Price (₹) *</label><input type="number" step="0.01" min={0} className="input-field" required value={batchForm.purchase_price} onChange={(e) => setBatchForm({ ...batchForm, purchase_price: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Selling Price (₹) *</label><input type="number" step="0.01" min={0} className="input-field" required value={batchForm.selling_price} onChange={(e) => setBatchForm({ ...batchForm, selling_price: e.target.value })} /></div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setBatchModal(false)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Create Batch</button>
            </div>
          </form>
        </div>
      )}

      {/* Adjust Batch Modal */}
      {adjustModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
          <form onSubmit={handleAdjustBatch} className="card-panel max-w-md w-full p-6 space-y-3">
            <h3 className="font-bold text-base">Adjust / Quarantine Batch {adjustModal.batch_number}</h3>
            <div>
              <label className="text-xs font-semibold">Action</label>
              <select className="input-field" value={adjForm.tx_type} onChange={(e) => setAdjForm({ ...adjForm, tx_type: e.target.value })}>
                <option value="ADJUSTMENT">Stock Count Adjustment</option>
                <option value="QUARANTINE">Quarantine Batch</option>
                <option value="DISPOSAL">Dispose Expired/Damaged Stock (Set Qty 0)</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold">New Quantity</label>
              <input type="number" min={0} className="input-field" value={adjForm.new_quantity} onChange={(e) => setAdjForm({ ...adjForm, new_quantity: e.target.value })} />
            </div>
            <div>
              <label className="text-xs font-semibold">Reason *</label>
              <input className="input-field" required value={adjForm.reason} onChange={(e) => setAdjForm({ ...adjForm, reason: e.target.value })} placeholder="Audit or disposal reason" />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setAdjustModal(null)} className="btn-secondary">Cancel</button>
              <button type="submit" className="btn-primary">Apply Change</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
