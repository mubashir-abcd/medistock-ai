"""
MediStock: Medicine Inventory and Expiry Management System
Main Application Entrypoint
"""

import os
import sys
import threading
import webbrowser
from flask import Flask, render_template, session, g, request, redirect, url_for
from config import Config
from db import close_db, test_db_connection, query_db
from translations import get_text, TRANSLATIONS
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.medicines import medicines_bp
from routes.inventory import inventory_bp
from routes.reports import reports_bp
from routes.billing import billing_bp
from services.stock_service import get_low_stock_medicines
from services.expiry_service import get_expiry_summary

def get_bundle_path(relative_path):
    """Get absolute path to resource, works for dev and PyInstaller bundle."""
    if getattr(sys, 'frozen', False):
        base_path = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    else:
        base_path = os.path.abspath(os.path.dirname(__file__))
    return os.path.join(base_path, relative_path)

def create_app(config_class=Config):
    """
    Application factory pattern for creating the Flask app instance.
    """
    templates_dir = get_bundle_path('templates')
    static_dir = get_bundle_path('static')
    app = Flask(__name__, template_folder=templates_dir, static_folder=static_dir)
    app.config.from_object(config_class)
    
    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(medicines_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(billing_bp)
    
    # Register DB teardown handler
    app.teardown_appcontext(close_db)
    
    # Language switcher route
    @app.route('/set-language/<lang_code>')
    def set_language(lang_code):
        if lang_code in TRANSLATIONS:
            session['lang'] = lang_code
        next_page = request.args.get('next') or request.referrer or url_for('dashboard.index')
        return redirect(next_page)
    
    # Custom Jinja date formatting filter to safely format date objects and strings
    from datetime import date, datetime
    @app.template_filter('format_date')
    def format_date_filter(val, fmt='%d %b %Y'):
        if not val:
            return '-'
        if isinstance(val, (date, datetime)):
            return val.strftime(fmt)
        if isinstance(val, str):
            try:
                clean_val = val.split('.')[0]
                if ' ' in clean_val:
                    dt = datetime.strptime(clean_val, '%Y-%m-%d %H:%M:%S')
                else:
                    dt = datetime.strptime(clean_val, '%Y-%m-%d')
                return dt.strftime(fmt)
            except Exception:
                return val
        return str(val)

    # Context processor to inject global variables, translations, and live alert counts into all templates
    @app.context_processor
    def inject_global_data():
        current_lang = session.get('lang', 'en')
        
        def translate(key, default=None):
            return get_text(key, lang=current_lang, default=default)
            
        alert_badges = {
            'low_stock_count': 0,
            'expired_count': 0,
            'expiring_soon_count': 0,
            'db_connected': True,
            'db_error_message': None
        }
        
        # Only query alert counters if a user is actively logged in
        if 'user_id' in session:
            try:
                low_stock = get_low_stock_medicines()
                alert_badges['low_stock_count'] = len(low_stock)
                
                exp_summary = get_expiry_summary()
                alert_badges['expired_count'] = exp_summary['expired_count']
                alert_badges['expiring_soon_count'] = exp_summary['expiring_7d_count'] + exp_summary['expiring_30d_count']
            except Exception as e:
                alert_badges['db_connected'] = False
                alert_badges['db_error_message'] = str(e)
                
        return {
            'app_name': translate('app_name', 'MediStock'),
            '_': translate,
            't': translate,
            'current_lang': current_lang,
            'current_user': {
                'id': session.get('user_id'),
                'username': session.get('username'),
                'full_name': session.get('full_name'),
                'role': session.get('role')
            } if 'user_id' in session else None,
            'badges': alert_badges
        }
        
    # Error Handlers
    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('error.html', code=404, title="Page Not Found", 
                               message="The page or record you requested could not be located."), 404

    @app.errorhandler(500)
    def internal_error(error):
        return render_template('error.html', code=500, title="Internal Server Error", 
                               message="An unexpected system error occurred. Please verify database connectivity."), 500

    return app

app = create_app()

if __name__ == '__main__':
    is_frozen = getattr(sys, 'frozen', False)
    
    # When executed directly, print connection status and start development server
    print("\n" + "=" * 65)
    print("  MEDISTOCK: Medicine Inventory & Expiry Management System")
    print("  Language Support: English (en) & Kannada (kn)")
    print("  Local URL:        http://127.0.0.1:5000")
    print(f"  Database target:  {Config.DB_USER}@{Config.DB_HOST}:{Config.DB_PORT}/{Config.DB_NAME}")
    print("  Admin Login:      Username: admin | Password: admin123")
    print("=" * 65)
    
    # Test DB status
    ok, msg = test_db_connection()
    if ok:
        print(f"[OK] {msg}")
    else:
        print(f"[STANDBY MODE] {msg}")
        print("  Running with local persistent standby database.\n")
        
    # Auto-open browser in background thread
    def launch_browser():
        try:
            webbrowser.open('http://127.0.0.1:5000')
        except Exception:
            pass

    threading.Timer(1.5, launch_browser).start()
    print("  Opening web browser automatically in 1.5 seconds...\n")

    # Run server
    app.run(host='0.0.0.0', port=5000, debug=not is_frozen, use_reloader=not is_frozen)

