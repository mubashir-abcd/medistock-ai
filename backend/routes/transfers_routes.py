"""
Multi-Branch Stock Redistribution & Supplier Returns Routes (Phase 6).
Supports transfer requests, Admin approval, atomic transfer execution between branches,
rejection, and supplier return approvals.
"""

from datetime import date
from flask import Blueprint, request, jsonify, g
from backend.db import query_all, query_one, execute, transaction
from backend.auth import require_auth, require_role, log_audit
from backend.engines.alert_engine import sync_expiry_statuses_and_alerts

transfers_bp = Blueprint('ai_transfers', __name__, url_prefix='/api')


@transfers_bp.route('/transfers', methods=['GET'])
@require_auth
def list_transfers():
    rows = query_all(
        """
        SELECT st.*, m.name AS medicine_name, m.storage_requirements, m.unit,
               b.batch_number, b.expiry_date,
               CAST(julianday(b.expiry_date) - julianday(date('now')) AS INTEGER) AS days_remaining,
               sb.name AS source_branch_name, db.name AS dest_branch_name,
               req.full_name AS requested_by_name, app.full_name AS approved_by_name
        FROM stock_transfers st
        JOIN medicines m ON st.medicine_id = m.id
        JOIN medicine_batches b ON st.source_batch_id = b.id
        JOIN pharmacy_branches sb ON st.source_branch_id = sb.id
        JOIN pharmacy_branches db ON st.dest_branch_id = db.id
        LEFT JOIN users req ON st.requested_by = req.id
        LEFT JOIN users app ON st.approved_by = app.id
        ORDER BY st.id DESC
        """
    )
    return jsonify({'transfers': rows})


@transfers_bp.route('/transfers', methods=['POST'])
@require_role('admin', 'pharmacist')
def create_transfer():
    data = request.get_json(silent=True) or {}
    source_batch_id = int(data['source_batch_id'])
    dest_branch_id = int(data['dest_branch_id'])
    qty = int(data['quantity'])
    transfer_days = int(data.get('transfer_days') or 2)

    batch = query_one(
        """
        SELECT b.*, CAST(julianday(b.expiry_date) - julianday(date('now')) AS INTEGER) AS days_remaining
        FROM medicine_batches b WHERE b.id = ?
        """,
        (source_batch_id,),
    )
    if not batch:
        return jsonify({'error': 'Source batch not found.'}), 404
    if batch['branch_id'] == dest_branch_id:
        return jsonify({'error': 'Source and destination branches must differ.'}), 400
    if batch['is_quarantined'] or batch['days_remaining'] <= transfer_days + 2:
        return jsonify({'error': 'Batch is expired, quarantined, or has insufficient remaining shelf life for transit.'}), 400
    if qty <= 0 or qty > batch['available_quantity']:
        return jsonify({'error': f'Invalid transfer quantity. Max available: {batch["available_quantity"]}.'}), 400

    saved_val = round(qty * float(batch['purchase_price']), 2)
    with transaction() as conn:
        cnt = query_one("SELECT COUNT(*) AS c FROM stock_transfers", conn=conn)['c']
        t_no = f"TRF-{date.today().strftime('%Y%m')}-{cnt + 1:04d}"
        t_id, _ = execute(
            """
            INSERT INTO stock_transfers
            (transfer_no, medicine_id, source_batch_id, source_branch_id, dest_branch_id, quantity, transfer_days,
             estimated_wastage_avoided, priority, status, requested_by, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?)
            """,
            (
                t_no, batch['medicine_id'], source_batch_id, batch['branch_id'], dest_branch_id, qty,
                transfer_days, saved_val, (data.get('priority') or 'HIGH').upper(), g.current_user['id'],
                (data.get('notes') or 'Manual branch redistribution request').strip(),
            ),
            conn=conn,
        )
        log_audit('TRANSFER_REQUESTED', 'stock_transfer', t_id, f'{t_no}: {qty} units', conn=conn)

    return jsonify({'id': t_id, 'transfer_no': t_no}), 201


