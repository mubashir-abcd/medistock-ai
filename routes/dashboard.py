"""
Dashboard Routes for MediStock
Renders central operational overview, statistics cards, alerts, and Chart.js endpoints.
"""

from flask import Blueprint, render_template, jsonify
from routes.auth import login_required
from services.stock_service import get_dashboard_metrics
from services.expiry_service import get_expiry_summary
from db import query_db

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@dashboard_bp.route('/dashboard')
@login_required
def index():
    """
    Renders main dashboard with live metrics from MySQL.
    """
    metrics = get_dashboard_metrics()
    expiry_summary = get_expiry_summary()
    
    return render_template(
        'dashboard.html',
        metrics=metrics,
        expiry=expiry_summary
    )

@dashboard_bp.route('/api/dashboard/chart-data')
@login_required
def chart_data():
    """
    Provides real-time aggregated data for Chart.js interactive charts.
    """
    # 1. Stock by Category
    category_rows = query_db("""
        SELECT m.category, COALESCE(SUM(b.current_quantity), 0) AS total_units
        FROM medicines m
        LEFT JOIN medicine_batches b ON m.id = b.medicine_id AND b.current_quantity > 0
        WHERE m.is_active = 1
        GROUP BY m.category
        ORDER BY total_units DESC
        LIMIT 6
    """)
    
    category_labels = [row['category'] for row in category_rows] if category_rows else []
    category_counts = [int(row['total_units']) for row in category_rows] if category_rows else []
    
    # 2. Expiry Breakdown
    expiry_summary = get_expiry_summary()
    expiry_labels = ['Expired', 'Within 7 Days', 'Within 30 Days', 'Within 60 Days', 'Safe (>60 Days)']
    expiry_counts = [
        expiry_summary['expired_count'],
        expiry_summary['expiring_7d_count'],
        expiry_summary['expiring_30d_count'],
        expiry_summary['expiring_60d_count'],
        expiry_summary['safe_count']
    ]
    
    # 3. Stock Movements by Type
    movement_rows = query_db("""
        SELECT movement_type, COUNT(*) AS count
        FROM stock_movements
        GROUP BY movement_type
    """)
    movement_dict = {r['movement_type']: r['count'] for r in movement_rows} if movement_rows else {}
    
    return jsonify({
        'categories': {
            'labels': category_labels,
            'data': category_counts
        },
        'expiry': {
            'labels': expiry_labels,
            'data': expiry_counts
        },
        'movements': {
            'labels': ['Stock In', 'Dispensed Out', 'Adjustments', 'Disposals'],
            'data': [
                movement_dict.get('IN', 0),
                movement_dict.get('OUT', 0),
                movement_dict.get('ADJUSTMENT', 0),
                movement_dict.get('DISPOSAL', 0)
            ]
        }
    })

