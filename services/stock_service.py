"""
Stock Management Service
Handles batch inventory, FEFO dispatch, low-stock detection, and stock movement auditing.
"""

from datetime import date
from db import query_db, execute_db, get_db

def get_medicine_stock_summary():
    """
    Returns an aggregated stock overview for all active medicines.
    Calculates:
      - total_physical_stock: sum of all current batch quantities
      - available_stock: sum of non-expired batch quantities
      - is_low_stock: available_stock < min_stock_level
    """
    today_str = date.today().strftime('%Y-%m-%d')
    
    # Query all active medicines with their aggregated batch quantities
    query = """
        SELECT 
            m.id,
            m.name,
            m.generic_name,
            m.category,
            m.manufacturer,
            m.min_stock_level,
            m.unit,
            COALESCE(SUM(b.current_quantity), 0) AS total_physical_stock,
            COALESCE(SUM(CASE WHEN b.expiry_date >= %s THEN b.current_quantity ELSE 0 END), 0) AS available_stock,
            COALESCE(SUM(CASE WHEN b.expiry_date < %s THEN b.current_quantity ELSE 0 END), 0) AS expired_stock,
            COUNT(b.id) AS batch_count
        FROM medicines m
        LEFT JOIN medicine_batches b ON m.id = b.medicine_id AND b.current_quantity > 0
        WHERE m.is_active = 1
        GROUP BY m.id, m.name, m.generic_name, m.category, m.manufacturer, m.min_stock_level, m.unit
        ORDER BY m.name ASC
    """
    medicines = query_db(query, [today_str, today_str])
    
    for med in medicines:
        med['is_low_stock'] = (med['available_stock'] < med['min_stock_level'])
        med['deficit'] = max(0, med['min_stock_level'] - med['available_stock'])
        
    return medicines

def get_low_stock_medicines():
    """
    Returns only medicines where available (non-expired) stock is below the minimum stock level.
    """
    all_meds = get_medicine_stock_summary()
    return [m for m in all_meds if m['is_low_stock']]

def get_dashboard_metrics():
    """
    Compiles all top-level KPI metrics for the primary dashboard.
    """
    today_str = date.today().strftime('%Y-%m-%d')
    
    # Total active medicines
    med_res = query_db("SELECT COUNT(*) AS total_medicines FROM medicines WHERE is_active = 1", one=True)
    total_medicines = med_res['total_medicines'] if med_res else 0
    
    # Stock quantities & expired quantities
    stock_res = query_db("""
        SELECT 
            COALESCE(SUM(current_quantity), 0) AS total_stock,
            COALESCE(SUM(CASE WHEN expiry_date >= %s THEN current_quantity ELSE 0 END), 0) AS available_stock,
            COALESCE(SUM(CASE WHEN expiry_date < %s THEN current_quantity ELSE 0 END), 0) AS expired_stock
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        WHERE m.is_active = 1
    """, [today_str, today_str], one=True)
    
    # Low stock count
    low_stock_list = get_low_stock_medicines()
    low_stock_count = len(low_stock_list)
    
    # Expiry counts
    expiry_stats = query_db("""
        SELECT 
            COUNT(CASE WHEN b.expiry_date < %s THEN 1 END) AS expired_batches,
            COUNT(CASE WHEN b.expiry_date >= %s AND b.expiry_date <= DATE_ADD(%s, INTERVAL 7 DAY) THEN 1 END) AS expiring_7d_batches,
            COUNT(CASE WHEN b.expiry_date > DATE_ADD(%s, INTERVAL 7 DAY) AND b.expiry_date <= DATE_ADD(%s, INTERVAL 30 DAY) THEN 1 END) AS expiring_30d_batches
        FROM medicine_batches b
        JOIN medicines m ON b.medicine_id = m.id
        WHERE m.is_active = 1 AND b.current_quantity > 0
    """, [today_str, today_str, today_str, today_str, today_str], one=True)
    
    # Recent stock movements
    recent_movements = query_db("""
        SELECT sm.*, b.batch_number, m.name AS medicine_name, u.full_name AS staff_name
        FROM stock_movements sm
        JOIN medicine_batches b ON sm.batch_id = b.id
        JOIN medicines m ON b.medicine_id = m.id
        LEFT JOIN users u ON sm.performed_by = u.id
        ORDER BY sm.movement_date DESC
        LIMIT 6
    """)
    
    # Recent medicine additions
    recent_medicines = query_db("""
        SELECT * FROM medicines 
        WHERE is_active = 1 
        ORDER BY created_at DESC 
        LIMIT 5
    """)
    
    return {
        'total_medicines': total_medicines,
        'total_stock': stock_res['total_stock'] if stock_res else 0,
        'available_stock': stock_res['available_stock'] if stock_res else 0,
        'expired_stock_units': stock_res['expired_stock'] if stock_res else 0,
        'low_stock_count': low_stock_count,
        'low_stock_items': low_stock_list[:5],
        'expired_batches_count': expiry_stats['expired_batches'] if expiry_stats else 0,
        'expiring_soon_count': (expiry_stats['expiring_7d_batches'] + expiry_stats['expiring_30d_batches']) if expiry_stats else 0,
        'expiring_7d_count': expiry_stats['expiring_7d_batches'] if expiry_stats else 0,
        'expiring_30d_count': expiry_stats['expiring_30d_batches'] if expiry_stats else 0,
        'recent_movements': recent_movements,
        'recent_medicines': recent_medicines
    }

