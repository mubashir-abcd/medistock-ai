"""
Billing & Automated FEFO Dispensing Routes (Phase 2 & Phase 3).
"""

from flask import Blueprint, request, jsonify, g
from backend.db import query_all, query_one
from backend.auth import require_auth, require_role
from backend.engines.fefo_engine import process_fefo_checkout

billing_bp = Blueprint('ai_billing', __name__, url_prefix='/api/billing')


@billing_bp.route('/checkout', methods=['POST'])
@require_role('admin', 'pharmacist')
def checkout():
    data = request.get_json(silent=True) or {}
    branch_id = int(data.get('branch_id') or g.current_user.get('branch_id') or 1)
    items = data.get('items') or []

    try:
        result = process_fefo_checkout(
            branch_id=branch_id,
            items=items,
            customer_name=data.get('customer_name') or 'Walk-in Customer',
            customer_phone=data.get('customer_phone') or '',
            doctor_name=data.get('doctor_name') or '',
            discount_pct=data.get('discount_pct', 0.0),
            tax_pct=data.get('tax_pct', 5.0),
            payment_method=data.get('payment_method', 'CASH'),
            payment_ref=data.get('payment_ref', ''),
            idempotency_key=data.get('idempotency_key'),
            user=g.current_user,
            allow_later_batch_override=bool(data.get('allow_later_batch_override', False)),
        )
        return jsonify(result), 201
    except ValueError as ve:
        return jsonify({'error': str(ve)}), 400


@billing_bp.route('/sales', methods=['GET'])
@require_auth
def list_sales():
    branch_id = request.args.get('branch_id')
    include_synthetic = request.args.get('include_synthetic', 'false').lower() == 'true'
    limit = min(int(request.args.get('limit', 50)), 250)

    where = ["1=1"]
    params = []
    if branch_id and branch_id != 'all':
        where.append("s.branch_id = ?")
        params.append(int(branch_id))
    if not include_synthetic:
        where.append("s.is_synthetic = 0")
    params.append(limit)

    rows = query_all(
        f"""
        SELECT s.*, br.name AS branch_name, u.full_name AS cashier_name,
               COUNT(si.id) AS item_count, COALESCE(SUM(si.quantity), 0) AS total_units
        FROM sales s
        JOIN pharmacy_branches br ON s.branch_id = br.id
        LEFT JOIN users u ON s.sold_by = u.id
        LEFT JOIN sale_items si ON s.id = si.sale_id
        WHERE {' AND '.join(where)}
        GROUP BY s.id
        ORDER BY s.id DESC
        LIMIT ?
        """,
        params,
    )
    return jsonify({'sales': rows})


@billing_bp.route('/sales/<int:sale_id>', methods=['GET'])
@require_auth
def get_sale_detail(sale_id):
    sale = query_one(
        """
        SELECT s.*, br.name AS branch_name, br.address AS branch_address, br.phone AS branch_phone,
               u.full_name AS cashier_name
        FROM sales s
        JOIN pharmacy_branches br ON s.branch_id = br.id
        LEFT JOIN users u ON s.sold_by = u.id
        WHERE s.id = ?
        """,
        (sale_id,),
    )
    if not sale:
        return jsonify({'error': 'Invoice not found.'}), 404

    items = query_all(
        """
        SELECT si.*, m.name AS medicine_name, m.generic_name, m.unit,
               b.batch_number, b.expiry_date
        FROM sale_items si
        JOIN medicines m ON si.medicine_id = m.id
        JOIN medicine_batches b ON si.batch_id = b.id
        WHERE si.sale_id = ?
        """,
        (sale_id,),
    )
    return jsonify({'sale': sale, 'items': items})