@transfers_bp.route('/transfers/<int:transfer_id>/decision', methods=['POST'])
@require_role('admin')
def decide_transfer(transfer_id):
    data = request.get_json(silent=True) or {}
    decision = (data.get('decision') or '').upper()
    if decision not in ('APPROVED', 'REJECTED'):
        return jsonify({'error': 'Decision must be APPROVED or REJECTED.'}), 400

    trf = query_one("SELECT * FROM stock_transfers WHERE id = ?", (transfer_id,))
    if not trf:
        return jsonify({'error': 'Transfer not found.'}), 404
    if trf['status'] != 'PENDING':
        return jsonify({'error': f'Transfer is already {trf["status"]}.'}), 400

    with transaction() as conn:
        if decision == 'REJECTED':
            execute(
                "UPDATE stock_transfers SET status = 'REJECTED', approved_by = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (g.current_user['id'], transfer_id),
                conn=conn,
            )
            log_audit('TRANSFER_REJECTED', 'stock_transfer', transfer_id, trf['transfer_no'], conn=conn)
            return jsonify({'id': transfer_id, 'status': 'REJECTED'})

        # Execute atomic transfer on approval
        src_batch = query_one("SELECT * FROM medicine_batches WHERE id = ?", (trf['source_batch_id'],), conn=conn)
        if not src_batch or src_batch['available_quantity'] < trf['quantity']:
            raise ValueError('Insufficient stock in source batch to execute approved transfer.')

        new_src_qty = int(src_batch['available_quantity']) - int(trf['quantity'])
        execute("UPDATE medicine_batches SET available_quantity = ? WHERE id = ?", (new_src_qty, src_batch['id']), conn=conn)
        execute(
            """
            INSERT INTO inventory_transactions
            (branch_id, medicine_id, batch_id, tx_type, quantity_delta, quantity_after, reason, reference_no, performed_by)
            VALUES (?, ?, ?, 'TRANSFER_OUT', ?, ?, ?, ?, ?)
            """,
            (trf['source_branch_id'], trf['medicine_id'], src_batch['id'], -trf['quantity'], new_src_qty,
             f'Redistributed to Branch #{trf["dest_branch_id"]}', trf['transfer_no'], g.current_user['id']),
            conn=conn,
        )

        # Merge or create destination batch
        dest_batch = query_one(
            "SELECT * FROM medicine_batches WHERE medicine_id = ? AND branch_id = ? AND batch_number = ?",
            (trf['medicine_id'], trf['dest_branch_id'], src_batch['batch_number']),
            conn=conn,
        )
        if dest_batch:
            dest_new_qty = int(dest_batch['available_quantity']) + int(trf['quantity'])
            execute("UPDATE medicine_batches SET available_quantity = ? WHERE id = ?", (dest_new_qty, dest_batch['id']), conn=conn)
            dest_batch_id = dest_batch['id']
        else:
            dest_new_qty = int(trf['quantity'])
            dest_batch_id, _ = execute(
                """
                INSERT INTO medicine_batches
                (medicine_id, branch_id, supplier_id, batch_number, batch_barcode, manufacturing_date, expiry_date,
                 initial_quantity, available_quantity, purchase_price, selling_price, stock_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')
                """,
                (
                    trf['medicine_id'], trf['dest_branch_id'], src_batch['supplier_id'], src_batch['batch_number'],
                    f"{src_batch['batch_barcode'] or src_batch['batch_number']}-BR{trf['dest_branch_id']}",
                    src_batch['manufacturing_date'], src_batch['expiry_date'], dest_new_qty, dest_new_qty,
                    src_batch['purchase_price'], src_batch['selling_price'],
                ),
                conn=conn,
            )

        execute(
            """
            INSERT INTO inventory_transactions
            (branch_id, medicine_id, batch_id, tx_type, quantity_delta, quantity_after, reason, reference_no, performed_by)
            VALUES (?, ?, ?, 'TRANSFER_IN', ?, ?, ?, ?, ?)
            """,
            (trf['dest_branch_id'], trf['medicine_id'], dest_batch_id, trf['quantity'], dest_new_qty,
             f'Received from Branch #{trf["source_branch_id"]}', trf['transfer_no'], g.current_user['id']),
            conn=conn,
        )

        execute(
            "UPDATE stock_transfers SET status = 'COMPLETED', approved_by = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (g.current_user['id'], transfer_id),
            conn=conn,
        )
        sync_expiry_statuses_and_alerts(conn)
        log_audit('TRANSFER_COMPLETED', 'stock_transfer', transfer_id, f'{trf["transfer_no"]} ({trf["quantity"]} units moved)', conn=conn)

    return jsonify({'id': transfer_id, 'status': 'COMPLETED'})