def add_stock_batch(medicine_id, batch_number, quantity, purchase_date, expiry_date, 
                    purchase_price, selling_price, user_id=None, reference_no=None):
    """
    Creates a new batch and logs an 'IN' stock movement in an atomic transaction.
    """
    # Validation
    if int(quantity) <= 0:
        raise ValueError("Initial batch quantity must be greater than zero.")
        
    if float(purchase_price) < 0 or float(selling_price) < 0:
        raise ValueError("Prices cannot be negative.")
        
    if str(expiry_date) <= str(purchase_date):
        raise ValueError("Expiry date must be later than the purchase date.")
        
    # Check duplicate batch number for this medicine
    existing = query_db(
        "SELECT id FROM medicine_batches WHERE medicine_id = %s AND batch_number = %s",
        (medicine_id, batch_number.strip()),
        one=True
    )
    if existing:
        raise ValueError(f"Batch number '{batch_number}' already exists for this medicine.")

    conn = get_db()
    try:
        # Insert batch
        insert_batch_sql = """
            INSERT INTO medicine_batches 
            (medicine_id, batch_number, initial_quantity, current_quantity, purchase_date, expiry_date, purchase_price, selling_price, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'active')
        """
        batch_id, _ = execute_db(insert_batch_sql, (
            medicine_id, batch_number.strip(), int(quantity), int(quantity),
            purchase_date, expiry_date, float(purchase_price), float(selling_price)
        ), commit=False)
        
        # Log stock movement IN
        ref = reference_no if reference_no else f"PO-BATCH-{batch_id}"
        insert_movement_sql = """
            INSERT INTO stock_movements (batch_id, movement_type, quantity, reason, reference_no, performed_by)
            VALUES (%s, 'IN', %s, %s, %s, %s)
        """
        execute_db(insert_movement_sql, (
            batch_id, int(quantity), f"Initial stock receipt for batch {batch_number.strip()}",
            ref, user_id
        ), commit=False)
            
        conn.commit()
        return batch_id
    except Exception as e:
        conn.rollback()
        raise e

