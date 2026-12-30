"""
Settings, System Diagnostics & Future MySQL Migration Metadata Routes.
"""

import os
from flask import Blueprint, jsonify, current_app
from backend.db import query_all
from backend.auth import require_auth

settings_bp = Blueprint('ai_settings', __name__, url_prefix='/api/settings')


@settings_bp.route('/system-info', methods=['GET'])
@require_auth
def system_info():
    tables = query_all("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    schema_path = os.path.join(os.path.dirname(__file__), '..', 'schema.sql')
    with open(schema_path, 'r', encoding='utf-8') as f:
        sqlite_ddl = f.read()

    # Translate SQLite DDL snippet into MySQL-ready equivalent for documentation/migration
    mysql_ddl = (
        sqlite_ddl.replace('PRAGMA foreign_keys = ON;', '-- Enable InnoDB foreign keys in MySQL')
        .replace('INTEGER PRIMARY KEY AUTOINCREMENT', 'INT AUTO_INCREMENT PRIMARY KEY')
        .replace('REAL ', 'DECIMAL(12,2) ')
        .replace('TEXT ', 'VARCHAR(255) ')
    )

    return jsonify({
        'system': {
            'name': 'MediStock AI',
            'version': '2.0.0',
            'active_db_engine': 'SQLite (WAL Mode, Foreign Keys Enabled)',
            'db_path': current_app.config.get('DB_PATH'),
            'tables_count': len(tables),
            'tables': [t['name'] for t in tables],
            'risk_thresholds': current_app.config.get('RISK_THRESHOLDS'),
        },
        'mysql_migration': {
            'target_host': current_app.config.get('MYSQL_HOST'),
            'target_port': current_app.config.get('MYSQL_PORT'),
            'target_db': current_app.config.get('MYSQL_DB'),
            'notes': 'All 16 relational tables use standard ANSI SQL constraints. Replace AUTOINCREMENT with AUTO_INCREMENT and run mysql_ddl on MySQL 8.0+.',
            'mysql_ddl_preview': mysql_ddl[:3500],
        },
    })
