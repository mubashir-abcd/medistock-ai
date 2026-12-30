"""
Smart Scanner Routes: OCR Registration & Barcode Scanning (Phase 3).
"""

from flask import Blueprint, request, jsonify, g, current_app
from backend.auth import require_auth, require_role
from backend.engines.alert_engine import sync_expiry_statuses_and_alerts
from backend.db import transaction
from backend.vision.ocr_service import extract_medicine_from_image
from backend.vision.barcode_service import decode_barcodes_from_image, lookup_barcode_in_inventory

scanner_bp = Blueprint('ai_scanner', __name__, url_prefix='/api/scanner')


def _allowed_image(filename):
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    return ext in current_app.config.get('ALLOWED_IMAGE_EXTENSIONS', {'png', 'jpg', 'jpeg', 'webp', 'bmp'})


@scanner_bp.route('/ocr', methods=['POST'])
@require_role('admin', 'pharmacist')
def scan_packaging_ocr():
    if 'image' not in request.files:
        return jsonify({'error': 'Packaging image file ("image") is required.'}), 400
    f = request.files['image']
    if not f.filename or not _allowed_image(f.filename):
        return jsonify({'error': 'Unsupported image format. Upload PNG, JPG, JPEG, WEBP, or BMP.'}), 400

    image_bytes = f.read()
    if not image_bytes:
        return jsonify({'error': 'Uploaded image is empty.'}), 400

    try:
        result = extract_medicine_from_image(image_bytes)
        return jsonify(result)
    except Exception as ex:
        return jsonify({
            'engine': 'Manual Fallback',
            'ocr_available': False,
            'average_confidence': 0.0,
            'fields': {'medicine_name': '', 'batch_number': '', 'manufacturing_date': '', 'expiry_date': '', 'manufacturer': '', 'mrp': ''},
            'field_confidence': {},
            'raw_text': '',
            'lines': [],
            'missing_warnings': [f'Image processing failed ({ex}). Please enter medicine details manually.'],
            'requires_confirmation': True,
        })


@scanner_bp.route('/barcode-image', methods=['POST'])
@require_auth
def scan_barcode_image():
    if 'image' not in request.files:
        return jsonify({'error': 'Barcode image file ("image") is required.'}), 400
    f = request.files['image']
    if not f.filename or not _allowed_image(f.filename):
        return jsonify({'error': 'Unsupported image format.'}), 400

    image_bytes = f.read()
    decoded = decode_barcodes_from_image(image_bytes)
    if not decoded:
        return jsonify({
            'decoded': [],
            'lookup': {'found': False, 'message': 'No barcode or QR code detected in image. Try clearer lighting or enter code manually.'},
        })

    branch_id = request.form.get('branch_id') or g.current_user.get('branch_id')
    with transaction() as conn:
        sync_expiry_statuses_and_alerts(conn)
    lookup = lookup_barcode_in_inventory(decoded[0]['code'], branch_id=branch_id)
    return jsonify({'decoded': decoded, 'lookup': lookup})


@scanner_bp.route('/lookup', methods=['GET'])
@require_auth
def lookup_barcode():
    code = (request.args.get('code') or '').strip()
    branch_id = request.args.get('branch_id') or g.current_user.get('branch_id')
    with transaction() as conn:
        sync_expiry_statuses_and_alerts(conn)
    return jsonify(lookup_barcode_in_inventory(code, branch_id=branch_id))
