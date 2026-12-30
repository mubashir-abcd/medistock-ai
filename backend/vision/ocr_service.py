"""
OCR-Based Smart Medicine Registration Service (Phase 3).
Performs OpenCV image preprocessing, real OCR via EasyOCR or Tesseract (if available),
date format normalization, confidence reporting, and missing-field warnings.
Never auto-saves unverified results; always returns editable confirmation draft.
"""

import base64
import calendar
import io
import os
import re
import shutil
from datetime import datetime
import cv2
import numpy as np
from PIL import Image

_EASYOCR_READER = None


def _find_tesseract_cmd():
    candidates = [
        os.environ.get('TESSERACT_CMD', ''),
        shutil.which('tesseract') or '',
        r'/usr/bin/tesseract',
        r'/usr/local/bin/tesseract',
        r'C:\Program Files\Tesseract-OCR\tesseract.exe',
        r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def _preprocess_image_bytes(image_bytes):
    """Decodes image, scales for legibility, denoises, enhances contrast via CLAHE."""
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert('RGB')
        img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    h, w = img.shape[:2]
    if max(h, w) < 1000:
        scale = 1000.0 / max(h, w)
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    denoised = cv2.bilateralFilter(enhanced, 7, 50, 50)

    # Encode preprocessed image for UI preview
    ok, buf = cv2.imencode('.png', denoised)
    preview_b64 = base64.b64encode(buf.tobytes()).decode('ascii') if ok else None
    return img, denoised, preview_b64


def normalize_date_string(raw_str, end_of_month=False):
    """Normalizes common pharmaceutical packaging dates (MM/YYYY, DD-MM-YYYY, MMM YYYY, etc.) to YYYY-MM-DD."""
    if not raw_str:
        return None
    s = raw_str.strip().upper()
    s = re.sub(r'[.,]+', '/', s)
    s = re.sub(r'\s+', ' ', s)

    # 1. YYYY-MM-DD or YYYY/MM/DD
    m = re.match(r'^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$', s)
    if m:
        try:
            dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            return dt.strftime('%Y-%m-%d')
        except ValueError:
            pass

    # 2. DD/MM/YYYY or DD-MM-YYYY
    m = re.match(r'^(\d{1,2})[-/](\d{1,2})[-/](\d{2,4})$', s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
        try:
            dt = datetime(y, mo, d)
            return dt.strftime('%Y-%m-%d')
        except ValueError:
            pass

    # 3. MM/YYYY or MM/YY
    m = re.match(r'^(\d{1,2})[-/](\d{2,4})$', s)
    if m:
        mo, y = int(m.group(1)), int(m.group(2))
        if y < 100:
            y += 2000
        if 1 <= mo <= 12:
            day = calendar.monthrange(y, mo)[1] if end_of_month else 1
            return f"{y:04d}-{mo:02d}-{day:02d}"

    # 4. MMM YYYY or MMM-YYYY or DD MMM YYYY
    for fmt in ('%d %b %Y', '%d %B %Y', '%b %Y', '%B %Y', '%b-%Y', '%b/%Y'):
        try:
            dt = datetime.strptime(s, fmt)
            if fmt in ('%b %Y', '%B %Y', '%b-%Y', '%b/%Y') and end_of_month:
                day = calendar.monthrange(dt.year, dt.month)[1]
                return f"{dt.year:04d}-{dt.month:02d}-{day:02d}"
            return dt.strftime('%Y-%m-%d')
        except ValueError:
            continue

    return None


def _run_ocr_engines(color_img, preprocessed_gray):
    """
    Runs EasyOCR (if installed) or Tesseract OCR (if installed).
    Returns (lines_with_conf, engine_name, engine_error).
    """
    global _EASYOCR_READER

    # Try Tesseract first if binary is installed (fast CPU execution)
    tess_cmd = _find_tesseract_cmd()
    if tess_cmd:
        try:
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = tess_cmd
            data = pytesseract.image_to_data(preprocessed_gray, output_type=pytesseract.Output.DICT)
            lines = {}
            for i, word in enumerate(data.get('text', [])):
                w = (word or '').strip()
                if not w:
                    continue
                conf_raw = float(data['conf'][i]) if str(data['conf'][i]) not in ('-1', '') else 65.0
                key = (data['block_num'][i], data['par_num'][i], data['line_num'][i])
                lines.setdefault(key, {'words': [], 'confs': []})
                lines[key]['words'].append(w)
                lines[key]['confs'].append(max(0.0, min(100.0, conf_raw)))

            parsed = []
            for key in sorted(lines.keys()):
                txt = ' '.join(lines[key]['words'])
                avg_conf = round(sum(lines[key]['confs']) / max(1, len(lines[key]['confs'])), 1)
                parsed.append({'text': txt, 'confidence': avg_conf})
            return parsed, 'Tesseract OCR', None
        except Exception as ex:
            tess_err = str(ex)
    else:
        tess_err = 'Tesseract OCR binary not installed'

    # Try EasyOCR if installed
    try:
        import easyocr
        if _EASYOCR_READER is None:
            _EASYOCR_READER = easyocr.Reader(['en'], gpu=False, verbose=False)
        results = _EASYOCR_READER.readtext(preprocessed_gray)
        parsed = [{'text': str(t).strip(), 'confidence': round(float(c) * 100.0, 1)} for _, t, c in results if str(t).strip()]
        return parsed, 'EasyOCR (CPU)', None
    except Exception as ex:
        return [], 'OCR Unavailable (Manual Fallback Ready)', f'{tess_err}; EasyOCR: {ex}'


def parse_medicine_fields(ocr_lines):
    """Extracts structured pharmaceutical metadata from OCR text lines."""
    raw_text = '\n'.join(line['text'] for line in ocr_lines)
    avg_conf = round(sum(l['confidence'] for l in ocr_lines) / len(ocr_lines), 1) if ocr_lines else 0.0

    fields = {
        'medicine_name': '',
        'batch_number': '',
        'manufacturing_date': '',
        'expiry_date': '',
        'manufacturer': '',
        'mrp': '',
    }
    field_conf = {}

    def _find_line_conf(match_str):
        for l in ocr_lines:
            if match_str.lower() in l['text'].lower():
                return l['confidence']
        return avg_conf

    # Batch Number
    b_match = re.search(
        r'(?:BATCH\s*(?:NO\.?|NUM|#)?|B\.?\s*NO\.?|LOT\s*(?:NO\.?)?)\s*[:\.\-]?\s*([A-Z0-9\-/]{3,20})',
        raw_text,
        re.IGNORECASE,
    )
    if b_match:
        fields['batch_number'] = b_match.group(1).strip().upper()
        field_conf['batch_number'] = _find_line_conf(b_match.group(1))

    # Manufacturing Date
    mfg_match = re.search(
        r'(?:MFG\.?\s*(?:DATE|DT)?|MFD\.?|MANUF\.?)\s*[:\.\-]?\s*([0-9]{1,2}[-/][0-9]{2,4}|[0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{2,4}|[A-Z]{3,9}[\s\-/]+[0-9]{4})',
        raw_text,
        re.IGNORECASE,
    )
    if mfg_match:
        norm = normalize_date_string(mfg_match.group(1), end_of_month=False)
        if norm:
            fields['manufacturing_date'] = norm
            field_conf['manufacturing_date'] = _find_line_conf(mfg_match.group(1))

    # Expiry Date
    exp_match = re.search(
        r'(?:EXP\.?\s*(?:DATE|DT)?|EXPIRY|USE\s*BEFORE)\s*[:\.\-]?\s*([0-9]{1,2}[-/][0-9]{2,4}|[0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{2,4}|[A-Z]{3,9}[\s\-/]+[0-9]{4})',
        raw_text,
        re.IGNORECASE,
    )
    if exp_match:
        norm = normalize_date_string(exp_match.group(1), end_of_month=True)
        if norm:
            fields['expiry_date'] = norm
            field_conf['expiry_date'] = _find_line_conf(exp_match.group(1))

    # MRP
    mrp_match = re.search(
        r'(?:M\.?R\.?P\.?|PRICE|RS\.?|₹)\s*[:\.\-]?\s*(?:RS\.?|INR|₹)?\s*([0-9]+(?:\.[0-9]{1,2})?)',
        raw_text,
        re.IGNORECASE,
    )
    if mrp_match:
        fields['mrp'] = mrp_match.group(1).strip()
        field_conf['mrp'] = _find_line_conf(mrp_match.group(1))

    # Manufacturer heuristic
    mfr_match = re.search(
        r'(?:MFD\.?\s*BY|MANUFACTURED\s*BY|MARKETED\s*BY)\s*[:\.\-]?\s*([A-Za-z0-9\s&\.,]{3,45})',
        raw_text,
        re.IGNORECASE,
    )
    if mfr_match:
        fields['manufacturer'] = mfr_match.group(1).strip().splitlines()[0].strip()
        field_conf['manufacturer'] = _find_line_conf(fields['manufacturer'][:12])

    # Medicine name heuristic: first prominent non-label line
    label_prefixes = ('batch', 'b.no', 'mfg', 'mfd', 'exp', 'mrp', 'use before', 'manufactured', 'keep out')
    for l in ocr_lines:
        txt = l['text'].strip()
        if len(txt) >= 3 and not txt.lower().startswith(label_prefixes):
            fields['medicine_name'] = txt
            field_conf['medicine_name'] = l['confidence']
            break

    missing_warnings = []
    for key, label in [
        ('medicine_name', 'Medicine Name'),
        ('batch_number', 'Batch Number'),
        ('expiry_date', 'Expiry Date'),
        ('mrp', 'MRP / Selling Price'),
    ]:
        if not fields[key]:
            missing_warnings.append(f'{label} could not be extracted automatically. Please enter manually.')

    return fields, field_conf, raw_text, avg_conf, missing_warnings


def extract_medicine_from_image(image_bytes):
    color_img, pre_gray, preview_b64 = _preprocess_image_bytes(image_bytes)
    ocr_lines, engine_name, engine_error = _run_ocr_engines(color_img, pre_gray)
    fields, field_conf, raw_text, avg_conf, missing_warnings = parse_medicine_fields(ocr_lines)

    if engine_error and not ocr_lines:
        missing_warnings.insert(
            0,
            f'Local OCR runtime notice ({engine_error}). Image preprocessed cleanly — please complete fields manually below.',
        )

    return {
        'engine': engine_name,
        'ocr_available': len(ocr_lines) > 0 or engine_error is None,
        'average_confidence': avg_conf,
        'fields': fields,
        'field_confidence': field_conf,
        'raw_text': raw_text,
        'lines': ocr_lines,
        'missing_warnings': missing_warnings,
        'preprocessed_preview': f'data:image/png;base64,{preview_b64}' if preview_b64 else None,
        'requires_confirmation': True,
    }
