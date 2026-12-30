import React, { useRef, useState } from 'react';
import { ScanLine, Upload, Camera, Barcode, AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react';
import { apiRequest } from '../api';
import { useToast } from '../context/ToastContext';

export default function ScannerPage({ selectedBranch, branches }) {
  const [mode, setMode] = useState('ocr');
  const [previewUrl, setPreviewUrl] = useState(null);
  const [ocrResult, setOcrResult] = useState(null);
  const [scanning, setScanning] = useState(false);

  const [form, setForm] = useState({
    name: '', generic_name: '', category: 'Analgesics', manufacturer: '',
    batch_number: '', manufacturing_date: '', expiry_date: '',
    available_quantity: 50, purchase_price: 10, selling_price: 15,
    branch_id: selectedBranch === 'all' ? 1 : Number(selectedBranch),
  });

  // Barcode state
  const [barcodeInput, setBarcodeInput] = useState('');
  const [barcodeLookup, setBarcodeLookup] = useState(null);

  // Camera state
  const videoRef = useRef(null);
  const [cameraActive, setCameraActive] = useState(false);
  const { addToast } = useToast();

  const handleOcrUpload = async (file) => {
    if (!file) return;
    setPreviewUrl(URL.createObjectURL(file));
    setScanning(true);
    const fd = new FormData();
    fd.append('image', file);
    try {
      const res = await apiRequest('/scanner/ocr', { method: 'POST', body: fd });
      setOcrResult(res);
      setForm((prev) => ({
        ...prev,
        name: res.fields.medicine_name || prev.name,
        manufacturer: res.fields.manufacturer || prev.manufacturer,
        batch_number: res.fields.batch_number || prev.batch_number,
        manufacturing_date: res.fields.manufacturing_date || prev.manufacturing_date,
        expiry_date: res.fields.expiry_date || prev.expiry_date,
        selling_price: res.fields.mrp ? Number(res.fields.mrp) : prev.selling_price,
      }));
      addToast('OCR extraction complete. Please verify and confirm all fields.', 'info');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setScanning(false);
    }
  };

  const handleConfirmSave = async (e) => {
    e.preventDefault();
    try {
      await apiRequest('/medicines', {
        method: 'POST',
        body: JSON.stringify({
          name: form.name,
          generic_name: form.generic_name || form.name,
          category: form.category,
          manufacturer: form.manufacturer || 'Registered Manufacturer',
          reorder_level: 30,
          initial_batch: {
            branch_id: Number(form.branch_id),
            batch_number: form.batch_number,
            manufacturing_date: form.manufacturing_date || new Date().toISOString().slice(0, 10),
            expiry_date: form.expiry_date,
            available_quantity: Number(form.available_quantity),
            purchase_price: Number(form.purchase_price),
            selling_price: Number(form.selling_price),
          },
        }),
      });
      addToast(`Confirmed & saved ${form.name} (Batch ${form.batch_number}) to inventory.`, 'success');
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleBarcodeLookup = async (codeOverride) => {
    const code = (codeOverride ?? barcodeInput).trim();
    if (!code) return;
    try {
      const res = await apiRequest(`/scanner/lookup?code=${encodeURIComponent(code)}&branch_id=${selectedBranch}`);
      setBarcodeLookup(res);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleBarcodeImageUpload = async (file) => {
    if (!file) return;
    const fd = new FormData();
    fd.append('image', file);
    fd.append('branch_id', selectedBranch);
    try {
      const res = await apiRequest('/scanner/barcode-image', { method: 'POST', body: fd });
      if (res.decoded?.length > 0) {
        setBarcodeInput(res.decoded[0].code);
      }
      setBarcodeLookup(res.lookup);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const startCamera = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        setCameraActive(true);
      }
    } catch {
      addToast('Camera access unavailable on this device. Please use image upload or USB scanner.', 'error');
    }
  };

  const captureFromCamera = () => {
    if (!videoRef.current) return;
    const canvas = document.createElement('canvas');
    canvas.width = videoRef.current.videoWidth || 640;
    canvas.height = videoRef.current.videoHeight || 480;
    canvas.getContext('2d').drawImage(videoRef.current, 0, 0);
    canvas.toBlob((blob) => {
      if (blob) {
        const f = new File([blob], 'camera-capture.png', { type: 'image/png' });
        if (mode === 'ocr') handleOcrUpload(f);
        else handleBarcodeImageUpload(f);
      }
    }, 'image/png');
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Smart Scanner: OCR Registration &amp; Barcode Lookup</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Extract packaging fields via OpenCV/OCR with mandatory human confirmation, or decode product &amp; batch barcodes.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => setMode('ocr')} className={mode === 'ocr' ? 'btn-primary' : 'btn-secondary'}>
            <ScanLine className="w-4 h-4" /> OCR Medicine Registration
          </button>
          <button onClick={() => setMode('barcode')} className={mode === 'barcode' ? 'btn-primary' : 'btn-secondary'}>
            <Barcode className="w-4 h-4" /> Barcode Tracking
          </button>
        </div>
      </div>

      {mode === 'ocr' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5 card-panel p-5 space-y-4">
            <h3 className="text-sm font-semibold">1. Packaging Image Capture &amp; Preprocessing</h3>
            <div className="flex flex-wrap gap-2">
              <label className="btn-primary cursor-pointer">
                <Upload className="w-4 h-4" /> {scanning ? 'Scanning...' : 'Upload Packaging Image'}
                <input type="file" accept="image/*" className="hidden" onChange={(e) => handleOcrUpload(e.target.files?.[0])} />
              </label>
              <button onClick={startCamera} className="btn-secondary"><Camera className="w-4 h-4" /> Start Camera</button>
              {cameraActive && <button onClick={captureFromCamera} className="btn-primary">Capture Frame</button>}
            </div>

            {cameraActive && (
              <video ref={videoRef} autoPlay playsInline className="w-full rounded-lg border border-slate-200 dark:border-slate-700" />
            )}

            <div className="grid grid-cols-2 gap-3">
              <div>
                <div className="text-[11px] font-semibold text-slate-500 mb-1">Original Preview</div>
                {previewUrl ? <img src={previewUrl} alt="Original" className="w-full h-40 object-contain rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950" /> : <div className="h-40 rounded-lg border border-dashed border-slate-300 dark:border-slate-700 flex items-center justify-center text-xs text-slate-400">No image uploaded</div>}
              </div>
              <div>
                <div className="text-[11px] font-semibold text-slate-500 mb-1">OpenCV Preprocessed</div>
                {ocrResult?.preprocessed_preview ? <img src={ocrResult.preprocessed_preview} alt="Preprocessed" className="w-full h-40 object-contain rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-950" /> : <div className="h-40 rounded-lg border border-dashed border-slate-300 dark:border-slate-700 flex items-center justify-center text-xs text-slate-400">CLAHE enhanced preview</div>}
              </div>
            </div>

            {ocrResult && (
              <div className="space-y-2 text-xs">
                <div className="flex justify-between font-semibold">
                  <span>Engine: {ocrResult.engine}</span>
                  <span>Avg Confidence: {ocrResult.average_confidence}%</span>
                </div>
                {ocrResult.missing_warnings?.map((w, i) => (
                  <div key={i} className="p-2 rounded-lg bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                    <span>{w}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <form onSubmit={handleConfirmSave} className="lg:col-span-7 card-panel p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">2. Verify &amp; Confirm Extracted Medicine Details</h3>
              <span className="text-[11px] px-2 py-0.5 rounded bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300 font-semibold">
                Human Verification Required (Never Auto-Saved)
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div><label className="text-xs font-semibold">Medicine Name *</label><input className="input-field" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Generic Name *</label><input className="input-field" required value={form.generic_name} onChange={(e) => setForm({ ...form, generic_name: e.target.value })} placeholder="Active ingredient" /></div>
              <div><label className="text-xs font-semibold">Category *</label><input className="input-field" required value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Manufacturer *</label><input className="input-field" required value={form.manufacturer} onChange={(e) => setForm({ ...form, manufacturer: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Batch Number *</label><input className="input-field font-mono" required value={form.batch_number} onChange={(e) => setForm({ ...form, batch_number: e.target.value })} /></div>
              <div>
                <label className="text-xs font-semibold">Target Branch *</label>
                <select className="input-field" value={form.branch_id} onChange={(e) => setForm({ ...form, branch_id: e.target.value })}>
                  {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
                </select>
              </div>
              <div><label className="text-xs font-semibold">Manufacturing Date *</label><input type="date" className="input-field" required value={form.manufacturing_date} onChange={(e) => setForm({ ...form, manufacturing_date: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Expiry Date *</label><input type="date" className="input-field" required value={form.expiry_date} onChange={(e) => setForm({ ...form, expiry_date: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Quantity *</label><input type="number" min={1} className="input-field" required value={form.available_quantity} onChange={(e) => setForm({ ...form, available_quantity: e.target.value })} /></div>
              <div><label className="text-xs font-semibold">Purchase Price / Selling MRP (₹)</label>
                <div className="grid grid-cols-2 gap-2">
                  <input type="number" step="0.01" min={0} className="input-field" value={form.purchase_price} onChange={(e) => setForm({ ...form, purchase_price: e.target.value })} />
                  <input type="number" step="0.01" min={0} className="input-field" value={form.selling_price} onChange={(e) => setForm({ ...form, selling_price: e.target.value })} />
                </div>
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <button type="submit" className="btn-primary">
                <CheckCircle2 className="w-4 h-4" /> Confirm &amp; Save Verified Record
              </button>
            </div>
          </form>
        </div>
      )}

      {mode === 'barcode' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-5 card-panel p-5 space-y-4">
            <h3 className="text-sm font-semibold">Scan via USB Scanner, Image, or Camera</h3>
            <div className="flex gap-2">
              <input
                type="text"
                className="input-field font-mono"
                placeholder="Focus here for USB scanner or enter barcode (e.g. 8901058000001)"
                value={barcodeInput}
                onChange={(e) => setBarcodeInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleBarcodeLookup()}
                autoFocus
              />
              <button onClick={() => handleBarcodeLookup()} className="btn-primary shrink-0">Lookup</button>
            </div>
            <div className="flex flex-wrap gap-2">
              <label className="btn-secondary cursor-pointer">
                <Upload className="w-4 h-4" /> Decode Barcode Image
                <input type="file" accept="image/*" className="hidden" onChange={(e) => handleBarcodeImageUpload(e.target.files?.[0])} />
              </label>
              <button onClick={startCamera} className="btn-secondary"><Camera className="w-4 h-4" /> Webcam</button>
              {cameraActive && <button onClick={captureFromCamera} className="btn-primary">Capture &amp; Decode</button>}
            </div>
            {cameraActive && <video ref={videoRef} autoPlay playsInline className="w-full rounded-lg border" />}
          </div>

          <div className="lg:col-span-7 card-panel p-5">
            <h3 className="text-sm font-semibold mb-3">Barcode Resolution &amp; Expiry Safety Check</h3>
            {!barcodeLookup && <p className="text-xs text-slate-400">Scan or enter a product barcode (`8901058...`) or internal batch barcode (`MSAI-...`) to inspect batches.</p>}
            {barcodeLookup && !barcodeLookup.found && (
              <div className="p-4 rounded-lg bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-sm text-rose-700 dark:text-rose-200">
                {barcodeLookup.message || barcodeLookup.error}
              </div>
            )}
            {barcodeLookup?.found && (
              <div className="space-y-4">
                <div className="flex items-start justify-between">
                  <div>
                    <div className="text-base font-bold">{barcodeLookup.medicine.name}</div>
                    <div className="text-xs text-slate-500">{barcodeLookup.medicine.generic_name} &bull; Match Type: <strong>{barcodeLookup.match_type}</strong></div>
                  </div>
                  <span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${barcodeLookup.checkout_allowed ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'}`}>
                    {barcodeLookup.checkout_allowed ? 'Eligible for Checkout' : 'Checkout Blocked'}
                  </span>
                </div>

                {barcodeLookup.warning && (
                  <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950 border border-rose-300 dark:border-rose-800 text-xs text-rose-700 dark:text-rose-200 flex items-center gap-2">
                    <ShieldAlert className="w-4 h-4 shrink-0" /> {barcodeLookup.warning}
                  </div>
                )}
                {barcodeLookup.note && (
                  <div className="p-3 rounded-lg bg-sky-50 dark:bg-sky-950 border border-sky-200 dark:border-sky-800 text-xs text-sky-800 dark:text-sky-200">
                    {barcodeLookup.note}
                  </div>
                )}

                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 dark:bg-slate-800 uppercase text-slate-500">
                    <tr><th className="p-2">Batch</th><th className="p-2">Branch</th><th className="p-2">Expiry</th><th className="p-2">Qty</th><th className="p-2">Status</th></tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {barcodeLookup.batches.map((b) => (
                      <tr key={b.id}>
                        <td className="p-2 font-mono font-semibold">{b.batch_number}</td>
                        <td className="p-2">{b.branch_name}</td>
                        <td className="p-2">{b.expiry_date} ({b.days_remaining}d)</td>
                        <td className="p-2 font-semibold">{b.available_quantity}</td>
                        <td className="p-2 font-semibold">{b.stock_status}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
