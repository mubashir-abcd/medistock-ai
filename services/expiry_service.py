"""
Expiry Management Service
Handles real-time date calculations, batch status categorizations, and expiry alerts.
"""

from datetime import date, datetime
from db import query_db, execute_db

# Expiry Category Definitions
STATUS_EXPIRED = 'EXPIRED'
STATUS_EXPIRING_7_DAYS = 'EXPIRING_7_DAYS'
STATUS_EXPIRING_30_DAYS = 'EXPIRING_30_DAYS'
STATUS_EXPIRING_60_DAYS = 'EXPIRING_60_DAYS'
STATUS_SAFE = 'SAFE'

def calculate_expiry_metadata(expiry_date_val):
    """
    Given a batch expiry date (datetime.date or string YYYY-MM-DD),
    calculates days remaining, status category, display label, and Bootstrap badge class.
    """
    if isinstance(expiry_date_val, str):
        target_date = datetime.strptime(expiry_date_val, '%Y-%m-%d').date()
    elif isinstance(expiry_date_val, datetime):
        target_date = expiry_date_val.date()
    else:
        target_date = expiry_date_val

    today = date.today()
    delta = (target_date - today).days

    if delta < 0:
        return {
            'days_remaining': delta,
            'status': STATUS_EXPIRED,
            'label': 'Expired',
            'badge_class': 'badge-danger',
            'row_class': 'table-danger-light',
            'is_expired': True,
            'urgency': 1
        }
    elif delta <= 7:
        return {
            'days_remaining': delta,
            'status': STATUS_EXPIRING_7_DAYS,
            'label': f'Expiring in {delta} day{"s" if delta != 1 else ""}',
            'badge_class': 'badge-critical',
            'row_class': 'table-danger-light',
            'is_expired': False,
            'urgency': 2
        }
    elif delta <= 30:
        return {
            'days_remaining': delta,
            'status': STATUS_EXPIRING_30_DAYS,
            'label': f'Expiring in {delta} days',
            'badge_class': 'badge-warning',
            'row_class': 'table-warning-light',
            'is_expired': False,
            'urgency': 3
        }
    elif delta <= 60:
        return {
            'days_remaining': delta,
            'status': STATUS_EXPIRING_60_DAYS,
            'label': f'Expiring in {delta} days',
            'badge_class': 'badge-info',
            'row_class': '',
            'is_expired': False,
            'urgency': 4
        }
    else:
        return {
            'days_remaining': delta,
            'status': STATUS_SAFE,
            'label': 'Safe / Good',
            'badge_class': 'badge-success',
            'row_class': '',
            'is_expired': False,
            'urgency': 5
        }

def get_annotated_batches(category_filter=None, medicine_id=None, include_zero_qty=True):
    """
    Fetch batches joined with medicine details and annotate each with dynamic expiry metadata.
    """
    today_str = date.today().strftime('%Y-%m-%d')
    query = """
        SELECT b.*, m.name AS medicine_name, m.generic_name, m.category, m.unit, m.min_stock_level,
               DATEDIFF(b.expiry_date, %s) AS days_diff
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        WHERE m.is_active = 1
    """
    params = [today_str]
    
    if not include_zero_qty:
        query += " AND b.current_quantity > 0"
        
    if medicine_id:
        query += " AND b.medicine_id = %s"
        params.append(medicine_id)
        
    query += " ORDER BY b.expiry_date ASC, b.id ASC"
    
    raw_batches = query_db(query, params)
    annotated = []
    
    for b in raw_batches:
        meta = calculate_expiry_metadata(b['expiry_date'])
        b.update(meta)
        
        # Apply category filter if requested
        if category_filter:
            if category_filter == 'EXPIRED' and b['status'] == STATUS_EXPIRED:
                annotated.append(b)
            elif category_filter == '7_DAYS' and b['status'] == STATUS_EXPIRING_7_DAYS:
                annotated.append(b)
            elif category_filter == '30_DAYS' and b['status'] == STATUS_EXPIRING_30_DAYS:
                annotated.append(b)
            elif category_filter == '60_DAYS' and b['status'] == STATUS_EXPIRING_60_DAYS:
                annotated.append(b)
            elif category_filter == 'SAFE' and b['status'] == STATUS_SAFE:
                annotated.append(b)
            elif category_filter == 'UPCOMING_ALL' and b['status'] in [STATUS_EXPIRING_7_DAYS, STATUS_EXPIRING_30_DAYS, STATUS_EXPIRING_60_DAYS]:
                annotated.append(b)
        else:
            annotated.append(b)
            
    return annotated

def get_expiry_summary():
    """
    Calculates overall expiry counts for dashboard KPI cards and charts.
    """
    batches = get_annotated_batches(include_zero_qty=False)
    
    summary = {
        'total_active_batches': len(batches),
        'expired_count': 0,
        'expired_units': 0,
        'expiring_7d_count': 0,
        'expiring_7d_units': 0,
        'expiring_30d_count': 0,
        'expiring_30d_units': 0,
        'expiring_60d_count': 0,
        'expiring_60d_units': 0,
        'safe_count': 0,
        'safe_units': 0,
        'urgent_alerts': []
    }
    
    for b in batches:
        status = b['status']
        qty = b['current_quantity']
        
        if status == STATUS_EXPIRED:
            summary['expired_count'] += 1
            summary['expired_units'] += qty
            summary['urgent_alerts'].append(b)
        elif status == STATUS_EXPIRING_7_DAYS:
            summary['expiring_7d_count'] += 1
            summary['expiring_7d_units'] += qty
            summary['urgent_alerts'].append(b)
        elif status == STATUS_EXPIRING_30_DAYS:
            summary['expiring_30d_count'] += 1
            summary['expiring_30d_units'] += qty
        elif status == STATUS_EXPIRING_60_DAYS:
            summary['expiring_60d_count'] += 1
            summary['expiring_60d_units'] += qty
        elif status == STATUS_SAFE:
            summary['safe_count'] += 1
            summary['safe_units'] += qty
            
    return summary

