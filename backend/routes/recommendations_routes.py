"""
Smart Recommendation Engine Routes (Phase 5 & 6).
All inventory/financial interventions require explicit Admin approval.
"""

from datetime import date
from flask import Blueprint, request, jsonify, g
from backend.db import query_all, query_one, execute, transaction
from backend.auth import require_auth, require_role, log_audit
from backend.engines.recommendation_engine import generate_smart_recommendations
from backend.ml.expiry_risk import compute_predictive_expiry_risks

rec_bp = Blueprint('ai_recommendations', __name__, url_prefix='/api/recommendations')


@rec_bp.route('', methods=['GET'])
@require_auth
def list_recommendations():
    branch_id = request.args.get('branch_id')
    action_type = (request.args.get('action_type') or '').strip().upper()
    status = (request.args.get('status') or '').strip().upper()

    where = ["m.is_active = 1"]
    params = []
    if branch_id and branch_id != 'all':
        where.append("rec.branch_id = ?")
        params.append(int(branch_id))
    if action_type:
        where.append("rec.action_type = ?")
        params.append(action_type)
    if status:
        where.append("rec.status = ?")
        params.append(status)

    rows = query_all(
        f"""
        SELECT rec.*, m.name AS medicine_name, m.category,
               b.batch_number, b.expiry_date,
               br.name AS branch_name,
               tbr.name AS target_branch_name,
               u.full_name AS reviewed_by_name
        FROM recommendations rec
        JOIN medicines m ON rec.medicine_id = m.id
        LEFT JOIN medicine_batches b ON rec.batch_id = b.id
        JOIN pharmacy_branches br ON rec.branch_id = br.id
        LEFT JOIN pharmacy_branches tbr ON rec.target_branch_id = tbr.id
        LEFT JOIN users u ON rec.reviewed_by = u.id
        WHERE {' AND '.join(where)}
        ORDER BY
            CASE rec.status WHEN 'PENDING' THEN 0 ELSE 1 END,
            CASE rec.priority WHEN 'CRITICAL' THEN 0 WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END,
            rec.estimated_recoverable_value DESC
        """,
        params,
    )
    return jsonify({'recommendations': rows})


@rec_bp.route('/refresh', methods=['POST'])
@require_role('admin')
def refresh_recommendations():
    with transaction() as conn:
        compute_predictive_expiry_risks(conn)
        cnt = generate_smart_recommendations(conn)
        log_audit('RECOMMENDATIONS_REFRESHED', 'recommendations', None, f'Generated {cnt} pending recommendations', conn=conn)
    return jsonify({'generated': cnt})


@rec_bp.route('/<int:rec_id>/decision', methods=['POST'])
@require_role('admin')
def decide_recommendation(rec_id):
    data = request.get_json(silent=True) or {}
    decision = (data.get('decision') or '').upper()
    if decision not in ('APPROVED', 'REJECTED'):
        return jsonify({'error': 'Decision must be APPROVED or REJECTED.'}), 400

    rec = query_one("SELECT * FROM recommendations WHERE id = ?", (rec_id,))
    if not rec:
        return jsonify({'error': 'Recommendation not found.'}), 404
    if rec['status'] != 'PENDING':
        return jsonify({'error': f'Recommendation already {rec["status"]}.'}), 400

    with transaction() as conn:
        execute(
            "UPDATE recommendations SET status = ?, reviewed_by = ?, reviewed_at = CURRENT_TIMESTAMP WHERE id = ?",
            (decision, g.current_user['id'], rec_id),
            conn=conn,
        )

        # If approved, create downstream workflow ticket (still traceable & safe)
        if decision == 'APPROVED':
            if rec['action_type'] == 'STOCK_REDISTRIBUTION' and rec['batch_id'] and rec['target_branch_id']:
                cnt = query_one("SELECT COUNT(*) AS c FROM stock_transfers", conn=conn)['c']
                t_no = f"TRF-{date.today().strftime('%Y%m')}-{cnt + 1:04d}"
                execute(
                    """
                    INSERT INTO stock_transfers
                    (transfer_no, medicine_id, source_batch_id, source_branch_id, dest_branch_id, quantity, transfer_days,
                     estimated_wastage_avoided, priority, status, requested_by, notes)
                    VALUES (?, ?, ?, ?, ?, ?, 2, ?, ?, 'PENDING', ?, ?)
                    """,
                    (
                        t_no, rec['medicine_id'], rec['batch_id'], rec['branch_id'], rec['target_branch_id'],
                        rec['recommended_qty'], rec['estimated_recoverable_value'], rec['priority'],
                        g.current_user['id'], f'Created from Smart Recommendation #{rec_id}',
                    ),
                    conn=conn,
                )
            elif rec['action_type'] == 'SUPPLIER_RETURN' and rec['batch_id']:
                b = query_one("SELECT supplier_id FROM medicine_batches WHERE id = ?", (rec['batch_id'],), conn=conn)
                if b and b['supplier_id']:
                    cnt = query_one("SELECT COUNT(*) AS c FROM supplier_returns", conn=conn)['c']
                    r_no = f"RET-{date.today().strftime('%Y%m')}-{cnt + 1:04d}"
                    execute(
                        """
                        INSERT INTO supplier_returns
                        (return_no, batch_id, supplier_id, branch_id, quantity, estimated_credit, reason, deadline_date, status, requested_by)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?)
                        """,
                        (
                            r_no, rec['batch_id'], b['supplier_id'], rec['branch_id'], rec['recommended_qty'],
                            rec['estimated_recoverable_value'], rec['reason'], rec['suggested_deadline'], g.current_user['id'],
                        ),
                        conn=conn,
                    )
            elif rec['action_type'] == 'QUARANTINE' and rec['batch_id']:
                execute(
                    "UPDATE medicine_batches SET is_quarantined = 1, stock_status = 'QUARANTINED' WHERE id = ?",
                    (rec['batch_id'],),
                    conn=conn,
                )

        log_audit('RECOMMENDATION_DECISION', 'recommendation', rec_id, f'{decision} {rec["action_type"]}', conn=conn)

    return jsonify({'id': rec_id, 'status': decision})
