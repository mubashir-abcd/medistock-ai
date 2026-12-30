"""
Machine Learning, Demand Forecasting, Predictive Expiry Risk,
Model Evaluation & Policy Simulation Routes (Phase 4, 5, 7).
"""

import csv
import io
from flask import Blueprint, request, jsonify, g, current_app
from backend.db import query_all, query_one, execute, transaction
from backend.auth import require_auth, require_role, log_audit
from backend.ml.dataset_generator import seed_synthetic_dataset
from backend.ml.forecasting import (
    train_and_evaluate_models,
    load_trained_bundle,
    forecast_medicine_demand_recursive,
    refresh_all_forecasts_in_db,
)
from backend.ml.expiry_risk import compute_predictive_expiry_risks
from backend.ml.simulation import run_policy_simulation
from backend.engines.recommendation_engine import generate_smart_recommendations
from backend.engines.alert_engine import sync_expiry_statuses_and_alerts

ml_bp = Blueprint('ai_ml', __name__, url_prefix='/api/ml')


@ml_bp.route('/bootstrap-ai', methods=['POST'])
@require_role('admin')
def bootstrap_ai_pipeline():
    """Generates synthetic dataset (if needed), trains ML models, refreshes forecasts, risk, and recommendations."""
    data = request.get_json(silent=True) or {}
    force_reseed = bool(data.get('force_reseed', False))

    seed_info = seed_synthetic_dataset(current_app.config['DB_PATH'], force=force_reseed)
    with transaction() as conn:
        sync_expiry_statuses_and_alerts(conn)
        metrics = train_and_evaluate_models(conn, current_app.config['MODEL_DIR'])
        fc_count = refresh_all_forecasts_in_db(conn, current_app.config['MODEL_DIR'])
        risk_count = compute_predictive_expiry_risks(conn)
        rec_count = generate_smart_recommendations(conn)
        log_audit('AI_PIPELINE_RUN', 'ml_pipeline', None, f'Best model: {metrics["best_model_name"]}', conn=conn)

    return jsonify({
        'seed': seed_info,
        'training_metrics': metrics,
        'forecasts_generated': fc_count,
        'risk_predictions_computed': risk_count,
        'recommendations_generated': rec_count,
    })


@ml_bp.route('/train', methods=['POST'])
@require_role('admin')
def retrain_models():
    with transaction() as conn:
        metrics = train_and_evaluate_models(conn, current_app.config['MODEL_DIR'])
        fc_count = refresh_all_forecasts_in_db(conn, current_app.config['MODEL_DIR'])
        risk_count = compute_predictive_expiry_risks(conn)
        rec_count = generate_smart_recommendations(conn)
        log_audit('ML_MODELS_RETRAINED', 'ml_pipeline', None, f'Best: {metrics["best_model_name"]}', conn=conn)

    return jsonify({
        'metrics': metrics,
        'forecasts_generated': fc_count,
        'risk_predictions_computed': risk_count,
        'recommendations_generated': rec_count,
    })


@ml_bp.route('/forecasts', methods=['GET'])
@require_auth
def get_forecasts():
    branch_id = request.args.get('branch_id', '1')
    if branch_id == 'all':
        branch_id = '1'
    medicine_id = request.args.get('medicine_id')
    horizon = int(request.args.get('horizon', 30))
    if horizon not in (7, 30, 60, 90):
        horizon = 30

    summary_rows = query_all(
        """
        SELECT df.*, m.name AS medicine_name, m.generic_name, m.category, br.name AS branch_name
        FROM demand_forecasts df
        JOIN medicines m ON df.medicine_id = m.id
        JOIN pharmacy_branches br ON df.branch_id = br.id
        WHERE df.branch_id = ? AND df.horizon_days = ? AND m.is_active = 1
        ORDER BY df.predicted_total_qty DESC
        """,
        (int(branch_id), horizon),
    )

    detail = None
    target_med_id = int(medicine_id) if medicine_id else (summary_rows[0]['medicine_id'] if summary_rows else None)
    if target_med_id:
        with transaction() as conn:
            detail = forecast_medicine_demand_recursive(conn, target_med_id, int(branch_id), horizon_days=horizon)
            med_row = query_one("SELECT name, category FROM medicines WHERE id = ?", (target_med_id,), conn=conn)
            if med_row:
                detail['medicine_name'] = med_row['name']
                detail['category'] = med_row['category']

    return jsonify({
        'branch_id': int(branch_id),
        'horizon_days': horizon,
        'forecasts': summary_rows,
        'selected_detail': detail,
    })


