"""
Intelligent Dashboard API Route (Phase 2, 4, 5, 6).
All KPIs and charts are computed dynamically from SQLite + trained ML outputs.
"""

from flask import Blueprint, request, jsonify
from backend.db import query_all, query_one, transaction
from backend.auth import require_auth
from backend.engines.alert_engine import sync_expiry_statuses_and_alerts
from backend.ml.forecasting import load_trained_bundle

dashboard_bp = Blueprint('ai_dashboard', __name__, url_prefix='/api')


@dashboard_bp.route('/dashboard', methods=['GET'])
@require_auth
def get_dashboard():
    branch_id = request.args.get('branch_id')
    b_filter = "AND b.branch_id = ?" if branch_id and branch_id != 'all' else ""
    s_filter = "AND s.branch_id = ?" if branch_id and branch_id != 'all' else ""
    t_filter = "AND t.branch_id = ?" if branch_id and branch_id != 'all' else ""
    b_params = [int(branch_id)] if branch_id and branch_id != 'all' else []

    with transaction() as conn:
        sync_expiry_statuses_and_alerts(conn)

    # 1. Core KPIs
    total_medicines = query_one("SELECT COUNT(*) AS c FROM medicines WHERE is_active = 1")['c']

    stock_stats = query_one(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN b.is_quarantined = 0 AND b.expiry_date >= date('now') THEN b.available_quantity ELSE 0 END), 0) AS total_available_stock,
            COALESCE(SUM(CASE WHEN b.is_quarantined = 0 AND b.expiry_date >= date('now') THEN b.available_quantity * b.purchase_price ELSE 0 END), 0) AS total_inventory_value,
            COALESCE(SUM(CASE WHEN b.expiry_date >= date('now') AND b.expiry_date <= date('now', '+30 day') AND b.available_quantity > 0 THEN 1 ELSE 0 END), 0) AS near_expiry_batches,
            COALESCE(SUM(CASE WHEN b.expiry_date < date('now') AND b.available_quantity > 0 THEN 1 ELSE 0 END), 0) AS expired_batches,
            COALESCE(SUM(CASE WHEN b.expiry_date < date('now') THEN b.available_quantity * b.purchase_price ELSE 0 END), 0) AS actual_expired_loss
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        WHERE m.is_active = 1 {b_filter}
        """,
        b_params,
    )

    low_stock_count = query_one(
        f"""
        SELECT COUNT(*) AS c FROM (
            SELECT m.id, m.reorder_level,
                   COALESCE(SUM(CASE WHEN b.is_quarantined = 0 AND b.expiry_date >= date('now') THEN b.available_quantity ELSE 0 END), 0) AS usable
            FROM medicines m
            LEFT JOIN medicine_batches b ON m.id = b.medicine_id {b_filter}
            WHERE m.is_active = 1
            GROUP BY m.id
            HAVING usable < m.reorder_level
        )
        """,
        b_params,
    )['c']

    # 2. Predictive Expiry Risk KPIs
    risk_stats = query_one(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN rp.days_remaining >= 0 THEN rp.predicted_unsold_qty ELSE 0 END), 0) AS predicted_wastage_units,
            COALESCE(SUM(CASE WHEN rp.days_remaining >= 0 THEN rp.potential_financial_loss ELSE 0 END), 0) AS predicted_financial_loss,
            COALESCE(SUM(CASE WHEN rp.risk_level IN ('HIGH', 'CRITICAL') THEN 1 ELSE 0 END), 0) AS high_risk_batches
        FROM risk_predictions rp
        JOIN medicine_batches b ON rp.batch_id = b.id
        WHERE 1=1 {b_filter}
        """,
        b_params,
    )

    rec_stats = query_one(
        f"""
        SELECT COALESCE(SUM(estimated_recoverable_value), 0) AS recoverable_value
        FROM recommendations b
        WHERE status IN ('PENDING', 'APPROVED') {b_filter}
        """,
        b_params,
    )

    # 3. Chart 1: Monthly Medicine Sales (last 12 months)
    monthly_sales = query_all(
        f"""
        SELECT strftime('%Y-%m', s.sale_date) AS month,
               ROUND(SUM(s.grand_total), 2) AS revenue,
               COALESCE(SUM(si.quantity), 0) AS units_sold
        FROM sales s
        LEFT JOIN sale_items si ON s.id = si.sale_id
        WHERE s.sale_date >= date('now', '-365 day') {s_filter}
        GROUP BY strftime('%Y-%m', s.sale_date)
        ORDER BY month ASC
        """,
        b_params,
    )

    # 4. Chart 2: Actual vs Predicted Demand (from trained ML test validation)
    bundle = load_trained_bundle()
    actual_vs_predicted = bundle['actual_vs_predicted'][-30:] if bundle else []

    # 5. Chart 3: Expiry Risk Distribution
    risk_distribution = query_all(
        f"""
        SELECT rp.risk_level AS name, COUNT(*) AS count,
               ROUND(COALESCE(SUM(rp.potential_financial_loss), 0), 2) AS loss
        FROM risk_predictions rp
        JOIN medicine_batches b ON rp.batch_id = b.id
        WHERE 1=1 {b_filter}
        GROUP BY rp.risk_level
        """,
        b_params,
    )

    # 6. Chart 4: Inventory by Category
    category_inventory = query_all(
        f"""
        SELECT m.category AS category,
               COALESCE(SUM(CASE WHEN b.is_quarantined = 0 AND b.expiry_date >= date('now') THEN b.available_quantity ELSE 0 END), 0) AS units,
               ROUND(COALESCE(SUM(CASE WHEN b.is_quarantined = 0 AND b.expiry_date >= date('now') THEN b.available_quantity * b.purchase_price ELSE 0 END), 0), 2) AS value
        FROM medicines m
        LEFT JOIN medicine_batches b ON m.id = b.medicine_id {b_filter}
        WHERE m.is_active = 1
        GROUP BY m.category
        ORDER BY units DESC
        """,
        b_params,
    )

    # 7. Chart 5: Monthly Financial Losses (actual expired batches grouped by expiry month + predicted near-expiry loss)
    monthly_losses = query_all(
        f"""
        SELECT strftime('%Y-%m', b.expiry_date) AS month,
               ROUND(SUM(CASE WHEN b.expiry_date < date('now') THEN b.available_quantity * b.purchase_price ELSE 0 END), 2) AS actual_loss,
               ROUND(SUM(CASE WHEN b.expiry_date >= date('now') THEN COALESCE(rp.potential_financial_loss, 0) ELSE 0 END), 2) AS predicted_loss
        FROM medicine_batches b
        LEFT JOIN risk_predictions rp ON b.id = rp.batch_id
        WHERE b.available_quantity > 0 {b_filter}
        GROUP BY strftime('%Y-%m', b.expiry_date)
        ORDER BY month ASC
        LIMIT 12
        """,
        b_params,
    )

    # 8. Chart 6: Stock Movement Trends (recent transactions grouped by type & day)
    movement_trends = query_all(
        f"""
        SELECT strftime('%Y-%m-%d', t.created_at) AS day,
               SUM(CASE WHEN t.quantity_delta > 0 THEN t.quantity_delta ELSE 0 END) AS stock_in,
               SUM(CASE WHEN t.quantity_delta < 0 THEN ABS(t.quantity_delta) ELSE 0 END) AS stock_out
        FROM inventory_transactions t
        WHERE 1=1 {t_filter}
        GROUP BY strftime('%Y-%m-%d', t.created_at)
        ORDER BY day DESC
        LIMIT 14
        """,
        b_params,
    )
    movement_trends.reverse()

    return jsonify({
        'kpis': {
            'total_medicines': total_medicines,
            'total_available_stock': int(stock_stats['total_available_stock']),
            'total_inventory_value': round(float(stock_stats['total_inventory_value']), 2),
            'near_expiry_medicines': int(stock_stats['near_expiry_batches']),
            'expired_medicines': int(stock_stats['expired_batches']),
            'actual_expired_loss': round(float(stock_stats['actual_expired_loss']), 2),
            'predicted_stock_wastage': round(float(risk_stats['predicted_wastage_units']), 1),
            'estimated_financial_loss': round(float(risk_stats['predicted_financial_loss']), 2),
            'potential_recoverable_value': round(float(rec_stats['recoverable_value']), 2),
            'low_stock_medicines': int(low_stock_count),
            'high_risk_batches': int(risk_stats['high_risk_batches']),
        },
        'charts': {
            'monthly_sales': monthly_sales,
            'actual_vs_predicted': actual_vs_predicted,
            'expiry_risk_distribution': risk_distribution,
            'inventory_by_category': category_inventory,
            'monthly_financial_losses': monthly_losses,
            'stock_movement_trends': movement_trends,
        },
        'dataset_notice': 'Includes reproducible synthetic demonstration sales & batch inventory (seed=42) where synthetic records are present.',
        'model_trained': bundle is not None,
    })
