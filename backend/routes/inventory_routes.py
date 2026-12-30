"""
Batch-Level Medicine Inventory Routes (Phase 2).
Supports Medicines CRUD, Multi-Branch Batches, Duplicate Detection,
CSV Import/Export, Adjustments, Quarantine & Audit Ledger.
"""

import csv
import io
from datetime import date, datetime
from flask import Blueprint, request, jsonify, g, Response
from backend.db import query_all, query_one, execute, transaction
from backend.auth import require_auth, require_role, log_audit
from backend.engines.alert_engine import sync_expiry_statuses_and_alerts

inventory_bp = Blueprint('ai_inventory', __name__, url_prefix='/api')


def _sync_inventory():
    with transaction() as conn:
        sync_expiry_statuses_and_alerts(conn)


@inventory_bp.route('/medicines', methods=['GET'])
@require_auth
def list_medicines():
    _sync_inventory()
    q = (request.args.get('q') or '').strip().lower()
    category = (request.args.get('category') or '').strip()
    branch_id = request.args.get('branch_id')
    sort_by = request.args.get('sort_by', 'name')

    branch_join = "AND b.branch_id = ?" if branch_id and branch_id != 'all' else ""
    params = [int(branch_id)] if branch_id and branch_id != 'all' else []

    sql = f"""
        SELECT m.*,
               COALESCE(SUM(CASE WHEN b.is_quarantined = 0 AND b.expiry_date >= date('now') THEN b.available_quantity ELSE 0 END), 0) AS usable_stock,
               COALESCE(SUM(b.available_quantity), 0) AS total_stock,
               COALESCE(SUM(CASE WHEN b.expiry_date < date('now') OR b.is_quarantined = 1 THEN b.available_quantity ELSE 0 END), 0) AS quarantined_stock,
               COUNT(DISTINCT CASE WHEN b.available_quantity > 0 THEN b.id END) AS active_batches,
               MIN(CASE WHEN b.is_quarantined = 0 AND b.expiry_date >= date('now') AND b.available_quantity > 0 THEN b.expiry_date END) AS nearest_expiry,
               MIN(CASE WHEN b.is_quarantined = 0 AND b.expiry_date >= date('now') AND b.available_quantity > 0 THEN b.selling_price END) AS selling_price
        FROM medicines m
        LEFT JOIN medicine_batches b ON m.id = b.medicine_id {branch_join}
        WHERE m.is_active = 1
        GROUP BY m.id
    """
    rows = query_all(sql, params)

    if q:
        rows = [
            r for r in rows
            if q in r['name'].lower()
            or q in r['generic_name'].lower()
            or q in r['manufacturer'].lower()
            or (r.get('barcode') and q in r['barcode'].lower())
        ]
    if category:
        rows = [r for r in rows if r['category'] == category]

    for r in rows:
        r['is_low_stock'] = int(r['usable_stock']) < int(r['reorder_level'])

    if sort_by == 'stock_asc':
        rows.sort(key=lambda x: x['usable_stock'])
    elif sort_by == 'stock_desc':
        rows.sort(key=lambda x: x['usable_stock'], reverse=True)
    elif sort_by == 'expiry':
        rows.sort(key=lambda x: x['nearest_expiry'] or '9999-12-31')
    else:
        rows.sort(key=lambda x: x['name'].lower())

    categories = sorted({r['category'] for r in query_all("SELECT DISTINCT category FROM medicines WHERE is_active = 1")})
    return jsonify({'medicines': rows, 'categories': categories})