def dispatch_stock_fefo(medicine_id, requested_qty, reason, reference_no=None, user_id=None):
    """
    Dispatches stock strictly using FEFO (First Expiry, First Out).
    Rules:
      - Expired batches are NEVER dispatched.
      - Dispatches from batches ordered by expiry_date ASC.
      - Rejects if requested quantity exceeds total non-expired stock.
    """
    requested_qty = int(requested_qty)
    if requested_qty <= 0:
        raise ValueError("Dispatch quantity must be greater than zero.")
        
    today_str = date.today().strftime('%Y-%m-%d')
    
    # Fetch valid, non-expired active batches with stock for this medicine
    fefo_query = """
        SELECT id, batch_number, current_quantity, expiry_date, selling_price
        FROM medicine_batches
        WHERE medicine_id = %s 
          AND expiry_date >= %s 
          AND current_quantity > 0
        ORDER BY expiry_date ASC, id ASC
        FOR UPDATE
    """
    
    conn = get_db()
    try:
        available_batches = query_db(fefo_query, (medicine_id, today_str))
        
        total_available = sum(b['current_quantity'] for b in available_batches)
        if total_available < requested_qty:
            raise ValueError(
                f"Insufficient non-expired stock! Requested: {requested_qty}, "
                f"Available non-expired: {total_available}. "
                "Expired stock cannot be dispensed."
            )
            
        remaining_to_dispatch = requested_qty
        dispatch_details = []
        
        for batch in available_batches:
            if remaining_to_dispatch <= 0:
                break
                
            batch_id = batch['id']
            batch_qty = batch['current_quantity']
            deduct = min(batch_qty, remaining_to_dispatch)
            new_batch_qty = batch_qty - deduct
            
            # Update batch current quantity
            execute_db(
                "UPDATE medicine_batches SET current_quantity = %s WHERE id = %s",
                (new_batch_qty, batch_id),
                commit=False
            )
            
            # Log movement OUT
            ref = reference_no if reference_no else f"DISP-{date.today().strftime('%Y%m%d')}"
            execute_db("""
                INSERT INTO stock_movements (batch_id, movement_type, quantity, reason, reference_no, performed_by)
                VALUES (%s, 'OUT', %s, %s, %s, %s)
            """, (batch_id, deduct, f"{reason} (FEFO dispatch from {batch['batch_number']})", ref, user_id), commit=False)
            
            dispatch_details.append({
                'batch_id': batch_id,
                'batch_number': batch['batch_number'],
                'deducted': deduct,
                'remaining_in_batch': new_batch_qty,
                'expiry_date': str(batch['expiry_date'])
            })
            
            remaining_to_dispatch -= deduct
                
        conn.commit()
        return {
            'dispatched_total': requested_qty,
            'details': dispatch_details
        }
    except Exception as e:
        conn.rollback()
        raise e

def adjust_stock_quantity(batch_id, new_quantity, movement_type, reason, reference_no=None, user_id=None):
    """
    Adjusts the stock quantity of a specific batch (ADJUSTMENT or DISPOSAL of damaged/expired goods).
    """
    new_quantity = int(new_quantity)
    if new_quantity < 0:
        raise ValueError("Stock quantity cannot be negative.")
        
    conn = get_db()
    try:
        batch = query_db("SELECT * FROM medicine_batches WHERE id = %s", (batch_id,), one=True)
        if not batch:
            raise ValueError("Specified batch was not found.")
            
        old_qty = batch['current_quantity']
        diff = new_quantity - old_qty
        
        if diff == 0:
            return False, "Quantity is identical, no adjustment needed."
            
        execute_db("UPDATE medicine_batches SET current_quantity = %s WHERE id = %s", (new_quantity, batch_id), commit=False)
        
        # Log movement
        eff_type = movement_type if movement_type in ['ADJUSTMENT', 'DISPOSAL'] else 'ADJUSTMENT'
        execute_db("""
            INSERT INTO stock_movements (batch_id, movement_type, quantity, reason, reference_no, performed_by)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (batch_id, eff_type, abs(diff), f"{reason} (Previous: {old_qty}, New: {new_quantity})", reference_no, user_id), commit=False)
            
        conn.commit()
        return True, "Stock updated successfully."
    except Exception as e:
        conn.rollback()
        raise e

