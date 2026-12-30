"""
Suppliers, Purchase Orders, and Branch Administration Routes (Phase 2).
"""

from datetime import date, timedelta
from flask import Blueprint, request, jsonify, g
from backend.db import query_all, query_one, execute, transaction
from backend.auth import require_auth, require_role, log_audit
from backend.engines.alert_engine import sync_expiry_statuses_and_alerts

suppliers_bp = Blueprint('ai_suppliers', __name__, url_prefix='/api')


@suppliers_bp.route('/suppliers', methods=['GET'])
@require_auth
def list_suppliers():
    rows = query_all(
        """
        SELECT s.*,
               COUNT(DISTINCT b.id) AS supplied_batches,
               COALESCE(SUM(b.available_quantity), 0) AS active_units_in_stock
        FROM suppliers s
        LEFT JOIN medicine_batches b ON s.id = b.supplier_id AND b.available_quantity > 0
        WHERE s.is_active = 1
        GROUP BY s.id
        ORDER BY s.name ASC
        """
    )
    return jsonify({'suppliers': rows})


@suppliers_bp.route('/suppliers', methods=['POST'])
@require_role('admin')
def create_supplier():
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'Supplier name is required.'}), 400
    if query_one("SELECT id FROM suppliers WHERE LOWER(name) = LOWER(?)", (name,)):
        return jsonify({'error': f'Supplier "{name}" already exists.'}), 409

    lead_time = int(data.get('lead_time_days') or 5)
    return_window = int(data.get('return_window_days') or 45)
    if lead_time < 0 or return_window < 0:
        return jsonify({'error': 'Lead time and return window must be non-negative.'}), 400

    with transaction() as conn:
        sup_id, _ = execute(
            """
            INSERT INTO suppliers (name, contact_person, phone, email, address, lead_time_days, return_window_days, return_policy_notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                (data.get('contact_person') or '').strip(),
                (data.get('phone') or '').strip(),
                (data.get('email') or '').strip(),
                (data.get('address') or '').strip(),
                lead_time,
                return_window,
                (data.get('return_policy_notes') or 'Eligible before supplier return window deadline with unopened batch packaging.').strip(),
            ),
            conn=conn,
        )
        log_audit('SUPPLIER_CREATED', 'supplier', sup_id, f'Created supplier {name}', conn=conn)

    return jsonify({'supplier': query_one("SELECT * FROM suppliers WHERE id = ?", (sup_id,))}), 201


@suppliers_bp.route('/suppliers/<int:sup_id>', methods=['PUT'])
@require_role('admin')
def update_supplier(sup_id):
    sup = query_one("SELECT * FROM suppliers WHERE id = ? AND is_active = 1", (sup_id,))
    if not sup:
        return jsonify({'error': 'Supplier not found.'}), 404

    data = request.get_json(silent=True) or {}
    with transaction() as conn:
        execute(
            """
            UPDATE suppliers
            SET name = ?, contact_person = ?, phone = ?, email = ?, address = ?,
                lead_time_days = ?, return_window_days = ?, return_policy_notes = ?
            WHERE id = ?
            """,
            (
                (data.get('name') or sup['name']).strip(),
                (data.get('contact_person') if data.get('contact_person') is not None else sup['contact_person']),
                (data.get('phone') if data.get('phone') is not None else sup['phone']),
                (data.get('email') if data.get('email') is not None else sup['email']),
                (data.get('address') if data.get('address') is not None else sup['address']),
                int(data.get('lead_time_days') if data.get('lead_time_days') is not None else sup['lead_time_days']),
                int(data.get('return_window_days') if data.get('return_window_days') is not None else sup['return_window_days']),
                (data.get('return_policy_notes') if data.get('return_policy_notes') is not None else sup['return_policy_notes']),
                sup_id,
            ),
            conn=conn,
        )
        log_audit('SUPPLIER_UPDATED', 'supplier', sup_id, f'Updated supplier #{sup_id}', conn=conn)

    return jsonify({'supplier': query_one("SELECT * FROM suppliers WHERE id = ?", (sup_id,))})


@suppliers_bp.route('/purchase-orders', methods=['GET'])
@require_auth
def list_purchase_orders():
    rows = query_all(
        """
        SELECT po.*, m.name AS medicine_name, s.name AS supplier_name, br.name AS branch_name
        FROM purchase_orders po
        JOIN medicines m ON po.medicine_id = m.id
        JOIN suppliers s ON po.supplier_id = s.id
        JOIN pharmacy_branches br ON po.branch_id = br.id
        ORDER BY po.id DESC
        """
    )
    return jsonify({'purchase_orders': rows})


@suppliers_bp.route('/purchase-orders', methods=['POST'])
@require_role('admin')
def create_purchase_order():
    data = request.get_json(silent=True) or {}
    branch_id = int(data.get('branch_id') or 1)
    supplier_id = int(data['supplier_id'])
    medicine_id = int(data['medicine_id'])
    qty = int(data['ordered_qty'])
    unit_cost = float(data.get('unit_cost') or 15.0)
    if qty <= 0 or unit_cost < 0:
        return jsonify({'error': 'Invalid quantity or unit cost.'}), 400

    sup = query_one("SELECT lead_time_days FROM suppliers WHERE id = ?", (supplier_id,))
    lead_days = sup['lead_time_days'] if sup else 5
    exp_deliv = (date.today() + timedelta(days=lead_days)).strftime('%Y-%m-%d')

    with transaction() as conn:
        cnt = query_one("SELECT COUNT(*) AS c FROM purchase_orders", conn=conn)['c']
        po_number = f"PO-{date.today().strftime('%Y%m')}-{cnt + 1:04d}"
        po_id, _ = execute(
            """
            INSERT INTO purchase_orders (po_number, branch_id, supplier_id, medicine_id, ordered_qty, unit_cost, status, expected_delivery_date, created_by)
            VALUES (?, ?, ?, ?, ?, ?, 'ORDERED', ?, ?)
            """,
            (po_number, branch_id, supplier_id, medicine_id, qty, unit_cost, exp_deliv, g.current_user['id']),
            conn=conn,
        )
        log_audit('PO_CREATED', 'purchase_order', po_id, f'{po_number}: {qty} units', conn=conn)

    return jsonify({'purchase_order': query_one("SELECT * FROM purchase_orders WHERE id = ?", (po_id,))}), 201


@suppliers_bp.route('/purchase-orders/<int:po_id>/receive', methods=['POST'])
@require_role('admin', 'pharmacist')
def receive_purchase_order(po_id):
    po = query_one("SELECT * FROM purchase_orders WHERE id = ?", (po_id,))
    if not po:
        return jsonify({'error': 'Purchase order not found.'}), 404
    if po['status'] == 'RECEIVED':
        return jsonify({'error': 'Purchase order already received.'}), 400

    data = request.get_json(silent=True) or {}
    batch_number = (data.get('batch_number') or f"POB-{po['po_number']}").strip()
    mfg_date = (data.get('manufacturing_date') or date.today().strftime('%Y-%m-%d'))[:10]
    exp_date = (data.get('expiry_date') or (date.today() + timedelta(days=365)).strftime('%Y-%m-%d'))[:10]
    selling_price = float(data.get('selling_price') or round(po['unit_cost'] * 1.45, 2))

    with transaction() as conn:
        batch_id, _ = execute(
            """
            INSERT INTO medicine_batches
            (medicine_id, branch_id, supplier_id, batch_number, manufacturing_date, expiry_date,
             initial_quantity, available_quantity, purchase_price, selling_price, stock_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')
            """,
            (po['medicine_id'], po['branch_id'], po['supplier_id'], batch_number, mfg_date, exp_date,
             po['ordered_qty'], po['ordered_qty'], po['unit_cost'], selling_price),
            conn=conn,
        )
        execute(
            "UPDATE medicine_batches SET batch_barcode = ? WHERE id = ?",
            (f"MSAI-M{po['medicine_id']}-B{batch_id}", batch_id),
            conn=conn,
        )
        execute("UPDATE purchase_orders SET status = 'RECEIVED' WHERE id = ?", (po_id,), conn=conn)
        execute(
            """
            INSERT INTO inventory_transactions
            (branch_id, medicine_id, batch_id, tx_type, quantity_delta, quantity_after, reason, reference_no, performed_by)
            VALUES (?, ?, ?, 'RECEIPT', ?, ?, ?, ?, ?)
            """,
            (po['branch_id'], po['medicine_id'], batch_id, po['ordered_qty'], po['ordered_qty'],
             f'Received PO {po["po_number"]}', po['po_number'], g.current_user['id']),
            conn=conn,
        )
        sync_expiry_statuses_and_alerts(conn)
        log_audit('PO_RECEIVED', 'purchase_order', po_id, f'Received {po["po_number"]} into batch {batch_number}', conn=conn)

    return jsonify({'message': f'PO {po["po_number"]} received into batch {batch_number}.', 'batch_id': batch_id})