@inventory_bp.route('/medicines', methods=['POST'])
@require_role('admin', 'pharmacist')
def create_medicine():
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    generic_name = (data.get('generic_name') or '').strip()
    category = (data.get('category') or '').strip()
    manufacturer = (data.get('manufacturer') or '').strip()
    dosage_form = (data.get('dosage_form') or 'Tablets').strip()
    unit = (data.get('unit') or dosage_form).strip()
    storage_req = (data.get('storage_requirements') or 'Room Temperature (15-25C)').strip()
    reorder_level = int(data.get('reorder_level') or 30)
    barcode = (data.get('barcode') or '').strip() or None
    description = (data.get('description') or '').strip()

    if not name or not generic_name or not category or not manufacturer:
        return jsonify({'error': 'Medicine name, generic name, category, and manufacturer are required.'}), 400
    if reorder_level < 0:
        return jsonify({'error': 'Reorder level cannot be negative.'}), 400

    if barcode:
        dup_bc = query_one("SELECT id, name FROM medicines WHERE barcode = ?", (barcode,))
        if dup_bc:
            return jsonify({'error': f'Barcode {barcode} is already assigned to {dup_bc["name"]}.'}), 409

    with transaction() as conn:
        med_id, _ = execute(
            """
            INSERT INTO medicines
            (name, generic_name, category, manufacturer, dosage_form, unit, storage_requirements, reorder_level, barcode, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (name, generic_name, category, manufacturer, dosage_form, unit, storage_req, reorder_level, barcode, description),
            conn=conn,
        )
        if not barcode:
            gen_bc = f"890{med_id:09d}"
            execute("UPDATE medicines SET barcode = ? WHERE id = ?", (gen_bc, med_id), conn=conn)
        log_audit('MEDICINE_CREATED', 'medicine', med_id, f'Registered {name} ({generic_name})', conn=conn)

        # Optional initial batch supplied during registration / OCR workflow
        initial_batch = data.get('initial_batch')
        if initial_batch and initial_batch.get('batch_number'):
            _insert_batch_internal(conn, med_id, initial_batch, g.current_user)

    med = query_one("SELECT * FROM medicines WHERE id = ?", (med_id,))
    return jsonify({'medicine': med}), 201


@inventory_bp.route('/medicines/<int:med_id>', methods=['PUT'])
@require_role('admin', 'pharmacist')
def update_medicine(med_id):
    med = query_one("SELECT * FROM medicines WHERE id = ? AND is_active = 1", (med_id,))
    if not med:
        return jsonify({'error': 'Medicine not found.'}), 404

    data = request.get_json(silent=True) or {}
    name = (data.get('name') or med['name']).strip()
    generic_name = (data.get('generic_name') or med['generic_name']).strip()
    category = (data.get('category') or med['category']).strip()
    manufacturer = (data.get('manufacturer') or med['manufacturer']).strip()
    dosage_form = (data.get('dosage_form') or med['dosage_form']).strip()
    unit = (data.get('unit') or med['unit']).strip()
    storage_req = (data.get('storage_requirements') or med['storage_requirements']).strip()
    reorder_level = int(data.get('reorder_level') if data.get('reorder_level') is not None else med['reorder_level'])
    barcode = (data.get('barcode') if data.get('barcode') is not None else med['barcode'])
    description = (data.get('description') if data.get('description') is not None else med['description'])

    if reorder_level < 0:
        return jsonify({'error': 'Reorder level cannot be negative.'}), 400
    if barcode:
        dup = query_one("SELECT id FROM medicines WHERE barcode = ? AND id != ?", (barcode.strip(), med_id))
        if dup:
            return jsonify({'error': f'Barcode {barcode} is assigned to another medicine.'}), 409

    with transaction() as conn:
        execute(
            """
            UPDATE medicines SET name = ?, generic_name = ?, category = ?, manufacturer = ?,
                dosage_form = ?, unit = ?, storage_requirements = ?, reorder_level = ?,
                barcode = ?, description = ?
            WHERE id = ?
            """,
            (name, generic_name, category, manufacturer, dosage_form, unit, storage_req, reorder_level, barcode, description, med_id),
            conn=conn,
        )
        log_audit('MEDICINE_UPDATED', 'medicine', med_id, f'Updated {name}', conn=conn)

    return jsonify({'medicine': query_one("SELECT * FROM medicines WHERE id = ?", (med_id,))})


@inventory_bp.route('/medicines/<int:med_id>', methods=['DELETE'])
@require_role('admin')
def delete_medicine(med_id):
    med = query_one("SELECT * FROM medicines WHERE id = ? AND is_active = 1", (med_id,))
    if not med:
        return jsonify({'error': 'Medicine not found.'}), 404

    active_stock = query_one(
        "SELECT COALESCE(SUM(available_quantity), 0) AS qty FROM medicine_batches WHERE medicine_id = ?",
        (med_id,),
    )['qty']
    if active_stock > 0:
        return jsonify({
            'error': f'Cannot archive {med["name"]} while {active_stock} stock units remain. Adjust or dispose stock first.'
        }), 400

    with transaction() as conn:
        execute("UPDATE medicines SET is_active = 0 WHERE id = ?", (med_id,), conn=conn)
        log_audit('MEDICINE_ARCHIVED', 'medicine', med_id, f'Safely archived {med["name"]}', conn=conn)

    return jsonify({'message': f'{med["name"]} archived cleanly while preserving audit history.'})


def _insert_batch_internal(conn, medicine_id, bdata, user):
    branch_id = int(bdata.get('branch_id') or (user.get('branch_id') if user else 1) or 1)
    supplier_id = int(bdata['supplier_id']) if bdata.get('supplier_id') else None
    batch_number = (bdata.get('batch_number') or '').strip()
    mfg_date = (bdata.get('manufacturing_date') or date.today().strftime('%Y-%m-%d'))[:10]
    exp_date = (bdata.get('expiry_date') or '')[:10]
    qty = int(bdata.get('available_quantity') or bdata.get('initial_quantity') or 0)
    purchase_price = float(bdata.get('purchase_price') or 0.0)
    selling_price = float(bdata.get('selling_price') or 0.0)
    batch_barcode = (bdata.get('batch_barcode') or '').strip() or None

    if not batch_number or not exp_date:
        raise ValueError('Batch number and expiry date are required.')
    if exp_date <= mfg_date:
        raise ValueError('Expiry date must be later than manufacturing date.')
    if qty <= 0:
        raise ValueError('Initial batch quantity must be greater than zero.')
    if purchase_price < 0 or selling_price < 0:
        raise ValueError('Prices cannot be negative.')

    dup = query_one(
        "SELECT id FROM medicine_batches WHERE medicine_id = ? AND branch_id = ? AND batch_number = ?",
        (medicine_id, branch_id, batch_number),
        conn=conn,
    )
    if dup:
        raise ValueError(f'Duplicate batch detected: "{batch_number}" already exists for this medicine at branch #{branch_id}.')

    batch_id, _ = execute(
        """
        INSERT INTO medicine_batches
        (medicine_id, branch_id, supplier_id, batch_number, batch_barcode, manufacturing_date, expiry_date,
         initial_quantity, available_quantity, purchase_price, selling_price, stock_status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')
        """,
        (medicine_id, branch_id, supplier_id, batch_number, batch_barcode, mfg_date, exp_date, qty, qty, purchase_price, selling_price),
        conn=conn,
    )
    if not batch_barcode:
        internal_bc = f"MSAI-M{medicine_id}-B{batch_id}-{batch_number[:8].upper()}"
        execute("UPDATE medicine_batches SET batch_barcode = ? WHERE id = ?", (internal_bc, batch_id), conn=conn)

    execute(
        """
        INSERT INTO inventory_transactions
        (branch_id, medicine_id, batch_id, tx_type, quantity_delta, quantity_after, reason, reference_no, performed_by)
        VALUES (?, ?, ?, 'RECEIPT', ?, ?, ?, ?, ?)
        """,
        (
            branch_id,
            medicine_id,
            batch_id,
            qty,
            qty,
            f'Batch receipt: {batch_number}',
            bdata.get('reference_no') or f'REC-{batch_id}',
            user['id'] if user else None,
        ),
        conn=conn,
    )
    sync_expiry_statuses_and_alerts(conn)
    log_audit('BATCH_ADDED', 'batch', batch_id, f'Added batch {batch_number} ({qty} units)', user=user, conn=conn)
    return batch_id


@inventory_bp.route('/batches', methods=['GET'])
@require_auth
def list_batches():
    _sync_inventory()
    branch_id = request.args.get('branch_id')
    medicine_id = request.args.get('medicine_id')
    status = (request.args.get('status') or '').strip()
    q = (request.args.get('q') or '').strip().lower()

    where = ["m.is_active = 1"]
    params = []
    if branch_id and branch_id != 'all':
        where.append("b.branch_id = ?")
        params.append(int(branch_id))
    if medicine_id:
        where.append("b.medicine_id = ?")
        params.append(int(medicine_id))
    if status:
        where.append("b.stock_status = ?")
        params.append(status)

    sql = f"""
        SELECT b.*, m.name AS medicine_name, m.generic_name, m.category, m.manufacturer,
               m.unit, m.storage_requirements, m.reorder_level, m.barcode AS product_barcode,
               br.name AS branch_name, br.code AS branch_code, s.name AS supplier_name,
               CAST(julianday(b.expiry_date) - julianday(date('now')) AS INTEGER) AS days_remaining
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        JOIN pharmacy_branches br ON b.branch_id = br.id
        LEFT JOIN suppliers s ON b.supplier_id = s.id
        WHERE {' AND '.join(where)}
        ORDER BY b.expiry_date ASC, b.id ASC
    """
    rows = query_all(sql, params)
    if q:
        rows = [
            r for r in rows
            if q in r['medicine_name'].lower()
            or q in r['batch_number'].lower()
            or (r.get('batch_barcode') and q in r['batch_barcode'].lower())
            or (r.get('product_barcode') and q in r['product_barcode'].lower())
        ]
    return jsonify({'batches': rows})


@inventory_bp.route('/batches', methods=['POST'])
@require_role('admin', 'pharmacist')
def add_batch():
    data = request.get_json(silent=True) or {}
    medicine_id = data.get('medicine_id')
    if not medicine_id:
        return jsonify({'error': 'Medicine selection is required.'}), 400
    med = query_one("SELECT id FROM medicines WHERE id = ? AND is_active = 1", (int(medicine_id),))
    if not med:
        return jsonify({'error': 'Selected medicine does not exist.'}), 404

    try:
        with transaction() as conn:
            batch_id = _insert_batch_internal(conn, int(medicine_id), data, g.current_user)
    except ValueError as ve:
        return jsonify({'error': str(ve)}), 400

    row = query_one("SELECT * FROM medicine_batches WHERE id = ?", (batch_id,))
    return jsonify({'batch': row}), 201


@inventory_bp.route('/batches/<int:batch_id>/adjust', methods=['POST'])
@require_role('admin', 'pharmacist')
def adjust_batch(batch_id):
    data = request.get_json(silent=True) or {}
    action_type = (data.get('tx_type') or 'ADJUSTMENT').upper()
    reason = (data.get('reason') or '').strip() or 'Manual inventory reconciliation'

    batch = query_one("SELECT * FROM medicine_batches WHERE id = ?", (batch_id,))
    if not batch:
        return jsonify({'error': 'Batch not found.'}), 404

    new_qty = int(data.get('new_quantity') if data.get('new_quantity') is not None else batch['available_quantity'])
    if new_qty < 0:
        return jsonify({'error': 'Quantity cannot be negative.'}), 400

    delta = new_qty - int(batch['available_quantity'])
    quarantine_flag = 1 if action_type in ('QUARANTINE', 'DISPOSAL') else int(batch['is_quarantined'])
    if action_type == 'DISPOSAL':
        new_qty = 0
        delta = -int(batch['available_quantity'])

    with transaction() as conn:
        execute(
            "UPDATE medicine_batches SET available_quantity = ?, is_quarantined = ? WHERE id = ?",
            (new_qty, quarantine_flag, batch_id),
            conn=conn,
        )
        execute(
            """
            INSERT INTO inventory_transactions
            (branch_id, medicine_id, batch_id, tx_type, quantity_delta, quantity_after, reason, reference_no, performed_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                batch['branch_id'],
                batch['medicine_id'],
                batch_id,
                action_type if action_type in ('ADJUSTMENT', 'QUARANTINE', 'DISPOSAL') else 'ADJUSTMENT',
                delta,
                new_qty,
                reason,
                data.get('reference_no') or f'ADJ-{batch_id}',
                g.current_user['id'],
            ),
            conn=conn,
        )
        sync_expiry_statuses_and_alerts(conn)
        log_audit('BATCH_ADJUSTED', 'batch', batch_id, f'{action_type}: qty={new_qty} ({reason})', conn=conn)

    return jsonify({'batch': query_one("SELECT * FROM medicine_batches WHERE id = ?", (batch_id,))})


@inventory_bp.route('/inventory/transactions', methods=['GET'])
@require_auth
def get_transactions():
    branch_id = request.args.get('branch_id')
    limit = min(int(request.args.get('limit', 150)), 500)
    where = ["1=1"]
    params = []
    if branch_id and branch_id != 'all':
        where.append("t.branch_id = ?")
        params.append(int(branch_id))
    params.append(limit)

    rows = query_all(
        f"""
        SELECT t.*, m.name AS medicine_name, b.batch_number, br.name AS branch_name, u.full_name AS performed_by_name
        FROM inventory_transactions t
        JOIN medicines m ON t.medicine_id = m.id
        JOIN medicine_batches b ON t.batch_id = b.id
        JOIN pharmacy_branches br ON t.branch_id = br.id
        LEFT JOIN users u ON t.performed_by = u.id
        WHERE {' AND '.join(where)}
        ORDER BY t.id DESC
        LIMIT ?
        """,
        params,
    )
    return jsonify({'transactions': rows})


@inventory_bp.route('/inventory/export-csv', methods=['GET'])
@require_auth
def export_inventory_csv():
    _sync_inventory()
    rows = query_all(
        """
        SELECT m.id AS medicine_id, m.name, m.generic_name, m.category, m.manufacturer,
               m.dosage_form, m.unit, m.storage_requirements, m.reorder_level, m.barcode,
               br.code AS branch_code, s.name AS supplier_name,
               b.batch_number, b.batch_barcode, b.manufacturing_date, b.expiry_date,
               b.available_quantity, b.purchase_price, b.selling_price, b.stock_status
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        JOIN pharmacy_branches br ON b.branch_id = br.id
        LEFT JOIN suppliers s ON b.supplier_id = s.id
        WHERE m.is_active = 1
        ORDER BY m.name ASC, b.expiry_date ASC
        """
    )
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([
        'medicine_id', 'name', 'generic_name', 'category', 'manufacturer',
        'dosage_form', 'unit', 'storage_requirements', 'reorder_level', 'barcode',
        'branch_code', 'supplier_name', 'batch_number', 'batch_barcode',
        'manufacturing_date', 'expiry_date', 'available_quantity',
        'purchase_price', 'selling_price', 'stock_status',
    ])
    for r in rows:
        writer.writerow([r[k] for k in [
            'medicine_id', 'name', 'generic_name', 'category', 'manufacturer',
            'dosage_form', 'unit', 'storage_requirements', 'reorder_level', 'barcode',
            'branch_code', 'supplier_name', 'batch_number', 'batch_barcode',
            'manufacturing_date', 'expiry_date', 'available_quantity',
            'purchase_price', 'selling_price', 'stock_status',
        ]])
    return Response(
        out.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=medistock_ai_inventory.csv'},
    )


@inventory_bp.route('/inventory/import-csv', methods=['POST'])
@require_role('admin', 'pharmacist')
def import_inventory_csv():
    if 'file' not in request.files:
        return jsonify({'error': 'CSV file is required.'}), 400
    f = request.files['file']
    if not f.filename.lower().endswith('.csv'):
        return jsonify({'error': 'Only .csv files are supported.'}), 400

    content = f.read().decode('utf-8-sig', errors='replace')
    reader = csv.DictReader(io.StringIO(content))
    imported_meds = 0
    imported_batches = 0
    skipped = []

    with transaction() as conn:
        for idx, row in enumerate(reader, start=2):
            try:
                name = (row.get('name') or '').strip()
                generic = (row.get('generic_name') or name).strip()
                category = (row.get('category') or 'General').strip()
                manufacturer = (row.get('manufacturer') or 'Unknown').strip()
                if not name:
                    raise ValueError('Missing medicine name')

                med = query_one("SELECT id FROM medicines WHERE LOWER(name) = LOWER(?) AND is_active = 1", (name,), conn=conn)
                if not med:
                    med_id, _ = execute(
                        """
                        INSERT INTO medicines (name, generic_name, category, manufacturer, dosage_form, unit, reorder_level, barcode)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            name,
                            generic,
                            category,
                            manufacturer,
                            (row.get('dosage_form') or 'Tablets').strip(),
                            (row.get('unit') or 'Tablets').strip(),
                            int(row.get('reorder_level') or 30),
                            (row.get('barcode') or '').strip() or None,
                        ),
                        conn=conn,
                    )
                    imported_meds += 1
                else:
                    med_id = med['id']

                batch_num = (row.get('batch_number') or '').strip()
                exp_date = (row.get('expiry_date') or '').strip()
                if batch_num and exp_date:
                    branch = query_one(
                        "SELECT id FROM pharmacy_branches WHERE code = ?",
                        ((row.get('branch_code') or 'BR-MAIN').strip(),),
                        conn=conn,
                    )
                    _insert_batch_internal(
                        conn,
                        med_id,
                        {
                            'branch_id': branch['id'] if branch else 1,
                            'batch_number': batch_num,
                            'manufacturing_date': (row.get('manufacturing_date') or date.today().strftime('%Y-%m-%d')).strip(),
                            'expiry_date': exp_date,
                            'available_quantity': int(row.get('available_quantity') or 0),
                            'purchase_price': float(row.get('purchase_price') or 10.0),
                            'selling_price': float(row.get('selling_price') or 15.0),
                        },
                        g.current_user,
                    )
                    imported_batches += 1
            except Exception as ex:
                skipped.append({'row': idx, 'error': str(ex)})

        log_audit('CSV_IMPORT', 'inventory', None, f'Imported {imported_meds} meds, {imported_batches} batches', conn=conn)

    return jsonify({
        'imported_medicines': imported_meds,
        'imported_batches': imported_batches,
        'skipped': skipped,
    })
