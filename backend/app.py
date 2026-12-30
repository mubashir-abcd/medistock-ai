"""
MediStock AI: REST API Backend Application Factory
Supports React SPA (CORS + static dist serving), SQLite persistence,
ML Demand Forecasting, Predictive Expiry Risk, OCR & Barcode Vision.
"""

import os
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException
from backend.config import Config
from backend.db import close_db, init_schema_and_seed_base, query_one, transaction
from backend.routes.auth_routes import auth_bp
from backend.routes.inventory_routes import inventory_bp
from backend.routes.suppliers_routes import suppliers_bp
from backend.routes.billing_routes import billing_bp
from backend.routes.scanner_routes import scanner_bp
from backend.routes.dashboard_routes import dashboard_bp
from backend.routes.ml_routes import ml_bp
from backend.routes.recommendations_routes import rec_bp
from backend.routes.transfers_routes import transfers_bp
from backend.routes.alerts_routes import alerts_bp
from backend.routes.reports_routes import reports_bp
from backend.routes.settings_routes import settings_bp


def create_ai_app(config_class=Config, initialize_db=True, auto_bootstrap_ai=False):
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.config['MODEL_DIR'], exist_ok=True)

    CORS(app, resources={r"/api/*": {"origins": "*"}})
    app.teardown_appcontext(close_db)

    if initialize_db:
        init_schema_and_seed_base(app.config['DB_PATH'])

    for bp in [
        auth_bp, inventory_bp, suppliers_bp, billing_bp, scanner_bp,
        dashboard_bp, ml_bp, rec_bp, transfers_bp, alerts_bp, reports_bp, settings_bp,
    ]:
        app.register_blueprint(bp)

    if auto_bootstrap_ai:
        with app.app_context():
            med_cnt = query_one("SELECT COUNT(*) AS c FROM medicines")['c']
            if med_cnt == 0:
                from backend.ml.dataset_generator import seed_synthetic_dataset
                from backend.ml.forecasting import train_and_evaluate_models, refresh_all_forecasts_in_db
                from backend.ml.expiry_risk import compute_predictive_expiry_risks
                from backend.engines.recommendation_engine import generate_smart_recommendations
                from backend.engines.alert_engine import sync_expiry_statuses_and_alerts

                print("[MediStock AI] First-run setup: seeding synthetic dataset & training ML models...")
                seed_synthetic_dataset(app.config['DB_PATH'])
                with transaction() as conn:
                    sync_expiry_statuses_and_alerts(conn)
                    metrics = train_and_evaluate_models(conn, app.config['MODEL_DIR'])
                    refresh_all_forecasts_in_db(conn, app.config['MODEL_DIR'])
                    compute_predictive_expiry_risks(conn)
                    generate_smart_recommendations(conn)
                print(f"[MediStock AI] Ready! Best model: {metrics['best_model_name']}")

    @app.route('/api/health', methods=['GET'])
    def health_check():
        med_count = query_one("SELECT COUNT(*) AS c FROM medicines WHERE is_active = 1")['c']
        branch_count = query_one("SELECT COUNT(*) AS c FROM pharmacy_branches WHERE is_active = 1")['c']
        user_count = query_one("SELECT COUNT(*) AS c FROM users WHERE is_active = 1")['c']
        return jsonify({
            'status': 'ok',
            'service': 'MediStock AI API',
            'database': 'sqlite',
            'counts': {
                'branches': branch_count,
                'users': user_count,
                'medicines': med_count,
            },
        })

    dist_dir = app.config.get('FRONTEND_DIST')

    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def serve_frontend(path):
        if path.startswith('api/'):
            return jsonify({'error': 'API endpoint not found.'}), 404
        if dist_dir and os.path.isdir(dist_dir):
            target = os.path.join(dist_dir, path)
            if path and os.path.isfile(target):
                return send_from_directory(dist_dir, path)
            index_file = os.path.join(dist_dir, 'index.html')
            if os.path.isfile(index_file):
                return send_from_directory(dist_dir, 'index.html')
        return jsonify({
            'message': 'MediStock AI Backend API is running.',
            'docs': '/api/health',
        })

    @app.errorhandler(HTTPException)
    def handle_http_exception(err):
        return jsonify({'error': err.description or err.name}), err.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(err):
        return jsonify({'error': 'Internal server error', 'details': str(err)}), 500

    return app


if __name__ == '__main__':
    ai_app = create_ai_app(auto_bootstrap_ai=True)
    port = int(os.environ.get('MEDISTOCK_AI_PORT', 5001))
    ai_app.run(host='0.0.0.0', port=port, debug=True)