@transfers_bp.route('/supplier-returns', methods=['GET'])
@require_auth
def list_supplier_returns():
    rows = query_all(
        """
        SELECT sr.*, b.batch_number, b.expiry_date, m.name AS medicine_name,
               s.name AS supplier_name, br.name AS branch_name
        FROM supplier_returns sr
        JOIN medicine_batches b ON sr.batch_id = b.id
        JOIN medicines m ON b.medicine_id = m.id
        JOIN suppliers s ON sr.supplier_id = s.id
        JOIN pharmacy_branches br ON sr.branch_id = br.id
        ORDER BY sr.id DESC
        """
    )
    return jsonify({'supplier_returns': rows})


@transfers_bp.route('/supplier-returns/<int:ret_id>/decision', methods=['POST'])
@require_role('admin')
def decide_supplier_return(ret_id):
    data = request.get_json(silent=True) or {}
    decision = (data.get('decision') or '').upper()
    if decision not in ('APPROVED', 'REJECTED'):
        return jsonify({'error': 'Decision must be APPROVED or REJECTED.'}), 400

    sr = query_one("SELECT * FROM supplier_returns WHERE id = ?", (ret_id,))
    if not sr or sr['status'] != 'PENDING':
        return jsonify({'error': 'Pending supplier return not found.'}), 404

    with transaction() as conn:
        if decision == 'REJECTED':
            execute("UPDATE supplier_returns SET status = 'REJECTED', approved_by = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (g.current_user['id'], ret_id), conn=conn)
            return jsonify({'id': ret_id, 'status': 'REJECTED'})

        batch = query_one("SELECT * FROM medicine_batches WHERE id = ?", (sr['batch_id'],), conn=conn)
        deduct = min(int(sr['quantity']), int(batch['available_quantity']))
        new_qty = int(batch['available_quantity']) - deduct
        execute("UPDATE medicine_batches SET available_quantity = ? WHERE id = ?", (new_qty, batch['id']), conn=conn)
        execute(
            """
            INSERT INTO inventory_transactions
            (branch_id, medicine_id, batch_id, tx_type, quantity_delta, quantity_after, reason, reference_no, performed_by)
            VALUES (?, ?, ?, 'SUPPLIER_RETURN', ?, ?, ?, ?, ?)
            """,
            (sr['branch_id'], batch['medicine_id'], batch['id'], -deduct, new_qty,
             f'Supplier return {sr["return_no"]}', sr['return_no'], g.current_user['id']),
            conn=conn,
        )
        execute("UPDATE supplier_returns SET status = 'COMPLETED', approved_by = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (g.current_user['id'], ret_id), conn=conn)
        sync_expiry_statuses_and_alerts(conn)
        log_audit('SUPPLIER_RETURN_COMPLETED', 'supplier_return', ret_id, f'{sr["return_no"]} ({deduct} units returned)', conn=conn)

    return jsonify({'id': ret_id, 'status': 'COMPLETED'})
