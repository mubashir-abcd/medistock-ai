"""
Explainable Intelligent Recommendation Engine (Phase 5 & Phase 6).
Combines ML forecasts, predictive expiry risk, supplier return policies, and
multi-branch demand imbalances to propose actionable, human-approved interventions:
  - QUARANTINE
  - SUPPLIER_RETURN
  - STOCK_REDISTRIBUTION
  - SMART_RESTOCKING
  - PURCHASE_REDUCTION
Never executes inventory/financial mutations automatically without authorization.
"""

import math
from datetime import date, timedelta
from backend.db import query_all, query_one, execute


def generate_smart_recommendations(conn, reference_date=None):
    today = reference_date or date.today()
    transfer_days = 2

    # Refresh only pending recommendations; keep approved/rejected/executed history
    execute("DELETE FROM recommendations WHERE status = 'PENDING'", conn=conn)

    # Load forecast 30d daily averages
    fc_rows = query_all("SELECT medicine_id, branch_id, daily_avg_qty FROM demand_forecasts WHERE horizon_days = 30", conn=conn)
    demand_map = {(r['medicine_id'], r['branch_id']): float(r['daily_avg_qty']) for r in fc_rows}

    # Load usable stock per (medicine, branch)
    stock_rows = query_all(
        """
        SELECT medicine_id, branch_id, COALESCE(SUM(available_quantity), 0) AS usable_qty
        FROM medicine_batches
        WHERE is_quarantined = 0 AND expiry_date >= date('now')
        GROUP BY medicine_id, branch_id
        """,
        conn=conn,
    )
    usable_map = {(r['medicine_id'], r['branch_id']): int(r['usable_qty']) for r in stock_rows}

    # Load all risk predictions joined with batch, medicine, supplier, branch
    risks = query_all(
        """
        SELECT rp.*, b.medicine_id, b.supplier_id, b.batch_number, b.expiry_date, b.purchase_price, b.selling_price, b.is_quarantined,
               m.name AS medicine_name, m.storage_requirements, m.reorder_level,
               s.name AS supplier_name, COALESCE(s.return_window_days, 45) AS return_window_days,
               COALESCE(s.lead_time_days, 5) AS lead_time_days,
               br.name AS branch_name
        FROM risk_predictions rp
        JOIN medicine_batches b ON rp.batch_id = b.id
        JOIN medicines m ON b.medicine_id = m.id
        JOIN pharmacy_branches br ON rp.branch_id = br.id
        LEFT JOIN suppliers s ON b.supplier_id = s.id
        ORDER BY rp.potential_financial_loss DESC
        """,
        conn=conn,
    )

    branches = query_all("SELECT * FROM pharmacy_branches WHERE is_active = 1", conn=conn)
    created = 0

    for r in risks:
        med_id = r['medicine_id']
        br_id = r['branch_id']
        days_rem = int(r['days_remaining'])
        unsold = int(round(float(r['predicted_unsold_qty'])))
        p_price = float(r['purchase_price'])
        ret_window = int(r['return_window_days'])

        # Avoid duplicate pending/approved actions on same batch
        already_handled = query_one(
            "SELECT id FROM recommendations WHERE batch_id = ? AND status IN ('APPROVED', 'EXECUTED')",
            (r['batch_id'],),
            conn=conn,
        )
        if already_handled:
            continue

        # 1. QUARANTINE for expired stock
        if days_rem < 0 and int(r['available_quantity']) > 0:
            execute(
                """
                INSERT INTO recommendations
                (medicine_id, batch_id, branch_id, action_type, recommended_qty, reason, estimated_recoverable_value, priority, suggested_deadline)
                VALUES (?, ?, ?, 'QUARANTINE', ?, ?, 0.0, 'CRITICAL', ?)
                """,
                (
                    med_id, r['batch_id'], br_id, int(r['available_quantity']),
                    f"Batch {r['batch_number']} at {r['branch_name']} expired {abs(days_rem)} day(s) ago. Quarantine & schedule biomedical disposal.",
                    today.strftime('%Y-%m-%d'),
                ),
                conn=conn,
            )
            created += 1
            continue

        if unsold < 5:
            continue

        # 2. STOCK REDISTRIBUTION check across branches
        best_transfer = None
        if days_rem > transfer_days + 7:
            for dest in branches:
                if dest['id'] == br_id:
                    continue
                dest_daily = demand_map.get((med_id, dest['id']), 0.0)
                dest_usable = usable_map.get((med_id, dest['id']), 0)
                dest_horizon_days = max(0, days_rem - transfer_days)
                dest_capacity_before_exp = dest_daily * dest_horizon_days
                dest_net_need = max(0.0, dest_capacity_before_exp - dest_usable)
                if dest_net_need >= 8 and dest_daily > demand_map.get((med_id, br_id), 0.0):
                    xfer_qty = int(min(unsold, math.floor(dest_net_need)))
                    if xfer_qty >= 5:
                        saved_val = round(xfer_qty * p_price, 2)
                        if not best_transfer or saved_val > best_transfer['saved_val']:
                            best_transfer = {
                                'dest_id': dest['id'],
                                'dest_name': dest['name'],
                                'qty': xfer_qty,
                                'saved_val': saved_val,
                                'dest_daily': round(dest_daily, 2),
                                'dest_usable': dest_usable,
                            }

        if best_transfer:
            deadline = (today + timedelta(days=max(1, min(7, days_rem - transfer_days - 3)))).strftime('%Y-%m-%d')
            prio = 'CRITICAL' if r['risk_level'] == 'CRITICAL' else ('HIGH' if r['risk_level'] == 'HIGH' else 'MEDIUM')
            execute(
                """
                INSERT INTO recommendations
                (medicine_id, batch_id, branch_id, target_branch_id, action_type, recommended_qty, reason, estimated_recoverable_value, priority, suggested_deadline)
                VALUES (?, ?, ?, ?, 'STOCK_REDISTRIBUTION', ?, ?, ?, ?, ?)
                """,
                (
                    med_id, r['batch_id'], br_id, best_transfer['dest_id'], best_transfer['qty'],
                    (
                        f"Excess stock at {r['branch_name']} ({unsold} predicted unsold units, {days_rem}d shelf life). "
                        f"{best_transfer['dest_name']} has only {best_transfer['dest_usable']} units vs {best_transfer['dest_daily']}/day demand "
                        f"and can absorb {best_transfer['qty']} units after {transfer_days}-day transit ({r['storage_requirements']})."
                    ),
                    best_transfer['saved_val'], prio, deadline,
                ),
                conn=conn,
            )
            created += 1
            continue

        # 3. SUPPLIER RETURN if eligible within supplier return policy
        if r['supplier_id'] and days_rem >= ret_window:
            deadline_dt = today + timedelta(days=max(1, days_rem - ret_window))
            credit_val = round(unsold * p_price * 0.90, 2)
            prio = 'HIGH' if (days_rem - ret_window) <= 14 or r['risk_level'] in ('HIGH', 'CRITICAL') else 'MEDIUM'
            execute(
                """
                INSERT INTO recommendations
                (medicine_id, batch_id, branch_id, action_type, recommended_qty, reason, estimated_recoverable_value, priority, suggested_deadline)
                VALUES (?, ?, ?, 'SUPPLIER_RETURN', ?, ?, ?, ?, ?)
                """,
                (
                    med_id, r['batch_id'], br_id, unsold,
                    (
                        f"Batch {r['batch_number']} has {unsold} predicted unsold units ({r['expiry_risk_pct']}% risk). "
                        f"Eligible under {r['supplier_name']}'s {ret_window}-day pre-expiry return policy before {deadline_dt.strftime('%Y-%m-%d')}."
                    ),
                    credit_val, prio, deadline_dt.strftime('%Y-%m-%d'),
                ),
                conn=conn,
            )
            created += 1
            continue

        # 4. PURCHASE REDUCTION if risk is high/moderate and still ordering/stocked heavily
        if r['risk_level'] in ('MODERATE', 'HIGH', 'CRITICAL'):
            execute(
                """
                INSERT INTO recommendations
                (medicine_id, batch_id, branch_id, action_type, recommended_qty, reason, estimated_recoverable_value, priority, suggested_deadline)
                VALUES (?, ?, ?, 'PURCHASE_REDUCTION', ?, ?, ?, ?, ?)
                """,
                (
                    med_id, r['batch_id'], br_id, unsold,
                    f"Slow turnover on {r['medicine_name']} at {r['branch_name']} ({unsold} excess units projected). Pause/reduce new purchase orders until stock normalizes.",
                    round(unsold * p_price * 0.5, 2), 'MEDIUM', (today + timedelta(days=7)).strftime('%Y-%m-%d'),
                ),
                conn=conn,
            )
            created += 1

    # 5. SMART RESTOCKING per (medicine, branch) when usable stock is below safety + lead time demand
    meds = query_all("SELECT id, name, reorder_level FROM medicines WHERE is_active = 1", conn=conn)
    for m in meds:
        for br in branches:
            usable = usable_map.get((m['id'], br['id']), 0)
            daily_d = demand_map.get((m['id'], br['id']), 0.0)
            lead_days = 5
            safety_stock = max(int(m['reorder_level']), int(math.ceil(daily_d * (lead_days + 10))))
            if usable < safety_stock:
                target_30d = int(math.ceil(daily_d * (30 + lead_days)))
                rec_qty = max(10, target_30d - usable)
                prio = 'CRITICAL' if usable == 0 else ('HIGH' if usable < m['reorder_level'] // 2 else 'MEDIUM')
                execute(
                    """
                    INSERT INTO recommendations
                    (medicine_id, batch_id, branch_id, action_type, recommended_qty, reason, estimated_recoverable_value, priority, suggested_deadline)
                    VALUES (?, NULL, ?, 'SMART_RESTOCKING', ?, ?, 0.0, ?, ?)
                    """,
                    (
                        m['id'], br['id'], rec_qty,
                        f"Usable stock at {br['name']} is {usable} units, below safety target ({safety_stock} units for {daily_d:.1f}/day ML forecast + {lead_days}d supplier lead time).",
                        prio, (today + timedelta(days=3)).strftime('%Y-%m-%d'),
                    ),
                    conn=conn,
                )
                created += 1

    return created
