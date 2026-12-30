"""
Expiry Alerts & Automatic Quarantine Engine.
Runs dynamically whenever inventory is accessed or billing occurs.
"""

from datetime import date, datetime
from backend.db import query_all, execute


ALERT_TIERS = [
    ('EXPIRED', -1, 0),
    ('7_DAYS', 0, 7),
    ('15_DAYS', 8, 15),
    ('30_DAYS', 16, 30),
    ('60_DAYS', 31, 60),
    ('90_DAYS', 61, 90),
]


def _classify_alert_tier(days_remaining):
    if days_remaining < 0:
        return 'EXPIRED'
    for tier, low, high in ALERT_TIERS:
        if low <= days_remaining <= high:
            return tier
    return None


def sync_expiry_statuses_and_alerts(conn, reference_date=None):
    """
    Re-evaluates batch expiry status, automatically quarantines expired batches,
    and updates expiry_alerts across 90/60/30/15/7/EXPIRED tiers.
    """
    today = reference_date or date.today()
    today_str = today.strftime('%Y-%m-%d')

    batches = query_all(
        """
        SELECT b.id, b.medicine_id, b.branch_id, b.batch_number, b.expiry_date,
               b.available_quantity, b.stock_status, b.is_quarantined,
               m.name AS medicine_name, m.reorder_level
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        WHERE m.is_active = 1
        """,
        conn=conn,
    )

    for b in batches:
        exp_date = datetime.strptime(str(b['expiry_date'])[:10], '%Y-%m-%d').date()
        days_rem = (exp_date - today).days
        qty = int(b['available_quantity'])

        # Determine authoritative stock_status
        new_quarantined = int(b['is_quarantined'])
        if qty == 0:
            new_status = 'DEPLETED'
        elif days_rem < 0:
            new_status = 'EXPIRED'
            new_quarantined = 1
        elif b['is_quarantined']:
            new_status = 'QUARANTINED'
        elif days_rem <= 30:
            new_status = 'NEAR_EXPIRY'
        elif qty < int(b['reorder_level']):
            new_status = 'LOW_STOCK'
        else:
            new_status = 'ACTIVE'

        if new_status != b['stock_status'] or new_quarantined != int(b['is_quarantined']):
            execute(
                "UPDATE medicine_batches SET stock_status = ?, is_quarantined = ? WHERE id = ?",
                (new_status, new_quarantined, b['id']),
                conn=conn,
            )
            if days_rem < 0 and not b['is_quarantined'] and qty > 0:
                execute(
                    """
                    INSERT INTO inventory_transactions
                    (branch_id, medicine_id, batch_id, tx_type, quantity_delta, quantity_after, reason, reference_no)
                    VALUES (?, ?, ?, 'QUARANTINE', 0, ?, ?, ?)
                    """,
                    (
                        b['branch_id'],
                        b['medicine_id'],
                        b['id'],
                        qty,
                        f'Auto-quarantined expired batch {b["batch_number"]} (Expired {today_str})',
                        f'AUTO-Q-{b["id"]}',
                    ),
                    conn=conn,
                )

        # Generate expiry alert for non-depleted batches within 90 days or expired
        if qty > 0:
            tier = _classify_alert_tier(days_rem)
            if tier:
                if tier == 'EXPIRED':
                    msg = f"{b['medicine_name']} (Batch {b['batch_number']}) expired {abs(days_rem)} day(s) ago with {qty} units quarantined."
                else:
                    msg = f"{b['medicine_name']} (Batch {b['batch_number']}) expires in {days_rem} day(s) ({qty} units remaining)."
                execute(
                    """
                    INSERT INTO expiry_alerts (batch_id, branch_id, alert_tier, days_to_expiry, message)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(batch_id, alert_tier) DO UPDATE SET
                        days_to_expiry = excluded.days_to_expiry,
                        message = excluded.message
                    """,
                    (b['id'], b['branch_id'], tier, days_rem, msg),
                    conn=conn,
                )
