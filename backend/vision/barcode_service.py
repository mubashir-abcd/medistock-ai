"""
Barcode-Based Medicine & Batch Recognition Service (Phase 3).
Uses pyzbar + OpenCV (BarcodeDetector / QRCodeDetector) across preprocessed image
variants, and supports direct USB barcode scanner string lookups.
Distinguishes product-level retail barcodes (requires batch selection) from
internal batch-specific barcodes (direct batch resolution + expiry check).
"""

import io
import cv2
import numpy as np
from PIL import Image
from backend.db import query_all, query_one


def decode_barcodes_from_image(image_bytes):
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
        img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    _, thresh = cv2.threshold(clahe, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    decoded = []
    seen = set()

    # 1. pyzbar (EAN-13, Code-128, UPC, QR)
    try:
        from pyzbar.pyzbar import decode as zbar_decode
        for variant in (img, gray, clahe, thresh):
            for sym in zbar_decode(variant):
                code = sym.data.decode('utf-8', errors='replace').strip()
                if code and code not in seen:
                    seen.add(code)
                    decoded.append({'code': code, 'format': sym.type, 'decoder': 'pyzbar'})
    except Exception:
        pass

    # 2. OpenCV QRCodeDetector fallback
    try:
        qr = cv2.QRCodeDetector()
        val, _, _ = qr.detectAndDecode(gray)
        if val and val.strip() and val.strip() not in seen:
            seen.add(val.strip())
            decoded.append({'code': val.strip(), 'format': 'QRCODE', 'decoder': 'opencv-qr'})
    except Exception:
        pass

    # 3. OpenCV BarcodeDetector (if built into OpenCV wheel)
    try:
        if hasattr(cv2, 'barcode') and hasattr(cv2.barcode, 'BarcodeDetector'):
            bd = cv2.barcode.BarcodeDetector()
            ok, decoded_info, decoded_type, _ = bd.detectAndDecodeWithType(gray)
            if ok and decoded_info:
                for info, btype in zip(decoded_info, decoded_type):
                    if info and info.strip() and info.strip() not in seen:
                        seen.add(info.strip())
                        decoded.append({'code': info.strip(), 'format': str(btype), 'decoder': 'opencv-barcode'})
    except Exception:
        pass

    return decoded


def lookup_barcode_in_inventory(code, branch_id=None):
    """
    Resolves scanned barcode against:
      1) Internal batch-specific barcode (`medicine_batches.batch_barcode`)
      2) Product-level barcode (`medicines.barcode`) -> returns batches for selection
    """
    clean_code = (code or '').strip()
    if not clean_code:
        return {'found': False, 'error': 'Empty barcode provided.'}

    # 1. Exact batch barcode check
    batch_sql = """
        SELECT b.*, m.name AS medicine_name, m.generic_name, m.category, m.manufacturer, m.unit,
               br.name AS branch_name,
               CAST(julianday(b.expiry_date) - julianday(date('now')) AS INTEGER) AS days_remaining
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        JOIN pharmacy_branches br ON b.branch_id = br.id
        WHERE b.batch_barcode = ? AND m.is_active = 1
    """
    params = [clean_code]
    if branch_id and str(branch_id) != 'all':
        batch_sql += " AND b.branch_id = ?"
        params.append(int(branch_id))

    exact_batch = query_one(batch_sql, params)
    if exact_batch:
        is_expired = exact_batch['days_remaining'] < 0 or exact_batch['is_quarantined'] == 1
        return {
            'found': True,
            'match_type': 'BATCH_SPECIFIC',
            'requires_batch_selection': False,
            'barcode': clean_code,
            'medicine': {
                'id': exact_batch['medicine_id'],
                'name': exact_batch['medicine_name'],
                'generic_name': exact_batch['generic_name'],
                'category': exact_batch['category'],
                'manufacturer': exact_batch['manufacturer'],
                'unit': exact_batch['unit'],
            },
            'batch': exact_batch,
            'batches': [exact_batch],
            'is_expired_or_quarantined': is_expired,
            'checkout_allowed': (not is_expired) and exact_batch['available_quantity'] > 0,
            'warning': 'BLOCKED: This batch is expired or quarantined and cannot be dispensed.' if is_expired else None,
        }

    # 2. Product-level retail barcode check
    med = query_one("SELECT * FROM medicines WHERE barcode = ? AND is_active = 1", (clean_code,))
    if not med:
        return {
            'found': False,
            'barcode': clean_code,
            'message': f'No registered medicine or batch found matching barcode "{clean_code}".',
        }

    batches_sql = """
        SELECT b.*, br.name AS branch_name,
               CAST(julianday(b.expiry_date) - julianday(date('now')) AS INTEGER) AS days_remaining
        FROM medicine_batches b
        JOIN pharmacy_branches br ON b.branch_id = br.id
        WHERE b.medicine_id = ?
    """
    b_params = [med['id']]
    if branch_id and str(branch_id) != 'all':
        batches_sql += " AND b.branch_id = ?"
        b_params.append(int(branch_id))
    batches_sql += " ORDER BY b.expiry_date ASC, b.id ASC"

    batches = query_all(batches_sql, b_params)
    valid_batches = [b for b in batches if b['days_remaining'] >= 0 and not b['is_quarantined'] and b['available_quantity'] > 0]

    return {
        'found': True,
        'match_type': 'PRODUCT_LEVEL',
        'requires_batch_selection': True,
        'barcode': clean_code,
        'medicine': med,
        'batches': batches,
        'recommended_fefo_batch': valid_batches[0] if valid_batches else None,
        'checkout_allowed': len(valid_batches) > 0,
        'note': 'Retail product barcode identifies the medicine product only. Please select or confirm the FEFO batch.',
    }