@ml_bp.route('/expiry-risk', methods=['GET'])
@require_auth
def get_expiry_risk():
    branch_id = request.args.get('branch_id')
    risk_level = (request.args.get('risk_level') or '').strip().upper()
    low_max = float(request.args.get('low_max', 20))
    mod_max = float(request.args.get('moderate_max', 50))
    high_max = float(request.args.get('high_max', 80))

    # Recompute if custom thresholds passed or empty
    if request.args.get('recompute') == 'true' or request.args.get('low_max') is not None:
        thresholds = {'low_max': low_max, 'moderate_max': mod_max, 'high_max': high_max}
        with transaction() as conn:
            sync_expiry_statuses_and_alerts(conn)
            compute_predictive_expiry_risks(conn, thresholds=thresholds)

    where = ["m.is_active = 1"]
    params = []
    if branch_id and branch_id != 'all':
        where.append("rp.branch_id = ?")
        params.append(int(branch_id))
    if risk_level:
        where.append("rp.risk_level = ?")
        params.append(risk_level)

    rows = query_all(
        f"""
        SELECT rp.*, b.batch_number, b.expiry_date, b.purchase_price, b.selling_price, b.stock_status,
               m.id AS medicine_id, m.name AS medicine_name, m.category, m.unit,
               br.name AS branch_name, s.name AS supplier_name
        FROM risk_predictions rp
        JOIN medicine_batches b ON rp.batch_id = b.id
        JOIN medicines m ON b.medicine_id = m.id
        JOIN pharmacy_branches br ON rp.branch_id = br.id
        LEFT JOIN suppliers s ON b.supplier_id = s.id
        WHERE {' AND '.join(where)}
        ORDER BY rp.potential_financial_loss DESC, rp.expiry_risk_pct DESC
        """,
        params,
    )

    summary = {
        'total_batches_analyzed': len(rows),
        'total_predicted_unsold_units': round(sum(float(r['predicted_unsold_qty']) for r in rows), 1),
        'total_potential_loss': round(sum(float(r['potential_financial_loss']) for r in rows), 2),
        'critical_count': sum(1 for r in rows if r['risk_level'] == 'CRITICAL'),
        'high_count': sum(1 for r in rows if r['risk_level'] == 'HIGH'),
        'moderate_count': sum(1 for r in rows if r['risk_level'] == 'MODERATE'),
        'low_count': sum(1 for r in rows if r['risk_level'] == 'LOW'),
        'expired_count': sum(1 for r in rows if r['risk_level'] == 'EXPIRED'),
    }
    return jsonify({'risks': rows, 'summary': summary})


@ml_bp.route('/performance', methods=['GET'])
@require_auth
def get_model_performance():
    bundle = load_trained_bundle(current_app.config['MODEL_DIR'])
    if bundle is None:
        return jsonify({'trained': False, 'message': 'Models have not been trained yet.'})
    payload = {k: v for k, v in bundle.items() if k != 'models'}
    payload['trained'] = True
    return jsonify(payload)


@ml_bp.route('/simulation', methods=['GET'])
@require_auth
def get_inventory_simulation():
    branch_id = request.args.get('branch_id', '1')
    if branch_id == 'all':
        branch_id = '1'
    days = int(request.args.get('days', 120))
    with transaction() as conn:
        sim = run_policy_simulation(conn, branch_id=int(branch_id), days=days)
    return jsonify(sim)


@ml_bp.route('/import-sales-csv', methods=['POST'])
@require_role('admin')
def import_historical_sales_csv():
    """Allows importing custom historical sales CSV (columns: sale_date, medicine_name, branch_code, quantity)."""
    if 'file' not in request.files:
        return jsonify({'error': 'CSV file is required.'}), 400
    f = request.files['file']
    content = f.read().decode('utf-8-sig', errors='replace')
    reader = csv.DictReader(io.StringIO(content))

    imported = 0
    skipped = 0
    with transaction() as conn:
        for idx, row in enumerate(reader, start=1):
            s_date = (row.get('sale_date') or '').strip()[:10]
            med_name = (row.get('medicine_name') or '').strip()
            br_code = (row.get('branch_code') or 'BR-MAIN').strip()
            qty = int(row.get('quantity') or 0)
            if not s_date or not med_name or qty <= 0:
                skipped += 1
                continue
            med = query_one("SELECT id FROM medicines WHERE LOWER(name) = LOWER(?)", (med_name,), conn=conn)
            br = query_one("SELECT id FROM pharmacy_branches WHERE code = ?", (br_code,), conn=conn)
            batch = query_one(
                "SELECT id, selling_price, purchase_price FROM medicine_batches WHERE medicine_id = ? AND branch_id = ? LIMIT 1",
                (med['id'], br['id']),
                conn=conn,
            ) if med and br else None

            if not med or not br or not batch:
                skipped += 1
                continue

            lt = round(qty * float(batch['selling_price']), 2)
            inv = f"IMP-{s_date.replace('-', '')}-{idx}-{imported}"
            sale_id, _ = execute(
                """
                INSERT INTO sales (invoice_no, branch_id, customer_name, subtotal, tax_pct, tax_amount, grand_total, payment_method, sold_by, sale_date, is_synthetic)
                VALUES (?, ?, 'Imported Historical Record', ?, 0, 0, ?, 'CASH', ?, ?, 0)
                """,
                (inv, br['id'], lt, lt, g.current_user['id'], s_date),
                conn=conn,
            )
            execute(
                "INSERT INTO sale_items (sale_id, medicine_id, batch_id, quantity, unit_price, purchase_price, line_total) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (sale_id, med['id'], batch['id'], qty, batch['selling_price'], batch['purchase_price'], lt),
                conn=conn,
            )
            imported += 1

        log_audit('HISTORICAL_SALES_IMPORTED', 'sales', None, f'Imported {imported} rows ({skipped} skipped)', conn=conn)

    return jsonify({'imported': imported, 'skipped': skipped})
