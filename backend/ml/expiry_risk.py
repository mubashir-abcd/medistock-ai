"""
Predictive Expiry Risk Engine (Phase 5) — Central Innovation of MediStock AI.
Simulates sequential FEFO demand allocation across multiple batches of the same
medicine at each branch so predicted demand is NEVER double-counted.
"""

from datetime import date, datetime
from backend.config import Config
from backend.db import query_all, query_one, execute
from backend.ml.forecasting import forecast_medicine_demand_recursive, load_trained_bundle


def classify_risk_level(risk_pct, days_remaining, thresholds=None):
    t = thresholds or Config.RISK_THRESHOLDS
    if days_remaining < 0:
        return 'EXPIRED'
    if risk_pct <= t['low_max']:
        return 'LOW'
    if risk_pct <= t['moderate_max']:
        return 'MODERATE'
    if risk_pct <= t['high_max']:
        return 'HIGH'
    return 'CRITICAL'


def compute_predictive_expiry_risks(conn, thresholds=None, reference_date=None):
    """
    Computes dynamic batch-level expiry risk predictions using FEFO demand allocation.
    """
    today = reference_date or date.today()
    t = thresholds or Config.RISK_THRESHOLDS

    # Load persisted 30-day daily average forecasts keyed by (medicine_id, branch_id)
    fc_rows = query_all(
        """
        SELECT medicine_id, branch_id, daily_avg_qty
        FROM demand_forecasts
        WHERE horizon_days = 30
        """,
        conn=conn,
    )
    daily_demand_map = {(r['medicine_id'], r['branch_id']): float(r['daily_avg_qty']) for r in fc_rows}
    bundle = None

    batches = query_all(
        """
        SELECT b.*, m.name AS medicine_name, m.reorder_level
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        WHERE m.is_active = 1 AND b.available_quantity > 0
        ORDER BY b.medicine_id ASC, b.branch_id ASC, b.expiry_date ASC, b.id ASC
        """,
        conn=conn,
    )

    # Group batches by (medicine_id, branch_id)
    grouped = {}
    for b in batches:
        grouped.setdefault((b['medicine_id'], b['branch_id']), []).append(b)

    execute("DELETE FROM risk_predictions", conn=conn)
    computed_count = 0

    for (med_id, br_id), group_batches in grouped.items():
        if (med_id, br_id) not in daily_demand_map:
            if bundle is None:
                bundle = load_trained_bundle()
            fc = forecast_medicine_demand_recursive(conn, med_id, br_id, horizon_days=30, bundle=bundle)
            daily_demand_map[(med_id, br_id)] = float(fc['daily_avg_qty'])

        daily_rate = max(0.0, daily_demand_map[(med_id, br_id)])
        cumulative_days_consumed = 0.0

        for b in group_batches:
            avail = int(b['available_quantity'])
            exp_dt = datetime.strptime(str(b['expiry_date'])[:10], '%Y-%m-%d').date()
            days_rem = (exp_dt - today).days
            p_price = float(b['purchase_price'])

            if avail <= 0:
                continue

            if days_rem < 0 or b['is_quarantined']:
                forecast_before_exp = 0.0
                expected_sold = 0.0
                unsold = float(avail)
                risk_pct = 100.0
                risk_lvl = 'EXPIRED' if days_rem < 0 else 'CRITICAL'
            else:
                # Total forecast demand before this batch's expiry (starting from today)
                forecast_before_exp = round(daily_rate * days_rem, 2)
                # Sequential FEFO: earlier batches consume demand days first!
                effective_selling_days = max(0.0, float(days_rem) - cumulative_days_consumed)
                allocatable_demand = daily_rate * effective_selling_days
                expected_sold = round(min(float(avail), allocatable_demand), 2)
                if daily_rate > 1e-6 and expected_sold > 0:
                    cumulative_days_consumed += expected_sold / daily_rate

                unsold = round(max(0.0, float(avail) - expected_sold), 2)
                risk_pct = round((unsold / float(avail)) * 100.0, 2)
                risk_lvl = classify_risk_level(risk_pct, days_rem, t)

            loss = round(unsold * p_price, 2)

            execute(
                """
                INSERT INTO risk_predictions
                (batch_id, branch_id, days_remaining, available_quantity, forecast_demand_before_expiry,
                 expected_allocated_sales, predicted_unsold_qty, expiry_risk_pct, risk_level, potential_financial_loss)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (b['id'], br_id, days_rem, avail, forecast_before_exp, expected_sold, unsold, risk_pct, risk_lvl, loss),
                conn=conn,
            )
            computed_count += 1

    return computed_count
