"""
Expiry Alerts & Quarantine Notification Center Routes (Phase 2 & 6).
Supports 90/60/30/15/7 day and Expired alerts, acknowledgement, and quarantine status.
"""

from flask import Blueprint, request, jsonify, g
from backend.db import query_all, query_one, execute, transaction
from backend.auth import require_auth, require_role, log_audit
from backend.engines.alert_engine import sync_expiry_statuses_and_alerts

alerts_bp = Blueprint('ai_alerts', __name__, url_prefix='/api/alerts')


@alerts_bp.route('', methods=['GET'])
@require_auth
def get_alerts():
    branch_id = request.args.get('branch_id')
    tier = (request.args.get('tier') or '').strip().upper()
    with transaction() as conn:
        sync_expiry_statuses_and_alerts(conn)

    where = ["b.available_quantity > 0", "m.is_active = 1"]
    params = []
    if branch_id and branch_id != 'all':
        where.append("ea.branch_id = ?")
        params.append(int(branch_id))
    if tier:
        where.append("ea.alert_tier = ?")
        params.append(tier)

    rows = query_all(
        f"""
        SELECT ea.*, b.batch_number, b.expiry_date, b.available_quantity, b.purchase_price,
               b.is_quarantined, b.stock_status,
               m.name AS medicine_name, m.unit, br.name AS branch_name,
               s.name AS supplier_name, COALESCE(s.return_window_days, 45) AS return_window_days,
               u.full_name AS acknowledged_by_name
        FROM expiry_alerts ea
        JOIN medicine_batches b ON ea.batch_id = b.id
        JOIN medicines m ON b.medicine_id = m.id
        JOIN pharmacy_branches br ON ea.branch_id = br.id
        LEFT JOIN suppliers s ON b.supplier_id = s.id
        LEFT JOIN users u ON ea.acknowledged_by = u.id
        WHERE {' AND '.join(where)}
        ORDER BY ea.days_to_expiry ASC
        """,
        params,
    )

    tier_counts = {'EXPIRED': 0, '7_DAYS': 0, '15_DAYS': 0, '30_DAYS': 0, '60_DAYS': 0, '90_DAYS': 0}
    unacknowledged = 0
    for r in rows:
        t = r['alert_tier']
        if t in tier_counts:
            tier_counts[t] += 1
        if not r['is_acknowledged']:
            unacknowledged += 1

    quarantined = query_all(
        """
        SELECT b.*, m.name AS medicine_name, m.unit, br.name AS branch_name
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        JOIN pharmacy_branches br ON b.branch_id = br.id
        WHERE (b.is_quarantined = 1 OR b.expiry_date < date('now')) AND b.available_quantity > 0
        ORDER BY b.expiry_date ASC
        """
    )

    return jsonify({
        'alerts': rows,
        'tier_counts': tier_counts,
        'unacknowledged_count': unacknowledged,
        'quarantined_batches': quarantined,
    })


@alerts_bp.route('/<int:alert_id>/acknowledge', methods=['POST'])
@require_role('admin', 'pharmacist')
def acknowledge_alert(alert_id):
    row = query_one("SELECT id FROM expiry_alerts WHERE id = ?", (alert_id,))
    if not row:
        return jsonify({'error': 'Alert not found.'}), 404
    with transaction() as conn:
        execute(
            "UPDATE expiry_alerts SET is_acknowledged = 1, acknowledged_by = ?, acknowledged_at = CURRENT_TIMESTAMP WHERE id = ?",
            (g.current_user['id'], alert_id),
            conn=conn,
        )
        log_audit('ALERT_ACKNOWLEDGED', 'expiry_alert', alert_id, 'Alert acknowledged', conn=conn)
    return jsonify({'id': alert_id, 'is_acknowledged': 1})
